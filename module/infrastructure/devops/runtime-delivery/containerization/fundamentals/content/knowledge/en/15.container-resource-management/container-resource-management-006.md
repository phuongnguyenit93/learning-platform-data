# Interaction Between Memory Limits, Swap, and Host Configuration

In the chapter **Resource Limits and Reading cgroups Behavior**, this lesson explains how container memory limits interact with swap and host configuration. The focus is on distinguishing memory limits from swap limits, understanding `--memory` and `--memory-swap`, reading cgroup metrics, and identifying why the same container configuration can produce different outcomes on two hosts.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Memory limits and swap must be configured alongside actual host capacity to protect processes, avoid exhausting machine-wide memory, and maintain predictable performance.

## 1. RAM and Swap Solve Two Different Problems

RAM is physical memory used by the CPU and operating system to hold active data. Swap is secondary storage on a storage device that the kernel can use to move less active memory pages out of RAM when physical memory needs to be freed.

Swap gives the system additional virtual memory space, yet swap access speed is typically much slower than RAM. If an application continuously reads/writes pages that have been pushed to swap, the system can experience *swap thrashing*: the CPU spends heavy time waiting on I/O and paging memory, causing latency to spike sharply even though processes have not stopped.

| Concept | Role | Operational Characteristics |
|---|---|---|
| RAM | Holds actively used memory pages | Fast, finite physical capacity |
| Swap | Temporarily stores memory pages under RAM pressure | Slower than RAM; depends on host swap and kernel support |
| Container memory limit | Limits the memory a cgroup is allowed to use | Prevents one container from consuming too much memory within cgroup scope |
| Container swap limit | Limits the swap a container is allowed to use | Does not create extra physical swap; only caps what the container may use on the host |

A memory limit is not RAM exclusively reserved for the container. It is an upper bound on memory usage accounted to the container's cgroup. Likewise, a swap limit is not a dedicated swap disk granted to the container; multiple containers and host processes share the system's swap resources.

```mermaid
flowchart TD
    APP[Process inside container]
    CG[Memory cgroup]
    RAM[Host / VM RAM]
    SWAP[Host / VM Swap]
    LIMIT[Memory limit and swap limit]
    APP --> CG
    CG --> LIMIT
    LIMIT --> RAM
    LIMIT --> SWAP
```

## 2. Why Consider Both Container and Host?

Linux containers share the kernel with the host. Cgroups limit and track resource usage for process groups, yet hardware, physical RAM, swap devices, the kernel, and memory controller configurations still belong to the host environment.

For example, a container is configured to allow up to 512 MiB of RAM and 512 MiB of swap. This configuration cannot create 512 MiB of swap if the host has no swap or the kernel does not provide swap accounting for cgroups. If the host is running low on RAM and swap due to other workloads, the container cannot rely on an exclusive swap allocation either.

Host factors affecting the outcome:

- Physical RAM capacity and usage by other processes.
- Whether swap is enabled, remaining free space, and the device type backing swap.
- Whether the kernel has the memory controller and cgroup swap accounting enabled.
- Whether the host uses cgroup v1 or cgroup v2.
- Whether Docker Engine, container runtime, and cgroup driver support the requested options.
- When running Docker Desktop, the RAM and swap allocated to the Linux VM/WSL2 also create an outer boundary on containers.

Therefore, reading Docker configuration without checking the host and cgroup can lead to wrong conclusions about how much memory/swap a container can actually use.

## 3. Meaning of --memory

The `--memory` option sets a hard limit on a container's memory:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  example/orders-api:1.0
```

In this example, the container's memory cgroup has a 512 MiB limit. As usage approaches the limit, the kernel can reclaim page cache and other reclaimable pages. If enough memory cannot be reclaimed and usage exceeds the limit, the kernel can trigger OOM handling in the cgroup and terminate one or more processes.

The memory cgroup does not account only application heap. Depending on kernel and resource type, usage can include anonymous memory, page cache, and certain kernel memory charged to the cgroup. With cgroup v2, you can inspect the breakdown in `memory.stat`.

### 3.1. Hard Limit and Soft Reservation

Docker provides `--memory-reservation` to set a soft reservation level:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-reservation=384m \
  example/orders-api:1.0
```

