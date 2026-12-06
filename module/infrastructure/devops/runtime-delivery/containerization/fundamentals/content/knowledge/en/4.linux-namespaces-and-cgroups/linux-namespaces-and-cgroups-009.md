# Namespaces Isolate Visibility While Cgroups Manage Resources

## 1. Objective and Scope

Linux provides several mechanisms to run a group of processes inside a constrained environment. The two most important groups of mechanisms in containers are **namespaces** and **control groups (cgroups)**. Namespaces give processes a separate view of system resources such as PIDs, networking, mounts, and hostnames. Cgroups organize processes into groups to measure, allocate, prioritize, and limit consumption of resources such as CPU, memory, and task counts.

These two mechanisms answer two different questions:

- **Namespaces:** what can a process see, and within what scope?
- **Cgroups:** how many resources may a process use, and how is that usage tracked or capped?

A Linux container typically combines namespaces, cgroups, filesystems, capabilities, seccomp, and Linux Security Modules. Namespaces and cgroups are essential building blocks, yet on their own they do not create a virtual machine and do not replace the operating system's entire security model.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing running images, managing networking, storage, resources, security, and deployment lifecycles. Understanding both mechanisms accurately explains why containers have isolated views yet still share the host kernel, and why a container needs resource limits when running alongside other workloads.

## 2. Distinguishing Namespaces and Cgroups

| Aspect | Namespaces | Cgroups |
|---|---|---|
| Primary goal | Isolate the view of system resources and objects | Group processes, measure, and control resource consumption |
| Core question | Which processes, networks, mounts, or identifiers can a process see? | How much CPU, memory, I/O, or how many tasks does a process group use? |
| Mechanism | Create dedicated namespaces; processes join a namespace per type | Place processes into a group within a cgroup hierarchy tree |
| Examples | PID namespace gives a separate PID table; network namespace gives dedicated interfaces and routing tables | `memory.max` limits memory; `cpu.max` limits CPU time; `pids.max` limits task count |
| What it does not solve alone | Does not limit CPU or memory on its own | Does not create a separate network or PID view on its own |
| Role in containers | Isolates the environment processes observe and interact with | Manages resources and workload impact on the host |

Picture a container with its own network namespace so processes see that namespace's network interfaces and addresses. At the same time, the container's processes are placed in a cgroup with memory and CPU limits. Namespaces govern the network view; cgroups govern how many resources the process group is allowed to consume.

Do not equate a cgroup namespace with cgroup controllers. A cgroup namespace alters a process's view of cgroup paths and tree root. Actual CPU or memory limits are enforced by controllers in the cgroup system.

## 3. How Do Namespaces Work?

### 3.1. Concept and Lifecycle

A namespace is a Linux kernel mechanism for partitioning the view of certain system resources. Every process participates in one namespace for each supported type. When a process spawns a child process, the child normally inherits the parent's namespaces unless creating or joining another namespace is requested.

The kernel supports creating new namespaces via flags during process creation or dedicated system calls. Common operations include:

- **clone() or clone3():** creates a new process and can request that it join new namespaces via corresponding flags.
- **unshare():** detaches the calling process from one or more current namespaces by creating new ones.
- **setns():** moves a process into an existing namespace, provided sufficient privileges and kernel conditions are satisfied.

Every namespace has a unique identifier. You can inspect a process's namespace links via the procfs directory at `/proc/PID/ns`. These entries usually appear as symbolic links containing an inode identifying the namespace.

For example, view the current process's namespaces:

~~~bash
ls -l /proc/self/ns
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

You can compare results between two processes. If both processes show the same namespace type and the same inode, they share the same namespace for that type. If the inodes differ, they have views belonging to two different namespaces.

Namespaces can be nested. Specifically, PID namespaces have a hierarchical relationship: processes in a parent namespace can see processes in child namespaces per kernel rules, whereas processes in a child namespace cannot see all processes in the parent namespace through their own PID view.

### 3.2. Common Namespace Types

Linux provides several namespace types. The following table outlines the practical role of each:

| Namespace Type | Isolated Resource or View | Example in Containers |
|---|---|---|
| Mount (mnt) | Mount table and how filesystems are attached to the directory tree | Container has its own root filesystem and volume mounts |
| Process ID (pid) | PID identifier space and process visibility | Main process in the container can hold PID 1 in its PID namespace |
| Network (net) | Network stack: interfaces, addresses, routes, sockets, ports, and certain network settings | Container has its own loopback and veth interfaces connected to a bridge or other network |
| UTS | Hostname and NIS domain name | Container has its own hostname |
| IPC | Certain inter-process communication mechanisms like System V IPC and POSIX message queues | Processes in the container have a dedicated IPC scope |
| User | UID/GID mapping and user privileges between namespace and host | Root inside can map to an unprivileged UID on the host |
| Cgroup | View of the cgroup tree root and paths | Processes see the cgroup tree within the provided namespace scope |
| Time | View of certain clocks such as monotonic and boottime | Time offsets can be configured for workloads requiring an isolated time environment |

The Time namespace was added in modern Linux kernels (starting in the 5.6 series). Not every containerized application needs this namespace. Similarly, it is not always necessary to create a dedicated namespace of every type in all cases; runtimes can share certain namespaces with the host or another container depending on configuration.

### 3.3. PID Namespace: Process Visibility

A PID namespace creates a separate process identifier space. A single process can have different PIDs when viewed from nested PID namespaces. The first process created in a PID namespace typically receives PID 1 in that namespace.

PID 1 has a special role: it is the namespace's init process. When child processes exit, PID 1 is responsible for reaping zombie statuses if the original parent did not collect them. PID 1 must also handle stop signals properly. An application running directly as PID 1 must be designed to receive and handle signals such as SIGTERM; if the application does not fulfill the init role or reap child processes properly, a lightweight init such as `tini` can be used.

You can list processes inside a container's namespace with:

~~~bash
docker exec orders-api ps -ef
~~~

This command only works if the image contains the `ps` utility. A minimal image might lack a shell or admin utilities; in that case, inspect from the host using appropriate observation tools.

A PID namespace does not limit the number of processes. Limiting task count belongs to the cgroup `pids` controller.

### 3.4. Network Namespace: Network Visibility

A network namespace has its own network stack, including interfaces, IP addresses, routing tables, neighbor tables, firewall rules, and sockets bound to that namespace. Each network namespace has its own loopback interface and can have virtual network devices connected to other namespaces.

A common way to connect them is creating a veth (virtual Ethernet) pair. One end sits inside the container's network namespace, while the other end sits on the host or connects to a Linux bridge. The host can perform routing or NAT so the container communicates externally.

~~~mermaid
flowchart LR
    subgraph Host["Host network namespace"]
        B["Linux bridge"]
        V1["veth-host"]
        R["Host routing / NAT"]
        V1 --- B
        B --- R
    end
    subgraph Container["Container network namespace"]
        V2["eth0"]
        L["lo"]
        A["App listening on port"]
        V2 --- A
    end
    V1 --- V2
~~~

Actual configuration also depends on the network driver, firewall, routes, DNS, and platform policies. Docker port publishing typically sets up a path from a host port to a container port via the engine's networking mechanisms; it does not mean the container process shares the host's network namespace.

Some modes alter this boundary. For example, configuring host networking for a container makes the container use the host's network namespace, so processes share interfaces, addresses, and port space with the host. This option must be weighed carefully as it reduces network isolation and can cause port conflicts.

### 3.5. Mount Namespace: Filesystem Visibility

A mount namespace gives a process its own mount table. When a container is created, the runtime typically prepares a root filesystem from image layers and places processes inside a mount namespace with the appropriate directory tree. Volumes or bind mounts are attached at configured paths.

Mount namespaces do not copy filesystem data. They isolate how mounts are seen and managed. Data may still reside on the same host device or directory if bind-mounted into the container. Thus, mounting a sensitive host path into a container still grants real access to that data according to configured permissions and mount options.

