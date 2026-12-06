# Limiting Process Count with pids limit and Preventing PID Exhaustion

## 1. Objectives and Scope

A container can consume CPU and memory within limits and still disrupt the system if it spawns too many processes or threads. Worker spawn loops, unbounded thread pools, unreaped child processes, or continuous process-creation bugs can exhaust PID resources. When that happens, the application may fail to spawn new workers, fail to launch helper processes, fail healthchecks, or prevent administrative commands from running inside the container.

Linux provides the pids controller in cgroups to limit the number of tasks belonging to a cgroup. Docker exposes this capability via the --pids-limit option; Docker Compose provides the pids_limit attribute. This limit prevents a container from creating more processes/threads than its allocated budget.

Distinguish PID limits from the PID namespace. The PID namespace isolates how processes see and number PIDs; the pids controller limits how many tasks can be created inside a cgroup. Both mechanisms solve different problems and are commonly used together.

This lesson belongs to the chapter **Resource Limits and Reading cgroups Behavior** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Task limits are part of resource management and preventing one workload from impacting the host or other containers.

After this lesson, learners can:

- Distinguish PID namespaces, process IDs, and the pids cgroup controller.
- Explain why pids limits count threads as well and affect task creation.
- Configure limits using the Docker CLI and Docker Compose.
- Read pids.current, pids.max, and pids.events metrics.
- Identify EAGAIN errors, process/thread exhaustion, and zombie processes.
- Choose limits suited to actual load while monitoring headroom.
- Prevent PID exhaustion through concurrency control, process lifecycle management, and security policies.

## 2. PIDs, Processes, Threads, and Tasks in Linux

### 2.1. PID Is a Process Identifier

A PID (Process ID) is the identifier the kernel assigns to a process inside a PID namespace. Commands like ps or top display PIDs so administrators can identify and signal processes.

In Linux, how processes and threads are modeled at the kernel level differs somewhat from everyday terminology. The kernel manages execution entities called tasks. A process can have one or more threads; each thread is a task with its own kernel-level ID (TID), while threads within the same process share resources such as address space and the file descriptor table.

Therefore, when measuring task count to enforce a pids limit, you cannot count only process-leader rows and ignore threads.

### 2.2. Threads Also Consume the pids Budget

Suppose an application has:

- 1 main process.
- 20 threads handling requests.
- 10 threads for schedulers and background work.
- 5 child processes running auxiliary tasks.

The number of kernel tasks tracked by the pids controller can be roughly 36, not just the 6 process leaders. The actual number must be observed on the workload because runtimes, native libraries, garbage collectors, and connection pools can spawn threads automatically.

When scaling a thread pool from 20 to 200, an application can hit the pids limit even though the process count visible via ps -ef barely changes.

### 2.3. PID Namespace Is Not a Task Count Limit

A PID namespace creates an isolated PID space. A process can have different PIDs when viewed from the host versus inside the container. The first process in the namespace typically receives PID 1.

The PID namespace isolates process visibility and lifecycle management inside the container. It does not by itself limit how many processes/threads the container is allowed to spawn. To limit task count, use the pids controller or an equivalent management mechanism.

~~~mermaid
flowchart TD
    H["Host PID namespace"] --> C["Container PID namespace"]
    C --> P1["PID 1: application/init"]
    C --> P2["Worker process"]
    P2 --> T1["Thread A"]
    P2 --> T2["Thread B"]
    G["Cgroup pids controller"] -. "Counts tasks and enforces limit" .-> C
~~~

The PID namespace controls which PIDs are visible; the cgroup pids controller controls how many tasks belong to the group. A container with its own PID namespace can still increase the host's total task count if not appropriately bounded.

## 3. The pids Controller in Cgroups

### 3.1. What Does the Controller Do?

The pids controller is a cgroups controller that sets the maximum number of tasks belonging to a cgroup and its child cgroups hierarchically. When a new task creation operation would exceed the limit, the kernel rejects that task creation.

Process or thread creation operations such as fork(), clone(), or runtime thread creation can fail when the pids limit is hit. Applications typically receive an error corresponding to EAGAIN (resource temporarily unavailable), though exact symptoms depend on the runtime and libraries.

The pids controller is a hard limit on task creation. It does not automatically kill already running tasks if you set a limit lower than the current task count. When current tasks exceed the new limit, existing tasks remain alive; new task creation is rejected until the count drops below the threshold.

