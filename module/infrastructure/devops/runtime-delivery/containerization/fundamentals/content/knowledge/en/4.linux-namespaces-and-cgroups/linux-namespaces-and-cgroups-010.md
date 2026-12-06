# Controller Concepts and Fundamental Differences Between Cgroups v1 and v2

## Context and Objectives

Linux containers share the kernel with the host machine. Namespaces create isolated views of processes, networking, mounts, IPC, hostnames, and users; meanwhile, **control groups (cgroups)** organize processes into groups so the kernel can monitor and control resource usage. Thanks to cgroups, a system can cap memory, partition CPU time, control process counts, and manage I/O for individual workloads.

In cgroups, a **controller** is the kernel component that provides policies or mechanisms for tracking, limiting, or allocating a resource type or a set of behaviors. For instance, the memory controller manages memory usage; the CPU controller governs CPU allocation; the pids controller limits how many processes/tasks a group can create.

Linux has two primary generations of cgroup interfaces: v1 and v2. Cgroups v1 allows multiple separate hierarchies, where each hierarchy can attach a set of controllers. Cgroups v2 moves to a single unified hierarchy with a more consistent hierarchical model and controller management rules. Understanding these differences helps learners read the right files under `/sys/fs/cgroup`, understand how container engines apply resource limits, and troubleshoot issues across different Linux machines.

This lesson belongs to the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners can:

- Explain cgroups, hierarchies, cgroup nodes, and controllers.
- Distinguish process organization from how controllers enforce resource policies.
- Describe common controllers such as `cpu`, `memory`, `io`, `pids`, and `cpuset`.
- Compare the multi-hierarchy architecture of cgroups v1 with the unified hierarchy of v2.
- Recognize common interfaces and control files in each version.
- Check whether a system uses cgroups v1, v2, or hybrid mode.
- Explain how container engines, systemd, and Kubernetes use cgroups to manage workloads.

## Cgroups, Hierarchies, and Controllers

### What Is a Cgroup?

A **control group**, commonly abbreviated as cgroup, is a group of processes organized by the kernel in a hierarchical tree. Each cgroup can receive resource management policies and have child cgroups that inherit or are constrained by limits at parent levels.

A cgroup is not a complete container. It does not by itself create a separate filesystem, network namespace, or hostname. Cgroups focus on organizing and controlling resource consumption for processes. A container typically combines cgroups with namespaces, a dedicated filesystem, network configuration, and other security mechanisms.

For example, a server may organize workloads into a tree:

    /
    ├── system.slice
    │   ├── ssh.service
    │   └── container-runtime.service
    ├── user.slice
    │   ├── user-1000.slice
    │   │   ├── session-1.scope
    │   │   └── app.slice
    │   └── user-1001.slice
    └── machine.slice
        ├── container-a.scope
        └── container-b.scope

This illustrates a common layout when systemd manages cgroups. Actual names and locations depend on systemd configuration, the engine, and how workloads are launched. Each node in the tree is a cgroup; a process is attached to a node and is subject to policies at that node as well as limits applied by its ancestors.

### What Is a Controller?

A **controller** is the kernel functionality attached to a cgroup to track or control a resource type. Controllers expose interface files in the cgroup filesystem. Administrators or management software write settings to these files and read metrics from them.

The relationship can be understood as follows:

- **Cgroup core** provides group structure, hierarchies, parent-child relationships, and process attachment mechanics.
- **Controllers** enforce policies for a resource type or behavior, such as CPU, memory, I/O, or process count.
- **Cgroup filesystem** exposes files for software to configure and observe.
- **Container engine or system manager** creates cgroups, attaches processes to groups, and writes controller values per workload requirements.

A controller is neither a container nor an independent daemon process. It is kernel functionality exposed through the cgroup subsystem.

### Common Controllers

