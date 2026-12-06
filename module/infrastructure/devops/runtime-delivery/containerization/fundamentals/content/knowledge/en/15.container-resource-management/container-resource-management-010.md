# Ulimit for File Descriptors or Process Resources and Scope of Enforcement

In the chapter **Resource Limits and Reading cgroups Behavior**, containers can have resource limits enforced across multiple layers. Linux provides a resource limit mechanism, commonly managed via the **ulimit** shell command, to place limits on a process and its child processes. Docker can configure these limits when creating containers. This mechanism is particularly important for file descriptor counts, process counts, stack sizes, core dump files, and several other resources.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on ulimit and Linux resource limits (RLIMIT), distinguishing soft/hard limits, per-process scope, configuration via Docker CLI and Compose, and the relationship between RLIMIT and cgroups.

After this lesson, learners can:

- Explain ulimit as a shell interface for viewing or changing certain Linux resource limits.
- Distinguish soft limits and hard limits.
- Read and configure file descriptor limits using nofile.
- Understand the nproc limit and distinguish it from the cgroups pids limit.
- Configure ulimit for containers using the Docker CLI and Docker Compose.
- Verify effective limits via /proc/PID/limits and prlimit.
- Recognize EMFILE, ENFILE, EAGAIN errors, and related causes.
- Choose the appropriate limit layer for each goal rather than using ulimit as a substitute for cgroups.

## 1. Ulimit and Linux Resource Limits

Ulimit is a built-in command in many shells, such as Bash, used to view or alter resource limits for the current shell. These limits are managed by the kernel via the getrlimit(2) and setrlimit(2) mechanisms.

Every process has resource limits. When a process spawns a child process via fork, limits are inherited; they are preserved across exec. Therefore, limits set in a shell typically apply to programs launched from that shell afterward.

Examples:

~~~bash
ulimit -a
ulimit -n
~~~

The first command displays limits supported by the shell. The second displays the soft limit for the number of file descriptors in standard Bash.

Common RLIMIT entries:

| RLIMIT Name | Meaning |
|---|---|
| RLIMIT_NOFILE | Number of file descriptors a process can open |
| RLIMIT_NPROC | Number of processes/tasks created by processes sharing the same real UID, per Linux semantics |
| RLIMIT_CORE | Maximum size of a core dump |
| RLIMIT_FSIZE | Maximum size of a file a process can create or extend |
| RLIMIT_STACK | Stack size of a process |
| RLIMIT_CPU | Maximum CPU time a process may use |
| RLIMIT_AS | Maximum virtual address space size |
| RLIMIT_MEMLOCK | Amount of memory that can be locked in RAM |
| RLIMIT_SIGPENDING | Number of pending signals per real UID |

Shells may use different short flags for individual limits. Consult help ulimit in Bash or your active shell's documentation before applying syntax.

## 2. Soft Limit and Hard Limit

Each resource limit usually has two values:

- **Soft limit:** the active threshold enforced by the kernel on the process. When reached, the corresponding operation can fail.
- **Hard limit:** the ceiling to which the soft limit can be raised. A process without sufficient privileges cannot raise its hard limit past this value.

The soft limit must be less than or equal to the hard limit.

View both values for file descriptors in Bash:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

The -S option selects the soft limit, and -H selects the hard limit. In Bash, omitting -S or -H typically applies the change to both limits.

For example, set the nofile soft limit to 4096 while keeping the hard limit at 65535:

~~~bash
ulimit -Sn 4096
ulimit -Hn
~~~

The current process and child processes inherit the soft limit of 4096. If the hard limit is 65535, a process with appropriate privileges can raise its soft limit up to that value.

Set both values:

~~~bash
ulimit -n 4096
ulimit -Sn
ulimit -Hn
~~~

When you need to increase a limit, inspect the hard limit first. If the hard limit is already low, raising only the soft limit cannot exceed that ceiling.

## 3. Scope of Enforcement for ulimit

Resource limits belong to a **process**, not a global setting for every process on the host.

~~~mermaid
flowchart TD
    SHELL["Shell process<br/>soft/hard RLIMIT"] --> APP["Application launched by shell"]
    APP --> CHILD["Child processes"]
    OTHER["Another independent process"] --> OWN["Own RLIMIT set"]
    subgraph CG["Container cgroup"]
        APP
        CHILD
    end
    CG --> CGR["Cgroup limits: CPU, memory, pids..."]