### 3.2. Key Files on Cgroup v2

On systems using cgroup v2, the pids controller provides several files inside the cgroup directory:

| File | Meaning |
|---|---|
| pids.current | Current number of tasks in the cgroup and child groups under hierarchical semantics |
| pids.max | Maximum task limit; the value max indicates no limit is set at that cgroup |
| pids.events | Event counter tracking when the limit blocked task creation |
| pids.peak | Highest task count recorded on kernels supporting this file |

pids.events typically includes a max field, which increments whenever a task creation operation is blocked by the limit. This is a useful signal for detecting that a workload hit the threshold, even if the task count has since dropped.

File names and visibility depend on kernel version, cgroup version, runtime, and cgroup namespace mounting. On cgroup v1, the controller has similar files in the pids hierarchy, such as pids.current and pids.max.

### 3.3. Limits Are Hierarchical

Cgroups have a parent-child structure. A container can have its own limit while still being constrained by a parent cgroup, such as a systemd slice or workload group. The effective available limit is bounded by any ancestor with a lower pids.max.

For example:

- Parent cgroup has a limit of 500 tasks.
- Container A has a limit of 200 tasks.
- Container B has a limit of 200 tasks.

The two containers cannot simultaneously use 200 tasks each if the parent cgroup only has 250 tasks remaining in its budget. Another group under the same parent cgroup can also consume the remaining budget.

Setting container limits does not replace managing host-wide total limits. Inspect both local limits and limits at the slice, service, or parent cgroup level.

## 4. What Happens When the pids Limit Is Reached?

### 4.1. Kernel Rejects New Task Creation

When pids.current reaches pids.max, creating a new process or thread can fail. The application may log errors such as:

~~~text
fork: Resource temporarily unavailable
pthread_create failed: Resource temporarily unavailable
EAGAIN
~~~

Exact messages depend on the program. Common consequences:

- The server cannot spawn workers or threads to handle new requests.
- The runtime cannot create threads for garbage collection, scheduling, or I/O.
- A shell cannot launch child processes when an operator runs commands.
- Healthchecks or auxiliary scripts fail because they cannot create processes.
- Backup, log rotation, or agent tasks inside the container fail to start.
- The application loses throughput or enters an error state even though CPU and RAM are not full.

Not every EAGAIN error is caused by a pids limit. RLIMIT_NPROC limits, kernel resource shortages, or other system limits can produce similar errors. Cross-check pids.events, pids.current, and process limit configurations to pinpoint the cause.

### 4.2. Not a CPU or Memory Limit

The pids limit manages task count, not CPU time or RAM capacity. A workload can use very little CPU and memory yet create too many threads. Conversely, a single process can consume huge RAM without touching the pids limit.

Limits must be designed independently:

| Resource | Common Mechanism | Risk When Limit Is Hit |
|---|---|---|
| CPU | CPU quota/weight | Throttling, increased latency |
| Memory | memory limit | Allocation failure or OOM kill |
| PID/task | pids controller | Cannot create new processes/threads |
| File descriptor | RLIMIT_NOFILE | Cannot open new files/sockets |
| Disk/inode | Filesystem quota or storage policy | Cannot write new data/files |

A complete resource configuration must evaluate all of these limits concurrently against actual application behavior.

## 5. Setting pids Limit with the Docker CLI

### 5.1. Limiting at Container Creation

Docker supports the --pids-limit option:

~~~bash
docker run -d \
  --name api \
  --pids-limit 200 \
  registry.example.com/team/api:1.0
~~~

The api container is configured with a 200-task limit under the pids controller. The number 200 is an example only; measure the workload and leave headroom before choosing production values.

In the Docker CLI, a value of -1 indicates no pids limit is set through this option. If no limit is configured, the default is usually unlimited at the container level, though parent cgroups or system limits may still apply.

### 5.2. Combining with CPU and Memory

~~~bash
docker run -d \
  --name api \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 200 \
  registry.example.com/team/api:1.0
~~~

CPU, memory, and pids limits address different resource types. Do not assume 1 GB of RAM corresponds to a fixed number of processes; consumption depends on stack size, heap, libraries, workload, and how the runtime manages threads.

### 5.3. Inspecting Configuration After Creation

~~~bash
docker inspect \
  --format '{{.HostConfig.PidsLimit}}' \
  api
