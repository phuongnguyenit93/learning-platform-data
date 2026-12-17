# Verifying JVM Configuration in the Exact Image and Container Limits

## 1. Why Verify in the Exact Runtime Environment?

A JVM configuration may work on a developer machine yet fail inside a container. The JVM observes CPU and memory through operating system mechanisms; container runtimes and orchestrators can constrain those resources via cgroups. Different JDK versions or vendors can also carry different default flags and container-awareness capabilities.

Verification must answer:

- Which JDK/JRE, version, and build does the actual image contain?
- Which command, entrypoint, and environment launch the process?
- Which flags did the JVM actually receive after wrapper scripts expanded environment variables?
- How does the JVM perceive the container's memory limit, CPU quota, and CPU set?
- Do heap, native memory, threads, and file descriptors fit within the container budget?
- Under representative load increases, does the process experience throttling, OOM kills, or resource exhaustion?

Do not draw conclusions from running `java -version` on a laptop. Inspect the exact immutable image digest, exact Pod/container configuration, and exact process serving requests.

## 2. Image Identity: Verifying the Artifact to Be Deployed

Tags such as `service:latest` can point to different images across two deployments. Record the immutable image digest along with architecture before verifying.

Information to record:

| Component | What to verify |
|---|---|
| Image reference | Registry, repository, tag, and digest |
| Platform | Linux/Windows, amd64/arm64 |
| Base image | Distribution and version |
| Java runtime | Vendor, version, build, VM name |
| Runtime package | JRE/JDK, modules, and diagnostic tools |
| Startup | `ENTRYPOINT`, `CMD`, wrapper scripts |
| Environment | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and related variables |
| Resource policy | CPU/memory requests, limits, `pids`, and `ephemeral-storage` if present |

Example of retrieving container images and digests in Kubernetes:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
~~~

Match `imageID` against the built and released image. If the Pod uses init containers or sidecars, inspect each container individually; each container can have a different image and resource limit.

With Docker, inspect image and container configurations:

~~~sh
docker image inspect IMAGE_REFERENCE
docker inspect CONTAINER_NAME
~~~

Do not rely solely on tags in manifests. Admission controllers, mutating webhooks, or deployment templates can alter settings before the Pod runs. Running Pod status is the evidence of what configuration was actually applied.

## 3. Checking the JDK Inside the Image

Run commands inside the exact image rather than substituting a host JDK:

~~~sh
java -version
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

These commands verify:

- Vendor and version printed by the runtime.
- Operating system and system details visible to the JVM, if supported by the runtime.
- Final flag values initialized by this test invocation with the current option set.

They do not yet prove the production process uses the same command and environment. A test `java` invocation might lack the same environment variables, wrapper arguments, mounted configurations, or security context.

Also capture:

~~~sh
java -XshowSettings:properties -version
~~~

Share only necessary properties. Output may include paths, usernames, or environment details that should not go into public logs.

Minimal JDK images may lack a shell, package manager, `jcmd`, or `jmap`. Do not arbitrarily install tools into production containers solely for diagnostics. You may use a compatible diagnostic image or organization-approved debugging workflow, provided you verify the JDK and resource limits truly match the target workload.

## 4. Checking Commands, Entrypoints, and Environment Variables

JVM flags can originate from multiple sources:

- Image `ENTRYPOINT` or `CMD`.
- Wrapper scripts such as `start.sh`.
- Arguments in the Pod spec.
- `JAVA_TOOL_OPTIONS`.
- `JDK_JAVA_OPTIONS`.
- `_JAVA_OPTIONS` on HotSpot builds supporting this variable.
- Environment injected by the platform or secrets/configs.

`JAVA_TOOL_OPTIONS` is read by the JVM during VM creation, so it can inject options even when startup commands live inside wrappers. `JDK_JAVA_OPTIONS` is processed by the launcher and prepended to the command line. `_JAVA_OPTIONS` is an implementation-dependent mechanism and should not be used for portable configuration.

Do not assume one universal flag override order across all option types. There are boolean flags, valued flags, repeated flags, and flags rejected by the launcher or runtime. Inspect the effective command line and effective flags of the running process.

Example of inspecting container configuration in Kubernetes:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o yaml
~~~

Focus on the right container name, checking `command`/`args`, `env`/`envFrom`, `image`, volume mounts, and `resources`. Input Deployment YAML represents desired state; the running Pod spec and container statuses show what was actually applied.