`--memory=512m` is the hard limit. `--memory-reservation=384m` is a soft threshold the kernel can use as a signal under memory pressure; it does not guarantee the container always has 384 MiB reserved and does not replace the hard limit.

| Configuration | Meaning |
|---|---|
| `--memory=512m` | Container cannot exceed the 512 MiB hard memory limit |
| `--memory-reservation=384m` | Soft reservation level, effective under host memory pressure and dependent on kernel/runtime |
| No memory limit set | Container can contend for memory with other workloads until hitting a higher-level limit or host-wide pressure |

Reservation should be smaller than the hard limit. Do not configure reservation thinking the host has pre-dedicated that RAM solely to the container.

## 4. Special Meaning of --memory-swap

`--memory-swap` is an option that frequently causes confusion. Its value represents the **maximum combined memory and swap** a container can use, not swap capacity alone.

Example:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-swap=768m \
  example/orders-api:1.0
```

In this configuration:

- Maximum RAM/memory limit: 512 MiB.
- Maximum combined memory plus swap: 768 MiB.
- Maximum usable swap portion: 768 - 512 = 256 MiB.

Actual limits still depend on whether the host has swap and cgroup swap accounting support.

### 4.1. Common Cases

Suppose `--memory=512m`:

| `--memory-swap` | Total Memory + Swap | Max Configured Swap | Meaning |
|---|---:|---:|---|
| `512m` | 512 MiB | 0 MiB | Disallows swap for the container |
| `768m` | 768 MiB | 256 MiB | Allows up to 256 MiB additional swap |
| `1g` | 1 GiB | Approx. 512 MiB | Maximum combined memory and swap of 1 GiB |
| `-1` | Unlimited by container-level swap cgroup | Depends on available host swap | Container can use host swap per system capacity and policy |
| Omitted | Default decided by Docker/host | On hosts with swap accounting, default often allows swap up to the memory limit | Check actual configuration |

If `--memory-swap` equals `--memory`, the difference available for swap is 0. If `--memory` is not set, setting `--memory-swap` alone does not enforce a useful swap limit as users typically expect; Docker requires a memory limit to define the combined cap.

### 4.2. Example Disallowing Swap

```bash
docker run -d \
  --name latency-sensitive-api \
  --memory=512m \
  --memory-swap=512m \
  example/orders-api:1.0
```

The container has a 512 MiB hard memory limit and a combined memory+swap limit of 512 MiB, leaving no extra swap allowance. This suits latency-sensitive workloads, though it also causes OOM to trigger sooner when the application exceeds the RAM limit. Load-test and leave appropriate headroom.

### 4.3. Example Allowing Controlled Swap

```bash
docker run -d \
  --name batch-worker \
  --memory=512m \
  --memory-swap=1g \
  example/batch-worker:1.0
```

The container can use up to 512 MiB of memory and up to 1 GiB of combined memory+swap, meaning roughly 512 MiB of swap beyond the memory limit. Swap serves as a fallback under memory pressure; it should not be treated as RAM with equivalent performance.

## 5. Options Related to Swap and OOM

### 5.1. --memory-swappiness

`--memory-swappiness` accepts values from 0 to 100 in supported configurations, indicating the kernel's tendency to reclaim anonymous memory via swap at the cgroup level:

```bash
docker run -d \
  --memory=512m \
  --memory-swap=768m \
  --memory-swappiness=30 \
  example/batch-worker:1.0
```

Lower values make the kernel less inclined to swap anonymous pages; higher values increase swapping tendency. Defaults depend on host and kernel configuration. Do not confuse `swappiness` with swap capacity: it tunes reclaim behavior, not swap size.

Support for `--memory-swappiness` depends on cgroup version and kernel/runtime version. Cgroup v2 does not expose the same per-cgroup swappiness interface as some cgroup v1 systems; therefore, do not assume this parameter behaves identically across every host. Check `docker info`, cgroup files, and documentation for your Docker Engine version.

### 5.2. --oom-kill-disable

`--oom-kill-disable` controls disabling the OOM killer for a container in supported configurations:

```bash
docker run -d \
  --memory=512m \
  --oom-kill-disable \
  example/legacy-worker:1.0
