# Hard Memory Limits, Soft Limits, and Application Memory Regions

In the chapter **Resource Limits and Reading cgroups Behavior**, this lesson explains how Linux controls container memory using cgroups, how to distinguish hard memory limits from soft thresholds, and how application memory regions are accounted toward the budget. Operators need to understand both container-level limits and internal process demands to avoid OOM, performance degradation, or setting thresholds so low that the application faces constant memory reclaim pressure.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Memory limits are part of resource management: cgroups enforce a budget on the container's process group, while runtimes and applications must be configured to operate safely within that budget.

## Learning Objectives

After this lesson, learners can:

- Explain the role of the cgroups memory controller.
- Distinguish hard limits, soft limits, memory reservations, and memory pressure.
- Understand key differences between cgroups v1 and cgroups v2.
- Identify heap, stack, native memory, direct buffers, memory-mapped files, and page cache.
- Explain why process/container memory exceeds application heap.
- Configure memory and swap limits for containers with Docker.
- Declare limits and reservations in Docker Compose.
- Observe usage, thresholds, and OOM events from Docker and the cgroup filesystem.
- Analyze OOM causes and adjust budgets based on real load.
- Design load tests and alerts to detect memory pressure before a container is killed.

## 1. Why Do Containers Need Memory Limits?

Containers share the Linux kernel with the host. If a process grows its memory unchecked, it can consume most of physical RAM and affect other workloads. Cgroups allow the kernel to group processes and enforce resource policies for that group, including memory limits.

Example of a host running multiple components:

~~~text
Linux host: 16 GiB RAM
    |
    +-- container api       memory budget 2 GiB
    +-- container worker    memory budget 4 GiB
    +-- container database  memory budget 6 GiB
    +-- OS/daemons          remaining capacity
~~~

The numbers above only illustrate budget allocation. You should not sum container limits to equal all host RAM without leaving headroom for the kernel, daemons, page cache, and administrative processes. If all containers reach their limits simultaneously, the host can still suffer overall memory pressure.

Memory limits help:

- Prevent a single workload from exhausting host RAM.
- Create predictable budgets for each service.
- Reduce blast radius when an application leaks memory.
- Support capacity planning and autoscaling.
- Detect early when an application exceeds its design demand.

Limits do not automatically make an application use less memory. If configured below actual demand, the application may face heavy reclaim, slowdowns, allocation failures, or termination by the kernel due to OOM.

## 2. Where Does the Cgroups Memory Controller Operate?

Cgroups (control groups) are a Linux kernel mechanism for organizing processes into groups and controlling resources such as CPU, memory, and I/O. The container runtime creates or uses a cgroup for the container and writes resource configurations into that cgroup.

A simplified model:

~~~text
Host cgroup hierarchy
    |
    +-- system.slice
    |
    +-- docker / container runtime
          |
          +-- container A cgroup
          |      +-- memory accounting
          |      +-- memory limit
          |      +-- OOM events
          |
          +-- container B cgroup
                 +-- memory accounting
                 +-- memory limit
                 +-- OOM events
~~~

The memory controller tracks memory charged to the cgroup and enforces limits. Depending on kernel version and cgroup mode, metrics can include anonymous memory, file-backed memory, page cache, shared memory, and certain kernel memory types accounted under the controller's policy.

A container does not have dedicated physical RAM. The kernel manages shared host memory while accounting and enforcing limits per cgroup. A container may see the host's total RAM in some tools if the environment does not provide appropriate limit visibility; therefore, check cgroup limits instead of trusting the output of the free command inside the container alone.

## 3. Hard Limit

A hard limit is the maximum threshold a cgroup is allowed to use under the memory controller. In cgroups v2, the key file is memory.max. When the cgroup hits the threshold, the kernel attempts to reclaim reclaimable memory. If enough memory cannot be freed to satisfy an allocation request, an OOM condition can occur and processes in the cgroup may be killed.

Docker provides the --memory option, commonly referred to as the memory limit:

~~~bash
docker run -d \
  --name api \
  --memory 512m \
  nginx:alpine
~~~

This command sets a 512 MiB memory limit on the container. If the workload needs more, the kernel may reclaim cache or trigger OOM handling depending on system state and swap configuration.

A hard limit set too low can cause:

- The container to be OOMKilled.
- Child processes to be terminated while the main container still shows a running state.
- Request failures due to failed memory allocations.
- More frequent garbage collection and increased latency.
- Databases or runtimes to crash if they cannot handle memory pressure.