Never dump the entire environment into tickets or logs because it may contain passwords, tokens, and secrets. Inspect only JVM-relevant variables and redact sensitive values.

## 5. Viewing Actual Flags of the Running Process

When the JDK image includes `jcmd` and the Attach API is permitted, find the Java PID in the container and inspect that process:

~~~sh
jcmd -l
jcmd PID VM.command_line
jcmd PID VM.flags
jcmd PID VM.flags -all
jcmd PID VM.system_properties
~~~

These commands answer distinct questions:

- `VM.command_line`: command line recorded by the VM.
- `VM.flags`: active flags in effect.
- `VM.flags -all`: includes status and source/default metadata for many flags.
- `VM.system_properties`: process system properties.

Verify at minimum container- and budget-related flags:

- `UseContainerSupport`.
- `MaxRAM`.
- `MaxRAMPercentage`.
- `InitialRAMPercentage`.
- `MaxHeapSize`.
- `InitialHeapSize`.
- `ActiveProcessorCount`.
- `UseG1GC` or the actual collector.
- `MaxDirectMemorySize` if the application uses direct buffers.
- `ThreadStackSize` if configured.

Flag names and availability can vary across JDKs/vendors. If a flag does not exist in the running build, do not assume it defaults to zero; verify via documentation and output from that exact runtime.

`jcmd` can fail if the Attach API is disabled, users differ, PID namespaces isolate it, security policies block it, or the image omits tools. Note this limitation and use environment-appropriate observation methods rather than concluding the process has no flags.

## 6. JVM Container and Cgroup Detection

Containers typically use cgroups to constrain resources. On Linux, inspect process and mounts to find its cgroup:

~~~sh
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Do not assume every container uses the exact same cgroup path. Cgroup v1 mounts controllers separately; cgroup v2 uses a unified hierarchy. Runtimes may mount namespaces differently or expose partial views.

JVMs include container support in appropriate releases. On HotSpot, `UseContainerSupport` governs using container limits to calculate certain runtime parameters. Support and defaults depend on JDK version/vendor; some Java 8 releases backported support per specific update level, while newer JDKs behave differently.

Inspect effective flags and system info reported by the JVM. Do not infer container support is active solely because the app runs in Docker or Kubernetes.

If the JVM fails to detect cgroup limits, it may calculate heap or processor count from the host/namespace it sees. Then percentage-based `Xmx` and pool sizing can exceed actual container capacity.

## 7. Reading Memory Limits on Cgroup v2

In cgroup v2, commonly useful files include:

| File | Meaning |
|---|---|
| `memory.max` | Hard memory limit; `max` indicates no limit set at this level |
| `memory.current` | Memory currently charged to the cgroup |
| `memory.high` | Memory pressure/throttling threshold ahead of the hard limit if configured |
| `memory.events` | Event counters such as `high`, `max`, `oom`, and `oom_kill` |
| `memory.stat` | Memory breakdown across kernel/cgroup categories |
| `memory.swap.max` | Swap limit if the controller is enabled |
| `pids.max` | Process/thread limit in the cgroup |
| `pids.current` | Processes/threads currently charged |

Exact paths depend on `/proc/self/cgroup` and `/proc/self/mountinfo`. Do not assume files sit at `/sys/fs/cgroup` root; the process's cgroup may reside in a subdirectory.

Example reading files once the exact directory is confirmed:

~~~sh
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
~~~

If `memory.max` is `max`, check ancestor cgroups and orchestrator limits. Effective limits may be enforced at a parent level. In Kubernetes, cross-check `resources.limits.memory` of the exact container.

`memory.current` does not equal used Java heap. It can include anonymous memory, page cache, and other categories per controller/kernel. Compare it with heap usage to isolate native and off-heap consumption.

## 8. Reading Memory Limits on Cgroup v1

Cgroup v1 uses differently named files, typically inside the memory controller:

| File | Meaning |
|---|---|
| `memory.limit_in_bytes` | Memory limit |
| `memory.usage_in_bytes` | Memory usage accounted by the controller |
| `memory.failcnt` | Count of limit hits per controller semantics |
| `memory.stat` | Memory breakdown |
| `memory.memsw.limit_in_bytes` | Memory + swap limit if supported by controller |

Some kernels represent unlimited with an extremely large integer. Do not treat every large integer as an actual limit; compare against container configuration and how the kernel/runtime represents unlimited.