Mount propagation determines whether mount or unmount events propagate across mount namespaces. Propagation settings such as `private`, `shared`, or `slave` affect how new mounts are observed between host and container. For workloads needing nested mounts or storage plugins, understand propagation policies clearly.

### 3.6. User Namespace: Identity and Privilege Mapping

A user namespace allows mapping UIDs and GIDs between an inner namespace and the host system. A process can have UID 0 inside a user namespace while mapping to an unprivileged UID on the host. Therefore, root inside a namespace is not necessarily full-privileged root on the host.

You can view the current process's UID/GID map:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

User namespaces are a core building block of rootless containers. When a runtime runs without host root privileges, it can use user namespaces to map identities in combination with other mechanisms. This capability remains subject to kernel limits, sysctl settings, filesystems, networking, and user privileges. Not every administrative operation or device is available inside an unprivileged user namespace.

### 3.7. UTS, IPC, Cgroup, and Time Namespaces

The UTS namespace allows setting a dedicated hostname, helping container processes identify their environment. The IPC namespace separates certain inter-process communication objects so workloads do not accidentally share queues or shared memory regions.

The cgroup namespace restricts a process's view of the cgroup tree and corresponding paths. It does not create new CPU or memory limits; those limits continue to be enforced by the host's cgroup hierarchy and controllers.

The time namespace allows adjusting offsets for certain monotonic and boottime clocks. This is a specialized mechanism for scenarios such as checkpoint/restore or testing. It does not change the wall-clock time in a way that every application sees as an independent system clock.

## 4. Creating and Observing Namespaces on Linux

### 4.1. Using unshare to Create Test Namespaces

The `unshare` utility in the `util-linux` package can launch a process inside new namespaces. The following example creates new mount, UTS, IPC, network, and PID namespaces and runs a shell:

~~~bash
sudo unshare --mount --uts --ipc --net --pid --fork --mount-proc bash
~~~

Inside the new shell, you can observe:

~~~bash
hostname
ip address
ip route
ps -ef
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

The output normally shows a different hostname and network stack from the host; the process list reflects the new PID namespace. The `ip` command requires the `iproute2` package and `ps` requires `procps` utilities to be installed.

When exiting the shell, the test process terminates. Namespaces are reclaimed by the kernel once no processes or references hold them. Creating namespaces may require appropriate privileges; the ability to create unprivileged user namespaces depends on distribution and kernel configuration.

### 4.2. Creating an Unprivileged User Namespace

You can try creating a user namespace and mapping the current user to root inside it:

~~~bash
unshare --user --map-root-user bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

If the command is denied, unprivileged user namespaces may be disabled or restricted on the host. Do not alter shared server policies arbitrarily just to run an example.

### 4.3. Observing and Entering a Container's Namespaces

Useful commands include:

~~~bash
# List namespaces and associated processes
sudo lsns

# View namespaces of a process
sudo ls -l /proc/1234/ns

# Run a command in process 1234's network namespace
sudo nsenter -t 1234 -n ip address

# Enter multiple namespaces of the target process
sudo nsenter -t 1234 -m -u -i -n -p -- bash
~~~

Replace `1234` with the container process's PID on the host. The PID shown by `ps` inside the container may differ from the PID used by the host. You can retrieve the host PID with `docker inspect` or your container management tool.

`nsenter` commands carry high privilege and can modify system state if you run write or network-configuration commands. When merely observing, use read-only status commands and verify the exact PID before entering namespaces.

## 5. How Do Cgroups Manage Resources?

### 5.1. Concept and Hierarchical Structure

Control groups are a kernel mechanism for organizing processes into groups. Each group can be monitored and have resource policies applied. Cgroups are arranged as a hierarchical tree: a parent group can have child groups, and limits or policies at the parent level can affect all child groups.

A process belongs to one cgroup at a time in the corresponding hierarchy. Child processes normally inherit their parent's cgroup location when created, unless the runtime or system manager moves them to another group. The kernel enforces controllers at configured and supported levels.

