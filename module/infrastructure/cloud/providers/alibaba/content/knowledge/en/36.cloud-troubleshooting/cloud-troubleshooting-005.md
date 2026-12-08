# ECS Out of CPU, Memory, or Disk Capacity

## 1. Context and Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, from accounts and RAM to VPC, Elastic Compute Service (ECS), OSS, databases, containers, serverless, events, and monitoring. When a Spring Boot application deployed on ECS suddenly slows down, times out, or fails to start, three early checks are **CPU saturation, memory pressure, and exhausted storage capacity**. However, those symptoms can also stem from **slow disk I/O, inode exhaustion, depleted CPU credits, or application-layer bugs**.

The right fix is never to blindly restart or buy a larger machine. A restart may temporarily mask a memory leak; deleting logs carelessly can destroy evidence; resizing a cloud disk without extending the partition/filesystem leaves the OS reporting full; and 100% CPU is not necessarily the initial trigger of the incident.

After this lesson, learners can:

1. Classify symptoms across **CPU, load average, RAM/OOM, disk space, inodes, and disk IOPS/latency**.
2. Verify exact **account, region, instance, OS, billing method, disk ID**, and state before acting.
3. Use **ECS console, CloudMonitor, self-service diagnostics, and Linux/Windows tools** to gather evidence.
4. Distinguish emergency mitigation to restore SLOs from fixing the **root cause**.
5. Determine when to upgrade instance type, resize disks, tune JVM, shed load, or scale horizontally.
6. Safely handle **OOM killer, depleted t5/t6 CPU credits, full inodes, deleted-but-open files, and disk I/O saturation**.
7. Write a runbook with **go/no-go gates, snapshots, rollback, post-fix observation**, and long-term alerting.

This lesson belongs to the **Troubleshooting** chapter and focuses on ECS running **Linux** (primary) and **Windows Server** (dedicated section). Illustrative commands assume proper authorization; commands that modify data or cause disruption are separated from read-only commands. Instance names, timestamps, and thresholds are **learning examples**, not live production systems.

## 2. Troubleshooting Principles: Service First, Evidence First, Controlled Changes

### 2.1. Six-Step Workflow

~~~mermaid
flowchart TD
    A["CPU / RAM / disk alert or business failure"]
    B["Identify account, region, ECS ID, and impact scope"]
    C["Correlate metrics + logs + system events"]
    D{"Primary bottleneck?"}
    CPU["CPU / credits / threads"]
    MEM["Memory / OOM / swap"]
    DISK["Space / inodes / deleted-open files"]
    IO["IOPS / latency / throughput"]
    FIX["Shed load or remediate per runbook"]
    VERIFY["Verify SLIs, resources, data, and cost"]
    A --> B --> C --> D
    D --> CPU --> FIX
    D --> MEM --> FIX
    D --> DISK --> FIX
    D --> IO --> FIX
    FIX --> VERIFY
~~~

**Step 1 — Scope the impact.** Ask which APIs fail, how many users are affected, how long it has lasted, and whether replicas/ALB/Auto Scaling exist or only one ECS. Identify recent changes: deploys, batch jobs, configs, backups, crons, campaigns, or instance type changes.

**Step 2 — Verify target resource.** ECS instances can exist across multiple accounts/regions with distinct IDs. Cross-check resource ID, app name, VPC, zone, OS, and owner against change/incident records.

**Step 3 — Collect timestamped evidence.** Record UTC or local time with offset; save pre-incident and during-incident metrics, app/kernel logs, system events, and changed configs. Gather evidence **before** restarting, killing processes, or deleting files.

**Step 4 — Use the least destructive action.** Pausing a batch job may stop a CPU spike without rebooting ECS. When disk is full, identify safe files to archive/remove and take a snapshot before risky operations.

**Step 5 — Consider capacity changes.** Upgrading instance type requires stop/restart depending on billing mode; resizing a disk has two steps across cloud and OS; scaling horizontally requires ALB/ASG and stateless apps or durable external state.

**Step 6 — Post-verification.** Close the incident only when metrics return to bounds, APIs/business flows recover, OOM/ENOSPC errors cease, data is accurate, and recurrence prevention is planned.

### 2.2. Actions Requiring Approval

| Action | Risk | Minimum Prerequisites |
| --- | --- | --- |
| Reading `top`, `free`, `df`, CloudMonitor | Low, though can add minor load | Exact ECS, read permissions, avoid overly heavy scans |
| Taking a cloud disk snapshot | Increases cost; consider data consistency | Exact disk, data type, and retention |
| Stopping batch/shedding traffic | Alters latency and processing order | Owner approval, queue/checkpoint, and SLIs |
| Restarting Java application | Drops in-flight requests, potential disruption | Drain backend, verify transaction state |
| Killing process or force-rebooting ECS | Risk of data and evidence loss | Escalation, verified PID, and recovery plan |
| Cleaning up files/logs in production | Deleted data unrecoverable without backup | Inventory, retention, owner, and absolute target path |
| Resizing cloud disk/partition/filesystem | Risk of wrong device or data loss | Snapshot, exact device/partition, kernel/FS conditions |
| Changing instance type | Requires stop/restart, changes cost and possibly device names | Capacity/compatibility, maintenance window, HA/rollback |

**Never run** `rm -rf` on unverified directories, `mkfs` on disks holding data, `kill -9` on guessed PIDs, `drop_caches` to "free RAM," or force-reboots solely because a dashboard hits 90%.

## 3. Identifying Symptoms and Avoiding Misdiagnosis

### 3.1. Quick Classification Table

| Symptom | Key Data Sources | Distinguish From |
| --- | --- | --- |
| Sustained 90–100% CPU | CloudMonitor CPU, `top`/`pidstat`, process CPU | High `load average` caused solely by I/O wait |
| t5/t6 CPU refuses to climb under demand | CPU credit balance/mode, baseline | Idle application or network bottleneck |
| High `load average`, high `wa` | `top`, `vmstat`, `iostat`, D-state tasks | User-space CPU saturation |
| RAM nearly exhausted, swap rising, JVM slow | `free -h`, `vmstat`, `ps`, GC metrics | Reclaimable Linux page cache |
| Java vanishes, kernel logs `Killed process` | Kernel journal, `OOMKilled`, service logs | App exiting on its own from config error |
| `No space left on device` | `df -hT`, `df -i`, mount points | Low disk IOPS despite free capacity |
| `df` 100% yet `du` shows far less | `lsof +L1`, mounts, filesystem reserved blocks | "Files disappeared so disk must be free" |
| Plenty of disk space yet writes crawl | `iostat -xz`, throughput, latency, disk limits | Full capacity |
| Out of space after resizing cloud disk | `lsblk -f`, `df -hT`, partitions/LVM | No effect yet because OS has not extended |
| SSH/RDP cannot connect | ECS instance status/events, console VNC/Workbench | Could also be SG, network, or SSH/RDP service |

