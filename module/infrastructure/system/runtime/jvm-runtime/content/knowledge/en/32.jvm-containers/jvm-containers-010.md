# Collecting Evidence When a Container Process Stops or Restarts

When a Java process in a container stops or restarts, the first visible sign is often only a final log line, an exit code, or an incremented restart count. Those facts alone are insufficient to explain what happened. The process may have exited on its own, the JVM may have thrown an error, the kernel OOM killer may have sent `SIGKILL`, kubelet may have restarted it due to a probe, a Deployment may have replaced the pod, the node may have shut down, or the runtime may have failed.

Reliable investigation requires gathering evidence across multiple independent layers:

- **Application and JVM:** startup/shutdown logs, exceptions, GC logs, JFR, heap dumps, and fatal error logs.
- **Container runtime:** container ID, exit code, signal, state, restart count, image digest, and runtime events.
- **Orchestrator:** Pod status, previous container state, events, probe failures, rollouts, evictions, and termination timeline.
- **Kernel/cgroup/node:** memory pressure, OOM events, CPU throttling, PID limits, kernel logs, and node conditions.
- **External observability infrastructure:** centralized logs, metrics, traces, audit events, and artifacts stored outside the container filesystem.

The critical point is that evidence must outlive the failing process. When a container is deleted or a process receives `SIGKILL`, data living only in memory, ephemeral filesystems, or an internal JFR repository can vanish. Therefore, collection and persistence mechanisms must be prepared before an incident occurs.

This lesson walks through identifying the exact process instance, designing an evidence pipeline, collecting container logs and state, persisting JVM data, capturing kernel/cgroup evidence, building a timeline, and executing a post-restart runbook.

## 1. What Questions Must Evidence Answer?

The goal of evidence collection is not merely knowing that a process stopped. It must answer:

1. Which process stopped: what are the PID, container ID, pod UID, and instance start time?
2. Who requested or performed the stop: the JVM, application, kernel, container runtime, kubelet, operator, or node supervisor?
3. How did the process terminate: normal exit, Java exception, fatal VM error, signal, or force kill?
4. When did the event occur: startup, warm-up, traffic spike, GC pause, probe failure, rollout, or node pressure?
5. Which resources changed before termination: heap, RSS, cgroup memory, CPU, threads/PIDs, file descriptors, or disk?
6. Were any requests or messages mid-flight?
7. What evidence is missing, and which source can provide it?
8. Is the cause confirmed or still a hypothesis?

### 1.1. Distinguishing Events, Symptoms, and Conclusions

| Type | Example | Value |
|---|---|---|
| Direct event | JVM logs `OutOfMemoryError`; kernel log records `Killed process`; Kubernetes reports `OOMKilled` | Strong evidence of what happened |
| Symptom | Exit code 137; restart count rises; logs end abruptly | Suggests investigation direction but insufficient for conclusion |
| Correlation | RSS rises before restart; latency climbs at the same timestamp | Suggests relationship needing verification |
| Hypothesis | Native memory leak pushed cgroup over limit | Requires additional evidence to confirm |
| Conclusion | cgroup `oom_kill` rises, kernel log confirms PID killed, memory peak hits limit | Supported by multiple independent sources |

Do not elevate a symptom into a conclusion. For instance, exit code 137 commonly represents `SIGKILL`, yet the signal may have been sent by the kernel, an operator, or a supervisor. Inspect runtime state, cgroup counters, and node logs.

### 1.2. An Incident Can Have Multiple Sequential Causes

Example:
1. Native buffer usage increases.
2. Cgroup memory nears `memory.max`.
3. Kernel reclaim drives latency upward.
4. Liveness probe times out.
5. Kubelet restarts the container.
6. The new container starts up yet still encounters memory pressure.

In this chain, the probe failure is the immediate trigger of the restart, while memory pressure may be the underlying cause. Evidence must preserve the full timeline to avoid fixing the wrong layer.

## 2. Identifying the Exact Process Instance

A PID is not a durable identifier. PIDs can be reused after a process exits. Container restarts typically create a new container ID; a Pod may keep the same name while having a different UID or container instance.

### 2.1. Identifiers to Record

| Identifier | Meaning |
|---|---|
| Service/application name | Logical service |
| Deployment/StatefulSet/Job | Workload controller |
| Namespace | Kubernetes scope |
| Pod name and pod UID | Name and identity of a pod instance |
| Container name and container ID | Container within the pod and specific instance |
| Image digest | Actual image artifact executed |
| Host/node name and node UID | Machine running the container |
| Container PID and host PID | Namespaced PID and host PID if available |
| Process start time | Creation timestamp of the specific process |
| JVM runtime version | Vendor, feature version, patch/build |
| Application build/version | Git SHA or artifact version |
| Restart count | Number of container restarts in the pod lifecycle |

Do not save only the pod name. A pod can restart a container many times while the pod name stays unchanged. Container ID and `startedAt` distinguish separate runs.

### 2.2. Attaching Instance Identity to Logs

