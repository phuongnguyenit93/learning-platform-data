# Observing a Container's Namespaces and Cgroups

A Linux container typically sees a different process list, filesystem tree, network interfaces, and hostname from the host. It is also allocated shares of CPU, memory, and task counts depending on configuration. Two Linux mechanisms play central roles: **namespaces** (partitioning resource views) and **control groups – cgroups** (accounting, dividing, and limiting resource usage). Knowing the names of both mechanisms is not enough for security: operators must **observe running state, compare vantage points, confirm active enforcement, and identify what is not isolated**.

This lesson belongs to the **Process Isolation** chapter of **DEVSECOPS_CONTAINER_SECURITY**. Its goal is practicing how to read available evidence across Linux, Docker, and Kubernetes to determine precisely **what a container sees**, **what it shares**, **which privileges/resources it receives**, and the boundaries when deploying images, Pods, secrets, and runtime monitoring. These techniques underpin threat modeling, workload hardening, misconfiguration detection, and incident response.

> Practice scope: use test containers on an authorized Linux machine/VM or Docker Desktop, and a lab Kubernetes namespace if available. Favor **read-only** commands. Neither `--privileged`, `CAP_SYS_ADMIN`, breaking isolation, nor reading real secrets is required to complete this lesson.

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the differences among Linux namespaces, cgroups, Linux capabilities, seccomp, SELinux/AppArmor, and Kubernetes policies.
2. Identify the main namespaces (PID, mount, network, UTS, IPC, user, cgroup, time), read `/proc/<pid>/ns/*` paths, and cross-check namespace IDs across processes.
3. Distinguish cgroup v1 and v2; read `/proc/self/cgroup`, `/sys/fs/cgroup`, and key limit/stat files for CPU, memory, and PIDs.
4. Reconcile observations inside a container against `docker inspect`, `docker stats`, the Linux host, or Pod specs without mistaking a namespace ID for actual privileges.
5. Spot signs of host namespaces, missing/misconfigured resource limits, and excessive privileges; compile an evidence-backed observation table and mitigations.
6. Explain why having multiple namespaces and cgroups enabled **still does not automatically prove a workload is secure**.

## 1. Separating Two Questions: "What Does It See?" and "How Much May It Use?"

**Namespaces** provide a private view of a kernel resource class to one or more processes. For example, a PID namespace alters the visible set of PIDs; a network namespace determines the set of interfaces and routes; a mount namespace governs the mount tree. Two processes can share one specific namespace while remaining separated in others.

**Cgroups** organize processes/tasks into a resource-management tree. Controllers like `cpu`, `memory`, `pids`, and `io` can account usage and/or enforce limits depending on the kernel, cgroup version, and configuration. Cgroups are **not a security isolation boundary for filesystems, networking, or identities**.

| Question | Mechanism to observe | Example evidence |
| --- | --- | --- |
| Which PID 1 does the process inside see? | PID namespace | `/proc/self/ns/pid`, `/proc/1/status`, `ps` |
| Which mounts/rootfs does the container see? | Mount namespace + mount setup | `/proc/self/ns/mnt`, `/proc/self/mountinfo` |
| Which network space do interfaces, routes, and ports belong to? | Network namespace | `/proc/self/ns/net`, `ip addr`, `ip route` |
| What machine/container name is displayed? | UTS namespace | `/proc/self/ns/uts`, `hostname` |
| Does the process map UID/GID differently from host? | User namespace + credentials | `/proc/self/ns/user`, `/proc/self/uid_map`, `/proc/self/gid_map` |
| How much CPU and memory are used/capped? | Cgroups | `cpu.max`, `memory.max`, `memory.current`, or corresponding v1 files |
| Are syscalls blocked / privileges reduced? | Seccomp, capabilities, LSM | `/proc/self/status`, Pod/container security context, policies |
| Who can edit Deployments or attach volumes/secrets? | Kubernetes API/RBAC/admission | Pod spec, Role/RoleBinding, audit, and admission policies |

Conceptual diagram:

~~~mermaid
flowchart TB
    K["Single Linux kernel"]
    K --> NS["Namespaces: resource views"]
    K --> CG["Cgroups: resource accounting/limits"]
    K --> ACCESS["Privilege mechanisms: UID/GID, capabilities, LSM, seccomp"]
    NS --> N1["PID / mount / network / UTS / IPC"]
    NS --> N2["User / cgroup / time (when supported)"]
    CG --> C1["CPU, memory, pids, I/O..."]
    ACCESS --> P1["Read/write rights, syscalls, privileges"]
    N1 --> PROC["Container processes"]
    N2 --> PROC
    C1 --> PROC
    P1 --> PROC
~~~

A Pod with its own PID namespace and a memory limit can still hold broader secret-read rights than necessary or have a host socket mounted. Observe **namespaces + cgroups + privileges + actual mounts/network** rather than picking one metric alone.

## 2. Namespace Types and What They Do Not Guarantee

| Namespace | Typical identifier in `/proc/<pid>/ns` | Role | Limitations to remember |
| --- | --- | --- | --- |
| **PID** | `pid`, sometimes `pid_for_children` | How processes see PIDs and process relationships | Does not automatically block interaction via sockets, files, APIs, or kernel |
| **Mount** | `mnt` | Mount table/tree visible to processes | Bind mounts/volumes can still point to shared data |
| **Network** | `net` | Interfaces, routes, ports, netns-scoped network stack | Outbound connectivity depends on CNI, firewalls, egress policies |
| **UTS** | `uts` | System hostname and domain name | A different hostname does not equal access-privilege isolation |
| **IPC** | `ipc` | Certain System V IPC and POSIX message queues | Sharing via files, sockets, or network can still exist |
| **User** | `user` | User/group ID mapping, capability privilege scope | "Root in container" and host UID may differ or match depending on mapping |
| **Cgroup** | `cgroup` | Process's view of cgroup paths | Does not create CPU/memory limits; must read controllers |
| **Time** | `time`, `time_for_children` | Permits offset differences for certain monotonic/boottime clocks | Does not create a separate real-time clock or security policy |

**Availability depends on kernel, runtime, and configuration.** A container does not necessarily isolate all eight namespaces. For instance, a workload with `hostNetwork: true` shares the node's network namespace; Kubernetes can share PID namespaces within a Pod via `shareProcessNamespace: true` or use `hostPID: true`. User and time namespaces are not enabled by default on every system.

### 2.1. Namespace IDs and Their Exact Meaning

On Linux, `/proc/<pid>/ns/<type>` is typically a symlink whose target looks like:

~~~text
pid:[4026532768]
mnt:[4026532764]
net:[4026532801]
~~~

The number in brackets identifies the kernel namespace object at the moment of observation. When two links of the same type show the same namespace inode/identifier, those two processes belong to the same namespace of that type at that moment. When they differ, they are in different namespaces. **Never infer** security strength, container count, or creation order from higher/lower numbers; IDs can be reused once an object is destroyed.

There is no **single monolithic namespace**: a process can share `net` with the host while having separate `pid` and `mnt`; or containers in the same Pod can share `net` while having separate `mnt`.

### 2.2. PID Namespaces and PID 1