Cgroups serve three main goals:

- **Accounting:** measuring CPU, memory, I/O, and task counts consumed by a group.
- **Limiting:** setting caps or thresholds so workloads cannot consume beyond their allocated budget.
- **Prioritization and distribution:** allocating relative resource shares across groups or capping consumption rates per policy.

Cgroups do not create separate filesystems, PIDs, or network namespaces. They act on groups of processes and govern the resources those processes consume.

### 5.2. Cgroups v1 and v2

Linux previously used cgroups v1 with multiple separate hierarchies, where controllers such as `cpu`, `memory`, and `blkio` could be attached to distinct trees. Cgroups v2 provides a single unified hierarchy with a more standardized controller model and interface. Many modern Linux systems use cgroups v2, while older environments or compatibility configurations may still use v1 or hybrid mode.

| Characteristic | Cgroups v1 | Cgroups v2 |
|---|---|---|
| Structure | Can have multiple hierarchies for different controllers | Single unified hierarchy |
| Interface | Control file sets vary by controller | Unified interface with clearer delegation rules |
| Hierarchy | Controllers can be organized differently | Controllers are enabled and distributed across the v2 tree |
| Inspection | Read files in each respective hierarchy | Read files such as `cgroup.procs`, `cpu.stat`, `memory.current`, `memory.events` |
| Compatibility | Still encountered on legacy systems or special setups | Preferred on many modern distributions |

You can check which cgroup filesystem is mounted:

~~~bash
findmnt -t cgroup,cgroup2
stat -fc %T /sys/fs/cgroup
~~~

If the filesystem type is `cgroup2fs`, the system uses cgroup v2 at that mount point. How controllers are enabled, delegation is managed, and systemd integrates depends on host configuration.

### 5.3. Common Controllers in Cgroups v2

| Controller | Resource | Example Files or Attributes |
|---|---|---|
| `cpu` | CPU bandwidth and relative weight | `cpu.max`, `cpu.weight`, `cpu.stat` |
| `memory` | Current memory usage, thresholds, and limits | `memory.current`, `memory.high`, `memory.max`, `memory.events` |
| `pids` | Number of tasks in the group | `pids.current`, `pids.max`, `pids.events` |
| `io` | Per-device I/O bandwidth or operation counts | `io.stat`, `io.max`, `io.weight` |
| `cpuset` | CPUs and memory nodes the group may use | `cpuset.cpus`, `cpuset.mems` |

Not every controller is enabled on every host. Cgroup v2 uses `cgroup.controllers` to indicate which controllers are available in a group and `cgroup.subtree_control` to enable controllers for child groups per hierarchical rules. Systemd typically manages the cgroup tree on many distributions, so use systemd interfaces or container runtimes rather than modifying system-managed cgroup trees directly.

### 5.4. Limiting and Measuring CPU

In cgroups v2, `cpu.max` sets a quota and period for the group. For example, `50000 100000` allows the group to use at most 50,000 microseconds of CPU in every 100,000-microsecond period, roughly half of one logical CPU over the long run.

`cpu.weight` specifies relative weight when groups compete for CPU. Weight is a relative sharing policy, not a hard limit on CPU count. `cpu.stat` provides counters for CPU time consumed and throttling events.

This distinction matters when diagnosing performance. A group with a low quota can be throttled even when the host still has idle CPU elsewhere during the period. Conversely, a group with only a low weight can consume additional CPU if no other groups are contending for resources.

### 5.5. Limiting and Tracking Memory

Common files of the memory controller in cgroups v2:

- `memory.current`: amount of memory currently charged to the cgroup.
- `memory.high`: pressure threshold; when exceeded, the kernel can throttle allocations via reclaim to slow allocation rates.
- `memory.max`: hard limit on cgroup memory usage.
- `memory.events`: counters for related events such as `high`, `max`, `oom`, and `oom_kill`.

