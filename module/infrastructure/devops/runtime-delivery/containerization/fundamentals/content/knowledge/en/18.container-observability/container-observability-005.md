# Measuring CPU, Memory, Network I/O, and Block I/O with docker stats

In the **Observing Operational State, Logs, and Traces** chapter, the `docker stats` command provides a quick overview of the resources a container is consuming. It displays CPU, memory, network I/O, block I/O, and the number of processes/tasks. It is a useful starting point when identifying which container is consuming excessive resources or showing abnormal behavior.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, containers run processes isolated by namespaces and tracked and limited by cgroups. `docker stats` presents runtime figures in an easy-to-read table, though each column has its own unit and calculation method. CPU % is a utilization ratio calculated from counter deltas over time; memory is the accounted memory relative to the displayed limit; network I/O and block I/O are cumulative byte read/write counters. To determine rates or trends, you must collect multiple samples and compute the delta.

## 1. What Is `docker stats` Used For?

Basic command:

~~~bash
docker stats
~~~

The Docker CLI continuously updates a statistics table for running containers. You can specify one or more containers:

~~~bash
docker stats api
docker stats api database redis
~~~

Output typically includes these columns:

| Column | Meaning |
|---|---|
| CONTAINER ID | Short container ID |
| NAME | Container name |
| CPU % | CPU utilization calculated over the sampling interval |
| MEM USAGE / LIMIT | Memory usage and the displayed limit or total available memory |
| MEM % | Ratio of memory usage to the displayed denominator |
| NET I/O | Cumulative bytes received and transmitted over the network |
| BLOCK I/O | Cumulative bytes read from and written to block devices |
| PIDS | Number of processes/tasks accounted in the container |

Illustrative sample output:

~~~text
CONTAINER ID   NAME       CPU %   MEM USAGE / LIMIT   MEM %   NET I/O        BLOCK I/O       PIDS
a1b2c3d4e5f6   api        42.15%  384MiB / 1GiB       37.50%  12.4MB / 8MB   64MB / 20MB     28
b2c3d4e5f6a1   database   18.70%  710MiB / 2GiB       34.67%  4MB / 9MB     1.2GB / 3.4GB  42
~~~

These values merely illustrate how to read the table; they are not benchmarks or recommended thresholds. A single sample does not fully show whether a container is healthy or failing. Compare over time and correlate with logs, health status, latency, throughput, and host metrics.

### 1.1. Streaming Mode vs. Single-Snapshot Mode

By default, `docker stats` runs continuously and updates statistics sample by sample. Press Ctrl+C to stop watching; this only stops the display client and does not stop any containers.

To capture a single sample and exit:

~~~bash
docker stats --no-stream
~~~

You can target specific containers:

~~~bash
docker stats --no-stream api
~~~

Single-snapshot mode is useful for scripts or quick checks. However, a single sample cannot reveal trends, growth rates, or load fluctuations. For CPU and I/O, observing multiple samples is usually more informative.

### 1.2. Including Stopped Containers

By default, the command displays running containers. Use `--all` or `-a` to request stopped containers as well:

~~~bash
docker stats --all
~~~

Stopped containers no longer generate new usage; their columns may appear blank or lack active metrics like running containers. When investigating, distinguish exited containers from running containers that happen to be idle.

### 1.3. Do Not Confuse Stats with Configured Limits

`docker stats` primarily answers how a container is currently using resources. It does not replace verifying CPU, memory, PID, or I/O limit configurations.

For instance, seeing 300 MiB used against a 1 GiB limit does not mean 1 GiB of RAM has been pre-allocated to the container. The limit is a configured boundary; usage is what is currently consumed. Use `docker inspect` and cgroup metrics to verify configured limits and effective limits.

## 2. Measuring CPU with CPU %

The `CPU %` column represents the container's CPU consumption. Docker computes the percentage from the delta in CPU time between samples relative to system CPU time over the same interval, scaled by the number of active logical CPUs.

CPU usage is not a cumulative percentage counter. It is calculated across consecutive statistical samples. When workload demand shifts rapidly, CPU % can fluctuate from one sampling interval to the next.

### 2.1. How to Read CPU %

Example:

~~~text
NAME      CPU %
api       75.00%
worker   180.00%
~~~

This can be interpreted as:

- `api` is consuming the equivalent of about 0.75 logical CPUs during the sampling interval.
- `worker` is consuming the equivalent of about 1.8 logical CPUs during the sampling interval.

On multi-CPU systems, CPU % can exceed 100%. That is not necessarily an error: a container can run multiple threads across multiple logical CPUs concurrently. A value of 100% generally corresponds to one full logical CPU in Docker CLI output; 200% corresponds to roughly two logical CPUs.

Interpretation depends on the platform and reporting tool. Do not compare Docker's CPU % directly with another dashboard if that dashboard normalizes against total host cores or uses a different formula.

### 2.2. CPU Usage Is Not the CPU Limit

Suppose a container has a quota equivalent to 2 CPU cores:

~~~bash
docker run -d \
  --name api \
  --cpus=2 \
  example/api:1.0
~~~

The container may use 0.2 cores under light load, 1 core under moderate load, or approach 2 cores under heavy load. A 2-core limit does not mean Docker reserves two dedicated cores exclusively for that container.

If a container has no hard quota, CPU % can still rise as the workload demands more CPU. The container remains subject to contention with other workloads and any constraints at parent cgroups or the host.

### 2.3. CPU Quota, CPU Weight, and cpuset Differ

Three mechanisms are often confused:

- **CPU quota** limits how much CPU time can be used within a period. Docker configures this via `--cpus`, `--cpu-quota`, and `--cpu-period`.
- **CPU weight/shares** adjusts relative proportion when cgroups contend for CPU. It is not a fixed hard cap.
- **cpuset** restricts the set of CPUs a container is allowed to execute on, without by itself defining total CPU time allowed per period.

Example:

~~~bash
docker run -d \
  --name worker \
  --cpus=1.5 \
  --cpu-shares=512 \
  --cpuset-cpus=0-3 \
  example/worker:1.0
~~~

In this configuration, the 1.5-core quota is a hard CPU cap; shares set relative weighting; and cpuset restricts execution to CPUs 0 through 3 if supported by the host and runtime.

High CPU % that stays below quota can be normal behavior. If CPU % hits the ceiling and latency climbs, check for throttling, runnable thread counts, and overall host load.

### 2.4. CPU Throttling and Symptoms

When a cgroup exhausts its quota during a period, the kernel can throttle its processes until the next period. Common signs include:

- CPU % approaching the allowed quota.
- Latency spiking under high concurrency.
- Growing request queues or wait times.
- Increasing throttling counters in the cgroup.

`docker stats` does not expose all throttling counters directly. On Linux cgroup v2, you can inspect `cpu.stat` in the corresponding cgroup; fields like `nr_throttled` and `throttled_usec` aid investigation. On cgroup v1, file and field names may differ.

Do not raise CPU limits merely because CPU % is high. Determine whether the workload genuinely needs more CPU capacity or whether the bottleneck lies in lock contention, I/O wait, a slow dependency, or an inefficient algorithm.

## 3. Measuring Memory with MEM USAGE / LIMIT

The `MEM USAGE / LIMIT` column displays memory usage alongside the limit or total available memory Docker reports for the container.

Example:

~~~text
NAME       MEM USAGE / LIMIT
api        384MiB / 1GiB
database   710MiB / 2GiB
~~~

The `api` container is using about 384 MiB out of a 1 GiB denominator. The `database` container is using about 710 MiB out of 2 GiB.

Memory usage can encompass several kinds of memory charged to the cgroup, not just the application's heap. It may include anonymous memory, page cache, tmpfs, and other components depending on the kernel and Docker's accounting.

### 3.1. MEM % Is the Ratio to the Displayed Limit

If usage is 384 MiB and limit is 1 GiB:

~~~text
1 GiB = 1024 MiB
MEM % = 384 / 1024 x 100 = 37.5%
~~~

MEM % gives a quick comparison against Docker's displayed denominator. However, understand what that denominator actually is. If the container has no explicit memory limit, Docker may display the total available memory of the host or Linux VM environment. This is not a guarantee that the container has that amount of RAM dedicated to it.