Every log record should carry filterable fields:
- `service`
- `environment`
- `namespace`
- `pod`
- `pod_uid`
- `container`
- `container_id`
- `node`
- `process_id`
- `process_start_time`
- `application_version`
- `image_digest`
- `jdk_vendor`
- `jdk_version`

You do not need to repeat every field inside every message if the log collector enriches metadata. However, ensure every record can be linked back to the exact process/container instance.

### 2.3. PID Namespace and Host PID

Inside a container, PID 1 is typically the first process in the PID namespace. Java may run as PID 1 or as a child process of an entrypoint wrapper.

On the host, the same process may have a different PID. When collecting kernel logs or core dumps, identify the exact host PID and container ID. Avoid correlating a kernel log line to a container PID without verifying namespace mapping.

If a shell wrapper does not use `exec`, the shell may be PID 1 with the JVM as a child. That affects signal forwarding, exit codes, and how the runtime tracks the primary process.

## 3. Preparing an Evidence Pipeline Before Incidents

The most valuable evidence is often lost when the process dies. Design the pipeline so data flows outside the container continuously.

### 3.1. Logging to stdout/stderr

In containers, the common pattern is writing application logs to stdout/stderr for collection by the runtime or node agent. Avoid writing logs solely to the container's writable filesystem layer.

Principles:
- Logs carry explicit timestamps and timezones.
- Use structured logging whenever possible.
- Use appropriate levels and avoid logging full sensitive payloads.
- Log startup markers and shutdown markers.
- Log full exceptions, preserving the cause chain.
- Log duration of each startup/shutdown phase.
- Ensure the log collector has suitable buffering and retry policies.
- Configure retention, quotas, and alerts when the logging pipeline stalls.

If a process receives `SIGKILL`, unflushed buffers may be lost. Log important events early, configure loggers appropriately, and do not treat a single final line as the sole evidence.

### 3.2. Centralized Logging and Node-Level Collection

A log collector running outside the JVM can continue collecting after the Java process dies. Depending on the environment, this may be:
- Container runtime logging driver.
- Node agent or DaemonSet.
- Log forwarder.
- Sidecar collector.
- Platform-managed logging service.

A sidecar can also be stopped along with the pod or node. For critical incidents, know whether collector buffers and retries survive outside the container lifecycle.

### 3.3. Metrics Must Be Scraped Continuously

Collect metrics periodically to preserve baseline and peaks:
- Container memory usage, working set, limit, and peak.
- CPU usage, throttling, and quota.
- Restart count, exit reasons, and probe failures.
- Heap used/committed/max.
- GC pauses and allocation rate.
- Metaspace, direct buffer pools, and thread counts.
- Request rate, in-flight requests, latency, and error rate.
- Queue depth, connection pools, and downstream latency.

If metrics are checked only after a restart, pre-incident state is already gone. Store time series off the node/container with sufficient retention for investigation.

### 3.4. Storing Artifacts Outside the Container

Large artifacts such as heap dumps, JFR, core dumps, and `hs_err_pid` logs should be written to volumes or storage with appropriate lifecycles:
- Persistent volume.
- Object storage via uploader/agent.
- Node-level artifact directory with retention.
- Dedicated diagnostic volume with quota.

Do not store solely in the container writable layer if the container can be deleted. Ensure the process user has write permissions, sufficient space exists, and artifacts are tagged with the exact instance identity.

## 4. Synchronizing Timestamps and Timelines

An incident typically involves data from the JVM, kernel, container runtime, kubelet, control plane, and monitoring. If timestamps are misaligned, event ordering can be misread.

### 4.1. Record Both Wall Clock and Monotonic Duration

Wall clock links across systems:
- UTC timestamp.
- Standardized timezone.
- Clock synchronization status.
- Process/container start time.

Monotonic clock measures duration within a process:
- Startup phase duration.
- Warm-up duration.
- Request duration.
- Shutdown phase duration.

Do not use `System.currentTimeMillis` to measure elapsed time if the clock can step. Use `System.nanoTime` for intra-process durations.

### 4.2. Do Not Mix Uptime and Wall-Clock Timestamps

GC logs may record time and uptime; JFR records timestamps relative to the recording; application logs use wall clock; kernel logs have their own format. When analyzing:
1. Identify the timezone of each source.
2. Record the JVM start timestamp.
3. Convert uptime to wall clock using the process start timestamp.
4. Check clock skew between nodes and the control plane.
5. Preserve raw timestamps alongside normalized timestamps.

### 4.3. Sample Timeline

| UTC Time | Source | Event |
|---|---|---|
| 10:00:00 | Application | JVM instance starts |
| 10:00:12 | Application | Readiness turns true |
| 10:04:30 | Metrics | Cgroup memory climbs rapidly |
| 10:04:42 | Kernel/cgroup | `memory.max` and `oom` counters change |
| 10:04:43 | Runtime | Container terminates |
| 10:04:44 | Kubernetes | `LastState` records termination |
| 10:04:50 | Kubernetes | New container starts |
| 10:05:08 | Application | New instance readiness true |

This table is illustrative only. In a real investigation, each milestone needs a specific source and identity.