Thresholds like **80% CPU** or **90% disk** are only suggested warning signs. 90% CPU for 30 seconds may be benign if requests meet SLO, whereas sustained 75% CPU with rising latency may already be severe.

### 3.2. Difference Between CPU %, Load Average, and I/O Wait

**CPU utilization** measures busy CPU time; **load average** on Linux typically reflects runnable tasks plus tasks in uninterruptible I/O wait. A **4-vCPU** ECS with load average `8` does not necessarily burn 800% CPU; many processes may sit in **D state** waiting on disk.

In `top`, inspect these fields:

- `us`: CPU time running user-space code, e.g., Java, database, compression.
- `sy`: time executing kernel/system calls.
- `wa`: CPU idle while I/O waits; spikes suggest a storage bottleneck.
- `si`: soft IRQ, potentially tied to network traffic.
- `id`: idle time.

**Do not sum %CPU across all processes and compare directly to 100% of one logical CPU**: depending on tool display mode, multithreaded processes can exceed 100%, and ECS instances have multiple vCPUs. Compare against total vCPUs and the active display mode.

## 4. Inspecting the Exact ECS in Alibaba Cloud

### 4.1. How ECS Console and CloudMonitor Differ

Navigate **ECS console → Instances**, select **region/resource group**, locate the exact instance ID, and inspect **Monitoring/Details, Instance Status, System Events, and Disks**. Menu labels can vary by UI version.

| Source | Best For Observing | Limitations |
| --- | --- | --- |
| ECS basic monitoring | Infrastructure-level CPU, network, and basic metrics | May lack guest OS RAM and filesystem utilization |
| CloudMonitor Host Monitoring | Agent-collected CPU, **memory, disk, filesystem**, and processes | Requires active/installed **CloudMonitor agent** (`argusagent`) |
| ECS Instance Health Diagnostics | Diagnosing select guest OS, network, and performance faults | Does not replace process, app log, and DB investigation |
| ECS System Events | Supported maintenance/reboot/hardware/guest OS events | Not every app crash emits a system event |
| ARMS / SLS | JVM, request latency, logs, traces, threads/GC when instrumented | Requires instrumentation and proper permissions |
| Cloud Assistant / Workbench / VNC | Admin access when SSH fails | Mechanisms depend on agent/permissions/OS state; avoid blind edits |

Per 2026 **ECS Monitoring** documentation, the CloudMonitor agent collects **OS-level memory/network/disk metrics**, whereas basic CPU/network in the ECS console **does not depend on this agent**. If instance RAM is missing from dashboards, check **agent status, permissions, collection, and freshness** rather than assuming RAM usage is 0.

### 4.2. When SSH Is Unavailable

1. Check whether ECS is **Running** vs Stopped/Expired, and inspect resource alerts/system events.
2. Check **CPU/network/basic metrics** leading up to disconnect; distinguish a broken SSH daemon from a truly hung host.
3. Try **Workbench or VNC** from the console via authorized channels. VNC works when network/SSH fails yet the guest OS remains alive.
4. Run **Instance Health Diagnostics** for the exact region and instance ID; look for OOM/kernel panic/system events.
5. If the guest OS is running, capture logs and disk-full/CPU/RAM signs from console access.
6. If a reboot is unavoidable, attempt a **normal restart first** after assessing state/HA; force restart is a last resort due to unflushed data loss risks.

Never reset passwords, widen Security Groups to `0.0.0.0/0`, swap instance types, or force-reboot just to "try something" before diagnosing.

### 4.3. Verifying Account/Region When Using CLI

~~~bash
# Illustrative read-only commands if your org uses Alibaba Cloud CLI.
aliyun configure list
aliyun sts get-caller-identity --profile ecs-readonly

# Verify exact API version/CLI parameter support.
aliyun ecs DescribeInstances --help
aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --InstanceIds '["i-example123"]' \
  --profile ecs-readonly
~~~

`i-example123` is a placeholder ID. Cross-check **AccountId, Arn, instance ID, region, OS, and attached disks** before impactful actions. Never save AccessKeys or secret-bearing `configure get` output in tickets.

## 5. Safe Linux Diagnostic Commands (Read-Only)

Goal: capture a **timestamped state snapshot** after logging into the exact ECS. Tools like `pidstat`, `iostat`, and `lsof` may not be pre-installed; do not install packages mid-incident on a disk-starved or network-unstable host.

~~~bash
# Identify OS, time, CPU count, and uptime.
date -Is
hostnamectl
uptime
nproc

# View CPU/memory and top processes.
top -b -n 1 | head -n 35
ps -eo pid,ppid,user,%cpu,%mem,rss,stat,comm --sort=-%cpu | head -n 20
ps -eo pid,ppid,user,%cpu,%mem,rss,stat,comm --sort=-%mem | head -n 20

# Memory, swap, system activity (5 samples, 1s apart).
free -h
swapon --show
vmstat 1 5

# Disk space, inodes, block devices, and mounts.
df -hT
df -i
lsblk -f
findmnt

# Run only if sysstat and lsof are already installed.
iostat -xz 1 5
sudo lsof +L1
~~~

**Performance caution:** on an already saturated host, observation commands carry overhead; `lsof +L1` can take long with many processes, and `du` scanning millions of files adds I/O. Start with short commands, narrow scan paths, and avoid running multiple profilers simultaneously.

### 5.1. Organize Evidence into a Three-Row Timeline

| Time | CPU us/sy/wa, load | MemAvailable / swap | Disk Use% / IUse% | I/O latency | App SLI |
| --- | --- | --- | --- | --- | --- |
| T−15 min | Baseline | Baseline | Baseline | Baseline | HTTP 2xx/5xx, p95 |
| T0 alert | How did it shift? | OOM or just cache? | Which mount filled? | Queue / `await`? | Which endpoint fails? |
| T+10 min | Post-mitigation | Post-mitigation | Post-mitigation | Post-mitigation | Recovered? |