~~~

Processes in the same container can have different RLIMITs if they are launched with different configurations or if a process modifies its own limits. Cgroups, on the other hand, group those processes together to enforce aggregate resource limits.

Key points to remember:

- Changing ulimit in one terminal does not change limits on other independent processes.
- Setting ulimit in a shell typically affects child processes launched afterward.
- Limits of an already running process do not automatically change just because an operator runs ulimit in another shell.
- A process can lower its own soft limit; raising a hard limit requires appropriate privileges.
- ulimit configurations passed at container creation are applied by the runtime to container processes per the container configuration.

### Example of Shell Scope

~~~bash
ulimit -n 4096
python3 server.py
~~~

The Python process launched from the shell inherits the nofile limit. If you open another terminal and set ulimit -n 8192, the Python process already running from the first terminal does not change its limits automatically.

### Modifying Limits on a Running Process

On Linux, prlimit can view or adjust certain resource limits of a process by PID, provided the caller has sufficient privileges:

~~~bash
prlimit --pid 1234
prlimit --pid 1234 --nofile=4096:65535
~~~

The soft:hard syntax specifies both values. The ability to raise the hard limit depends on caller privileges and kernel limits. After changing it, re-check /proc/1234/limits.

Do not use prlimit to alter limits casually in production without understanding the process, permissions, and impact on child processes.

## 4. What Is a File Descriptor?

A file descriptor (FD) is an integer a process uses to reference an open I/O object. Objects can include:

- Regular files.
- TCP or UDP sockets.
- Pipes or FIFOs.
- Terminals.
- Event descriptors, epoll instances, or certain other kernel objects.

Three standard descriptors are normally open in a Unix process:

| FD | Name | Purpose |
|---:|---|---|
| 0 | stdin | Standard input stream |
| 1 | stdout | Standard output stream |
| 2 | stderr | Standard error stream |

A server handling many concurrent connections can use one FD per socket, in addition to log files, configuration files, pipes, and other internal descriptors. When open FD count hits the limit, opening new files or sockets can fail.

## 5. RLIMIT_NOFILE and File Descriptor Limits

RLIMIT_NOFILE limits the number of file descriptors a process can open. On Linux, the limit value expresses an upper bound on descriptor numbers; allocated descriptors receive numbers smaller than the limit value.

Check limits:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Count descriptors currently open by the shell:

~~~bash
ls -1 /proc/$$/fd | wc -l
~~~

View descriptors of another process:

~~~bash
ls -1 /proc/1234/fd | wc -l
~~~

The /proc/PID/fd directory holds symlinks to objects currently opened by the process. Access may be restricted by user permissions, ptrace policy, or security configurations.

### When Does an Application Need Higher nofile?

Workloads that commonly need many FDs:

- Reverse proxies or API servers with many concurrent connections.
- Databases managing many clients and data files.
- Message brokers maintaining many sockets.
- Applications processing many files or pipes.
- Observability agents collecting logs and metrics from many sources.

Do not raise nofile by guesswork. Measure active connections, open FDs, peak growth, and process count in the container.

### The EMFILE Error

When a process hits RLIMIT_NOFILE, syscalls opening new files or sockets typically return EMFILE (Too many open files).

Symptoms can include:

- Unable to accept new connections.
- Unable to open log or configuration files.
- New requests failing even though CPU and memory remain available.
- Application logging Too many open files errors.

Increasing nofile can resolve the error if the limit was genuinely too low. However, if the application is leaking FDs or failing to close sockets/files, raising the limit only delays the failure.

## 6. Per-Process Limits and System-Wide Limits

RLIMIT_NOFILE is a per-process limit. Linux also enforces a system-wide file handle limit.

Distinguish two errors:

- **EMFILE:** the process hit its own FD limit.
- **ENFILE:** the system exhausted global file handle resources or hit the related limit.

Check system-wide file handle limits:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

file-max is the system-wide file handle threshold. It is not the same kind of limit as ulimit -n.

Linux also has fs.nr_open, the maximum value a process can set for RLIMIT_NOFILE:

~~~bash
cat /proc/sys/fs/nr_open
~~~

