# Cross-Checking OS CPU, Memory, Disk, and Network Metrics

Database performance is directly affected by the resources of the host running the DBMS. An SQL statement with a reasonable execution plan can still be slow if the CPU waits on scheduling, memory is under pressure, storage cannot keep up, or the network experiences high latency and packet loss. Conversely, a host with high CPU utilization is not necessarily the cause of a slow query if most of the time is spent waiting on locks or an external service.

Within the scope of DATABASE_PERFORMANCE, operating system observability is part of a tuning methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms. Metrics must be cross-checked across three layers: application, DBMS, and operating system. The goal is to identify which resource limits the work, connect it to specific queries or transactions, and verify changes under identical measurement conditions.

## 1. The Three-Layer Observability Model

When a request arrives at an application, response time can consist of several segments: waiting in the application queue, waiting to acquire a connection, sending commands over the network, waiting for database processing, waiting to read or write data, and transferring results back to the application. Each segment can be affected by a different layer.

| Observation Layer | Core Question | Example Data |
|---|---|---|
| Application | Where are users waiting and which requests are slow? | p50/p95/p99, timeouts, pool waits, queued request count |
| Database | Which query, transaction, or internal mechanism is waiting? | Query fingerprint, execution plan, buffer hits, lock waits, commit latency, replication lag |
| Operating system | Which resources is the host using or waiting on? | CPU, run queue, memory pressure, swap, I/O latency, network drops and retransmits |

You cannot conclude a root cause from a single chart. Low CPU and slow queries can occur together when the DBMS waits on disk, locks, or network responses. High CPU can signal compute-heavy queries, or simply many legitimate concurrent queries running simultaneously. Metrics must be aligned by timestamp and host scope.

### Distinguishing Host, Process, and Resource Scope

Host-wide metrics show overall condition, but do not indicate which process generates the load. Process-level metrics show how much CPU, RAM, or I/O the DBMS process consumes. In container or virtual machine environments, processes may also be constrained by quotas or dedicated allocations.

When collecting metrics, explicitly record:

- Whether the environment is bare metal, a virtual machine, or a container.
- Name and PID of the database process; if the DBMS spawns multiple child processes, know whether the tool aggregates per process or per process group.
- Whether CPU, RAM, and I/O metrics are host-wide, container-level, or process-level.
- Which devices store data files, transaction logs/WAL, temporary files, and backups.
- Network interfaces and paths used by applications, replicas, or clients.
- Measurement timestamp, timezone, sampling interval, and relevant configuration versions.

A container CPU limit can throttle a process even while host-wide CPU charts look low. A virtual machine can suffer CPU steal when the hypervisor cannot schedule CPU time for it. Without knowing the measurement scope, you might misinterpret that the server still has spare capacity.

## 2. CPU: Utilization, Wait Time, and Scheduling Capacity

The CPU executes query optimizer work, joins, sorts, aggregations, encryption, compression, and background tasks. When CPU is the bottleneck, processing time can rise even when I/O is low. However, distinguish truly busy CPU time from work waiting to be scheduled.

### Common CPU Breakdowns

On Linux, system tools typically split CPU time into categories:

- **user:** time running user-space code, such as most DBMS process logic.
- **system:** time spent running kernel code on behalf of processes, which can rise with heavy system calls, networking, or I/O.
- **idle:** CPU has no work to run.
- **iowait:** time the CPU is idle while the system has pending I/O awaiting completion as accounted by Linux. This is not the percentage of CPU actively reading disks.
- **irq/softirq:** time handling hardware and software interrupts; heavy network or device traffic can raise these values.
- **steal:** time a virtual machine wants to run while the hypervisor allocates physical CPU to another VM.

Tools and operating systems may define or present metrics differently. Do not add or subtract components across two platforms as if they were strictly equivalent.

### CPU Utilization Alone Is Not Enough to Conclude

If total CPU stays high over an extended period, inspect individual cores and the run queue. On a multi-core machine, 50% average utilization can mask a single saturated core while other cores sit idle. A single-threaded query can be bottlenecked by one core even when host-wide CPU remains plentiful.

**Run queue** indicates the number of processes or threads ready to run that have not yet been scheduled on a CPU. When the run queue consistently exceeds available core capacity, work must wait for scheduling. Linux load average reflects the average number of runnable or uninterruptible-sleep tasks over time windows, so it does not directly equate to CPU percentage.

