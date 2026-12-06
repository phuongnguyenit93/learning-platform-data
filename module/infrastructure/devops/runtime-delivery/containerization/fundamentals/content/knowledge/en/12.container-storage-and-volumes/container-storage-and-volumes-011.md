# Using tmpfs for Temporary Data and Weighing Memory and Swap Usage

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, tmpfs is a mount type suitable for storing temporary data in the memory of a Linux system. It allows an application to read and write files through a familiar filesystem interface, yet data is not preserved like a named volume or bind mount after the container stops. When using tmpfs, you must simultaneously account for mount capacity, container memory limits, and the host's swap policy.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, choosing the right place to store data allows containers to be replaced without losing business data, while controlling resources and storage footprint. tmpfs fits short-lived caches, intermediate files, sockets, or data needed only within a single run. However, tmpfs still consumes memory and on Linux, its data pages can be paged out to swap if the system permits. Therefore, do not equate "tmpfs" with "data guaranteed to reside solely in physical RAM."

## 1. What is tmpfs?

tmpfs is a temporary filesystem provided by Linux that stores contents in system virtual memory. Applications operate on files in tmpfs almost identically to a normal filesystem: creating directories, writing files, reading contents, renaming, or deleting files.

In Docker, tmpfs is attached to a path inside the container. Example:

~~~bash
docker run --rm \
  --mount type=tmpfs,dst=/run/app-tmp \
  alpine:3.20 \
  sh -c 'echo temporary > /run/app-tmp/state.txt; cat /run/app-tmp/state.txt'
~~~

The `/run/app-tmp` path is a separate mount. Files created there belong to tmpfs, not the container's writable layer or a named volume.

Key characteristics:

- Contents are stored in memory of the Linux environment running the container.
- Data exists while the mount remains active.
- When the container stops, the tmpfs mount is unmounted and its contents are lost.
- tmpfs is not persistent storage or a backup location.
- Mount capacity can be capped.
- tmpfs data consumes system and container memory resources.
- On Linux, tmpfs pages can be swapped out to swap devices if system policy allows.

Docker supports tmpfs mounts for Linux containers. With Docker Desktop on Windows or macOS, Linux containers run inside a Linux environment managed by Docker Desktop; tmpfs uses that environment's memory. Windows containers do not use Linux tmpfs under the same mechanism.

## 2. How does tmpfs differ from the writable layer, volumes, and bind mounts?

Storage types have different lifecycles and resource consumption profiles.

| Storage Type | Where Data Resides | When Container Stops | When Container Is Removed | Suitable For |
|---|---|---|---|---|
| Writable layer | Container-specific writable layer | Preserved if only stopped | Deleted | Runtime changes that can be regenerated |
| Named volume | Docker-managed volume | Preserved | Retained unless the volume is removed | Databases, persistent application data |
| Anonymous volume | Docker-created volume with auto-generated name | Preserved | May remain or be deleted depending on operation | Data needing separation from writable layer, though less convenient to manage |
| Bind mount | Path on the host | Unchanged | Unchanged on the host | Source code, configuration, or host-managed data |
| tmpfs | Memory of the Linux environment | Lost when container stops | Lost | Temporary files, short-lived cache, intermediate data |

For example, an application might use:

- A named volume for the database.
- A read-only bind mount for host-managed configuration files.
- tmpfs for temporary files when processing requests.
- The writable layer for regenerable runtime files.

Do not use tmpfs for uploaded files, databases, or data needing retention across restarts. If data must exist after the container stops, store it in a named volume, bind mount, or external storage system with a backup policy.

## 3. Data lifecycle in tmpfs

tmpfs exists for the lifecycle of the mount. While the container is running, the application can write and read data. When the container stops, the tmpfs mount is unmounted and temporary contents are lost.

This can be illustrated as:

~~~text
Create container
     |
     v
Attach tmpfs at /run/app-tmp
     |
     v
Application writes temporary files
     |
     v
Read / modify / delete files while running
     |
     v
Container stops
     |
     v
tmpfs mount is unmounted, data is lost
     |
     v
Restart container
     |
     v
New tmpfs mount, initially empty
~~~

Unlike the writable layer, tmpfs does not retain contents after stopping and starting the container again. A container may still exist in the exited state, yet tmpfs contents from the previous run are not restored.

Example:

~~~bash
docker run -d \
  --name tmpfs-lifecycle \
  --mount type=tmpfs,dst=/run/cache,tmpfs-size=16m \
  alpine:3.20 \
  sh -c 'echo session-data > /run/cache/state.txt; sleep 3600'
~~~

Check the file:

~~~bash
docker exec tmpfs-lifecycle cat /run/cache/state.txt
~~~

Stop and restart the same container:

~~~bash
docker stop tmpfs-lifecycle
docker start tmpfs-lifecycle
~~~

The new startup recreates the tmpfs mount. `state.txt` is gone. You can verify:

~~~bash
docker exec tmpfs-lifecycle ls -la /run/cache
~~~

Clean up the container:

~~~bash
docker rm -f tmpfs-lifecycle
~~~

No separate volume removal is needed because tmpfs does not create an independently persisting named volume.

## 4. When should tmpfs be used?

tmpfs fits when data is short-lived, needs file-like operations, and does not need to be retained after the container stops.

### 4.1. Temporary files during processing

An application may need to decompress, convert formats, or create intermediate files before returning results. If files are only needed during processing, tmpfs avoids writing them to the writable layer or persistent volumes.

Example:

~~~bash
docker run --rm \
  --mount type=tmpfs,dst=/work,tmpfs-size=128m \
  example/image-processor:1.0
~~~

The application writes intermediate files to `/work`, then deletes them or lets them disappear when the container stops. If results must be kept, the application must write the final output to a volume, bind mount, or object storage.

### 4.2. Regenerable short-lived caches

A service can store temporary caches in `/run/cache` or `/tmp/cache`. When the container is replaced, the cache can be rebuilt from the primary source.

Do not use tmpfs if the cache is very large or must survive across multiple replacements. Cached data still occupies memory, which can push the application toward its cgroup limit and cause OOM.

### 4.3. Sockets and runtime files

Some applications create PID files, Unix domain sockets, or temporary state files in `/run`. If the data is only needed while the process is running, tmpfs is a suitable choice.

Ensure the application recreates directories and sockets on startup. Do not let other components depend on old runtime files after the container is recreated.

### 4.4. Sensitive intermediate data

tmpfs can reduce the likelihood of leaving temporary files on persistent filesystems, such as intermediate decrypted files or temporary content during processing. However, tmpfs does not inherently guarantee absolute confidentiality: data still resides in memory while in use and can be swapped if the host permits.

If data is sensitive, additionally consider:

- File access permissions and the container user.
- Mount options `noexec`, `nosuid`, and `nodev` when appropriate.
- Host swap policy and swap encryption.
- Logs, core dumps, and debugging mechanisms.
- Access permissions of users authorized to inspect or access the host.
- How the application erases data after completion.

Do not use tmpfs as a substitute for a secret manager or secure secret delivery mechanism.

## 5. When should tmpfs NOT be used?

tmpfs is unsuitable for data needing long-term storage or having unpredictable size.

Do not use it to store:

- Database data directories.
- Uploaded files needing persistence across deployments.
- Logs that must be retained for investigation.
- Backups or archives.
- Build artifacts needing transfer to another stage or storage in a registry.
- User files needing to be downloaded again after a container restart.
- Large caches that can be stored in a volume or dedicated cache service.

If tmpfs fills up, file write operations can fail even though the host still has storage space. If the container exceeds its memory limit due to tmpfs and other activities, the kernel may trigger OOM handling and terminate processes inside the container.

For large data or data shared across multiple replicas, choose volumes, object storage, databases, or an appropriate cache service instead of sizing tmpfs to consume most of the memory budget.

## 6. Configuring tmpfs with the Docker CLI

Docker provides two common ways to declare a tmpfs mount: the `--tmpfs` option and the `--mount type=tmpfs` syntax.

### 6.1. Using --mount

Example:

~~~bash
docker run -d \
  --name api-tmp \
  --mount type=tmpfs,dst=/run/app-tmp,tmpfs-size=67108864,tmpfs-mode=1770 \
  example/api:1.0
~~~

Where:

- `type=tmpfs` selects the mount type.
- `dst=/run/app-tmp` is the path inside the container.
- `tmpfs-size=67108864` sets a 64 MiB capacity limit.
- `tmpfs-mode=1770` sets the mount's permission mode.

`tmpfs-size` is specified in bytes. `tmpfs-mode` is an octal mode. Mode settings must match the user and group used by the application.

### 6.2. Using --tmpfs

Short syntax:

~~~bash
docker run -d \
  --name api-tmp \
  --tmpfs /run/app-tmp:rw,noexec,nosuid,nodev,size=64m,mode=1770 \
  example/api:1.0
~~~

This form allows passing Linux tmpfs mount options. For example:

- `rw`: allows reading and writing.
- `noexec`: disallows executing files from the mount.
- `nosuid`: ignores set-user-ID and set-group-ID effects on files.
- `nodev`: disallows device nodes on the mount.
- `size=64m`: limits capacity.
- `mode=1770`: sets permissions on the mount's root directory.

Only enable options compatible with the application. For example, `noexec` can cause an application to fail if it needs to run scripts or binaries created in that directory.

### 6.3. Choosing mount size

Do not leave tmpfs unbounded relative to application needs. Set `size` based on expected maximum temporary data size and the container's memory budget.

Example:

~~~bash
docker run --rm \
  --memory=512m \
  --mount type=tmpfs,dst=/run/work,tmpfs-size=67108864 \
  example/worker:1.0
~~~

The mount has a 64 MiB limit, while the container has a 512 MiB memory limit. These are two different limits:

- `tmpfs-size` limits the temporary filesystem capacity.
- `--memory` limits container memory under the cgroup mechanism.

Setting `tmpfs-size` to 256 MiB does not mean Docker pre-allocates 256 MiB of RAM for the mount. Space is consumed as the application writes data. Conversely, the container can hit its memory limit before tmpfs reaches full capacity if the application process already uses most of the budget.

### 6.4. Inspecting mount configuration

Use `inspect` to view mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api-tmp
~~~

Inside the container, you can check capacity and usage:

~~~bash
df -h /run/app-tmp
du -sh /run/app-tmp
~~~

`df` reports filesystem capacity and used space; `du` estimates file space usage. Not every minimal image includes these tools. You can use a temporary diagnostic container in the same environment or equivalent tooling.

## 7. tmpfs and container memory

tmpfs uses memory of the Linux environment. When the application writes data to tmpfs, those data pages count toward system memory usage and are normally charged to the memory cgroup of the container that created the mount.

Therefore, tmpfs competes for memory with:

- Runtime heaps such as JVM or Node.js.
- Thread stacks.
- Native memory.
- Application buffers and caches.
- Page cache and other memory regions charged to the cgroup.
- Auxiliary processes in the same container.

A container can hit OOM even if tmpfs is not full, because total memory usage has reached the cgroup limit.

### 7.1. Distinguishing three types of limits

Distinguish:

1. **tmpfs capacity:** limits how much data the temporary filesystem can hold.
2. **Container memory limit:** limits memory usable by processes and memory accounted to the cgroup.
3. **Swap limit:** limits how much memory can be moved to swap per cgroup and host configuration.

Example:

~~~text
Container memory limit: 512 MiB
tmpfs maximum size:     128 MiB
Application memory:     varies with load
Swap allowance:         depends on memory-swap and host
~~~

128 MiB is the capacity ceiling of tmpfs, not memory pre-allocated when the container starts. The application only consumes memory for tmpfs as data is written into it.

### 7.2. Memory budgeting

When choosing tmpfs limits, budget total workload memory at peak load:

~~~text
Memory limit >= Application peak
              + tmpfs peak
              + other memory
              + safety headroom
~~~

This is a budgeting estimation formula, not an exact accounting model across all kernels. Memory types counted by cgroups can include page cache, kernel memory, and other items depending on kernel version.

Example of a service with a 512 MiB memory limit:

| Component | Illustrative Budget |
|---|---:|
| Application and runtime at peak load | 280 MiB |
| Peak tmpfs usage | 48 MiB |
| Other memory items | 64 MiB |
| Safety headroom | 120 MiB |
| Total | 512 MiB |

If tmpfs grows from 48 MiB to 120 MiB without other components shrinking, the container may hit its limit. Therefore, measure under real load and set tmpfs limits small enough to protect memory reserved for the application.

### 7.3. tmpfs capacity and ENOSPC

If the application writes beyond the configured size, write operations can fail with an out-of-filesystem-space error, typically appearing as `No space left on device`.

This can occur even when the host still has free RAM or swap. Conversely, tmpfs may not be full yet the container can still suffer OOM due to the memory limit.

The two scenarios require different handling:

- **tmpfs full:** check file sizes, temporary file lifecycles, cleanup, and `tmpfs-size`.
- **Container OOM:** check total memory, heap, native memory, tmpfs usage, and cgroup limits.