A process cannot raise nofile beyond what the kernel permits, even if container config requests a higher value. Host permissions and configuration still apply.

## 7. Configuring nofile When Running Containers with Docker CLI

Docker allows setting ulimits at container creation using the --ulimit option.

Example setting soft 4096 and hard 65535:

~~~bash
docker run -d \
  --name api \
  --ulimit nofile=4096:65535 \
  my-api:1.0
~~~

Setting soft and hard equal:

~~~bash
docker run -d \
  --name api \
  --ulimit nofile=65535:65535 \
  my-api:1.0
~~~

Multiple limit types can be configured:

~~~bash
docker run -d \
  --name worker \
  --ulimit nofile=65535:65535 \
  --ulimit core=0 \
  --ulimit fsize=104857600:104857600 \
  my-worker:1.0
~~~

In this example:

- nofile sets the FD limit.
- core equal to 0 prevents processes from creating core dumps under this limit.
- fsize limits the size of files a process can create or extend; the value is in bytes.

Choose values based on workload and operational policy. Do not set all limits to extremely high numbers without evaluating host impact.

## 8. Declaring ulimits in Docker Compose

Compose supports the ulimits field per service.

Example:

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile:
        soft: 4096
        hard: 65535
      core: 0

  worker:
    image: my-worker:1.0
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
      nproc: 2048
~~~

Each service can have its own limits. The API is configured with soft nofile 4096 and hard 65535; the worker has nofile 8192 for both soft/hard and nproc 2048.

You can specify a single numeric value when you want soft and hard equal:

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile: 65535
~~~

After updating a Compose file, recreate the container so the new runtime configuration takes effect:

~~~bash
docker compose up -d --force-recreate api
~~~

Changing ulimit configuration does not automatically update limits on processes in an already running container. Inspect the new container after recreating it.

## 9. Default Container Configuration in Docker Daemon

Docker Engine can declare default-ulimits in daemon configuration to apply by default to containers unless a container/service specifies its own values.

Partial example of /etc/docker/daemon.json on Linux:

~~~json
{
  "default-ulimits": {
    "nofile": {
      "Name": "nofile",
      "Soft": 4096,
      "Hard": 65535
    }
  }
}
~~~

This is an abbreviated configuration example; if daemon.json already has content, merge the JSON rather than overwriting existing settings. Changing daemon configuration may require restarting Docker Engine and affect running workloads, so perform it following host administration procedures.

Default ulimits help standardize defaults, though individual services may still need different limits. Prefer declaring limits per workload when application requirements differ.

## 10. RLIMIT_NPROC and Process Count

RLIMIT_NPROC limits the number of processes/tasks that processes sharing the same real user ID can create on Linux. Linux includes threads in this task group. When hit, creating new processes or threads can fail with EAGAIN.

In Bash, ulimit -u typically views or sets the nproc limit:

~~~bash
ulimit -Su
ulimit -Hu
~~~

Docker CLI:

~~~bash
docker run -d \
  --name worker \
  --ulimit nproc=2048:2048 \
  my-worker:1.0
~~~

Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    ulimits:
      nproc:
        soft: 2048
        hard: 2048
~~~

### Why Is nproc Different from pids limit?

RLIMIT_NPROC is tied to the real UID. If multiple processes or containers use the same UID on the host, the limit can affect the entire group of processes sharing that UID, depending on user namespace mapping.

The cgroup pids controller limits the number of tasks inside a cgroup. Docker provides options such as --pids-limit to limit a container's process/task count by cgroup:

~~~bash
docker run -d \
  --name worker \
  --pids-limit 256 \
  my-worker:1.0
~~~

The two mechanisms have different goals and scopes:

| Mechanism | Primary Scope | Purpose |
|---|---|---|
| RLIMIT_NPROC / ulimit -u | Processes/tasks sharing the same real UID per Linux semantics | Limits how many processes/tasks a UID can create |
| Cgroup pids controller | Task group within a cgroup | Limits total tasks of a workload/container |

If the goal is to protect the host from one container spawning too many processes, the cgroups pids limit expresses container scope more clearly. Do not use nproc as a direct substitute for --pids-limit.

## 11. Other Process Resource Limits

