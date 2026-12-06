# Cgroup Namespaces and How to Observe the Resource Hierarchy Tree

In the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter, cgroup namespaces and the cgroups hierarchy tree explain how Linux displays, groups, and controls process resources. This is a key part of **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: containers use namespaces to isolate the system view, and cgroups to track and limit resources such as CPU, memory, process count, and I/O.

When running a container, a user may see a short cgroup path or only a leading slash at the top of the tree, whereas on the host that process sits deep inside a branch such as a systemd slice or a directory managed by the container runtime. Understanding cgroup namespaces explains the difference between the view inside a container and the actual structure on the host, while preventing the misconception that hiding parent paths frees a container from parent resource limits.

## 1. Cgroups and the Resource Hierarchy Tree

Control groups, commonly called **cgroups**, are a Linux mechanism for organizing processes into groups and applying resource policies to each group. The kernel can track usage, enforce limits, or distribute resources based on enabled controllers.

Common controllers include:

- **CPU:** limits CPU time or sets relative weights between groups.
- **Memory:** tracks memory currently used, sets thresholds, and enforces memory limits.
- **PIDs:** limits the number of tasks a group can create.
- **I/O:** tracks or throttles read/write activity on block devices, depending on the controller and storage type.
- **CPU accounting and pressure:** provides metrics on CPU time and resource pressure for observability.

Cgroups organize groups as a tree. Each group can have child groups; policies on a parent group can affect the entire subtree below it. A process is attached to a cgroup at one position in the tree, and child processes typically inherit the membership of the process that spawned them unless moved by a mechanism with appropriate privileges.

Example of a resource tree on a host:

~~~text
/
└── system.slice
    ├── ssh.service
    ├── docker.service
    └── container-runtime.slice
        ├── container-a.scope
        │   ├── app process
        │   └── worker process
        └── container-b.scope
            └── web process
~~~

Actual names and structures depend on the init system, cgroup driver, runtime, and Linux distribution. With systemd, workloads may appear under slices, services, or scopes. With the cgroupfs driver, paths can follow a different structure. Do not rely on a hardcoded directory name to identify containers across every machine.

### 1.1. Why Are Cgroups Hierarchical?

Suppose a machine has a parent group for all application workloads. The parent group has a 4 GiB memory limit. Beneath it are two child groups, one for API and one for workers. Although each child group can be configured with its own limit, total consumption of both remains bounded by the parent group's limit.

~~~text
application.slice
  memory.max = 4 GiB
  |
  +-- api.service
  |     memory.max = 3 GiB
  |
  +-- worker.service
        memory.max = 2 GiB
~~~

The two child limit values do not create 5 GiB of new memory. The API and worker groups compete within the budget permitted to the parent group. If the parent group reaches its limit, workloads underneath may experience memory pressure or be handled by the kernel according to the group's memory policy.

Distinguish between:

- **Parent group limit:** the overall constraint for the branch.
- **Child group limit:** the constraint specific to that workload.
- **Current usage:** metrics recorded by the kernel at observation time.
- **Weight or quota:** how resources are divided during contention or how consumption rate is capped.

A group with its own limit cannot raise its effective limit beyond what its ancestor groups allow.

## 2. What Is a Cgroup Namespace?

A **cgroup namespace** is a Linux namespace that restricts a process's view of paths in the cgroups tree. When a process is inside a cgroup namespace, the kernel presents the namespace's current cgroup as the root of the tree seen by that process. Cgroup paths exposed through interfaces such as **/proc/<pid>/cgroup** are expressed relative to that root.

For example, on a host a container process may belong to the path:

~~~text
/system.slice/docker-abc123.scope
~~~

When the container uses its own cgroup namespace, processes inside may see a relative path:

~~~text
/
~~~

or a shorter path starting from the namespace root, depending on how the runtime organizes cgroups and mounts. The host can still observe the full path in the host tree.

Cgroup namespaces were introduced into Linux to give containers an appropriate view. They keep internal processes from needing to see the host's entire workload management structure. However, a cgroup namespace only changes the view of the cgroups tree; it does not create a separate kernel, nor does it create an independent CPU or memory budget.

### 2.1. Cgroup Namespaces Do Not Remove Parent Group Limits

Suppose a container resides in a host cgroup with a 512 MiB memory limit. The container has its own cgroup namespace and sees only a tree starting from a slash. Processes inside the container remain subject to the 512 MiB limit enforced by the parent or containing group.

