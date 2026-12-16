# Capturing Thread Dumps, Heap Dumps, or Infrastructure Logs When Needed

## Learning Objectives

After this lesson, learners can:

- Select the right type of evidence based on incident symptoms and hypotheses.
- Capture thread dumps to investigate hung requests, deadlocks, or thread contention.
- Capture heap dumps when locating memory-retaining objects or investigating heap exhaustion risks.
- Collect infrastructure logs and events to identify restarts, OOM kills, evictions, node failures, or resource limits.
- Synchronize timestamps, version identifiers, and correlation IDs to align evidence across sources.
- Protect sensitive data, limit capture impact, and archive evidence sufficient to reproduce conclusions.

## 1. Why Selecting the Right Evidence Matters

In reliability testing, metrics typically tell **what is worsening**: rising latency, rising error rates, memory approaching limits, or abnormal restart counts. Logs and traces help locate involved requests, dependencies, or components. When those sources do not yet explain the root cause, internal process state or infrastructure-level evidence may be required.

The three evidence types in this lesson answer different questions:

- **Thread dump** captures a process's threads at a moment in time, including states, stack traces, and lock info depending on the runtime. It is useful for hung requests, long thread waits, suspected deadlocks, or thread pool exhaustion.
- **Heap dump** captures a snapshot of objects on the heap at collection time. It is useful when heap memory grows abnormally, object leaks are suspected, or you must identify what holds references preventing collection.
- **Infrastructure logs and events** capture container, pod, node, OS, scheduler, and deployment platform activity. They are useful when processes restart, get killed, are evicted, run out of resources, or lose connectivity at the infrastructure layer.

No single evidence type proves the entire cause on its own. A thread dump shows where threads are waiting but may not explain why a dependency stopped responding. A heap dump reveals reference graphs but must be paired with memory growth rate and occurrence timestamps. An `OOMKilled` event shows a container was terminated for exceeding memory limits, without identifying which object or component consumed the memory.

Therefore, start from symptoms, hypotheses, and timelines. Collect low-impact data first, then gather higher-overhead artifacts if needed.

## 2. Selecting Evidence by Symptom

| Symptom | Evidence to Collect First | When to Collect More |
| --- | --- | --- |
| Requests slow or hung, in-flight count climbing | Latency metrics, per-request logs, traces, and several thread dumps seconds apart | Heap dump if memory also grows; dependency logs if stacks show I/O or RPC waits. |
| Sustained high CPU | Per-process/container CPU metrics, traces, and multiple thread dumps | CPU profile if separating compute loops from contention or background tasks. A single thread dump is only a snapshot. |
| Suspected deadlock or long-held locks | Multiple thread dumps including lock details and lock-owning threads | Transaction logs and traces to link blocked threads to business requests or tasks. |
| Heap growing steadily or near threshold | Heap metrics, GC logs, and load history | Heap dump while process remains stable enough and disk space/capture window allow. |
| Container restarts or exits abruptly | Container status, pod events, previous-run logs, exit codes, and node events | Heap dump only if process still runs or automatic pre-exit dumps were preconfigured. |
| Pod evicted, node resource shortage, or CPU throttled | Pod/node events, resource metrics, runtime and kernel logs | Thread dump if process is alive and symptoms show waiting threads; heap dump if separate heap pressure appears. |
| Network errors or flaky dependencies | Application and infra logs, distributed traces, connection metrics, network events | Thread dump if requests pile up due to threads stuck in network calls or pool exhaustion. |

A practical rule of thumb: thread dumps answer “what are the threads doing?”, heap dumps answer “which objects occupy and retain the heap?”, and infrastructure logs answer “what did the platform do to the process and resources?”

## 3. Capturing Thread Dumps

### 3.1 When Thread Dumps Are Needed

Capture thread dumps when there is evidence of hung requests, exhausted thread pools, abnormal latency spikes, lock contention, or suspected deadlocks. For Java services, a thread dump typically displays thread names, states such as `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, stack traces, and partial lock info.

Do not draw conclusions from state names alone:

- `RUNNABLE` does not always mean a thread is burning CPU; cross-check CPU usage and stack traces.
- `BLOCKED` typically indicates waiting to acquire a monitor lock. Check which thread holds the lock and whether other threads wait on the same lock.
- `WAITING` or `TIMED_WAITING` can be normal for workers waiting on queues, timers, or sync conditions. It is suspicious only when counts, wait durations, or stacks mismatch workload.

### 3.2 Taking Multiple Samples to Observe Progression

A single dump reflects one instant. When investigating hung requests or high CPU, capture a small set of samples a few seconds apart during the incident window. Compare stack traces across samples to spot stuck threads, threads waiting on the same lock, threads continuously executing one code path, or state transitions.

With HotSpot JVM, you can use `jcmd`:

```bash
# Identify the JVM PID in the environment under investigation
jcmd -l

