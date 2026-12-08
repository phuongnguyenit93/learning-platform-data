# Capturing Thread Dumps, Heap Dumps, and Java Flight Recorder Recordings on Alibaba Cloud

## 1. Why Are JVM Diagnostics Needed When Operating Java Applications?

In `CLOUD_PROVIDERS_ALIBABA`, Java applications can run directly on **Elastic Compute Service (ECS)** or as containers on **Container Service for Kubernetes (ACK)**, connecting to databases over **VPC** and monitored via logs, metrics, and traces. Deployment, scaling, and cost control are only truly effective when operations teams can **capture technical evidence while an incident is actively unfolding**.

This lesson in the **Java Deployment and Optimization** chapter focuses on three types of JVM diagnostic evidence:

- **Thread dump:** a point-in-time snapshot of thread states, useful when APIs hang, requests time out, deadlocks occur, locks contend, or CPU spikes.
- **Heap dump:** a snapshot of objects on the Java heap, useful when suspecting memory leaks, unexplained heap growth, or `OutOfMemoryError: Java heap space`.
- **Java Flight Recorder (JFR):** a time-windowed recording of JVM events, useful for locating CPU hotspots, GC pauses, allocation rates, I/O, and behavioral changes under load.

The objective is knowing how to **choose the right evidence**, prepare access permissions and storage paths, execute commands on ECS/ACK, download files for analysis, and protect sensitive diagnostic data.

### 1.1. Choosing Tools by Symptom

| Symptom | Priority Collection | What to Identify | Expected Impact |
| --- | --- | --- | --- |
| API hangs, requests stall for seconds | 3–5 thread dumps spaced seconds apart + latency metrics | Threads `BLOCKED`, `WAITING`, doing I/O, holding locks, or looping | Low to moderate depending on thread count |
| High JVM CPU with stable heap | 2–5 min JFR + thread dumps / CPU metrics | CPU-consuming methods, lock contention, hot methods | JFR is generally low; `profile` has higher overhead than `default` |
| Heap grows steadily over hours | Two timestamped heap dumps + GC/heap metrics + JFR | Retained objects and reference chains keeping them alive | Heap dump is **high**, may trigger Full GC and noticeable pauses |
| `OutOfMemoryError` on heap | Auto heap dump on OOME; inspect GC and logs | Object types consuming memory; retaining GC roots | Large dump files; prepare disk capacity beforehand |
| Pod `OOMKilled` | Kubernetes events + cgroup/RSS + metrics + pre-kill JFR/dumps | Exceeded container memory limit, possibly from native memory | JVM may be killed before writing a dump |
| GC pauses, jittery latency | JFR + GC logs + p95/p99 metrics | GC duration/frequency, allocation pressure | Depends on enabled event config |
| App uses virtual threads | `Thread.dump_to_file` + JFR virtual-thread events | Carrier thread starvation, pinning, backlog | Requires supporting JDK and event configuration |

**Do not equate "rising RAM" with "heap leak."** Process memory also includes metaspace, thread stacks, direct buffers, code cache, JNI/native allocators, and agent buffers; evaluate **heap used**, **RSS/working set**, container limits, and GC over the same timestamp window.

```mermaid
flowchart TD
    A["Detect incident from logs, metrics, traces"] --> B{"Primary symptom?"}
    B -->|Hang / timeout / lock| C["Consecutive thread dumps"]
    B -->|Heap growth / Java heap OOME| D["Heap dump + GC metrics"]
    B -->|Abnormal CPU / GC / I-O| E["Time-windowed JFR"]
    B -->|OOMKilled| F["Pod events + RSS + cgroups; check pre-kill recordings"]
    C --> G["Analyze + correlate on timeline"]
    D --> G
    E --> G
    F --> G
    G --> H["Form hypothesis, verify fix, and re-compare"]
```

## 2. Prerequisites and Important Constraints

Examples use **Java 21 HotSpot**, Linux, Spring Boot, an Alibaba Cloud account with appropriate permissions, and assume the Java process runs as PID 1 inside containers. These are **assumptions to verify**, not universal rules across all images.

**Before collecting diagnostics in production:**