```

Do not enable this option as a default fix when containers frequently run out of memory. If processes are not terminated in an OOM situation, the container may hang or subject the host to severe memory pressure. Docker recommends considering it only when a memory limit is already set and workload behavior is well understood; never disable OOM handling on containers without memory limits.

### 5.3. Exit Code 137 Is Insufficient to Conclude OOM

A process terminated by SIGKILL typically produces exit code 137 in a container. OOM killer may be the cause, yet `docker kill`, forced stop operations, or another tool can also send SIGKILL. Combine `docker inspect`, `docker events`, kernel logs, and cgroup `memory.events` to determine root cause.

## 6. Host Swap Must Exist and Be Supported by the Kernel

A container cannot use swap if the host has no available swap or the kernel/cgroup does not support the necessary limits and accounting.

On a Linux host, check swap:

```bash
free -h
swapon --show
cat /proc/swaps
```

`free -h` displays total, used, and free RAM/swap. `swapon --show` lists active swap devices or swap files. `/proc/swaps` provides the same list from the kernel.

If `swapon --show` outputs no swap lines, the host currently has no active swap device/file. In that case, setting `--memory-swap` larger than `--memory` does not create swap space for the container.

### 6.1. Checking Host Swappiness

On Linux:

```bash
sysctl vm.swappiness
cat /proc/sys/vm/swappiness
```

`vm.swappiness` is a host parameter tuning the kernel's tendency to use swap during reclaim. It is not a per-container swap limit. Changing this value affects memory behavior across the host and multiple workloads, so administrators must evaluate it system-wide.

Do not adjust `vm.swappiness` solely to fix one container without understanding its impact on other workloads. First check whether the container has an appropriate swap limit and whether the host has swap available.

### 6.2. Swap on Storage Devices

A swap file or swap partition resides on storage. If the device is slow or under heavy I/O load, swap activity can sharply spike latency. SSDs can back swap, but latency, free capacity, and host operational policies must be assessed.

Do not expand swap indefinitely to compensate for under-provisioned RAM. If a workload continuously uses swap, review memory footprint, container limits, replica counts, memory leaks, and host RAM capacity.

## 7. Memory Cgroup v1 and v2

Docker relies on the cgroups memory controller to enforce and measure memory usage. File names and representations differ between cgroup v1 and cgroup v2.

### 7.1. Cgroup v1

In cgroup v1, common memory controller files include:

| File | Meaning |
|---|---|
| `memory.limit_in_bytes` | Cgroup memory limit |
| `memory.usage_in_bytes` | Memory currently charged to the cgroup |
| `memory.memsw.limit_in_bytes` | Combined memory and swap limit if swap accounting is enabled |
| `memory.memsw.usage_in_bytes` | Combined memory and swap usage |
| `memory.failcnt` | Number of times the cgroup hit its memory limit |
| `memory.stat` | Detailed statistics by memory type |

On some older kernels, cgroup v1 swap accounting must be enabled via an appropriate kernel boot option, commonly documented as `swapaccount=1`. The option name and enabling method depend on the distribution and kernel. If the controller does not expose `memory.memsw.*` files, you cannot assume Docker can enforce swap limits as intended.

### 7.2. Cgroup v2

Cgroup v2 uses a unified hierarchy and common memory controller files:

| File | Meaning |
|---|---|
| `memory.max` | Hard limit for memory; `max` indicates no limit at that level |
| `memory.current` | Memory currently charged to the cgroup |
| `memory.high` | Threshold triggering heavier reclaim/throttling before hitting the hard limit |
| `memory.swap.max` | Cgroup's separate swap limit |
| `memory.swap.current` | Swap currently charged to the cgroup |
| `memory.events` | Event counters such as `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Breakdown of anonymous memory, file cache, and other stat groups |

In cgroup v2, `memory.max` and `memory.swap.max` are separate limits. The Docker CLI still presents `--memory-swap` using combined memory+swap semantics; Docker Engine translates that configuration into the appropriate cgroup limits.

### 7.3. Identifying Cgroup Version and Driver

On the host:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

On a Linux host, check the cgroup filesystem:

```bash
stat -fc %T /sys/fs/cgroup
```

Output `cgroup2fs` generally indicates cgroup v2 is mounted at that hierarchy. Cgroup v1 systems mount controllers separately, depending on host configuration.

Do not infer cgroup version solely from Docker version. Kernel, distribution, systemd, and daemon configuration can all affect it.

## 8. Configuring Memory and Swap with the Docker CLI