Example:

~~~sh
cat memory.limit_in_bytes
cat memory.usage_in_bytes
cat memory.failcnt
cat memory.stat
~~~

File locations must come from `mountinfo` and cgroup membership. Do not hardcode paths from a single distro or Docker version.

## 9. Reading CPU Quota and CPU Set

On cgroup v2, common files:

| File | Meaning |
|---|---|
| `cpu.max` | Quota and period; `max` indicates no quota on that cgroup |
| `cpu.weight` | Relative CPU sharing weight |
| `cpu.stat` | Usage time and throttling statistics |
| `cpuset.cpus.effective` | Logical CPUs the cgroup is allowed to execute on |

Example:

~~~sh
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

If `cpu.max` holds two numbers, the first is quota and the second is period. The `quota/period` ratio expresses average equivalent CPUs permitted, which can be fractional such as `1.5 CPU`. This does not necessarily match the count of logical CPUs visible in `cpuset`.

`cpu.weight` is contention weight when multiple cgroups share CPU, not a hard CPU quota. `cpuset` constrains permitted CPUs. These three concepts are not interchangeable.

On cgroup v1, inspect `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.shares`, and `cpuset.cpus` in their respective controllers. Negative quotas or special values may indicate unlimited per controller rules.

## 10. CPUs Seen by the JVM

The JVM uses available processor count for many heuristics such as GC, JIT, and the `ForkJoinPool` common pool. Check:

~~~java
System.out.println(Runtime.getRuntime().availableProcessors());
~~~

You can use `OperatingSystemMXBean` or JDK-appropriate diagnostic commands to view OS info. Cross-check the JVM-reported processor count against cgroup CPU quota/period, `cpuset.cpus.effective`, Pod CPU requests and limits, CPU throttling in `cpu.stat`, and actual CPU granted on the node under contention.

A quota equivalent to 1.5 CPUs cannot be represented as an integer logical CPU count in every API. The JVM may round or apply version-specific rules. Do not eyeball `availableProcessors` against quota alone; inspect the pools the JVM creates and performance under the real quota.

HotSpot provides `ActiveProcessorCount` to override the processor count used for sizing/heuristics when needed. This flag does not alter cgroup CPU quota and grants the process no extra CPU. If set manually, document the rationale, verify on the exact JDK, and test GC/JIT/`ForkJoinPool` alongside the workload.

## 11. Verifying Heap Sizing

Heap is one portion of the container memory budget, not all process memory. Common flags:

- `Xms`: initial heap size.
- `Xmx`: maximum heap size.
- `InitialRAMPercentage`: percentage of memory used by the JVM to compute initial heap in some configs.
- `MaxRAMPercentage`: maximum percentage of memory used by the JVM to compute max heap when no explicit `Xmx` limit is given.
- `MaxRAM`: memory input ceiling for certain sizing calculations.

Defaults and precedence depend on JDK/vendor. Explicit `Xmx` may govern `MaxHeapSize` instead of percentage calculations. Inspect the final flags rather than inferring heap solely from config files or environment variables.

On HotSpot, check:

~~~sh
jcmd PID VM.flags -all
jcmd PID GC.heap_info
~~~

Compare `MaxHeapSize` and `InitialHeapSize` against the actual memory limit. If using `Xmx`, verify exact byte values after launcher option parsing.

Do not set `Xmx` equal to the entire container memory limit. The JVM also needs native memory, thread stacks, code cache, metaspace, direct buffers, GC structures, JNI, and other process memory. Containers may also charge page cache or auxiliary process memory depending on cgroup configuration.

## 12. Building a Container Memory Budget

Start with the budget equation:

\[
M_{limit} \geq M_{heap} + M_{native} + M_{other} + M_{headroom}
\]

Where:

| Component | Examples |
|---|---|
| Heap | Objects, arrays, class instances, heap buffers |
| Metaspace | Class metadata and class loader data |
| Code cache | JIT-compiled code |
| Thread stacks | Platform thread stacks |
| Direct/off-heap buffers | NIO, Netty, and native libraries |
| GC/JIT/VM native | Region metadata, compiler, and runtime structures |
| JNI/native libraries | Allocations from third-party libraries |
| Mapped/file-backed memory | Memory-mapped files and cgroup-charged page cache |
| Process/runtime overhead | `libc` allocators, TLS, agents, profilers |
| Headroom | Bursts, fragmentation, warm-up, and load swings |