In a dedicated PID namespace, the first process usually holds PID 1 *from the inside view*; on the Linux host it carries a different PID. A process can show `NSpid` in `/proc/<pid>/status` if procfs conditions and namespace relationships allow; the sequence reflects PIDs across the namespace chain from the mounted procfs's vantage point.

PID 1 inside a container carries duties for signal handling and reaping child processes. An application that ignores `SIGTERM` or fails to reap zombies causes operational issues. A lightweight init or proper process/signal design resolves this, yet **PID 1 does not create host root privileges**.

### 2.3. Mount, User, and Time Namespaces Must Be Read in Context

- **Mount namespaces** isolate the mount view; bind mounts, persistent volumes, Secret volumes, or `hostPath` can still bridge to resources outside the rootfs.
- **User namespaces** map UID/GIDs from an inner namespace to different outside IDs. Properly configured, they reduce the impact of container root on the host; however, certain workloads, volumes, and runtimes require verifying compatibility and effective permissions.
- **Time namespaces** can offset certain clocks inside the namespace; that does not mean the container can hide timestamps from the host, nor does it replace log time synchronization during investigations.

## 3. How Linux Represents Process Namespaces

Key information typically resides in **procfs**, notably at these paths:

| Path | Observed content | Notes |
| --- | --- | --- |
| `/proc/self/ns/` | Namespaces of the calling process | `self` points to the executing process; invoking via a sub-utility may have a PID different from the shell |
| `/proc/1/ns/` | Namespaces of PID 1 in the current view | May not be the application process you expect in Pod/host-PID modes |
| `/proc/<pid>/ns/` | Namespaces of a specific PID | Constrained by read permissions and process lifecycle |
| `/proc/self/status` | `NSpid`, UID/GID, `CapEff`, `NoNewPrivs`, `Seccomp`... | One piece of the picture; does not replace active policies |
| `/proc/self/uid_map` and `gid_map` | ID mappings in the user namespace | Mappings differ among Docker rootless, rootful, and Kubernetes |
| `/proc/self/mountinfo` | Active mounts, IDs, mount points, propagation | May reveal internal paths; does not prove data isolation |
| `/proc/self/cgroup` | Cgroup membership across hierarchies | Displayed path depends on cgroup namespace and v1/v2 |
| `/proc/self/ns/pid_for_children` | PID namespace for newly spawned children | Can differ from `pid` after `unshare` in special cases |

Example reading namespaces of the current shell inside a Linux container that has `readlink`:

~~~sh
for name in mnt pid net uts ipc user cgroup time; do
  if [ -e "/proc/self/ns/$name" ]; then
    printf '%-7s ' "$name"
    readlink "/proc/self/ns/$name"
  else
    printf '%-7s %s\n' "$name" "not visible/supported"
  fi
done
~~~

Ultra-minimal images may lack `sh` or `readlink`; in those cases, use a lab image with inspection tools, or authorized node/runtime telemetry. The command above observes only the process view and **requires no access to host namespaces**.

### 3.1. Checking Process Privileges and Attributes

~~~sh
# Select fields typically helpful for evaluating a process.
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' /proc/self/status

# UID/GID mappings when exposed by /proc.
cat /proc/self/uid_map
cat /proc/self/gid_map

# Mounts from the process's perspective.
head -n 15 /proc/self/mountinfo
~~~

**Interpret carefully:**

- `CapEff` is a bitmask of effective Linux capabilities; decode and map it against kernel capability definitions before concluding which privileges exist. Do not treat "process is non-0 UID" as proof that all special privileges are absent.
- `NoNewPrivs: 1` indicates the kernel set `no_new_privs`, preventing certain privilege-escalation paths via `execve`; it does not drop already-held privileges.
- `Seccomp: 2` typically indicates filter mode; **you cannot tell which syscalls the filter allows or blocks from the number 2 alone**. Check the policy/profile and runtime enforcement.
- Differing `NSpid` values do not prove perfect host/PID isolation, especially if procfs is mounted differently or the Pod uses host PID.

### 3.2. Distinguishing Comparing Namespaces from "Entering" Namespaces

**Comparing:** reading `/proc/<pid>/ns/*` symlinks is an observation operation when permitted by the kernel. **Entering:** tools like `nsenter` and the `setns()` syscall place a process into an existing namespace, usually requiring elevated privileges and potentially widening access. This lesson focuses on **metadata comparison**; there is no need to run `nsenter` into host namespaces or alter kernel configurations.

## 4. Cgroups: Resource Allocation Trees and v1/v2 Differences

Linux cgroups manage groups of processes/tasks within hierarchies. Cgroups can **account consumption** and, when controllers are enabled and configured, **cap or distribute** certain resources. The kernel/init system, Docker/containerd/CRI, kubelet, and management tools coordinate to configure them.

### 4.1. Cgroup v1 and Cgroup v2

| Feature | **Cgroup v1** | **Cgroup v2** |
| --- | --- | --- |
| Organization | Controllers can reside in separate hierarchies | Single unified hierarchy |
| `/proc/self/cgroup` | Often multiple lines: `id:cpu,cpuacct:/...`, `id:memory:/...` | Usually a `0::/...` line |
| File locations | Often `/sys/fs/cgroup/memory/...`, `cpu/...`, `pids/...` | Usually under one `/sys/fs/cgroup` tree with `memory.max`, `cpu.max`, `pids.max`... |
| CPU quota | `cpu.cfs_quota_us`, `cpu.cfs_period_us` | `cpu.max` |
| Memory limit | `memory.limit_in_bytes` | `memory.max` |
| PIDs | `pids.max` | `pids.max` |
| Controller management | Distributed across hierarchies | Delegation and `cgroup.subtree_control` follow specific rules |

A host may use unified v2, v1, or hybrid setups; never assume every environment matches. Example version check from **inside a container**:

~~~sh
cat /proc/self/cgroup
if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
  echo "Unified cgroup v2 indicator"
  cat /sys/fs/cgroup/cgroup.controllers
else
  echo "cgroup.controllers not found at standard v2 location"
  echo "Check /proc/self/mountinfo and host configuration before concluding."
fi
~~~

**Common confusion:** `cgroup.controllers` lists controllers available at the current level, whereas `cgroup.subtree_control` governs controllers enabled for distribution to child levels. Seeing a controller's name **does not prove a limit has been configured**. In some containers, cgroup paths appear relative to the cgroup namespace, potentially `/`, even though on the host the process sits under a longer path.

### 4.2. Limits, Usage, and Events

To conclude whether a container is resource-constrained, distinguish three categories:

1. **Limits:** e.g., `memory.max` shows the memory ceiling in cgroup v2; `max` means no direct ceiling set at the **currently read cgroup**.
2. **Usage:** e.g., `memory.current` is memory currently accounted to the cgroup; `cpu.stat` tracks CPU stats; `pids.current` counts active tasks.
3. **Events / pressure:** e.g., `memory.events` and `cpu.stat` can record `oom`, `oom_kill`, or `nr_throttled`; interpret relative to accounting scope and timestamps.

**Important:** a child cgroup can be constrained by a **parent cgroup's** limit. When `memory.max` inside a container displays `max`, do not assume the workload has unlimited memory, because a parent, node, or policy may constrain it. Conversely, having a memory limit does not guarantee an app degrades gracefully under low memory.