1. Identify the exact application, namespace/Pod or ECS instance, Java version, incident window, request/trace IDs, and resource limits.
2. Ensure the operator holds valid permissions (RAM/SSH for ECS, Kubernetes RBAC for ACK) and read access to diagnostic files. Never use root or cluster-admin accounts as a default shortcut.
3. Check **whether `jcmd` is packaged in the runtime**. Many JRE, distroless, and `jlink` images omit `jcmd`/`jfr`; missing tools do not mean the JVM lacks the feature.
4. Ensure `jcmd` runs in the same host/PID namespace able to reach the JVM, under a **compatible effective UID/GID**, matching JDK/tool version, and with Attach enabled. `/tmp` (for Attach) and output paths must be writable where needed.
5. Prepare storage/I/O for `.hprof`, `.jfr`, and logs. Heap dumps can reach gigabytes; never write directly to a container root filesystem that may be read-only or tightly quota-capped.
6. Establish controlled file-transfer channels, retention deadlines, and deletion policies. HPROF/JFR/thread dumps can contain URLs, tokens, usernames, query strings, request payloads, or personal data.
7. Record timestamps in UTC or the team's standard timezone along with release labels (commit, image digest). Collect from the replica exhibiting symptoms; healthy replicas serve only as controls.

### 2.1. Verifying the JVM on a Host with JDK Tools

On ECS or inside a container **with diagnostic tools**, run in a Linux shell:

```bash
java -version
command -v jcmd
id
ps -eo pid,user,args | grep '[j]ava'

# On Linux/ECS, jcmd -l lists JVMs on the host.
# Inside containers, you may need the PID from ps.
jcmd -l

# Replace 1 with the actual PID if Java is not PID 1.
jcmd 1 VM.version
jcmd 1 VM.command_line
jcmd 1 help
```

If `jcmd 1` reports PID not found, permission errors, or attach failure, stop and inspect process namespaces, users, Attach mechanisms, `/tmp`, and runtime before running heavy dump commands.

## 3. Preparing Diagnostic Storage in ACK

In production architectures, application images often run as UID 10001 with a read-only root filesystem. When dumps are needed, mount a dedicated volume sized for **expected scenarios**. The snippet below is a **Pod spec fragment** placed inside a Deployment's `spec.template.spec`, not a standalone Deployment manifest:

```yaml
# spec.template.spec inside a Deployment
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
containers:
  - name: java-api
    image: <registry>/<namespace>/java-api@sha256:<actual-digest>
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
    volumeMounts:
      - name: diagnostics
        mountPath: /diagnostics
      - name: tmp
        mountPath: /tmp
    resources:
      requests:
        cpu: 250m
        memory: 512Mi
        ephemeral-storage: 1Gi
      limits:
        memory: 2Gi
        ephemeral-storage: 5Gi
volumes:
  - name: diagnostics
    emptyDir:
      sizeLimit: 4Gi
  - name: tmp
    emptyDir:
      sizeLimit: 256Mi
```

Values `4Gi`, `2Gi`, and `5Gi` are illustrative. **Estimate heap dump size from actual heap sizing** and check node disk, quotas, I/O, and eviction thresholds before choosing sizes. Disk-backed `emptyDir` lives only for the Pod's lifetime and **is lost when the Pod is deleted or rescheduled**; never treat it as long-term storage. Copy dumps to secure storage before replacing the Pod.

Do not mount writable volumes across arbitrary paths merely for diagnostic convenience; `/tmp` and `/diagnostics` are usually sufficient for well-designed apps. For large dumps or retention across Pod restarts, consider a PVC or controlled export to OSS/SLS after reviewing performance, access controls, encryption, and storage costs.

### 3.1. Notes on Images with Diagnostic Tools

Small JRE runtime images typically **lack `jcmd`**. Three preparation options exist:

- Use a **diagnostic image variant** of the exact same Java version/distribution containing JDK tools in authorized environments; pre-plan the pipeline to swap in and revert to the standard image.
- Enable JFR via **JVM startup flags** so configured events are recorded even without the `jcmd` CLI. Mid-run triggering still requires an integrated diagnostic mechanism.
- Use `kubectl debug` with ephemeral containers on ACK **when policy allows**. This is an advanced investigation path and does not guarantee `jcmd` attach succeeds merely because the debug container sees the PID.