# Write thread dump with lock details to a file
jcmd <PID> Thread.print -l > /secure/diagnostics/thread-01.txt

# Capture an additional sample shortly after for comparison
jcmd <PID> Thread.print -l > /secure/diagnostics/thread-02.txt
```

If `jcmd` is unavailable, `jstack -l <PID>` can be used if compatible JDK tools exist. On Linux, sending `SIGQUIT` (typically `kill -3 <PID>`) can instruct HotSpot to write a thread dump to the process output stream. Know where the runtime collects stdout/stderr before using this method.

Containerized environment considerations:

- Identify the correct PID inside the container's PID namespace; host PIDs may differ from PIDs visible inside the container.
- Attach tools typically require matching user permissions with the target process and attach mechanisms enabled.
- Some minimal runtime images omit JDK tools. Prepare compatible diagnostic workflows operationally rather than ad-hoc installing packages into failing containers.
- Record the timestamp of each sample. Do not sample too frequently if capture adds noticeable overhead.

### 3.3 Reading and Correlating Thread Dumps

When analyzing, look for:

1. Multiple request threads paused at the same dependency call or identical code block.
2. Multiple threads in `BLOCKED` state on the same monitor; identify the lock owner and its stack trace.
3. Worker pools out of available threads while request queues keep growing.
4. Identical threads holding unchanged stacks across multiple samples while metrics show hung requests.
5. Runtime-detected deadlocks; use lock and thread metadata to trace the wait cycle.

Correlate thread dumps with traces, logs, and metrics from the same timestamp. If stacks pause on HTTP calls, check timeouts, active connections, network errors, and target service health. If threads wait on internal locks, inspect code sections holding locks too long, lock acquisition order, and lock-holding tasks.

## 4. Capturing Heap Dumps

### 4.1 When Heap Dumps Are Needed

Heap dumps fit cases where metrics show heap climbing across GC cycles, frequent `OutOfMemoryError` exceptions, abnormal object or collection counts, or suspected caches, listeners, or data structures retaining references longer than expected.

Before taking a dump, distinguish heap from off-heap memory and container memory. A container can be OOM-killed due to direct buffers, native memory, thread stacks, or total RSS exceeding limits even when Java heap never hits `-Xmx`. In such cases, a heap dump will not explain total consumption; combine RSS metrics, cgroup limits, thread counts, and kernel/runtime logs.

### 4.2 Taking Controlled Heap Dumps

On HotSpot JVM, a common command is:

```bash
jcmd <PID> GC.heap_dump /secure/diagnostics/heap-incident-01.hprof
```

The path must reside on a volume with sufficient space and protected access controls. You can preconfigure the JVM at startup to capture dumps on `OutOfMemoryError`:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
```

Automatic capture helps only if the directory exists, is writable, and has free disk space when the error hits. Verify paths and storage capacity before running tests.

Heap dumps can be very large, generate heavy I/O, and pause or degrade the application during capture. Therefore:

- Prefer test environments or approved windows if issues are reproducible.
- Before capturing, check free disk space, quotas, volume type, and retention duration.
- If the service sits right near OOM, evaluate whether taking a dump could worsen stability.
- Capture only as many dumps as needed to test the hypothesis. Repeated dumps can fill disks.
- Monitor metrics and service health during capture; stop per runbook if impact breaches limits.

### 4.3 Analyzing and Verifying Hypotheses

In a compatible heap analysis tool, inspect class histograms, object counts, retained sizes, dominator trees, and reference retention paths. Focus on concrete questions, such as:

- Which collections grow over time and retain unneeded objects?
- Do caches enforce size bounds or time-to-live limits?
- Are listeners, callbacks, sessions, or tasks retained after completion?
- Are large duplicate data structures created within a single processing path?
- Does heap growth scale with incoming load or keep climbing after load stabilizes?

A heap dump is a point-in-time snapshot. To substantiate conclusions, correlate with pre- and post-GC heap metrics, GC logs, traffic, in-flight request counts, and release timestamps. Do not declare a “memory leak” solely because a class has many instances; prove objects are retained past expected lifetimes or usage grows unbounded.

## 5. Collecting Infrastructure Logs and Events

Infrastructure logs show what occurred outside application logic: container restarts, pod evictions, node resource exhaustion, probe failures, full volumes, or kernel process kills. For reliability incidents, capture logs from both the current run and the immediately preceding run if supported by the platform.