Example configuring an API with a 512 MiB hard limit, 384 MiB soft reservation, and 768 MiB combined memory+swap:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-reservation=384m \
  --memory-swap=768m \
  --memory-swappiness=30 \
  example/orders-api:1.0
```

Interpretation:

- Hard memory limit: 512 MiB.
- Soft reservation: 384 MiB.
- Combined memory+swap: 768 MiB.
- Calculated max additional swap: 256 MiB.
- Swappiness: 30 if supported by the host/runtime.

If the host has no swap or lacks swap accounting support, the swap limit may not take effect as expected. Verify via cgroup files and check logs/inspect.

### 8.1. Viewing Container Configuration

```bash
docker inspect orders-api --format '{{json .HostConfig}}'
```

You can select relevant fields for cleaner output:

```bash
docker inspect orders-api --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} MemoryReservation={{.HostConfig.MemoryReservation}} MemorySwappiness={{.HostConfig.MemorySwappiness}}'
```

Capacity values in Docker inspect are typically shown in bytes. `MemorySwap` is combined memory+swap per Docker semantics, not swap-only.

### 8.2. Tracking Usage

```bash
docker stats orders-api
```

`docker stats` gives a quick view of container memory usage and limits. To understand swap, OOM, and page cache accurately, also read cgroup files on the host or inside the container's cgroup namespace.

## 9. Reading Cgroup Memory and Swap Directly

### 9.1. On Cgroup v2

If the container sees the cgroup v2 mount at `/sys/fs/cgroup`, you can inspect:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.events
```

Illustrative example:

```text
memory.max:          536870912
memory.current:      314572800
memory.high:         max
memory.swap.max:     268435456
memory.swap.current: 10485760
```

Interpretation:

- `memory.max` is 512 MiB.
- `memory.current` is currently using about 300 MiB.
- `memory.swap.max` is 256 MiB.
- `memory.swap.current` is currently using about 10 MiB of swap.

These are hypothetical figures to illustrate how to read them; actual paths and values depend on cgroup namespaces, Docker Engine, and host configuration. If the container cannot see the corresponding cgroup files, inspect from the host at the container's cgroup path.

### 9.2. On Cgroup v1

Files typically live in the memory controller hierarchy:

```bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.memsw.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.memsw.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
```

The actual path may lie deeper depending on the Docker cgroup driver and cgroup namespace. Some hosts mount controllers in different locations; check `/proc/mounts` or `findmnt -t cgroup,cgroup2` on the host when permitted.

### 9.3. Observing OOM Events

On cgroup v2, `memory.events` can contain counters:

```text
low 0
high 12
max 4
oom 1
oom_kill 1
```

Increasing values show the cgroup experienced reclaim/throttling or OOM events. An increase in `oom_kill` indicates a process was terminated by the kernel OOM killer within the cgroup. Correlate these figures with application failure timestamps to determine whether memory limits caused the incident.

## 10. Configuration in Docker Compose

With Compose running locally, memory limits can be declared on a service:

```yaml
services:
  api:
    image: example/orders-api:1.0
    mem_limit: 512m
    mem_reservation: 384m
    memswap_limit: 768m
    mem_swappiness: 30
    oom_kill_disable: false
```

In Compose service-level fields:

- `mem_limit` corresponds to the hard memory limit.
- `mem_reservation` corresponds to the soft reservation.
- `memswap_limit` is combined memory+swap, not swap-only.
- `mem_swappiness` tunes swap tendency if supported by the engine/host.
- `oom_kill_disable` controls the OOM killer per engine/kernel capabilities.

The Compose Specification and Compose versions may also support `deploy.resources`:

```yaml
services:
  api:
    image: example/orders-api:1.0
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 384M
```

`deploy.resources` describes limits and reservations under the Compose Specification deploy model. Support and enforcement may vary by Compose implementation and deployment platform. If using both `mem_limit` and `deploy.resources.limits.memory`, the values must match per Compose implementation rules; avoid declaring duplicates with two different values.

Not every swap field has a portable representation in the Compose Specification. If precise swap limits are needed on a local Docker Engine, verify `memswap_limit` support in your Compose version and confirm the outcome with `docker inspect` and cgroup files.

### 10.1. Validating Compose Config

```bash
docker compose config
docker compose up -d
docker compose ps
docker inspect <container-name> --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
```