## 5. Collecting Evidence from the JVM

The JVM can provide rich data while alive or when it detects an error itself. However, not every mechanism runs if the kernel sends `SIGKILL`.

### 5.1. Application Startup and Shutdown Markers

Log milestones:
- JVM/application process started.
- Application `main` entered.
- Framework initialization completed.
- Listener opened.
- Dependency connections ready.
- Warm-up completed.
- Readiness changed.
- `SIGTERM` received.
- Drain started/completed.
- Shutdown hooks started/completed.
- Process exit.

Each marker should log process instance ID and duration. In shutdown hooks, log immediately at entry and after each cleanup step; a single "shutdown started" line does not prove cleanup finished.

### 5.2. Heap Dump When JVM Throws OOME

You can configure:

~~~shell
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics/heap
~~~

This mechanism helps when the JVM throws `OutOfMemoryError` and HotSpot can produce a heap dump. It does not execute when the process receives `SIGKILL` before the JVM handles OOME.

Prepare:
- Volume with sufficient capacity.
- Existing and writable directory.
- Artifact naming that distinguishes instances.
- Retention and upload policy.
- Restricted access permissions because heap dumps can contain sensitive data.
- Disk pressure monitoring so dumps do not fill volumes.

Heap dumps can be very large. Do not generate dumps continuously during a restart loop; consider controlled sampling/triggers and keep representative artifacts.

### 5.3. Fatal Error Log

Set the path:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

HotSpot can write an `hs_err_pid` log on a fatal VM error or native crash. This file can contain:
- Signal or exception.
- Problematic frame.
- Native and Java stacks.
- Loaded libraries.
- JVM flags and runtime version.
- OS/CPU information.
- Thread states and memory summary depending on the case.

An OOM killer `SIGKILL` is not a fatal error handled by the JVM; do not expect an `hs_err_pid` log to always appear.

### 5.4. GC Unified Logging

On JDK 9 and newer, enable rotating logs:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc-%t.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Verify syntax and tags on the target JDK with:

~~~shell
java -Xlog:help -version
~~~

GC logs help determine:
- Heap occupancy before/after collection.
- GC cause and type.
- Pause duration.
- Concurrent phase duration.
- Safepoint synchronization.
- When memory pressure increased.

Log files must sit on a persistent volume or be shipped externally. If written only inside the container filesystem, artifacts can vanish when the container is deleted.

### 5.5. Native Memory Tracking

Enable NMT at JVM startup:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

While the process is alive:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT can help categorize HotSpot-managed native memory such as `Thread`, `Class`, `Code`, `GC`, and `Internal`. It does not cover all JNI or third-party native library allocations and does not equal cgroup memory.

Full NMT cannot be enabled retroactively after the process is running. If native memory evidence is needed, enable it at startup and save baselines/diffs periodically.

### 5.6. JFR and Continuous Recording

JFR can record GC, allocation, compilation, threads, CPU, and custom application events. Example enabling recording at JVM startup:

~~~shell
-XX:StartFlightRecording=name=container-runtime,settings=profile,disk=true,maxage=30m,maxsize=512m,filename=/diagnostics/runtime.jfr
~~~

Actual configuration must be verified on the target JDK. While the process is alive, you can run:

~~~shell
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=container-runtime filename=/diagnostics/runtime-snapshot.jfr
~~~

JFR helps inspect trends prior to a restart if recordings are stored and dumped to a persistent volume. However:
- `SIGKILL` can prevent the JVM from closing the recording or executing `dumponexit`.
- Recordings held only inside the process's internal repository may be lost when the process dies.
- High-frequency lifecycle events can grow files rapidly.
- JFR does not replace external metrics and platform events.

For critical incidents, consider periodic dumps or an external trigger to capture snapshots on alerts before the process is terminated.

### 5.7. Thread Dumps Before Process Termination

While the process is still responsive, you can capture:

~~~shell
jcmd <pid> Thread.print
jcmd <pid> Thread.dump_to_file -format=json /diagnostics/threads.json
~~~

Thread dumps help identify:
- Deadlocks or lock contention.
- Thread pool exhaustion.
- Blocked I/O.
- Virtual-thread backlogs.
- Hung shutdown hooks.
- Stalled workers.

A thread dump is a snapshot. Capture several snapshots briefly apart when suspecting a hang to see whether stacks make progress. Avoid generating excessive dumps during a restart loop.

## 6. Container Runtime: State and Events

The container runtime is a crucial evidence source because it observes process lifecycle from outside the JVM.

### 6.1. Docker inspect

Retrieve status:

~~~shell
docker inspect <container-id>
~~~

Fields to save:
- `Id`.
- `Image` and image digest if exposed by the runtime.
- `State.Status`.
- `State.Running`.
- `State.ExitCode`.
- `State.OOMKilled`.
- `State.Error`.
- `State.StartedAt`.
- `State.FinishedAt`.
- `RestartCount`.
- `HostConfig` memory settings.
- `Config.Entrypoint` and `Config.Cmd`.

Save output before the container is removed. Once removed, `inspect` may no longer return metadata for that instance.