### 5.1 Kubernetes and Containers

The commands below illustrate reading data in a cluster where the operator holds proper permissions:

```bash
# Logs from the current container with timestamps
kubectl logs -n <NAMESPACE> <POD> -c <CONTAINER> --timestamps --since=30m

# Logs from the previous container instance if it restarted
kubectl logs -n <NAMESPACE> <POD> -c <CONTAINER> --previous --timestamps

# Status, restart count, termination reason, and pod events
kubectl describe pod -n <NAMESPACE> <POD>

# Recent events in the namespace
kubectl get events -n <NAMESPACE> --sort-by=.lastTimestamp

# Resource status and conditions of the node hosting the pod
kubectl describe node <NODE>
```

In the output, inspect `OOMKilled`, exit codes, restart counts, `Evicted`, `FailedScheduling`, probe failures, volume mount errors, image pull errors, and node conditions like `MemoryPressure` or `DiskPressure`. `kubectl logs --previous` retrieves previous container logs only if the runtime still retains them; older logs may have been rotated or garbage-collected.

### 5.2 Linux and Bare-Metal/VM Services

Depending on system configuration, retrieve service logs and kernel messages across the incident window:

```bash
# Service logs across a time window
journalctl -u <SERVICE> --since "2026-12-10 02:00:00 UTC" --until "2026-12-10 02:30:00 UTC"

# Search for OOM messages or kernel-killed processes
dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
```

Service names, access permissions, and time formats depend on the OS. On some systems, kernel logs route to journald or centralized logging platforms; `dmesg` may require elevated privileges or retain insufficient history. Use the official log sources configured for that environment.

### 5.3 Fields to Record

When collecting infrastructure logs, capture at minimum:

- Namespace, pod, container, node, hostname, and workload identifier.
- Start/end timestamps, timezone, and time source.
- Restart count, exit code, termination reason, and probe status.
- CPU/memory requests and limits, actual usage, throttling, disk pressure, and volume capacity.
- Image version, deployment revision, and relevant configuration.
- Events covering scheduling, eviction, network, volumes, autoscaling, or node changes.

Application logs, infrastructure logs, and metrics must join by identical instance and time range. Saving only current pod logs after replacement can lose decisive evidence from the terminated instance.

## 6. Incident Evidence Collection Workflow

Follow a concise, repeatable process with clear ownership:

1. **Record symptoms.** Log incident ID, affected business flows, start timestamp, user scope, breached SLIs, and involved instances.
2. **Form testable hypotheses.** Examples: thread pool exhausted due to slow payment dependency; heap growing due to unbounded cache; container OOM-killed because total RSS breached memory limit.
3. **Capture low-impact data first.** Save metrics, traces, application logs, pod/container status, and infrastructure events within the same window.
4. **Select supplemental artifacts.** Capture thread dumps to inspect thread states; capture heap dumps if object retention must be inspected and overhead is acceptable; collect node/kernel logs when resource or platform causes are suspected.
5. **Record artifact metadata.** Document who collected it, UTC timestamp, host/pod, PID, application version, tool and tool version, command or config, file size, and checksum.
6. **Verify integrity.** Confirm files exist, have reasonable sizes, open cleanly in analysis tools, and keep unchanged checksums after transfer.
7. **Correlate and conclude.** Align artifacts with metrics, traces, logs, and deployment milestones; state clearly whether hypotheses were confirmed, refuted, or lacked evidence.
8. **Archive with access controls.** Store originals in approved diagnostic storage, set retention limits, and grant access only to analysts who need it.

A simple manifest per capture can follow this structure:

```yaml
incident_id: REL-2026-014
captured_at: "2026-12-10T02:14:30Z"
service: checkout-api
environment: staging
workload:
  namespace: checkout
  pod: checkout-api-7d9c-example
  container: app
  node: worker-03
artifact:
  type: thread-dump
  file: thread-01.txt
  sha256: "<sha256-after-capture>"
  size_bytes: 123456
capture:
  tool: jcmd
  command: "jcmd <PID> Thread.print -l"
  reason: "p99 latency increased and request workers were saturated"
application:
  version: "<image-digest-or-release>"
```

Values above illustrate structure only; populate real environment identifiers and values. Manifests tell others where an artifact came from, when it was created, and which events it correlates with.

## 7. Protecting Data and Limiting Capture Impact

Thread dumps, heap dumps, and logs can contain sensitive data. Thread stacks can expose parameters or account names; heap dumps can contain tokens, sessions, request bodies, personal information, and business data; logs can carry headers, queries, or credentials.

Before collecting and sharing:

- Collect only within authorized systems and environments.
- Use dedicated diagnostic directories or buckets with least-privilege access and encryption in transit/at rest.
- Never attach heap dumps or raw logs to public tickets, broad group chats, or source repositories.
- Retain controlled originals to preserve evidence integrity; generate sanitized/redacted copies when broader sharing is needed.
- Set retention periods and purge per organizational data policies once investigation ends.
- Never capture heap dumps in production out of curiosity. Require a hypothesis, rationale, impact assessment, and accountable owner.
- Verify free disk space and paths before writing. Large dumps can fill volumes, halt logging, or worsen application degradation.

In fault injection testing, predefine stop criteria: maximum latency/error thresholds, CPU/memory bounds, disk capacity, restart counts, and maximum blast radius. If limits are exceeded, stop fault injection and run recovery steps. Never let evidence capture become a secondary cause of service instability.

## 8. Investigation Example: Rising p99 and Repeated Pod Restarts

Suppose an order processing service experiences high p99 latency, growing queued requests, and several pod restarts. Proceed in order:

1. Record when p99 began rising, affected pods, deployment version, and restart counts. Save CPU, memory, heap, GC, request concurrency, and queue depth metrics.
2. Pull application logs and `kubectl describe pod`; inspect termination reasons. If `OOMKilled`, pull previous container logs and node events to distinguish memory limit hits from node pressure.
3. For surviving pods, take several thread dumps seconds apart. If multiple workers wait on the same dependency call, align stacks with traces and metrics for that dependency.
4. If heap grows steadily across GC cycles and processes remain stable enough, check disk capacity and take a heap dump within an approved window. Analyze retained sizes and retention paths to locate holding structures.
5. Align all data against release timestamps, config changes, traffic shifts, and infrastructure events. Determine whether restarts stemmed from heap OOM, native/container memory, failed probes, or node pressure.
6. After applying fixes in an appropriate environment, rerun load and failure scenarios. Verify p99, error rates, memory trends, restart counts, and business invariants return to targets.

If the kernel terminated the container before a heap dump could be taken, do not assume heap state can be reconstructed from logs. Rely on metrics, GC logs, previous-run logs, events, and preconfigured automatic dump settings. That is why preparing dump paths, write permissions, and disk space upfront is part of reliability test design.

## 9. Common Mistakes When Collecting Evidence

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Taking only one thread dump | Cannot separate transient states from long-stuck threads. | Take multiple appropriately spaced samples and compare stacks. |
| Treating every `RUNNABLE` thread as CPU-bound | Can misdiagnose threads blocked on OS resources or I/O. | Cross-check stacks, per-thread CPU, and multiple samples. |
| Taking a heap dump when disk is nearly full | Can fill volumes and further disrupt services/logging. | Check free space, quotas, permissions, and impact before dumping. |
| Using heap dumps to explain all OOM kills | Misses native memory, direct buffers, thread stacks, or container limits. | Cross-check heap, RSS, cgroup limits, thread counts, and kernel logs. |
| Pulling only current container logs after restart | Loses prior instance logs and termination causes. | Capture `--previous`, pod events, exit codes, and node logs while available. |
| Omitting timestamps or instance IDs | Artifacts cannot align with traces, metrics, and releases. | Record UTC, pod/container/node, PID, release, and incident ID in manifests. |
| Sharing raw dumps in uncontrolled locations | Risks exposing tokens, sessions, or user data. | Archive controlled originals and share only properly redacted versions. |

## 10. Pre-Closure Investigation Checklist

- [ ] Symptoms, hypotheses, incident ID, and time window are documented.
- [ ] Artifacts match hypotheses and capture impact was assessed.
- [ ] Thread dumps contain multiple samples when analyzing sustained states.
- [ ] Heap dumps are captured only with clear rationale, disk space, and storage permissions.
- [ ] Current and previous container logs, pod/node events, or OS logs were collected where relevant.
- [ ] Timestamp, timezone, instance, PID, app version, and capture tool are recorded.
- [ ] Files passed size, readability, and checksum checks.
- [ ] Evidence is correlated with metrics, traces, logs, and deployment milestones.
- [ ] Sensitive data is protected; access controls and retention periods are set.
- [ ] Post-remediation testing verified SLIs, service health, and business invariants.

## Conclusion

Thread dumps, heap dumps, and infrastructure logs complement metrics, application logs, and traces. Choosing the right artifact per symptom narrows down root causes: inspect thread states when requests hang, inspect heap-retaining objects when memory climbs, and inspect platform events and logs when processes restart or exhaust resources. Controlled collection, metadata recording, and sensitive-data protection make investigation results verifiable, reproducible, and usable as reliability evidence.