Replace `<container-name>` with the actual container name. `docker compose config` validates YAML and variable interpolation; `docker inspect` confirms the values Docker Engine received. Then inspect cgroups to confirm the kernel enforced the corresponding limits.

## 11. Docker Desktop and Windows/macOS Hosts

Docker Desktop runs Linux containers inside a Linux VM or Linux environment managed by Docker Desktop. Containers use the kernel and cgroups of that Linux environment; they do not directly control the physical RAM of Windows/macOS.

Thus there are multiple limit layers:

1. Physical RAM and swap available on the Windows/macOS host.
2. RAM and swap allocated by Docker Desktop/VM/WSL2 to the Linux environment.
3. Memory and swap limits of individual containers in cgroups.

For example, if the Docker Desktop VM is allocated only 4 GiB of RAM, total memory of all containers and Linux processes in the VM must compete within that budget. A container with `--memory=3g` is not guaranteed 3 GiB at all times because other containers, daemon processes, and the kernel inside the VM also need memory.

On Docker Desktop, check Docker Desktop's resource settings to see the memory/swap allocated to the Linux environment. With the WSL2 backend, some VM limits may also be governed by WSL configuration on Windows. Host/VM configuration changes must follow guidelines for your active Docker Desktop and WSL versions.

Do not confuse Windows/macOS swap with the swap seen by the Linux VM. Linux containers can only use the memory/swap provided by the VM's kernel and allowed via cgroups.

## 12. When Does a Container Experience OOM?

OOM can occur at two different scopes:

- **Cgroup OOM:** a container or cgroup hits its own memory limit. The kernel can choose a process in the cgroup to terminate.
- **Host/VM global OOM:** the entire Linux system runs so low on memory that the kernel must terminate processes to protect the system. Multiple workloads can be impacted, not just a container hitting its own limit.

Common causes:

- Memory limit is lower than actual peak usage.
- Application has a memory leak or experiences a sudden traffic spike.
- Page cache, buffers, or native off-heap memory grows rapidly.
- Host/VM has little RAM and swap or is under load from other containers.
- Swap limit equals memory limit, leaving no extra swap.
- Swap exists on a very slow device, causing thrashing and timeouts.

### 12.1. Incident Analysis

Check container state:

```bash
docker inspect orders-api --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}'
```

Check Docker events:

```bash
docker events --since 30m --filter container=orders-api
```

On a Linux host, check kernel logs:

```bash
sudo journalctl -k --since '30 minutes ago' | grep -i -E 'oom|killed process|memory cgroup'
```

Service names, kernel log read permissions, and filter tools depend on the distribution. On Docker Desktop, check Linux VM logs or diagnostics within Docker Desktop because kernel logs do not live directly on the Windows/macOS host.

Combine `OOMKilled`, exit code, `memory.events`, host memory/swap, and application logs. Do not conclude OOM from exit code 137 alone.

## 13. Balancing Memory Limit, Swap, and Performance

No single memory/swap setting fits every workload. Measure actual usage under representative load and set limits based on peak usage, headroom, replica count, and host resources.

| Workload Type | Considerations |
|---|---|
| Latency-sensitive API | Set clear memory limits; consider limiting swap to avoid latency spikes; provide enough headroom to prevent OOM at peak |
| Batch job | Can allow bounded swap if the workload tolerates latency; monitor I/O and completion time |
| Database | Must account for internal buffers/caches, page cache, and off-heap memory; do not rely on swap in place of sufficient RAM |
| Cache service | Set memory limit based on cache size and overhead; understand the app's eviction policy before relying on OOM |
| Multi-process worker | Sum memory across all child processes and native memory, not only the parent process |

A configuration with generous swap can reduce immediate OOMs but prolong memory scarcity and degrade latency. A no-swap configuration can trigger OOM earlier yet keep latency behavior more predictable. Decisions must be grounded in SLOs, application characteristics, and host capacity.

## 14. Lab: Checking Memory and Swap Interaction

Run on a Linux lab machine or Docker Desktop with adequate resources. Do not run large memory-consumption tests on production hosts.

### 14.1. Inspect the Host

```bash
free -h
swapon --show
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Record RAM, swap, cgroup version, and driver.

### 14.2. Run a Container with Memory and Swap Limits

```bash
docker run -d \
  --name memory-lab \
  --memory=256m \
  --memory-reservation=192m \
  --memory-swap=384m \
  alpine:3.21 sleep infinity