### 4.3. A Cgroup Namespace Is Not a New Cgroup

A **cgroup namespace** alters the visible cgroup path in `/proc/<pid>/cgroup` and related views. **It does not create CPU/memory limits itself**; limits must be verified on the active cgroup's controllers and ancestor cgroups. Two containers in separate cgroup namespaces can still be constrained by the same parent node and share underlying resources.

Practical implications:

- The namespace can hide full host cgroup paths, while **limiting and accounting** are enforced by cgroup controllers.
- A Pod can have a Pod-level cgroup and container-level child cgroups. Depending on cgroup driver/systemd and runtime, hierarchies differ.
- `cgroup.procs` lists PIDs in the cgroup per kernel rules, yet **visible PIDs can differ** when read from different PID namespaces/procfs mounts. Do not infer a security discrepancy solely from differing PID numbers.

## 5. Key Cgroup v2 Files to Know When Observing

| File | Type of info | How to read properly |
| --- | --- | --- |
| `cgroup.controllers` | Controllers available at the inspected level | Availability does not equal active resource limits |
| `cgroup.subtree_control` | Controllers enabled for child cgroups | Not the list of every controller for this process alone |
| `cgroup.procs` | Process PIDs listed per kernel semantics | Comparisons must account for PID namespace and hierarchy |
| `cpu.max` | Quota and period, or `max <period>` | `quota / period` approximates CPU time allocated per period |
| `cpu.stat` | CPU statistics; fields like `usage_usec`, `nr_throttled` where supported/applied | Cumulative counters; measure deltas over time for trend analysis |
| `cpu.weight` | Relative CPU sharing weight | Not a hard ceiling like `cpu.max` |
| `memory.current` | Memory accounted to the cgroup | Covers multiple memory types; not identical to one process's RSS |
| `memory.max` | Hard memory limit at current cgroup | `max` means no direct hard limit at this level |
| `memory.high` | Memory threshold that can trigger reclaim/throttling | Not a hard limit and does not kill processes on contact by default |
| `memory.events` | Memory event counters | Distinguish local vs. hierarchical per file/version; inspect change over time |
| `pids.current` | Tasks accounted by PIDs controller | Includes threads; do not equate to `ps` process counts |
| `pids.max` | Maximum creatable tasks | `max` means no direct limit at this level |
| `io.stat` / `io.max` | I/O stats/limits when controller/device supports | Behavior depends on storage stack and controller |

### 5.1. Example Interpreting `cpu.max`

Suppose the file contains:

~~~text
50000 100000
~~~

This means the cgroup is granted at most **50,000 microseconds of CPU time per 100,000-microsecond period** under quota policy. That ratio is 0.5 CPU in quota time per period—**not a dedicated core** or fixed latency guarantee. When multiple tasks run, quota tracks total cgroup CPU consumption and can lead to throttling.

If the contents are:

~~~text
max 100000
~~~

There is no direct hard CPU quota via `cpu.max` at that level, though the workload can still experience CPU contention, `cpu.weight`, parent limits, or other constraints.

### 5.2. Example Interpreting `memory.max` and `memory.events`

Suppose:

~~~text
# memory.max
268435456
~~~

That is **268,435,456 bytes = 256 MiB** at the read cgroup. Do not assume the app is currently using 256 MiB; check `memory.current` for usage. When exceeded, the kernel may reclaim and/or trigger OOM depending on conditions. An increasing `oom_kill` count indicates OOM task kills within that accounted scope, yet you must cross-check kernel/kubelet logs, Pod status, and timestamps to confirm the true cause of a restart.

### 5.3. Example Interpreting `pids.max`

`pids.max: 64` caps **the number of tasks, including threads**, under the PIDs controller. An app with 8 multi-threaded processes can hit the cap long before `ps` lists 64 processes. Once reached, creating new processes/threads fails; this reduces task-exhaustion risks, yet can break an app if set below normal operational requirements.

## 6. Lab A: Observing from Inside a Docker Container

### 6.1. Environment and Safety Constraints

This lab uses a test BusyBox container with networking disabled, no added Linux capabilities, CPU/memory/PIDs limits, and read-only inspection of `/proc` and `/sys/fs/cgroup`. Run on an **authorized Linux lab/VM** with Docker or Docker Desktop. In Docker Desktop on Windows/macOS, the kernel and cgroups belong to **Docker's Linux VM**, not directly to Windows/macOS.

The commands below **were not pre-executed in this text**; illustrative outputs are for learning interpretation. `busybox:1.36` is a lab tag: verify/pin digests from trusted sources in real workflows. Never run labs on production nodes or with `--privileged`.

Create the dedicated container:

~~~sh
docker run --detach --rm \
  --name iso-observe-lab \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --cpus 0.5 \
  --memory 256m \
  --pids-limit 64 \
  busybox:1.36 \
  sleep 1800
~~~

Option breakdown:

| Option | Purpose |
| --- | --- |
| `--name iso-observe-lab` | Targets the right lab container and avoids touching others |
| `--detach --rm` | Runs in the background and cleans up automatically when stopped |
| `--network none` | Minimal network setup with no regular network interfaces (beyond loopback) |
| `--read-only` | Read-only rootfs; procfs/sysfs/cgroup mounts remain configured by runtime |
| `--cap-drop ALL` | Drops all default container capabilities; does not replace seccomp/LSM |
| `--security-opt no-new-privileges` | Sets flag blocking certain privilege-escalation paths |
| `--cpus 0.5` | Requests CPU quota cap supported by daemon/runtime |
| `--memory 256m` | Requests 256 MiB memory limit per Docker syntax; verify exact bytes |
| `--pids-limit 64` | Caps at 64 tasks via PIDs controller when supported |

If Docker reports a missing controller or unsupported limit mechanism, document that exact message in your lab notes; **never grant root/`privileged` to the container** just to "make commands succeed." Do not intentionally generate memory or process pressure to trigger OOM on shared machines.

### 6.2. Observing Namespaces

~~~sh
docker exec iso-observe-lab sh -c '
  echo "PID 1:"
  cat /proc/1/comm
  echo "PID 1 namespaces:"
  for name in mnt pid net uts ipc user cgroup time; do
    path="/proc/1/ns/$name"
    if [ -e "$path" ]; then
      printf "%-7s " "$name"
      readlink "$path"
    fi
  done
  echo "PID 1 status:"
  grep -E "^(Name|Pid|NSpid|Uid|Gid|NoNewPrivs|Seccomp):" /proc/1/status
'
~~~

**Expected observations:** many namespaces will have IDs differing from the host or other containers, though not all are guaranteed to differ. `/proc/1/comm` typically shows `sleep` in this lab; with other runtimes or init wrappers, it may differ. `docker exec` spawns **a new process** inside the container environment, so `/proc/self` inside the exec command refers to that new process and may differ from `/proc/1`. To inspect the main process, read `/proc/1`.

Continue checking potentially shared namespaces:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Network interfaces (if BusyBox supports):"
  ifconfig -a 2>/dev/null || cat /proc/net/dev
  echo "Hostname:"
  hostname
  echo "Mount namespace:"
  readlink /proc/1/ns/mnt
  echo "Mount records:"
  head -n 8 /proc/1/mountinfo