### 6.2. Docker Logs and Previous Run Logs

~~~shell
docker logs --timestamps <container-id>
~~~

With restart policies, identify both new and old container IDs. Logging drivers may retain output separately from container lifecycle; retention and rotation policies determine whether data persists or is lost.

Do not inspect only the new container's logs. The incident often resides in the previous instance's logs.

### 6.3. Docker Events

~~~shell
docker events --since 30m --until 0s
~~~

Events help identify:
- Container die/start/restart.
- OOM events if emitted by the runtime.
- Stop/kill signals.
- Image pulls and creates.
- Network or volume lifecycle.

Event history is not long-term storage. Forward runtime events to a centralized logging/audit system.

### 6.4. Other Container Runtimes

In Kubernetes, the runtime may be `containerd` or CRI-O. Tools such as `crictl` and runtime logs can help during node-level investigation. Syntax and access depend on the environment; node access or operational privileges are usually required.

Do not assume the Docker CLI exists on Kubernetes nodes. Use the tools and APIs of the actual runtime.

## 7. Kubernetes: Pod Status, Previous Logs, and Events

Kubernetes holds multiple sources of information about the prior container and why the pod changed state.

### 7.1. Save Pod YAML and Describe Output

~~~shell
kubectl get pod <pod> -n <namespace> -o yaml
kubectl describe pod <pod> -n <namespace>
~~~

Fields to inspect:
- `metadata.uid`.
- `metadata.creationTimestamp`.
- `spec.nodeName`.
- Container image and resources.
- Startup/readiness/liveness probes.
- `terminationGracePeriodSeconds`.
- `status.containerStatuses`.
- `restartCount`.
- `state` and `lastState`.
- `reason`, `exitCode`, `signal`, `startedAt`, `finishedAt`.
- `containerID` and `imageID`.

Save both YAML and `describe` output immediately after the incident. A pod may be deleted or replaced, making later retrieval harder.

### 7.2. Previous Container Logs

~~~shell
kubectl logs <pod> -n <namespace> -c <container> --previous --timestamps
~~~

The `--previous` flag retrieves logs from the previous container instance in the same pod if still retained by the runtime. If the pod was replaced with a new pod UID or container logs were rotated/cleaned up, data may no longer be present.

Capture logs promptly after a restart, before subsequent restarts overwrite or lose track of the instance under investigation.

### 7.3. Pod Events and Namespace Events

~~~shell
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe pod <pod> -n <namespace>
~~~

Look for:
- `BackOff`.
- `Killing`.
- `Unhealthy`.
- `Liveness probe failed`.
- `Startup probe failed`.
- `OOMKilled` or memory-related messages.
- `Evicted`.
- `FailedScheduling`.
- `NodeNotReady`.
- `Preempting` or disruption-related events.
- Rollouts, scale-downs, and deletions.

Events have finite retention and may be aggregated. Forward events to a centralized store if long-term investigation is needed.

### 7.4. Node Conditions and Node Events

~~~shell
kubectl describe node <node>
kubectl get node <node> -o yaml
~~~

Inspect:
- `MemoryPressure`.
- `DiskPressure`.
- `PIDPressure`.
- `Ready` condition.
- Node shutdown/maintenance events.
- Kubelet status.
- Allocatable resources.
- Node capacity and taints.

A pod may be evicted due to node pressure without the container suffering a cgroup OOM kill. Check both the pod reason and the node timeline.

### 7.5. Probe Failures

If kubelet restarts due to liveness/startup probes:
- Save the `Unhealthy` event.
- Save probe configuration.
- Inspect `timeoutSeconds`, `periodSeconds`, `failureThreshold`.
- Correlate with GC pauses, CPU throttling, and request latency.
- Check whether the health endpoint depends on remote services.

Readiness failure usually only stops traffic to the pod; sufficient liveness/startup failures can restart the container. Do not lump all probe failures into one category.

### 7.6. Rollouts and Operator Actions

Inspect Deployment/StatefulSet history and audit events:
- New rollouts.
- Scale-downs.
- Pod deletions.
- Node drains.
- Manual restarts.
- Controller reconciliation.
- Admission policies or automation replacing pods.

Kubernetes Events are not a complete audit log. To determine which user or controller triggered an action, inspect API server or platform control-plane audit logs.

## 8. Linux Kernel and Cgroup Evidence

When suspecting a process was killed due to memory pressure, gather evidence from the kernel and cgroups.

### 8.1. Kernel Logs

On a Linux node:

~~~shell
journalctl -k --since "30 minutes ago"
dmesg -T
~~~

Look for:
- `Out of memory`.
- `Killed process`.
- `Memory cgroup out of memory`.
- PID and process name.
- Cgroup path.
- Memory statistics.
- Node-level OOM or kernel faults.

Containers generally lack permissions to read kernel logs. Collect them on the node or via a platform observability agent.

### 8.2. Cgroup v2 Memory Events

Common files:

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Important counters:
- `high`: times `memory.high` was exceeded.
- `max`: times `memory.max` was hit.
- `oom`: times the cgroup entered OOM condition.
- `oom_kill`: processes terminated by the OOM killer.
- `oom_group_kill`: group kills if supported by the kernel.