Do not fix every error by raising `tmpfs-size`. Raising the filesystem limit without increasing the memory budget can let the application consume more memory and trigger OOM sooner.

## 8. What is swap and how does it relate to tmpfs?

Swap is storage space the operating system can use to move certain memory pages out of physical RAM to free RAM for other activities. On Linux, swap can be a partition or a file on a storage device.

tmpfs is a virtual-memory-backed filesystem. tmpfs data pages can be swapped out if the kernel and memory policy allow. Therefore:

- tmpfs is not like a bind mount or named volume.
- tmpfs does not actively write files to a persistent filesystem in the normal sense.
- Yet tmpfs data can be moved to swap when the system experiences memory pressure.
- If swap resides on an unencrypted storage device, sensitive data could appear on that device.

Consequently, if the goal is simply to avoid creating temporary files in the writable layer or a volume, tmpfs may fit. If the requirement is that data must strictly never touch a storage device, evaluate swap, dumps, snapshots, and host security policies as well.

### 8.1. Do not confuse tmpfs with ramfs

Linux also has a filesystem named `ramfs`. Both `ramfs` and `tmpfs` store contents in memory, but they manage capacity differently.

tmpfs can enforce size limits and can use swap. `ramfs` lacks the size-limiting mechanism provided by tmpfs, so uncontrolled writes can exhaust system memory. For temporary container mounts, tmpfs is generally easier to manage thanks to capacity limits.

### 8.2. How can swap help?

Swap can provide a buffer when physical memory is under pressure. Less-frequently accessed pages can be moved to swap, helping the system keep active pages in RAM.

However, swap is significantly slower than RAM. If a workload continuously reads/writes swapped pages, latency can spike sharply. A container processing large temporary files on tmpfs while the host lacks RAM can experience unstable performance.

Do not use swap as a substitute for proper memory limits and sizing. Swap does not make a workload needing 1 GiB of RAM fit comfortably inside a 256 MiB memory limit.

### 8.3. When should you care about swap?

Evaluate swap when:

- Containers run on hosts with limited RAM.
- tmpfs holds large or sensitive data.
- Applications experience memory spikes.
- Multiple containers share host memory.
- The host uses a swap file or swap partition.
- Docker Desktop runs Linux containers in a VM with its own memory/swap limits.

If the host has no swap or cgroup swap is limited to 0, tmpfs pages cannot rely on swap to relieve RAM pressure. When the memory cgroup hits its limit, the container may encounter OOM sooner.

## 9. Configuring memory and swap for containers

The Docker CLI provides options to limit memory and swap. Understand what each value means to avoid misconfiguring budgets.

### 9.1. --memory

Example:

~~~bash
docker run -d \
  --name memory-lab \
  --memory=512m \
  example/worker:1.0
~~~

`--memory` sets the memory limit for the container. When usage reaches the limit, the kernel may reclaim reclaimable memory or trigger OOM handling if allocation requests cannot be satisfied.

This limit applies to the container via the cgroup mechanism, not just the application heap. Measure total memory rather than looking only at heap or a single process's RSS.

### 9.2. --memory-swap is total memory plus swap

This is the most common point of confusion: `--memory-swap` represents the combined limit of memory plus swap, not swap alone.

Example:

~~~bash
docker run -d \
  --name memory-lab \
  --memory=512m \
  --memory-swap=768m \
  example/worker:1.0
~~~

Meaning:

- Memory limit: 512 MiB.
- Maximum total memory and swap: 768 MiB.
- Difference available for swap: up to roughly 256 MiB, if host and cgroup support it.

If set to:

~~~bash
docker run -d \
  --name memory-lab \
  --memory=512m \
  --memory-swap=512m \
  example/worker:1.0
~~~

total memory and swap equals the memory limit, so the container is not granted additional swap under this configuration.

Actual enforcement depends on the kernel, swap accounting, cgroup version, and Docker environment. On Docker Desktop, limits of the Linux VM also affect memory and swap availability.

### 9.3. When setting only --memory

If `--memory` is set without `--memory-swap`, Docker may by default set total memory-swap to roughly twice the memory limit when the host supports swap. Exact behavior depends on platform and configuration. For tightly controlled workloads, explicitly declare both values and verify the actual configuration.

### 9.4. Do not treat swap allowance as extra RAM