'
~~~

`ifconfig` may be missing or incomplete depending on the image; `/proc/net/dev` fallback reports interface metadata. `hostname` shows the UTS namespace hostname, **not proof that user namespaces or resource limits are active**.

### 6.3. Determining Cgroup Version and Metrics

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Cgroup membership:"
  cat /proc/1/cgroup
  echo "Cgroup filesystem:"
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    echo "Unified cgroup v2:"
    for file in cpu.max cpu.stat memory.max memory.current \
                memory.events pids.max pids.current; do
      path="/sys/fs/cgroup/$file"
      if [ -r "$path" ]; then
        echo "===== $file"
        cat "$path"
      fi
    done
  else
    echo "v2 not confirmed; inspect v1 hierarchy/mountinfo."
    cat /proc/1/cgroup
    head -n 30 /proc/1/mountinfo
  fi
'
~~~

**On cgroup v2**, if the container sits at the root of its cgroup namespace and cgroupfs shows the container's cgroup, you can usually observe:

- `cpu.max` near `50000 100000`, representing a 0.5 CPU quota per period, though exact figures depend on Docker/runtime/config.
- `memory.max` equal to 268435456 bytes if the 256 MiB limit applies directly at the read cgroup.
- `pids.max` equal to 64 if the controller is active and enforced directly.
- `memory.current` and `pids.current` are **point-in-time values**, changing during execution.

Results **differing from expectations** are observation opportunities, not automatically bugs: the container may sit in a different hierarchy, limits may live on a parent cgroup, cgroup v1 may be active, the runtime may manage resources differently, or the system may lack/disable controllers. Reconcile with `docker inspect` and host setup before asserting missing protections.

### 6.4. If the Host Uses Cgroup v1

With v1, controller groups typically live under `/sys/fs/cgroup`, for example:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Process cgroup:"
  cat /proc/1/cgroup
  echo "Possible v1 memory files:"
  if [ -r /sys/fs/cgroup/memory/memory.limit_in_bytes ]; then
    cat /sys/fs/cgroup/memory/memory.limit_in_bytes
  fi
  if [ -r /sys/fs/cgroup/memory/memory.usage_in_bytes ]; then
    cat /sys/fs/cgroup/memory/memory.usage_in_bytes
  fi
  echo "Possible v1 CPU/PIDs files:"
  for f in /sys/fs/cgroup/cpu/cpu.cfs_quota_us \
           /sys/fs/cgroup/cpu/cpu.cfs_period_us \
           /sys/fs/cgroup/pids/pids.max; do
    if [ -r "$f" ]; then cat "$f"; fi
  done
'
~~~

These are **common paths**, not guaranteed on every distro/runtime. Cgroup v1 may expose different mount/controller layouts or enforce limits on a subtree; inspect `mountinfo` and `/proc/1/cgroup` membership to locate exact files. A quota of `-1` in some v1 files means unlimited directly at that level. A very large v1 memory limit value typically indicates no limit set, depending on the system.

### 6.5. Inspecting the Docker Daemon: Declared Config and Usage

On an authorized Docker terminal, run:

~~~sh
# Limits recorded by Docker in HostConfig.
docker inspect iso-observe-lab \
  --format 'Pid={{.State.Pid}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}'

# Single snapshot of stats, avoiding continuous streaming.
docker stats --no-stream iso-observe-lab

# Processes visible to Docker inside the container.
docker top iso-observe-lab
~~~

**Distinctions to keep clear:** `docker inspect` reflects daemon configuration and container state, `docker stats` is daemon-aggregated telemetry, while cgroup files reflect the kernel's view at a specific hierarchy. "Memory usage" reported by Docker can differ from `memory.current` due to cache subtraction or engine calculation differences. Do not expect identical numbers.

Finish the lab by removing only the lab-created container:

~~~sh
docker rm -f iso-observe-lab
~~~

Run this cleanup only if the container is **your own lab container**; if it already exited and `--rm` removed it, it may already be gone. This command does not touch other images, volumes, or containers.

## 7. Lab B: Comparing from the Linux Host and Container

To understand PID namespaces, one of the most illuminating comparisons is **the main process's PID on the Linux host** vs. **its PID inside the container**. This lab is for a **Linux host/VM running a Docker daemon that you are authorized to inspect**. On Docker Desktop, Windows/macOS shells cannot directly see PIDs inside the Linux VM; do not use the native OS's `/proc` to draw conclusions.

Relaunch the dedicated container if already cleaned up:

~~~sh
docker run --detach --rm --name iso-observe-lab \
  --network none --cap-drop ALL --read-only \
  --cpus 0.5 --memory 256m --pids-limit 64 \
  busybox:1.36 sleep 1800
~~~

On the Linux host:

~~~sh
# Host-namespace PID of the container's init process.
host_pid=$(docker inspect -f '{{.State.Pid}}' iso-observe-lab)
printf 'Host PID: %s\n' "$host_pid"

# Namespace IDs seen by host for that process (requires /proc read rights).
readlink "/proc/$host_pid/ns/pid"
readlink "/proc/$host_pid/ns/mnt"
readlink "/proc/$host_pid/ns/net"

# Host-side PID metadata without entering the container namespace.
grep -E '^(Name|Pid|NSpid):' "/proc/$host_pid/status"

# Host shell namespace IDs for comparison, printing no secret data.
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
readlink /proc/self/ns/net
~~~

Inside the container, read-only:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Main process PID inside container:"
  grep -E "^(Name|Pid|NSpid):" /proc/1/status
  echo "Main process namespace IDs:"
  readlink /proc/1/ns/pid
  readlink /proc/1/ns/mnt
  readlink /proc/1/ns/net
'
~~~

**Interpretation:**

1. The host PID normally differs from PID 1 seen inside the container; both numbers refer to **the exact same process** in two PID namespaces.
2. When comparing the same namespace object from two vantage points with sufficient permissions, host `/proc/<host_pid>/ns/pid` and container `/proc/1/ns/pid` normally show **the same namespace inode**. Differing PIDs are expected.
3. The host shell normally sits in different PID/mount/net namespaces from the container process when Docker uses private namespaces. Host sharing, rootless/user namespaces, and plugins/runtimes can alter results.
4. Do not infer inability to read host data solely from having a separate PID namespace. Inspect mounts, host sockets, permissions, and other paths.

**Important verification note:** these commands use `host_pid` fetched from the dedicated lab container. If the container stops, that PID may no longer represent the same process. Confirm container state before using the PID and never target another container's PID. If `/proc/<pid>` access is denied, record the permission boundary rather than modifying host config or granting broad privileges.

After observing, clean up only the lab container:

~~~sh
docker rm -f iso-observe-lab
~~~

## 8. Kubernetes: How Are Pod Namespaces and Cgroups Organized?

In Kubernetes, distinguish the **Pod** (scheduling unit and container group) from **containers** (processes/runtimes). Never look at a Pod and assume every namespace is shared identically.