~~~

The output shows the pids limit Docker recorded in HostConfig. You can check configuration alongside container status:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{.HostConfig.PidsLimit}}' \
  api
~~~

Inspect shows the declared configuration. To verify real behavior, observe the current task count and pids controller events.

### 5.4. Changing Limits on an Existing Container

--pids-limit is a container-creation option. To update an existing workload's configuration reproducibly, update the deployment configuration and recreate the container using the appropriate procedure. Some Docker/runtime versions can update resources via API or the update command, though you must verify support in your active version and avoid assuming every configuration can be changed safely while running.

## 6. Setting pids Limit in Docker Compose

### 6.1. The pids_limit Attribute

Compose supports pids_limit at the service level:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    pids_limit: 200
    cpus: 1.5
    mem_limit: 1g

  worker:
    image: registry.example.com/team/worker:1.0
    pids_limit: 80
~~~

The API has a larger task budget than the worker on the assumption that the API needs more threads for concurrent requests. This is an illustrative configuration only; real limits must be grounded in measurements and expected load.

### 6.2. Checking Resolved Compose Config

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker inspect --format '{{.HostConfig.PidsLimit}}' "$(docker compose ps -q api)"
~~~

docker compose config displays the merged and interpolated Compose configuration. After services are created, inspect the container to verify the runtime received the intended limit.

### 6.3. Profile and Environment Considerations

Development environments may need extra processes for debugging or hot reload. Production usually needs tighter limits and configurations tailored closely to load. Do not accidentally use a development profile in production if it carries different pids limits or worker counts.

If using Compose override files, inspect the final output with docker compose config; values in another file may override the settings an operator thought were active.

## 7. Reading the pids Controller on Host and Inside Container

### 7.1. Viewing Task Count via docker stats

~~~bash
docker stats --no-stream api
~~~

The PIDS column shows the number of processes and threads Docker counts for the container. This is a quick observation metric to detect containers with abnormally growing task counts.

Displayed figures can be influenced by the runtime and platform counting rules. When precise investigation is required, cross-check against cgroup files and process/thread lists.

### 7.2. Checking Cgroup v2

In a Linux environment using cgroup v2 with an appropriate cgroup mount, you can check:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

If cgroup namespaces or mount layout cause those paths not to represent the container's exact cgroup, determine the cgroup path from the host and read the corresponding files. Not every image/container has permission or visibility into the full cgroup filesystem.

Illustrative output:

~~~text
pids.current: 74
pids.max: 200
pids.events:
max 3
~~~

This shows there are currently 74 tasks, the limit is 200, and task creation has been blocked 3 times over the counter's lifetime. Even with remaining headroom right now, max 3 indicates the workload previously hit the ceiling.

### 7.3. Checking Cgroup v1

On hosts using cgroup v1, the pids controller is typically mounted in its own hierarchy. The path may look like:

~~~text
/sys/fs/cgroup/pids/<path-to-container-cgroup>/
~~~

Key files remain pids.current, pids.max, and pids.events. The exact container path depends on Docker, the cgroup driver (systemd or cgroupfs), runtime, and how the host mounts hierarchies.

Do not hardcode one host's cgroup path into scripts intended for all machines. Use runtime tools, inspect, or monitoring systems that discover cgroup paths dynamically to avoid reading parent cgroups or other containers by mistake.

### 7.4. Viewing Processes and Threads

Inside a container with appropriate tools:

~~~bash
ps -eLf
ps -e -o pid,ppid,nlwp,stat,comm
~~~

NLWP typically indicates a process's thread count. You can use top -H to observe threads if the tool version supports it.

From the host, docker top api displays container processes per runtime capabilities. To inspect threads, use host tools capable of reading /proc with appropriate permissions. Minimal images may lack ps, top, or a shell; in those cases, observe from the host or use dedicated diagnostic tools.

## 8. Distinguishing pids Limit from RLIMIT_NPROC and pid_max

### 8.1. RLIMIT_NPROC and ulimit -u

ulimit -u typically displays the RLIMIT_NPROC limit for the process's real user. This limit controls the number of processes/tasks belonging to a user under OS semantics, not a dedicated container resource boundary.

If multiple containers run under the same UID on the host or share user namespaces in certain ways, per-user limits can have unintended effects across groups. Privileged accounts may also be handled differently for RLIMIT_NPROC.

