# Measuring the Impact of CPU, Memory, and I/O Limits in an Isolated Environment

When deploying a service inside a container, we can cap how much CPU a process may use, maximum memory, and disk read/write rates. These limits allow multiple workloads to share one host without letting a single workload consume all resources. However, setting limits is only the configuration step. To understand how limits affect throughput, latency, and stability, we must measure under comparable conditions.

This lab constructs a controlled experiment: running the same workload in a baseline configuration, applying CPU, memory, and I/O limits one at a time, and then combining limits to observe how bottlenecks shift. The material lies within the integrated practice scope of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, connecting CPU mechanisms, memory hierarchy, storage devices, operating systems, and isolated environments.

After this lesson, learners will be able to:

- Explain how CPU, memory, and I/O limits affect processes inside a container.
- Design measurements with a baseline configuration while changing one factor at a time.
- Collect throughput, latency, resource utilization, and throttling/OOM counters.
- Interpret results to identify which resource limits the workload and propose suitable configurations.

## 1. Isolated Environments and Resource Limits

Containers typically use namespaces to provide isolated views of processes, networking, mounts, and certain system resources. Resource limiting and accounting on Linux normally rely on **cgroups**. Containers still share the host's kernel; therefore, a container is not a separate computer with dedicated physical CPU, RAM, or devices.

The three limit groups in this lesson act differently:

| Resource | Common mechanism | Effect to observe |
|---|---|---|
| CPU | Quota/period, e.g. Docker `--cpus`; cgroup v2 represents via `cpu.max` | Processes can be throttled when exhausting quota within a period. Throughput drops or latency rises when the workload needs more CPU than granted. |
| Memory | Hard limit, e.g. Docker `--memory`; cgroup v2 uses `memory.max` | The kernel may reclaim cache, apply allocation pressure, or invoke the OOM killer when exceeding the limit. Processes may slow down, fail, or be terminated. |
| Block I/O | Bandwidth/IOPS limits per device, e.g. Docker `--device-read-bps` and `--device-write-bps`; cgroup v2 uses `io.max` | Read/write requests wait longer when hitting the ceiling. Throughput may be capped and I/O latency rises. |

Not every option imposes an absolute ceiling. For instance, `--cpu-shares` and `--blkio-weight` are relative sharing weights under contention; they are not equivalent to a fixed CPU quota or I/O bandwidth limit. When designing an experiment, explicitly document which type of limit is being tested.

## 2. Selecting Measurement Metrics

A single number rarely describes performance completely. Choose metrics suited to the workload's objective and record both application outcomes and resource states.

| Category | Application metrics | System metrics supporting explanation |
|---|---|---|
| CPU | Tasks/sec, completed operations, processing time, and p95 latency | CPU usage, throttled periods count, and throttled duration |
| Memory | Processing time, failed tasks, latency under load | Current/peak memory, page faults, `high`, `max`, `oom`, `oom_kill` events |
| I/O | MB/s, IOPS, completion time, and p50/p95/p99 latency | Bytes read/written, read/write ops, queue depth, and device busy ratio |

Two useful comparisons:

- **Throughput reduction** = `(1 - limited_throughput / baseline_throughput) × 100%`.
- **Latency increase factor** = `limited_latency / baseline_latency`, at the same percentile such as p95.

For example, if throughput drops from 400 to 300 requests/sec, the reduction is 25%. If p95 latency increases from 40 ms to 60 ms, the increase factor is 1.5x. Always compare identical workloads, identical data sizes, and identical metric definitions.

## 3. Designing a Controlled Experiment

Before running, state a specific question. For example: "When limiting the container to one CPU, how much does a compute workload's throughput drop?" or "How does a 10 MB/s disk write cap affect p95 latency?". A clear question helps select the right metrics and avoid collecting irrelevant data.

Follow this sequence:

1. **Baseline configuration:** run the workload without the limit under investigation. Record host configuration, tool versions, input data, and results.
2. **Change one factor:** apply only the CPU, memory, or I/O limit; keep all other conditions identical to baseline.
3. **Repeat:** run each configuration at least three times after a warm-up run if the workload has caches or startup overhead. Use the median to reduce random noise; retain anomalous runs for investigation.
4. **Combine limits:** after understanding each factor individually, run combined configurations to observe interactions between CPU, memory, and I/O.
5. **Check the host:** record host load throughout measurement. If other workloads contend for resources, results may reflect background load rather than the tested limit.