| Space / resource | Typical behavior | What can alter it |
| --- | --- | --- |
| **Network namespace** | Containers in one Pod usually share network namespace, IP, port space, and `localhost` | `hostNetwork: true` uses host networking; CNI plugin and Pod sandbox affect details |
| **UTS/hostname** | Containers in a Pod typically see the Pod-configured hostname | Pod config, runtime, and host-sharing mode |
| **PID namespace** | By default containers do not necessarily see each other's processes | `shareProcessNamespace: true` in Pod; `hostPID: true` shares PIDs with node |
| **IPC namespace** | Containers in a Pod may share IPC per runtime/Pod | `hostIPC: true` opens sharing with node |
| **Mount namespace** | Each container normally receives its own mount tree | Shared volume mounts; mount propagation/`hostPath` and runtime settings |
| **User namespace** | Never assume always separated from host | Support/features/`hostUsers` declaration and node/runtime |
| **Cgroup** | Can have a Pod-level cgroup and container-level subgroups | Cgroup driver, QoS, node config, cgroup v1/v2 |

### 8.1. Requests Differ from Limits

Kubernetes distinguishes **resource requests** from **resource limits**:

- `requests.cpu` / `requests.memory` inform scheduling and resource management, helping the scheduler decide if a Pod fits node capacity; they do not enforce a hard quota at the request value.
- `limits.cpu` is typically translated by runtime/kubelet into a cgroup CPU quota (depending on CPU manager, runtime/kubelet, and kernel policy); hitting quota can throttle CPU.
- `limits.memory` enforces memory constraints in runtime/kernel via cgroups; under pressure when memory cannot be reclaimed, OOM kill can occur.
- **Missing limits** does not guarantee no constraints exist: LimitRanges may inject defaults, parent/node cgroups cap totals, or kubelet enforces other policies.
- **PIDs limits** are governed by kubelet/node/cgroup policies; they cannot be inferred from CPU/memory `resources.requests/limits`.

Abbreviated Deployment sample for analysis, omitting Services/Ingress and production requirements:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      shareProcessNamespace: false
      hostNetwork: false
      hostPID: false
      containers:
        - name: app
          image: registry.example.test/training/orders-api:v1
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

**Analysis:**

1. CPU limit `500m` targets a ~0.5 CPU quota; to verify actual kernel enforcement, inspect runtime cgroups and node configuration.
2. A 256 MiB memory limit does not mean the workload pre-allocates 256 MiB or cannot OOM.
3. `shareProcessNamespace: false` governs only intra-Pod PID sharing; it does not prove kernel, volume, network, or secret separation.
4. `hostNetwork: false` does not block egress; NetworkPolicy/CNI is required to restrict outbound connections.
5. Running non-root, dropping capabilities, and seccomp are **supplementary** controls alongside namespaces/cgroups. Security context fields do not prove the image is trustworthy.
6. The illustrative image reference uses a mock domain; real labs require an authorized, provenance-verified image.

### 8.2. Inspecting Pod Specs Without Printing Secret Values

In an authorized `lab` namespace:

~~~sh
# List Pods, nodes, and IPs within lab scope.
kubectl -n lab get pods -o wide

# Print only Pod names and container images, omitting env/Secret data.
kubectl -n lab get pods \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Inspect flags affecting namespace sharing on a Pod.
kubectl -n lab get pod orders-api-example \
  -o jsonpath='{.spec.hostPID}{"\n"}{.spec.hostIPC}{"\n"}{.spec.hostNetwork}{"\n"}{.spec.shareProcessNamespace}{"\n"}'

# Observe requests/limits of container app.
kubectl -n lab get pod orders-api-example \
  -o jsonpath='{.spec.containers[?(@.name=="app")].resources}{"\n"}'
~~~

`orders-api-example` is a placeholder; in the sample Deployment, real Pods receive ReplicaSet-generated names. Select an **existing Pod name** from the list command before running JSONPath queries. Undeclared fields may print empty; interpret against Kubernetes defaults, admission mutations, and deployed state. Inspecting declared config alone does not prove the kernel enforces matching limits.

For a Pod containing a shell/inspection tools where you hold `pods/exec` permissions:

~~~sh
# Read namespace and cgroup metadata from inside the lab Pod/container.
kubectl -n lab exec ACTUAL_POD -c app -- \
  cat /proc/1/cgroup

kubectl -n lab exec ACTUAL_POD -c app -- \
  readlink /proc/1/ns/pid

kubectl -n lab exec ACTUAL_POD -c app -- \
  cat /sys/fs/cgroup/cpu.max
~~~

The last command applies only when the container sees cgroup v2 files at that path; for cgroup v1 or differing mount layouts, choose the appropriate files. Minimal or distroless containers may **lack `cat` or `readlink`**. When tools or `exec` permissions are unavailable, rely on kubelet/CRI/monitoring telemetry or a dedicated lab environment; never inject debug containers arbitrarily into production.

### 8.3. Comparing with Cluster Metrics and Limits

~~~sh
# If metrics-server and permissions allow, view point-in-time usage.
kubectl -n lab top pod

# View Pod metadata, phase, and container termination reasons during incidents.
kubectl -n lab get pod ACTUAL_POD \
  -o jsonpath='{.status.phase}{"\n"}{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" reason="}{.lastState.terminated.reason}{"\n"}{end}'
~~~

`kubectl top` pulls data via the metrics pipeline, carrying sampling lag and its own aggregation rules; it **need not match** cgroup files read at another instant. Upon seeing `OOMKilled`, identify which process/container, timestamp, limit, node events, parent memory, or eviction applied; do not assume every restart stems from exceeding `memory.max`.

## 9. Reading Observations Through a Security Lens

A namespace/cgroup dump becomes actionable only when linked to **assets, permissions, trust boundaries, deployment context, and compromise impact**. DevSecOps practitioners should ask four questions across both mechanism groups:

1. **What is shared?** Host network/PID/IPC, volumes, kernel, sockets, images, node identity, parent cgroup?
2. **Who can affect it?** The app, CI, users with `pods/exec`, people editing Pod specs, kubelet, daemons, or controllers?
3. **Are limits actually enforced?** CPU/memory/PIDs at the right cgroup, seccomp/capability enforcement, parent cgroups, CNI network limits?
4. **What happens if things go wrong?** Data leakage, lateral spread to Pods/nodes, node overload, availability loss, or loss of investigative trails?

### 9.1. Signals Warranting Deeper Verification

| Observation | What it may suggest | What cannot be concluded from this observation alone |
| --- | --- | --- |
| `/proc/1/ns/net` matches host network namespace | Workload likely uses host networking or equivalent config | Does not prove service is public, lacks firewalls, or has vulnerabilities |
| Container PID namespace matches host | May be using host PID; expands process observability | Does not grant signal/memory-read rights on all processes; UID/capability/LSM still apply |
| Container has its own mount namespace | Has a container-scoped mount tree | Does not guarantee volumes, `hostPath`, secrets, or sockets are isolated |
| `/proc/1/uid_map` shows non-host mapping | User namespace mapping is active | Insufficient to prove all bind mounts/devices are safe |
| `memory.max` is `max` | No direct hard limit at the currently read cgroup | Does not prove the node is uncapped or the workload can grow unboundedly |
| `pids.max` is large or `max` | One form of task-creation cap may be weak at current level | Does not prove processes can execute external untrusted code |
| `cpu.stat` shows rising `nr_throttled` | CPU quota may be causing throttling | Does not prove a DoS attack; may be legitimate load |
| `memory.events` shows rising `oom_kill` | OOM kill events occurred within metric scope | Does not prove root cause without timelines and process data |
| `Seccomp: 2` in `/proc/1/status` | Process runs in seccomp filter mode | Does not prove the filter is complete or suited for the workload |
| Docker `--network none` | Network namespace lacks ordinary interfaces/connectivity | Does not replace filesystem, IPC, host mount, and kernel privilege analysis |