A cgroup namespace does not allow a container to:

- Escape CPU or memory limits of parent groups.
- Increase host resource quotas on its own.
- View or control all other cgroups on the host.
- Create an independent cgroup hierarchy with dedicated resources without appropriate privileges and configuration.
- Bypass policies established by the runtime or host operating system.

To modify cgroup limits, a process must have appropriate privileges and the corresponding controller must be configured. In typical container environments, write access to cgroup control files is restricted.

### 2.2. Distinguishing Cgroup Namespaces from Other Namespaces

Linux namespaces isolate different views:

| Namespace | Isolated View |
|---|---|
| PID | Process IDs and the process tree seen by processes |
| Network | Network devices, routes, sockets, and network stack |
| Mount | Mount tree and attached filesystems |
| UTS | Hostname and domain name |
| IPC | Certain inter-process communication resources |
| User | UID/GIDs and user privilege mappings |
| Cgroup | Paths and visible root of the cgroups tree |
| Time | Certain clocks and time offsets supported by the kernel |

A PID namespace gives a container its own process view. A cgroup namespace gives a container a dedicated view of its position in the resource management tree. Cgroups remain the mechanism enforcing resource policies; namespaces do not replace controllers.

## 3. Cgroup v1 and Cgroup v2

Linux has two common generations of cgroup organization.

**Cgroup v1** allows controllers to be attached to multiple separate hierarchies. For example, CPU and memory can sit on different mounts, with different structures and control file names.

**Cgroup v2** uses a single unified hierarchy in which controllers are managed under one unified tree. This organization provides a more consistent hierarchical model and a standardized set of control interfaces.

| Aspect | Cgroup v1 | Cgroup v2 |
|---|---|---|
| Structure | Multiple hierarchies per controller or controller group | One unified hierarchy |
| Mount | Can have multiple cgroup mounts | Usually uses one cgroup2 mount |
| File names | Vary by controller | More uniform interface |
| CPU quota | Typically `cpu.cfs_quota_us` and `cpu.cfs_period_us` | Uses `cpu.max` |
| Memory limit | Typically `memory.limit_in_bytes` | Uses `memory.max` |
| Inspection | Requires identifying each controller's mount and hierarchy | Can start from `/sys/fs/cgroup` |
| Controller management | Configured per hierarchy | Controllers enabled for child branches via `subtree_control` |

Do not assume every Linux machine uses cgroup v2. Identify the version before interpreting file names or metrics. Older systems or compatibility setups still use v1; newer systems generally prefer v2.

You can check the filesystem type mounted at the cgroup location with:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

The output is usually **cgroup2fs** if cgroup v2 is used. With v1, you may see separate cgroup mounts or a filesystem identified as `cgroup` (under a tmpfs parent).

On a machine with systemd, you can inspect Docker's cgroup information:

~~~bash
docker info --format '{{.CgroupDriver}}'
docker info --format '{{.CgroupVersion}}'
~~~

These commands report the cgroup driver and version detected by Docker Engine. If using Docker Desktop, the output reflects Docker Desktop's Linux backend, not necessarily the Windows host's cgroup setup.

## 4. Important Files in Cgroup v2

When cgroup v2 is mounted, the unified tree usually appears at **/sys/fs/cgroup**. Subdirectories represent cgroups, while files inside represent controllers, metrics, or policies.

Commonly encountered files:

| File | Meaning |
|---|---|
| `cgroup.controllers` | Controllers available to the current group |
| `cgroup.subtree_control` | Controllers enabled to apply to child groups |
| `cgroup.procs` | List of process IDs belonging to the group |
| `cgroup.events` | Group state, such as `populated` |
| `cpu.max` | CPU quota and period |
| `cpu.weight` | Relative CPU weight |
| `cpu.stat` | CPU usage statistics |
| `memory.current` | Memory currently charged to the group |
| `memory.max` | Maximum memory limit |
| `memory.high` | Threshold triggering memory reclaim/throttling pressure |
| `memory.stat` | Detailed memory statistics components |
| `memory.events` | Event counts related to limits and OOM |
| `pids.current` | Number of tasks currently counted in the group |
| `pids.max` | Task count limit |
| `io.stat` | Per-device I/O statistics, when the controller is supported |

Some files appear only when the controller is enabled or supported by the kernel and configuration. Read/write permissions may also vary depending on the user and container environment.

### 4.1. Reading CPU Limits

In cgroup v2, the **cpu.max** file contains two values: quota and period, normally in microseconds. Example:

~~~text
50000 100000
~~~

This means the group can consume up to 50,000 microseconds of CPU time in each 100,000-microsecond period, equivalent to an average limit of about 0.5 CPU over that period. The value:

~~~text
max 100000
~~~

indicates no CPU quota is set in this file.

**cpu.weight** specifies relative weight when multiple groups contend for CPU. A higher weight can receive a larger share of CPU than a lower-weight group under the same contention conditions; it is not a fixed CPU count.

### 4.2. Reading Memory Limits

For example, the **memory.max** file contains:

~~~text
268435456
~~~

This value equals 256 MiB. If the file contains **max**, the group has no hard memory limit set in that specific file, though it may still be subject to limits from a parent group or other resource pressure.

Useful files:

- **memory.current:** current memory usage charged to the cgroup.
- **memory.max:** hard maximum limit.
- **memory.high:** pressure threshold for the kernel to perform reclaim or throttling.
- **memory.events:** counts of threshold hits and related events.
- **memory.stat:** breakdown of memory components tracked by the kernel.

When memory exceeds the limit and the kernel cannot reclaim enough memory, processes can be handled by the OOM mechanism. Therefore, read limits, current usage, and events together instead of looking at a single number.

### 4.3. Reading PIDs Limits

The PIDs controller limits the number of tasks created in a cgroup. In Linux, the task concept includes execution threads; therefore, do not interpret **pids.current** simply as the number of applications or containers.

Example:

~~~text
pids.current = 42
pids.max = 100
~~~

The group currently has 42 tasks and a limit of 100. If a process attempts to create additional tasks beyond the limit, task creation can fail. This protects the host against workloads spawning too many processes or threads.

## 5. Observing Cgroups from Inside a Container

Inside a Linux container, you can check the current process's cgroup via **/proc/self/cgroup**:

~~~bash
cat /proc/self/cgroup
~~~

On cgroup v2, the line typically looks like:

~~~text
0::/
~~~

or another relative path depending on the cgroup namespace and process position. A v1 structure typically contains hierarchy ID, controller list, and path:

~~~text
5:memory:/docker/example
4:cpu,cpuacct:/docker/example
~~~

These are format examples; not every machine has the same IDs, controllers, or paths.

To inspect how the cgroup filesystem is mounted:

~~~bash
cat /proc/self/mountinfo | grep cgroup
~~~

Or:

~~~bash
findmnt -t cgroup,cgroup2
~~~

On cgroup v2, inspect files at the mount point, typically:

~~~bash
ls -la /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.procs
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

If **/sys/fs/cgroup** does not exist or lacks expected files, inspect the mount namespace, access permissions, cgroup type, and how the runtime mounts filesystems for the container. A minimal container may not include tools like `findmnt` or `grep`; in that case, use available utilities or inspect from the host.

### 5.1. Why Does the Path Inside a Container Differ from the Host?

Suppose the host shows the container process at path:

~~~text
/system.slice/docker-abc123.scope
~~~

While the container sees only:

~~~text
0::/
~~~

The difference can come from the cgroup namespace and how the cgroup filesystem is mounted. Inside the container, the namespace root is presented as the root of the visible tree. On the host, the process still belongs to the full branch managed by systemd or the runtime.

The path seen inside the container is insufficient to uniquely identify its location on the host. To correlate them, retrieve the container's host PID, read that PID's cgroup from the host perspective, and inspect the corresponding cgroup structure.

## 6. Observing the Cgroups Tree from the Host

On a Linux host with appropriate privileges, you can inspect a process's cgroup using its PID:

~~~bash
cat /proc/<PID>/cgroup
~~~

On cgroup v2, the line takes the form:

~~~text
0::/system.slice/container-runtime.slice/container-a.scope
~~~

The exact path depends on systemd, the container runtime, and the cgroup driver. With Docker, the container's host PID can be obtained via:

~~~bash
docker inspect --format '{{.State.Pid}}' web-limited
~~~

Then use the retrieved PID in the command reading **/proc/<PID>/cgroup** on the host running Docker Engine:

~~~bash
cat /proc/<PID>/cgroup
~~~

When using Docker Desktop on Windows, Docker Engine typically runs inside a Linux backend managed by Docker Desktop. This PID belongs to the backend environment; you cannot assume it is a Windows PID or a PID readable from any WSL distro. Perform host-side inspection inside the proper Linux environment with permission to observe the backend.