On Docker Desktop, Linux containers run inside a Linux VM managed by Docker Desktop. Available memory and effective limits depend on the VM's resource allocation as well as container limits.

### 3.2. Memory Usage Does Not Equal Heap

A Java application might have a 256 MiB heap while container memory usage is much higher because of:

- Metaspace and code cache.
- Thread stacks.
- Direct buffers and native allocations.
- Shared libraries and memory mappings.
- Page cache and file-backed data.
- `tmpfs` and shared memory.
- Kernel memory charged to the cgroup depending on kernel configuration.

Similarly, Node.js or Python processes can consume native memory outside the runtime-reported object heap.

If a dashboard measures only heap while `docker stats` reports high memory, compare the right metric types. Never conclude an application has a heap leak based solely on `MEM USAGE`.

### 3.3. Memory Accounting on Linux vs. Windows

On Linux, the Docker CLI typically adjusts the displayed memory figure by subtracting cache considered reclaimable. On cgroup v1, this calculation may subtract `total_inactive_file`; on cgroup v2, `inactive_file`. Consequently, `MEM USAGE` in `docker stats` can be lower than `memory.current` read directly from the cgroup.

On Windows, memory display does not apply the same Linux cache subtraction. When comparing metrics between Linux containers and Windows containers, check the operating system and metric source.

### 3.4. Memory Limits and OOM

If a container reaches its memory limit, the kernel may reclaim reclaimable memory or trigger OOM handling if it cannot satisfy an allocation request. Processes may be terminated and the container may exit depending on the situation.

A single low MEM % sample does not guarantee OOM won't occur during peak load. Track:

- Memory usage over time.
- Usage growth during peak hours.
- `OOMKilled` status in `docker inspect`.
- Restart counts and exit codes.
- Cgroup `memory.events` on Linux cgroup v2.
- Application heap, native memory, `tmpfs`, and concurrency.

Example status check:

~~~bash
docker inspect --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} RestartCount={{.RestartCount}}' api
~~~

When OOM happens, identify which memory component grew and what workload ran at that moment. Increasing the limit without finding the cause may only postpone the failure or starve the host of RAM.

## 4. Measuring Network I/O with NET I/O

The `NET I/O` column displays cumulative bytes received and transmitted over the container's network. The two numbers usually follow the order:

~~~text
RX / TX
~~~

- **RX (received):** data received by the container.
- **TX (transmitted):** data sent by the container.

Example:

~~~text
NAME       NET I/O
api        120MB / 85MB
database   18MB / 42MB
~~~

The `api` container has received roughly 120 MB and transmitted roughly 85 MB according to the displayed counters. This is cumulative volume over the container's statistics lifetime, not the instantaneous MB/s rate at the moment of reading.

### 4.1. NET I/O Is Not Current Bandwidth

If `NET I/O` increases from 100 MB to 160 MB over 10 seconds, the average receive rate during that interval is:

~~~text
(160 MB - 100 MB) / 10 s = 6 MB/s
~~~

To compute a rate, record two samples at two timestamps. A single sample shows total bytes transferred, not current throughput.

When sampling, track the same container instance. If the container is recreated between two readings, counters reset and the delta calculation will be wrong or negative.

### 4.2. Network I/O Does Not Show Latency or Application Errors

High NET I/O may simply reflect normal traffic if an API serves many requests or transfers large files. Low NET I/O can also occur when requests stall on dependencies, DNS, or timeouts.

To understand network behavior, combine:

- RX/TX rates.
- Request rate and response size.
- Connection counts.
- Host TCP retransmissions and socket states.
- HTTP latency, error rates, and timeouts.
- Load balancer or network plugin metrics.

`docker stats` does not report packet loss, RTT, retransmissions, DNS latency, or in-flight request counts.

### 4.3. Which Network Interfaces Does a Container Use?

Network I/O aggregates the interfaces accounted by Docker/runtime for the container. For containers attached to multiple networks, metrics reflect traffic across multiple interfaces. Do not treat `NET I/O` as traffic for a single endpoint or service if the container handles multiple communication paths.

In `host` network mode or across different platforms, traffic attribution semantics can differ. Verify behavior for your OS and network mode.