### 9.2. Which Evidence Sources Must Be Reconciled?

Place evidence sources side by side rather than treating any one source as "sole truth":

| Source | Reveals | Limitation |
| --- | --- | --- |
| Docker CLI/`inspect` | Config received by engine when creating container | Can differ from kernel state if features are unsupported or altered externally |
| `/proc/<pid>/ns` and `status` | Process namespaces/attributes at observation time | Process can exit or change state; read permissions and procfs mounts affect output |
| `/sys/fs/cgroup` | Limits/counters at visible hierarchy | Parent cgroups, namespace views, and controller support affect interpretation |
| Pod/Deployment spec | Declared intent and admission-accepted state | Does not replace runtime and node verification |
| `kubectl top` / monitoring | Aggregated metrics, helpful for trends | Sampling lag and calculation differences from kernel files |
| Kubernetes audit, Events, container status | Who changed/deployed, lifecycle/OOM state | Does not provide raw syscalls or kernel internals |
| Node/runtime telemetry | Process, file, network, mount, cgroup events | Depends on collection capability, agent rights, and retention policies |

Example of a sound report statement:

> "Pod `payments-api` on node `worker-lab-02` is configured with a 256 MiB memory limit; `memory.max` in cgroup v2 seen by PID 1 was 268435456 bytes at inspection time. `memory.current` was 82 MiB (illustrative value). Zero new `oom_kill` events were observed in the measured 10-minute window. Parent cgroup memory pressure and peak load must still be evaluated before concluding the limit fits demand."

Example of an unsupported statement: "`memory.current` is low, so the container is definitely safe and will not OOM." Usage can spike rapidly after measurement.

## 10. Cgroups Scenarios in Operations and Incident Response

### 10.1. Throttled CPU: Distinguishing Throttling from Intrusion

Suppose an API service experiences load and rising latency. Reading `cpu.stat` on cgroup v2 shows `nr_throttled` increased since the last check. Follow these steps:

1. Verify `cpu.max` or runtime/kubelet-applied limits; check parent limits.
2. Measure **deltas** of `nr_throttled` and `throttled_usec` over a clearly bounded time window, not just cumulative totals.
3. Correlate request rate, latency, CPU usage, thread pools, replica count, and workload changes.
4. Determine whether this reflects legitimate traffic, undersized limits, background jobs, or anomalous behavior.
5. Tune requests/limits from real measurements or optimize application code; apply production changes via change control.

**Never assume** a throttled container is under attack. CPU limits exist to partition resources; an overly tight limit degrades availability even under legitimate traffic.

### 10.2. Memory OOM: Limits and Consumption

A container has a 256 MiB memory limit, and `memory.current` usually fluctuates around 150–200 MiB. After a traffic spike, the Pod restarts. You may need to:

- Inspect `lastState.terminated.reason`, `exitCode`, `restartCount`, Kubernetes Events, and pre-restart logs.
- Cross-check `memory.events` (`oom`/`oom_kill` if available) and RAM/working-set time series.
- Separate container-limit OOM from node memory pressure and kubelet **eviction**; they have different causes and fixes.
- Look for memory drivers: leaks, unbounded buffers, large uploads, caches, concurrency, or language/runtime settings.
- Ensure metrics/heap dumps do not expose PII or tokens to unauthorized access.

Avoid endlessly raising memory limits as a default "security fix": that shifts risk from the Pod onto the node. Balance resource limits, actual needs, monitoring, and resilience.

### 10.3. PIDs Controller and Task Exhaustion Risk

An application can spawn more threads/processes than expected due to misconfiguration or malicious input. `pids.current` climbing near `pids.max` is a signal to investigate. PID limits contain node impact, yet setting them too low causes request-serving thread or process creation failures.

Observe **thread counts**, runtime behavior, and load patterns; do not equate `pids.max` with process counts "seen by `ps`." Never run fork bombs to prove limits work; rely on metadata and controlled tests in isolated authorized labs.

### 10.4. Parent Cgroups and Shared-Node Surface

Two Pods with separate resource limits still share resources owned by the node and parent hierarchy. When multiple workloads compete or the node experiences overall pressure, symptoms can appear simultaneously. Document the **Pod → container → cgroup → node** relationship before attributing an issue to a single process.

In threat modeling, impact is not just "my Pod stopped"; resource consumption incidents can affect co-located Pods lacking proper quotas, priorities, placement, or node reservations. Likewise, cgroups do not prevent misuse of mounts, credentials, or APIs.

## 11. Connecting Observations to Security Policies

### 11.1. Namespace Sharing Requires Justification

Host-namespace sharing flags such as `hostPID`, `hostIPC`, and `hostNetwork` may be needed by certain system agents, yet must be **controlled and justified by task**. For standard application workloads, avoid host namespaces unless an approved exception exists.

Relevant policies include:

- **Pod Security Standards / Admission:** restrict risky settings per policy level, cluster version, and exceptions.
- **RBAC and supplementary admission policies:** control who can create/edit Pods with host namespaces, volumes, ServiceAccounts, or privileges.
- **NetworkPolicy/CNI:** restrict Pod networking to match its function; a private network namespace **does not block egress**.
- **Runtime hardening:** `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop Linux capabilities, seccomp, and LSMs (SELinux/AppArmor) as supported by runtime/node.
- **Host hardening:** patch kernel/runtime, restrict kubelet, runtime socket, and node identities; segregate node pools by trust level.

### 11.2. Cgroups Mitigate DoS Impact, With Limits

CPU/memory/PIDs limits help stop one workload from freely consuming all resources. They **do not fix application bugs** and **do not guarantee service availability** if limits are mis-sized or the node fails. In Kubernetes, quotas, requests/limits, eviction behavior, priorities, and autoscaling work together.

For instance, an API with too low a CPU limit can throttle during legitimate traffic; an attacker sending low-bandwidth yet CPU-intensive requests can render the service unresponsive. Cgroups cap node impact, while rate limiting, safe input handling, autoscaling, and monitoring remain necessary.

### 11.3. User Namespaces, Root, and the Limits of `id` Output

Running `id` inside a container and seeing `uid=0(root)` **is insufficient** to conclude the process holds UID 0 on the host. User namespace mappings may exist; read `/proc/<pid>/uid_map` and inspect runtime/node configuration. Conversely, seeing a non-0 UID **does not prove** the process lacks capabilities or access to sensitive data.

Reliable conclusions combine:

| Check | Why |
|---|---|
| Container UID/GID | Process identity from the observed view |
| `uid_map` / `gid_map` | How identity maps across user namespaces |
| `CapEff`, `NoNewPrivs`, seccomp | Kernel privileges and syscall filtering |
| Mounts, volumes, secrets | Actual readable/writable data |
| ServiceAccount/RBAC/cloud identity | API permissions outside the container |
| Node/runtime policy | Host-enforced protections and exceptions |

### 11.4. Observing and Protecting Runtime Evidence

In production, observability platforms can collect:

- **Kubernetes audit/events:** Pod spec edits, admission decisions, container restarts, termination reasons.
- **Resource metrics:** CPU usage/throttling, memory usage/OOM, PIDs, pressure/eviction.
- **Runtime security telemetry:** syscall/file/network/process anomalies, mount changes, or runtime socket access; fidelity depends on agent and kernel read rights.
- **Registry/CI provenance:** which image is deployed, from which source, and whether deployed state diverges from approved images.

Telemetry can contain namespace/Pod names, mount paths, IPs, or tokens if logs capture improperly. Minimize data, restrict readers, protect log integrity, and retain per legal/internal policy. When anomalies arise, never run commands altering namespaces/cgroups on production nodes to experiment; coordinate via incident response procedures.

## 12. Investigation Workflow for a Pod Showing Abnormal Symptoms

**Simulated scenario:** service `orders-api` in namespace `lab` exhibits high latency and several restarts. The team suspects CPU throttling or memory shortage, and also wants to confirm whether the workload unexpectedly uses host namespaces.

An ordered workflow:

1. **Scope:** identify the Pod, container, namespace, node, and incident window; confirm read authorization before pulling data.
2. **Record intent:** read resource requests/limits, `hostPID`/`hostIPC`/`hostNetwork` flags, `shareProcessNamespace`, image digest/reference, and security context from the deployed Pod.
3. **Collect metrics:** `kubectl top`/monitoring, restart count, termination reason, resource events, CPU throttling, and memory/PIDs over time; keep exact timestamps.
4. **Correlate processes:** use namespace IDs or runtime metadata when proving which process belongs to the Pod; never assume host and container PIDs match.
5. **Inspect cgroup hierarchy:** identify v1/v2, locate the right limit/usage files, parent/node cgroup effects, and potentially missing controllers.
6. **Find root cause:** legitimate load, mis-sized limits, memory leak, process spike, misconfiguration, or anomalous behavior; avoid blaming attacks without evidence.
7. **Act within authorization:** tune resources or fix the app in testing and deploy via change control; isolate nodes/Pods only when needed with an impact plan.
8. **Verify post-change:** compare equivalent time-window metrics, performance, counters, and Pod status; update baselines, alerts, and threat models.

Decision flowchart:

~~~mermaid
flowchart TD
    A["Pod shows symptoms or alerts"] --> B["Identify Pod/node and timestamp"]
    B --> C["Read namespace config, requests/limits"]
    C --> D["Read Pod metrics + matching cgroup data"]
    D --> E{"Evidence that limits were hit?"}
    E -->|Yes| F["Investigate load, throttling/OOM/PIDs, and parent cgroups"]
    E -->|Unclear| G["Gather telemetry, runtime/node evidence"]
    F --> H["Identify root cause and make controlled change"]
    G --> H
    H --> I["Confirm recovery + update controls"]
~~~

### 12.1. Three Examples of Properly Calibrated Confidence

- **Verified observation:** "`/proc/1/ns/net` of the container process had a different namespace ID from the Linux host shell at inspection time." This states a namespace-view fact, not that network policies are strong.
- **Hypothesis:** "CPU latency may relate to throttling since `nr_throttled` rose during the error window." Correlate request volume, CPU usage, and cause/effect.
- **Conditional recommendation:** "If the container does not need to call the Kubernetes API, consider disabling ServiceAccount token auto-mount; verify the app does not rely on the token before changing." Do not claim the existing token was leaked.

### 12.2. When to Escalate to Incident Response?

Pivot from performance investigation to incident response upon credible evidence of a process/Pod acting outside permissions or baselines: unapproved image, unauthorized host namespaces or `privileged` mode, access to host sockets or sensitive filesystems, anomalous token usage, or abnormal process/network flows paired with other alerts.

If host compromise is suspected, proceed to **preserve evidence, scope the node and neighboring workloads, and coordinate containment/recovery** per runbook. Never arbitrarily change `cgroup.max`, clear logs, mass-kill processes, or unmount filesystems on a node to "test" state; those actions can destroy evidence or disrupt other workloads.

## 13. Lab Table Template and Evidence Criteria

For a test container, record an **observation results table** like the one below. The values shown are **illustrative mock examples** and do not represent your local environment.

| Item | Evidence source | Illustrative value | What can be concluded | What needs further verification |
| --- | --- | --- | --- | --- |
| PID namespace | `/proc/1/ns/pid` | `pid:[4026532768]` | PID namespace ID of PID 1 at read time | Compare host/container with matching PID and time |
| Network namespace | `/proc/1/ns/net` | `net:[4026532801]` | Process has a recorded network namespace | Is `hostNetwork` used? What are NetworkPolicy and egress? |
| Mount namespace | `/proc/1/ns/mnt` | `mnt:[4026532764]` | Has a view of the mount table | Which volumes/`hostPath` are attached and writable? |
| User mapping | `/proc/1/uid_map` | `0 0 4294967295` | A UID mapping reported for the current namespace | Is a separate user namespace active; what mapping does host use? |
| Cgroup version | `/proc/1/cgroup` | `0::/` | Indicator of v2 hierarchy and relative path presentation | Mountpoint, cgroup namespace, parent cgroups |
| CPU quota | `/sys/fs/cgroup/cpu.max` | `50000 100000` | Hard quota ~0.5 CPU at read level | CPU usage and throttling over time |
| Memory limit | `/sys/fs/cgroup/memory.max` | `268435456` | Hard limit 256 MiB at read level | Memory usage, peak, events, parent levels |
| PIDs limit | `/sys/fs/cgroup/pids.max` | `64` | This level caps tasks at 64 | Thread/process counts and parent hierarchy limits |
| No new privileges | `/proc/1/status` | `NoNewPrivs: 1` | `no_new_privs` flag is set for the process | Capabilities/LSM/seccomp and mount access |
| Kubernetes intent | Pod spec | `limits.cpu: 500m` | Declared intent for CPU limit | Does the controller enforce it in the live cgroup? |

**Note on the user mapping example:** an entry `0 0 4294967295` only shows the mapping reported for the current namespace; it is not evidence that a user namespace isolates UID 0 from the host. Under rootless/`userns-remap`, the three numbers can differ. Compare inner and outer namespaces accurately.

### 13.1. Submission Worksheet Template

| Category | Questions to answer |
| --- | --- |
| Basic info | Short container name/ID, image source, operator, timestamp, Linux host/VM or Docker Desktop? |
| Namespaces | `pid`, `mnt`, `net`, `uts`, `user`, `cgroup` IDs of PID 1; which differ from host/reference process? |
| Identity | Process UID/GID, `uid_map`, `CapEff`, `NoNewPrivs`, `Seccomp`; what cannot be inferred yet? |
| Cgroup hierarchy | v1 or v2, membership path, files read, any limits visible in parent cgroups? |
| Resources | CPU quota, memory limit/current, PIDs max/current; do counters prove throttling/OOM? |
| Kubernetes (if applicable) | Pod spec, node, requests/limits, host namespace flags, ServiceAccount, exec/telemetry permissions |
| Risks and limits | At least 2 conditional risk statements; 2 easily misinterpreted output scenarios |
| Recommendations | At least 2 verification or hardening actions with owners and acceptance evidence |

**Minimum deliverable:** an observation table covering **6 namespaces** and **3 cgroup controllers/metrics**, a diagram showing container/Pod/node and data sources, two statements labeled "observed" or "hypothesis," one privilege-restriction recommendation, and one resource-sizing/monitoring recommendation. If your environment lacks cgroup v2 or time namespaces, note "unavailable/unverified" with evidence; **never fabricate values** to fill the template.

## 14. Common Mistakes When Observing

| Mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| "Different namespace IDs mean it is secure." | Namespaces separate views, not API, volume, kernel, or secret rights | Combine security context, mounts, RBAC, policies, and runtime evidence |
| "Container PID differs from host PID so there are two processes." | One process can have two PIDs across two PID namespaces | Reconcile container init PID and host PID at the same point in time |
| "`/proc/self` always describes app process PID 1." | `self` is the process executing the read command | Read `/proc/1` or a specifically identified PID |
| "`cpu.max=max` means the container runs unconstrained." | May still face parent limits, contention, or other policies | Inspect hierarchy, node, and metrics |
| "`memory.current` is the main process's RSS." | It is usage accounted to the cgroup, not one isolated process | Reconcile metrics and accounting scope |
| "`pids.max=64` means at most 64 `ps` processes." | The PIDs controller counts tasks, including threads | Compare thread/process counts and controller counters |
| "`cpu.stat` with `nr_throttled>0` means a DoS attack." | Throttling can come from legitimate load and counters are cumulative | Compare deltas, workload metrics, and timelines |
| "`OOMKilled` always means the container exceeded its own limit." | Multiple sources of memory pressure, parent/node cgroups, and termination paths exist | Check reason, kernel/kubelet Events, and hierarchy |
| "User `root` in container is always root on host." | User namespaces can remap IDs | Inspect `uid_map`, permissions, and userns config |
| "Different cgroup namespace means different resource limits." | Namespaces alter views; controllers enforce limits | Identify the hierarchy and limit files |
| "Pods in the same Kubernetes namespace share Linux namespaces." | Kubernetes namespaces are an API scope; Linux namespaces are kernel mechanisms | Inspect Pod/node/runtime individually |
| "A Pod with its own network namespace cannot reach the Internet." | Network namespaces are not egress deny rules | Inspect interfaces, routes, CNI, NetworkPolicy/firewalls |
| "`kubectl top` not matching `memory.current` means a bug." | Metrics have different calculations, sampling windows, and scope | Record timestamps/metric definitions and check pipeline |
| "Using `nsenter` into host is the only way to prove isolation." | Unnecessarily elevates privileges and alters environment | Use read-only `/proc`/runtime/CRI metadata in authorized labs |

## 15. Review Questions with Explanations

**1. What is the core difference between namespaces and cgroups?**  
Namespaces change *the views and scopes of names/objects* a process uses. Cgroups organize tasks to account, share, or limit resources via controllers. A workload typically needs both alongside privilege mechanisms.

**2. Two containers share the same `net` namespace ID yet have different `pid` IDs. Is that contradictory?**  
No. They can share a network namespace—such as containers inside the same Pod—while occupying different PID namespaces. Each namespace type is managed independently.

**3. Why can `docker exec ... readlink /proc/self/ns/pid` inspect a different PID than the application?**  
`docker exec` launches a new process to run the command, so `self` refers to that new process. Often both still share the same PID namespace, yet to inspect PID 1 specifically, read `/proc/1/ns/pid`.

**4. Does `cpu.max = 50000 100000` prove a container exclusively owns half of a physical CPU core?**  
No. It represents a CPU-time quota equivalent to 0.5 CPU per 100,000-microsecond period on that cgroup, not dedicated core pinning or a latency guarantee.

**5. Does `memory.max = max` at the container's visible cgroup root mean the whole node is unlimited?**  
No. A cgroup namespace can shorten the visible path; parent cgroups or the node may still enforce limits. Never infer the entire hierarchy from one file.

**6. Why can `pids.max` be hit when `ps` lists very few processes?**  
The PIDs controller counts tasks including threads; a single process can spawn many threads.

**7. Do two containers in the same Pod see each other's processes by default?**  
Do not assume so. PID namespace sharing depends on `shareProcessNamespace`, host PID settings, and the runtime. They typically share a network namespace even when PID namespaces remain separate.

**8. Do seccomp filter mode, non-root, and a memory limit prevent secret leakage through an app's API?**  
Not automatically. If the app can read a token, it can still leak it via an endpoint or permitted network path. Secret protection, authorization, input validation, NetworkPolicy, and monitoring remain necessary.

**9. Why inspect parent cgroups when analyzing throttling or memory pressure?**  
Because limits and contention can be enforced at higher levels, impacting child cgroups even when a child's direct limit file reads `max`.

**10. When a Pod restarts repeatedly, what constitutes solid evidence to conclude OOM?**  
Inspect container termination reason, timeline, Kubernetes Events, cgroup `memory.events`/`memory.max`, workload metrics, and node data; distinguish container OOM, parent cgroup OOM, and node eviction whenever possible.

## 16. Completion Checklist and Transition to Hardening

Before using observation data to drive security decisions, confirm:

- **Correct scope:** identified container/Pod, PID 1 process, node/VM, and collection timestamps.
- **Complete namespaces:** inspected available namespaces, noted unsupported ones, and compared same-type namespaces between processes and host.
- **Accurate PIDs:** distinguished host PIDs from internal PIDs; avoided comparing PIDs across different times or exited processes.
- **Identity and privileges:** recorded UID/GID mappings, capabilities, `no-new-privileges`, seccomp, and volume/secret paths where accessible.
- **Cgroup version and hierarchy:** identified v1/v2, membership, limit/usage files, limits at the observed level, and potential parent limits.
- **Actual resources:** reconciled CPU/memory/PIDs against workload demands, container runtime metrics, and incident timestamps.
- **Kubernetes:** checked requests/limits, host namespace flags, Pod Security Admission, RBAC permissions, and appropriate network policies.
- **Bounded conclusions:** clearly separated measured data, assumptions, and unverified facts; never inferred security from a single namespace inode or counter.
- **Safe evidence:** printed no `Secret.data`, tokens, or customer data; never granted `privileged` or altered mounts/controllers in production for testing.
- **Next actions:** every significant finding has an owner, a mitigation or monitoring control, and a post-change verification test.

### Knowledge Summary

**Namespaces answer "which resources does a process see and with whom does it share that view?"; cgroups answer "how is a process group accounted, prioritized, and resource-capped?"** Both operate on a single Linux kernel, and observations only gain meaning when paired with identity, privileges, mounts, networking, Pod policies, and the specific application.

A DevSecOps practitioner does not stop at seeing `pid:[...]` or `memory.max`: they trace **intended configuration → kernel/runtime state → operational telemetry → security consequences**. This turns process isolation concepts into concrete evidence for container hardening, resource incident investigation, and protecting nodes in Kubernetes environments.