The pids cgroup is better suited for enforcing limits per workload/cgroup because it groups tasks by resource group rather than solely by user ID.

### 8.2. kernel.pid_max

kernel.pid_max is the kernel/host PID space limit, not a process budget for a single container. When the host runs out of PIDs globally, multiple workloads can be impacted.

A container with its own PID namespace still consumes task resources from the host kernel. Cgroup limits control the portion of tasks a container can create and reduce the chance of one workload exhausting system-wide PID resources.

### 8.3. Comparison Table

| Mechanism | Scope | Purpose |
|---|---|---|
| PID namespace | PID visibility and numbering space | Isolates PIDs and process view |
| pids cgroup controller | Cgroup and child cgroups | Limits number of tasks created |
| RLIMIT_NPROC | Real user per process limits | Limits processes/tasks per user |
| kernel.pid_max | Entire kernel/host | Limits host PID number space |
| systemd TasksMax | Unit/slice per cgroup | Sets task limits for a service or service group |

These limits can coexist. Process-creation failures should be diagnosed across the full chain of limits, not just by checking --pids-limit.

## 9. Choosing an Appropriate Limit

### 9.1. Measure the Workload Before Setting Thresholds

No single pids limit fits every container. Measure task counts across states:

- Normal startup.
- Concurrent startup of multiple services.
- Normal load and peak load.
- Increased requests or consumers.
- Running migrations, backups, or background tasks.
- Slow dependencies causing requests and threads to wait longer.
- Rolling updates when multiple versions coexist.
- Debugging and running operational tools.

If you measure only while idle, the limit may be too low when the application hits real traffic.

### 9.2. Estimating the Budget

Break down by category:

| Component | How to Estimate |
|---|---|
| Main processes | Number of leader processes run by the app and init |
| Worker processes | Number of workers times processes per worker |
| Thread pools | Total threads for requests, I/O, schedulers, and background work |
| Runtime | GC, compiler/JIT, signal, housekeeping, or internal workers |
| Auxiliary processes | Scripts, exporters, agents, migrations, and child tasks |
| Reserve | Headroom for bursts, deploys, reconnects, and operational actions |

The limit should exceed the observed peak by a deliberate reserve margin. Headroom must be sufficient for the workload to recover and operate, yet not so huge as to negate host protection.

### 9.3. Avoid Multiplying Budgets Unchecked Across Replicas

If a service has 8 replicas and each container is allowed 300 tasks, the theoretical combined budget can reach 2,400 tasks, excluding other services. Account for container level, service level, and parent cgroup limits together.

As replicas scale up, total connection pools, workers, and threads also scale up. Per-container pids limits do not automatically guarantee the host has enough PIDs if replica counts are unchecked.

### 9.4. Avoid Setting Thresholds Too Tight

If the real peak is 90 tasks, setting a limit of 95 can cause a minor load bump to prevent the app from spawning threads. Look at high percentiles, deploy peaks, and operational needs, then choose a threshold with headroom. Track limit hits to adjust thoughtfully instead of raising the limit arbitrarily on every error.

## 10. Preventing PID Exhaustion in Applications

### 10.1. Limit Concurrency

- Set explicit worker process counts.
- Bound thread pools instead of spawning an unbounded thread per request.
- Use bounded queues and backpressure.
- Cap the number of consumers and parallel tasks.
- Avoid spawning a child process per request when a pool can be used.
- Apply timeouts and cancellation to long-waiting tasks.

Limiting application concurrency reduces created tasks and usually helps control CPU, memory, connection pools, and latency as well.

### 10.2. Reaping Processes and Handling Zombies

Parent processes must collect exit status of finished child processes with appropriate wait calls. If a child process exits without being reaped, it can become a zombie and retain a process table entry until reaped.

Zombies no longer execute and do not consume threads like running processes, yet they still occupy a process table entry and PID. Many zombies can exhaust PIDs or inflate task counts accounted to the cgroup.

An appropriate init process inside the container can adopt and reap orphan processes. Use --init when running Docker if the application does not handle this itself:

~~~bash
docker run -d \
  --init \
  --pids-limit 200 \
  --name worker \
  registry.example.com/team/worker:1.0
~~~

--init adds a lightweight init process to reap child processes and forward signals according to the init behavior used by Docker. It does not replace fixing an application that spawns processes unboundedly.

### 10.3. Signal Handling and Shutdown