Signals to cross-check:

| Observation | Possible Meaning | Further Checks Needed |
|---|---|---|
| High user CPU, rising run queue | Queries or processes require heavy computation | CPU time per query, active worker threads, sort/join plans |
| High system CPU | Kernel handling many syscalls, networking, or I/O | Context switches, interrupts, network, I/O, and offending process |
| One core high, others low | Skewed load or single-threaded work | Worker distribution, affinity, single-thread bottlenecks |
| Low CPU, high iowait and query latency | Likely waiting on storage | I/O latency, queue depth, physical reads, and wait events |
| High steal in a VM | VM not receiving enough CPU time | Hypervisor metrics and host contention levels |
| Container throttled | CPU quota restricting runtime | `cpu.max`, `cpu.stat`, or equivalent metrics |

### Observation Commands on Linux

The following commands are common examples; package names and permissions may vary across distributions:

```bash
# Observe each CPU core at 1-second intervals
mpstat -P ALL 1

# Observe overall load, run queue, memory, and I/O
vmstat 1

# View processes and threads consuming CPU
pidstat -u -t -p <PID> 1

# Quick overview of system status
top
```

In `vmstat`, ignore or separately evaluate the first line if it reports averages since boot. Subsequent lines reflect each sampling interval. Field `r` approximates runnable tasks waiting for or using CPU; `b` represents tasks in uninterruptible sleep. Read alongside `mpstat`, because a single average hides which core is saturated.

On Windows, you can use Performance Monitor or PowerShell:

```powershell
# System-wide CPU
Get-Counter '\Processor(_Total)\% Processor Time'

# Per-process CPU
Get-Counter '\Process(*)\% Processor Time'
```

Counter names and core-count normalization may differ across Windows versions. When monitoring database processes, filter the exact instance instead of taking only the total across all processes.

## 3. Memory: Available RAM, Cache, Swap, and Allocation Pressure

Databases use memory for data pages, indexes, sort/hash work areas, internal caches, and transaction state. Memory shortages can increase physical reads, cause queries to spill work areas to disk, trigger swapping, or even cause the OS to terminate the process.

### Correctly Interpreting Used RAM

RAM serves multiple purposes: processes, kernel, page cache, buffer cache, and other services. On Linux, looking only at the `used` column is insufficient to conclude the host is out of RAM. Memory used for OS caches can be reclaimed when applications need it.

`MemAvailable` in `free` estimates how much memory can be allocated to applications without significant swapping. It is generally more useful than subtracting `free` from total RAM. Still, inspect trends over time and cgroup limits, because available RAM on the host does not mean a container is permitted to use all of it.

Key concepts:

- **RSS (Resident Set Size):** process pages currently resident in RAM; some shared regions may be counted in the RSS of multiple processes.
- **Virtual memory:** virtual address space mapped by the process; not equivalent to physical RAM in use.
- **Page cache:** OS cache for file contents; can speed up reading data or logs already cached.
- **Swap:** storage space used to hold memory pages evicted from RAM. Continuous swap activity can sharply increase latency.
- **Page fault:** accessing a page not present in the current memory mapping. Minor faults can be resolved without disk reads; major faults typically require I/O to load the page.
- **OOM (Out Of Memory):** condition where the OS or container memory manager cannot allocate more memory and may kill a process.

### Metrics to Monitor

| Metric | Warning Sign | Possible Impact |
|---|---|---|
| MemAvailable / Available MBytes | Continuously dropping, near allocation limits | Difficulty allocating more RAM |
| Swap in/out | Sustained rising activity | Memory accesses may have to wait on disk |
| Major page faults | Rising alongside latency | Pages may need to be loaded from storage |
| DB process RSS | Growing rapidly or near limits | Risk of hitting quotas or OOM |
| DB cache/buffer hit | Dropping while physical reads rise | More reads must go down to storage |
| Spill to disk | Sort/hash spilling to temporary files | Queries incur extra I/O and duration |
| OOM events | Kill events or allocation failures | Processes may be stopped, transactions interrupted |

Not all swap activity causes problems. Rarely accessed pages can sit in swap without noticeable impact. What matters is continuous swap-in/swap-out rising alongside latency, major faults, and memory pressure.

### Observation Commands on Linux

