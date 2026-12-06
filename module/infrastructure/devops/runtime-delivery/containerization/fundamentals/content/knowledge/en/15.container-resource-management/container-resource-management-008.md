# Reading OOMKilled Status and Why Exit Code 137 Is Insufficient to Conclude OOM

## Context and Objectives

When a container stops abnormally, a common indicator is exit code 137. Many people immediately conclude the container ran out of memory (Out Of Memory - OOM). That conclusion might be right, but relying solely on code 137 is insufficient evidence.

By common shell convention, exit status equals 128 plus the signal number. SIGKILL is signal 9, so 128 + 9 = 137. Therefore, code 137 generally indicates the main process terminated because it received SIGKILL. The kernel OOM killer can send SIGKILL when the system or memory cgroup runs out of allocatable memory, yet an operator, container runtime, or management process can also deliberately send SIGKILL.

To determine the cause, you must combine container state, runtime events, kernel logs, cgroup counters, and operational action history. The OOMKilled status is a valuable signal, though you must also check the right container, timestamp, and memory cgroup scope.

This lesson belongs to the chapter **Resource Limits and Reading cgroups Behavior** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Explain the meaning of exit code 137 and SIGKILL.
- Distinguish OOM indicators from other causes that also produce exit code 137.
- Read State.OOMKilled and State.ExitCode using docker inspect.
- Use Docker events, logs, and action history to reconstruct a timeline.
- Read OOMKilled status, reason, and exitCode in Kubernetes Pod status.
- Distinguish container OOM kill from Pod eviction caused by node memory pressure.
- Cross-check memory limits, memory usage, and cgroup v1/v2 counters.
- Read kernel logs for OOM killer evidence.
- Recognize limitations of docker stats and observational data after a container stops.
- Build a diagnostic procedure grounded in multiple pieces of evidence rather than a single exit code.

## What Does Exit Code 137 Actually Tell You?

### Relationship Between Exit Status and Signals

On Unix/Linux, when a process exits normally, it can return an exit status chosen by the program. When a process is terminated by a signal, shells and process managers commonly represent the status by the convention:

    exit status = 128 + signal number

SIGKILL has signal number 9:

    128 + 9 = 137

Thus, exit code 137 is usually understood as a process terminated by SIGKILL. SIGKILL gives the process no opportunity to handle the signal, write cleanup logs, or release resources gracefully.

However, keep in mind:

- This is a common status representation convention, not an error code dedicated exclusively to OOM.
- A program can explicitly return status 137 on its own.
- Runtimes may report exit status in their own way, though 137 usually corresponds to SIGKILL in Linux container environments.
- Code 137 itself does not indicate who sent SIGKILL or why.

### How Can the OOM Killer Produce 137?

When the system cannot allocate memory under kernel conditions, Linux can invoke the OOM killer to select one or more processes and send SIGKILL to free memory.

OOM can occur at multiple scopes:

- **System-wide OOM:** the entire host lacks available memory; the kernel selects processes per OOM policy.
- **Memory cgroup OOM:** a cgroup hits its memory limit and the kernel handles OOM within that cgroup's scope per configuration.
- **Group OOM:** a group of processes in a cgroup can be terminated via the memory.oom.group mechanism on cgroup v2.
- **Node memory pressure in Kubernetes:** kubelet can proactively evict a Pod before the kernel OOM kills a container.

If the container's main process is terminated by the OOM killer with SIGKILL, the runtime typically records exit code 137. Docker can set State.OOMKilled to true when it detects the corresponding OOM event.

However, if the process was hit by docker kill, kill -9, a stop timeout, or another supervisor sending SIGKILL, the exit code can still be 137 without any OOM.

## Distinguishing OOMKilled and Exit Code 137

These two pieces of information answer two different questions:

- **Exit code 137:** the process ended with a status matching SIGKILL by common convention.
- **OOMKilled:** the runtime or platform recorded that the process/container was terminated due to OOM.