Upon receiving SIGTERM, the application should stop accepting new work, stop spawning new workers, wait for in-flight tasks up to a deadline, and reap child processes. If the application fails to forward signals or a shell wrapper does not exec the main process, shutdown may not happen cleanly.

Combining an init process, exec-form ENTRYPOINT/CMD, and clear shutdown logic reduces orphan processes and zombies.

## 11. Security and Workload Isolation

A pids limit is a defensive layer against fork bombs or runaway task-creation bugs. It does not replace other security controls.

Combine with:

- Running applications as a non-privileged user when appropriate.
- Avoiding --privileged unless specifically required.
- Keeping seccomp profiles and capabilities minimal.
- Applying pids limits to untrusted workloads or workloads capable of spawning processes.
- Setting CPU/memory limits to control related resources.
- Bounding concurrency and queue sizes inside the application.
- Monitoring pids.events and alerting when approaching thresholds.
- Separating workloads by cgroup/slice so one service does not consume another's budget.

Too low a pids limit can break application functionality, while an excessively high or unset pids limit reduces protection against mass task creation. Choose thresholds based on real behavior and workload trust level.

## 12. Applying in Kubernetes and systemd

### 12.1. Kubernetes Pod PID Limit

Kubernetes can limit Pod process counts through the kubelet podPidsLimit setting. This is a node/kubelet configuration, not a standard resources.limits field declared per container in a PodSpec.

Pod limits are enforced through the Pod's cgroup as implemented by the runtime and kubelet. Containers in the same Pod share consumption of the Pod's PID budget. Thus, a sidecar spawning many threads can affect the application container in the same Pod.

Coordinate with cluster administrators to learn:

- Whether podPidsLimit is configured.
- Which cgroup driver and runtime are in use.
- Pod-level limits and parent cgroup limits.
- How monitoring displays PIDs/tasks per Pod and container.
- Node policies preventing aggregate Pod tasks from exhausting host resources.

Do not confuse Pod PID limits with CPU/memory requests and limits. Standard CPU/memory fields do not automatically set PID limits.

### 12.2. systemd TasksMax

On hosts using systemd, the TasksMax property can limit task counts for a service or slice. This is a systemd-level cgroup management mechanism.

Example service configuration:

~~~ini
[Service]
TasksMax=500
~~~

The value above is illustrative only. Determine budgets for services, child units, and limits at parent slices. When Docker uses the systemd cgroup driver, containers can reside under units/slices managed by systemd; ancestor limits can affect containers.

## 13. Diagnosing PID Exhaustion Errors

### 13.1. Symptoms to Watch For

Symptoms may include:

- Logs showing fork: Resource temporarily unavailable.
- Runtime failing to create threads or reporting pthread_create failures.
- Application throughput dropping once worker count hits a ceiling.
- docker exec failing to start a shell or command.
- Healthchecks spawning new processes and failing.
- PIDS in docker stats approaching the limit.
- pids.events incrementing the max counter.
- Zombie or thread counts rising continuously.

### 13.2. Investigation Procedure

1. Identify the failing container or service.
2. Check task count with docker stats --no-stream.
3. Inspect configuration with docker inspect and HostConfig.PidsLimit.
4. Check pids.current, pids.max, and pids.events in the exact cgroup.
5. List processes/threads from the host or inside the container if tools can still run.
6. Categorize tasks: workers, thread pools, child processes, zombies, or agents.
7. Check parent cgroup limits, RLIMIT_NPROC, and kernel.pid_max.
8. Identify what caused task growth and fix concurrency/lifecycle issues.
9. Adjust pids limit with headroom after understanding demand.
10. Monitor after deployment to confirm task counts and event counters stabilize.

### 13.3. Example Inspection Commands

~~~bash
# Process/thread count reported by Docker
docker stats --no-stream api

# Limit declared for the container
docker inspect --format '{{.HostConfig.PidsLimit}}' api

# Processes inside container (if image includes ps)
docker exec api ps -eLf

# Container configuration and logs
docker inspect api
docker logs --tail=200 api
~~~

If docker exec fails because the pids limit is exhausted, do not keep trying to open new shells because each attempt also needs to create a process. Use host-side inspection, Docker stats, cgroup files, or stop the workload per procedure to free tasks.

## 14. Lab Exercise: Limiting and Observing Task Counts

The lab below uses a lab container. Run only in a test environment.