A hard limit is a guardrail protecting the host, not a utilization target. If an application frequently hits the threshold, review heap, concurrency, caches, batch sizes, memory leaks, and workload sizing.

## 4. Soft Limits, Reservations, and Memory Pressure

The term "soft limit" is often used to describe a desired memory level or priority threshold below the hard limit. Exact implementation differs across cgroups v1, cgroups v2, and runtimes.

Docker provides the option:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-reservation 700m \
  nginx:alpine
~~~

In the Docker CLI, --memory-reservation sets a memory reservation (soft threshold). This is not a hard limit like --memory. Reservation is used when the host experiences memory pressure so the kernel/runtime can prioritize reclaiming from containers exceeding their reservation. It does not guarantee the container is always allocated that amount of RAM and does not prevent the container from growing up to its hard limit when resources are available.

Key distinctions:

- **Reservation/soft limit:** desired level or priority threshold under memory contention.
- **Hard limit:** maximum amount the cgroup is permitted to use.
- **Memory pressure:** a condition where the system must reclaim memory pages or struggles to satisfy allocation requests.
- **OOM:** a situation where memory requests cannot be satisfied and the kernel must select a process to terminate per OOM policy.

Reservation should be less than or equal to the hard limit. Setting reservation too close to the hard limit can reduce flexibility when the host needs to redistribute RAM to other workloads. Setting reservation too low can also cause the container to undergo reclaim earlier than the application can tolerate.

### Cgroups v1 and v2 Represent Soft Limits Differently

In cgroups v1, the memory controller has files such as:

- memory.limit_in_bytes: hard memory limit.
- memory.soft_limit_in_bytes: soft threshold.
- memory.usage_in_bytes: accounted usage.
- memory.failcnt: number of times limits caused allocation failures as recorded by the controller.
- memory.stat: statistics by memory type.

The v1 soft limit has relative reclaim-priority semantics; it is neither a guaranteed reservation nor an immediate kill threshold.

In cgroups v2, the primary model uses:

- memory.max: hard limit.
- memory.high: pressure/reclaim threshold; exceeding this causes processes to be throttled or undergo heavier reclaim.
- memory.current: current usage.
- memory.events: counters for memory pressure/OOM events.
- memory.stat: detailed breakdown.

memory.high is not identical to v1's memory.soft_limit_in_bytes. It is a pressure-throttling threshold: when exceeded, the kernel attempts to reclaim and slow down the workload to keep usage under control. memory.max remains the hard limit.

Docker CLI and runtimes may map API options to different cgroup files depending on kernel, cgroup version, and Docker version. When precise diagnosis is needed, read the container's actual cgroup files rather than inferring from option names.

## 5. Cgroups v2: memory.high, memory.max, and Events

On systems using cgroups v2, memory controller files are typically in the container's cgroup directory.

| File | Role |
|---|---|
| memory.current | Memory currently charged to the cgroup and descendants per file scope |
| memory.max | Hard limit; the value max indicates no limit is set at this level |
| memory.high | Pressure threshold; exceeding it triggers kernel reclaim/throttling |
| memory.low | Relative protection for cgroup memory during reclaim |
| memory.min | Stronger protection that can reduce memory reclaimable from the cgroup |
| memory.events | Event counters such as high, max, oom, and oom_kill |
| memory.stat | Memory breakdown by type |
| memory.swap.current | Swap currently charged to the cgroup |
| memory.swap.max | Cgroup's own swap limit |

Not every file is present or writable in every environment. Access permissions depend on the host, cgroup namespace, root privileges, and runtime configuration.

Example of reading metrics from the cgroup to which a container process belongs on a Linux host:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' api)
cat /proc/"$PID"/cgroup
~~~

On cgroups v2, the cgroup line typically looks like 0::/some/path. You can find the corresponding cgroup directory under /sys/fs/cgroup, though the exact path depends on cgroup namespaces and how the runtime organizes the hierarchy.

If inside a container, you can inspect cgroup mounts:

~~~bash
mount | grep cgroup
cat /proc/self/cgroup
~~~

Avoid writing directly to cgroup files of runtime-managed containers without a clear operational procedure. Prefer configuring via Docker/Compose/orchestrator so desired state is managed consistently.

## 6. Application Memory Regions