No single fixed headroom percentage fits every service. Measure peak memory under representative workloads, including warm-up, traffic bursts, GC cycles, peak threads, and large payloads.

Cgroup `memory.current` can exceed the Java process's RSS because cgroups also account for other memory categories. Conversely, process RSS alone does not capture everything charged to the cgroup. Compare multiple sources together.

If a container gets OOM-killed while heap remains below `Xmx`, inspect native memory, direct memory, thread stacks, page cache, and auxiliary processes. If heap consistently hugs `Xmx`, shrinking heap is not the only remedy; inspect allocation rate, retention, and GC.

## 13. Native Memory Tracking and Observation Limits

HotSpot Native Memory Tracking (NMT) helps categorize certain JVM-managed native allocations. Enable at JVM startup:

~~~sh
-XX:NativeMemoryTracking=summary
~~~

Once the process runs:

~~~sh
jcmd PID VM.native_memory summary scale=MB
~~~

You can capture a baseline and diff later:

~~~sh
jcmd PID VM.native_memory baseline
jcmd PID VM.native_memory summary.diff scale=MB
~~~

NMT carries overhead and does not cover every allocation from external native libraries outside the JVM. Nor does it replace cgroup `memory.current`, process RSS, or `memory.stat`.

For deep diagnosis, `detail` mode can reveal call sites in test environments, though overhead and data details depend on the JDK. Do not enable profilers or NMT `detail` routinely in production; evaluate overhead and operational policies first.

Use NMT alongside:

- Cgroup `memory.current` and `memory.stat`.
- `/proc/PID/status`, especially `VmRSS` and `Threads`.
- `/proc/PID/smaps_rollup` if kernel permits.
- `jcmd GC.heap_info`.
- JFR or an appropriate profiler when allocation analysis is needed.

Heap dumps can contain sensitive application data and consume significant disk. Capture them only under controlled procedures with sufficient space and access restrictions.

## 14. Thread Stacks and PID Limits

Each platform thread typically has its own native stack. Total stack memory depends on thread count and effective stack size; `Xss` is an important factor yet not the entirety of thread overhead.

A rough estimate:

\[
M_{stack} \approx N_{platform} \times S_{stack}
\]

This is not exact because stacks may commit on demand, and include guard pages and native overhead. Use it to spot risks when thread counts climb.

Check:

~~~sh
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /proc/PID/status
~~~

In `/proc/PID/status`, inspect `Threads`. You can use `jcmd PID Thread.print` to inspect Java threads and their states.

The cgroup `pids` controller typically counts kernel tasks/threads, not just Java processes. Sidecars and auxiliary processes in the same cgroup can share the budget depending on container runtime configuration.

If using virtual threads, do not multiply virtual thread counts by `Xss` like platform threads. Virtual threads do not map one-to-one to fixed native threads; they execute on carrier platform threads and use JVM-managed stacks. Nonetheless, virtual threads still retain objects/state on the heap and can still hold sockets, buffers, or permits. Inspect carrier pools, pinning, and resource concurrency separately.

Do not fix `pids.max` errors by raising thread limits without investigating why thread counts grew. There may be thread leaks, unbounded blocking pools, or uncontrolled concurrency.

## 15. CPU Quota, Throttling, and JVM Pools

A JVM might see multiple processors yet still be capped on CPU time by cgroup quota. When a workload exhausts its period quota, threads can be throttled even when spare CPU exists elsewhere on the node.

In cgroup v2, `cpu.stat` may report counters like `nr_periods`, `nr_throttled`, and `throttled_usec`. Compare deltas over time rather than reading one snapshot.

Throttling can trigger:

- Higher request latency even with moderate average CPU usage.
- Slower concurrent GC phases.
- JIT compilation and background tasks competing with requests for CPU.
- Workers holding requests longer, driving up in-flight concurrency.
- Higher queue age and timeouts.
- Client retries adding extra load.

JVM pool sizing must reflect effective CPU quota and workload traits. Adding workers creates no extra CPU budget; it may merely increase context switches and contention.

During verification, observe CPU usage, throttling, request latency, GC pause/concurrent durations, and queue depth within the same time window.

## 16. File Descriptors, Sockets, and OS Limits

A container can have ample heap yet fail due to exhausted file descriptors or sockets. Inspect process limits:

~~~sh
cat /proc/PID/limits
ls /proc/PID/fd | wc -l
~~~

Check the `Max open files` limit and current FD count. Socket states can be checked with OS tools if provided in the image or debug environment.

Common issues:

- HTTP clients failing to close response bodies.
- Connection pools retaining too many idle connections.
- Retries spawning many short-lived sockets.
- File streams or log files left unclosed.
- DNS or TLS connections recreated repeatedly.
- Blocked threads preventing connections from being released.

FD limits are typically governed by `RLIMIT_NOFILE` and runtime/host configuration; they cannot be inferred from the Pod's memory limit alone. Check inside the exact process/container since debug shells may carry different limits.

If FD counts climb steadily over time, investigate leaks before raising limits. Raising limits only postpones failures if ownership and cleanup remain broken.

## 17. Reconciling Kubernetes Requests and Limits

In Kubernetes, requests and limits serve different roles:

- CPU request governs scheduler Pod placement and relative CPU sharing weight under contention.
- CPU limit bounds the CPU time a container can consume per quota.
- Memory request governs scheduler resource accounting.
- Memory limit sets the cgroup threshold that can trigger OOM kills when memory usage exceeds capacity.

Reconcile desired config against running config:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
~~~

Check the exact container in `spec.containers` and `status.containerStatuses`. Inspect `image`, `imageID`, `command`, `args`, `env`, `resources.requests`, `resources.limits`, `volumeMounts`, and `securityContext`.

Do not treat requests as memory limits. Do not treat CPU requests as hard caps. Do not assume the Pod always shares identical limits with each container; inspect the exact container's resource configuration and actual cgroups. Sidecars, init containers, and auxiliary processes may have separate budgets or affect Pod/node budgets per cluster settings.

When memory limits are exceeded, the kernel can OOM-kill processes in the cgroup. Java may lack time to throw `OutOfMemoryError` or write heap dumps. When CPU quotas are hit, processes are typically throttled rather than killed. Distinguish these two failure modes during investigations.

## 18. Testing with the Exact Image and Resource Envelope

A valid test must preserve:

- Image digest and platform architecture.
- JDK vendor/version/build.
- Entrypoint, command, and args.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and related settings.
- Mounts, security context, and user.
- CPU/memory/`pids` limits.
- JVM flags and application configuration.
- Workload, concurrency, payloads, and test duration.

Docker can create a constrained test environment:

~~~sh
docker run --rm --memory=2g --cpus=1.5 --pids-limit=512 IMAGE_DIGEST
~~~

This is an illustrative example; add command, env, volumes, and networking matching the application. Docker host/kernel versions may differ from production clusters, so this test does not replace Kubernetes verification.

In staging, deploy the exact image digest with identical resource settings and representative load. Observe at least:

- Startup flags and JVM container detection.
- Actual initial/max heap.
- CPU count seen by the JVM and CPU throttling.
- Cgroup `memory.current`/peak and `memory.events`.
- Thread count, `pids` usage, and file descriptors.
- GC pauses, allocation rate, queue depth, and latency.
- OOM/restart/termination reasons.

Do not run only a few-second smoke test. Run long enough to observe warm-up, JIT, GC cycles, connection pool growth, traffic bursts, and background tasks.

## 19. Checking Configuration at Startup

Applications can emit a non-sensitive startup summary:

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeapBytes = runtime.maxMemory();
long totalHeapBytes = runtime.totalMemory();
long freeHeapBytes = runtime.freeMemory();
int availableProcessors = runtime.availableProcessors();

logger.info(
    "JVM runtime: processors={}, heapMaxMiB={}, heapCommittedMiB={}, heapFreeMiB={}",
    availableProcessors,
    maxHeapBytes / (1024 * 1024),
    totalHeapBytes / (1024 * 1024),
    freeHeapBytes / (1024 * 1024)
);
~~~

These values verify what processor count and heap the JVM reports. `maxMemory` generally reflects effective max heap, not the container's memory limit.

`freeMemory` is free space inside the already committed heap at sampling time; it is not all remaining heap growth room up to `maxMemory`, and certainly not container memory headroom.

Combine the startup report with:

- `Runtime.version()` and VM vendor/name.
- On Java 8, use system properties `java.version` and `java.vm.vendor` instead of `Runtime.version()`.
- Effective JVM flags from diagnostic commands or appropriate observation hooks.
- Cgroup memory/CPU/`pids` limits.
- Image digest and application build ID.