### 6.1. Using systemd-cgls and systemd-cgtop

On a Linux host using systemd, two useful tools are:

~~~bash
systemd-cgls --all
systemd-cgtop
~~~

**systemd-cgls** displays the cgroup tree following systemd's structure. This tool helps visualize parent-child relationships between slices, services, scopes, and child groups.

**systemd-cgtop** displays resource consumption by cgroup over time. Columns and metrics depend on the systemd version, controllers, and kernel configuration.

You can combine these tools with PIDs from **docker inspect**, **/proc/<PID>/cgroup**, and **docker stats** to relate Docker workloads to resource branches on the host.

If the system does not use systemd, these tools may be unavailable. You can then traverse the mounted cgroup directory tree, inspect **/proc**, and use runtime observation tools.

## 7. Observing Limits from Docker

Docker provides an interface to set resource limits when creating a container. Example:

~~~bash
docker run -d \
  --name web-limited \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=100 \
  nginx
~~~

This example sets a 256 MiB memory limit, CPU equivalent to at most roughly 0.5 CPU by quota, and a 100-task limit. Enforced values depend on kernel controller capabilities and Docker Engine configuration.

You can inspect the container's configuration:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' web-limited
docker inspect --format '{{.HostConfig.NanoCpus}}' web-limited
docker inspect --format '{{.HostConfig.PidsLimit}}' web-limited
docker inspect --format '{{.HostConfig.CgroupnsMode}}' web-limited
~~~

Memory values are normally expressed in bytes; `NanoCpus` is in nano-CPU units; `PidsLimit` is the task limit. `CgroupnsMode` shows the namespace mode recorded by Docker, such as `private` or `host`.

Monitor live usage:

~~~bash
docker stats web-limited
~~~

**docker stats** shows CPU, memory, network I/O, and block I/O usage as supported by the runtime. It is a convenient operational view, yet does not replace checking cgroup files when you need to understand quotas, events, or parent-child relationships.

### 7.1. Comparing Private and Host Cgroup Namespaces

Docker may allow selecting the cgroup namespace mode at container creation:

~~~bash
docker run --rm --cgroupns=private alpine cat /proc/self/cgroup
docker run --rm --cgroupns=host alpine cat /proc/self/cgroup
~~~

In `private` mode, container processes get their own cgroup namespace view. In `host` mode, the container shares the host's cgroup namespace and can see a broader path, depending on mounts and granted permissions.

This option affects the namespace view. It does not alter the memory, CPU, or PIDs limits configured for the container. Available options depend on Docker Engine version, kernel, and environment; if unsupported by the runtime, the command may return an error.

Do not enable `host` mode merely for convenience in production environments. Sharing namespaces can expose additional information about host workload structures; grant privileges on a least-privilege basis.

## 8. Reading the Hierarchy Tree and Tracing Effective Limits

When a container is resource-constrained, trace its entire branch rather than reading only the file at the directory visible inside the container.

An inspection workflow:

1. Identify the container and obtain its host PID using **docker inspect**.
2. On the host running Docker Engine, read **/proc/<PID>/cgroup** to determine the cgroup path.
3. Determine whether cgroup v1 or v2 is active and locate its mount point.
4. Read limit and metric files at the container's cgroup.
5. Check parent groups to find any aggregate limits affecting the container.
6. Cross-check against **docker inspect** and **docker stats**.
7. If resource contention occurs, inspect pressure metrics, memory events, and CPU/I/O statistics.

Example v2 tree:

~~~text
/sys/fs/cgroup
└── system.slice
    └── docker.service
        └── container-runtime.slice
            └── container-a.scope
                ├── cgroup.procs
                ├── cpu.max
                ├── cpu.stat
                ├── memory.current
                ├── memory.max
                ├── memory.events
                ├── pids.current
                └── pids.max
~~~

To assess the effective limit, check the corresponding files at both the container group and its parent groups. For example, if a container has **memory.max** set to **max** while its parent group permits only 1 GiB, the container remains constrained by the parent group's total cap. You cannot conclude a container is unlimited from a single child-level file alone.

For CPU, quotas at parent and child levels can also jointly constrain the CPU actually used by the workload. For CPU weight, inspect sibling groups competing at the same level because weights are relative. For memory, observe usage and events at both container and parent levels to find the root cause.

## 9. Important Notes When Reading Metrics

**Do not equate CPU quota with CPU weight.** Quota sets a maximum consumption per period. Weight adjusts the relative share during contention. A workload with a high weight can still be throttled by its quota.