An application does not use only heap. A process has multiple memory regions and different allocation types. Total memory charged to a container can be significantly larger than the heap developers observe inside the runtime.

Common regions:

~~~text
Process memory
    |
    +-- Code / executable mappings
    +-- Heap
    |     +-- objects, dynamic allocations
    |
    +-- Thread stacks
    |     +-- per-thread stack
    |
    +-- Native allocations
    |     +-- C/C++ libraries, runtime, allocator
    |
    +-- Direct buffers / off-heap
    |
    +-- Memory-mapped files
    |
    +-- Shared memory
    |
    +-- File-backed pages / page cache
~~~

### Heap

Heap is the dynamic allocation area for objects or data structures in many runtimes. For instance, the Java heap holds objects managed by the garbage collector. In C/C++ applications, heap is typically used through malloc/new or the corresponding allocator.

Heap can grow with concurrent requests, cache sizes, batches, and long-lived objects. Limiting heap does not mean limiting total process memory.

### Stack

Each thread typically has its own stack for call frames, local variables, and execution state. A large number of threads or a large stack size expands address space and can increase resident memory. In Java, thread stacks are commonly configured via runtime options such as -Xss.

### Native Memory and Off-Heap

Native memory comes from the runtime, system libraries, allocators, JNI, compression, TLS, networking, or off-heap data structures. Java can use direct byte buffers, metaspace, code cache, and native libraries. These components do not necessarily appear in garbage collector heap metrics, yet they still consume the container's budget.

### Memory-Mapped Files

Applications can map files into address space via mmap or equivalent mechanisms. Accessed pages can become resident and be charged in memory accounting according to page type. Database engines and runtimes often use mmap to read files or manage data.

### Shared Memory and tmpfs

Shared memory allows multiple processes to access a shared region of data. Docker typically provides /dev/shm inside containers; its default size and limits can affect applications using shared memory. tmpfs also consumes RAM and is charged to the relevant memory budget; tmpfs data is not "free" just because it lives in a virtual filesystem.

### Page Cache and File-Backed Memory

The kernel uses page cache to store file pages read or written to improve I/O performance. File-backed pages can be reclaimed under certain conditions, yet they can still be counted in cgroup memory accounting. Thus, a workload reading many files can use substantial memory even when heap does not grow.

## 7. RSS, Virtual Memory, and Memory Usage Are Not One Concept

When observing memory, understand which metric you are viewing:

- **Virtual memory / VSZ:** virtual address space mapped or reserved by a process; does not equal actual physical RAM in use.
- **RSS (resident set size):** pages currently resident in RAM for a process, though summing shared pages across processes can double-count totals.
- **PSS (proportional set size):** proportionally divides shared pages across the processes using them, making it more useful when analyzing shared memory.
- **Heap used:** portion of heap currently used according to the runtime's heap manager; excludes native regions or caches.
- **Cgroup memory usage:** kernel metric accounted to the process group under the memory controller; can include multiple page types and related memory beyond heap.
- **Swap usage:** memory pushed to swap according to policy and configuration.

Do not compare heap used directly with cgroup memory.current as if they must match. Both metrics measure different scopes.

For example, a Java heap using 300 MiB while the container uses 620 MiB can be normal due to metaspace, code cache, thread stacks, direct buffers, native allocations, and page cache. Conversely, a fast-growing heap while RSS/cgroup memory stays steady can relate to garbage collection, committed heap not yet resident, or how the runtime reports metrics.

## 8. Memory Budget for a Java Application

For Java, heap is usually the largest component but not the entire container memory. A sample budget model:

~~~text
Container memory limit: 1 GiB
    |
    +-- Java heap                 600 MiB
    +-- Metaspace                  80 MiB
    +-- Code cache                 40 MiB
    +-- Thread stacks             100 MiB
    +-- Direct / native buffers    80 MiB
    +-- JVM / native overhead      50 MiB
    +-- Page cache / other         50 MiB
                               ----------
                                 1000 MiB
~~~

These numbers are illustrative only, not a universal recommendation. Measure the actual application, peak load, and runtime overhead.

Example Java configuration:

~~~bash
java \
  -XX:MaxRAMPercentage=60 \
  -XX:InitialRAMPercentage=30 \
  -XX:MaxDirectMemorySize=96m \
  -Xss512k \
  -jar app.jar
~~~

General meaning:

- MaxRAMPercentage controls the maximum percentage of RAM the runtime uses to compute max heap in container-aware environments.
- InitialRAMPercentage influences initial heap.
- MaxDirectMemorySize limits direct memory under the JVM mechanism.
- Xss sets the stack size per thread.

Do not set MaxRAMPercentage too high because heap will consume most of the cgroup budget and leave too little room for metaspace, thread stacks, direct buffers, JNI, and native libraries. Verify that the JDK version is container-aware and reads the cgroup limit properly. Older JDK versions or special configurations may compute heap from host memory rather than container limits.

You can use Native Memory Tracking when investigating JVM native memory, though NMT adds overhead and must be enabled at startup. Commands like jcmd VM.native_memory summary and JVM metrics tools aid analysis, but do not replace cgroup metrics.

## 9. Budget Examples for Other Applications

### Node.js

Node.js has V8 heap, external memory, ArrayBuffer/Buffer, native addons, thread pools, and system library memory. Depending on version, V8 may detect container limits automatically or require explicit heap configuration.

The --max-old-space-size option limits part of the V8 heap, not total container memory. Setting max heap close to the cgroup hard limit still leaves the process vulnerable to OOM due to Buffers, native addons, stacks, and page cache.

### Python

A Python process uses interpreter and allocator heap, native extensions such as NumPy can allocate outside Python heap, plus thread stacks, mmap, and page cache. A worker process can grow memory with worker/process count and duplicated data.

When using multiprocessing, distinguish copy-on-write from actual physical copies. Shared pages may be accounted differently in RSS/PSS versus cgroup accounting. Do not mechanically sum RSS across all workers to deduce actual container usage.

### Databases

Databases have buffer pools, shared memory, connection states, sort/hash memory, caches, and page cache. Configuring internal caches too large can stack with other memory overhead and exceed the container limit. Databases should be configured against total cgroup budget and concurrency, not solely against host RAM.

## 10. Configuring Memory Hard Limits and Reservations with Docker

Example setting a 1 GiB hard limit and 700 MiB reservation:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-reservation 700m \
  --memory-swap 2g \
  nginx:alpine
~~~

Meaning:

- --memory 1g: hard RAM limit for the container.
- --memory-reservation 700m: soft threshold/reservation, effective when the host is under pressure.
- --memory-swap 2g: combined memory + swap the container is allowed to use per Docker CLI semantics, not 2 GiB of swap alone.

If --memory-swap equals --memory, the container is not allowed swap under Docker's configuration. If omitted, the default depends on host swap and daemon configuration; on Linux, Docker may allow combined memory+swap higher than the memory limit. Check documentation for your exact version and host swap status.

Example disallowing swap:

~~~bash
docker run -d \
  --name api-no-swap \
  --memory 512m \
  --memory-swap 512m \
  nginx:alpine
~~~

Not every host has swap or allows containers to use swap. Some managed platforms and Docker Desktop behave differently from direct Linux Engine hosts.

### Checking Configuration After Container Creation

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' api
docker inspect --format '{{.HostConfig.MemoryReservation}}' api
docker inspect --format '{{.HostConfig.MemorySwap}}' api
~~~

Inspect values are typically expressed in bytes. The output shows what the daemon received, but to understand kernel behavior, cross-check cgroup files and runtime metrics.

## 11. Declaring Memory Limits in Docker Compose

Compose can declare limits at the service level. Example using Compose-compatible fields:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 1g
    mem_reservation: 700m
~~~

Another way to declare resources using the deploy structure:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 700M
~~~

Enforcement of deploy fields depends on the Docker Compose version and deployment environment. With modern standalone Compose, many deploy fields are supported, though you should verify with config and inspect the container after starting.

Do not declare both mem_limit and deploy.resources.limits.memory with conflicting values. Depending on the version, Compose may reject the config or produce unexpected results.

Check the parsed Compose configuration:

~~~bash
docker compose config
~~~

Then create the container and confirm at runtime:

~~~bash
docker compose up -d
docker compose ps
docker inspect <container-name>
~~~

The Compose file describes desired state; inspect reflects the configuration received by the Docker daemon. Always verify both when deploying critical resources.

## 12. Observing Usage with docker stats

Quick command:

~~~bash
docker stats
~~~

Or target a container:

~~~bash
docker stats api
~~~

Common columns:

- **MEM USAGE / LIMIT:** memory currently in use compared to the limit.
- **MEM %:** usage percentage relative to the limit.
- **CPU %:** CPU utilization.
- **NET I/O:** network traffic.
- **BLOCK I/O:** block I/O traffic.
- **PIDS:** process count.

docker stats is convenient for quick observation but does not explain heap, page cache, or memory types in detail. Displayed numbers may be adjusted depending on cgroup version and how Docker aggregates cache.

Use non-streaming mode to take a single sample:

~~~bash
docker stats --no-stream api
~~~

If MEM USAGE rises steadily over time, analyze whether it is reclaimable cache, growing heap, a native memory leak, or increasing workload. A single snapshot is insufficient to conclude a memory leak.

## 13. Reading Cgroup Memory Files on Linux

On cgroups v2, after finding the cgroup path from the PID:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' api)
cat /proc/"$PID"/cgroup
~~~

Locate the corresponding cgroup directory under /sys/fs/cgroup, then read:

~~~bash
cat /sys/fs/cgroup/<container-cgroup>/memory.current
cat /sys/fs/cgroup/<container-cgroup>/memory.max
cat /sys/fs/cgroup/<container-cgroup>/memory.high
cat /sys/fs/cgroup/<container-cgroup>/memory.events
cat /sys/fs/cgroup/<container-cgroup>/memory.stat
~~~

The path above is only a placeholder. Actual cgroup paths depend on systemd, Docker driver, cgroup namespace, and hierarchy structure. If the container resides in a child cgroup, metrics in parent directories may include descendants.

You can check the host's cgroup mode:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Output of cgroup2fs generally indicates cgroups v2. On cgroups v1, the memory controller has its own mount and different file names.

If inside a container, you can inspect cgroup mounts:

~~~bash
mount | grep cgroup
cat /proc/self/cgroup
~~~

Avoid writing directly to cgroup files of runtime-managed containers without a clear operational procedure. Prefer configuring via Docker/Compose/orchestrator so desired state is managed consistently.

## 14. Understanding memory.stat: Anonymous, File, and Cache

memory.stat provides a breakdown of memory by category. On cgroups v2, common fields include:

- anon: anonymous memory, typically covering heap, stacks, and allocations not backed directly by files.
- file: file-backed memory, covering page cache and certain file mappings.
- kernel: kernel memory charged to the cgroup.
- kernel_stack: task kernel stacks.
- pagetables: page table memory.
- sock: socket memory accounted by the controller.
- shmem: shared memory and tmpfs.
- file_mapped: file-backed pages mapped into address space.
- inactive_file, active_file, inactive_anon, active_anon: page groups categorized by reclaim state.

Field names and accounting details depend on the kernel. You cannot simply add all memory types to match memory.current because of subcategories, overlapping regions, or other metadata.

If file cache is large, the kernel can reclaim part of it when needed. If anonymous memory rises continuously, examine heap, native allocations, stacks, and process count. If shmem rises, inspect tmpfs, /dev/shm, and applications using shared memory.

## 15. OOM Killer and OOMKilled Status

When a cgroup exceeds its hard limit and cannot reclaim enough memory, the kernel can trigger OOM handling. The kernel selects a process to terminate according to OOM policy, considering OOM score and cgroup constraints.

In Docker, a container may show the OOMKilled state:

~~~bash
docker inspect --format '{{.State.OOMKilled}}' api
docker inspect --format '{{.State.ExitCode}}' api
docker inspect --format '{{.State.Status}}' api
~~~

Exit code 137 commonly indicates a process received SIGKILL, yet it is not sole proof of OOM. A process could also be killed by an operator or monitoring system. Combine OOMKilled, memory.events, kernel logs, and incident timing to determine root cause.

Inspect kernel logs on a Linux host:

~~~bash
sudo journalctl -k --since "15 minutes ago"
~~~

Or:

~~~bash
dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
~~~

Access to kernel logs may be restricted. Docker Desktop and managed environments may not directly expose kernel logs of the Linux VM.

Do not disable the OOM killer as a default workaround. If a container is exempt from OOM kill or the host runs out of RAM, the entire host can become unstable. It is better to set proper budgets, reduce peak memory, limit concurrency, or add appropriate capacity.

## 16. Swap and Performance Impact

Swap is secondary storage used by the kernel to move certain memory pages out of RAM. Swap can help a system survive brief memory spikes, yet swap access is many times slower than RAM and can sharply increase latency.

Common Docker options:

- --memory: cgroup RAM limit.
- --memory-swap: combined RAM + swap the container is allowed to use.
- --memory-swappiness: kernel tendency to swap anonymous pages, if supported by the host.

Swap does not replace proper sizing. Latency-sensitive workloads such as databases or real-time APIs can degrade severely under heavy swapping. Conversely, batch workloads may tolerate swap as a buffer if policy and storage are suitable.

Check host swap:

~~~bash
free -h
swapon --show
~~~

Do not assume a container can use swap just because the host has swap. Verify cgroup configuration, Docker daemon settings, and platform policies.

## 17. Procedure for Setting a Memory Budget

A repeatable approach:

1. Measure baseline when the application starts idle.
2. Measure memory usage under normal load.
3. Generate peak load representative of real traffic or batch runs.
4. Record heap, RSS/PSS, cgroup current, file cache, and native memory.
5. Identify peak and growth rate over time.
6. Reserve headroom for threads, request bursts, caches, runtime, and deploy operations.
7. Set the hard limit high enough for valid workloads to operate while still protecting the host.
8. Set reservation/high thresholds according to policy and reclaim tolerance.
9. Test OOM behavior, readiness/liveness, and recovery capability.
10. Track trends after release.

Do not pick a limit by taking average usage plus an arbitrary percentage. Account for peaks, variance, replica count, scaling behavior, and actual node RAM.

### API Budget Example

Suppose an API has a peak cgroup memory of 620 MiB under target load. Measured components:

| Component | Observed Peak |
|---|---:|
| Heap | 300 MiB |
| Native/direct | 90 MiB |
| Thread stacks | 70 MiB |
| File cache and other | 160 MiB |
| Total cgroup | 620 MiB |

A 768 MiB setting can be a starting point for testing, with a lower reservation depending on policy. This is only an example: test peak, bursts, and multiple GC cycles; if headroom is insufficient, increase the limit or reduce footprint.

## 18. Signals to Monitor

Collect metrics over time instead of inspecting only after a container dies:

- Cgroup memory current and memory limit.
- Ratio of memory current / hard limit.
- Memory high/max/oom/oom_kill events.
- Swap current and swap limit.
- Process RSS/PSS and process/thread count.
- Runtime heap used, committed, max, and GC pauses.
- Native/off-heap/direct buffer usage if exposed by the runtime.
- Restart count and OOMKilled status.
- Application latency, throughput, and error rate.

Starting alert thresholds might be:

- Warning when memory usage stays above 75–85% of the hard limit.
- Critical when exceeding 90% or memory.events shows rapidly rising max/high counters.
- Immediate alert when oom_kill increases or a container is OOMKilled.

These ratios are starting points only. Cache-heavy applications may intentionally use nearly their full budget; other workloads need larger headroom. Correlate memory pressure with latency, GC, and application errors.

## 19. Common Configuration Mistakes

### Heap Consumes Nearly the Entire Hard Limit

The runtime still needs native memory, stacks, code cache, metaspace, and buffers. Lower max heap or raise the container limit after measuring.

### Reading Host RAM and Assuming the Container Has the Same Budget

free inside a container may display total host RAM or runtime-adjusted information. Read the cgroup limit to determine the actual hard cap.

### Treating Reservation as a Hard Limit

Memory reservation is not an upper ceiling. Use --memory to set the hard limit; reservation manages pressure according to runtime/kernel semantics.

### Monitoring Only Heap

Heap does not cover all process/container memory. Monitor cgroups, RSS/PSS, and native memory together.

### Increasing memory-swap to Fix a Memory Leak

Swap may delay OOM but will not fix a leak. Track trends and find allocations that are not freed.

### Disabling the OOM Killer

This can shift risk from the container to the entire host. Keep the protection mechanism and fix the cause of budget overruns.

### Setting the Hard Limit Equal to Average Usage

Load spikes, thread bursts, cache warm-up, and rolling updates can exceed the average. Use representative load and measured headroom.

### Summing RSS Across Multiple Processes While Ignoring Shared Pages

Shared pages can be counted multiple times in per-process RSS. Use PSS or cgroup accounting to evaluate total budget.

## 20. Lab: Observing Memory Limit and OOM

The following lab runs a test container with a small hard limit. Perform this only in a lab environment; do not run workloads that intentionally consume memory on production hosts.

Create the container:

~~~bash
docker run -d \
  --name memory-lab \
  --memory 128m \
  --memory-swap 128m \
  alpine:3.20 \
  sh -c 'sleep 3600'
