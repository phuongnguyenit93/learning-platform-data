# Cgroups Limit Resources Without Changing the Machine's Physical Hardware

A host has 16 logical CPUs and 32 GiB of RAM. You run a container with `docker run --cpus=1 --memory=512m`. Question: **does the host now only have 1 CPU and 512 MiB of RAM left?** No. The hardware is not shrunk: the machine still has its original physical CPUs, RAM DIMMs, and I/O devices. Docker simply instructs the operating system to **limit the amount of resources that the container's process group is allowed to use**.

On Linux, the core mechanism enforcing these limits is **control groups (cgroups)**. Cgroups allow the kernel to control CPU time, memory, the number of processes/threads, and certain I/O operations of a set of processes, rather than **changing the hardware itself**, creating additional CPU/RAM, or guaranteeing that each container is pre-allocated a dedicated slice of physical resources.

This lesson belongs to the **Resource Limits** chapter of the Docker module covering Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, and operations. After this lesson, you should be able to explain the difference between **host capacity**, **cgroup limits**, **actual usage**, **reservation/weight**, and **resource isolation**; use Docker CLI/Compose to configure limits; observe them via `docker stats` and cgroup files; identify CPU throttling or OOM; and avoid confusing limits with actually available physical resources.

## 1. The Correct Mental Model: Cgroups Constrain Behavior, Not Physical Hardware

### 1.1. Three Numbers You Must Keep Separate

Imagine a Docker Engine running on a Linux host or inside a Docker Desktop VM:

| Concept | Example | Meaning |
|---|---|---|
| **Physical / available resources of the Engine host** | Host/VM has 8 logical CPUs, 16 GiB RAM | Hardware capacity and OS capacity available for distribution at that time |
| **Limit of a cgroup/container** | CPU quota equivalent to 1.5 CPUs; memory max 512 MiB | The usage **allowed** under the rules enforced by the kernel |
| **Actual resources currently in use** | 0.2 CPU, 80 MiB RAM | What processes are actually consuming, fluctuating with the workload |

A `--cpus=1.5` limit **does not create 1.5 dedicated physical CPUs**. It restricts the total amount of **CPU time** that the cgroup can consume over a throttling period, without necessarily forcing all threads to run only on one or two fixed CPUs.

A `--memory=512m` limit **does not pre-allocate 512 MiB of RAM for the container**. It sets a threshold for managing memory usage; the kernel still uses the host/VM's physical memory and can reclaim cache, swap, or trigger OOM when the limit is exceeded depending on configuration.

### 1.2. Responsibility Diagram

~~~mermaid
flowchart TB
    HW["Physical Hardware<br/>CPU cores, RAM, I/O devices"] --> OS["Linux kernel of the Docker Engine host<br/>scheduler, memory manager, block I/O"]
    OS --> CG["Hierarchical cgroup system"]
    CG --> A["Container A cgroup<br/>CPU quota 1; memory.max 512 MiB"]
    CG --> B["Container B cgroup<br/>CPU quota 2; memory.max 1 GiB"]
    CG --> O["Other cgroups/processes<br/>host and other containers"]
    A --> P1["Processes and threads A"]
    B --> P2["Processes and threads B"]
    O --> P3["Processes outside the two containers"]
~~~

Both containers and host processes **share real resources**. If the host is overloaded, many cgroups contend for CPU/memory, or an ancestor cgroup has a lower limit, actual available capacity can be lower than the numbers you configured.

**Quick mnemonic:** *A limit is a rule controlling consumption; capacity is what the machine has; usage is what processes are currently using.* These three concepts are related, not identical.

### 1.3. Do Cgroups "Reserve" Resources?

You should not think of a CPU quota as "reserving" a CPU. A CPU quota is a **time-based consumption ceiling**. An idle container does not need to receive that full ceiling, and other processes can still be scheduled onto idle CPUs by the scheduler.

Similarly, a memory limit is a **ceiling and handling behavior under memory pressure**; it is not a guarantee that the exact amount of RAM will always be available. Guaranteeing performance also requires host capacity planning, appropriate reservations/priorities, parent cgroup limits, scheduling mechanisms, and measuring real load.

## 2. What Is a Cgroup and Why Does Docker Need It?

### 2.1. Control Groups Attached to a Set of Processes

A cgroup is a **Linux kernel** mechanism for organizing processes into hierarchical groups and applying **monitoring, limiting, or throttling of resources**. Docker Engine and the container runtime place a container's processes into corresponding cgroups. The kernel is what enforces the controllers; the Docker CLI is just a configuration interface.

Examples of common controllers:

| Controller | Primary Control | Observation/Configuration Examples |
|---|---|---|
| `cpu` | CPU bandwidth, CPU sharing weights under contention | `cpu.max`, `cpu.weight` in cgroup v2 |
| `cpuset` | Set of CPUs and memory nodes tasks are allowed to use | `cpuset.cpus.effective` |
| `memory` | Memory usage, reclaim, limits/OOM, certain swap properties | `memory.current`, `memory.max`, `memory.events` |
| `pids` | Number of tasks (processes/threads) that can be created in the cgroup | `pids.current`, `pids.max` |
| `io` | Per-device I/O policies/limits when supported by kernel/driver | `io.stat`, `io.max`, `io.weight` |

Not every controller is available or has identical capabilities on every host. The kernel, cgroup mode, delegation permissions, rootless Docker, container runtime, storage driver, Docker Desktop/WSL, and orchestrator all affect what can be configured.

### 2.2. Cgroup v1 and v2

There are two important interface families:

- **Cgroup v1:** controllers have separate hierarchies/interfaces, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, `pids.max`.
- **Cgroup v2:** a unified hierarchy model with files like `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, `memory.events`, and `pids.max`.

Cgroup v2 is increasingly standard on modern Linux distributions; you should not write guides assuming every host has a v1 path. Before reading files, **detect the mode** in the container or on the host.

A simple check when the container has the cgroup filesystem mounted:

~~~sh
if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
  echo "cgroup v2"
else
  echo "cgroup v1 or another mount layout"
fi
~~~

This check is only a practical indicator. In restricted cgroup namespace/mount environments, paths may differ, not be fully mounted, or be blocked by permissions.

### 2.3. A Cgroup Namespace Is Not Dedicated Resources

Docker can use a **cgroup namespace** so processes inside a container see a virtualized view of the cgroup path. This does not create extra physical RAM/CPU; it changes **the visibility scope of the cgroup hierarchy**, while the kernel still enforces limits on the processes.

Also distinguish:

- **Namespaces** (PID, network, mount, user, etc.): isolate views/identifiers and certain system objects.
- **Cgroups**: measure and throttle resources of a group of processes.
- **Seccomp, capabilities, AppArmor/SELinux**: restrict behavior and privileges, not substitutes for CPU/memory limits.
- **VMs**: virtualize hardware/OS with a different boundary; cgroups can still be used inside a VM.

Having a cgroup for a container does not mean it has its own kernel, physical CPU, or RAM stick.

## 3. CPU: Quota, Weight, and Cpuset Are Three Different Controls

### 3.1. `--cpus` Limits CPU Time, Not Core Count

Example:

~~~bash
docker run --rm --cpus=0.5 alpine:3.21 \
  sh -c 'echo "container started"; sleep 2'
~~~

`--cpus=0.5` sets a CPU bandwidth ceiling equivalent to **half the time of one logical CPU per throttling period**, via the CPU quota/period mechanism. It does not remove half a CPU from the host operating system.

In cgroup v2, this mechanism is typically represented by `cpu.max`:

~~~text
50000 100000
~~~

These two numbers illustrate a **50,000-microsecond quota over a 100,000-microsecond period**, i.e., 0.5 CPU in terms of average CPU time per period. Actual units and values should be read from the cgroup; do not assume every setup shares the same default period.

For `--cpus=2` on an 8-CPU host, threads can be scheduled across multiple CPUs, but long-term total CPU time is throttled to the equivalent of 2 CPUs (when the quota is enforced). You should not say "Docker now only sees 2 physical CPUs."

### 3.2. What Is CPU Throttling?

When processes try to use more CPU than allowed by the quota within a period, the kernel can **throttle** the cgroup until the next period. Practical consequences:

- Throughput for CPU-bound work drops.
- Request latency can increase.
- Host CPU metrics might not reach 100%, yet the container is still experiencing throttling.
- Host RAM and physical CPU clock speed are not reduced by Docker just because of a quota.

In cgroup v2, `cpu.stat` typically provides counters like `nr_periods`, `nr_throttled`, and `throttled_usec`. Do not use a single cumulative counter to conclude severe throttling is happening right now: measure **the rate of change over time** alongside latency/CPU usage.

### 3.3. `--cpu-shares` / CPU Weight Is Only Relative Priority

Example:

~~~bash
docker run --rm --cpu-shares=512 alpine:3.21 sleep 2
~~~

CPU shares **do not set a hard cap of "maximum 512 CPUs"** and are not equivalent to `--cpus=0.5`. They establish a **relative weight when groups contend for CPU**; if the host is idle, a container can use more CPU than some imagined ratio derived from its weight.

In cgroup v2, Docker/runtime can translate shares into `cpu.weight` (whose scale and conversion rules differ from v1). Do not compare `--cpu-shares` values directly against `cpu.weight` without knowing the conversion formula.

For example, two containers with different weights only show a clear difference when they **contend for CPU** under suitable limit/ancestor cgroup conditions. Weight does not guarantee latency or an absolute amount of CPU.

### 3.4. `--cpuset-cpus` Restricts the Allowed Set of CPUs

~~~bash
# Only use when the host/Engine actually has logical CPUs 0 and 1
docker run --rm --cpuset-cpus="0-1" alpine:3.21 sleep 2
~~~

`--cpuset-cpus` restricts **CPU affinity/cpuset**: processes may only be scheduled on the allowed CPUs. This is a **different** mechanism from quota:

| Limit | Question It Answers | Does It Dedicate Physical CPUs? |
|---|---|---|
| `--cpus=1.5` | How much CPU time may the cgroup consume? | No |
| `--cpu-shares=512` | Under contention, what is the group's relative weight? | No |
| `--cpuset-cpus="0-1"` | Which logical CPUs may tasks run on? | No; other processes can still use those same CPUs |
| No CPU limit set | How much may the cgroup use while host capacity remains? | Depends on host, parent cgroups, and other workloads |

Achieving strict physical CPU isolation for a workload requires appropriate host-level scheduling and CPU isolation design, not just a single Docker flag.

## 4. Memory: A RAM Limit Is Not a Pre-Allocated RAM Region

### 4.1. `--memory` Is a Cgroup Memory Constraint

Example:

~~~bash
docker run --rm --memory=128m alpine:3.21 \
  sh -c 'echo "memory-limited-container"; sleep 2'
~~~

Docker requests the memory controller to enforce a hard limit corresponding to **128 MiB**. In cgroup v2, `memory.max` typically shows:

~~~text
134217728
~~~

The number is in bytes (`128 × 1024 × 1024`). **No operation creates an extra 128 MiB of RAM**, nor is 128 MiB of physical RAM locked exclusively for the container.

In practice, the memory controller accounts for multiple usage types—such as anonymous memory and page cache charged to the cgroup according to kernel rules—**not just the application's heap**. A Java application with a capped heap also has metaspace, thread stacks, JIT code cache, and native allocations.

### 4.2. Approaching the Memory Limit

A process may allocate more memory or access data, causing memory usage to rise. When the cgroup comes under pressure:

1. The kernel can reclaim page cache or other reclaimable pages.
2. If policy and host permit, some data may be swapped out, depending on limits/configuration.
3. If an allocation cannot be satisfied within the limit, a **cgroup OOM** can occur and the kernel selects a task to kill.

**Not every limit exceedance immediately terminates the container**, because the kernel may reclaim/swap or processes may be stopped/constrained by other mechanisms. Conversely, the entire system can experience a **host-level OOM** even when every individual container has a limit.

When investigating, look for:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'
docker stats --no-stream CONTAINER_NAME
~~~

If the container was OOM-killed, you will typically see `.State.OOMKilled=true` with a matching status. **Exit code 137 alone does not prove OOM**, because a process can also receive `SIGKILL` for other reasons.

### 4.3. Memory Reservation Is Not a Hard Cap

Parameters such as `--memory-reservation` are a **soft limit / throttling signal under pressure** according to Docker and kernel semantics, not `--memory`. How this maps to cgroup files can differ between v1 and v2.

If you configure a 256 MiB reservation and a 512 MiB hard limit, you should not interpret that as Docker having **pre-reserved 256 MiB of physical RAM** for the container to always use. The host still has shared limits, the kernel can reclaim/throttle based on policy, and multiple containers can still contend for memory.

### 4.4. Memory Swap Can Behave Differently Than Expected

Conceptual example:

~~~bash
docker run --rm --memory=256m --memory-swap=512m \
  alpine:3.21 sleep 2
~~~

In the Docker CLI, `--memory-swap` sets the **combined memory + swap limit** according to configuration semantics, **not just the additional swap size**. In the example above, a 512 MiB total can allow up to 256 MiB of additional swap on top of 256 MiB of memory if the host supports and enables swap. Setting `--memory-swap` equal to `--memory` generally disallows using swap beyond the memory limit.

**Do not assume every environment has swap**: the kernel, cgroup v2, rootless mode, Docker Desktop/VM, and host configuration can prevent the option from working as expected or produce warnings. In the main lab, we leave swap unchanged so experiments do not depend heavily on host specifics.

### 4.5. Why Can `docker stats` and `memory.current` Differ?

`docker stats` provides a convenient display of usage/limit and CPU/I/O. On certain Docker CLI platforms, **MEM USAGE** is adjusted to exclude part of reclaimable/inactive page cache compared to the raw memory charge in the cgroup.

Therefore:

- `memory.current` (cgroup v2) shows the memory charge according to the kernel's accounting.
- `docker stats` is Docker's aggregated view, which may process cache metrics before displaying them.
- `free -m` or `/proc/meminfo` inside a container **may reflect the host/VM**, not the cgroup's `memory.max`.
- OOM status and memory pressure should be verified using multiple pieces of evidence, not just a single `free` command.

## 5. Process and I/O Limits: Not Just CPU and RAM

### 5.1. The PIDs Controller Limits Processes/Threads

~~~bash
docker run --rm --pids-limit=64 alpine:3.21 sleep 2
~~~

This limit targets the number of tasks the cgroup is allowed to create. On Linux, some tools display processes by PID, but the kernel/cgroup PIDs controller counts **tasks**, which can include threads. Thus `--pids-limit=64` **does not guarantee you can create 64 processes with hundreds of threads each**.

Near the threshold, calls to create new processes/threads can fail with messages like `Resource temporarily unavailable`. This helps bound the blast radius of runaway process-spawning loops, but does not replace application security or ulimit/user limits.

Cgroup v2 typically exposes `pids.current` and `pids.max`. In Java/Node.js containers, account for thread pools, worker processes, and child processes when setting the limit.

### 5.2. I/O: Limiting Device Access Performance, Not Shrinking the Disk

Docker/Linux can support block I/O options such as **I/O weight** or **per-device bandwidth/IOPS limits**. Availability depends on the `io`/`blkio` controller, filesystem, driver, and physical device.

Illustrative syntax example (do not run against an arbitrary device):

~~~bash
# TEMPLATE: use only after identifying the exact block device on the Engine host.
docker run --rm \
  --device-read-bps=/dev/DEVICE:1mb \
  alpine:3.21 sleep 2
~~~

`/dev/DEVICE` must be replaced with an actual valid device on the Linux host; the option may not be supported on Docker Desktop or certain backends. **Do not use carelessly on production storage.**

I/O limits:

- **Do not change the physical capacity of the disk.**
- Do not automatically cap total bytes stored in a named volume or writable layer as a disk quota.
- Can throttle throughput/IOPS for access to the specified device when the controller supports it.
- Do not guarantee absolute I/O performance under contention, cache hits, or network-backed storage.

If your goal is to limit **storage capacity** (a disk quota), you need storage-driver/filesystem quotas, volume backend quotas, or dedicated policies. Never call `--memory=512m` or I/O weight a "disk size limit."

### 5.3. Table of Common Limits

| Operational Need | Docker CLI | Primary Effect | Does Not Mean |
|---|---|---|---|
| CPU time ceiling | `--cpus=1.5` | CPU bandwidth quota | Having 1.5 dedicated physical CPUs |
| CPU weight | `--cpu-shares=512` | Relative priority under contention | Hard cap at 50% CPU |
| Allowed CPU set | `--cpuset-cpus="0-1"` | CPU affinity/cpuset | Nobody else can use CPUs 0 and 1 |
| Memory ceiling | `--memory=512m` | Memory controller limit | Container is pre-allocated 512 MiB RAM |
| Memory under pressure | `--memory-reservation=256m` | Soft guidance/throttling | Reserving 256 MiB of physical RAM |
| Swap policy | `--memory-swap=1g` with `--memory` | Total memory + swap depending on host | Creating additional physical swap/RAM |
| Task ceiling | `--pids-limit=128` | Number of tasks that can be created | Configuring all ulimits/thread pools |
| Device I/O | `--device-read-bps=...` | Device read throttling when supported | Shrinking disk capacity |
| Network bandwidth | No single universal `--cpus` equivalent | Requires separate network shaping/policy | CPU cgroup automatically capping network bandwidth |

## 6. Two Common Confusions: Host Capacity vs. Kernel Info Inside a Container

### 6.1. Why Can `nproc` Report More CPUs Than the CPU Quota?

Suppose a host has 8 logical CPUs and a container is given `--cpus=1`. When running `nproc`, `lscpu`, or checking `/proc/cpuinfo`, you **should not assume** those tools will report "only one CPU." They may reflect online CPUs, CPUs in the affinity mask, or namespace/cgroup context depending on the tool and kernel.

A CPU quota **limits CPU time**, not necessarily the number of processors reported by the OS or the CPU mask. To check the quota, read `cpu.max` (v2) or v1 quota files and Docker inspect fields.

Runtimes like the JVM or thread-management libraries may **be cgroup-aware** and adjust parallelism/heap accordingly. However, never assume every language version or library shares identical container-awareness behavior.

### 6.2. Why Can `free` Display More Memory Than the Memory Limit?

The command:

~~~bash
docker run --rm --memory=128m alpine:3.21 cat /proc/meminfo
~~~

can show numbers **for the Linux kernel host/VM's RAM**, rather than `128 MiB`. This **does not prove the limit was ignored**.

To check the real limit, read:

~~~bash
# Cgroup v2 example; only valid if this interface is present in the container.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
~~~

With Docker Desktop, the "host" for Linux containers is typically a VM/WSL environment, so `/proc/meminfo` can reflect RAM allocated to the VM, **not necessarily the laptop's total physical RAM**.

### 6.3. Arithmetic Example: You Cannot Add Limits Together to Create New Hardware

Suppose a Docker Engine host has 4 CPUs and 8 GiB of RAM, and three containers are configured:

| Container | CPU Quota | Memory Hard Limit |
|---|---:|---:|
| A | 2 CPU | 4 GiB |
| B | 2 CPU | 4 GiB |
| C | 2 CPU | 4 GiB |
| **Sum of declared ceilings** | **6 CPU** | **12 GiB** |

A sum of ceilings **greater than host resources** still does not give the host 6 CPUs or 12 GiB. If all three containers demand their maximum simultaneously, they will contend for real resources and may suffer throttling, memory pressure, swap, and OOM.

Cgroups **constrain and distribute**, rather than "multiplying hardware." Workload planning must account for actual aggregate demand, burst levels, headroom for the host/daemon, page cache, sidecars, and failure scenarios.

## 7. Docker CLI: Setting Limits at Container Creation

Combined example:

~~~bash
docker run -d \
  --name cgroup-demo \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 600
~~~

This creates a sleeping container that consumes very few resources, yet has explicit **limits**. The goal is inspecting configuration; do not intentionally starve the host of RAM or run prolonged stress tests.

Read the requested configuration:

~~~bash
docker inspect cgroup-demo \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

The numbers in `inspect` are typically in **bytes**, **NanoCpus**, and task count for each respective field. For example, `NanoCpus` for 0.5 CPU is usually `500000000`. Understand that these fields are **the configuration Docker recorded**, while kernel enforcement must also be verified in the cgroup and host warnings/support info.

View actual activity:

~~~bash
docker stats --no-stream cgroup-demo
~~~

Since the container's command is just `sleep`, CPU usage and memory usage will be far below the limits. This is normal and **demonstrates that a limit does not mean resources are already consumed or fully allocated**.

### 7.1. Updating Limits on an Existing Container

The Docker CLI supports `docker update` for certain limits, depending on the environment:

~~~bash
docker update --cpus=0.75 --memory=192m cgroup-demo
docker inspect cgroup-demo \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
~~~

This is an example for an existing lab container. Some limits cannot be updated in the same way or require conditional handling depending on driver/kernel; lowering a memory limit below current usage can trigger pressure/OOM. **Do not modify production limits live** before measuring usage and preparing a rollback.

With Docker Compose, resource limits should live in **version-controlled declarative files** so recreates preserve consistent behavior. Manual changes via `docker update` do not replace updating the deployment's source configuration.

### 7.2. Resource Limits Do Not Live in a Dockerfile Like ENTRYPOINT

A Dockerfile defines how to build an **image**: base image, binaries, libraries, entrypoint, runtime defaults, etc. CPU/memory limits are policies applied when **creating a container** or deploying a service.

You cannot treat:

~~~dockerfile
FROM alpine:3.21
CMD ["sleep", "600"]
~~~

as a Dockerfile that sets a hard memory limit just because the program runs lightly. Limits must be configured via `docker run`, Compose, Kubernetes, Swarm, or an appropriate orchestrator; each mechanism has specific scope and semantics.

## 8. Lab A — Observing Cgroups Directly Without Stress

This lab demonstrates that Docker has **configured limits** in the kernel, while the container does not automatically consume up to those limits.

**Prerequisites:** Docker Engine running Linux containers, supporting CPU/memory/PIDs flags, and able to pull `alpine:3.21` if not already cached. On Docker Desktop, cgroups live inside the Linux VM/WSL; do not alter host settings and do not use privileged mode.

### 8.1. Create a Container With Small, Safe Limits

~~~bash
docker run -d \
  --name cgroup-demo \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 600
~~~

If you already ran the similar command in section 7, **reuse the `cgroup-demo` container** rather than creating two containers with the same name. Verify:

~~~bash
docker ps --filter name=cgroup-demo
docker inspect cgroup-demo \
  --format '{{json .HostConfig}}'
docker stats --no-stream cgroup-demo
~~~

`inspect` can print many JSON fields; avoid dumping full production inspect output into public logs because it may contain sensitive configuration. This lab provides no credentials.

### 8.2. Inspect Cgroup v2 From Inside the Container

~~~bash
docker exec cgroup-demo sh -c '
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    echo "mode=cgroup-v2"
    printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
    printf "memory.max="; cat /sys/fs/cgroup/memory.max
    printf "memory.current="; cat /sys/fs/cgroup/memory.current
    printf "pids.max="; cat /sys/fs/cgroup/pids.max
    printf "pids.current="; cat /sys/fs/cgroup/pids.current
  else
    echo "mode=not-unified-v2; inspect v1 layout separately"
  fi
'
~~~

With cgroup v2 and the configuration applied as expected:

- `cpu.max` is typically around `50000 100000`, representing 0.5 CPU in quota/period.
- `memory.max` is typically `134217728` bytes, corresponding to 128 MiB.
- `pids.max` is typically `64`.
- `memory.current` is the **current** usage, well below the limit for a sleeping container.
- `pids.current` reflects existing tasks, typically far fewer than 64.

Files may be missing or permission-restricted depending on cgroup mode, namespace, rootless mode, and runtime. If the container does not expose all controller files, check `docker info`, `docker inspect`, and host configuration reports instead of using `--privileged` to force the lab.

### 8.3. Where to Look on Cgroup v1

On cgroup v1 systems, mount paths typically look like:

~~~text
/sys/fs/cgroup/cpu/cpu.cfs_quota_us
/sys/fs/cgroup/cpu/cpu.cfs_period_us
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/pids/pids.max
~~~

However, the mount layout can vary—for example, controllers may be co-mounted or processes may see a different hierarchy. Do not blindly copy paths and conclude a limit "does not exist" when one file is unreadable. `docker info` usually reports the cgroup version and warnings about controllers/capabilities used by the Engine.

### 8.4. Correlating Host and Container Observations

On the Docker Engine/VM host, **authorized operators** can inspect host capacity using OS tools. From the Docker CLI:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker stats --no-stream cgroup-demo
~~~

`docker info` displays the total resources Docker Engine reports for the environment it runs in, which is not necessarily the entire desktop hardware if the Engine runs inside a VM. Compare with `cpu.max`/`memory.max` to see that:

- The Engine can access more CPU/RAM than the container limit.
- A sleeping container does not consume its full limit.
- Container limits do not change the Engine's `.NCPU` or `.MemTotal` values.

### 8.5. Clean Up the Lab Container

~~~bash
docker rm -f cgroup-demo
~~~

Only remove it once you have confirmed this is the container created by the lab. This command stops the `sleep` container and removes it. Do not use `docker system prune` to clean up a single container.

## 9. Lab B — CPU Quota Can Cause Throttling Without Shrinking Host CPUs

This experiment is **optional** because it generates short CPU load. Only run it on a personal machine or authorized environment—not on production hosts or shared CI runners.

To run a short workload (a few seconds) in Python while keeping the quota low:

~~~bash
docker run --rm \
  --cpus=0.50 \
  --memory=128m \
  python:3.12-alpine \
  python -c 'import time; end=time.monotonic()+3; n=0
while time.monotonic()<end:
    n+=1
print("cpu-workload-finished", n)'
~~~

This program **does not measure absolute performance**: the iteration count depends on the CPU, platform, container startup, host load, and quota. It simply provides a time-bounded CPU-bound job, not a formal benchmark.

To observe throttling counters, run a named active container and read `cpu.stat` before and after a load phase (if cgroup v2 and the environment support it). Do not draw conclusions from a single absolute `nr_throttled` value, since the counter may have accumulated earlier.

### 9.1. CPU Percentage Is Often Misunderstood

`docker stats` can report CPU% higher than 100% when a container uses multiple logical CPUs on a multi-core system (according to Docker's calculation). `--cpus=0.5` does not mean "the host always displays 50% total CPU" on a 16-CPU host. It represents the equivalent of **0.5 logical CPU** under the quota; percentage of **total physical host CPU** is a different metric.

A CPU quota does not force processes to run on a single specific core. To see where threads are scheduled, you need host affinity/cpuset/scheduler data; quota and affinity remain two separate policies.

### 9.2. Latency Can Degrade Even When Host CPU Is Idle

If an app has a 0.5 CPU quota, it can be throttled even while host CPUs have spare capacity. That reflects **the limit you configured**, not proof that the host lacks physical CPUs.

When tuning web/worker services, monitor **request latency**, queue length, CPU throttling, worker count, and GC. Do not raise the quota simply because a request looks slow if the root cause is I/O, locking, or networking.

## 10. Lab C — Memory Limits and Avoiding Unnecessary OOM

You do not need to force a container to OOM to prove the memory controller exists. We can run an application that allocates a small amount of memory well below the lab limit:

~~~bash
docker run --rm \
  --memory=128m \
  python:3.12-alpine \
  python -c 'data=bytearray(16*1024*1024); data[0]=7; print("allocated-bytes=",len(data))'
~~~

This is a 16 MiB allocation example and does not force the host into heavy memory pressure. The Python interpreter and runtime add overhead, so actual usage is **greater than 16 MiB**; this is normal. If the host/Engine is severely starved of resources, the app may still fail; do not treat this as a measurement of host RAM.

In production environments, the goal is not forcing OOM to "test," but **setting limits based on measured peak usage and headroom**, configuring alerts and restart/rollout policies, and verifying failure handling on OOM.

### 10.1. OOM Kill, Exit Codes, and Post-Incident Investigation

When a container stops abnormally:

~~~bash
docker ps -a --filter name=YOUR_CONTAINER
docker inspect YOUR_CONTAINER \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker logs --tail 100 YOUR_CONTAINER
~~~

Replace `YOUR_CONTAINER` with an actual container. If a container was created with `--rm` and removed immediately upon exit, you no longer have an object to inspect; for incidents requiring diagnosis, retain the container or collect metrics/logs beforehand.

Some signals:

| Signal | May Indicate | Must Not Conclude |
|---|---|---|
| `OOMKilled=true` | Kernel/Docker recorded an OOM kill for the container | Every memory failure is an OOM kill |
| `ExitCode=137` | Process died from SIGKILL or equivalent cause | Definitely caused by exceeding `--memory` |
| `memory.events: oom_kill` increased (v2) | A task in the cgroup was OOM-killed | No need to correlate timestamps/processes |
| `docker stats` memory near limit | Memory pressure may be increasing | Next run will definitely OOM at that exact displayed number |
| Host still has free RAM | Host has not exhausted RAM by one metric | A cgroup cannot hit OOM or be throttled |
| `free -m` in container shows host RAM | Procfs has a host/VM view | The container is allowed to consume all that RAM |

**A cgroup OOM can happen even when the host has free RAM**, because the container's hard limit is an independent constraint. Conversely, a host-level OOM can still occur when combined pressure across multiple processes exceeds host capacity.

## 11. Docker Compose: Setting Limits in Deployment Configuration

Compose helps declare resource policies consistently across service creations/recreates. Example of a simple API:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
    ports:
      - "127.0.0.1:18080:8080"
    cpus: 0.50
    mem_limit: 128m
    mem_reservation: 64m
    pids_limit: 64
    restart: unless-stopped
~~~

These fields illustrate:

- `cpus: 0.50`: CPU time limit equivalent to 0.5 CPU when supported by the Engine.
- `mem_limit: 128m`: hard memory limit.
- `mem_reservation: 64m`: memory reservation / soft policy request, **not pre-allocating 64 MiB of RAM**.
- `pids_limit: 64`: task ceiling for the service container.
- `ports`: publishes on the host's IPv4 loopback for the lab; does not expose the port to the Internet.
- `restart: unless-stopped`: restart policy when the container exits; **does not fix a memory limit that is too low** and can cause a restart loop if the app repeatedly OOMs.

Run in a dedicated directory containing `compose.yaml`:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 30 api
docker stats --no-stream
~~~

Verify the actual limits:

~~~bash
docker compose ps -q api
docker inspect CONTAINER_ID \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

Replace `CONTAINER_ID` with the ID returned by the previous command. Do not assume all Compose/Engine versions apply these fields identically; cross-check with `docker inspect` and runtime cgroup files.

Clean up the specific lab project:

~~~bash
docker compose down
~~~

This does not automatically remove images, named volumes, or build cache. Do not add `--volumes` without checking data first.

### 11.1. How Is `deploy.resources` Different?

You may encounter Compose/Swarm configurations using `deploy.resources.limits` and `deploy.resources.reservations`. This is a **deployment declaration layer**; how it is applied depends on deployment mode, Compose implementation, orchestrator, and version.

Do not treat `reservations.cpus: '1'` as creating **a dedicated physical CPU**, nor `reservations.memory` as hard-allocating RAM in the Linux kernel. In Swarm/schedulers, reservations also drive **scheduling and placement decisions**. Hard limits and reservations have different semantics.

To avoid ambiguity in single-host `docker compose up` labs, use supported service-level fields and **verify via inspect/cgroup**. If a project uses both service-level fields and `deploy.resources`, they must be consistent per the documentation of the Compose version in use.

### 11.2. Docker Compose Recreate and New Limits

When changing `cpus`, `mem_limit`, or `pids_limit` in a Compose file, apply the change through a service update/recreate workflow, then verify the actual container. `docker compose restart` only restarts the existing container and **is not a guaranteed mechanism to recreate `HostConfig`** when the Compose file changes.

When lowering a memory limit, compare against actual/peak usage and application configuration to avoid triggering immediate OOMs after rollout. Have a rollback plan if the system starts throttling or running out of RAM.

## 12. Cgroups, Build Limits, and Multi-Language Applications

### 12.1. BuildKit Also Consumes Engine/Host Resources

When running `docker build`, compiling, resolving dependencies, and compressing layers consume real CPU, RAM, and I/O. A **runtime container's** cgroup limit does not automatically regulate all resources used by the **BuildKit builder** or other build containers.

With the Buildx `docker-container` driver, the builder may run as a separate container with resource policies applied by the driver/host. With other drivers, resource isolation/allocation can differ. To optimize build performance, measure builder and host resources, caching, concurrency, and storage.

Do not infer that `docker run --cpus=1` on an application limits CPU for the entire Docker Engine or all future `docker build` runs.

### 12.2. How Do JVM, Node.js, and Python Read Resource Limits?

- **Java/JVM** in modern versions can be cgroup-aware when deciding heap sizing and effective CPU count. However, `-Xmx`, thread pools, native memory, metaspace, and runtime version still matter.
- **Node.js** has an event loop and worker threads; libraries/worker pools may size themselves based on visible CPUs or other signals. Do not assume a 0.5 quota automatically shrinks every worker pool.
- **Python** and many compute libraries spawn threads/processes based on explicit configuration, CPU counts, or OS APIs. A CPU quota does not guarantee they pick the optimal worker count.

For example, Java with `-Xmx400m` in a `--memory=512m` container does not have 112 MiB "guaranteed" for everything else: the JVM still uses native memory, thread stacks, page cache, and native libraries. Always measure in practice.

### 12.3. Having Two Networks or Multiple Volumes Does Not Increase RAM

Networks and volumes relate to connectivity and storage; they do not change physical hardware. A named volume can be mounted into a container that needs data, yet `--memory` still governs the process/cgroup's memory usage per kernel rules; page cache and tmpfs can contribute to memory accounting.

In particular, **tmpfs** typically uses a memory-backed filesystem: storing large amounts of data in tmpfs can increase container/host memory pressure. Tmpfs is not "free RAM disk outside the memory limit."

## 13. Systematic Diagnosis: Limit, Usage, or Genuine Host Resource Shortage?

### 13.1. Common Symptoms Table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Container CPU is slow even though host CPUs are idle | Low CPU quota, throttling, restrictive cpuset, or blocked workload | `cpu.max`, `cpu.stat`, `docker stats`, latency, affinity |
| `nproc` shows more CPUs than `--cpus` | CPU quota does not necessarily reduce visible processor count | Compare `cpu.max`/inspect with `nproc`/`/proc/cpuinfo` |
| `free -m` reports large RAM despite `--memory=128m` | `/proc/meminfo` reflects host/VM | `memory.max`, `memory.current`, inspect |
| Container exited with 137 | OOM kill, SIGKILL, or another cause | `.State.OOMKilled`, events, logs, host kernel logs if authorized |
| Container OOMs while host still has RAM | Cgroup hard limit is lower than demand | `memory.events`, `memory.max`, peak usage, heap/native memory |
| Memory reservation does not "hold" enough RAM | Reservation is not pre-allocation/guarantee | Distinguish soft policy from hard limit and node capacity |
| `--memory-swap` behaves unexpectedly | Host lacks swap or cgroup/kernel policies differ | `docker info` warnings, memory/swap settings, host swap |
| Cannot create worker/thread | `pids.max`/ulimit or another process limit is too low | `pids.current`, `pids.max`, error logs |
| Disk full while memory remains | Disk capacity, volumes/logs/build cache, not RAM limit | `docker system df -v`, host filesystem capacity |
| Slow I/O while CPU quota is not saturated | Storage contention, device I/O limit, page cache, network volume | I/O metrics, `io.stat`, host device metrics |
| Compose `mem_limit` changed but container keeps old limit | Configuration not recreated/applied, or wrong context | `docker compose config`, `inspect HostConfig`, cgroups |
| `docker stats` differs from cgroup files | Cache accounting/sampling/driver differences | Compare source fields and measurement timestamps |
| Docker Desktop reports less RAM than laptop RAM | Linux Engine runs inside a VM/WSL with its own capacity | Desktop/WSL settings, `docker info`, host metrics |
| Resource limits not enforced in rootless mode | Controller not delegated or unsupported by kernel/backend | `docker info` warnings, cgroup mode, delegation permissions |
| Multiple containers have summed memory limits exceeding host RAM | Limits are independent ceilings, not newly created RAM | Capacity planning, host pressure, memory events, and OOM |

### 13.2. Recommended Investigation Workflow

1. **Identify the host/Engine:** `docker context show`, `docker info`; Docker Desktop/WSL and a native Linux host do not necessarily share the same capacity.
2. **Identify the container and policy:** `docker inspect` to read `HostConfig.Memory`, `NanoCpus`, `PidsLimit`, and related parameters.
3. **Verify actual controllers:** cgroup v1/v2, `cpu.max`, `memory.max`, `pids.max`, and kernel warnings.
4. **Observe usage over time:** `docker stats`, CPU throttling, memory events, latency, throughput, CPU/host pressure.
5. **Compare against application demand:** heap/native memory, thread count, request bursts, cache, I/O, and worker count.
6. **Distinguish cgroup OOM from host OOM:** inspect `OOMKilled`, event counters, and Engine/kernel logs if authorized.
7. **Check parent cgroups and host capacity:** nested limits and contention can reduce effective capacity.
8. **Adjust configuration carefully:** raise/lower limits or tune the application using staging/canary, then re-measure.
9. **Update Compose/orchestrator source:** prevent drift between `docker update` commands and deployment manifests.
10. **Document why the limit was chosen:** target latency, peak memory, SLOs, headroom, alert thresholds, and rollback plan.

### 13.3. Low-Risk Observation Commands

~~~bash
docker context show
docker info --format 'cpus={{.NCPU}} memory={{.MemTotal}}'
docker ps -a
docker stats --no-stream
docker inspect CONTAINER_NAME \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}} oom={{.State.OOMKilled}}'
~~~

Replace `CONTAINER_NAME` with the actual name. With `docker stats` across multiple containers, avoid inferring peak usage from a single snapshot; collect metrics over time.

If the machine uses cgroup v2, operators can also inspect `memory.events` and `cpu.stat` for the exact cgroup; do not read parent cgroup stats and attribute them to a single child container.

## 14. Operational Safety, Security, and Limitations of Cgroups

Cgroups help contain the blast radius of a resource-hungry workload, but **they are not a complete security boundary**.

- **Do not leave untrusted workloads unlimited by default** if the environment requires protection against resource exhaustion; evaluate CPU, memory, PIDs, and I/O against real demand.
- **Leave headroom for the host:** the Docker daemon, kernel, logging, filesystem cache, and monitoring services all need CPU/RAM. Overcommitting total demand can cause host pressure.
- **Do not treat resource limits as guaranteed QoS:** a quota caps maximum CPU time, but does not guarantee performance if the host has contention or I/O/network bottlenecks.
- **Do not set memory limits too tight around the heap:** include native allocations, buffers, thread stacks, cache, and request sizes.
- **Monitor memory OOMs/throttling** rather than just strengthening restart policies; restart loops can mask misconfiguration and cause outages.
- **Control Docker API access:** permissions to change limits, create containers, mount filesystems, or enable privileged mode can compromise the host; do not grant overly broad access just to test cgroups.
- **Do not edit production cgroup files manually** if the system is managed by Docker/Compose/an orchestrator; use APIs/deployment configs to avoid conflicts/drift.
- **Maintain supply-chain security:** images from Dockerfiles/BuildKit must be verified, dependencies managed, and registries trusted; resource limits do not detect malware or vulnerabilities in an image.
- **Standardize monitoring across v1 and v2:** monitoring agents must read the right files and cgroup semantics; do not combine metrics on one dashboard without labeling the cgroup version.
- **Do not run destructive stress/OOM tests on shared hosts:** default labs only run `sleep` and small allocations to inspect configuration.

In Docker Compose deployments, CPU/RAM/PIDs limits are an important operational layer, alongside healthchecks, graceful shutdown, volume backups, firewalls, auth/TLS, vulnerability scanning, and rollbacks. **No single cgroup flag turns a container into an isolated virtual machine for either resources or security.**

## 15. Capstone Exercise and Self-Assessment

**Scenario:** A team has a Docker Engine reporting 8 CPUs and 16 GiB of RAM. They deploy three API containers via Compose, each configured with `cpus: 2` and `mem_limit: 6g`. The team lead concludes: "Docker has created 6 dedicated CPUs and 18 GiB of RAM for the three containers." One API starts slowing down under heavy requests even though host CPU is only moderate, while another service OOMs at a moment when the host still appears to have free RAM. You need to re-evaluate their resource model and propose verification steps.

### 15.1. Practice Steps

| Step | Evidence to Collect | Question to Explain |
|---|---|---|
| 1 | Draw host capacity → kernel → cgroup → processes | What does a cgroup change, and what does it **not** change about hardware? |
| 2 | Create `cgroup-demo` with `--cpus=0.5 --memory=128m --pids-limit=64` | Does setting a limit mean the container already uses that much CPU/RAM? |
| 3 | Read `docker inspect` and `docker stats` | How does configuration differ from current usage? |
| 4 | On cgroup v2, read `cpu.max`, `memory.max`, `pids.max` | Convert quota/period and memory bytes into human-readable units |
| 5 | Check `/proc/meminfo` or `nproc` inside the container | Why can the observed numbers differ from the limits? |
| 6 | Compare `--cpus`, `--cpu-shares`, and `--cpuset-cpus` | How do CPU time ceilings, contention priority, and CPU affinity differ? |
| 7 | Read memory usage, `OOMKilled`/events, and logs during a real error | Why is exit 137 insufficient to conclude OOM? |
| 8 | Create a Compose service with a limit and a reservation | Does a reservation "pre-reserve" physical RAM? |
| 9 | Propose metrics/alerts for CPU throttling and memory pressure | Why can watching only host CPU% miss quota throttling? |
| 10 | Choose limits for a real app based on peak/SLO/headroom | Why does summing memory limits above host RAM not create extra memory? |

### 15.2. Quick Self-Check Questions

- **Does `--cpus=1` reduce a 16-CPU host down to 1 CPU?** No; it limits the cgroup/container's CPU time, without changing the host's physical CPU count.
- **Does `--memory=512m` pre-allocate 512 MiB of RAM for the container upon creation?** No; it is a hard limit, and actual usage depends on the processes.
- **Can two containers have combined memory limits exceeding host RAM?** Yes, you can declare them that way, but the host gains no extra RAM; contention, reclaim/swap, and OOM can still occur.
- **Are CPU weight and CPU quota the same thing?** No. Weight expresses relative priority under contention; quota limits total CPU time.
- **Does `--cpuset-cpus` create dedicated CPUs?** No, it selects which CPUs tasks are permitted to run on; other processes can still use those CPUs.
- **If a container shows `/proc/meminfo` larger than its limit, does that mean Docker ignored the memory limit?** No. Procfs may reflect the host/VM; check cgroups/inspect to verify the limit.
- **Do cgroup v1 and v2 share the same control file paths?** No. You must determine the version and hierarchy.
- **Does exit 137 definitely mean OOM?** No. Check `OOMKilled`, events, and what sent `SIGKILL`.
- **Does the PIDs limit count threads as well?** The Linux PIDs controller manages tasks; many threads can also consume the limit.
- **Are memory limits and disk capacity the same thing?** No. Disk capacity/quotas are a separate storage concern.
- **Does setting `mem_reservation: 64m` guarantee the host sets aside 64 MiB for the container?** No; it is a soft/reservation policy, not a locked physical RAM region.
- **In Docker Compose, is changing `mem_limit` and restarting the old container enough?** Do not assume so. Apply the deployment configuration and verify the actual `HostConfig`/cgroup.

**Takeaway:** **Cgroups are a Linux kernel mechanism for controlling and accounting the resource consumption of process groups; they do not increase, decrease, or physically partition CPU/RAM into dedicated hardware per container.** By separating Docker Engine host capacity, cgroup limits, and usage over time, you can configure Docker/Compose resource limits accurately, understand CPU throttling and OOM, monitor workloads, and protect systems from resource exhaustion without mistaking limits for real hardware capacity.