Counters are typically cumulative and hierarchical. Capture a baseline or scrape continuously to know whether counters rose during the incident window. Read the process's exact cgroup path, not just the root cgroup.

### 8.3. Cgroup v1

On older systems, the memory controller may use:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

File names and semantics differ from cgroup v2. Identify the version before writing collectors or comparing metrics.

### 8.4. CPU Throttling and PID Limits

Container restarts are not caused solely by memory. Also collect:
- Cgroup CPU usage/throttling counters.
- CPU quota and cpuset.
- `pids.current` and `pids.max` on cgroup v2.
- JVM thread count.
- File descriptor count.
- Disk usage and inode pressure.

CPU throttling can cause liveness probes to time out or shutdowns to fail to finish. PID limits can block the JVM from creating more platform threads. Full disks can prevent logs/JFR/heap dumps from being written.

## 9. Core Dumps and Fatal Crash Artifacts

Certain JVM/native failures can generate core dumps or `hs_err_pid` logs. These are invaluable when a process crashes in native code.

### 9.1. Core Dumps

On Linux, core dumps depend on:
- `ulimit -c`.
- Kernel `core_pattern`.
- `systemd-coredump` or core handler.
- Container runtime and mount namespace.
- Disk quota and write permissions.
- Host security policy.

Check:

~~~shell
ulimit -c
cat /proc/sys/kernel/core_pattern
coredumpctl list
coredumpctl info <PID>
~~~

With `systemd-coredump`, `coredumpctl` can inspect metadata and export core dumps according to operational policy.

Core dumps can be huge and contain all or most of process memory. Protect access permissions, encryption, retention, and secure deletion. Do not enable unbounded core dumps on nodes with small disks.

### 9.2. hs_err_pid Log

Configure `ErrorFile` at JVM startup:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

If HotSpot encounters a fatal error, the file can supply the problematic frame, native stack, loaded libraries, JVM arguments, and environment. Ensure the path sits on a volume that survives restarts.

Not every process termination produces `hs_err_pid`. `SIGKILL`, power loss, or runtime force stops may deny the JVM any opportunity to write the file.

### 9.3. Symbol Files and Binary Provenance

To analyze a core dump/native stack, preserve:
- Exact JDK build.
- Exact application binary.
- Native library binaries.
- Corresponding debug symbols.
- Compiler/build metadata.
- Image digest.
- Dependency versions.

Do not analyze a core dump against a newer binary or updated library and assume the stack is accurate. Artifacts must match the exact image digest and failing process instance.

## 10. Storing and Protecting Diagnostic Artifacts

Heap dumps, core dumps, JFR, and logs can contain sensitive data. Evidence pipelines must balance diagnostic depth with security.

### 10.1. Storage Design

- Use volumes with well-defined lifecycles.
- Separate diagnostic artifacts from the container writable layer.
- Organize directories by service/container ID/process start time.
- Set quotas and disk usage alerts.
- Upload asynchronously to object storage if needed.
- Verify upload success before deleting local copies.
- Set retention by artifact type and incident severity.

### 10.2. Access Control

Restrict who can read:
- Heap dumps.
- Core dumps.
- Thread dumps.
- JFR recordings.
- Application logs.
- Environment/config snapshots.

Files may contain tokens, internal URLs, request metadata, customer data, or buffer contents. Do not paste raw artifacts into public tickets or unauthorized chats.

### 10.3. Integrity and Chain of Custody

For major incidents, record:
- SHA-256 checksum.
- Artifact size.
- Capture timestamp.
- Host/container identity.
- Collector version.
- Source path.
- Upload destination.
- Person or automation performing capture.
- Metadata on any redaction or transformation.

Keep originals read-only when forensic investigation is required. When creating a redacted copy, mark it clearly as derived.

## 11. External Collectors and Sidecars

A killed process cannot collect evidence after dying. External collectors must operate independently of the JVM.

### 11.1. Node Agent or DaemonSet

An agent running on the node can:
- Scrape cgroup metrics.
- Collect kernel logs.
- Record container runtime events.
- Collect process metadata.
- Forward logs and events.
- Detect container die/restart.
- Trigger artifact upload while a process is still alive.

The agent needs appropriate permissions and least-privilege scope. Avoid granting broad `privileged` or host PID access unnecessarily.

### 11.2. Sidecar Collector

A sidecar can read a shared volume and forward diagnostics. However, a sidecar in the same pod also shares the pod lifecycle:
- It can be stopped when the pod is deleted.
- It is not guaranteed to survive node failures.
- It can lose buffers if the node loses power.
- It requires designed termination ordering and grace periods.

If durable evidence is required, push data periodically off the node or use platform-managed logging/metrics.

### 11.3. PreStop Cannot Capture Every Termination Type

A `preStop` hook is helpful during kubelet-managed graceful termination. It is not guaranteed to run during:
- Kernel OOM kills.
- Node power loss.
- Runtime crashes.
- Direct `SIGKILL`.
- Host kernel failures.