With ephemeral containers, namespaces, UID/GID, `/tmp`, mount namespaces, Attach sockets, process visibility, and RBAC permissions must all be verified; application volume mounts may not automatically appear inside the ephemeral container. `kubectl debug` requires permissions on the `pods/ephemeralcontainers` subresource. Avoid copying `jcmd` from an incompatible distribution/JDK into a running container.

## 4. Collecting Thread Dumps

Thread dumps show thread call stacks and wait states at capture time. A single dump may reflect only a normal transient moment; to catch genuinely wedged threads, take **multiple snapshots during the incident window**.

### 4.1. On ECS: `jcmd Thread.print`

Suppose the app runs as user `app` with PID `2481`:

```bash
ps -eo pid,user,%cpu,%mem,args | grep '[j]ava'
sudo -u app jcmd 2481 VM.version

# Threads, stacks, and lock info.
sudo -u app jcmd 2481 Thread.print -l \
  > /srv/diagnostics/threads-01.txt

# Capture snapshots 02 and 03 ~5–10 seconds apart while the issue persists.
sudo -u app jcmd 2481 Thread.print -l \
  > /srv/diagnostics/threads-02.txt
```

`/srv/diagnostics` must exist, have sufficient free space, and be access-restricted; because `>` redirection runs under the invoking user's shell, that user needs write permissions on the destination directory. Otherwise write to an authorized directory and move files per policy.

`jstack` may still appear in legacy runbooks, but prefer `jcmd Thread.print` on modern HotSpot. Run `jcmd <pid> help Thread.print` to verify options on the active JVM.

**Signal fallback:** on HotSpot/Linux, sending `SIGQUIT` (`kill -3`) instructs the JVM to print a thread dump to its configured standard output/error.

```bash
# Run as a user permitted to signal the process.
kill -QUIT 2481

# Read the service log/journal where stdout/stderr is collected.
journalctl -u java-api.service --since "10 minutes ago"
```

Signaling requires the exact PID and default JVM signal handlers; it may not work as expected if custom handlers or `-Xrs` are configured. Never send `SIGKILL` or `SIGTERM` to collect a thread dump.

### 4.2. On ACK: Diagnosing the Target Pod

Commands below run in **Bash on an admin machine with `kubectl` configured**; replace namespace and Pod with actual values:

```bash
NS="learning"
POD="java-api-7f48bd8d7c-abcde"
CTN="java-api"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl describe pod -n "$NS" "$POD"
kubectl exec -n "$NS" "$POD" -c "$CTN" -- jcmd 1 VM.version

# Write directly inside the container for reliable transfer.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 Thread.dump_to_file -format=text /diagnostics/threads-01.txt

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/threads-01.txt" ./threads-01.txt
```

`Thread.dump_to_file` works well for inspecting **virtual threads** on JDKs supporting it. If an image/JVM returns unsupported, use `jcmd 1 Thread.print -l` and capture the text output. `kubectl cp` typically requires `tar` inside the target container; minimal images may omit it, requiring an alternative export path (such as an authorized copy task from the volume).

If running a JRE without `jcmd` where `kill` is present, you can try:

```bash
kubectl exec -n "$NS" "$POD" -c "$CTN" -- kill -QUIT 1
kubectl logs -n "$NS" "$POD" -c "$CTN" --timestamps \
  --since=10m > thread-from-stdout.log
```

Signaling PID 1 works only when **Java is PID 1**. With init wrappers or shell entrypoints, find the Java PID first. In distroless images without a shell or `kill`, this exec fallback is unavailable.

### 4.3. Reading Thread Dumps Without Jumping to Conclusions

Look for these signs:

- **`BLOCKED`:** thread waiting on a Java monitor/lock; check which thread owns the lock and whether contention persists.
- **`WAITING` / `TIMED_WAITING`:** often completely normal for worker pools, queues, and schedulers. Treat as abnormal only when context and multiple snapshots show zero progress.
- **`RUNNABLE`:** may be actively using CPU or blocked inside a native I/O call; correlate with CPU metrics, stack frames, and JFR.
- **Deadlock:** check JVM deadlock/lock-owner reports if present, tracing the cycle of held and awaited locks.
- **Long I/O or pool waits:** look for JDBC, HTTP client, lock contention, thread pool queues, and connection pool bounds in stacks.