Swap is slower storage than RAM. Allowing a container an extra 256 MiB of swap does not mean the application has an extra 256 MiB of high-speed RAM. When active pages are continuously swapped, latency can increase and throughput drops.

For latency-sensitive services, you can limit or disallow swap to avoid swap thrashing, though you must size memory properly and monitor for OOM. Disabling swap alone does not stabilize an application if the memory limit remains too low.

## 10. tmpfs and cgroup memory

Docker uses cgroups to limit and track container resources. On modern Linux, cgroup v2 provides memory statistics and limit files.

Common files:

| cgroup v2 File | Meaning |
|---|---|
| `memory.current` | Memory currently charged to the cgroup |
| `memory.max` | Maximum memory limit |
| `memory.swap.current` | Swap currently in use |
| `memory.swap.max` | Swap limit |
| `memory.events` | Event counters such as `high`, `max`, `oom`, and `oom_kill` |

Inside the container, you can read some details if the cgroup filesystem is mounted and permissions allow:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.events
~~~

Not every image includes `cat`, and cgroup paths or visibility can change depending on namespace configuration and runtime. On cgroup v1, files have different names and paths, such as `memory.usage_in_bytes`, `memory.limit_in_bytes`, and `memsw` files if enabled.

### 10.1. tmpfs counts toward memory usage

tmpfs data pages are kernel-managed memory. When an application writes files, cgroup memory usage can increase. Therefore, container memory monitoring must include temporary data in tmpfs.

For example, an application has a 300 MiB heap and writes 150 MiB to tmpfs. Even if the heap does not grow, total container memory can rise significantly. If the memory limit is 400 MiB, the workload can hit the limit and be OOM-killed.

Do not look solely at process RSS and conclude tmpfs consumes no memory. Use cgroup metrics and inspect mount usage to understand the full picture.

### 10.2. Monitoring memory and swap

Useful commands:

~~~bash
docker stats memory-lab
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}' memory-lab
~~~

`docker stats` provides an overview of container resource usage. For detailed swap investigation, inspect cgroup files on the host or inside the container if permitted.

On a Linux host, view an overview:

~~~bash
free -h
swapon --show
~~~

These commands reflect host-wide status, not just a single container. When multiple workloads run together, combine host metrics with cgroup metrics to identify which container consumes memory or swap.

## 11. Sizing tmpfs by workload type

No single tmpfs size fits every application. Determine temporary data patterns, concurrent requests, per-file size, and file retention time.

### 11.1. File-processing APIs

Suppose an API handles up to 10 concurrent requests, and each request can create an 8 MiB intermediate file. Potential usage is roughly:

~~~text
10 x 8 MiB = 80 MiB
~~~

If choosing `tmpfs-size` of 96 MiB, leave headroom for auxiliary files, metadata, and request bursts. You also need to limit upload sizes and concurrent requests, because tmpfs only caps filesystem capacity rather than controlling business logic.

### 11.2. Batch-processing workers

A worker may extract files into tmpfs for processing. Set limits on batch size, concurrent workers, and cleanup on job failure. If a job hangs and files are not deleted, tmpfs can fill up.

### 11.3. Service caches

If a cache can be regenerated from a database or object storage, tmpfs may fit when the cache is small and its lifecycle is tied to the instance. If the cache must be shared across replicas or is too large, use a cache service like Redis or dedicated storage.

### 11.4. Java or Node.js applications

For heap-managed runtimes, account for heap, native memory, thread stacks, direct buffers, and tmpfs. For example, the JVM heap can be capped via runtime flags, yet the container memory limit also covers many off-heap items.

If tmpfs is used for temporary upload files, upload limits and concurrency must be designed alongside heap sizing. Otherwise, a large request can both expand the heap and create tmpfs files, driving memory usage up rapidly.

## 12. tmpfs in Docker Compose

Compose can declare tmpfs mounts for a service.

Example using short syntax:

~~~yaml
services:
  api:
    image: example/api:1.0
    tmpfs:
      - /run/app-tmp:rw,noexec,nosuid,nodev,size=64m,mode=1770
    mem_limit: 512m
    memswap_limit: 768m
~~~

In this example, the service has tmpfs at `/run/app-tmp`, a 64 MiB filesystem limit, a 512 MiB memory limit, and a 768 MiB combined memory-swap limit. Memory/swap limits must be supported by the Docker Engine and underlying platform.