Never log all system properties or environment variables. Log only operational fields, excluding tokens, passwords, private paths, or sensitive identifiers.

If diagnostic commands are absent from the image, expose a controlled startup configuration report via logs or a secured internal diagnostics endpoint that leaks no secrets.

## 20. Resource-Based Verification Matrix

| Resource | Config to check | Runtime evidence | Signals to investigate |
|---|---|---|---|
| Heap | `Xms`, `Xmx`, RAM percentages | `MaxHeapSize`, `GC.heap_info` | Heap near max, rising allocation/GC |
| Container memory | Memory request/limit | `memory.max`/`current`/`events` | OOM kills, memory peaks near limit |
| Native memory | Direct memory, NMT, library configs | NMT, RSS, `memory.stat` | Container OOM while heap has room |
| CPU | Request/limit, quota, cpuset | `cpu.max`, `cpu.stat`, `availableProcessors` | Throttling and rising latency |
| Thread/PID | Pool sizes, `Xss`, `pids` limit | `Threads`, `pids.current`/`max` | Thread leaks, thread creation failures |
| File/socket | `RLIMIT_NOFILE`, pool bounds | `/proc/PID/limits`, FD count | `Too many open files`, socket growth |
| Startup flags | Image args and env options | `VM.command_line`, `VM.flags` | Local and production effective flags diverge |
| Runtime identity | Image digest and JDK build | `imageID`, `Runtime.version` | Behavior differs across builds/platforms |

Whenever changing the image, JDK, base image, or resource limits, re-run the affected matrix rows. Full performance suites need not repeat for documentation changes, yet any runtime artifact change requires fresh evidence.

## 21. Pre-Release Verification Procedure

Execute in order so each conclusion has backing evidence:

1. Record image digest, platform architecture, and JDK vendor/version/build.
2. Inspect the running Pod to confirm command, args, env, mounts, security context, and resource requests/limits.
3. Run `java -version` and check system settings inside the exact image.
4. Locate the actual Java PID; collect `VM.command_line` and `VM.flags -all`.
5. Confirm `UseContainerSupport` and effective heap/processor flags.
6. Read cgroup membership/mounts, memory limit/current/events, CPU quota/throttling, and `pids` limits.
7. Reconcile max heap with a memory budget covering native, direct buffers, thread stacks, and headroom.
8. Run representative load in staging with the exact image digest and resource envelope.
9. Observe peak memory, GC, CPU throttling, queues/latency, threads/PIDs, and FDs.
10. Archive results alongside image digest, manifest revision, JDK build, and test timestamp.

Example running commands inside the Pod's target container:

~~~sh
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- java -version
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- jcmd PID VM.flags -all
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- cat /proc/self/cgroup
~~~

The second command requires the exact Java PID in the container's PID namespace and Attach API access. If the image lacks a shell or tools, invoke commands directly as shown or follow an approved diagnostic workflow.

When a Pod restarts, collect both current and previous state:

~~~sh
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous
~~~

Look for `OOMKilled`, exit code, restart count, eviction events, and JVM `OutOfMemoryError`. Missing logs do not prove absence of OOM; the kernel can kill the process before the JVM flushes logs.

## 22. Symptom-Based Diagnosis

| Symptom | Evidence to check | Investigation direction |
|---|---|---|
| Java throws `OutOfMemoryError: Java heap space` | `GC.heap_info`, heap dump if safe, allocation/retention | Heap pressure, leaks, object retention, `Xmx` |
| Container `OOMKilled` while heap has room | `memory.events`, `memory.current`, RSS, NMT, `memory.stat` | Native/direct memory, thread stacks, page cache, auxiliary processes |
| Startup fails on insufficient memory or huge heap | Effective `MaxHeapSize`, cgroup `memory.max`, `UseContainerSupport` | JVM ignoring container limit or `Xmx` overriding percentages |
| High latency, seemingly low CPU usage | `cpu.stat` throttling deltas, `cpu.max`, `cpuset` | CPU quota throttled or node contention |
| `ForkJoinPool`/GC has too many workers | `availableProcessors`, `ActiveProcessorCount`, VM flags | JVM detecting different processors than real quota |
| `Failed to create new native thread` | `pids.current`/`max`, `Threads`, memory headroom, `Xss` | PID limit, thread leaks, or insufficient native memory |
| `Too many open files` | `/proc/PID/limits`, FD count, socket states | File/socket leaks or unbounded pools |
| Production JVM flags differ from staging | `VM.command_line`, `VM.flags`, image digest, env | Wrappers, env injection, different commands/args |
| Heap flat yet `memory.current` climbs | `memory.stat`, NMT, RSS, direct buffers | Native allocations, page cache, or other processes |