Example of a thread waiting on a lock:

```text
"request-worker-17" #121 ... BLOCKED
    at com.example.InventoryService.reserve(InventoryService.java:88)
    - waiting to lock <0x00000007c1...> (a java.lang.Object)
    at com.example.OrderController.checkout(OrderController.java:41)
```

This snippet shows the thread waiting at `reserve()`; it **does not yet prove** that method is the root cause. Check the lock owner, hold duration, transactions, and related logs/traces.

For Java 21 virtual threads, prefer:

```bash
jcmd 2481 Thread.dump_to_file -format=json \
  /srv/diagnostics/threads-virtual.json
```

Verify support via `jcmd 2481 help Thread.dump_to_file`. Virtual-thread dumps differ from traditional dumps and **do not include all lock/JNI details**; both formats may be needed during analysis.

## 5. Collecting Heap Dumps

An HPROF heap dump captures the Java object graph at collection time. Among the three techniques, it is typically the **most resource-intensive and sensitive**.

### 5.1. Start with Lightweight Metrics First

```bash
# Does not write a dump: inspect JVM heap summary.
jcmd 2481 GC.heap_info

# Native Memory Tracking works only if NMT was enabled at startup.
jcmd 2481 VM.native_memory summary
```

`VM.native_memory` is unavailable unless NMT was enabled at JVM launch (`-XX:NativeMemoryTracking=summary` or `detail`, as needed). NMT incurs overhead and tracks only HotSpot-managed native memory; it does not replace OS RSS.

`GC.class_histogram` reports instance counts and sizes by class:

```bash
jcmd 2481 GC.class_histogram > /srv/diagnostics/class-histogram.txt
```

Histograms can also have **high impact and trigger GC**; do not run them repeatedly during peak load merely because the output file is smaller than a heap dump.

### 5.2. Deliberate HPROF Generation on ECS

Before running, check `df -h` on the destination volume, max heap size, current logs, instance load, and acceptable pause impact. For PID `2481`:

```bash
# JDK 21, run under an appropriately authorized user.
sudo -u app jcmd 2481 GC.heap_dump \
  /srv/diagnostics/heap-incident-01.hprof

ls -lh /srv/diagnostics/heap-incident-01.hprof
sha256sum /srv/diagnostics/heap-incident-01.hprof
```

By default, `GC.heap_dump` triggers a full GC unless flags like `-all` are passed; this can pause the service and consume substantial time and disk I/O. `-all` includes unreachable objects in the dump, which often complicates leak analysis; use it only for targeted investigations. Some versions support compression (`-gz=1`); verify options with `jcmd <pid> help GC.heap_dump`.

**Do not routinely take two consecutive heap dumps during peak hours.** For slow memory leaks, space snapshots across a sufficient observation window; start with JFR/GC metrics and test histograms in staging first.

### 5.3. Generating Heap Dumps on ACK

```bash
NS="learning"
POD="java-api-7f48bd8d7c-abcde"
CTN="java-api"

# Run on a Pod with sufficient memory, disk, and write access to /diagnostics.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 GC.heap_dump /diagnostics/heap-incident.hprof

# Verify file size and permissions before copying.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  ls -lh /diagnostics/heap-incident.hprof

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/heap-incident.hprof" ./heap-incident.hprof
```

`kubectl cp` fails in images without `tar`. Also avoid pulling multi-gigabyte dumps across constrained links while the app serves traffic. Use a PVC, an authorized export job, or upload to an **encrypted, access-restricted internal OSS bucket** via a prepared workflow; never hardcode AccessKeys in Pods or shell history.

### 5.4. Automatic Heap Dump on Java `OutOfMemoryError`