```bash
# RAM, cache, and swap
free -h

# Periodic paging, swap, run queue, and I/O
vmstat 1

# Per-process memory and page faults
pidstat -r -p <PID> 1

# Process memory regions and limits (if permitted)
cat /proc/<PID>/status
```

In container environments using cgroup v2, files such as `memory.current`, `memory.max`, and `memory.events` can report current memory usage, limits, and threshold events. Exact paths depend on runtime and cgroup mounts. When `memory.events` records `oom` or `oom_kill`, inspect container and process logs around that timestamp.

On Windows, monitor `Memory\Available MBytes`, `Memory\Committed Bytes`, `Memory\Pages/sec`, along with process working set via Performance Monitor or `Get-Counter`. `Pages/sec` alone does not prove a problem: cross-check against page faults, paging I/O, application latency, and available RAM.

### Connecting OS Memory with the DB Buffer Pool

The DBMS typically maintains its own cache. The OS also maintains a page cache. Depending on file access configuration and DBMS behavior, both cache layers may coexist or the DB may use I/O modes that bypass or limit page cache usage. Therefore, do not mechanically sum RSS, buffer pool size, and page cache and assume that represents distinct RAM usage.

When DB cache hits drop, examine the working set, sort/hash work memory, page cache, and process limits. Increasing the buffer pool reduces RAM left for the OS and other processes. A configuration that improves DB cache hits while pushing the host into swap or OOM can make the whole system slower.

## 4. Disk and Storage: IOPS, Throughput, Latency, and Queues

Databases routinely read data pages, write logs, flush checkpoints, create temporary files, and read backups. Storage performance depends on more than capacity. Observe operations per second, data transfer rate, per-operation latency, and queue depth.

### Four Main Metric Groups

- **IOPS:** read/write operations per second. Workloads with many small reads can demand high IOPS even when total bytes transferred are modest.
- **Throughput:** bytes read/written per second, typically MB/s or MiB/s. Sequential scans and backups often consume significant throughput.
- **Latency:** time to complete a single I/O operation. Rising latency stalls queries, especially for random reads or synchronous writes.
- **Queue depth:** number of I/O requests waiting or currently serviced by the device. Sustained rising queue depth can indicate the device is receiving load beyond what it can serve efficiently.

Operation size also matters. 10,000 IOPS of 4 KiB operations produces very different throughput from 10,000 IOPS of 64 KiB operations. Cross-check both IOPS and throughput to understand workload shape.

### Reading Device Metrics

On Linux, `iostat -xz 1` typically displays fields such as:

| Field | Meaning |
|---|---|
| `r/s`, `w/s` | Read/write operations per second |
| `rkB/s`, `wkB/s` | Read/write data rate per second |
| `r_await`, `w_await` | Average read/write operation time, including wait and service time as measured by the tool |
| `aqu-sz` | Average queue depth |
| `%util` | Percentage of time the device had at least one active I/O as computed by the tool |

Example:

```bash
# Monitor each block device every second
iostat -xz 1

# Monitor I/O per process
pidstat -d -p <PID> 1

# View devices, filesystems, and mounted capacity
lsblk
df -h
```

Do not rely on `%util` as the sole criterion. For modern storage devices supporting parallel I/O processing, `%util` near 100% does not necessarily mean the device has exhausted capacity. Check latency, throughput, IOPS, queue depth, and limits of the specific device or cloud volume in use.

Similarly, `await` is an average; individual operations can be much slower. Compare with latency percentiles if provided by the storage platform or monitoring system. If only averages are available, examine distributions and spike timestamps.

### Distinguishing Database I/O Paths

Not all I/O has the same characteristics:

- **Data files:** reading pages needed by queries and writing modified pages according to DBMS mechanics.
- **Transaction log/WAL:** sequential writes typically requiring flushes at commit. Log write latency can directly affect commit duration.
- **Temporary files:** used for sorts, hashes, spills, or large queries. Rising temp file I/O can point to undersized work memory or queries processing too much data.
- **Checkpoints and background writer:** writing dirty pages to disk; bursty activity can create write spikes.
- **Backups and archives:** reading or writing large volumes, potentially competing for bandwidth with interactive workloads.

If data files and WAL reside on different volumes, measure each volume separately. If multiple volumes share the same physical device or the same underlying cloud storage tier, separating mount points does not guarantee independent I/O capacity.