## 5. Measuring Block I/O with BLOCK I/O

The `BLOCK I/O` column shows bytes read from and written to block devices accounted for the container. The order is normally:

~~~text
READ / WRITE
~~~

Example:

~~~text
NAME       BLOCK I/O
api        64MB / 20MB
database   1.2GB / 3.4GB
~~~

The database generated much higher reads and writes than the API over the counter's lifetime. That can be expected for a database workload, though you must also check latency and operation counts to evaluate performance.

### 5.1. Block I/O Is Cumulative Bytes, Not Volume Size

`BLOCK I/O` is not the disk space occupied on a volume. Nor is it the image size or writable layer size.

Distinguish:

- **BLOCK I/O:** bytes read/written through block devices per runtime/cgroup accounting.
- **Volume usage:** size of files currently stored on a volume.
- **Image size:** size of image layers.
- **Filesystem usage:** used and free capacity on a filesystem.
- **I/O latency:** time spent waiting for read/write operations to complete.

A database may repeatedly read the same file, driving up `BLOCK I/O` while volume disk usage stays constant. Conversely, a volume might be nearly full while recent I/O activity is low.

### 5.2. Calculating Read/Write Rate from Deltas

Suppose `BLOCK I/O` records:

- First sample: Read 200 MB, Write 80 MB.
- Sample 10 seconds later: Read 260 MB, Write 110 MB.

Then:

~~~text
Read rate  = (260 - 200) MB / 10 s = 6 MB/s
Write rate = (110 - 80) MB / 10 s = 3 MB/s
~~~

This is the average rate over the measurement window, not peak IOPS or latency. For IOPS, you need operation counts; for latency, you need metrics at the block device or storage system layer.

### 5.3. Not All Storage Is Represented Equally

Containers can write to the writable layer, named volumes, bind mounts, or other storage drivers. Block I/O figures depend on the kernel, cgroup controller, filesystem, storage driver, and how the runtime attributes I/O.

Some environments or storage types may not report identical counters. Docker Desktop also involves a Linux VM layer and host filesystem sharing; metrics inside the VM do not necessarily match physical disk counters on Windows or macOS.

For deeper analysis, pair `docker stats` with `iostat`, host metrics, volume driver metrics, or storage system telemetry. Never infer latency or IOPS from `BLOCK I/O` alone.

## 6. PIDS: Container Process/Task Count

The `PIDS` column displays the number of processes/tasks accounted inside the container. On Linux, this figure can include threads, not just processes shown in a basic process list.

Example:

~~~text
NAME       PIDS
api        28
worker     96
database   42
~~~

High `PIDS` may result from multiple workers, thread pools, or child processes. It is not the number of active requests and does not directly indicate CPU usage.

If `PIDS` climbs continuously, investigate process/thread leaks, unbounded worker pools, or unreaped child processes. Compare against the configured PID limit:

~~~bash
docker inspect --format 'PidsLimit={{.HostConfig.PidsLimit}}' worker
~~~

On Linux cgroup v2, `pids.current` and `pids.max` provide the current task count and limit for the corresponding cgroup. A value of `0` or unset in Docker configuration does not mean there is no constraint enforced by a parent cgroup.

## 7. Sampling and Calculating Rates Properly

CPU %, memory usage, network I/O, and block I/O are measured differently. Distinguish them:

| Column | Nature | Multiple Samples Needed? |
|---|---|---|
| CPU % | Utilization derived from CPU time deltas | Docker computes from consecutive samples; watch over time to spot trends |
| Memory | Usage at sampling time | One sample shows current state; multiple samples show trends |
| NET I/O | Cumulative RX/TX bytes | Yes, if calculating transfer rates |
| BLOCK I/O | Cumulative read/write bytes | Yes, if calculating I/O rates |
| PIDS | Current task count | Yes, if tracking growth or drops |

### 7.1. Choosing an Appropriate Sampling Interval

Example of continuous monitoring:

~~~bash
docker stats api
~~~

To record periodic snapshots on a schedule, run single-snapshot mode from your monitoring system:

~~~bash
docker stats --no-stream api
~~~

Match the sampling interval to the goal:

- A few seconds to catch bursts or observe interactively.
- Tens of seconds or a few minutes for short-term trends.
- Longer intervals for baseline tracking, keeping in mind short spikes may be missed.

In production, use a metrics system with timestamps and retention rather than relying on an open terminal window.

### 7.2. Network and Block I/O Rate Formula

For cumulative byte counters:

~~~text
Rate (bytes/second) = (counter_2 - counter_1) / (time_2 - time_1)
~~~

Convert to MiB/s:

~~~text
MiB/s = Rate (bytes/second) / 1,048,576
~~~

Ensure both samples come from the same container instance and the same metric. If the container restarted or was recreated between samples, mark the series as interrupted and establish a new baseline.

### 7.3. Counter Resets and Container Lifecycle

`NET I/O` and `BLOCK I/O` counters belong to the container/runtime statistics lifecycle. When a container is removed and recreated, the new ID starts counters from zero. Tracking only by container name can confuse a new instance with an old one.

When storing metrics, attach container ID, service name, image digest, host, and timestamp. Container names can be reused; IDs distinguish individual instance lifecycles.

## 8. Customizing Output with `--format`

Docker supports Go templates to display only selected columns. Example:

~~~bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}"
~~~

A compact format:

~~~bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"
~~~

Common placeholders:

| Placeholder | Content |
|---|---|
| `{{.Container}}` | Container ID or identifier |
| `{{.Name}}` | Container name |
| `{{.ID}}` | Container ID |
| `{{.CPUPerc}}` | CPU percentage |
| `{{.MemUsage}}` | Memory usage and limit |
| `{{.MemPerc}}` | Memory percentage |
| `{{.NetIO}}` | Network I/O |
| `{{.BlockIO}}` | Block I/O |
| `{{.PIDs}}` | Process/task count |

Exact formatting depends on the Docker CLI version. You can use `docker stats --format '{{json .}}' --no-stream` to emit JSON objects per container if supported by your CLI version. Check `docker stats --help` when writing automated scripts.

### 8.1. Using Structured Output for Automation

Table output is convenient for humans, but poor for parsing because units and whitespace can change. For automation, prefer JSON output or pull metrics from the Docker API or a Prometheus exporter with an explicit schema.

Never write parsers that depend on fixed column offsets or strings like `MB` or `MiB` when raw numeric values with explicit units are available.

### 8.2. Monitoring Multiple Containers

You can watch all running containers:

~~~bash
docker stats
~~~

Or filter the container list first and pass specific names or IDs. When one host runs multiple projects, tag service, project, and environment so you know which container belongs to which workload.

## 9. Using `docker compose stats`

For applications managed by Compose, you can run:

~~~bash
docker compose stats
~~~

This displays resource statistics for containers belonging to the Compose project. You can target specific services or pass options supported by your Compose version, such as single-snapshot or formatted output.

Example:

~~~bash
docker compose stats api database
~~~

If you need to inspect underlying containers, list their names/IDs with:

~~~bash
docker compose ps
~~~

Then pass the specific container ID or name to `docker stats`. This helps when a service is scaled across multiple replicas or when containers have been recreated.

Do not confuse a Compose service name with a container ID. A scaled service has multiple containers, each with its own resource usage.

## 10. Comparing Usage Against Configured Limits

`docker stats` displays usage and some associated limits, but to verify exact configuration, inspect both `docker inspect` and cgroups.

### 10.1. Viewing CPU Limits

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} CpuShares={{.HostConfig.CpuShares}} CpusetCpus={{.HostConfig.CpusetCpus}}' api
~~~

These fields reflect the CPU settings stored in Docker. Unset or zero values carry specific meanings per field; cross-check with runtime and host cgroup configuration.

### 10.2. Viewing Memory and Swap Limits

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} MemoryReservation={{.HostConfig.MemoryReservation}}' api
~~~

In Docker, `MemorySwap` generally represents the combined limit for memory plus swap, not swap alone. To evaluate memory pressure, also inspect `memory.current`, `memory.max`, and `memory.events` on cgroup v2, or their cgroup v1 equivalents.

### 10.3. Viewing PID Limits

~~~bash
docker inspect --format 'PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