| Indicator | What Can Be Concluded | What Cannot Be Concluded Yet |
|---|---|---|
| ExitCode = 137 | Main process ended by SIGKILL per convention | Does not prove the cause was OOM |
| OOMKilled = true | Runtime detected the container was OOM killed | Still need memory limit scope, timestamp, and logs to understand root cause |
| OOMKilled = false, ExitCode = 137 | May be SIGKILL from manual/other action | Does not rule out all host-level OOM or observation discrepancies |
| Kernel log has "Killed process" identifying PID/container cgroup | Evidence the kernel OOM killer selected the process | Must match exact PID, cgroup, and timestamp to the investigated container |
| Cgroup memory.events increments oom_kill | A process in the cgroup was killed by OOM killer during monitoring | Need delta comparison and correlation with the event |
| Pod reason = Evicted | Kubelet evicted the Pod, typically due to node pressure or policy | Not identical to the container being memory cgroup OOM killed |

Do not rely on a single field to conclude an entire incident. For example, Docker State.OOMKilled has higher diagnostic value than exit code, yet you must verify it belongs to the exact container ID and exact run. With Kubernetes, read the exact containerStatuses rather than looking only at Pod phase.

## Reading OOM Status in Docker

### Checking State.OOMKilled and ExitCode

Use:

    docker inspect api

Under State, examine these fields:

- Status: current state of the container.
- Running: whether the container is running.
- ExitCode: exit code of the main process.
- OOMKilled: whether the runtime recorded the container as OOM killed.
- Error: runtime error if present.
- StartedAt and FinishedAt: start/finish timestamps.
- Dead: container status if marked dead by the runtime.

You can run a concise query:

    docker inspect --format \
      'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} finished={{.State.FinishedAt}}' \
      api

Example output:

    status=exited exit=137 oom=true error= finished=2026-12-01T04:20:11Z

This is strong evidence that the runtime recorded an OOM kill. Cross-check memory limit, cgroups, and logs to see which threshold the process crossed.

Another example:

    status=exited exit=137 oom=false error= finished=2026-12-01T04:20:11Z

This case only shows the process exited with status 137 while Docker did not mark OOMKilled. Investigate kill/stop events, operator actions, timeouts, or supervisors.

### Checking the Exact Container and Exact Run

A container may be deleted and recreated under the same name. Container name alone is insufficient to trace history if the container ID changed.

Record:

    docker inspect --format '{{.Id}} {{.Name}} {{.Created}} {{.State.StartedAt}} {{.State.FinishedAt}}' api

If using Compose:

    docker compose ps -a
    docker compose ps -a --format json

Cross-check service, container ID, start time, and finish time. Once a container is deleted, inspecting by name has no data left; rely on centralized logs, event collectors, or previously stored observability data.

### Checking Application Logs

Use:

    docker logs --timestamps api

Logs can show whether the application was loading large datasets, running memory-heavy queries, building caches, or receiving a traffic surge before stopping.

However, SIGKILL prevents the process from flushing buffers or writing final log lines. The absence of an "out of memory" message in application logs does not prove OOM did not occur. Kernel and runtime records usually hold better evidence.

## Using Docker Events to Reconstruct the Timeline

The Docker daemon emits events such as create, start, kill, oom, die, stop, and destroy. View recent events:

    docker events --since 30m

Filter by container:

    docker events \
      --since 30m \
      --filter container=api

Relevant events:

- oom: daemon received an OOM event related to the container.
- kill: an operation sent a signal to the container.
- die: container exited, usually accompanied by exitCode.
- stop: container was requested to stop.
- destroy: container was removed.

Illustrative timeline example:

    10:14:02 start api
    10:14:25 oom api
    10:14:25 die api (exitCode=137)

This event sequence supports the OOM hypothesis. Cross-check with inspect and kernel/cgroup evidence.

Another timeline:

    10:14:02 start api
    10:20:00 kill api (signal=KILL)
    10:20:00 die api (exitCode=137)

This sequence suggests an actor requested SIGKILL. Check who or what automation issued the kill command.

Docker events are not an infinite audit store. The event buffer is bounded and older data may expire. In production environments, forward events and logs to centralized observability if long-term history investigation is required.

## Other Causes That Produce Exit Code 137

### Operator Sends SIGKILL

The command:

    docker kill api

sends SIGKILL by default. Another signal can be specified:

    docker kill --signal=KILL api