You can use long syntax in the `volumes` declaration:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: tmpfs
        target: /run/app-tmp
        tmpfs:
          size: 67108864
          mode: 1770
~~~

Supported syntax and attributes depend on the Compose version. Verify with:

~~~bash
docker compose config
~~~

This command confirms Compose parsed the configuration. It does not replace verifying mounts and resource limits after the container is created.

## 13. Securing data in tmpfs

tmpfs is often chosen to reduce temporary data lingering on persistent filesystems, yet multiple layers of control are still required.

### 13.1. Restricting access permissions

Set appropriate permissions on the tmpfs directory. Only required users or groups should be allowed to read and write files. Do not default to broad permissions like `1777` for sensitive data unnecessarily.

Example:

~~~bash
docker run --rm \
  --tmpfs /run/private:rw,noexec,nosuid,nodev,size=32m,mode=0700 \
  example/app:1.0
~~~

Mode `0700` restricts access to the owner only. Ensure the owner is the user running the application or that the entrypoint sets permissions before dropping privileges.

### 13.2. Understanding limits of noexec, nosuid, and nodev

- `noexec` restricts executing files from the mount.
- `nosuid` disables setuid/setgid effects.
- `nodev` prevents using device nodes inside the mount.

These options reduce certain risks, but do not replace filesystem permissions, user namespaces, seccomp, capability dropping, or application controls.

### 13.3. Evaluating swap when storing sensitive data

If tmpfs data can be swapped, contents can be written to a swap device. Check:

- Whether the host has swap enabled.
- Whether the swap file/partition is encrypted.
- How much swap cgroup policy permits the container to use.
- Whether the kernel and runtime support the `noswap` mount option.
- Whether core dumps, hibernation, VM snapshots, or debugging mechanisms could persist memory.

Some Linux kernel versions support the `noswap` mount option for tmpfs. Availability through Docker depends on the kernel and how the runtime passes mount options. Do not assume this option is available on every machine; verify versions and test the actual mount.

If strict security is required, coordinate with host administrators to configure swap encryption or a no-swap policy for applicable workloads. Do not rely solely on tmpfs to claim data can never appear on storage.

### 13.4. Data erasure and host access restrictions

When a tmpfs mount is unmounted, contents are no longer accessible through that mount. However, do not treat this as a cryptographic erasure guarantee or forensic assurance across all devices. Privileged host administrators can still inspect memory, swap, or snapshots depending on configuration.

Do not write sensitive file contents to logs, stdout/stderr, or traces. That data can be collected and stored elsewhere, defeating the goal of minimizing temporary persistence via tmpfs.

## 14. Observation and troubleshooting

### 14.1. tmpfs full

Check:

~~~bash
df -h /run/app-tmp
du -sh /run/app-tmp
~~~

Look for large files or stale files not yet cleaned up. Determine whether the application retains files after requests complete.

Remediation:

- Limit input file sizes.
- Limit concurrency.
- Delete files immediately after processing.
- Set `tmpfs-size` appropriate to the workload.
- Move large data to volumes or object storage.

### 14.2. Container OOM

Check:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' api-tmp
docker stats api-tmp
~~~

Then inspect cgroup memory, tmpfs usage, and runtime memory. If tmpfs accounts for most memory, reduce file sizes, concurrent requests, or mount size. If heap/native memory is the cause, tune the application and container limits.

Do not merely raise `--memory` without understanding the root cause. Raising limits can mask memory leaks or broken cleanup logic.

### 14.3. Performance degradation when the host uses swap

Check `free -h`, `swapon --show`, host metrics, and cgroup swap usage. If the workload swaps continuously, latency can climb. Consider reducing memory pressure, capping tmpfs, lowering concurrency, adding host RAM, or adjusting swap policy per operational requirements.

### 14.4. Files disappear after restart

If files resided in tmpfs, losing them across stop/start is expected behavior. If files must persist, move them to a named volume or bind mount. Do not try to recover tmpfs files by keeping the container object around, because the tmpfs mount is recreated fresh when the container starts again.

### 14.5. Permission denied

Check the container user, mount mode, and directory permissions. If the application runs non-root, mode `0700` owned by root can block access. Set matching owner/group and mode before running the application.

## 15. Hands-on lab: measuring tmpfs and observing memory

This lab uses Alpine to create tmpfs, write data, and observe the mount. A running Docker Engine or Docker Desktop is required.

### 15.1. Create a container with resource limits