On cgroup v2, compare with:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

The cgroup path visible from inside a container can differ due to cgroup namespaces and mounts. If inaccessible inside, a Linux host operator can locate the PID and its cgroup path to read the actual files.

### 10.4. Verifying cgroup v2

Common files:

| Controller | Usage or Counters | Limits or Controls |
|---|---|---|
| CPU | `cpu.stat` | `cpu.max`, `cpu.weight`, `cpuset.cpus` |
| Memory | `memory.current`, `memory.stat`, `memory.events` | `memory.max`, `memory.high`, `memory.swap.max` |
| PIDs | `pids.current` | `pids.max` |
| I/O | `io.stat` | `io.max`, I/O weights if enabled |

Not every host runs cgroup v2. Cgroup v1 uses different directory layouts and filenames. If a container does not see expected cgroup files, do not assume Docker failed to apply limits; verify the cgroup version and hierarchy path.

## 11. Limitations of `docker stats`

`docker stats` is helpful for quick checks, but it is not a full observability system.

It does not directly provide:

- Detailed CPU throttling metrics across all versions.
- Full memory breakdown across heap, native memory, page cache, and `tmpfs`.
- Network latency, packet loss, retransmissions, or DNS timing.
- Block I/O latency, queue depth, or complete IOPS.
- Per-request latency, throughput, and error rates.
- Dependency details like database query times or cache hit ratios.
- Long-term history without an external metrics collection and storage system.

Additionally:

- Numbers depend on the kernel, cgroup version, Docker Engine, and OS.
- Docker Desktop adds a Linux VM layer for Linux containers.
- Container restarts or recreations reset cumulative counters.
- Different tools use different memory accounting formulas.
- Multi-network containers or `host` network mode may have different network accounting semantics.
- I/O across volumes, overlay filesystems, and storage drivers may be attributed differently.

Use `docker stats` to spot symptoms and guide investigations, then switch to specialized tools at the right layer.

## 12. Combining with Other Observation Tools

### 12.1. `docker inspect`

Used to inspect configuration, state, restart counts, `OOMKilled`, networking, and mounts. Example:

~~~bash
docker inspect --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' api
~~~

Inspect reflects container metadata; it does not replace time-series metrics.

### 12.2. `docker top`

~~~bash
docker top api
~~~

Used to view running processes inside the container. When CPU is high, you can identify active processes and narrow down the application or thread. Output does not replace a profiler.

### 12.3. `docker logs`

~~~bash
docker logs --since 10m --tail 200 api
~~~

Logs help correlate spikes in CPU or memory with incoming requests, errors, retries, garbage collection, or background jobs. Never log secrets or sensitive data.

### 12.4. Linux Host Tools

Depending on need, you can use:

- `top` or `htop` to view processes and CPU/memory.
- `iostat` to inspect block device throughput, IOPS, and wait times.
- `vmstat` to inspect memory, swap, runnable processes, and I/O wait.
- `ss` to examine sockets and connections.
- cgroup files to read usage, limits, and events.
- Prometheus and appropriate exporters to store metrics over time.

Not every tool is installed in runtime images. Run diagnostic tools on the host or in a separate debug container rather than adding debug packages to production images.

### 12.5. Dashboards and Alerts

In production, collect metrics periodically and label them by service, environment, host, container ID, and image version. Alerts should trigger on sustained threshold breaches over time rather than single-sample spikes.

Example signals to monitor:

- Sustained high CPU usage accompanied by throttling and rising latency.
- Memory approaching the limit across multiple samples or OOM events occurring.
- Abnormal NET I/O spikes alongside request rates or egress traffic.
- Rising BLOCK I/O alongside storage latency.
- Steadily increasing PIDS or values approaching `pids.max`.
- Container restarts or health status transitioning to `unhealthy`.

Thresholds must be tuned to each workload's baseline and SLOs. Do not apply a single static CPU or memory threshold across all services.

## 13. Column-by-Column Investigation Workflow

When a container shows abnormal behavior, proceed in order:

1. Identify the exact container ID, service, and timestamp.
2. Collect multiple `docker stats` samples to observe trends.
3. Check container state, restart count, and `OOMKilled` via `inspect`.
4. Pinpoint which column is abnormal: CPU, memory, NET I/O, BLOCK I/O, or PIDS.
5. Verify configured limits and corresponding cgroup counters.
6. Correlate with logs, process lists, and application metrics.
7. Check host metrics to detect machine-wide contention or exhaustion.
8. Isolate root cause across application, dependency, storage, network, or sizing.
9. Change one parameter deliberately and re-measure.
10. Record samples, time intervals, units, and container IDs.

### 13.1. High CPU

- Monitor CPU % across multiple samples.
- Check quota and throttling counters.
- Identify processes with `docker top`.
- Correlate with request rate, queues, and latency.
- Use a profiler or trace if needed to pinpoint CPU-intensive code paths.

### 13.2. High Memory

- Check `MEM USAGE / LIMIT` and its trajectory.
- Inspect `OOMKilled`, restart count, and memory events.
- Distinguish heap, native memory, page cache, and `tmpfs`.
- Review concurrency, caching policies, and temporary files.
- Never raise memory limits before understanding the root cause.

### 13.3. Abnormally High or Low Network I/O

- Calculate RX/TX rates from two samples.
- Compare against request rate and payload sizes.
- Inspect network mode, interfaces, and service dependencies.
- Examine sockets, timeouts, retransmissions, and error rates with appropriate tools.

### 13.4. High Block I/O

- Calculate read/write rates from deltas.
- Identify I/O-heavy workloads.
- Check storage latency, IOPS, and queue depth on the host.
- Distinguish I/O bytes from volume disk consumption.
- Check database checkpoints, log flushes, cache misses, or batch jobs.

### 13.5. Rising PIDS

- Compare task counts over time.
- Check `pids.max`.
- Inspect the process tree and thread pools.
- Look for unreaped child processes or thread leaks.

## 14. Practice Lab: Observing CPU, Memory, and I/O

This lab creates temporary containers to observe different columns. Commands may consume resources briefly; run in a test environment and clean up afterward.

### 14.1. Create a CPU-Load Container

~~~bash
docker run -d \
  --name stats-cpu \
  --cpus=0.5 \
  --memory=256m \
  alpine:3.20 \
  sh -c 'while :; do :; done'
~~~

Observe:

~~~bash
docker stats stats-cpu
~~~

CPU % should approach half of one logical CPU due to the 0.5-core quota. Exact values depend on the host and sampling timing.

### 14.2. Create a Memory-Using Container

Use Python to allocate memory and keep the process alive:

~~~bash
docker run -d \
  --name stats-memory \
  --memory=256m \
  python:3.12-slim \
  python -c "import time; data=bytearray(128*1024*1024); time.sleep(600)"
~~~

Observe:

~~~bash
docker stats stats-memory
~~~

Memory usage rises once the process allocates and touches memory pages. Not all requested bytes are necessarily accounted immediately at the exact same instant if the OS uses lazy allocation.

### 14.3. Generate Block I/O

~~~bash
docker run -d \
  --name stats-block \
  --memory=256m \
  alpine:3.20 \
  sh -c 'dd if=/dev/zero of=/tmp/sample.bin bs=1M count=64 conv=fsync; sleep 600'
~~~

This writes a file inside the container filesystem and sleeps. Observe:

~~~bash
docker stats stats-block
~~~

`BLOCK I/O` increases while the file is being written. Exact numbers depend on the storage driver, filesystem, caching, and host. After `dd` completes, the counter retains total bytes written; it is not the current write rate.

### 14.4. Generate Network I/O Between Two Containers

Create a lab network:

~~~bash
docker network create stats-net
~~~

Run a web server:

~~~bash
docker run -d \
  --name stats-web \
  --network stats-net \
  nginx:alpine
~~~

Run a client sending multiple requests:

~~~bash
docker run -d \
  --name stats-client \
  --network stats-net \
  alpine:3.20 \
  sh -c 'i=0; while [ "$i" -lt 1000 ]; do wget -qO- http://stats-web/ >/dev/null; i=$((i+1)); done; sleep 600'
~~~

Observe both containers:

~~~bash
docker stats stats-web stats-client
~~~