If the container exits with code 137 after this action, the cause is the requested kill signal, not automatically OOM.

Check shell history or audit logs if system policy records them. Docker events can show a kill event but do not always identify the caller fully; cross-check daemon audits, CI/CD, or management systems.

### docker stop Exceeds Timeout

Normally:

    docker stop --time 10 api

Docker sends SIGTERM first to give the application a chance to shut down gracefully. If the process does not exit within the wait timeout, the runtime can send SIGKILL. The result can be exit code 137.

This is why SIGTERM must be handled properly in the application:

- Stop accepting new requests.
- Complete or cancel in-flight work per policy.
- Close connections and flush necessary data.
- Exit before the runtime timeout expires.

If the application needs a longer shutdown window, configure an appropriate stop timeout and avoid overly short timeouts.

### Container Is Force-Removed

The command:

    docker rm -f api

force-stops a container and removes it. Depending on state and runtime path, the process can be terminated via SIGKILL. This is an administrative action, not evidence of OOM.

### Supervisor or Host Sends SIGKILL

A supervisor inside the container or on the host may send SIGKILL when it detects timeouts, health failures, or policy violations. Job schedulers, CI runners, and process managers can also terminate processes.

Inspect logs of the managing agent and the timeline around container termination.

### Program Explicitly Returns 137

A program can deliberately exit with status 137. This is uncommon but can happen in scripts or wrappers:

    exit 137

If there is no evidence the process received SIGKILL and the runtime recorded no OOM, check entrypoints, shell scripts, and application code.

## Reading Evidence from Linux Cgroups

Cgroups limit and monitor process-group resources. The memory controller provides data to determine whether a cgroup hit its limit and experienced an OOM kill.

Paths and file names depend on cgroup v1 vs. v2, how the runtime mounts cgroup namespaces, and permissions. In many environments, you must check from the host or node with appropriate privileges.

### Cgroup v2: memory.current and memory.max

Common files in the v2 memory controller:

- memory.current: current amount of memory used by the cgroup.
- memory.max: hard limit of the cgroup; max indicates no limit is set at that cgroup.
- memory.high: pressure/reclaim threshold, not a hard limit like memory.max.
- memory.peak: highest recorded usage if supported by the kernel.
- memory.stat: usage breakdown by memory type.
- memory.events: counters for memory events.
- memory.pressure: pressure stall information if PSI is enabled.

Examples:

    cat memory.current
    cat memory.max
    cat memory.peak
    cat memory.stat
    cat memory.events

Contents of memory.events might look like:

    low 0
    high 12
    max 7
    oom 2
    oom_kill 1
    oom_group_kill 0

General meaning:

| Counter | Meaning |
|---|---|
| low | Events related to memory.low threshold |
| high | Number of times memory.high was exceeded and throttled/reclaimed |
| max | Number of times usage hit or exceeded memory.max during allocation |
| oom | Number of times the cgroup entered an OOM state |
| oom_kill | Number of processes in the cgroup terminated by OOM killer |
| oom_group_kill | Number of terminations via group OOM mechanism if supported by kernel |

Counters are cumulative across the cgroup's lifetime. If oom_kill equals 1, it shows one process was terminated by the OOM killer in the cgroup since the counter started, though it does not alone pinpoint which container exit produced it. Record before/after values or compare deltas around the incident timestamp.

A parent cgroup can aggregate or reflect events from its subtree depending on which file is read. Inspect the exact container cgroup path rather than looking only at the root cgroup.

### Cgroup v1: memory.failcnt and memory.oom_control

In cgroup v1, the memory controller typically has these files:

- memory.usage_in_bytes: current usage per controller counter.
- memory.limit_in_bytes: memory limit.
- memory.max_usage_in_bytes: highest usage.
- memory.failcnt: number of times allocations hit the limit.
- memory.oom_control: OOM controller status and settings.

Increasing memory.failcnt indicates allocations hit the limit, though it does not by itself prove a process was killed by the OOM killer. Also check oom_control, kernel logs, and runtime state.

File names and counter details can vary by kernel, controller configuration, and distribution. Do not use v2 memory.events syntax to read cgroup v1.