```

Per the configuration math, the memory hard limit is 256 MiB and total memory+swap is 384 MiB, allowing up to 128 MiB of swap if supported by the host and kernel.

### 14.3. Verify the Applied Configuration

```bash
docker inspect memory-lab --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} Reservation={{.HostConfig.MemoryReservation}}'
docker stats memory-lab
```

If using cgroup v2 and the container has an appropriate cgroup mount:

```bash
docker exec memory-lab sh -c 'cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.swap.max; cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.swap.current'
```

If the container cannot see these files, inspect cgroups from the host using the container's path and permissions. Do not treat missing files inside the container as proof that memory limits were not applied.

### 14.4. Compare with a No-Swap Configuration

Create a second container with combined memory+swap equal to the memory limit:

```bash
docker run -d \
  --name memory-no-swap-lab \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 sleep infinity
```

Compare `HostConfig.MemorySwap` and `memory.swap.max` between the two containers if the host uses cgroup v2. The second container has no additional swap allowance configured.

### 14.5. Clean Up

```bash
docker rm -f memory-lab memory-no-swap-lab
```

This lab verifies configuration and cgroup interfaces without intentionally allocating memory to trigger OOM. Testing OOM requires an isolated lab environment and clear resource limits.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Set `--memory-swap` but container cannot use swap | Host has no swap enabled or cgroup swap accounting is unsupported | Check `swapon --show`, cgroup version, and swap controller files |
| Thinking `--memory-swap=1g` means 1 GiB of swap | Confusing combined memory+swap with swap-only | Subtract memory limit from memory-swap to find max swap allowance |
| Container OOMs even though host has free RAM | Container's own cgroup memory limit was reached | Check `memory.max`, `memory.current`, `memory.events`, and Docker inspect |
| Host OOMs even though every container has limits | Combined workload limits/usage exceed host capacity or non-container processes use memory | Check host/VM total memory, container totals, and kernel OOM logs |
| Swap grows heavily and app slows down | Insufficient RAM, swappiness/reclaim, and thrashing workload | Monitor swap I/O, memory pressure; reduce footprint or increase RAM |
| `--memory-swappiness` has no effect | Kernel/cgroup version or Docker Engine does not support per-cgroup swappiness as configured | Check cgroup v1/v2, Docker info, and cgroup interfaces |
| Compose declares limit but Engine ignores it | Compose implementation/version or unsupported field | Run `docker compose config`, inspect container, and check cgroup |
| Docker Desktop container OOMs while host still has RAM | Linux VM/WSL2 hit its allocated memory limit | Check Docker Desktop/VM resource config and usage inside the VM |
| Exit code 137 with no OOM event | Process received SIGKILL from another operation | Check Docker events, OOMKilled, kernel logs, and `memory.events` |

## 16. Operational Principles

- Set hard memory limits based on measured peak usage and headroom, not idle usage alone.
- Understand `--memory-swap` as combined memory+swap; calculate swap allowance as the difference between the two limits.
- Verify the host has swap and the kernel supports cgroup swap accounting before relying on swap limits.
- Distinguish container memory limits from total RAM/swap on the host or Docker Desktop VM.
- Monitor `memory.current`, `memory.swap.current`, `memory.events`, and OOM logs during investigations.
- Do not use large swap to mask memory leaks or under-provisioned RAM.
- Weigh latency and application behavior before disabling swap or allowing generous swap.
- Do not disable the OOM killer without explicit limits and clear recovery design.
- Verify real Compose configurations via `docker inspect` and cgroup files.
- Evaluate combined resources across all containers plus host processes when capacity planning.

## 17. Conclusion

A memory limit caps the memory a container's cgroup is allowed to use. `--memory-swap` defines combined memory plus swap, so additional swap allowance equals `memory-swap` minus `memory`. Swap only works when the host has available swap and the kernel/cgroup supports it; it does not replace RAM and can increase latency if heavily used by a workload.

The host determines hardware, swap devices, kernel, and cgroup controllers; Docker Engine translates container settings into cgroup limits; the application generates actual usage. To configure properly, inspect all three layers, distinguish cgroup v1/v2, monitor OOM events, and check VM limits on Docker Desktop. Combining measurements, memory headroom, and an appropriate swap policy keeps containers stable without pushing the host into memory exhaustion.