When a group exceeds `memory.max`, the kernel may trigger OOM handling within the cgroup's scope and terminate one or more processes according to OOM policy. Limiting a container's memory can cause processes to be killed even when the host still has plenty of overall RAM. Thus, when an application exits unexpectedly, inspect logs, exit codes, and `memory.events` rather than checking only free host RAM.

### 5.6. Limiting Task Count and I/O

`pids.max` limits the number of tasks that can exist in the cgroup and its descendant groups within controller scope. Tasks here include kernel-managed execution threads, so do not equate this simply with the process count shown by a `ps` command. This limit prevents a workload from spawning excessive processes or threads and exhausting system resources.

`io.max` can enforce read/write limits for a block device by metrics such as bytes per second or IOPS. `io.stat` provides I/O metrics. Actual impact depends on device type, filesystem, driver, and how the workload accesses data.

## 6. Observing Process and Container Cgroups

### 6.1. Viewing a Process's Cgroup

Linux exposes process cgroup membership via procfs:

~~~bash
cat /proc/self/cgroup
cat /proc/1234/cgroup
~~~

In cgroups v2, a line normally looks like:

~~~text
0::/system.slice/example.service
~~~

The path shows the process's position in the cgroup hierarchy. Exact paths depend on systemd, the container runtime, and platform naming conventions. For containers, the path may include the workload ID or name.

You can check controller status and metrics at the corresponding path under `/sys/fs/cgroup`. Read permissions may be restricted, and a cgroup namespace may make the path visible inside the container differ from the host path.

### 6.2. Viewing Resource Limits of a Docker Container

The following commands inspect configuration and usage:

~~~bash
# View container configuration
docker inspect orders-api

# View CPU, memory, network, and block I/O usage
docker stats orders-api

# View the container's host PID
docker inspect --format '{{.State.Pid}}' orders-api
~~~

`docker stats` provides convenient aggregated metrics. For deeper investigation, look up the host PID's cgroup path and read the corresponding controller files. Note that Docker can run with cgroups v1 or v2 depending on the host, so file names and hierarchy structures may vary.

### 6.3. Example: Creating a Container with Limits

~~~bash
docker run -d \
  --name worker \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  registry.example.com/team/worker:1.0
~~~

This example instructs Docker to limit memory, CPU, and task count for the container. The runtime translates these options into corresponding cgroup settings on the host. Actual values may be represented differently depending on cgroups version and engine configuration.

Setting limits too low can cause OOM kills, throttling, or failures to spawn threads/processes. Base limits on workload measurements, load testing, and necessary headroom, then monitor metrics in production.

## 7. How Namespaces and Cgroups Work Together When Creating a Container

When a runtime creates a container, it prepares the filesystem and process configuration, sets up required namespaces, places the process into the appropriate cgroup, and then launches the process. Exact order and internals vary by runtime, but a key principle is that processes should be placed under resource policies before the workload has a chance to consume unbounded resources.

~~~mermaid
flowchart TD
    A["Container creation request: image + config"] --> B["Prepare root filesystem and mounts"]
    B --> C["Create or join namespaces"]
    C --> D["Place process into cgroup"]
    D --> E["Apply capabilities, seccomp, and LSM policy"]
    E --> F["Launch container process"]
    F --> G["Kernel provides namespace views"]
    F --> H["Cgroup controllers measure and limit resources"]
~~~

You can read the combined outcome through an example:

- PID namespace causes the application to see container PID 1 and processes within the namespace scope.
- Network namespace provides the container's interfaces, addresses, and routes.
- Mount namespace provides the directory tree with the root filesystem and attached volumes.
- User namespace can map internal root to an unprivileged UID on the host.
- CPU cgroup limits the CPU time consumed by the process group.
- Memory cgroup limits memory and reports OOM events.
- Pids cgroup prevents the group from creating too many tasks.

~~~mermaid
flowchart LR
    P["Container processes"] --> NS["Namespaces: separate views"]
    P --> CG["Cgroups: resource groups"]
    NS --> V["PID, network, mount, UTS, IPC, user..."]
    CG --> R["CPU, memory, I/O, pids..."]
    V --> K["Shared Linux kernel"]
    R --> K