Filesystem capacity must also be checked. A disk with spare IOPS can still fail writes if the filesystem is nearly full, runs out of inodes, or logs grow rapidly. Use `df -h` for space and `df -i` for inodes on Linux; on Windows, check volume space and related storage quotas.

On Windows, Performance Monitor can track `PhysicalDisk` or `LogicalDisk`, such as `Avg. Disk sec/Read`, `Avg. Disk sec/Write`, `Disk Reads/sec`, `Disk Writes/sec`, `Disk Bytes/sec`, and `Current Disk Queue Length`. Select the right volume/device instance and cross-check with virtualization or cloud storage metrics if applicable.

## 5. Network: Throughput, Latency, Packet Loss, and Connections

Networking affects application-to-DB connections, inter-node communication, replication, remote backups, and network-attached storage. A query may execute quickly inside the DB while the application still receives results slowly if the path suffers high RTT, retransmissions, or saturated bandwidth.

### Key Network Metrics

- **Throughput:** bytes or bits transferred per second inbound and outbound.
- **RTT (round-trip time):** time for a packet to reach its destination and a response to return. High RTT amplifies the cost of sequential round trips.
- **Packet loss and retransmission:** lost packets or retransmitted segments; typically raises latency and lowers effective throughput.
- **Errors and drops:** interface errors or packets dropped due to queues, configuration, or device limits.
- **Connection count and socket state:** open connections, wait states, backlogs, and abnormal connections.
- **Bandwidth/queue saturation:** link or network queue reaching capacity, forcing packets to wait or drop.

Increasing connection count does not necessarily increase throughput. Too many concurrent connections increase context switching, socket memory, TLS handshakes, and DB sessions. Bounded connection pools generally control load better.

### Observation Commands on Linux

```bash
# Per-interface throughput and errors
sar -n DEV 1

# Interface error and drop counters
ip -s link

# Socket and connection summary
ss -s

# System-wide TCP statistics
nstat

# TCP details for active sockets
ss -ti
```

Counters from `ethtool -S <interface>` can expose additional driver or NIC errors, though field names depend on the vendor. Do not directly compare differently defined fields across different network card models.

On Windows, monitor `Network Interface(*)\Bytes Total/sec`, `Packets Received Errors`, `Packets Outbound Errors`, and TCP retransmission counters in Performance Monitor. `Get-NetAdapterStatistics` also checks packet errors or drops on adapters.

### Distinguishing Network Latency from Query Latency

Application-side query duration can include connecting, sending commands, DB processing, transferring results, and decoding data. If the DB reports low execution time while application time is high, check:

- Time spent waiting to acquire a connection from the pool.
- RTT between the application and the DB.
- Number of sequential round trips made by the application.
- Row count and payload size returned.
- Retransmissions, packet drops, and interface status.
- Network paths to replicas or storage if the query reads/writes through them.

A query returning hundreds of thousands of records can spend significant time transferring data even with a fast execution plan. In such cases, reducing columns, filtering closer to the DB, or paginating can help more than adding an index.

## 6. Resources in Virtual Machines and Containers

In virtualized environments, host and guest metrics can differ. A VM sees its allocated vCPUs and RAM, yet the hypervisor still shares physical hardware. Rising CPU steal indicates CPU contention at the hypervisor level. Virtualized storage or networking can also be throttled by the host layer.

In containers, cgroup limits may be lower than host-wide resources:

- CPU quotas can cap the total CPU time a container may consume per period.
- CPU throttling can occur even when host-wide CPU is unsaturated.
- Memory limits can trigger OOM inside a container even while the host has free RAM.
- I/O controllers can cap a container's throughput or IOPS.

On Linux cgroup v2, useful files typically include `cpu.max`, `cpu.stat`, `memory.current`, `memory.max`, `memory.events`, and `io.stat`. Exact names and paths depend on runtime configuration. Compare usage against the limits of the specific cgroup containing the DB process.

If the database runs in Kubernetes, distinguish container requests and limits, throttling state, memory working set, and node pressure. A CPU request does not guarantee exclusive access to that CPU amount at all times; the CPU limit acts as the upper cap in common configurations.

A container diagnostic workflow should inspect all of:

1. Node metrics.
2. Pod/container metrics.
3. DB process metrics.
4. Configured CPU, RAM, and I/O limits.
5. Restart, OOMKilled, throttling, or eviction events.

Looking only at node metrics can miss a throttled container. Looking only at container metrics can miss an under-resourced node or saturated shared storage.