Never grab one current `top` snapshot and guess the cause of an outage an hour ago. Use CloudMonitor/ARMS/SLS history and timestamped logs.

## 6. CPU Branch: Identify Who Uses CPU and Why

### 6.1. Drill from Host to Process

~~~bash
uptime
top
ps -eo pid,ppid,%cpu,%mem,stat,etime,comm,args --sort=-%cpu | head -n 20
vmstat 1 5
~~~

In `top`, press `P` to sort by CPU. If a `java` process dominates CPU, trace slow endpoints/requests and recent code changes. If multiple processes share high CPU, check aggregate load, batch jobs, crons, backups, compression, TLS, antivirus, and traffic anomalies. If `wa` is high, jump to the **disk I/O branch** in Section 10 instead of adding vCPUs.

| Sign | Likely Cause | Evidence Needed |
| --- | --- | --- |
| High Java CPU, frequent GC | Heap pressure, allocation rate, GC overhead | JVM/GC metrics, thread/heap profiles |
| One Java thread pegged continuously | Busy loop, poor algorithm, encode/compress/encrypt | Thread dump/JFR/profiling safely captured |
| CPU scales with legitimate traffic | Insufficient capacity, expensive API, huge SQL results | ARMS traces, RPS, p95, query profiles |
| CPU rises alongside odd traffic | Scraping, DDoS/CC, malware | Access logs, WAF/ALB, user/process owner |
| Elevated `sy` or `si` | System calls, interrupts, network storm | `vmstat`, network counters, kernel logs |
| Moderate CPU yet very high load | D-state processes, disk I/O bottleneck | `top` `wa`, `iostat` `await`, `ps` STAT |
| t5/t6 crawls after long peak | **CPU credits** exhausted | CPU credit balance, ECS baseline/mode |

**Never assume an unfamiliar process name is malware.** Inspect path, executable hash, owner, installation source, and consult Security Center/security team; never delete binaries or kill possible production agents before verifying.

### 6.2. Burstable t5/t6: CPU Credits Dictate Sustained Capacity

Alibaba Cloud ECS **t5/t6** burstable instances have a **baseline CPU** and **CPU credits**. Below baseline, credits accumulate; above baseline, credits spend down. In **Standard mode**, exhausting credits throttles CPU down to baseline even as requests rise. **Unlimited mode** draws surplus credits and incurs extra charges per billing rules.

Example from ECS docs: a 2-vCPU instance with a 25% per-vCPU baseline earns 30 credits/hour total. Credit rates and baselines **depend on instance type**; do not generalize one example across all t5/t6 types.

Before upgrading:

1. Verify **instance family/type name**, baseline CPU, and Standard/Unlimited mode.
2. Correlate **CPU Credit Balance**, usage, exhaustion time, and app latency.
3. For sustained high load, consider a sustained-CPU instance family or horizontal scaling across multiple ECS instances rather than relying on credits.
4. For spiky workloads, review baselines/credits and batch schedules; account for surplus fees in Unlimited mode.

**High CPU is not always a bug**, and **low CPU utilization does not prove spare capacity** when a t-series instance is capped at baseline.

### 6.3. Controlled Remediation

- **Immediate:** pause non-urgent batches, rate-limit non-essential requests, shift load to healthy replicas, throttle saturating job concurrency.
- **Short-term:** optimize slow endpoints/SQL, add appropriate caching, tune thread/connection pools; test before production.
- **Long-term:** rightsize vCPU/RAM, use Auto Scaling Groups + ALB for horizontally scalable workloads; set SLOs and load test.

**Changing instance type is a disruptive change.** Per 2026 ECS docs, changing vCPU and memory changes the **entire instance type**, not independently; Pay-as-you-go usually requires **stop (Standard Mode) → change type → start**, while Subscription requires **restart** to take effect. Check capacity/quotas, disk device names, availability, snapshots/backups, and maintenance windows.

## 7. Memory Branch: Understanding RAM and OOM Properly

### 7.1. Used, Buff/Cache, and Available Differ

~~~bash
free -h
cat /proc/meminfo | head -n 20
vmstat 1 5
ps -eo pid,ppid,user,%mem,rss,vsz,comm --sort=-rss | head -n 20
~~~

On Linux, part of RAM serves as **page cache/buffers** and can be reclaimed when apps need memory. High `used` **does not prove RAM exhaustion**; check `available`, swap in/out (`si`/`so`), reclaim pressure, latency, and OOM logs. High `buff/cache` alongside plenty of `MemAvailable` is completely normal.

| Situation | More Reasonable Conclusion |
| --- | --- |
| Used 90%, Available 45%, swap flat | Likely mostly reclaimable cache |
| Available down to 2%, swap-in/out climbing, p95 high | Significant memory pressure |
| Java RSS climbs steadily hours after deploy | Check heap, direct buffers, native/threads, and leaks |
| OOM killer in logs yet RAM looks free now | Process was killed, freeing its RAM |
| Cgroup/container OOM despite free ECS RAM | Container memory limit is lower than host RAM |

Never run `sync; echo 3 > /proc/sys/vm/drop_caches` as a universal "RAM fix"; it evicts useful cache and masks capacity/leak problems.

### 7.2. Confirming OOM via Kernel Logs

~~~bash
# On systemd-based distros.
sudo journalctl -k --since "2 hours ago" \
  | grep -Ei 'out of memory|oom-kill|killed process' | tail -n 50

# Log paths vary across distros.
sudo grep -Ei 'out of memory|oom-kill|killed process' \
  /var/log/messages /var/log/syslog 2>/dev/null | tail -n 50
~~~

The **OOM killer** is Linux's mechanism for terminating processes under severe memory exhaustion. Kernel logs record the killed PID and memory stats at that moment. If `java` gets killed repeatedly, fix the root cause instead of just adding `Restart=always` to loop forever.

If an ECS suffers a **kernel panic**, Alibaba Cloud offers **self-service diagnostics** and kdump guides; inspect flags like `panic_on_oom` per OS runbook rather than editing `sysctl` casually in production. OOM does not necessarily terminate the whole instance; often only one process dies.

### 7.3. Java Memory: Heap Is Not All of RSS

For Spring Boot/JVM, process RAM includes:

~~~text
Process resident memory (RSS), approximate breakdown:
  Heap (Xmx)
  + Metaspace / code cache
  + Direct / mapped buffers
  + Native allocations
  + Thread stacks
  + JVM/GC internal structures
  + other OS shared/mapped memory