Do not treat symptoms by raising `Xmx`, thread counts, or file limits before pinpointing which resource actually ran out. Increasing one budget can squeeze headroom for another.

## 23. Common Mistakes

- **Running only `java -version`:** tells you the version, not the production process's flags and limits.
- **Checking image tags instead of digests:** two deploys may pull different artifacts.
- **Testing with a host JDK to judge containers:** runtime vendor/version and cgroup visibility can differ.
- **Reading manifests instead of running Pods:** admission mutations or rollouts can alter active configuration.
- **Ignoring `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`:** effective flags can be injected via environment.
- **Assuming uniform flag override order across all options:** launchers and VMs have option-specific semantics.
- **Setting `Xmx` equal to the memory limit:** leaves no budget for native memory and headroom.
- **Treating `memory.current` as heap usage:** cgroup memory includes off-heap components.
- **Treating RSS as total cgroup usage:** page cache and other memory may be accounted separately.
- **Treating CPU requests as hard limits:** requests and quotas have distinct semantics.
- **Treating `cpu.weight` as quota:** weights govern only relative sharing.
- **Counting `cpuset` as CPU quota:** permitted CPUs and allotted CPU time are two separate constraints.
- **Assuming container support is always enabled:** defaults depend on JDK/vendor/build.
- **Treating NMT as total native memory:** external native libraries may go untracked.
- **Counting virtual threads like platform threads:** the two thread types have different native costs.
- **Using a debug image with a different JDK to draw conclusions:** diagnostic processes may misrepresent the running runtime.
- **Ignoring sidecars and auxiliary processes:** resources can be consumed outside the Java process.
- **Running only startup smoke tests:** misses warm-up, GC, bursts, and steady state.

## 24. Checklist for Verifying JVMs in Containers

- [ ] Image digest and platform architecture are recorded.
- [ ] JDK vendor, version, build, and runtime package inside the image are verified.
- [ ] Actual `ENTRYPOINT`, `CMD`, wrappers, command, and args are checked.
- [ ] `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and other option variables are checked.
- [ ] `VM.command_line` and `VM.flags` of the production process are captured.
- [ ] `UseContainerSupport` is verified for the exact JDK build.
- [ ] Cgroup membership and mounts are read rather than hardcoded paths.
- [ ] Effective `memory.max` or `memory.limit_in_bytes` is verified.
- [ ] `memory.current`, `memory.events`, `memory.stat`, and peak usage are inspected.
- [ ] `cpu.max`/quota, `cpu.weight`, `cpuset`, and throttling are verified.
- [ ] `availableProcessors` is compared against quota and CPU set.
- [ ] `MaxHeapSize` is reconciled against native memory and headroom.
- [ ] Direct buffers, metaspace, code cache, and thread stacks are reviewed.
- [ ] NMT is checked alongside RSS/cgroup memory; observation gaps are understood.
- [ ] `pids.max`, thread count, `RLIMIT_NOFILE`, and FD count are checked.
- [ ] Tests run on the exact image digest under identical resource envelopes.
- [ ] Workloads run long enough to observe warm-up, GC, and bursts.
- [ ] `OOMKilled`, throttling, latency, and restart reasons are recorded.
- [ ] Evidence is saved with image digest, JDK build, and manifest revision.
- [ ] Verification is re-run whenever changing images, JDKs, or resource limits.

## 25. Application Principle

A JVM configuration counts as verified only when you know the exact image digest, JDK build, startup options, and cgroup limits of the running process. Reading manifests or running `java -version` alone cannot confirm effective heap, processor count, or native memory budgets.

Combine VM flags, cgroup metrics, process diagnostics, and workload testing inside the exact resource envelope. Heap must leave budget for native memory and headroom; CPU pools must match real quota; threads, PIDs, and file descriptors must have observable limits. Repeat the procedure after every image, JDK, or resource-limit change to avoid configurations that work in staging yet fail in production containers.