### Finding a Container's Cgroup

On a Linux host, you can find the container's PID:

    docker inspect --format '{{.State.Pid}}' api

Then view the PID's cgroup:

    cat /proc/CONTAINER_PID/cgroup

Replace CONTAINER_PID with the actual PID. On cgroup v2, the file can point to the unified hierarchy; on v1, there are separate controller lines.

You can also view cgroup mounts:

    mount | grep cgroup

And:

    findmnt -t cgroup,cgroup2

Cgroup paths depend on runtime, systemd slices, cgroup namespaces, and rootless configs. Do not assume every container sits in a fixed directory like /sys/fs/cgroup/docker/ID.

### Reading memory.events at the Exact Cgroup

After identifying the cgroup path, read memory.events and memory.current/memory.max at that exact cgroup. If managed by systemd, the path may live under system.slice or a dedicated runtime slice.

Cross-check:

1. Container ID and PID.
2. Cgroup path of the PID.
3. memory.max at the cgroup and parent cgroups.
4. memory.events before/after the incident.
5. Kernel logs at the matching timestamp.
6. Docker OOMKilled and events.

If the cgroup was deleted after the container stopped, counter files may no longer exist. Collect metrics and cgroup events continuously prior to incidents.

## Reading Kernel Logs to Confirm OOM Killer

Kernel logs often provide more direct evidence about the process chosen by the OOM killer.

On a Linux host, view:

    dmesg -T | grep -i -E 'oom|killed process|memory cgroup'

Or use journal:

    journalctl -k --since "2026-12-01 10:00:00" \
      --until "2026-12-01 10:30:00"

Messages may include:

    Memory cgroup out of memory: Killed process 12345 (java)
    Out of memory: Killed process 12345 (node)

Actual contents vary by kernel and distribution. Match PID, process name, cgroup path, and timestamp against the investigated container.

Some limitations:

- dmesg read permissions may be restricted.
- The kernel ring buffer can wrap around and overwrite older entries.
- Logs may be forwarded to journald or another logging system.
- PIDs can be reused after a process exits.
- Container namespaces can make displayed information differ from the host.
- Node-level OOM can affect multiple workloads, not just the container with exit 137.

The absence of an OOM line in available logs does not always prove OOM did not occur; logs may be missing, rotated, or access-restricted.

## Distinguishing Container OOM Kill from Kubernetes Eviction

In Kubernetes, two mechanisms must be kept separate.

### Container Is OOMKilled

If a container exceeds its memory limit and the kernel OOM killer terminates processes in the cgroup, Kubernetes typically reports a terminated reason of OOMKilled.

Check:

    kubectl describe pod POD_NAME

Or:

    kubectl get pod POD_NAME -o json

Under status.containerStatuses, inspect:

- state.terminated.reason
- state.terminated.exitCode
- state.terminated.startedAt
- state.terminated.finishedAt
- lastState.terminated
- restartCount
- containerID

Illustrative status example:

    lastState:
      terminated:
        reason: OOMKilled
        exitCode: 137
        finishedAt: "2026-12-01T04:20:11Z"

This is evidence that Kubernetes/runtime recorded the container as OOMKilled. Cross-check the memory limit in the Pod spec, usage metrics, and node/kernel events to understand why.

### Pod Eviction Due to Node Pressure

Kubelet can evict a Pod when a node experiences memory pressure to protect the node. Pod status may then show:

    status:
      phase: Failed
      reason: Evicted
      message: The node was low on resource: memory

This is Pod-level eviction managed by kubelet. It differs from a container being terminated by the OOM killer for exceeding its memory cgroup limit.

You can check:

    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

If a Pod is evicted, check node conditions such as MemoryPressure, eviction events, and usage of workloads on the node.

### Viewing Logs of the Previous Run

When a container restarts, use:

    kubectl logs POD_NAME -c CONTAINER_NAME --previous

This views logs of the previous container instance if the runtime still retains them. Combine with:

    kubectl describe pod POD_NAME

and:

    kubectl get pod POD_NAME -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'

to verify the reason and exit code of the previous run.

### Memory Request and Limit

In a Pod spec:

    resources:
      requests:
        memory: "256Mi"
      limits:
        memory: "512Mi"