~~~

From this diagram, it is clear that a container is not an independent kernel. Processes receive partitioned resource views and managed consumption, yet underlying operations are still executed by the shared host kernel.

## 8. Namespaces and Cgroups Alone Are Not Enough to Secure Containers

Namespaces reduce a process's ability to see or interfere with resources in other scopes. Cgroups control resource consumption. Even so, neither forms an absolute security boundary.

A process can still exploit a kernel vulnerability if it has access to a suitable system call path. Overly broad privileges, sensitive host mounts, or running a container in privileged mode can erode isolation effectiveness. Therefore, runtimes typically combine additional controls:

- **Linux capabilities:** drop unnecessary administrative privileges rather than granting full root powers.
- **Seccomp:** restrict the set of system calls a process is permitted to invoke.
- **SELinux or AppArmor:** enforce mandatory access control policies.
- **User namespaces and rootless mode:** reduce container process privileges on the host when workloads are compatible.
- **Read-only root filesystem:** restrict modifying container binaries or configuration; writable data goes into dedicated volumes.
- **Device and mount policies:** grant only truly necessary devices, paths, and permissions.
- **Host and runtime updates:** patch vulnerabilities in the kernel, runtime, and related system components.

Cgroups are also not a defense against every form of denial-of-service attack. CPU, memory, pids, and I/O limits help protect host resources, yet monitoring, network rate limits, application-level quotas, and proper orchestration policies remain essential.

## 9. Practical Scenarios and How to Diagnose Them

| Symptom | Mechanism to Check | Investigation Direction |
|---|---|---|
| Container sees a different hostname from host | UTS namespace | Check hostname inside container and UTS configuration |
| Container cannot see host processes | PID namespace | Compare `/proc/PID/ns/pid` and PID view |
| Container cannot access host interfaces | Network namespace | Check interfaces, routes, veth, bridge, firewall, and port mapping |
| Container sees a different filesystem from host | Mount namespace | Check root filesystem, bind mounts, volumes, and propagation |
| Root inside container is not root on host | User namespace | Check `uid_map`, `gid_map`, and rootless configuration |
| Container experiences CPU throttling | CPU cgroup controller | Check `cpu.max`, `cpu.stat`, and CPU quota/weight |
| Container gets OOM killed | Memory cgroup controller | Check `memory.max`, `memory.events`, logs, and heap usage |
| Cannot spawn additional threads/processes | PIDs controller or other limits | Check `pids.max`, `pids.current`, and application limits |
| Slow reads/writes under I/O contention | I/O controller and storage path | Check `io.stat`, `io.max`, filesystem, volumes, and devices |

### Scenario 1: Process Is CPU-Throttled

A background worker processes tasks slowly even though the host has plenty of idle CPU. The operations team checks the container configuration and finds a CPU quota equivalent to half a CPU. `cpu.stat` shows increasing throttling time. Once the quota is adjusted to match measured load, the worker receives more CPU time and throughput improves.

Lesson: a CPU quota can throttle a workload even when total host CPU is not busy. Distinguish hard quotas from relative weights and monitor throttling metrics.

### Scenario 2: Application Hits OOM Inside a Container

A Java application runs on a host with plenty of free RAM, yet the container is repeatedly terminated. `memory.events` records `max` or `oom_kill` events. The `memory.max` limit is lower than actual demand for the heap plus native memory, thread stacks, and other memory regions.

The remedy is to measure total actual memory, including both heap and native memory, then adjust container limits and application runtime settings. Simply raising the heap close to `memory.max` can worsen OOM frequency.

### Scenario 3: Rootless Container Cannot Access a Host Resource

A process has UID 0 inside a user namespace yet cannot change network settings or read a host file. This can be intended behavior: UID 0 inside the namespace maps to an unprivileged UID on the host and lacks the required capabilities in that user namespace.

Determine which operations are actually needed, grant least-privilege permissions, or delegate to a dedicated host service. Do not resolve this by switching the container to privileged mode by default.