Beyond nofile and nproc, Docker can configure several other RLIMITs if supported by the runtime and host.

| Limit | Meaning | Common Bash Command |
|---|---|---|
| Core file size | Maximum core dump size | ulimit -c |
| File size | Maximum file size | ulimit -f |
| Stack size | Stack size | ulimit -s |
| CPU time | Cumulative CPU time of a process | ulimit -t |
| Virtual memory | Virtual address space | ulimit -v on supporting shells |
| Locked memory | Memory lockable in RAM | ulimit -l on supporting shells |

Example setting core dump and stack limits in Docker:

~~~bash
docker run --rm \
  --ulimit core=0 \
  --ulimit stack=8388608:8388608 \
  my-app:1.0
~~~

The stack value in this example is in bytes. Check limits and units in the documentation for your active Docker, shell, and operating system.

## 12. Ulimit Does Not Replace Cgroup CPU and Memory Limits

A common mistake is using ulimit to limit all CPU or RAM of a container. RLIMIT and cgroups operate at different scopes.

- RLIMIT_CPU caps cumulative CPU time of a single process; it does not apportion CPU between a container and other workloads.
- RLIMIT_AS caps virtual address space of a single process; it is not equivalent to a container's total memory limit.
- The cgroup CPU controller manages CPU utilization of a process group.
- The cgroup memory controller manages aggregate memory utilization of a process group.
- The cgroup pids controller caps task count in a group.

Docker provides resource configurations such as:

~~~bash
docker run -d \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 256 \
  my-worker:1.0
~~~

These options control resources at the container/cgroup level. They complement ulimit rather than replacing per-process nofile or core limits.

## 13. Verifying Actual Limits Inside a Container

After creating a container, do not rely solely on the Compose file or run command. Verify the limits the process actually received.

### Checking from Inside the Container

~~~bash
docker exec api sh -c 'ulimit -Sn; ulimit -Hn; ulimit -Su; ulimit -Hu'
~~~

The shell inside the image may not support full Bash syntax. If Bash is required, ensure the image contains Bash; otherwise, use syntax compatible with the default shell.

### Checking /proc/PID/limits

~~~bash
docker exec api sh -c 'cat /proc/1/limits'
~~~

/proc/1/limits shows the resource limits of PID 1 inside the container. This inspects the main process directly rather than just inspecting a newly spawned debug shell.

Example line:

~~~text
Max open files            4096                 65535                files
~~~

The two numeric columns show the soft and hard limits respectively. Resource names and formatting depend on the kernel.

### Checking from the Host

Get the container's host PID:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Then inspect:

~~~bash
cat /proc/12345/limits
~~~

Replace the example PID with the actual PID. On Linux, host /proc can display container process limits when permissions allow.

## 14. Distinguishing ulimit in Shell, Dockerfile, and Container Runtime

Not every place where you can type ulimit has the same effect.

| Where Configured | Scope |
|---|---|
| Host terminal shell | That shell and child processes launched from it |
| RUN ulimit in Dockerfile | Shell/build step process during build, not the container runtime default |
| ulimit in entrypoint | Entrypoint process and child processes after setting the limit, if permitted |
| Docker --ulimit | Resource limits configured for container processes at container creation |
| Compose ulimits | Resource limits configured for the service/container |
| Cgroup settings | Aggregate limits for a group of processes in a cgroup |

The following is not a reliable way to configure runtime ulimits:

~~~dockerfile
RUN ulimit -n 65535
~~~

The RUN instruction executes only within a build step. The build step's shell process exits once the command finishes; that limit does not persist as the container's runtime configuration.

It can be set in an entrypoint:

~~~sh
#!/bin/sh
ulimit -n 65535
exec /app/server
~~~

This approach depends on the hard limit inherited by the entrypoint process and permissions to raise limits. For consistent configuration, declare ulimits in Docker CLI, Compose, or daemon default-ulimits.

## 15. Docker Desktop, Rootless, and Host Limits

Linux containers on Docker Desktop run inside a Linux environment managed by Desktop. Resource limits are ultimately enforced by that Linux environment's kernel; VM/backend resource limits and Desktop settings can also affect workloads.

With rootless Docker Engine or user namespace remapping:

- Daemon privileges and user namespaces can restrict the ability to raise hard limits.
- Container UIDs may map to different UIDs on the host.
- Some RLIMITs have real-UID semantics, so effective scope must be verified inside the active namespace.
- Do not assume configurations on rootful Docker Engine behave identically in every rootless setup.

The host also has kernel and service-manager limits. For a daemon running under systemd, limits on the dockerd process itself are separate from ulimits configured for containers. If dockerd runs out of FDs, the daemon can fail while managing containers or networks even when every container has a high nofile limit.

To set defaults for containers, use Docker daemon's default-ulimits. To adjust limits for the dockerd service itself, administrators must inspect the corresponding systemd/service configuration. Do not confuse these two configuration layers.

## 16. Diagnosing File Descriptor and Process Limit Errors

When an application reports process-resource errors, identify the error type and exact PID first.

| Symptom | Possible Cause | Check |
|---|---|---|
| EMFILE / Too many open files | Process hit RLIMIT_NOFILE | /proc/PID/limits, /proc/PID/fd |
| ENFILE | System-wide file handles exhausted or file-max hit | /proc/sys/fs/file-nr, file-max |
| EAGAIN on fork/thread | RLIMIT_NPROC, pids cgroup, or system limit | ulimit -u, pids.current, pids.max |
| Process cannot raise soft limit | Soft limit reached hard limit or lacks permission | ulimit -Sn, ulimit -Hn |
| Docker daemon fails opening files/sockets | dockerd or host limit | /proc/<dockerd-pid>/limits, daemon FDs |
| One process fails while debug shell does not | Process has different RLIMITs than debug shell | Inspect exact /proc/PID/limits |

### Counting a Process's File Descriptors

~~~bash
PID=1234
find /proc/$PID/fd -maxdepth 1 -type l | wc -l
~~~

To view types of open objects:

~~~bash
ls -l /proc/1234/fd
~~~

Repeat the measurement under high load to find peak usage. Note that reading /proc/PID/fd may be restricted by access permissions.

### Checking the pids Cgroup

In cgroup v2, you can inspect:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Actual paths depend on cgroup namespaces and how the runtime mounts the cgroup filesystem. If the files are not at the mount root, locate the corresponding cgroup path.

## 17. Procedure for Selecting and Applying Limits

When configuring ulimits for a service, follow these steps:

1. **Identify the error or goal:** need more sockets, limit file opening, limit processes, or limit core dumps?
2. **Identify the process:** locate the PID of the real application, not just a debug shell.
3. **Measure current usage:** open FDs, task counts, peak levels, and growth rate.
4. **Check soft/hard values:** read /proc/PID/limits or use prlimit.
5. **Select the right layer:** RLIMIT for processes; cgroups for aggregate container resources; sysctl for host-wide kernel limits when genuinely required.
6. **Set limits:** use Docker CLI, Compose, or daemon default-ulimits.
7. **Recreate the container:** so the runtime applies the new configuration.
8. **Verify:** re-check PID 1 and application processes, and watch logs as load increases.
9. **Monitor the host:** ensure the new values do not push total demand past kernel or host capacity.

Do not set nofile extremely high merely to hide an FD leak. Do not set nproc so low that the application cannot spawn required workers or threads. Test with a representative workload.

## 18. Lab: Configuring nofile for an API Service

Suppose an API handles many concurrent connections and requires soft nofile 16384, hard nofile 32768.

### Step 1: Configure in Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile:
        soft: 16384
        hard: 32768
~~~

### Step 2: Create or Recreate the Container

~~~bash
docker compose up -d --force-recreate api
~~~

### Step 3: Check PID 1

~~~bash
docker compose exec api sh -c 'cat /proc/1/limits'
~~~

Find the Max open files line and confirm the two values are 16384 and 32768.

### Step 4: Check the Application Process

If the application is not PID 1, find the process's PID:

~~~bash
docker compose exec api ps
~~~

Then read /proc/<PID>/limits inside the container. If the process is launched via an entrypoint, verify it receives the expected limits.

### Step 5: Monitor FDs Under Rising Load

~~~bash
docker compose exec api sh -c 'ls -1 /proc/1/fd | wc -l'
~~~

If the application has a PID other than 1, substitute that PID into the path. Compare open FD count against the soft limit under normal and peak load.