## 7. Cross-Checking Metrics to Locate Bottlenecks

Read metrics over the exact same time window, then cross-check against DB and application state. The table below guides hypothesis formation rather than serving as automatic conclusion rules.

| Observed Combination | Hypothesis to Test | Next Evidence to Gather |
|---|---|---|
| High CPU, high run queue, normal I/O latency | Compute bottleneck or excessive concurrent work | Per-query CPU time, execution plans, worker counts, throttling |
| Low CPU, rising iowait, rising await | Storage responding slowly | IOPS, queue depth, data/log/temp volumes, DB I/O waits |
| Dropping available RAM, rising swap-in/out and major faults | Memory pressure | RSS, cgroup limits, OOM events, DB cache and spills |
| High disk throughput, latency rising with it | Large data scans or competing read/write jobs | Query fingerprints, batches, backups, checkpoints, temp files |
| Rising network retransmits/drops, low DB execution time | Network path or NIC issue | RTT, interface errors, sockets, firewalls, intermediate links |
| Low host CPU but container CPU throttled | Cgroup limits | `cpu.stat`, quotas, limits, and container metrics |
| Rising CPU steal and CPU-bound latency | Hypervisor resource contention | Host/hypervisor metrics and spike timestamps |
| Stable I/O but rising lock waits | Transaction contention | Blocking sessions, transaction age, deadlocks, lock ordering |
| Normal host but rising pool wait | Application lacks available connections or holds them too long | Pool active/idle counts, connection hold time, request queues |

An important point: high `iowait` does not identify which process is waiting and is not sole proof of a storage bottleneck. Likewise, high disk `%util` does not prove a device is out of capacity; rising retransmits do not necessarily point to the DB host's NIC. Gather multiple pieces of evidence and isolate along the request path.

## 8. Example Diagnosis of a Slow Query

Suppose users report that the transaction history screen is slow in the morning. The application logs p95 jumping from 180 ms to 1.4 seconds. The DB query's execution time increases, while call counts and filter parameters remain nearly unchanged.

### Step 1: Cross-Check CPU

Host-wide CPU is around 35%, the run queue does not grow, and DB process CPU time does not rise significantly. This makes CPU saturation a weak hypothesis, though it does not yet rule out a single core or container limit. Checking per-core metrics and cgroups shows no meaningful throttling.

### Step 2: Cross-Check Memory

Available RAM is steady, there is no sustained swap-in/swap-out, major page faults do not increase, and the DB records no new spills. Memory pressure is not the priority hypothesis at this point.

### Step 3: Cross-Check Disk

During the same window, `r_await` on the data-file volume rises sharply, queue depth grows, and the query's physical reads increase. The WAL volume shows no corresponding change. A background reporting job has just started scanning multiple historical partitions.

### Step 4: Cross-Check Network and DB

RTT, retransmissions, and packet drops are unchanged. The execution plan shows the query reading more pages than expected; the reporting job is competing for I/O on the same volume. These facts align with the hypothesis of storage contention caused by the background workload.

### Step 5: Test a Change and Verify

You can try staggering job schedules, rate-limiting batch reads, or running the report on a replica if replication lag is acceptable. After the change, re-run the same workload and measure interactive query p95, `r_await`, queue depth, physical reads, job completion time, and replication lag.

If p95 drops while the job misses its business deadline, the overall solution is not yet satisfactory. Find a balance between interactive latency and background task completion time.

## 9. Practical Collection and Correlation Workflow

An investigation should have a clear scope so results are reproducible:

1. **Define the symptom.** Record the affected query or endpoint, start time, user scope, and p95/p99 shift.
2. **Select a baseline window.** Pick a pre-incident window with comparable workload; avoid comparing off-peak hours to peak hours.
3. **Align timestamps.** Ensure application, DB, OS, and infrastructure platform logs have clear timezones and synchronized clocks.
4. **Record host metrics.** Per-core CPU, run queue, available memory, swap, page faults, IOPS, throughput, latency, queue depth, and network errors.
5. **Record process metrics and limits.** DB CPU/RSS/I/O, cgroup quotas, memory limits, container restarts, and VM health.
6. **Record DB metrics.** Query fingerprints, execution plans, actual rows, buffer hits, physical reads, lock waits, commit latency, and replication lag.
7. **Correlate events.** Check scheduled jobs, backups, checkpoints, deployments, configuration changes, and concurrent activity.
8. **State a testable hypothesis.** For example: a large read job increased queue depth on the data volume; or CPU quota throttled the DB process.
9. **Make a controlled change.** Change only the chosen factor, hold load conditions steady, and record before/after configuration.
10. **Verify holistically.** Compare p95/p99, throughput, errors, host resources, DB metrics, and side effects on related workloads.