~~~

Checking `-Xmx` alone is not enough: on a 4 GiB ECS, setting `-Xmx4g` pushes the host into OOM once OS, CloudMonitor agent, metaspace, direct buffers, and thread stacks add up. Inside Docker/containers on ECS, inspect **cgroup memory limits**; a 16 GiB host still OOM-kills a container capped at 2 GiB.

Diagnostic questions:

- Does heap occupancy after Full GC keep rising over time?
- Do GC pauses/CPU spikes align with request latency spikes?
- Are direct buffers, native allocations, or thread counts climbing abnormally?
- Does a batch job load entire files/ResultSets into RAM?
- Do thread/connection pools grow unbounded when downstream slows?
- Were new images, JDKs, or JVM flags deployed right before the incident?

### 7.4. Memory Remediation Options

| Cause | Fast Mitigation | Long-Term Fix |
| --- | --- | --- |
| Batch loading huge datasets into heap | Safely pause batch | Streaming, paging, chunk sizing, lower concurrency |
| Application memory leak | Drain traffic / controlled restart if needed for SLO | Heap/native profiling, code fix, regression test |
| Host RAM too small | Scale out or upgrade instance type after review | Capacity planning using RSS/p95/peak |
| Too many JVM threads | Lower concurrency/jobs, guard request admission | Bounded pools, backpressure, timeouts/bulkheads |
| Swap thrashing | Shed load, check processes and swap behavior | Add RAM/adjust workload, fix leaks |
| Cgroup OOM | Inspect limits, container count, and processes | Tune container memory + host headroom |

**Swap** can temporarily cushion suitable workloads, yet swapping onto cloud disks severely spikes latency; never rely on it instead of real memory capacity for latency-sensitive apps.

## 8. Disk Branch: Full Capacity, Inodes, or Deleted Open Files?

### 8.1. Not Every "No Space Left on Device" Means Out of GB

~~~bash
# Inspect mount points, filesystems, and inodes.
df -hT
df -i
lsblk -f
findmnt /var
findmnt /data

# Scan only the specific full filesystem/directory.
sudo du -xhd1 /var 2>/dev/null | sort -h
sudo du -xhd1 /data 2>/dev/null | sort -h
~~~

`df -hT` reports **free filesystem bytes**, while `df -i` reports **inodes**. A directory holding millions of tiny files drives `IUse%` to 100% even with low `Use%`. `du` creates heavy I/O, so avoid running it from `/` on struggling hosts; narrow down via `df` and mounts first.

### 8.2. Four Easily Confused Situations

| Observation | Verification | Meaning |
| --- | --- | --- |
| `Use% = 100%` | `df -hT /var`, `du` per directory | Filesystem blocks truly exhausted |
| `IUse% = 100%` yet GB remain | `df -i`, count small files per directory | Out of inodes; reduce file count or change FS layout |
| `df` full yet `du` sum is small | `lsof +L1`, separate mounts | Deleted file still held open by a process file descriptor |
| ECS console shows larger disk, `df` unchanged | `lsblk`, `findmnt`, partitions/LVM | Partition or filesystem not yet extended |

Also, **XFS** allocates inodes dynamically unlike ext4, so inode fixes depend on the filesystem. On **ext4**, expanding the filesystem can add inodes, though resizing disks shouldn't be the sole strategy for billions of tiny files.

### 8.3. Deleted File Still Held Open by a Process

Suppose Java wrote a 50 GiB log; an operator ran `rm`, yet Java still holds the file descriptor so `df` never drops. Check via:

~~~bash
# Can be resource-intensive on hosts with many files/processes.
sudo lsof +L1 | head -n 50
~~~

Fix by identifying the **process, path, log rotation strategy**, and how to make the app close/reopen files. Rotate/reopen logs via official mechanisms or perform a controlled service restart after draining requests. Never blindly truncate `/proc/<pid>/fd/...` or kill processes without understanding side effects.

### 8.4. What to Clean, What to Keep

| Category | Consider Doing | Avoid Doing |
| --- | --- | --- |
| System journal | Review retention; after approval run `journalctl --vacuum-size` | Deleting journal directories mid-investigation |
| Application logs | Archive to OSS/SLS, rotate logs, tune retention | Deleting incident logs before saving evidence |
| Temp/cache | Verify process owner and expired files | `rm -rf /tmp/*` (may hold active sockets/files) |
| Docker/container logs | Configure runtime quotas/rotation | Deleting container runtime state files directly |
| DB files/WAL/binlogs | Use DB APIs/retention mechanisms | Deleting WAL/binlog/tablespace files at OS level |
| Snapshots/backups | Adjust lifecycle per data policy | Deleting backups without a recovery plan |
| Upload artifacts | Offload to OSS if app semantics allow | Moving files without updating business paths/indexes |

**Before deleting/cleaning:** verify valid backups/snapshots, owner, retention, compliance policies, and maintenance schedules. One cleanup command might recover a few GiB while destroying forensic evidence or unrecoverable data.

### 8.5. When Full Disk Stops Services from Starting

Prioritize:

1. **Stop restart loops** that bloat logs and hinder diagnosis.
2. Use console/Workbench/VNC if SSH fails.
3. Check filesystems housing `/`, `/var`, `/var/log`, `/data`, or database mounts.
4. Pick the lowest-risk relief path (archive old logs per policy, stop log spam source, expand the right disk).
5. Once headroom returns, verify filesystem and app health before restoring traffic.

## 9. Expanding Linux Cloud Disks: Both Layers Must Complete

### 9.1. Disk → Partition → Filesystem Model

~~~mermaid
flowchart LR
    E["ECS Cloud Disk<br/>vdX/nvmeXnY"]
    P["Partition or LVM PV/LV"]
    F["Filesystem ext4 / XFS / ..."]
    M["Mount point<br/>/data, /var, /"]
    E --> P --> F --> M
~~~

Per 2026 ECS docs, expanding a cloud disk has **two independent steps**:

1. **Increase raw disk capacity** in the ECS console/API (and pay as required).
2. **Extend the partition/LVM and filesystem** inside Linux so applications see the new space.

Cloud disks **cannot be shrunk** via standard resize once expanded. Expanding disks incurs cost; online vs offline support depends on instance, disk type, OS, and method.

### 9.2. Pre-Resize Preflight