~~~bash
docker run -d \
  --name tmpfs-lab \
  --memory=256m \
  --memory-swap=384m \
  --mount type=tmpfs,dst=/run/lab,tmpfs-size=67108864,tmpfs-mode=1770 \
  alpine:3.20 \
  sh -c 'sleep 3600'
~~~

The container has a 256 MiB memory limit and a 384 MiB combined memory-swap limit. If the host supports swap under cgroup configuration, the maximum difference is 128 MiB. tmpfs has a maximum capacity of 64 MiB.

### 15.2. Write temporary data

~~~bash
docker exec tmpfs-lab sh -c 'dd if=/dev/zero of=/run/lab/sample.bin bs=1M count=16'
~~~

Check mount capacity:

~~~bash
docker exec tmpfs-lab df -h /run/lab
docker exec tmpfs-lab du -sh /run/lab
~~~

Monitor the container:

~~~bash
docker stats tmpfs-lab
~~~

If cgroup v2 is exposed inside the container, inspect further:

~~~bash
docker exec tmpfs-lab sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max'
docker exec tmpfs-lab sh -c 'cat /sys/fs/cgroup/memory.swap.current; cat /sys/fs/cgroup/memory.swap.max'
~~~

cgroup files may not appear or may be permission-restricted depending on runtime configuration. In that case, observe from the host using appropriate administrative tools.

### 15.3. Verify tmpfs lifecycle

Stop and start the container again:

~~~bash
docker stop tmpfs-lab
docker start tmpfs-lab
~~~

Inspect:

~~~bash
docker exec tmpfs-lab ls -la /run/lab
~~~

`sample.bin` is gone because the tmpfs mount was recreated empty.

### 15.4. Clean up resources

~~~bash
docker rm -f tmpfs-lab
~~~

No named volume needs removal. If the lab also used a volume for comparison, remove that volume separately after confirming the data is no longer needed.

## 16. Workflow for choosing tmpfs and swap

When designing an application, proceed in order:

1. Identify which files are truly temporary and disposable when the container stops.
2. Determine maximum capacity, concurrent file count, and file lifetime.
3. Choose mount path, user/group, and permissions.
4. Set `tmpfs-size` explicitly instead of relying on defaults.
5. Estimate peak memory of the application, tmpfs, and other components.
6. Set a memory limit with sufficient headroom for peak load.
7. Determine the host and cgroup swap policy.
8. If data is sensitive, evaluate swap encryption or `noswap` support.
9. Test full tmpfs, memory pressure, OOM, and restarts.
10. Monitor memory usage, swap usage, and mount capacity in operations.

A sound decision balances access speed, data durability, memory capacity, recovery capability, and security requirements.

## 17. Checklist for using tmpfs

- [ ] Selected data is temporary and safe to lose when the container stops.
- [ ] Databases, uploads, logs requiring retention, and backups do not reside solely in tmpfs.
- [ ] Mount path and permissions match the application user.
- [ ] `tmpfs-size` is set explicitly.
- [ ] Understood that `tmpfs-size` is a mount capacity limit, not pre-allocated RAM.
- [ ] Accounted for tmpfs usage in the container's memory budget.
- [ ] Configured memory and swap limits according to host/runtime capabilities.
- [ ] Understood that `--memory-swap` is total memory plus swap.
- [ ] Checked host swap and encryption policies if data is sensitive.
- [ ] Considered `noexec`, `nosuid`, `nodev` where appropriate.
- [ ] Cleanup mechanism for temporary files and concurrency limits exist.
- [ ] Tested full mount and container OOM scenarios.
- [ ] Confirmed tmpfs data is lost across stop/start as designed.
- [ ] Metrics or procedures exist to monitor memory, swap, and tmpfs usage.

## 18. Conclusion

tmpfs provides a temporary in-memory filesystem suited for intermediate files, short-lived caches, sockets, and data needed only while the container is active. tmpfs contents are lost when the container stops, so data needing to survive replacements must be placed in a named volume, bind mount, or external storage.

When using tmpfs, distinguish the mount capacity limit from the container's memory limit and swap limit. tmpfs data consumes memory and can be swapped on Linux if the host permits. `--memory-swap` denotes combined memory plus swap, so read its meaning carefully when budgeting. For sensitive data, evaluate swap encryption, mount options, and host access permissions as well. Setting explicit limits, measuring peak load, and testing OOM makes tmpfs a controlled temporary storage area rather than a source of unexpected memory exhaustion.