## 19. Lab: Distinguishing nproc from pids limit

Declare in Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    ulimits:
      nproc:
        soft: 4096
        hard: 4096
    pids_limit: 256
~~~

The two settings serve different purposes:

- nproc sets RLIMIT_NPROC by real UID.
- pids_limit sets the cgroup task limit for the container.

Verify inside the container:

~~~bash
docker compose exec worker sh -c 'ulimit -u; cat /proc/1/limits'
~~~

Check the pids controller if the cgroup filesystem is mounted and accessible:

~~~bash
docker compose exec worker sh -c 'cat /sys/fs/cgroup/pids.current; cat /sys/fs/cgroup/pids.max'
~~~

If the container uses cgroup v1 or a different cgroup mount, paths and file names may differ. The goal is to verify both process RLIMITs and container cgroup limits.

## 20. Common Misconceptions

**"ulimit set on the host automatically applies to every container."** Host shell ulimits apply to that shell and child processes launched from it. Containers have their own resource limit configurations applied by the runtime.

**"Changing ulimit in another shell changes a running process."** Existing processes do not automatically pick up new values. Configure at process creation or use a PID limit management tool with sufficient privileges.

**"Soft limit and hard limit are two values you can set arbitrarily."** Soft limit cannot exceed hard limit; an unprivileged process cannot raise its hard limit.

**"Raising nofile solves all Too many open files errors."** EMFILE usually relates to the per-process limit, whereas ENFILE relates to system-wide file handles. FD leaks must also be fixed in the application.

**"nproc is the dedicated process count limit of a single container."** On Linux, RLIMIT_NPROC has real-UID semantics. The cgroup pids controller limits tasks within a workload's cgroup.

**"ulimit -n in a Dockerfile configures runtime."** A RUN instruction only affects the build step. Use Docker --ulimit, Compose ulimits, or daemon defaults for runtime.

**"RLIMIT_CPU limits a container's CPU quota."** RLIMIT_CPU caps cumulative CPU time of a process. Container CPU quota/weight is managed by cgroups.

**"Containers with high nofile cannot exhaust host FDs."** Each process has its own limit, yet the host still has file-max and other kernel limits; multiple containers can collectively exhaust system-wide resources.

## 21. Check Your Understanding

Explain or work through the following scenarios:

1. An API reports EMFILE while the host still has plenty of file handles. Which PID's limits and FDs should you inspect?
2. Distinguish soft nofile 4096 from hard nofile 65535. Which value can an unprivileged application raise itself?
3. Why does running ulimit -n 8192 in a host terminal not alter PID 1 of an already running container?
4. A container has multiple worker processes opening files. Does nofile apply per process or to the container's total FD count?
5. Why can nproc affect multiple processes sharing the same real UID, and when should you use pids_limit?
6. Docker Compose declared ulimits.nofile, yet the old container still shows the old limit. What must be done?
7. Distinguish EMFILE from ENFILE and identify the system file you can inspect for the host-wide limit.
8. Why does RUN ulimit -n 65535 in a Dockerfile fail to configure the runtime limit?
9. When should RLIMIT_CPU be used, and why does it not replace cgroup CPU quota?
10. A process cannot raise its soft limit to the desired value. Which hard limit and permissions must be checked?

## 22. Key Takeaways

- ulimit is a shell interface for viewing or changing Linux resource limits of the shell and child processes.
- RLIMITs belong to processes; soft limit is the active threshold, and hard limit is the ceiling to which the soft limit can be raised.
- RLIMIT_NOFILE limits file descriptors per process; EMFILE usually indicates the process hit this limit.
- file-max is the system-wide file handle limit; ENFILE differs from EMFILE.
- RLIMIT_NPROC has real-UID semantics on Linux; the cgroup pids controller limits tasks within a container group.
- Docker CLI uses --ulimit; Docker Compose uses ulimits; Docker daemon can set default-ulimits.
- RUN ulimit in a Dockerfile only affects the build step; runtime settings must be configured at the runtime layer.
- Inspect /proc/PID/limits to see the process's actual limits, not just a debug shell.
- RLIMITs and cgroups complement each other: RLIMITs act per process, while cgroups control aggregate workload resources.
- Measure usage before raising limits and check host limits as well to avoid shifting failures from the container to the entire system.