Before any change:

- Confirm **AccountId/region, ECS ID, attached Disk ID, and exact mount point**.
- Ensure a snapshot/backup completed; for databases, ensure app-level consistency.
- Check partition scheme (GPT/MBR), FS (ext4/XFS), and presence of LVM/RAID/encryption.
- Confirm disk/instance/kernel supports **online resize**; if offline, schedule a maintenance window and restart.
- Project both capacity and **IOPS/throughput**; adding GB does not scale performance linearly on every disk type.
- Review Alibaba Cloud advisories on certain ext4/kernel combinations for disks **over 16 TiB** before online resizing.

~~~bash
# Read-only: confirm exact partition, filesystem, and mount.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
df -hT /data
findmnt -no SOURCE,FSTYPE,TARGET /data
sudo blkid
~~~

### 9.3. Non-LVM ext4 Example — Do Not Copy Blindly to Every Host

**Verified assumptions:** disk is `/dev/vdb`, partition 1 is `/dev/vdb1`, mounted on `/data` with `ext4`. The cloud disk was already resized in ECS console and a snapshot finished.

~~~bash
# Run ONLY after verifying exact disk/partition layout.
# Modifies storage structures; requires approval.
sudo growpart /dev/vdb 1
sudo resize2fs /dev/vdb1

# Verify new capacity is visible to OS.
lsblk -f
df -hT /data
~~~

**Never** substitute `/dev/vdb` by guessing from another host; newer ECS instances use NVMe device names. If the filesystem sits directly on the raw disk (no partition), uses LVM/RAID, or uses a partition other than 1, the steps **differ**—follow the guide matching your layout.

### 9.4. Non-LVM XFS Example

Assuming target disk/partition are verified and raw cloud disk is resized:

~~~bash
# Partition step depends on layout, e.g., verified /dev/vdb1.
sudo growpart /dev/vdb 1

# XFS grows at the mount point (do not use resize2fs).
sudo xfs_growfs /data
df -hT /data
~~~

**XFS and ext4 use different tools**; running `resize2fs` on XFS or `xfs_growfs` on ext4 fails. With LVM, evaluate `pvresize`, `lvextend`, and growing the exact logical volume's filesystem; never run them without a verified device map.

### 9.5. Windows Disk Resize Is a Different Workflow

On Windows, after expanding the cloud disk, use **Disk Management → Rescan Disks → Extend Volume** on the right partition, or PowerShell `Get-PartitionSupportedSize` and `Resize-Partition` after verifying disk/drive letter. MBR has capacity limits and partition extension rules; some layouts require GPT or offline steps.

**Never use Linux `growpart` on Windows.** Never follow Linux examples when OS, filesystem, layout, or instance conditions differ.

## 10. Saturated Disk I/O Differs from Full Disk Space

A disk can have 60% free space yet still cause app timeouts because **IOPS, throughput, or latency** hits disk/instance limits. This drives **high load average and I/O wait**, easily misdiagnosed as CPU starvation.

### 10.1. Inspecting `iostat` and I/O-Heavy Processes

~~~bash
# sysstat must be pre-installed or installed inside an approved window.
iostat -xz 1 5

# Only when iotop is installed and authorized.
sudo iotop -o
~~~

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| `r/s`, `w/s` | Read/write requests per second | Compare real demand against IOPS cap |
| `rMB/s`, `wMB/s` (or `rkB/s/wkB/s`) | Read/write throughput | Hitting bandwidth cap? |
| `await`, `r_await`, `w_await` | Observed I/O latency | Sustained spikes alongside app p95 indicate bottleneck |
| `aqu-sz` or `avgqu-sz` per sysstat | Average I/O queue length | Deep queues stall requests |
| `%util` | Device busy percentage per iostat model | On multi-queue SSD/NVMe, 100% does not always mean max cap reached |
| `wa` in `top` | CPU waiting on I/O | CPU may be idle while workload stalls |

Compare **Cloud Disk IOPS/throughput, instance type limits, and billing mode**. An ECS instance's I/O cap can be lower than the attached disk's cap; upgrading the disk alone may not fix a bottleneck capped at the instance.

### 10.2. Common Causes

- Self-hosted DB on ECS generating heavy random I/O: slow queries, missing indexes, or concurrent backups.
- Excessive debug logging with synchronous flushing.
- Multiple processes scanning huge file sets on the same disk (e.g., antivirus/indexing).
- Swap thrashing from low RAM.
- Millions of small files causing metadata I/O and inode pressure.
- Disk performance level or instance cap mismatched with workload.

Choose fixes per evidence: lower log levels, throttle batches, cache appropriately, tune SQL, ship logs to SLS, separate data/log disks, pick suitable ESSD performance levels, or upgrade instance type. Never buy more GB just to "fix IOPS" when metrics show a performance cap.

## 11. Windows Server: Equivalent Tools and Signals

On **Windows Server** ECS, use **Task Manager**, **Resource Monitor**, **Performance Monitor**, and **Event Viewer** for CPU, memory, and disk analysis. Before making edits, verify Instance ID/OS/drive letter, retain backups, and capture metrics.

| Linux | Windows | Purpose |
| --- | --- | --- |
| `top`/`ps` | Task Manager → Details, Resource Monitor → CPU | Identify CPU-heavy processes |
| `free`/`vmstat` | Task Manager → Performance → Memory, Resource Monitor | Working Set, Available, Commit, and paging |
| `iostat` | Resource Monitor → Disk, PerfMon Disk counters | Queue/latency/read-write |
| `df -hT` | File Explorer/`Get-Volume` | Free disk space per volume |
| `df -i` | No direct NTFS equivalent | Inspect file counts and NTFS metadata |
| `journalctl` | Event Viewer → System/Application | System, service, and application events |

**Read-only PowerShell** commands:

~~~powershell
# View top CPU consumers (CPU is cumulative CPU time, not current %).
Get-Process |
  Sort-Object CPU -Descending |
  Select-Object -First 10 Name,Id,CPU,WorkingSet64

# Current memory and counters (requires proper permissions).
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize,FreePhysicalMemory
Get-Counter '\Memory\Available MBytes'

# Disks/volumes.
Get-Volume | Select-Object DriveLetter,FileSystem,Size,SizeRemaining
Get-Disk | Select-Object Number,FriendlyName,PartitionStyle,Size
Get-Partition | Select-Object DiskNumber,PartitionNumber,DriveLetter,Size
~~~