For extended investigations, use periodic collectors such as `sar` or a monitoring platform to retain history. Point-in-time commands are only useful if run during the incident. Keep sufficient resolution to catch spikes while avoiding overly aggressive sampling that adds load or unnecessary metric volume.

## 10. Building a Quick Inspection Command Set

Example on Linux:

```bash
# Per-core CPU
mpstat -P ALL 1

# Per-process CPU and I/O
pidstat -u -d -p <PID> 1

# Memory, swap, run queue, and paging
free -h
vmstat 1

# Per-device I/O
iostat -xz 1

# Network interfaces and TCP
sar -n DEV 1
ip -s link
ss -s
nstat
```

You do not need to run every command simultaneously on every host. Choose appropriate tools, verify permissions and installation beforehand, and save outputs with timestamps. On Windows, use Performance Monitor or `Get-Counter` for CPU, memory, physical disk, and network interface; Resource Monitor can help observe live processes and I/O.

When inspecting process state on Linux, `pidstat` and `/proc/<PID>/status` tie metrics to a process. If the PID changes after a restart, re-identify the active process rather than using the stale PID. Some DBMSs spawn multiple child processes; parent process totals may not include or represent the entire process group as expected.

## 11. Mistakes When Interpreting Metrics

- **Concluding from average CPU:** one core can be saturated while host-wide CPU remains low.
- **Equating load average with CPU utilization:** load average also counts uninterruptible-sleep tasks and depends on core count.
- **Treating RAM used as RAM exhausted:** page cache is reclaimable; inspect available memory, swap, and real pressure.
- **Treating any swap activity as a bug:** distinguish cold pages sitting in swap from continuous swap-in/out driving latency.
- **Using %util as the sole disk conclusion:** also check latency, IOPS, throughput, and queue depth.
- **Looking only at host-wide I/O:** can miss a saturated WAL volume, temp volume, or specific device.
- **Assuming low network throughput means a healthy network:** high RTT, packet loss, or connection limits can still cause slowdowns.
- **Ignoring container quotas and steal time:** the host may look idle while the workload is actually throttled.
- **Comparing non-equivalent time windows:** differing user counts, data, cache states, and running jobs invalidate comparisons.
- **Reading metrics without execution plans and wait events:** makes it easy to confuse CPU-bound queries, I/O-waiting queries, and lock-blocked transactions.

## 12. Checklist Before Concluding a Bottleneck

| Question | Checked? |
|---|---|
| Do metrics share the same timestamps and host/container/process scope? |  |
| Have per-core CPU, run queue, steal, and throttling been reviewed? |  |
| Have available memory, swap, page faults, OOM, and cgroup limits been checked? |  |
| Are data, WAL/log, temp, and backup separated by volume? |  |
| Have IOPS, throughput, latency, queue depth, and filesystem space been cross-checked? |  |
| Have network RTT, retransmits, drops, errors, and connection pool waits been reviewed? |  |
| Are query fingerprints, execution plans, lock waits, and DB wait events from the same timestamp? |  |
| Did background jobs, backups, checkpoints, or config changes overlap with the window? |  |
| Did post-change measurements verify related workloads and correctness? |  |

## 13. Decision-Making Principles

CPU, memory, disk, and network are segments of a single execution pipeline. High CPU can result from compute-heavy queries; low CPU with high I/O latency can point to storage waits; insufficient memory can force queries to spill or swap; poor networking can stall applications even after the DB finishes processing. Every hypothesis must be tested with metrics at the right scope.

Once you identify the limiting resource, connect it to database mechanics: which query reads too many pages, which transaction holds locks, which batch generates logs, or which result transfers too much data. After tuning indexes, SQL, concurrency, job schedules, or resource settings, re-measure under identical conditions and check for side effects.

A strong conclusion clearly states the symptom, evidence, most likely root cause, tested change, and post-change measurement results. This approach turns operating system metrics into a database performance diagnostic tool rather than a collection of disconnected charts.
