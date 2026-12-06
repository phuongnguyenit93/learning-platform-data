# Observing Container Namespaces and Cgroups from a Linux Host

> **Chapter:** Isolation Mechanisms Using Linux Namespaces and Cgroups

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. To operate containers safely, you need to know how to verify which isolation mechanisms the kernel is actually enforcing.

From a Linux host, an administrator can identify a container's main process, inspect which namespaces that process participates in, compare them against host namespaces, read the cgroup path, and verify CPU, memory, PID, and I/O limits. These checks verify actual runtime configuration, help troubleshoot networking or filesystem errors, analyze resource usage, and pinpoint why a container might affect the host.

This article uses Docker on Linux as an example. The concepts around `/proc`, namespaces, and cgroups also apply to containers created by other runtimes, though cgroup naming conventions and management tools may vary.

## 1. Distinguishing Namespaces and Cgroups When Observing from the Host

Both namespaces and cgroups are managed by the Linux kernel, yet provide two different kinds of information.

**Namespaces** define a process's visibility scope and resource identifiers. A process can participate in a PID namespace, network namespace, mount namespace, user namespace, and other namespaces. The host can inspect a process's namespaces via links under `/proc/<PID>/ns/`.

**Cgroups** define the process group tracked by the kernel and subject to resource limits. The host can see which cgroup a process belongs to via `/proc/<PID>/cgroup`, then read control and statistics files in the mounted cgroup hierarchy, usually `/sys/fs/cgroup/`.

| Mechanism | Question to Answer | Common Observation Sources |
|---|---|---|
| PID namespace | Which PIDs does the process have inside the container and on the host? | `/proc/<PID>/status`, `/proc/<PID>/ns/pid` |
| Network namespace | Which network stack does the process use? | `/proc/<PID>/ns/net`, `lsns`, `nsenter` |
| Mount namespace | Which mount tree does the process see? | `/proc/<PID>/ns/mnt`, `findmnt`, `nsenter` |
| User namespace | How are UIDs/GIDs mapped? | `/proc/<PID>/ns/user`, `uid_map`, `gid_map` |
| Cgroup | Which resource group does the process belong to? | `/proc/<PID>/cgroup` |
| Resource limits | How are CPU, memory, PIDs, and I/O constrained? | Control files in the cgroup filesystem |

An important point is that **a container does not necessarily own every namespace exclusively**. A container can share a network namespace or another namespace with a sibling container in the same Pod or with the host, depending on configuration. Therefore, inspect each process and each namespace type rather than assuming all resources are isolated separately.

## 2. Identifying the Container Process from the Host

Namespace and cgroup tools on the host normally need the host PID of the application process. With Docker, the `State.Pid` field in `inspect` output gives the host PID of the container's main process.

First, verify your Docker context:

```bash
docker context show
docker info
```

The Docker CLI operates on the daemon targeted by the active context. If Docker Engine resides on a remote host, commands reading `/proc` and `/sys/fs/cgroup` must be executed on that host itself. A PID returned by a remote daemon has no meaning when looked up in `/proc` on a client machine.

Retrieve the container's host PID:

```bash
CONTAINER=web-demo
docker inspect --format 'Name={{.Name}} Status={{.State.Status}} PID={{.State.Pid}}' "$CONTAINER"
PID=$(docker inspect --format '{{.State.Pid}}' "$CONTAINER")
printf 'Container host PID: %s\n' "$PID"
```

If the container is stopped, `State.Pid` is usually `0`. Do not use that PID to read `/proc`. Check status first:

```bash
if [ -z "$PID" ] || [ "$PID" = "0" ]; then
  echo "Container does not have a running process"
else
  ps -p "$PID" -o pid,ppid,user,stat,comm,args
fi
```

On a Linux host, the container's main process is an ordinary kernel-managed process. It holds a PID in the container's PID namespace and a corresponding PID in the host's namespace. The host PID serves as the starting point for looking up namespace and cgroup links.