### Step 1: Run a Container with a Small Limit

~~~bash
docker run -d \
  --name pids-lab \
  --pids-limit 40 \
  alpine:3.21 \
  sh -c 'while true; do sleep 30 & wait; done'
~~~

The container runs a shell and spawns sleep processes in a loop. The limit of 40 is a lab value for observation; real workloads must be measured before setting thresholds.

### Step 2: Observe Task Counts

~~~bash
docker stats --no-stream pids-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-lab
~~~

Observe the PIDS column and verify the configured limit.

### Step 3: Inspect the pids Controller

If cgroup files are mounted and visible inside the container:

~~~bash
docker exec pids-lab sh -c 'cat /sys/fs/cgroup/pids.current; cat /sys/fs/cgroup/pids.max; cat /sys/fs/cgroup/pids.events'
~~~

Paths may differ across cgroup v1/v2, Docker Desktop, rootless mode, and cgroup namespaces. If the command fails, check from the host at the actual cgroup path.

### Step 4: Observe Errors When Hitting the Threshold

In an isolated lab environment, you can use a test program that spawns multiple processes or threads to observe task-creation errors. Do not run fork bombs on workstations or shared hosts. Watch pids.events and confirm the max counter increments when the kernel denies task creation.

### Step 5: Clean Up

~~~bash
docker rm -f pids-lab
~~~

Verify the container is stopped and removed. You do not need to remove the Alpine image used for the lab.

## 15. Common Configuration Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Application fails on startup | Limit is lower than task count needed at startup | Measure startup peak and add headroom |
| CPU/RAM are low but threads cannot be created | pids limit was reached | Check pids.current, pids.max, and pids.events |
| ps shows few processes but PIDS is high | Some processes have many threads | Check thread count with ps -L or host tools |
| Raised pids limit but errors persist | Parent cgroup, RLIMIT_NPROC, or pid_max is limiting | Inspect the entire chain of limits |
| docker exec cannot run | Container has no task budget left to spawn a new process | Use host-side diagnostics and free tasks |
| PIDS grows continuously | Thread/process leak, unbounded queue, or zombies | Find task-creation source and fix lifecycle/concurrency |
| Hits limit during rolling update | Multiple workers or deploy tasks coexist | Account for peak during deploy and allocate budget |
| Container A impacts Container B | Both share a parent cgroup with a low limit | Separate slices or adjust parent budget |
| Healthchecks fail repeatedly | Healthcheck must spawn a process while cgroup is exhausted | Use external monitoring and investigate task exhaustion |

## 16. Checklist for Deploying pids Limits

Before releasing a workload, verify:

- Distinguished PID namespace from the pids cgroup controller.
- Included threads in the task budget.
- Measured startup, peak load, deploy, and background tasks.
- Set an appropriate --pids-limit or pids_limit.
- Verified HostConfig.PidsLimit after creating the container.
- Monitored PIDS, pids.current, pids.max, and pids.events.
- Checked parent cgroup limits, systemd TasksMax, and RLIMIT_NPROC.
- Worker pools, thread pools, and queues are bounded.
- Child processes are waited/reaped and shut down properly.
- An appropriate init process is present if the app needs orphan process handling.
- Workload is not granted privileged mode or unneeded capabilities.
- Tested limit-hit behavior in a lab environment.
- Reserved headroom for rolling updates, reconnects, and operational actions.
- Alerts are configured when task count nears the threshold or pids.events increases.

## 17. Conclusion

The PID namespace isolates how processes see and number PIDs; the pids cgroup controller limits how many tasks a workload can create. Because the controller counts threads as well, an application with few processes and a large thread pool can still hit the limit. When exceeded, the kernel rejects new task creation and applications commonly encounter errors like EAGAIN or Resource temporarily unavailable.

Docker provides --pids-limit, while Docker Compose provides pids_limit. On cgroup v2, pids.current, pids.max, and pids.events help track task count, limits, and blocked task-creation attempts. Inspect parent cgroup limits, RLIMIT_NPROC, and kernel.pid_max as well for complete diagnosis.

Pids limits are effective when chosen from task counts measured at startup, peak load, and deployment, with adequate headroom and continuous monitoring. Combining this limit with bounded concurrency, process reaping, clean shutdown, and minimal container privileges reduces the risk of a single workload exhausting its own or the host's PID resources.