**Do not equate `memory.current` with a single process's RSS.** Cgroup memory accounting can include multiple memory types, such as page cache and other kernel-tracked charges. Cgroup figures can differ from process-level monitoring tools.

**Do not equate `pids.current` with application count.** The PIDs controller tracks tasks, including execution threads. An application spawning many threads will also raise this value.

**Do not infer the host path from the namespace path.** A cgroup namespace can make the path inside the container relative to the namespace root. Inspect from the host to see the full branch.

**Do not assume controller files always exist.** A controller may not be enabled, the kernel may lack support, cgroup v1 uses a different interface, or the container may not have the cgroup filesystem mounted.

**Do not treat file read permission as cgroup management permission.** A container may read certain metrics while lacking permission to write limit files. Cgroup administrative rights depend on user namespaces, capabilities, mounts, and runtime configuration.

**Do not treat a private namespace as an absolute security boundary.** A cgroup namespace narrows visibility, yet resource limits are still governed by the cgroup tree and process permissions.

## 10. Practice Exercise: Observing a Container's Cgroup

The following exercise illustrates creating a resource-limited container, reading metrics from inside, and cross-checking from Docker. Run on a machine whose Docker Engine supports the cgroup options used.

Create the container:

~~~bash
docker run -d \
  --name cgroup-lab \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=80 \
  nginx
~~~

Verify the container is running and check usage:

~~~bash
docker ps --filter name=cgroup-lab
docker stats --no-stream cgroup-lab
~~~

Read the configuration stored by Docker:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' cgroup-lab
docker inspect --format '{{.HostConfig.NanoCpus}}' cgroup-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' cgroup-lab
docker inspect --format '{{.HostConfig.CgroupnsMode}}' cgroup-lab
~~~

Read cgroup information from inside the container:

~~~bash
docker exec cgroup-lab sh -c 'cat /proc/self/cgroup'
docker exec cgroup-lab sh -c 'cat /proc/self/mountinfo | grep cgroup'
docker exec cgroup-lab sh -c 'ls -la /sys/fs/cgroup'
~~~

If the container has a cgroup v2 mount and suitable read permissions, continue:

~~~bash
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/cpu.max'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/memory.current'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/memory.max'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/pids.current'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/pids.max'
~~~

On a Linux host with access to Docker Engine, obtain the PID and cross-check:

~~~bash
docker inspect --format '{{.State.Pid}}' cgroup-lab
cat /proc/<PID>/cgroup
systemd-cgls --all
~~~

Replace **<PID>** with the retrieved PID number. If using Docker Desktop on Windows, run the host-side checks in the appropriate Linux backend environment; a user's WSL distro may not necessarily have permission or visibility into the backend's PIDs.

Finally, delete the test container:

~~~bash
docker rm -f cgroup-lab
~~~

Deleting the container terminates the test workload. The exercise creates no named volumes, so no application data remains to keep.

## 11. Resource Troubleshooting Checklist

When a container runs slowly, hits OOM, or fails to spawn new processes, check in order:

- [ ] Identify the container, PID, and current status.
- [ ] Determine whether cgroup v1 or v2 is in use.
- [ ] Read **/proc/<PID>/cgroup** from the host and **/proc/self/cgroup** from the container.
- [ ] Check the cgroup namespace mode and cgroup filesystem mounts.
- [ ] Read quota, weight, memory limits, PIDs limits, and usage metrics.
- [ ] Inspect parent groups for aggregate limits.
- [ ] Cross-check cgroup metrics with `docker inspect` and `docker stats`.
- [ ] Inspect memory events, CPU pressure, I/O, and application logs.
- [ ] Adjust limits only after understanding workload demands and the host's resource budget.

## 12. Conclusion

Cgroups form a hierarchy tree allowing the kernel to monitor and control resources for process groups. A cgroup namespace alters a process's visible root in that tree so containers do not need to see the host's entire cgroup structure. The two mechanisms solve different problems: cgroups enforce resource policies, whereas cgroup namespaces limit visibility of tree position.

For accurate observation, combine **/proc/<PID>/cgroup**, mount information, controller files in **/sys/fs/cgroup**, systemd tools, and Docker commands. Always identify the cgroup version, inspect both parent and child groups, and distinguish the in-container view from the host structure. Doing so enables operators to accurately explain CPU, memory, PIDs, and I/O limits and pinpoint root causes of resource incidents in container environments.