Do not rely on `preStop` as the sole evidence mechanism. Continuous collection and external telemetry are needed to preserve data when processes disappear abruptly.

## 12. Immediate Runbook After a Container Restart

When an alert reports a restart, prioritize preserving evidence before the container restarts repeatedly or the pod gets replaced.

### 12.1. Initial Steps

1. Record service, namespace, pod name, pod UID, node, and alert timestamp.
2. Fetch pod YAML and `describe` output.
3. Save `containerStatuses`, `lastState`, `reason`, `exitCode`, `signal`, `startedAt`, `finishedAt`, `containerID`, and `restartCount`.
4. Fetch previous logs of the exact container.
5. Save namespace events and node conditions.
6. Save runtime `inspect`/events if access permits.
7. Check cgroup memory/CPU/PID counters and kernel logs on the node.
8. Pull metric time series before, during, and after the incident.
9. Collect heap dump/JFR/core dump/`hs_err` if artifacts were generated.
10. Build an incident timeline citing the source for each milestone.
11. Distinguish confirmed facts, hypotheses, and missing pieces.
12. Only after preserving evidence should you clean up or alter configuration that could overwrite data.

### 12.2. Sample Kubernetes Commands

~~~shell
kubectl get pod <pod> -n <namespace> -o yaml
kubectl describe pod <pod> -n <namespace>
kubectl logs <pod> -n <namespace> -c <container> --previous --timestamps
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe node <node>
~~~

Save outputs to an access-controlled location and record the capture timestamp. If the pod has already been deleted, search by labels, owner references, audit logs, and centralized telemetry; do not assume pod name still represents the exact instance.

### 12.3. Sample Linux Commands

On a node with access:

~~~shell
journalctl -k --since "30 minutes ago"
dmesg -T
cat /sys/fs/cgroup/<path>/memory.events
cat /sys/fs/cgroup/<path>/memory.current
cat /sys/fs/cgroup/<path>/memory.peak
coredumpctl list
~~~

The cgroup path must be resolved from the actual process/container. Do not copy a fixed path across runtimes or cgroup versions.

## 13. Classifying Root Cause from Evidence

| Prominent Evidence | Classification Direction | Next Step |
|---|---|---|
| Application log has Java `OutOfMemoryError` | JVM-detected allocation failure | Inspect message, GC log, heap dump, or direct/native metrics |
| Kernel log records `Killed process` and cgroup `oom_kill` rises | OS/cgroup OOM kill | Decompose cgroup memory, RSS/PSS, NMT, and memory budget |
| `LastState` reason `OOMKilled` | Runtime reports container OOM kill | Cross-check cgroup/kernel evidence and resource limit |
| Event `liveness probe failed`, no OOM evidence | Probe-triggered restart | Correlate probe timing with GC pauses, CPU throttling, and endpoint behavior |
| Event `Evicted` and node `MemoryPressure` | Kubelet eviction | Check node pressure, QoS, requests/limits, and workload placement |
| Exit 143 and rollout/deletion event | Graceful termination requested | Check shutdown hooks, drain duration, and grace period |
| Exit 137 with no OOM evidence | `SIGKILL`, caller unknown | Check audit/runtime/supervisor events and host logs |
| `hs_err_pid` and core dump | Fatal JVM/native crash | Analyze problematic frame with exact binaries/symbols |
| Container restart after node `NotReady` | Node/runtime disruption | Inspect node events, kubelet/runtime, and infrastructure logs |
| No final logs yet metrics stop abruptly | Abrupt process/node termination or logging loss | Check external telemetry, kernel, and collector health |

Not every source exists in every environment. Explicitly record inaccessible sources or expired retention rather than treating missing data as proof that an event did not happen.

## 14. Investigation Examples

### 14.1. Container OOMKilled Without OOME in Application Logs

Symptoms:
- Pod `LastState` reports `OOMKilled`.
- Exit code 137.
- Application logs end abruptly.
- Cgroup memory peak approaches limit.
- `memory.events` `oom_kill` increments.
- Kernel log shows the Java PID was killed.

Conclusion: evidence aligns with cgroup/OS OOM kill. The JVM had no chance to throw OOME or run shutdown hooks.

Next steps:
1. Cross-check heap used/max and GC logs.
2. Inspect RSS/PSS and cgroup `memory.stat`.
3. Check direct buffers, Metaspace, thread stacks, and NMT.
4. Check sidecars/other processes in the cgroup.
5. Recalculate `Xmx` and native headroom.

### 14.2. Restart Due to Liveness Probe During Full GC

Symptoms:
- Kubernetes events record `liveness probe failed`.
- Container exits/restarts without `OOMKilled`.
- GC logs show long pauses at the same timestamp.
- CPU throttling rises.

Conclusion: kubelet restarted due to the liveness probe. GC pauses or CPU throttling may have prevented the health endpoint from responding in time.