Configure at JVM startup:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
-XX:+ExitOnOutOfMemoryError
```

In container deployments, pass these via `JAVA_TOOL_OPTIONS` or the Java launch command after confirming runtime support. Ensure the directory exists, is writable, and has enough quota. `HeapDumpOnOutOfMemoryError` triggers on eligible Java OOMEs (such as Java heap space); **kernel/container OOMKills do not guarantee the JVM gets to write an HPROF**, and `ExitOnOutOfMemoryError` exits the JVM afterward—requiring proper observability and restart/rollout policies.

Avoid enabling large automatic dumps across every replica without capacity quotas, retention limits, and protection against exhausting ephemeral storage.

## 6. Collecting Java Flight Recorder (JFR)

JFR records JVM events over time, linking call stacks with CPU, allocations, GC, socket/file I/O, exceptions, and synchronization. JFR is built into modern HotSpot/JDK; for `jlink`-trimmed runtimes, check that the `jdk.jfr` module and tools are included.

### 6.1. On-Demand JFR on ECS

Example for PID `2481`, recording 2 minutes with `profile`:

```bash
sudo -u app jcmd 2481 JFR.start \
  name=incident settings=profile duration=2m \
  filename=/srv/diagnostics/incident.jfr

sudo -u app jcmd 2481 JFR.check

# Reproduce or observe the incident during the recording window.
# After 2 minutes complete and the JVM flushes the file:
ls -lh /srv/diagnostics/incident.jfr
```

`settings=default` suits longer low-overhead monitoring; `settings=profile` captures richer events for short-term diagnosis at higher overhead. Specify an absolute filename on a writable volume. `JFR.start` with `duration=2m` completes after the duration and writes the file at the end; do not check immediately after starting and assume it failed.

### 6.2. Starting, Mid-Run Dumping, and Stopping JFR on ACK

Example using an open recording named `triage` capped on disk:

```bash
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.start name=triage settings=profile disk=true maxsize=128m

kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.check

# Once enough data is captured during reproduction:
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.dump name=triage \
  filename=/diagnostics/triage-incident.jfr

kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.stop name=triage

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/triage-incident.jfr" ./triage-incident.jfr
```

`JFR.dump` **copies the active recording to disk without stopping it**; the subsequent `JFR.stop` frees recording resources. `JFR.stop` without `filename` may not write an extra file, so verify the dumped file has a valid size before stopping if in doubt.

In production, label artifacts with timestamp, release, Pod/instance, and region/zone; never overwrite artifacts from prior incidents.

### 6.3. Recording JFR from JVM Startup

When a container runtime omits `jcmd` while the JVM still includes JFR, configure at startup:

```bash
java \
  -XX:StartFlightRecording=name=baseline,settings=default,disk=true,maxage=1h,maxsize=128m \
  -jar app.jar
```

This configures a time- and size-bounded **ring buffer**. JFR stores data in an internal repository while running; extracting a `.jfr` file from a live session still typically requires `jcmd JFR.dump` or a pre-designed app/management trigger. If the JVM is killed abruptly, **a complete file is not guaranteed**. Ensure the default JFR repository directory (often under `/tmp`) has space and permissions; configure `JFR.configure repositorypath=...` when using appropriate tooling.

To record a fixed startup window, `duration=...` and `filename=...` can be added to `-XX:StartFlightRecording` per JDK syntax; test on the exact distribution and version first.

## 7. Inspecting and Analyzing Downloaded Data

Diagnostic files are valuable when correlated with timelines and metrics of the **exact replica/digest**. Each format is read differently.

### 7.1. Analyzing Thread Dumps

Compare snapshots from the same incident:

1. Group by thread name, thread ID, and stack prefix; look for stacks repeating across snapshots.
2. Check deadlocks/lock owners, `java.util.concurrent` locks, connection pools, HTTP clients, and database drivers.
3. Correlate with p95/p99 latency, CPU, and request rates: many threads waiting on the database may reflect slow queries or networking rather than a Java synchronization bug.
4. When using virtual threads, correlate JFR events such as `jdk.VirtualThreadPinned` or `jdk.VirtualThreadSubmitFailed` when enabled in the recording config.

For example, 80 threads `WAITING` on a connection pool during slow DB queries with a pool size of 20 points to a **database dependency issue**. Blindly enlarging the thread pool only creates a longer queue.

### 7.2. Analyzing HPROF

Use **Eclipse Memory Analyzer Tool (MAT)** or a specialized tool on an analysis machine with ample RAM and disk:

- Inspect **Dominator Tree**, retained heap, histogram, and **Paths to GC Roots** to see what holds objects alive.
- Compare object growth across snapshots alongside logs/GC patterns; watch for unbounded `Map` caches, unregistered event listeners, `ThreadLocal`s, byte arrays, and response buffers.
- Cross-check the object graph against code and expected lifetimes. High instance counts of one class do not prove a leak; they may be valid caches or uncollected garbage.
- HPROF primarily captures the Java heap. If RSS climbs while Java heap stays flat, investigate direct memory, mmap, native allocations, thread stacks, and agents via NMT, JFR native/events, or deeper OS tools.

**Example:** MAT shows a `ConcurrentHashMap` holding 1.2 million `SessionCacheEntry` objects via a singleton bean, each holding an 8 KiB byte array. The hypothesis is missing eviction/TTL; verify the retention path, workload behavior, and a staging fix before concluding.

### 7.3. Analyzing JFR

The JDK includes the `jfr` CLI for offline inspection:

```bash
jfr summary ./triage-incident.jfr