Keep thread counts, data sizes, algorithms, run durations, and program versions identical across runs. Where possible, alternate configuration order across trials to reduce drift from CPU thermals, caches, or rising background load. Do not run disk write benchmarks on important data; use a dedicated test directory.

## 4. Practicing with Containers

The examples below use Docker on a Linux host and a lab image with `stress-ng`, `fio`, and observation utilities installed. Replace `my-lab-image` with an actual image containing those tools. Commands use Bash syntax; on Docker Desktop or other setups, bind mount paths and block devices may differ.

### 4.1. Measuring the impact of CPU limits

`--cpus=1.0` limits the container to the equivalent of one CPU over time. The workload below spawns four compute workers so quota distribution can be observed.

```bash
docker run --rm --name cpu-limited --cpus=1.0 --memory=1g --memory-swap=1g my-lab-image stress-ng --cpu 4 --timeout 60s --metrics-brief
```

Re-run the same command omitting `--cpus=1.0` for the baseline; keep the memory limit identical in both runs. Compare completed operations, runtime, and throttling info. Removing all limits at once would make it impossible to tell which change caused the difference.

While the container is running, open another terminal and run:

```bash
docker stats cpu-limited
docker exec cpu-limited sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

On cgroup v2 systems, `cpu.max` shows quota and period; `cpu.stat` contains counters such as `nr_periods`, `nr_throttled`, and `throttled_usec`. If `nr_throttled` rises while the workload saturates CPU, that indicates the quota is throttling execution time. Filenames and locations can differ on cgroup v1 or when controllers are not fully mounted into the container.

### 4.2. Measuring the impact of memory limits

`--memory` sets the container's memory ceiling. You can use a fixed-size memory allocation workload to compare two ceilings. The example below sets a 512 MiB ceiling and asks one worker to allocate 384 MiB:

```bash
docker run --rm --name memory-limited --memory=512m --memory-swap=512m my-lab-image stress-ng --vm 1 --vm-bytes 384M --timeout 60s --metrics-brief
```

`--memory-swap` matches `--memory` in this example so no extra swap space is granted to the container on Docker Linux. Re-run with a higher memory ceiling to compare. When testing limit exceedance, lower the ceiling in a dedicated test container and accept that the process may be killed by the OOM killer. Never run OOM-inducing tests on production or user-facing hosts.

Observe while running:

```bash
docker stats memory-limited
docker exec memory-limited sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.peak; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.events'
```

`memory.current` is current memory usage, `memory.peak` records peak usage if exposed by the kernel, and `memory.max` is the hard ceiling on cgroup v2. In `memory.events`, counters `high`, `max`, `oom`, and `oom_kill` distinguish memory pressure from actual process termination. Memory shown by `docker stats` may account for cache differently depending on the platform; always use the same measurement source when comparing.

### 4.3. Measuring the impact of I/O limits

I/O measurement requires a test directory residing on the block device you want to inspect. On a Linux host, identify the backing device for that directory:

```bash
mkdir -p ./data
findmnt -no SOURCE --target ./data
lsblk -o NAME,TYPE,SIZE,MOUNTPOINTS
```

In the Docker command below, replace `/dev/sdX` with the appropriate block device on the host. `--device-write-bps` sets a write rate limit; the `fio` workload writes to a test file inside the bind-mounted directory:

```bash
docker run --rm --name io-limited --device-write-bps /dev/sdX:10mb --mount type=bind,src="$PWD/data",dst=/data my-lab-image fio --name=randwrite --filename=/data/fio-test.bin --size=512M --rw=randwrite --bs=4k --ioengine=libaio --iodepth=16 --direct=1 --time_based --runtime=60 --group_reporting
```

Re-run the same workload without `--device-write-bps` to capture baseline results. Compare write bandwidth, IOPS, and latency. To examine reads, switch the workload to `--rw=randread` and use `--device-read-bps`. Both limits can be set when testing mixed workloads.

Per-device limits are meaningful only when the data path actually traverses the specified device and the storage stack supports that throttling mechanism. With overlay filesystems, network storage, Docker Desktop, or certain virtual devices, results may differ from expectations. Check the directory's backing device and verify I/O counters change. `fio-test.bin` is test data; remove it afterward if no longer needed.

### 4.4. Observing cgroups and application outcomes

While each container runs, record metrics from `docker stats` and the benchmark tool. On cgroup v2, useful files include:

| File | Meaning |
|---|---|
| `cpu.max`, `cpu.stat` | CPU quota and throttling statistics |
| `memory.current`, `memory.max`, `memory.events` | Memory usage, limit, and pressure/OOM events |
| `io.stat` | Bytes and read/write operation counts per device |

You can read `io.stat` while the container runs using `docker exec <container-name> cat /sys/fs/cgroup/io.stat`. Correlate cgroup counters with workload results: resource counters explain why throughput or latency changed, while the benchmark quantifies how strongly that change affected actual work.

## 5. Interpreting Results

**CPU:** if throughput drops under a quota and `nr_throttled` rises, the workload is likely CPU-limited. If CPU usage is low and there is no throttling, the cause may lie in I/O wait, synchronization locks, input data, or another resource. Never conclude CPU is the bottleneck solely from utilization percentage.

**Memory:** if `memory.current` approaches `memory.max` and `high` or `max` counters rise, processing time can increase as the kernel reclaims memory or processes stall on allocations. If `oom` or `oom_kill` increments, verify whether the process and workload were terminated. An OOM-killed run has no valid throughput comparable to a normally completed run.

**I/O:** when write bandwidth nears the limit and latency climbs, the I/O cap is likely governing the workload. If bandwidth is well below the ceiling yet latency stays high, inspect queues, block size, I/O depth, caches, filesystem, and device load. High device busyness must also be read alongside IOPS and latency; a single metric alone cannot pinpoint the cause.

**When combined:** one limit can expose another bottleneck. For example, reducing memory can increase disk reads due to a smaller cache; an I/O limit then spikes latency. CPU utilization may drop because processes spend time waiting on I/O. Therefore, use single-factor measurements to explain combined results, then validate hypotheses with a deliberate configuration change.

## 6. Recording and Reporting

A results table should capture configuration, run count, and metrics with units. The template below can be used directly in reports:

| Configuration | Tested limit | Throughput (ops/s or IOPS) | p95 latency (ms) | CPU throttling | Peak memory | OOM | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| Baseline | No tested limit applied |  |  |  |  |  |  |
| CPU | 1 CPU |  |  |  |  |  |  |
| Memory | 512 MiB |  |  |  |  |  |  |
| I/O | Write 10 MB/s |  |  |  |  |  |  |
| Combined | CPU, memory, and I/O |  |  |  |  |  |  |

In your commentary, answer three questions: which limit altered results the most; which system evidence supports that conclusion; and which configuration meets performance targets with acceptable resource consumption. If a run fails, document the error and exclude it from averages of successful runs.

## 7. Common Biases and Pitfalls

- **Changing multiple parameters at once:** makes attributing cause impossible. Measure each limit individually before combining.
- **Confusing weights with hard limits:** CPU shares or I/O weights only divide capacity proportionally under contention; quotas and bandwidth caps impose concrete ceilings.
- **Limiting the wrong I/O device:** the bind-mount path may reside on a different device than the throttled one. Verify with `findmnt` and `lsblk`.
- **Ignoring caches:** filesystem and device caches can cause read/write metrics to diverge from physical media access. Keep modes consistent and state whether direct I/O was used.
- **Failing to monitor background load:** other processes, backup jobs, updates, or VM host activity can cause fluctuations.
- **Reading a single sample:** instantaneous samples are noisy. Repeat runs, use identical measurement windows, and report median plus dispersion when needed.
- **Treating containers as independent machines:** containers still share the host kernel and physical hardware. Cgroup limits do not eliminate background load or hardware effects.

## 8. Self-Check Questions

1. Why must a baseline configuration be run before applying CPU, memory, or I/O limits?
2. How does `--cpus=1.0` differ from `--cpu-shares` when a host runs multiple active containers?
3. Which counters in `memory.events` indicate a container encountered OOM?
4. Why does an I/O write limit fail to produce reliable results if the test file resides on another device?
5. A workload shows low CPU usage yet high latency. Which metrics would you inspect to determine whether it is waiting on memory, I/O, or synchronization locks?

When evaluating an isolated environment, tie configuration limits directly to actual application metrics. An appropriate limit ensures the workload runs stably within its throughput and latency goals while keeping host resource consumption under control.