The client generates TX/RX traffic while the web server receives requests and sends responses. `NET I/O` shows cumulative bytes, so observe changes across samples if estimating transfer rate.

### 14.5. View All Lab Containers and Clean Up

~~~bash
docker stats --no-stream stats-cpu stats-memory stats-block stats-web stats-client
~~~

Clean up containers and network:

~~~bash
docker rm -f stats-cpu stats-memory stats-block stats-web stats-client
docker network rm stats-net
~~~

If any container creation command fails, verify container state before retrying to avoid name collisions with leftover lab containers.

## 15. Common Mistakes When Reading `docker stats`

**Treating NET I/O as MB/s.** It is cumulative bytes; divide the delta by elapsed time to get a rate.

**Treating BLOCK I/O as volume size.** It is bytes read/written through block devices, not stored file size.

**Assuming CPU % cannot exceed 100%.** A container can utilize multiple logical CPUs simultaneously; CPU % can exceed 100%.

**Assuming high CPU % always indicates an error.** CPU-bound workloads can legitimately consume high CPU. Cross-check latency, throughput, and throttling.

**Treating memory limit as pre-allocated RAM.** Limit is a cgroup ceiling, not a reservation or active usage.

**Assuming `docker stats` memory always equals `memory.current`.** The Docker CLI may subtract reclaimable cache on Linux; other tools calculate memory differently.

**Missing stopped containers.** By default, `stats` focuses on running containers; pass `--all` to see a broader list.

**Computing rates across two different container instances.** Recreation resets counters. Always verify container IDs.

**Drawing conclusions from a single sample.** One sample misses trends, bursts, and duration of an issue.

**Assuming stats reports I/O latency.** `BLOCK I/O` shows read/write bytes, not wait times. Use specialized storage metrics to analyze latency.

**Parsing table output in scripts.** Units and formatting can vary. Prefer JSON or schema-defined APIs.

**Comparing Linux and Windows container figures without accounting for calculation differences.** Memory and I/O accounting depend on the platform. Always note the OS and runtime environment.

## 16. `docker stats` Usage Checklist

- [ ] Identified the exact container ID, name, and service.
- [ ] Distinguished streaming mode from `--no-stream`.
- [ ] Understood that CPU % is computed across time intervals and can exceed 100%.
- [ ] Distinguished CPU usage from quota, weight, and cpuset.
- [ ] Understood that `MEM USAGE / LIMIT` is usage against the displayed denominator, not pre-allocated RAM.
- [ ] Accounted for Linux cache adjustments and Windows differences in Docker CLI output.
- [ ] Distinguished cumulative `NET I/O` RX/TX from bandwidth.
- [ ] Distinguished `BLOCK I/O` read/write bytes from volume size and latency.
- [ ] Understood that `PIDS` can include threads/tasks and is not a request count.
- [ ] Collected multiple samples when calculating rates or tracking trends.
- [ ] Verified container IDs when counters reset due to recreation.
- [ ] Used `--format` or JSON appropriately for automation.
- [ ] Cross-checked configured limits with `docker inspect`.
- [ ] Used cgroup metrics when detailed verification is required.
- [ ] Combined `stats` with `logs`, `top`, `inspect`, and application metrics.
- [ ] Accounted for differences across Linux, Windows, and Docker Desktop.
- [ ] Cleaned up lab containers and networks after practice.

## 17. Conclusion

`docker stats` is a quick tool for observing a container's CPU, memory, network I/O, block I/O, and process/task counts. CPU % is derived from counter deltas over time and can exceed 100% when a container uses multiple logical CPUs. Memory usage is a point-in-time measurement that must be interpreted alongside the displayed limit, cache accounting, and cgroups. `NET I/O` and `BLOCK I/O` are cumulative received/transmitted or read/write byte counters, not current transfer rates, volume usage, or latency.

To investigate accurately, collect multiple samples, track exact container IDs, compute deltas for cumulative counters, and compare usage against configured limits. Use `docker inspect` and cgroup files when deeper verification is required, and combine logs, processes, application metrics, and host metrics. When each column is properly understood, `docker stats` surfaces anomalies early and guides investigations without confusing live measurements with resource limits.