For high CPU, use Resource Monitor and PerfMon to confirm **process vs kernel/driver**; for high RAM, inspect Working Set, Commit, and Standby/Cache. **Never End Task** on a production service merely because it tops the list. When disks fill, confirm exact volume, cleanup policy, and backups before **Extend Volume**; never test formatting or MBR→GPT conversion in production without a runbook.

## 12. Investigating Spring Boot/JVM When CPU or RAM Climbs

### 12.1. Separating JVM Bugs from Infrastructure Limits

| Sign | Source | Possibility |
| --- | --- | --- |
| High Java CPU + frequent GC pauses | ARMS JVM metrics/GC logs | Heap pressure, high allocation, GC thrashing |
| High Java CPU yet normal GC | Thread dump/JFR | Busy loop, heavy computation, serialization |
| RSS climbs while heap stays flat | OS process metrics, native memory | Direct buffers, threads, native allocations |
| RPS rises yet CPU stays low–medium, latency high | ARMS traces, `iostat`, DB metrics | I/O wait, slow SQL/network/downstream |
| Java OOM-killed without `java.lang.OutOfMemoryError` | Kernel logs | Host/cgroup OOM killer instead of JVM exception |
| JVM `OutOfMemoryError` yet host has free RAM | JVM logs, heap config | Heap `-Xmx` or container limit too small |
| Log files balloon | `du`, log level, deploy diff | DEBUG/TRACE, exception loop, recursive logging |

A JVM-thrown `java.lang.OutOfMemoryError` and Linux **OOM killer** are distinct mechanisms. Check logs on both sides.

### 12.2. Risk-Aware JVM Data Collection

~~~bash
# Check JVM version and Java processes when tools are present.
java -version
ps -eo pid,%cpu,%mem,rss,comm,args --sort=-%cpu | head -n 20

# Run jcmd as the user permitted to attach;
# some commands depend on JDK, build, version, and add overhead.
jcmd -l
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
~~~

`12345` is a placeholder PID. On massive or saturated JVMs, thread dumps add overhead, emit sensitive data, and affect latency; run only per runbook. **Never** enable `-XX:+HeapDumpOnOutOfMemoryError` pointing to a 100%-full partition with no space; heap dumps can be huge and contain sensitive data.

Budget headroom for **Xmx + metaspace + direct memory + thread stacks + OS + agents**; measure real process RSS and thread counts. When Java runs inside Docker/ACK containers on ECS, inspect cgroup limits and container metrics rather than host metrics alone.

### 12.3. Layered Remediation

**Request layer:** rate limiting, bulkheads, timeouts, and shedding non-core endpoints to protect SLOs; be careful not to drop durably accepted transactions.

**Application layer:** cap request concurrency, use pagination/streaming, tune queries and batches; bound queues and connection pools, reduce GC pressure.

**Infrastructure layer:** upgrade ECS instance type if profiling proves physical CPU/RAM insufficiency; scale horizontally with ALB/ASG for stateless APIs while keeping state in RDS/OSS or appropriate stores. Confirm Auto Scaling has quota/capacity and minimum replicas.

**Incident layer:** a controlled restart can provide temporary recovery for an unpatched memory leak; preserve evidence, open a code-fix ticket, and monitor for recurrence.

## 13. Fast Recovery Without Sacrificing Correctness

### 13.1. Priority Order During User-Facing Incidents

1. **Preserve data and permissions:** never lose transactions, disable auth, delete backups, or overwrite disks.
2. **Shed non-essential load:** defer batches, lower worker concurrency, block anomalous traffic per policy.
3. **Keep core service up:** with multiple ECS instances behind ALB, drain the failing instance and let healthy replicas serve.
4. **Match action to bottleneck:** CPU → optimize/scale compute; RAM → cut memory pressure/fix leaks; disk space → verified cleanup or resize; disk I/O → reduce IOPS/upgrade performance.
5. **Preserve evidence before major changes:** metrics, logs, disk state, JVM stats, request IDs, and events.
6. **Execute under change/incident control:** owner, executor, observer, rollback plan, timestamps, and stop conditions.

### 13.2. Quick Response by Impact Level

| Impact Level | Appropriate Action | Avoid Doing |
| --- | --- | --- |
| One ECS failing, healthy backends remain | Drain from ALB/ASG per procedure and investigate | Force-restart the whole cluster |
| 3-min CPU spike with healthy SLOs | Observe/capture metrics and workload source | Upgrade type blindly without data |
| Java OOM and rising 5xx | Protect traffic, save OOM/GC evidence, controlled restart/rollout | Raise `-Xmx` past host RAM |
| Root filesystem 100% | Snapshot, identify safe files, resize if needed | Delete `/var/lib` or DB WAL |
| Disk I/O saturated | Identify process and latency, throttle backups/batches | Buy more GB while ignoring IOPS |
| ECS unreachable | Check status/events/VNC/health diagnostics | Reset whole OS or force reboot before triage |

## 14. Preventing Recurrence via Monitoring and Capacity Planning

### 14.1. Alerts Must Reflect Trends and Impact

| Signal | Illustrative Threshold | Correlate With |
| --- | --- | --- |
| CPU utilization | > 85% for 10 min | RPS, p95, t-series credit balance |
| Load average | Sustained above vCPU count | `wa`/D-state to avoid misreading CPU |
| MemAvailable | < 10% for 5 min | Swap in/out, JVM RSS, OOM events |
| OOM killer events | Any event on P0/P1 workloads | Immediate incident, inspect process/cgroup |
| Filesystem Use% | Warning 80%, critical 90% | Growth rate forecast, exact mount |
| Inode IUse% | Warning 80%, critical 95% | Small file counts, workload |
| Disk `await`/IOPS | Exceeds baseline/SLO and disk cap | Instance IOPS cap, request latency |
| ECS t5/t6 CPU credit balance | Credits near depletion while CPU above baseline | Sustained baseline load and mode/billing |
| Spring Boot 5xx/p95 | Breaches service SLO | Endpoint, trace ID, dependencies |

Thresholds are **design examples**. The CloudMonitor agent must run to gather many **guest OS** metrics, and metric/alert syntax must be verified in the console. For many services, alert on **percentiles, rate of change, and time-to-full projections** rather than single snapshots.

### 14.2. Disk-Full Forecasting

Suppose a partition has **100 GiB**, currently uses **80 GiB**, and logs grow **3 GiB/day** without rotation:

~~~text
Available = 100 - 80 = 20 GiB
TimeToFull = 20 / 3 = roughly 6.7 days

To act before the 90% threshold:
HeadroomTo90 = 90 - 80 = 10 GiB
TimeTo90 = 10 / 3 = roughly 3.3 days
~~~

This is an **illustrative linear calculation**; real log volume bursts with traffic and filesystems reserve blocks. Forecasts should use **time-series growth rates and early warning thresholds** to snapshot, archive logs, or expand capacity in time.

### 14.3. Architectural Changes to Avoid Hitting Limits

- Ship application logs to **SLS** with retention/rotation aligned to investigation needs rather than keeping them indefinitely on root disks.
- Store uploads and long-term batch outputs in **OSS/NAS** when app semantics fit, keeping root disks out of bulk storage.
- Use managed **RDS** where requirements fit rather than self-hosting DBs/logs on undersized ECS instances.
- Use **Auto Scaling Groups + ALB** for stateless workloads instead of single points of failure.
- Separate partitions/data disks for logs, caches, and backups as needed so one growing folder never stops root from booting.
- Track **application SLOs** alongside ECS metrics; low CPU/RAM with high 5xx is still an incident.
- Schedule capacity reviews after every campaign, release, retention increase, or JVM/runtime upgrade.

## 15. Sample Runbook: Slow, OOM, and Disk-Full Spring Boot on ECS

**Hypothetical context:** a Spring Boot API runs on two Pay-as-you-go ECS instances behind ALB. One ECS has 4 vCPU/8 GiB RAM, 40 GiB system disk, and 100 GiB data disk. Over 30 minutes, HTTP 5xx jumps from 0.2% to 12%, CPU hits 95%, `/var` hits 99%, and Java restarts repeatedly.

### G1 — Collect Evidence

~~~text
Incident ID: INC-ECS-2026-001
Account/region/instance: cross-check CMDB and ECS console
Business impact: /orders and /checkout APIs failing
Timeline: 14:05 deploy; 14:12 log surge; 14:18 CPU spike; 14:25 OOM
Capture: CloudMonitor CPU/memory/disk, ALB 5xx/healthy targets,
         kernel OOM, journal, application logs, GC metrics, recent changes
~~~

With `/var` at 99%, avoid writing huge heap dumps or core dumps into `/var`. If artifacts must be collected, pick a safe storage path with capacity and policy approval.

### G2 — Ordered Diagnosis

~~~bash
# Read-only, after confirming exact ECS.
date -Is
df -hT /var
df -i /var
free -h
top -b -n 1 | head -n 25
sudo journalctl -k --since "2 hours ago" \
  | grep -Ei 'out of memory|oom-kill|killed process' | tail -n 30
sudo du -xhd1 /var 2>/dev/null | sort -h
~~~

Suppose evidence shows: the new release enabled DEBUG logging causing 12 GiB of log growth; Java allocates huge objects and thrashes GC; full disk breaks log writes, followed by memory pressure/OOM. This remains a **hypothesis to prove with timestamps and logs**, not a conclusion from 95% CPU alone.

### G3 — Controlled Service Recovery

1. Verify remaining replicas have capacity; **drain the failing backend** per ALB runbook.
2. Roll back the release causing excessive logging/GC via the approved pipeline.
3. To reclaim disk space, **snapshot** the exact disk and clean/archive **old logs** per retention; never delete system or DB files.
4. If space remains tight, expand the cloud disk on the right device/FS and verify OS sees it.
5. Verify OOM resolution post-rollout: `MemAvailable`, GC, RSS, and API 5xx—do not just check that the process is running.
6. Return ECS gradually to the pool, verifying order reads/checkouts and data integrity.

### G4 — Post-Fix Verification and RCA

| Post-Fix Evidence | Passing Criterion |
| --- | --- |
| ALB healthy backends | Full replica count and passing health checks |
| 5xx and p95 latency | Within approved SLO thresholds |
| CPU and `wa` | Back to baseline, no new I/O bottleneck |
| MemAvailable/swap/OOM logs | No new OOMs, stable memory |
| Disk Use%/IUse% | Headroom restored with rotation/alerts |
| JVM | Stable GC pauses/heap and threads |
| Business state | No missing or duplicate orders/checkouts |
| Cost and capacity | Post-change disk/instance costs reviewed |
| Root cause | Tickets filed for log config/memory fix and regression tests |

## 16. Hands-On Labs: Classifying and Fixing Three ECS Incidents

**Requirement:** use an **authorized lab ECS**, never induce OOM or disk-full faults in production. Without a lab ECS, analyze simulated datasets and design runbooks. Destructive kill/resize steps are not mandatory to execute.

### Case A — 100% CPU After Running a Batch

**Simulated data:** 2 vCPU, load 2.8, CPU user 94%, `iowait` 2%, high Java CPU; batch workers were just bumped from 2 to 16.

Tasks:

1. Identify whether the primary bottleneck is CPU or disk I/O and cite proving metrics.
2. Write read-only commands to capture PID, CPU, Java threads/GC, and RPS.
3. Propose batch concurrency/timeout caps and Auto Scaling/instance type options if needed.
4. Define batch stop conditions and data impact checks.

### Case B — RAM Exhausted, Java OOM-Killed

**Simulated data:** 8 GiB RAM, `MemAvailable` 160 MiB, heavy swap in/out, kernel log `Killed process ... (java)`; `-Xmx6g` and thread count quadrupled post-deploy.

Tasks:

1. Distinguish JVM heap OOM from Linux OOM killer.
2. List RAM consumers outside the heap to account for.
3. Propose reducing concurrency, capping thread pools, capturing metrics, and fixing code.
4. If upgrading ECS type, outline mandatory **stop/restart/backup/HA/billing** steps.

### Case C — Disk 100% Yet `du` Misses 20 GiB

**Simulated data:** `df -hT /var` reports 100%; `du -xhd1 /var` totals far less; `lsof +L1` reveals a Java process holding a huge deleted log file.

Tasks:

1. Explain why `df` and `du` disagree.
2. Provide a safe way for the app to close/reopen log files.
3. Design log retention/rotation and alerting.
4. Contrast with another case: `df -i` also hits 100% due to tiny files.

### Extended Lab — Disk Resized in Cloud Yet OS Still Reports Full