You can inspect PID namespace info in `/proc/<PID>/status`:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

The `NSpid` field displays PIDs across PID namespace layers from outer to inner namespaces. For example, the host might see `24871 1`: the process has PID 24871 in the host namespace and PID 1 in the container namespace. Actual values depend on the running machine.

## 3. Inspecting Namespaces with `lsns` and `/proc`

### 3.1. Using `lsns`

`lsns` belongs to the `util-linux` suite and displays active namespaces along with participating processes. Using the container's host PID:

```bash
sudo lsns -p "$PID"
```

Output typically includes columns such as `NS`, `TYPE`, `NPROCS`, `PID`, `USER`, and `COMMAND`:

- `NS` is the namespace identifier, normally represented by an inode.
- `TYPE` indicates the namespace type such as `mnt`, `net`, `pid`, `user`, or `uts`.
- `NPROCS` is the number of processes observed in that namespace by the tool.
- `PID` and `COMMAND` help identify a representative process in the output.

You can filter by namespace type:

```bash
sudo lsns -t net -p "$PID"
sudo lsns -t pid -p "$PID"
sudo lsns -t mnt -p "$PID"
```

If `lsns` is not installed, you can directly inspect namespace links under `/proc`.

### 3.2. Reading `/proc/PID/ns` Links

Every process has a `/proc/<PID>/ns/` directory. Entries inside are special links to the namespaces the process participates in. Use `readlink` to read their type and inode:

```bash
for ns in cgroup ipc mnt net pid pid_for_children time user uts; do
  if [ -e "/proc/$PID/ns/$ns" ]; then
    printf '%-18s ' "$ns"
    readlink "/proc/$PID/ns/$ns"
  fi
done
```

Output looks similar to:

```text
cgroup             cgroup:[4026533001]
ipc                ipc:[4026533002]
mnt                mnt:[4026533003]
net                net:[4026533004]
pid                pid:[4026533005]
user               user:[4026531837]
uts                uts:[4026533006]
```

Numbers in brackets are examples. Two processes participating in the same namespace normally show the same namespace type and inode. Different inodes indicate they belong to different namespaces.

You can compare the container's namespaces against host PID 1:

```bash
for ns in ipc mnt net pid user uts; do
  container_ns=$(stat -Lc '%i' "/proc/$PID/ns/$ns")
  host_ns=$(stat -Lc '%i' "/proc/1/ns/$ns")
  if [ "$container_ns" = "$host_ns" ]; then
    printf '%-6s shared with host (inode %s)\n' "$ns" "$container_ns"
  else
    printf '%-6s separate from host (container=%s host=%s)\n' "$ns" "$container_ns" "$host_ns"
  fi
done
```

This comparison tells you whether the container process shares namespaces with host PID 1. It does not by itself evaluate whether that namespace setup is secure; interpret the result according to workload requirements.

If network namespace inodes match, the process shares the host's network namespace. If they differ, the process has its own network namespace. Similarly, differing mount namespaces indicate the process has a separate mount view, though you must still inspect bind mounts and filesystems passed into the container.

### 3.3. Reading UID/GID Mappings

If a container uses a user namespace, UIDs/GIDs inside the container may be mapped to different UIDs/GIDs on the host. These two files display the process's mapping ranges:

```bash
cat "/proc/$PID/uid_map"
cat "/proc/$PID/gid_map"
```

Each line describes the starting UID or GID inside the namespace, the corresponding starting ID in the parent namespace, and the count of mapped IDs. If no custom mapping exists or user namespaces are not used that way, output reflects the default mapping.

Illustrative example:

```text
         0     100000      65536
```

This line means UID 0 in the examined user namespace maps to UID 100000 in the parent namespace across a range of 65536 IDs. In that case, root inside the container is not necessarily host UID 0. Do not infer mappings merely because `id` inside the container prints `uid=0`; read `uid_map` from the actual process on the host.