Next steps:
1. Compare probe failure timestamps with GC pauses and safepoint logs.
2. Review `timeoutSeconds`/`failureThreshold`.
3. Evaluate whether the health endpoint performs heavy work.
4. Check CPU request/limit and throttling.
5. Adjust probes after measuring; do not raise thresholds to mask a real deadlock.

### 14.3. Process Receives SIGKILL After Rollout

Symptoms:
- A new Deployment revision appears.
- Old pod has a termination timestamp.
- Logs record shutdown starting without shutdown completing.
- Exit code 137.
- No cgroup `oom_kill` increase.
- Audit/event timeline shows rollout and expired grace period.

Conclusion: the process was likely force-killed after the graceful shutdown window. Verify termination grace period, `preStop` duration, and shutdown coordinator logs.

Next steps:
1. Measure request drain duration.
2. Check executors and message consumers for remaining tasks.
3. Recalculate the shutdown budget.
4. Verify the entrypoint forwards `SIGTERM`.
5. Design recovery for interrupted tasks.

### 14.4. JVM Crash in a Native Library

Symptoms:
- No final Java exception.
- `hs_err_pid` log shows problematic frame inside a native library.
- Core dump is saved.
- Runtime state shows abnormal process termination.

Conclusion: investigate a native crash. Use exact binaries, symbols, JDK build, and image digest to analyze stack, pointer lifetime, ABI, and concurrency.

### 14.5. Pod Evicted Due to Node Pressure

Symptoms:
- Pod status/event indicates `Evicted`.
- Node shows `MemoryPressure`.
- Container has no corresponding `OOMKilled` reason.
- Multiple pods on the node are affected.

Conclusion: this is node-level pressure and eviction. Investigate node capacity, requests/limits, QoS, DaemonSets, and memory usage of other workloads.

## 15. Designing an Incident Evidence Bundle

A minimal bundle for each restart incident should follow a structure:

~~~text
incident-<id>/
  incident.json
  timeline.csv
  application/
    current.log
    previous.log
    startup-shutdown-markers.jsonl
  jvm/
    gc.log
    hs_err_pid.log
    jfr/
    heap-dump-metadata.json
    thread-dump/
    nmt/
  container/
    inspect.json
    runtime-events.jsonl
    container-status.json
  orchestrator/
    pod.yaml
    pod-describe.txt
    namespace-events.txt
    node-describe.txt
    audit-events.jsonl
  host/
    kernel.log
    cgroup-memory-events.txt
    cgroup-memory-stat.txt
    process-status.txt
    core-dump-metadata.txt
  metrics/
    memory.csv
    cpu.csv
    gc.csv
    latency.csv
  manifest/
    image-digest.txt
    jdk-version.txt
    jvm-flags.txt
    dependency-sbom.json
  checksums.sha256
~~~

Not every incident requires every file. The bundle should record:
- Which artifacts were collected.
- Which artifacts are missing.
- Why they are missing: not enabled, process killed, retention expired, insufficient permissions, or not applicable.
- Timestamp and source.
- Checksums.
- Sensitivity level and retention class.

### 15.1. Example Manifest

~~~json
{
  "incidentId": "INC-2026-0042",
  "service": "jvm-service",
  "namespace": "production",
  "podName": "jvm-service-abc123",
  "podUid": "pod-uid-example",
  "containerName": "app",
  "containerId": "container-id-example",
  "node": "worker-node-07",
  "imageDigest": "sha256:example",
  "jdk": "vendor and exact build",
  "processStartTimeUtc": "2026-12-05T10:00:00Z",
  "terminationTimeUtc": "2026-12-05T10:04:43Z",
  "exitCode": 137,
  "reason": "OOMKilled",
  "evidence": [
    {
      "path": "container/container-status.json",
      "capturedAtUtc": "2026-12-05T10:05:00Z",
      "sha256": "example-checksum"
    }
  ]
}
~~~

Values in the example are illustrative only. Never use fake IDs or checksums as real evidence.

## 16. Security, Access Control, and Retention

Diagnostic evidence can contain:
- Heap objects and application data.
- Request/response metadata.
- Tokens or secrets if logged improperly by the application.
- Internal URLs, hostnames, and stack traces.
- Environment variables or JVM arguments.
- Core dumps containing process memory.

Policies must define:
- Who may capture and who may read.
- Which artifacts require encryption in transit/at rest.
- Retention by incident severity.
- Redaction before sharing.
- Secure deletion procedures.
- Audit trail of access operations.
- Capacity limits and quotas.
- Artifact handling once an incident closes.

Do not drop full environment dumps into public tickets or logs. If JVM flags must be kept, strip secrets passed via command line or environment before saving shared copies.

## 17. Common Evidence Collection Mistakes