| Controller | Resource or Behavior | Example Management Capabilities |
|---|---|---|
| `cpu` | CPU time and relative CPU allocation | Set quota, period, or weight |
| `cpuset` | Allowed CPUs and NUMA nodes | Pin workloads to a subset of CPUs |
| `memory` | Memory | Track usage, set thresholds and memory limits |
| `io` | Block device I/O | Limit or allocate bandwidth and IOPS per device |
| `pids` | Number of processes/tasks | Cap the number of processes in a group |
| `hugetlb` | Huge pages | Limit huge page consumption by page size |
| `rdma` | RDMA resources | Track or limit supported RDMA resources |
| `devices` (v1) | Device access permissions | Allow or deny device types by rule |
| `freezer` (v1) | Task freeze state | Freeze or resume a group of tasks |

Controller names, interface files, and support levels depend on the kernel version. Cgroups v2 does not preserve every controller or file from v1 verbatim. For example, v1's standalone `devices` controller does not appear as a regular controller file in v2; modern systems may use cgroup-attached BPF mechanisms to control device access.

### Controllers and Parent-Child Resource Limits

Cgroups are organized as trees, so resource policies are hierarchical. A child cgroup is bound by both its own limits and those of its ancestors. If a parent group is only permitted a portion of CPU or memory, total usage across its child groups cannot exceed the limit enforced at the parent level.

Example:

    workload.slice
    CPU quota: total maximum 2 CPUs
    |
    +-- api.service
    |   CPU quota: maximum 1.5 CPUs
    |
    +-- worker.service
        CPU quota: maximum 1 CPU

Two child cgroups can declare quotas whose sum exceeds the parent limit, yet when running concurrently, actual consumption remains capped by the parent cgroup. Exact distribution and inheritance behavior depend on the controller.

Distinguish two concepts:

- **Limit/quota** places a ceiling on resource consumption. For instance, `memory.max` limits maximum cgroup memory in v2.
- **Weight/share** determines relative priority ratios when multiple groups contend for resources. Weight is neither a guaranteed minimum CPU amount nor a hard quota.

## Key Controllers in Practice

### CPU Controller

The CPU controller governs the amount of CPU time a group can consume or its relative weight during CPU contention.

In cgroups v2, the `cpu.max` file has two values: quota and period, measured in microseconds. Example:

    50000 100000

This configuration permits the group to use at most 50,000 microseconds in every 100,000-microsecond period, equivalent to a 0.5 CPU quota measured in total CPU time. The value `max` in place of a quota indicates no hard quota is set.

The `cpu.weight` file governs a group's relative priority during CPU contention. When groups with different weights compete for CPU, the scheduler distributes time proportionally by weight; when there is no contention, weight alone imposes no hard limit.