## 10. Practice Exercise: Inspecting Namespaces and Cgroups

The following exercise uses a test container to observe both mechanisms. It requires Docker Engine on Linux and permission to run Docker commands. Options or cgroup paths may differ on Docker Desktop because Linux containers may run inside a Linux VM.

### Step 1: Run a Resource-Limited Container

~~~bash
docker run -d \
  --name ns-cgroup-lab \
  --hostname lab-container \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  alpine:3.20 \
  sleep 600
~~~

The Alpine image may be pulled from a registry if not already present locally. The `sleep` process keeps the container running for observation.

### Step 2: Compare Internal and External Views

~~~bash
docker exec ns-cgroup-lab hostname
docker exec ns-cgroup-lab sh -c 'readlink /proc/self/ns/pid; readlink /proc/self/ns/net; readlink /proc/self/ns/mnt'
docker inspect --format '{{.State.Pid}}' ns-cgroup-lab
~~~

The `inspect` command returns the container process's PID from the host's perspective. You can use that PID to compare namespaces on the host:

~~~bash
sudo ls -l /proc/12345/ns
sudo cat /proc/12345/cgroup
~~~

Replace `12345` with the actual PID retrieved above. Do not copy the illustrative PID if it does not match your test machine.

### Step 3: Observe Resources

~~~bash
docker stats ns-cgroup-lab
docker inspect ns-cgroup-lab
~~~

`docker stats` shows aggregated CPU, memory, and I/O metrics. `docker inspect` shows the limit configuration Docker stored for the container. If the host uses cgroups v2, you can read controller files at the corresponding cgroup path, such as `cpu.max`, `cpu.stat`, `memory.current`, `memory.max`, `memory.events`, and `pids.current`.

### Step 4: Finish the Exercise

~~~bash
docker stop ns-cgroup-lab
docker rm ns-cgroup-lab
~~~

The test container stops and is removed. Since no volume was created for this exercise, no persistent data remains.

## 11. Checklist for Designing Containers with Namespaces and Cgroups

Before moving a workload to production, verify:

1. **PID:** Does the container need its own PID namespace? How does the main process handle stop signals and reap child processes?
2. **Network:** Which interfaces, ports, routes, and DNS does the container need? Is there a specific reason to share the host network namespace?
3. **Mount:** Can the root filesystem be read-only? Which volumes are needed, and how are permissions and mount propagation configured?
4. **User:** Can processes run as a non-root user? Can user namespaces or rootless mode be used?
5. **IPC and UTS:** Is there any need to share IPC or hostnames with other workloads?
6. **Cgroup:** Have CPU, memory, pids, and I/O limits been set based on load measurements?
7. **Observability:** Are `cpu.stat`, `memory.events`, `pids.events`, and application logs collected for diagnostics?
8. **Security:** Are capabilities, seccomp, SELinux/AppArmor, devices, and host paths appropriately restricted?
9. **Lifecycle:** Does the runtime or systemd properly manage cgroups across container restarts, stops, and removals?

Limits should reflect real workload demands. Overly tight limits degrade throughput or cause OOMs; overly broad limits allow a misbehaving workload to impact other workloads on the same host.

## 12. Conclusion

Namespaces and cgroups are two complementary mechanisms in Linux containers. Namespaces create separate views for PIDs, networking, mounts, UTS, IPC, users, and other resources. Cgroups group processes to measure, allocate, and limit CPU, memory, I/O, and task counts.

When a runtime creates a container, it combines the required namespaces, prepares the filesystem, places processes into appropriate cgroups, and enforces permission, system call, and access control policies. Processes still run on the shared host kernel; the actual degree of isolation and safety depends on the overall configuration.

If a container cannot see a resource, check the corresponding namespace. If a container consumes too much CPU, memory, or I/O, or spawns too many processes, check the corresponding cgroup controller. Distinguishing these two sets of mechanisms clearly helps read container configurations, diagnose issues, and design well-grounded resource limits.