| Mistake | Why It Hinders Investigation | Remediation |
|---|---|---|
| Storing logs only in container filesystem | Logs vanish when container is deleted | Ship stdout/stderr externally |
| Inspecting only the new container | Logs of the failing instance are missed | Capture previous logs and `lastState` promptly |
| Recording only pod name | Cannot distinguish multiple container restarts | Record pod UID, container ID, and start time |
| Relying solely on exit code | Exit code does not identify caller | Correlate runtime, cgroup, kernel, and orchestrator evidence |
| Not scraping metrics continuously | Pre-incident peak and baseline are lost | Store time series externally |
| Enabling only `HeapDumpOnOutOfMemoryError` | No dump on `SIGKILL` | Supplement with external telemetry and native/cgroup metrics |
| Keeping JFR only inside process repository | Recording lost when process is killed | Periodic dumps or save to persistent volume |
| Using `preStop` as sole evidence hook | Does not run for all abrupt terminations | Collect continuously from node/platform |
| Omitting image digest/JDK build | Failing environment cannot be reproduced | Attach artifact provenance to incident |
| Core dumps without symbols | Stacks are hard to decode | Preserve exact binaries and debug symbols |
| Too-short event retention | Events expire before investigation | Forward events/audit to centralized storage |
| Unsynchronized clocks | Timeline order is wrong | Normalize UTC, store monotonic durations, and record clock status |
| Artifacts lacking checksums | Integrity is hard to verify | Record SHA-256 and capture metadata |
| Not monitoring collector health | Absence of events mistaken for healthy state | Alert when log/metrics pipelines drop data |

## 18. Testing the Evidence Pipeline

Do not wait for a production incident to verify collection capability. Run drills in a test environment:

1. **Graceful stop:** send `SIGTERM` and confirm shutdown markers, drain logs, and exit status are saved.
2. **Probe restart:** fail a health endpoint cleanly and confirm Kubernetes events, previous logs, and restart count.
3. **JVM OOME test:** in an isolated environment, trigger a bounded allocation failure to verify heap dump and OOME logs.
4. **Container OOM test:** use a controlled workload/limit to verify runtime and cgroup evidence; avoid running on shared nodes.
5. **Force kill test:** terminate a test process with `SIGKILL` and confirm external logs/metrics survive.
6. **Native crash test:** in a sandbox only, confirm `hs_err`/core dump pipelines if the application includes native code.
7. **Node disruption simulation:** drill node drain or node failure per platform procedures.
8. **Artifact upload test:** verify heap dump/JFR/core uploads succeed, checksums match, and retention applies.
9. **Restart-loop test:** confirm alert grouping distinguishes container instances and avoids overwriting artifacts.
10. **Recovery test:** prove interrupted tasks/messages can be recovered or reprocessed safely.

Each drill should define expected evidence, owner, capture window, and pass/fail criteria. Never trigger OOMs or large core dumps in production to test pipelines.

## 19. Key Takeaways

- Evidence collection must be designed before incidents and survive beyond the process/container lifecycle.
- Distinguish direct events, symptoms, correlations, hypotheses, and conclusions.
- Record pod UID, container ID, image digest, node, PID, process start time, and JDK build to pinpoint the exact instance.
- PIDs can be reused; pod names can stay the same across multiple container restarts.
- Log to stdout/stderr and forward to centralized storage; do not store solely in the container writable layer.
- Scrape metrics continuously to preserve baselines and peaks before restarts.
- JVM OOME can produce a heap dump; `SIGKILL` prevents the JVM from running shutdown hooks or `dumponexit`.
- `ErrorFile`/`hs_err_pid` helps with fatal VM/native crashes, not all terminations.
- GC logs, NMT, JFR, and thread dumps must be configured and persisted before the process dies.
- Container runtimes provide state, exit code, `OOMKilled`, start/finish times, and events.
- Kubernetes requires capturing Pod YAML, `describe` output, `lastState`, previous logs, events, node conditions, and audit events when available.
- Kernel/cgroup evidence must be gathered on the node; memory events and kernel logs can disappear or age out.
- `preStop` supports only kubelet-managed graceful termination; it is not guaranteed during OOM kill, `SIGKILL`, or node failure.
- Synchronize UTC timestamps and preserve monotonic durations to assemble timelines.
- Archive exact image digests, JDK builds, native libraries, and symbols to reproduce crashes.
- Heap/core/JFR artifacts can hold sensitive data; enforce access control, encryption, checksums, and retention.
- Drill graceful stop, probe restart, OOME, OOM kill, and force kill in safe environments to verify the pipeline.

When a container restarts, start by identifying the exact instance and preserving data from the previous run. Next, combine application/JVM logs with runtime state, Kubernetes events, cgroup/kernel metrics, and external time series. An incident bundle with timestamps, provenance, and checksums distinguishes normal process exits, JVM crashes, OOM kills, probe restarts, rollouts, and node disruptions while retaining enough evidence to verify root causes and prevent recurrence.

## References

- Kubernetes Pod lifecycle and container states: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes logging architecture: https://kubernetes.io/docs/concepts/cluster-administration/logging/
- Kubernetes debugging Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes Events and API concepts: https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/
- Docker inspect reference: https://docs.docker.com/reference/cli/docker/inspect/
- Docker logs reference: https://docs.docker.com/reference/cli/docker/container/logs/
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux OOM handling: https://docs.kernel.org/mm/oom.html
- systemd-coredump: https://www.freedesktop.org/software/systemd/man/latest/systemd-coredump.html
- Java launcher and VM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- HotSpot Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