In cgroups v1, the CPU controller typically uses files such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.shares`. Names and meanings correspond conceptually, yet values or scripts should not be copied between v1 and v2 without conversion.

### Memory Controller

The memory controller tracks and limits memory used by tasks in a cgroup. Depending on the version, accounting scope can include anonymous memory, page cache, and supported kernel memory allocations.

In cgroups v2, common files include:

- `memory.current`: current memory charged to the cgroup.
- `memory.max`: maximum limit; `max` means no hard limit is set in this file.
- `memory.high`: pressure threshold; when exceeded, the kernel may increase reclaim and slow processes down.
- `memory.events`: event counters such as `high`, `max`, `oom`, and `oom_kill`.
- `memory.swap.max`: swap limit charged to the cgroup if supported by the system.

`memory.high` and `memory.max` play distinct roles. `memory.high` is a throttling threshold that typically subjects processes to reclaim pressure; `memory.max` is a harder ceiling, and when sufficient memory cannot be reclaimed, the system may trigger OOM handling within the relevant scope.

In cgroups v1, common files are named `memory.limit_in_bytes`, `memory.usage_in_bytes`, and `memory.failcnt`. Do not assume these files exist on a machine running cgroups v2.

### I/O Controller

The I/O controller manages read/write operations against block devices. In v2, the controller is named `io` and typically provides files such as `io.stat`, `io.max`, and `io.weight`.

- `io.stat` provides per-device I/O metrics.
- `io.max` lets you set per-device limits, such as bytes per second or IOPS.
- `io.weight` adjusts relative share when groups contend for I/O resources, depending on the device and scheduler.

In v1, the corresponding controller is normally called `blkio` with files such as `blkio.throttle.read_bps_device`, `blkio.throttle.write_bps_device`, or `blkio.weight`.

Whether I/O limits take effect depends on device type, filesystem, kernel, and underlying storage layers. A container using an overlay filesystem or a volume backed by a network filesystem may have a more complex I/O path than a direct block device.

### PIDs Controller

The PIDs controller caps the number of processes/tasks a cgroup can create or contain. It helps prevent a workload from spawning too many processes and exhausting system resources.

In v2, `pids.max` sets the limit and `pids.current` reports the current count. The value `max` imposes no cap if the controller supports it and the file is configured accordingly. When the limit is reached, creating new tasks can fail with an error.

In v1, the `pids` controller also provides `pids.max` and `pids.current`. This is one of the most similar interfaces between the two versions.

### Cpuset Controller

The `cpuset` controller restricts which CPUs and NUMA memory nodes tasks are permitted to run on or allocate from. It is useful on systems requiring control over locality, performance, or CPU partitioning.

In v2, common files include `cpuset.cpus`, `cpuset.cpus.effective`, `cpuset.mems`, and `cpuset.mems.effective`. The `effective` files indicate the actual resource set enforced after accounting for ancestor limits and system configuration.

`cpuset` requires careful configuration: if no valid CPU or memory node exists in the permitted set, tasks may fail to run or allocate memory as intended. On NUMA systems, mismatched CPU and memory node selections can increase memory access latency.

## Cgroups v1: Multiple Hierarchies per Controller

Cgroups v1 was the original design of Linux control groups. A fundamental characteristic of v1 is **multiple separate hierarchies**, where each hierarchy can attach one or more controllers.

For example, a system might mount the CPU controller at `/sys/fs/cgroup/cpu`, memory at `/sys/fs/cgroup/memory`, and pids at `/sys/fs/cgroup/pids`. A single process can belong to one cgroup in the CPU hierarchy and a different cgroup in the memory hierarchy.

Illustrative diagram:

    /sys/fs/cgroup/
    |
    +-- cpu/
    |   +-- service-a/
    |   +-- service-b/
    |
    +-- memory/
    |   +-- service-a/
    |   +-- service-b/
    |
    +-- pids/
        +-- service-a/
        +-- service-b/

Actual layout depends on mounted controllers and how the system manages them. Controllers can be co-mounted into a single hierarchy, yet the same controller cannot be attached to multiple distinct hierarchies simultaneously. This makes coordinating controllers and managing group trees more complex.

### Characteristics of v1

- Each controller or group of controllers can have its own hierarchy.
- One process can reside in different cgroups across different hierarchies.
- Many controllers have their own file sets and rules, forcing management tools to handle multiple paths.
- File naming and semantics can differ across controllers.
- Support for cgroup namespaces and controllers varies by kernel version.
- Some v1-specific controller features were not carried over unchanged into v2.

Cgroups v1 was widely used for years and can still be encountered on legacy systems or compatibility setups. Operators need to recognize v1 so they read the right paths and avoid applying v2 commands.

### Inspecting v1 Information

The `/proc/cgroups` file lists controllers known to the kernel, their hierarchy numbers, and associated cgroup counts. The `enabled` column indicates whether a controller is enabled; this alone does not tell you where every controller is mounted.

The `/proc/self/cgroup` file shows which cgroup the current process belongs to per hierarchy:

    cat /proc/cgroups
    cat /proc/self/cgroup
    mount | grep cgroup

A line in `/proc/self/cgroup` looks like:

    5:memory:/system.slice/example.service

In this example, the hierarchy ID is 5, the controller is `memory`, and the process's cgroup path is `/system.slice/example.service`. Actual output format depends on version and configuration.

## Cgroups v2: Unified Hierarchy

Cgroups v2 was designed to address many inconsistencies in v1 by using **a single unified hierarchy**. Controllers are organized in the same cgroup tree and enabled/disabled for child branches through a unified interface.

On systems using v2, the cgroup filesystem is usually mounted at `/sys/fs/cgroup` with filesystem type `cgroup2`.

Illustrative diagram:

    /sys/fs/cgroup/                 (unified hierarchy)
    |
    +-- system.slice/
    |   +-- api.service/
    |   +-- worker.service/
    |
    +-- user.slice/
    |   +-- user-1000.slice/
    |
    +-- machine.slice/
        +-- container-a.scope/
        +-- container-b.scope/

Controllers can be enabled for a child branch inside the unified hierarchy. A process has one unified cgroup position in this tree, rather than separate positions across multiple controller hierarchies as in v1.

### Fundamental Characteristics of v2

- Uses a single unified hierarchy for supported controllers.
- Controllers are enabled for child cgroups via the parent cgroup's `cgroup.subtree_control` file.
- Controllers appear in a branch only when supported and enabled from the appropriate parent level.
- Interfaces are more standardized, with file names like `cpu.max`, `memory.max`, and `io.max`.
- Has clearer hierarchical rules, including the `no-internal-process` rule for domain controllers.
- Some v1 features are replaced by different mechanisms or lack a direct equivalent interface.

### Controller Availability and Subtree Control

In v2, `cgroup.controllers` lists the controllers available for the current cgroup to enable for its child cgroups. `cgroup.subtree_control` shows the controllers already enabled for the subtree underneath.

For example, inside a parent cgroup permitted to manage children:

    cat cgroup.controllers
    cat cgroup.subtree_control

If the `memory` controller appears in `cgroup.controllers`, a manager can enable it for child cgroups by writing `+memory` to `cgroup.subtree_control`, provided permissions and hierarchy rules allow it.

Enabling a controller at the parent makes the corresponding controller interface files appear in child cgroups. Understand the direction of effect: controllers are enabled in `subtree_control` of the parent cgroup to govern child cgroups, rather than writing to an arbitrary cgroup causing controllers to appear everywhere.

Do not attempt to enable controllers directly at the host's root or modify hierarchies managed by systemd/container runtimes on shared machines. Use a subtree delegated by systemd or a separate lab VM.

### The No-Internal-Process Rule

An important difference in cgroups v2 is the **no-internal-process** rule for domain controllers. When an intermediate cgroup enables domain controllers to distribute resources to child cgroups, that cgroup cannot simultaneously contain processes directly. Processes must be placed in appropriate leaf cgroups.

Example:

    workload.slice/          (parent cgroup distributing controllers)
    |
    +-- api/                 (child cgroup containing API processes)
    |
    +-- worker/              (child cgroup containing worker processes)

This structure clarifies resource distribution from parent to child groups and prevents processes sitting directly in a parent cgroup from competing with child cgroups in hard-to-control ways.

This rule has exceptions and variations for the root cgroup, threaded subtrees, and certain controllers. When designing real systems, follow kernel documentation regarding domain cgroups, threaded cgroups, and controller enablement conditions.

## Fundamental Comparison Between Cgroups v1 and v2

| Criterion | Cgroups v1 | Cgroups v2 |
|---|---|---|
| Hierarchy structure | Multiple separate hierarchies per controller or controller group | One unified hierarchy |
| Process location | Can sit in different cgroups across different hierarchies | One position in the unified tree |
| Enabling controllers | Attach controllers to hierarchies via mount/configuration | Enable controllers for child branches via `cgroup.subtree_control` |
| File interface | Many controller-specific file names and conventions | More uniform interface, such as `cpu.max`, `memory.max`, `io.max` |
| Hierarchy behavior | Behavior and rules can differ across controllers | More consistent hierarchical model |
| Processes in parent cgroups | No general `no-internal-process` rule like v2 | Intermediate domain cgroups enabling controllers for children must follow `no-internal-process` |
| CPU | `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.shares` | `cpu.max`, `cpu.weight` |
| Memory | `memory.limit_in_bytes`, `memory.usage_in_bytes` | `memory.max`, `memory.current`, `memory.high` |
| I/O | `blkio` controller and `blkio.*` files | `io` controller with `io.max`, `io.weight`, `io.stat` |
| Devices | Dedicated `devices` controller | No v1-style dedicated `devices` controller; cgroup BPF can be used |
| Stats and events | File names and accounting depend on controller | More consistent event and stats interfaces across many controllers |
| Compatibility | Encountered on older systems and legacy configs | Standard on modern Linux distributions |

V2 is not simply a renaming of v1 files. It changes the hierarchy model, controller enablement, hierarchical rules, and certain semantics. Management tools must detect the version before writing configuration.

### Why Was v2 Designed?

The multiple independent hierarchies of v1 complicated managing a workload as a single unit. For instance, a container could sit in cgroup A in the CPU hierarchy while sitting in cgroup B in the memory hierarchy. To create, move, or remove a workload, management software had to synchronize multiple separate trees.

V2 unifies a workload's position and how controllers are distributed down child branches. This lets system managers and container runtimes manage resources under one common structure, reduces cross-controller inconsistencies, and supports more consistent semantics.

V2 also lays the groundwork for newer interfaces such as `memory.high`, `memory.events`, and `io.max`. These interfaces support clearer control over resource pressure and workload observability.

### Can v1 and v2 Coexist?

Yes. Some systems run in hybrid mode, where part of the controllers remain attached to v1 hierarchies while other controllers use the v2 unified hierarchy. Modern systems typically prefer unified v2, though actual setup depends on the kernel, distribution, boot parameters, and management software.

Do not conclude the cgroups version merely by seeing a directory named `cpu` or `memory`. Check the filesystem type, mount information, and controller files.

## Identifying the Cgroups Version on Linux

### Checking the Filesystem Type

The following command shows the filesystem mounted at `/sys/fs/cgroup`:

    stat -fc %T /sys/fs/cgroup

Common results:

- `cgroup2fs`: the unified cgroups v2 hierarchy is mounted at that path.
- `tmpfs`: may be the root mount of a cgroups v1 or hybrid layout; inspect sub-mounts.

You can also run:

    findmnt -t cgroup,cgroup2
    mount | grep cgroup

If you see multiple mounts of filesystem type `cgroup` with controllers such as `cpu`, `memory`, and `blkio`, that is normally a v1 layout. If you see a single `cgroup2` mount at `/sys/fs/cgroup`, that is a unified v2 hierarchy.

### Checking Controllers and Process Location

On v2:

    cat /sys/fs/cgroup/cgroup.controllers
    cat /sys/fs/cgroup/cgroup.subtree_control
    cat /proc/self/cgroup

On v1:

    cat /proc/cgroups
    cat /proc/self/cgroup
    findmnt -t cgroup

A process under cgroups v2 typically has a `/proc/self/cgroup` line like:

    0::/user.slice/user-1000.slice/session-2.scope

The `0::` prefix indicates the unified hierarchy. Under v1, a process typically has multiple lines, one per hierarchy or controller group.

These read commands only inspect state. Modifying limits requires write permissions on the relevant cgroup and understanding whether controllers are managed by systemd, a runtime, or another tool.

## Example Cgroups v2 Interfaces

The example below illustrates common files in a child cgroup whose controllers were enabled from its parent:

    /sys/fs/cgroup/lab/
    ├── cgroup.procs
    ├── cgroup.controllers
    ├── cgroup.subtree_control
    ├── cpu.max
    ├── cpu.weight
    ├── memory.current
    ├── memory.high
    ├── memory.max
    ├── memory.events
    ├── pids.current
    └── pids.max

Not every file appears at every node. Controller files appear only when the controller is supported and properly enabled in the hierarchy. Some files appear only at parent cgroups to control subtrees, while others configure or report metrics at the current cgroup.

### CPU Quota

Suppose a cgroup is allowed to use at most 0.5 CPU:

    # Inside a delegated lab cgroup with write permission
    echo "50000 100000" > cpu.max

Read it back:

    cat cpu.max

The first value is quota and the second is period, both in microseconds. To remove the hard quota:

    echo "max 100000" > cpu.max

This is only an interface example. On a real host, do not write arbitrarily to system cgroups; create or request a separate delegated subtree.

### Memory Limit

Set `memory.max` to 512 MiB:

    echo $((512 * 1024 * 1024)) > memory.max

Read usage and events:

    cat memory.current
    cat memory.events

Setting `memory.high` below `memory.max` can help the system apply reclaim pressure before hitting the hard limit:

    echo $((384 * 1024 * 1024)) > memory.high

If the workload exceeds `memory.max` and the kernel cannot reclaim enough memory, OOM handling can occur. Exact impact depends on `memory.oom.group`, cgroup settings, and system conditions.

### PIDs Limit

Cap the group at a maximum of 100 processes/tasks:

    echo 100 > pids.max

Observe the current count:

    cat pids.current

When the group hits the limit, spawning new processes can fail. The PIDs controller helps mitigate the risk of one workload creating excessive processes and affecting other workloads.

## Cgroups in Container Engines and Kubernetes

### Container Engines

Docker Engine, Podman, and other runtimes use cgroups to enforce container resource limits. Example with Docker:

    docker run -d \
      --name web \
      --cpus=0.5 \
      --memory=512m \
      --pids-limit=100 \
      nginx:alpine

These options express container-level policies. Docker Engine and the runtime translate them into cgroup settings matching the cgroups version and controllers supported by the host.

With Podman, similar options can be passed when running a container:

    podman run -d \
      --name web \
      --cpus=0.5 \
      --memory=512m \
      --pids-limit=100 \
      docker.io/library/nginx:alpine

Engine commands abstract away many cgroup files. Actual cgroup paths depend on the cgroup manager, systemd, rootful/rootless mode, and engine version. When diagnosing issues, use engine inspect/info commands and cross-check against `/proc/self/cgroup` or the cgroup filesystem.

### Systemd

On many Linux distributions, systemd manages cgroups by organizing services, scopes, and slices. For example, a service can have CPU or memory limits configured in its unit file. Systemd translates that configuration into the appropriate cgroup files.

Key concepts:

- **Slice:** groups services or scopes hierarchically, such as `system.slice`, `user.slice`, `machine.slice`.
- **Service:** a unit managing a background daemon/service.
- **Scope:** a group of processes tracked by systemd yet typically created externally to systemd, such as a login session or container.
- **Delegate:** allows a service to manage an assigned cgroup subtree, often needed for container runtimes to create their own child cgroups.

On systems running systemd, do not manually write files inside cgroups managed by systemd. Configure limits via unit properties or appropriate delegation mechanisms to avoid conflicting with the system manager.

### Kubernetes

Kubernetes uses cgroups to apply resource limits to pods and containers. The kubelet and container runtime coordinate to create cgroups per node and workload settings.

For example:

- CPU requests express the CPU amount used by the scheduler for pod placement; on the node, requests can also influence CPU share weights.
- CPU limits are typically enforced via quota/throttling in cgroup configuration.
- Memory requests primarily inform scheduling decisions; memory limits are enforced via the memory controller.
- PIDs limits or similar settings can cap process counts depending on node and runtime configuration.

Do not equate a Kubernetes resource request with a kernel hard limit. Requests and limits serve different roles in the scheduler and runtime. Cgroups are the kernel mechanism enforcing or accounting for limits, whereas Kubernetes APIs declare desired workload resources.

## Cgroup Namespaces Differ from Cgroups

Cgroup namespaces and cgroup controllers are related concepts, not synonyms.

- **Cgroups** organize processes and enforce resource policies.
- **Cgroup namespaces** isolate a process's view of the cgroup paths it belongs to.

A cgroup namespace allows processes inside a container to see a dedicated root path for the cgroup hierarchy rather than seeing the host's full cgroup paths. It does not create CPU or memory limits on its own. Limits continue to be enforced by controllers and cgroup configuration.

Similarly, a PID namespace isolates the process ID view without capping process count. To cap process count, you need the PIDs controller. A network namespace isolates the network stack without automatically throttling bandwidth; managing network resources requires other mechanisms such as traffic control or BPF depending on goals.

## Migrating from v1 to v2

Migrating from v1 to v2 requires preparation because interfaces and semantics differ. Some systems support enabling v2 via kernel boot parameters or distribution settings; some systems select the unified hierarchy by default.

Before migrating:

1. Inventory the kernel, distribution, and controllers currently in use.
2. Verify whether the container engine, systemd, kubelet, and runtime support cgroups v2.
3. Check whether applications or scripts read v1 files directly such as `memory.limit_in_bytes` or `cpu.cfs_quota_us`.
4. Identify policies needing conversion: CPU quota/weight, memory limit/high, I/O, and PIDs.
5. Test on a separate VM or node, observing performance and logs.
6. Prepare a rollback plan if the runtime or workloads are incompatible.

Do not switch hierarchies on a Kubernetes node serving active workloads solely via a boot parameter change without a maintenance plan. The runtime, kubelet, and system manager must agree on the cgroups mode; mismatched settings can prevent containers from starting or stop resource limits from taking effect as expected.

### Common Interface Mappings

| Purpose | Cgroups v1 | Cgroups v2 |
|---|---|---|
| CPU quota | `cpu.cfs_quota_us` and `cpu.cfs_period_us` | `cpu.max` |
| CPU share/weight | `cpu.shares` | `cpu.weight` |
| Memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Memory pressure threshold | No direct equivalent to `memory.high` | `memory.high` |
| I/O throttling | `blkio.throttle.*` | `io.max` |
| I/O weight | `blkio.weight` | `io.weight` |
| Process count | `pids.current`, `pids.max` | `pids.current`, `pids.max` |
| Controller availability | `/proc/cgroups` and mount hierarchies | `cgroup.controllers` |
| Enable controller for children | Depends on hierarchy and mounts | `cgroup.subtree_control` |

This table is a conceptual mapping of common interfaces, not a one-to-one value conversion table. Check documentation for your specific kernel and runtime before migrating scripts or policies.

## Common Errors When Working with Controllers

### Controller File Not Found

Causes may include the controller not being enabled in the kernel, not mounted, not enabled for the subtree, or the system running a different cgroups version than expected.

Check the filesystem type, mounts, and `cgroup.controllers`. In v2, a controller must be available at the parent and properly enabled downward to appear in the subtree.

### Cannot Write Values

The process may lack write permissions, the cgroup may be managed by systemd, the controller may not be enabled, or the value may be invalid. Inspect `cgroup.procs`, `cgroup.controllers`, `cgroup.subtree_control`, and permission settings before making changes.

### Enabling a Controller Fails Because Processes Reside in the Parent Cgroup

This may violate v2's `no-internal-process` rule. If an intermediate cgroup needs to enable domain controllers for child cgroups, move its processes into appropriate leaf cgroups before enabling the controller, according to hierarchy rules and permissions.

### CPU Limits Do Not Match Allocated CPU Count

CPU quota caps total CPU time within a period; `cpu.weight` only adjusts relative share under contention. `cpuset` restricts which CPUs tasks may run on. These three mechanisms serve different purposes, so confirm whether you are observing quota, weight, or CPU affinity.

### Container Hits OOM Even Though Host Still Has Free Memory

The memory controller can enforce a separate limit for the cgroup. A container can hit `memory.max` and trigger cgroup-scoped OOM handling even when the overall host still has available memory. Inspect `memory.events`, kernel logs, and the container's memory configuration.

### v1 Scripts Fail on a v2 Machine

Files like `memory.limit_in_bytes` or `cpu.cfs_quota_us` do not exist under the same names in v2. Scripts should detect the cgroups version and use the corresponding interface rather than assuming a fixed path.

## Key Takeaways

A cgroup is a group of processes in a hierarchical tree; a controller is kernel functionality that tracks or controls resources and behaviors for that group. `cpu`, `memory`, `io`, `pids`, and `cpuset` are vital controllers when operating containers. Limits at parent cgroups can constrain child cgroups, while quotas and weights represent two distinct policy types.

Cgroups v1 uses multiple hierarchies that can split by controller, giving a process different locations across multiple trees. Cgroups v2 unifies controllers under one unified hierarchy, enables controllers for child branches via `cgroup.subtree_control`, and enforces clearer hierarchical rules such as `no-internal-process` for domain controllers. When diagnosing or migrating systems, identify the version first, verify available controllers, and use the proper interface rather than assuming v1 and v2 differ only in filenames.