- Request is the resource amount the scheduler uses to place the Pod and kubelet/runtime uses in QoS management.
- Limit is the memory cap enforced on the container via runtime/cgroup mechanisms.
- Usage reaching the limit can trigger an OOM kill.
- Request is not a hard memory cap; a container can use more than its request if the node has available resources and no other limit prevents it.

If a container is OOMKilled, compare peak usage against limit. Do not draw conclusions from request alone.

### QoS Class and Node Pressure

Kubernetes classifies Pods into QoS classes such as Guaranteed, Burstable, and BestEffort based on container requests/limits. QoS influences eviction order under node pressure, alongside usage above request and priority.

QoS class does not replace memory limits and is not an OOM confirmation field. Check status.qosClass, Pod spec, and node events when analyzing eviction.

## Why Is docker stats Insufficient?

The command:

    docker stats api

reports current usage and resource limits at sampling instants. Once a container has stopped, data may no longer be useful or the container may not appear in running stats output.

You can take a single sample:

    docker stats --no-stream api

However, this is neither a peak metric nor a full history. OOM can happen between two samples, leaving the last observed usage below the threshold or missing a sample at the exact moment of the kill.

For better investigation, collect continuously:

- Memory working set or usage per container/cgroup.
- Memory limit and request.
- Peak memory where available.
- Cgroup memory.events or equivalent counters.
- Restart counts and container state transitions.
- Kernel OOM logs.
- Docker events or Kubernetes events.
- Application metrics such as heap, caches, queues, and request concurrency.

For Java, Node.js, and other managed-memory runtimes, monitor both heap and off-heap/native memory. A kernel OOM kill can happen when total RSS/cgroup usage exceeds the limit even though heap metrics have not reached max heap.

## Systematic Diagnostic Procedure

When a container exits with 137, follow this sequence.

### Step 1: Record Identity and Timeline

Save container ID, image digest, host/node, start/finish times, and restart count. If using Kubernetes, save Pod UID, node name, container ID, and restart iteration.

Do not record only the service name because containers or Pods can be replaced.

### Step 2: Check Runtime Status

Docker:

    docker inspect --format \
      'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} status={{.State.Status}} finished={{.State.FinishedAt}}' \
      api

Kubernetes:

    kubectl describe pod POD_NAME
    kubectl get pod POD_NAME -o json

Record reason, exitCode, signal if present, and OOMKilled.

### Step 3: Check Kill/Stop Operations

View Docker events:

    docker events --since 1h --filter container=api

Cross-check CI/CD history, deployment controllers, operators, systemd, or operators. Look for stop, kill, force remove, and timeout actions.

### Step 4: Check Memory Limits

Docker:

    docker inspect --format '{{.HostConfig.Memory}}' api
    docker stats --no-stream api

Kubernetes:

    kubectl get pod POD_NAME -o jsonpath='{.spec.containers[*].resources}'

Check container limits, parent cgroups, memory reservations, and node configurations. Do not look solely at one number in a manifest.

### Step 5: Check Cgroup Counters

Read memory.events on cgroup v2 or memory.failcnt/oom_control on v1. Compare counters with pre-incident baselines if available. Inspect the exact cgroup path of the PID/container.

### Step 6: Check Kernel Logs

Search for OOM killer messages around the time the container exited. Match PID, command name, and cgroup against the container ID.

### Step 7: Classify the Cause

Possible classifications:

- **Confirmed OOM:** OOMKilled true or Kubernetes reason OOMKilled, accompanied by matching cgroup/kernel evidence.
- **SIGKILL from operation:** kill/stop event or audit/deployment evidence exists and no corresponding OOM evidence exists.
- **Node pressure eviction:** Pod reason Evicted and node events indicate MemoryPressure/eviction.
- **Insufficient evidence:** only exit 137 is present or logs/counters/events are missing.

### Step 8: Remediate by Cause

If OOM:

- Locate memory leaks, unbounded caches, or oversized request payloads.
- Lower concurrency or limit batch sizes.
- Set memory limits suited to real profiles.
- Ensure the node has capacity and eviction headroom.
- Monitor peak usage and cgroup events.