# Print common event types enabled in the recording.
jfr print \
  --events jdk.ExecutionSample,jdk.CPULoad,jdk.GarbageCollection \
  ./triage-incident.jfr

# Example for virtual-thread apps when events are populated.
jfr print \
  --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
  ./triage-incident.jfr
```

For visual analysis, open `.jfr` in **JDK Mission Control (JMC)** to inspect flame graphs/call trees, allocations, GC pauses, locks, and I/O. Not every recording contains every event; it depends on `default`, `profile`, sampling, thresholds, and custom `.jfc` configs. An absent event **does not prove** the phenomenon did not occur.

Build a timeline explanation: a CPU spike at 14:10 with execution samples clustered in one computation method, rising latency, and flat GC provides far stronger evidence than a single stack trace.

## 8. Integrating the Runbook with Alibaba Cloud

The workflow can be standardized across the module's deployment platforms.

| Component | Role in Investigation | Operational Notes |
| --- | --- | --- |
| **ECS** | Identify instance, PID, user, CPU/memory/disk; run `jcmd` or signal | SSH/Session Manager per policy, limit root, store files on encrypted disks |
| **ACK** | Identify Pod/replica, events, resource limits; exec/cp/debug | RBAC, namespace, image digest, and dump volume |
| **ACR** | Trace the replica's exact image/digest and JDK distribution | Avoid rebuilding from a mutable tag |
| **VPC** | Isolate networking, connection timeouts, dependent services | Combine DB/load balancer/network metrics rather than guessing from stacks |
| **CloudMonitor / ARMS** | Track CPU, memory, latency, GC, traces, and alerts | Feature names/metric scope depend on service/edition |
| **Simple Log Service (SLS)** | Collect incident logs, timestamps, and messages from apps/Pods if configured | Standardized logs help correlate thread dumps with request IDs |
| **OSS** | Store encrypted diagnostic artifacts when sharing/retaining | Private buckets, least-privilege IAM/RAM, download controls, lifecycle |
| **RAM / KMS** | Restrict artifact read/write and secret access | Separate collection privileges from sensitive-data analysis access |

On ACK, assemble a unified timeline of **Pod restarts, `OOMKilled`, pending states, image pull failures**, JVM GC/RSS, and request latency before declaring root cause. A thread dump from another Pod or a newly restarted Pod may not reflect the failure state.

## 9. Securing and Managing Diagnostic Artifacts

Thread dumps, HPROF files, and JFR recordings are potentially highly sensitive operational data. Apply protections matching application data standards:

1. **Enforce least-privilege read access** on files and storage locations; never attach dumps to public issues, broad chat channels, or public OSS buckets.
2. **Encrypt in transit and at rest** using organization-approved key/secret management. Prefer VPC/private network transfers where possible.
3. **Never record credentials in command history**; dumps can contain secrets inside the Java heap, so analysts must be explicitly authorized.
4. Record **metadata**: UTC timestamp, instance/Pod, image digest, JDK vendor/version, incident ID, exact command run, checksum, collector identity, and storage location.
5. Set retention expirations, clean up `emptyDir`/PVC/OSS per procedure, verify deletion permissions, and factor in OSS, network, and disk costs.
6. Avoid repeating heap dumps during hot incident loops without evaluating latency and availability impact.

For multi-gigabyte dumps, consider network egress, bandwidth, storage, and parsing time; pulling dumps simultaneously from every replica can worsen an active outage.

## 10. Common Collection Errors

| Symptom | Possible Cause | How to Verify / Resolve |
| --- | --- | --- |
| `jcmd: command not found` | JRE/distroless runtime lacks CLI tools | Use a compatible diagnostic image or startup JFR flags |
| `Could not attach to target VM` | Mismatched UID/GID, namespace, `/tmp`, or Attach disabled | Check `id`, `ps`, `securityContext`, writable `/tmp`, `VM.version`, runtime flags |
| `No such process` on PID 1 | Java is not PID 1 or already restarted | Find PID via `ps`; check restart count and target container |
| `Permission denied` creating file | Root-owned volume or read-only filesystem | Check `fsGroup`, UID, `volumeMount`, directory permissions |
| `No space left on device` | `emptyDir`, node disk, PVC, or quota exhausted | Estimate heap size, check disk/`ephemeral-storage`, use an adequate volume |
| `kubectl cp` fails with `tar: not found` | Minimal image omits `tar` | Export via volume/Job with tools or an approved copy mechanism |
| Huge HPROF, long service pause | Full GC, serialization, and disk I/O | Collect under controlled load; limit simultaneous dumps across replicas |
| No HPROF despite `OOMKilled` | Kernel killed container directly | Inspect Pod events/cgroup RSS; set up continuous JFR/metrics |
| JFR file empty or missing | Recording still running, wrong path, missing permissions, JVM killed | Check `JFR.check`, `JFR.dump`, disk/repository space |
| Expected event missing in JFR | Event disabled or threshold too high in `default.jfc`/`profile.jfc` | Run `JFR.check verbose=true`, inspect `.jfc` and recording metadata |
| Thread dump shows no deadlock | Point-in-time snapshot or lock outside Java monitors | Take multiple samples; combine JFR/traces/DB and native metrics |
| OOM due to native memory | Heap flat while RSS grows | Inspect NMT, direct buffers, thread count, JNI, and resource limits |

## 11. Hands-On Exercise with Acceptance Criteria

**Context:** a Java 21 Spring Boot service serving `GET /orders` on ECS or ACK exhibits three symptoms in **staging**: slow requests due to lock contention, rising memory from an unbounded cache, and CPU spikes during batch jobs. Use controlled test load; never intentionally trigger deadlocks or OOMs in production.

**Task A — Thread dumps:**

1. Verify the target PID/Pod and access permissions.
2. Capture three thread dumps 5–10 seconds apart during slow requests; if using virtual threads, also capture `Thread.dump_to_file`.
3. Identify at least two repeating stacks, their states, involved locks or I/O points, and why the hypothesis requires corroboration from metrics/traces.

**Task B — Heap dump:**

1. Verify disk quota and heap usage, plus write permissions on `/diagnostics` or `/srv/diagnostics`.
2. Capture an HPROF in staging, record its checksum, and transfer it to an authorized analysis machine.
3. Open it in MAT, record the `retained size` of the suspect group and its GC roots, and propose how to validate cache TTL/eviction.

**Task C — JFR:**

1. Record a 2-minute `profile` under test load and download the `.jfr` file.
2. Using `jfr summary` and JMC, identify three populated event types, one CPU hotspot, and correlations with p95 latency/GC.
3. Re-run after fixing under identical load and compare CPU, latency, allocations, and GC time; never draw conclusions from a single short sample.

**Completion criteria:** all three artifacts (thread text/JSON, HPROF, and JFR) with provenance metadata and checksums; documented impact of each command, distinction between heap OOME and `OOMKilled`, evidence-backed findings, restricted file storage, and a post-investigation deletion plan.

## References

- [Oracle JDK 21: `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — syntax, impact, and options for `Thread.print`, `GC.heap_dump`, and `JFR.start/dump/stop`.
- [Oracle JDK 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — `Thread.dump_to_file` and virtual thread JFR events.
- [Oracle JDK 21: `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html) — `summary`, `print`, and `view` for recordings.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Pod debugging and ephemeral containers.
- [Kubernetes: Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — conditions and limitations of debug containers.
- [Alibaba Cloud: Integrate ECS with CloudMonitor](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/monitor-alibaba-cloud-ecs-instances-in-cloudmonitor) — ECS monitoring, log integration, and metrics.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — analyzing retained heap, dominator trees, and GC roots.