## 4. Entering Namespaces with `nsenter`

`nsenter` lets you run a program inside another process's namespaces. This is useful for inspecting network, mount, or PID namespaces from the host without modifying the container configuration.

### 4.1. Inspecting the Network Namespace

View the container's network interfaces and routes:

```bash
sudo nsenter --target "$PID" --net ip address
sudo nsenter --target "$PID" --net ip route
```

These commands run `ip` inside the target process's network namespace. To check listening ports inside that namespace, run:

```bash
sudo nsenter --target "$PID" --net ss -lntup
```

Compare against the host:

```bash
ip address
ip route
ss -lntup
```

Differences between the two outputs clarify which addresses, routes, and sockets belong to which namespace. Ports published by Docker may be implemented using NAT, proxies, or other networking mechanisms depending on configuration, so they do not always appear as listening sockets inside the container process itself.

### 4.2. Inspecting the Mount Namespace

You can view the mount points visible to the container process:

```bash
sudo nsenter --target "$PID" --mount findmnt
```

To inspect the root filesystem and related mounts:

```bash
sudo nsenter --target "$PID" --mount findmnt /
sudo nsenter --target "$PID" --mount cat /proc/self/mountinfo
```

A mount namespace creates a separate mount view, yet a bind mount can still point to host data. When you see a path mounted into a container, inspect the mount source, read/write permissions, and sensitive data exposure.

### 4.3. Inspecting the PID Namespace

To launch a shell inside common namespaces of the container process:

```bash
sudo nsenter --target "$PID" --mount --uts --ipc --net --pid --fork --mount-proc sh
```

Inside the opened shell, you can run:

```bash
echo "PID namespace:"
readlink /proc/self/ns/pid
echo "Network namespace:"
readlink /proc/self/ns/net
echo "Processes:"
ps -ef
```

The `--pid` flag puts the child process created by `nsenter` into the target PID namespace; `--fork` forks a child process so joining the PID namespace takes effect. `--mount-proc` mounts a matching procfs inside the mount namespace so tools like `ps` read the right process view. Exiting the shell returns you to the host.

`nsenter` requires appropriate privileges, normally root or the necessary capabilities. It changes which namespaces the inspection program joins, while the read-only inspection commands above do not alter the running container's namespace configuration.

### 4.4. Distinguishing Cgroup Namespaces from Cgroup Membership

`nsenter --cgroup` (short flag `-C`) puts a program into the target process's cgroup namespace. It changes the view of the cgroup hierarchy. **It does not move the program into the target process's cgroup resource membership.**

To find out which cgroup a process actually belongs to, read `/proc/<PID>/cgroup` on the host. To inspect limits and statistics, access the actual mounted cgroup directory. These are distinct from joining a cgroup namespace.

## 5. Identifying a Container's Cgroup

### 5.1. Reading `/proc/PID/cgroup`

Read the process's cgroup membership:

```bash
cat "/proc/$PID/cgroup"
```

On a system using unified cgroup v2, output normally has a single line like:

```text
0::/system.slice/docker-<container-id>.scope
```

The exact path depends on the runtime, cgroup driver, rootless mode, and how the system organizes services. On Kubernetes, you may see `kubepods`, QoS classes, and Pod UIDs in the path.

On cgroup v1, a process may show multiple lines, one per controller or controller group such as `cpu,cpuacct`, `memory`, or `pids`. Do not assume every system has only one `0::` line.

### 5.2. Determining Cgroup Version and Mount Points

Use `findmnt` to check where cgroup filesystems are mounted:

```bash
findmnt -t cgroup,cgroup2
```

- **cgroup v2:** typically has one unified hierarchy mounted at `/sys/fs/cgroup`, with files like `cpu.max`, `memory.max`, `pids.max`.
- **cgroup v1:** controllers may be mounted separately, such as `/sys/fs/cgroup/cpu`, `/sys/fs/cgroup/memory`, or combined mounts.

Check available controllers on cgroup v2:

```bash
cat /sys/fs/cgroup/cgroup.controllers
```

This list shows controllers that can be distributed to child cgroups at that location. Seeing a controller in this list does not by itself prove it is enabled for every child cgroup; inspect the hierarchy configuration and corresponding control files.

### 5.3. Locating a Process's Cgroup v2 Directory

On a Linux host using cgroup v2 mounted at `/sys/fs/cgroup`, extract the path from the line with hierarchy ID `0`:

```bash
CGROUP_PATH=$(awk -F: '$1 == "0" { print $3 }' "/proc/$PID/cgroup")
CGROUP_DIR="/sys/fs/cgroup$CGROUP_PATH"
printf 'Cgroup path: %s\n' "$CGROUP_PATH"
printf 'Cgroup directory: %s\n' "$CGROUP_DIR"
ls -la "$CGROUP_DIR"
```

If the directory exists, you can read common control and statistics files:

```bash
for file in cgroup.procs cpu.max cpu.stat memory.current memory.max memory.events pids.current pids.max io.stat; do
  if [ -r "$CGROUP_DIR/$file" ]; then
    printf '\n--- %s ---\n' "$file"
    cat "$CGROUP_DIR/$file"
  fi
done
```

The paths above assume the cgroup v2 mount point is `/sys/fs/cgroup`. If `findmnt` shows another mount point, construct the directory path using the actual mount point. If reading from inside a container, a cgroup namespace or mount namespace can make visible paths differ from host paths; prefer performing this step from the host.

## 6. Interpreting Cgroup v2 Metrics

Cgroup v2 exposes control files per controller. Several important files:

| File | Meaning | How to Read |
|---|---|---|
| `cgroup.procs` | PIDs directly in the cgroup | Each line is a PID in the relevant namespace view |
| `cpu.max` | CPU bandwidth limit | Two values: quota and period; `max` means no quota cap at this cgroup |
| `cpu.stat` | CPU usage statistics | Includes time counters and throttling counts |
| `memory.current` | Current memory used | Value in bytes |
| `memory.max` | Memory limit | Byte value or `max` |
| `memory.events` | Memory-related events | Counters such as `high`, `max`, `oom`, `oom_kill` |
| `pids.current` | Tasks currently in the cgroup | Process/thread count as tracked by the kernel |
| `pids.max` | PID/task limit | Integer or `max` |
| `io.stat` | Per-device I/O statistics | Read, write, and operation counters |

Example `cpu.max`:

```text
50000 100000
```

A quota of 50000 microseconds in a 100000-microsecond period corresponds to an average maximum CPU of half a logical CPU for that cgroup. This is a CPU bandwidth limit; actual allocation also depends on load and limits on parent cgroups.

Example `memory.max`:

```text
268435456
```

This value equals 256 MiB. If it says `max`, that cgroup has no hard memory limit set at this exact level; parent cgroups may still enforce a limit.

`memory.current` reports memory used at the moment of inspection. `memory.events` helps determine whether thresholds or OOM events have been hit. Read these alongside parent cgroup metrics and container stats to understand actual impact.

`pids.max` caps the number of tasks a cgroup may create. If an application fails to create processes or threads, compare `pids.current` against `pids.max` and check logs to see if the limit was reached.

Limits can apply at multiple levels of the cgroup tree. A container can have its own limits while also being subject to parent cgroup limits such as a systemd slice or Pod group. Values read in a single directory do not necessarily reflect all constraints inherited from upper levels.

## 7. Reading Cgroup v1

On cgroup v1 systems, `/proc/<PID>/cgroup` can return multiple lines:

```text
5:cpu,cpuacct:/docker/<container-id>
4:memory:/docker/<container-id>
3:pids:/docker/<container-id>
```

Example paths are illustrative only. Match each controller against its corresponding mount point from `findmnt -t cgroup`.

Common cgroup v1 files use different names from cgroup v2:

| Resource | Common Cgroup v1 Files | Meaning |
|---|---|---|
| CPU | `cpu.cfs_quota_us`, `cpu.cfs_period_us` | CPU quota and period |
| CPU usage | `cpuacct.usage` | CPU time consumed, typically in nanoseconds |
| Memory | `memory.usage_in_bytes` | Memory currently in use |
| Memory limit | `memory.limit_in_bytes` | Memory limit |
| Memory events | `memory.failcnt` | Number of limit hits per controller mechanism |
| PIDs | `pids.current`, `pids.max` | Current task count and limit |

For example, if the `memory` controller is mounted at `/sys/fs/cgroup/memory`, the process's cgroup directory resides under the path matching the `memory` line in `/proc/<PID>/cgroup`. Read `memory.usage_in_bytes` and `memory.limit_in_bytes` there to inspect usage and limits.

Do not apply cgroup v2 inspection commands to a v1 system. Identify the version and mount points first, then read the corresponding controller files.

## 8. Cross-Checking Docker Configuration with Kernel State

`docker inspect` shows the container configuration stored by Docker Engine. Cgroup files show the state enforced by the kernel. Both sources complement each other.

View PID, status, and Docker limit configuration:

```bash
docker inspect --format 'PID={{.State.Pid}} Status={{.State.Status}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' "$CONTAINER"
```

View current usage:

```bash
docker stats --no-stream "$CONTAINER"
```

Compare these values against `cpu.max`, `memory.max`, `pids.max`, and corresponding cgroup statistics. Docker configuration shows the requested or engine-level limit; cgroups show the kernel-level limit, which can be influenced by parent cgroups, available controllers, and host configuration.

If values do not match, check the cgroup version, cgroup driver, parent-level limits, rootless mode, and platform policies. Do not conclude the runtime ignored a limit based on a single field alone.

## 9. End-to-End Inspection Workflow on a Linux Host

You can follow this sequence when investigating a running container:

**Step 1: Verify the Docker context and container.**

```bash
docker context show
docker ps --filter "name=web-demo"
```

**Step 2: Obtain the host PID.**

```bash
CONTAINER=web-demo
PID=$(docker inspect --format '{{.State.Pid}}' "$CONTAINER")
printf 'PID=%s\n' "$PID"
```

If PID equals `0`, the container has no running process. Stop the process namespace inspection workflow here.

**Step 3: Check PID and namespaces.**

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
sudo lsns -p "$PID"
```

**Step 4: Compare namespaces against the host.**

```bash
for ns in ipc mnt net pid user uts; do
  printf '%-6s container=' "$ns"
  stat -Lc '%i' "/proc/$PID/ns/$ns"
  printf '       host='
  stat -Lc '%i' "/proc/1/ns/$ns"