If SIGKILL from shutdown:

- Handle SIGTERM and graceful shutdown.
- Increase stop timeout appropriately.
- Fix misconfigured health checks or supervisor timeouts.
- Avoid force remove in normal deployment workflows.

If eviction:

- Investigate node-wide memory pressure.
- Balance requests/limits and capacity.
- Review QoS/priority and competing workloads.
- Reduce pressure or scale out the node pool when needed.

## Example Comparing Three Scenarios

### Scenario A: OOM in Memory Cgroup

Data:

    ExitCode=137
    OOMKilled=true
    memory.max=536870912
    memory.events:
      max 14
      oom 2
      oom_kill 1

Kernel log:

    Memory cgroup out of memory: Killed process 12345 (java)

Conclusion: multiple pieces of evidence align with OOM inside the cgroup. Proceed to inspect heap, native memory, caches, and the 512 MiB limit.

### Scenario B: Operator Sends SIGKILL

Data:

    ExitCode=137
    OOMKilled=false

Docker events:

    kill container=api signal=KILL
    die container=api exitCode=137

Audit logs show automation invoked docker kill. There are no kernel OOM messages or oom_kill deltas in the cgroup.

Conclusion: evidence supports an intentional SIGKILL operation, not OOM. Investigate why automation terminated the container.

### Scenario C: Kubernetes Eviction

Pod status:

    phase: Failed
    reason: Evicted
    message: The node was low on resource: memory

Node condition:

    MemoryPressure=True

Conclusion: kubelet evicted the Pod due to node pressure. Do not record this as container OOMKilled merely because the workload stopped. Investigate node capacity and eviction events.

The values above are illustrative examples only; gather real data from your operating environment.

## Common Reasoning Errors

| Incorrect Inference | Why It Is Wrong | Additional Evidence Needed |
|---|---|---|
| Exit code 137 is always OOM | SIGKILL can come from an operator, timeout, or supervisor | OOMKilled, cgroup counters, kernel logs, events |
| OOMKilled false proves the host had no OOM | Observation scope and runtime reporting have limits | Kernel logs, host cgroups, and node metrics |
| docker stats was low so OOM is impossible | Instantaneous samples can miss brief spikes | Peak metrics, cgroup counters, metric history |
| Pod phase Failed means container OOMKilled | Pods can fail for many reasons, including eviction | containerStatuses terminated reason and Pod reason |
| Pod reason Evicted is identical to OOMKilled | Eviction is a kubelet action due to node pressure | Node conditions and events |
| Rising memory.failcnt proves a process was killed | Counter indicates hitting limit, does not prove OOM kill | oom_control, kernel logs, and runtime state |
| No application logs means the app crashed from OOM | SIGKILL prevents the app from flushing logs | Kernel logs, runtime events, cgroups |
| Raising memory limit always fixes the issue | May only mask a memory leak or unbounded workload | Profiling, usage trends, allocation patterns |
| Memory request is a hard limit | Request primarily serves scheduling/QoS | Container memory limit and cgroup max |
| Container hitting stop timeout is definitely OOM | Runtime may send SIGKILL after SIGTERM timeout | Docker events and deployment/audit logs |

## Key Takeaways

Exit code 137 generally corresponds to SIGKILL per the 128 plus signal number convention. SIGKILL can be sent by the OOM killer, but also by docker kill, docker stop timeout expiration, force remove, a supervisor, or an administrative actor. Thus, 137 is a signal to investigate, not a conclusion of OOM.

In Docker, read State.OOMKilled alongside ExitCode, container ID, timestamps, Docker events, and logs. In Kubernetes, read containerStatuses terminated reason/exitCode, lastState, and restartCount; distinguish container reason OOMKilled from Pod reason Evicted caused by node memory pressure.

To confirm OOM on Linux, cross-check memory limits and usage with cgroup counters such as memory.events on v2 or memory.failcnt/oom_control on v1, then look for kernel logs recording the OOM killer. Counters are cumulative and docker stats is only a point-in-time snapshot, so review deltas and timelines. When direct evidence is missing, mark the cause as undetermined rather than attributing every exit 137 to OOM.