Assume `/dev/vdb` grew 100→150 GiB in ECS console, yet `df -hT /data` still shows 100 GiB. Determine:

- Was the raw disk resized?
- Partitioning, filesystem, and presence of LVM?
- Is it ext4 or XFS?
- Are snapshots and a test environment available?
- Which commands run only after verifying the exact device?
- Afterward, how do you verify via `lsblk`, `df`, file I/O, and the application?

**Deliverables:** root cause classification, before/after metric table, read-only command list, approved change runbook, data/rollback plan, and recurrence prevention checklist.

## 17. Quick Operational Diagnostic Table

| Sign | First Check | Avoid Jumping To | Next Step |
| --- | --- | --- | --- |
| CPU 100%, high `us` | `top`, `ps`, app traces | "Cloud ECS is broken" | Process/traffic/profiling |
| Low CPU, high load | `vmstat`, `top wa`, `iostat` | "Need more vCPUs" | I/O queue, disk performance |
| t6 slow after peak | CPU credit balance/mode | "40% CPU means headroom" | Baseline, credits, switch family |
| Used RAM 90% | `free -h` Available | "Must reboot" | Swap, RSS, cache, OOM |
| OOM killer in kernel | `journalctl -k` | "GC tuning is enough" | Host/cgroup budget, code/capacity |
| Java heap OOME | JVM GC/heap logs | "Host RAM is all gone" | Heap limit, leaks, allocations |
| `df` full, `du` small | `lsof +L1` | "Delete more random files" | Open FDs, log rotation |
| `df -i` 100% | File count per directory | "Free GB means OK" | Inodes/file lifecycle |
| Added disk size yet `df` unchanged | `lsblk`/`findmnt` | "Cloud resize failed" | Partition/LVM/FS extension |
| High disk latency with free GB | `iostat -xz` | "Buy more GB" | IOPS, throughput, hot processes |
| Lost SSH and app down | ECS status/events/VNC | "Force reboot now" | Guest OS/network/health diagnosis |
| Reboot temporarily fixes errors | Historical metrics/logs | "Fixed!" | RCA, memory leaks, disk growth |

## 18. Self-Check Questions

1. Why is `load average = 12` on a 4-vCPU ECS insufficient to conclude CPU starvation?
2. How do `us`, `sy`, `wa`, and D-state processes differ?
3. Why can a t5/t6 ECS crawl before CPU utilization hits 100%?
4. `free -h` reports `used` 90% and `available` 40%; can you declare memory pressure?
5. Distinguish `java.lang.OutOfMemoryError` from the Linux OOM killer. Which logs should you read?
6. Why is setting `-Xmx` equal to physical ECS RAM risky?
7. When `df -h` shows free space yet creating files returns `ENOSPC`, what must you inspect?
8. Why does deleting a 40 GiB log sometimes leave `df` unchanged?
9. After expanding a cloud disk 100→150 GiB in ECS console, why might `df` still show 100 GiB?
10. If the filesystem is XFS, can you run `resize2fs`? With LVM, which extra layers must be checked?
11. Are increasing disk size and increasing disk IOPS the same operation?
12. ECS CloudMonitor shows CPU graphs yet no RAM graph; what are the hypothesis and check?
13. Why shouldn't force reboot or `kill -9` be the first step of an incident?
14. If the API recovers after a restart yet RAM climbs hourly, when may you close the incident?
15. How can changing a Pay-as-you-go instance type affect availability and cost?

## 19. Alibaba Cloud References

Official docs serve as references for changes in ECS console layout, guest OS versions, disk types, and instance limits at execution time:

1. [ECS — Monitor and troubleshoot performance issues](https://www.alibabacloud.com/help/en/ecs/monitoring-and-troubleshooting-for-performance-issues) — CPU, memory, disk, network, and CloudMonitor agent.
2. [ECS — Identify and troubleshoot instance issues](https://www.alibabacloud.com/help/en/ecs/user-guide/identify-and-troubleshoot-instance-issues) — monitoring, health diagnosis, and system events.
3. [ECS — High CPU utilization or load on Linux](https://www.alibabacloud.com/help/en/ecs/support/query-and-case-analysis-linux-cpu-load) — process CPU, load, I/O wait, and kernel.
4. [ECS — High CPU utilization on Windows](https://www.alibabacloud.com/help/en/ecs/what-do-i-do-if-cpu-utilization-is-high-on-a-windows-instance) — Resource Monitor and PerfMon.
5. [ECS — Burstable instances t5/t6 and CPU credits](https://www.alibabacloud.com/help/en/ecs/user-guide/burst-performance-instance-overview) — baseline, Standard/Unlimited, credit charges.
6. [ECS — Troubleshoot OOM issues on Linux](https://www.alibabacloud.com/help/en/ecs/support/how-to-solve-the-oom-problem-of-linux-instances) — kernel OOM, logs, and remediation.
7. [ECS — High memory usage on Linux](https://www.alibabacloud.com/help/en/ecs/support/how-to-deal-with-the-system-high-memory-usage-problems).
8. [ECS — High memory usage on Windows](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-solutions-for-high-memory-usage-in-windows-system).
9. [ECS — Resolve full disk space on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resolve-the-issue-of-insufficient-disk-space-on-a-linux-instance) — disk usage, inodes, deleted-open files.
10. [ECS — Resize a cloud disk on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks) — raw disk and partition/filesystem extension.
11. [ECS — Resize a cloud disk on Windows](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-windows-cloud-disks) — Disk Management, partitions/volumes.
12. [ECS — High disk I/O load on Linux](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-solution-for-high-disk-i-o-load-in-linux-system) — `iostat`, `iotop`, IOPS/throughput.
13. [ECS — Change pay-as-you-go instance type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance) — stop/start and limits.
14. [ECS — Change subscription instance type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances) — restart and compatibility.
15. [ECS — Restart instances safely](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — normal vs force reboot.
16. [ECS — Troubleshoot Linux instance downtime](https://www.alibabacloud.com/help/en/ecs/support/troubleshoot-instance-panic-issues) — OOM, kernel panic, and self-service diagnostics.

**Expected outcome:** every ECS incident should trace cleanly from **business symptom → exact instance/account/region → real metrics and logs → distinguishing CPU/RAM/disk space/inodes/I/O → lowest-risk action → data and SLO verification → RCA and alerts**. An instance coming back after a restart does not mean the system is fixed if underlying resource growth and recurrence risks remain.