done
```

**Step 5: Inspect network or mount namespaces if needed.**

```bash
sudo nsenter --target "$PID" --net ip address
sudo nsenter --target "$PID" --mount findmnt
```

**Step 6: Identify the cgroup and resource limits.**

```bash
cat "/proc/$PID/cgroup"
findmnt -t cgroup,cgroup2
```

If the system uses cgroup v2, locate the cgroup directory from the path and read `cpu.max`, `memory.current`, `memory.max`, `pids.current`, `pids.max`, and `io.stat`.

**Step 7: Cross-check with Docker.**

```bash
docker inspect --format '{{json .HostConfig.Resources}}' "$CONTAINER"
docker stats --no-stream "$CONTAINER"
```

Record the host PID, namespace inodes, cgroup path, limits, and metrics at the time of inspection. Usage values fluctuate with load, so note timestamps when comparing across multiple checks.

## 10. Differences with containerd, Kubernetes, and Docker Desktop

Docker tools are convenient examples, yet locating processes can differ on other platforms.

**Containerd or CRI-O:** use the corresponding management tool to find the container ID and the task's host PID. Afterward, you can still inspect `/proc/<PID>/ns/`, `/proc/<PID>/cgroup`, use `lsns`, `nsenter`, and inspect the cgroup filesystem. Cgroup paths may contain the container ID or Pod info.

**Kubernetes:** container processes run on a node. When investigating, access the exact node hosting the Pod and container. The cgroup path may contain `kubepods.slice`, QoS classes, or the Pod UID. Containers in the same Pod typically share certain namespaces, notably the network namespace, depending on runtime and platform setup.

**Docker Desktop on Windows or macOS:** Linux containers usually run inside a Linux VM backend. The `/proc` and `/sys/fs/cgroup` used by the runtime belong to that Linux environment. Linux commands must be run inside the backend environment or via suitable access tools; PIDs from the VM cannot be looked up directly in the Windows/macOS process table.

**Rootless containers:** the runtime runs under an unprivileged user and cgroups may sit inside systemd's user slice tree. Read access to some namespaces or cgroup files may be restricted. Failing to read a file does not prove a controller is inactive; inspect permissions, mount points, and rootless configuration.

## 11. Common Pitfalls When Observing

**`/proc/<PID>` not found.** The container may have stopped or its PID changed after a restart. Re-fetch `State.Pid` and check status immediately before reading.

**Permission denied reading namespaces or cgroups.** Some operations require root or appropriate capabilities. Use administrative privileges on the right Linux host and follow environment operational policies.

**Network namespace missing from `ip netns list`.** This tool typically lists named network namespaces registered under the netns directory. Container runtimes may create unnamed namespaces instead. Use `lsns -t net` or `/proc/<PID>/ns/net` to observe process-attached namespaces.

**Cgroup path does not match predicted directory.** Check `findmnt`, cgroup version, cgroup driver, rootless mode, and the reading process's namespace. Do not assume every runtime uses `/docker/<id>`.

**No `cpu.max` or `memory.max` file.** The system may use cgroup v1, have the controller disabled, use another mount point, or lack controller support. Identify the configuration before searching for those files.

**PID in container differs from host PID.** This is normal PID namespace behavior. Cross-check the `NSpid` field in `/proc/<PID>/status`.

**`nsenter` output differs from the view inside the container.** Check which namespaces were requested, how procfs is mounted, user namespace privileges, and the target process. `nsenter` joins only the specified namespaces.

**No dedicated namespace found for a resource type.** The container may be sharing that namespace with the host or another container. Compare inodes with a reference process and inspect actual configuration.

## 12. Safe Operational Principles

Observation steps in this article are primarily read-only, yet access to the Docker daemon and host namespaces carries major impact. During investigations:

- Verify the correct Docker context and Linux host before using any PID.
- Use the minimum required root privileges and only on hosts you are authorized to administer.
- Prefer read-only status commands; do not write to cgroup control files during routine inspections.
- Do not use `nsenter` to run commands that modify networking, mounts, or processes if the goal is solely observation.
- Do not infer that labels, container names, or namespace inodes by themselves prove security.
- Record the timestamp, container ID, host PID, and cgroup path so findings can be correlated.
- When a container restarts, re-fetch its PID because the new process may receive a different host PID.

Inspecting namespaces and cgroups clarifies actual runtime configuration, while security assessment still requires reviewing capabilities, seccomp, LSMs, mounts, user mappings, Docker socket permissions, and kernel version.

## 13. Conclusion

From a Linux host, you can inspect a container's namespaces using `lsns` and `/proc/<PID>/ns` links, trace multi-level PIDs via `/proc/<PID>/status`, and read resource membership and limits via `/proc/<PID>/cgroup` alongside the cgroup filesystem. `nsenter` supports inspecting network, mount, and PID namespaces from the container process's perspective.

Start by identifying the right host PID, verifying namespace inodes, determining the cgroup version, and reading the appropriate control files. By cross-checking Docker metadata against kernel state, operators can understand exactly how a container is isolated and constrained, enabling more accurate incident investigation and resource management.