~~~

Check limits and usage:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' memory-lab
docker stats --no-stream memory-lab
~~~

You can run a test process that allocates memory inside the container if the image has suitable tools. For example, using stress-ng in a prepared lab image:

~~~bash
stress-ng --vm 1 --vm-bytes 180m --vm-keep --timeout 30s
~~~

The stress-ng command must run inside a container with the tool installed and a 128 MiB limit. Allocating beyond the limit can trigger OOM; results depend on the kernel, allocator, and memory accounting. Do not run this command on application containers serving traffic.

After the test, inspect:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.Status}}' memory-lab
docker stats --no-stream memory-lab
docker logs memory-lab
~~~

If the container was OOM killed, status may vary depending on the main process and how the stress command ran. Clean up the lab after collecting data:

~~~bash
docker rm -f memory-lab
~~~

The lab's goal is observing limits and events, not forcing OOM at all costs. You can start with smaller allocations, increase gradually, and watch memory current to avoid unnecessary pressure on the host.

## 21. Pre-Release Checklist for Containers with Memory Limits

- [ ] Identified host memory controller and cgroup version.
- [ ] Set hard limits suited to node RAM and replica count.
- [ ] Set reservation/high thresholds according to policy and reclaim tolerance.
- [ ] Verified memory-swap semantics and host swap status.
- [ ] Measured heap, stack, native, direct buffers, mmap, and page cache.
- [ ] Verified whether the runtime detects the container limit properly.
- [ ] Ran load tests at normal and peak levels.
- [ ] Checked OOMKilled, exit codes, memory.events, and kernel logs.
- [ ] Configured alerts before reaching the hard limit.
- [ ] Have rollback or scaling procedures when memory pressure rises.
- [ ] Checked rolling updates so new replicas do not push the host over budget.
- [ ] Recorded configurations and measurement results for comparison across releases.

## Common Misconceptions

### Hard Limit Is RAM Pre-Allocated to the Container

A hard limit is only the maximum a cgroup may use, not dedicated RAM. The host still allocates RAM dynamically across workloads.

### Soft Limit Guarantees the Container Always Has Enough RAM

Reservations or soft thresholds are not allocation guarantees. When host RAM is scarce, the kernel can still reclaim or the workload can be impacted.

### Heap Is the Entire Memory of the Application

Applications also have stacks, native allocations, direct buffers, mapped files, shared memory, and page cache. Cgroup accounting has a broader scope than heap.

### Summing Per-Process RSS Always Equals memory.current

Shared pages, caches, and cgroup accounting cause the two measurements to differ. Use the right metric for the right question.

### memory.high and memory.max Are the Same

In cgroups v2, memory.high is a throttling/reclaim threshold; memory.max is the hard limit. Exceeding high does not mean immediate OOM kill.

### A Container Exiting with 137 Is Definitely OOM

137 typically corresponds to SIGKILL, which can come from other sources. Cross-check OOMKilled, cgroup events, and kernel logs.

### Swap Solves Memory Leaks

Swap only provides secondary storage and can slow down the system. Find the root cause of abnormal memory growth.

### docker stats Is Enough to Diagnose Every Memory Issue

docker stats is useful for quick observation but does not break down heap, native memory, and page cache. Combine cgroup files, runtime metrics, and process tools.

## Self-Check

1. How does the cgroups memory controller help isolate and control container memory?
2. How does a hard limit differ from a reservation/soft limit?
3. In cgroups v2, what do memory.high and memory.max mean?
4. Why is the soft limit of cgroups v1 not completely identical to memory.high in v2?
5. Which memory regions make up a process's footprint?
6. How do RSS, PSS, VSZ, heap used, and cgroup memory.current differ?
7. Why should Java max heap not be set equal to the entire container memory limit?
8. Does Docker's --memory-swap represent total memory+swap or swap alone?
9. How can memory.events help identify OOM and memory pressure?
10. Why is exit code 137 insufficient to conclude a container suffered OOM?
11. How do you configure hard limits and reservations for a service in Compose?
12. Propose how to set a memory budget for a Java API with heap, direct buffers, thread stacks, and page cache; list the metrics to monitor.

By properly distinguishing hard limits, soft thresholds, and application memory regions, learners can set container budgets from actual measurements, detect memory pressure early, and reduce the risk of one workload impacting the entire host.
