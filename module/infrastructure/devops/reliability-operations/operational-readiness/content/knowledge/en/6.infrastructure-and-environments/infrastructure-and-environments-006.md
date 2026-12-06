# Checking Disk Space, Inodes, and Shared Resources

Before putting a service into production, the team must verify that infrastructure has enough storage capacity and resources to sustain operation under normal conditions, peak hours, and incidents. Verification does not stop at asking "how many GB are free on disk." A filesystem can run out of inodes while plenty of byte capacity remains; a volume can have free space yet be throttled by IOPS or throughput; a node can have spare CPU and memory while multiple workloads sharing storage drive up I/O latency.

Within **DevOps Reliability Operations – Operational Readiness**, checking disk space, inodes, and shared resources helps teams catch risks of full filesystems, metadata exhaustion, I/O bottlenecks, quota breaches, or resource contention early. Results must be captured as evidence for the Operational Readiness Review (ORR), tied to alert thresholds, expansion plans, owners, and response runbooks.

## Resource Types to Check

A service typically consumes multiple resource layers simultaneously. Identify which layers have dedicated limits and which are shared with other workloads.

| Resource | What to inspect | Risk when exhausted or overloaded |
|---|---|---|
| Filesystem capacity (bytes/blocks) | Total capacity, used, free, percent used, and growth rate | Unable to write data, logs, temp files, or transaction records |
| Inodes | Total inodes, used inodes, free inodes, and file creation rate | Unable to create new files even though byte space remains |
| Volume size and quotas | Volume size, quota limits by user/group/directory/project | Workload hits quota even though filesystem or storage pool has free space |
| Storage IOPS and throughput | Read/write operations per second, MB/s, latency, and queue depth | Slow requests, timeouts, growing backlogs, or stalled batch jobs |
| Node/container resources | Ephemeral storage, image layers, writable layers, container logs, and volume mounts | Pod eviction, node entering `DiskPressure`, or workload write failures |
| Shared storage | Backend capacity, tenant limits, metadata operations, networking, and contention | One workload degrades other services sharing the backend |
| Other shared resources | CPU, memory, network bandwidth, file descriptors, connection pools, and platform quotas | Resource contention, rejected connections, or wide-area degradation |

Not every resource type is measured by the same tool. `df` shows filesystem capacity and inodes, but not remaining volume IOPS. Storage provider consoles show volume limits and latency, while OS metrics reveal device queues and I/O-generating processes. Combine these viewpoints.

## Distinguishing Disk Space and Inodes

### Byte/Block Capacity

Filesystems store file contents in blocks. As large files are written, allocated block space grows. When no blocks remain, writes can fail with errors like `No space left on device`, preventing applications from creating new files or updating data.

Common consumers include:

- Application logs, OS logs, and audit logs.
- User uploads, documents, images, videos, or user data.
- Database data files, transaction logs, WAL, journals, and temporary files.
- Cache files, artifacts, downloads, and packages.
- Snapshots, local backups, and temporary copies created during deployments.
- Container images, writable layers, and ephemeral storage.

"Used" capacity must be interpreted in the context of the exact filesystem and mount point. A directory may reside on a separate filesystem; mounting over an existing directory can hide older data beneath; containers may see different filesystems or volumes than the host. Always verify mount points and filesystem boundaries before drawing conclusions.

### Inodes

An inode is the metadata structure a filesystem uses to track files and directories. Each filesystem object typically requires an inode, meaning large numbers of small files can exhaust inodes before byte capacity runs out.

For example, a cache directory holding millions of tiny files of a few hundred bytes each can consume very few GB yet exhaust almost all inodes. Once inodes are exhausted, applications cannot create new files or directories even when `df -h` shows plenty of free space.

Common high-inode consumers include:

- Caches creating small files per request or per user.
- Session files, temporary files, and lock files.
- Queues or spools storing each message as a separate file.
- Build directories, package caches, and artifacts containing many small files.
- Per-request, per-tenant, or daily split log files.
- Upload directories lacking file-count limits.

Track both percentage of blocks used and percentage of inodes used. You cannot infer ample free inodes solely from free gigabytes.

## Identifying Exact Filesystems, Mount Points, and Volumes

Before measuring, list where the service reads and writes data:

- Root filesystem and mount points such as `/var`, `/var/log`, `/tmp`, `/opt`, or application data directories.
- Database data directories, transaction logs, and backup directories.
- Volumes mounted from block storage, network file systems, or persistent volumes.
- Container log directories and writable layers.
- Node and pod ephemeral storage and image/container runtime directories.
- Temporary directories created during builds, deploys, restores, or batch jobs.

A mount map prevents overlooking a separate volume or confusing host capacity with container capacity. For network storage, identify filesystem mounts, per-tenant quotas, and provider-enforced backend limits.

On Linux, the following commands give an initial view:

~~~bash
# View filesystems, types, capacity, and mount points
df -hT

# View inode usage per filesystem
df -i

# View block devices, filesystems, and mount relationships
lsblk -f
findmnt

# View the mount for a specific path
findmnt /var/lib/my-service
~~~

`df -hT` shows human-readable capacity and filesystem types; `df -i` shows inode counts. `lsblk -f` identifies block devices and filesystems, while `findmnt` reveals which mount backs a path. These provide filesystem-level visibility; quotas, volume limits, and storage backend capacity must be checked separately.

Store outputs alongside timestamp, host/node, environment, mount point, and workload version. A single `df` snapshot cannot forecast trends without historical data.

## Tracing Sources of Space and Inode Consumption

When a filesystem grows rapidly, the next step is locating which directory or workload drives the growth. Avoid running heavy recursive scans on large production filesystems during peak hours without assessing impact.

### Finding Directories Using the Most Space

With GNU `du`, inspect usage by directory within the same filesystem:

~~~bash
# Summarize first-level directories under /var
sudo du -xhd1 /var

# View largest subdirectories within a target tree
sudo du -xhd1 /var/lib/my-service | sort -h
~~~

Depending on OS version, `du` flags may vary. The `-x` flag prevents crossing into other filesystems, avoiding double-counting mounted volumes underneath. On large directories, narrow the scope, pick a safe time window, and consider existing telemetry or indexes.

### Finding Directory Trees with Many Files

To investigate inodes, count files within a known scope:

~~~bash
# Count files on the same filesystem inside the application directory
sudo find /var/lib/my-service -xdev -type f | wc -l

# Inspect subdirectories likely holding caches or temp files
sudo find /var/lib/my-service -xdev -maxdepth 2 -type d
~~~

Scanning an entire directory tree generates significant I/O and CPU. With millions or billions of files, use existing metrics, specialized inventory tools, or run scoped, controlled checks. Do not delete files merely because they are numerous or old; verify owner, retention policies, and how the application uses them.

### Checking Deleted Files Still Holding Space

A common confusion arises when files are unlinked from a directory while a process still holds an open file descriptor. `du` no longer sees the filename, yet blocks remain allocated and `df` continues reporting the space as used.

~~~bash
# List deleted files still held open by processes
sudo lsof +L1
~~~

If large deleted-but-open files appear, identify the process and owner. Restarting or signaling the process to close the file frees the space, but must follow runbooks and impact assessment; never kill production processes arbitrarily.

### Reconciling df and du

`df` measures filesystem-level usage, whereas `du` sums sizes of files it can traverse. Discrepancies stem from deleted-but-open files, root-reserved blocks, filesystem metadata, snapshots, mount points, sparse files, or access permissions. Large discrepancies must be explained before concluding there is a space leak.

## Checking IOPS, Throughput, and I/O Latency

Free space does not prove storage can sustain the workload. A volume can be 70% free yet hit IOPS, throughput, or storage backend limits. Symptoms include rising read/write times, waiting requests, prolonged database checkpoints, or growing queue backlogs.

Inspect these metrics together:

- **IOPS:** read/write operations per second.
- **Throughput:** bytes read/written per second, typically MB/s.
- **Latency:** time to complete I/O operations; inspect percentiles if supported.
- **Queue depth:** I/O requests queued or in flight.
- **Read/write mix:** ratio and block sizes of reads versus writes.
- **Burst credits or shared caps:** some volume types or platforms use burst buckets, quotas, or instance/backend-wide caps.

On Linux, `iostat` helps inspect device activity:

~~~bash
# Install sysstat first if the OS does not include this tool
iostat -xz 1

# Observe overall I/O pressure and system run queues
vmstat 1
~~~

Column names and interpretation depend on kernel version, device, and tooling. For example, `%util` on a device does not always reflect true saturation on parallel storage devices or cloud backends. Cross-check with latency, queue depth, and provider metrics.

If multiple services share a volume or storage pool, analyze per workload or tenant if platform metrics support it. Aggregate device IOPS can mask one workload generating most of the load and degrading sibling services. Where needed, apply quotas, QoS, workload isolation, batch throttling, or move lower-priority data to suitable storage.

## Shared Resources and Contention Risks

Shared resources are limits consumed jointly by multiple processes, containers, pods, VMs, or services. A service may perform well in isolation yet degrade when another workload spikes. ORR must identify shared boundaries and provide evidence that the service still meets targets under expected contention.

### Shared Storage and Network File Systems

For NFS or shared file storage services, check:

- Quotas per filesystem, directory, user, group, or tenant.
- Total capacity and inodes on both client and backend sides where exposed.
- Service limits on throughput, IOPS, or metadata operation rates.
- Mount latency, connection errors, retries, and behavior when the backend is temporarily unavailable.
- Usage by sibling workloads sharing the backend and potential noisy-neighbor impact.
- Snapshot, backup, retention policies, and recovery duration.

A network filesystem may have free capacity yet stall on creating, listing, or deleting small files due to metadata operation limits. For small-file workloads, test metadata operations alongside sequential reads/writes.

### Block Storage and Per-Volume/Instance Limits

For block storage, capacity, IOPS, and throughput can depend on volume type, volume size, provisioned performance settings, instance type, or account-wide caps. Check specifically:

- Provisioned capacity versus actual filesystem capacity.
- Maximum IOPS/throughput and current performance.
- Burst credits, quotas, and per-instance or per-host caps.
- Snapshots, resizing, attach/detach, and operation completion times.
- Online expansion support, partition/filesystem extension prerequisites, and rollback procedures.

Expanding a volume at the cloud layer does not always automatically expand the inner filesystem. Verify device, partition, and filesystem expansion procedures for the OS/filesystem type, backed by backups and runbooks.

### Node and Container Resources

In container environments, distinguish:

- **Persistent volumes:** data that must survive pod lifecycles, such as application data or databases.
- **Ephemeral storage:** temporary node-local data such as writable layers, container logs, image caches, and temp directories.
- **Node filesystems:** OS and container runtime filesystems shared across multiple pods.
- **Volume mounts:** filesystems or volumes mounted into containers with their own quotas and limits.

In Kubernetes, nodes can enter `DiskPressure` when space or inodes on relevant filesystems drop below eviction thresholds. Pods can be evicted if they exceed ephemeral storage limits or if the node must reclaim space. Signals such as `nodefs.available`, `nodefs.inodesFree`, `imagefs.available`, and `imagefs.inodesFree` commonly govern storage management; exact names and filesystem splits vary by Kubernetes version and container runtime.

Basic inspection commands:

~~~bash
# View nodes and condition status
kubectl get nodes
kubectl describe node <node-name>

# View running pods across nodes and abnormal pod states
kubectl get pods -A -o wide

# View persistent volumes and claims
kubectl get pv
kubectl get pvc -A

# View workload ephemeral storage requests/limits
kubectl describe pod <pod-name> -n <namespace>
~~~

If authorized and the container includes the tools, inspect filesystems from inside a pod:

~~~bash
kubectl exec -n <namespace> <pod-name> -- df -h
kubectl exec -n <namespace> <pod-name> -- df -i
~~~

`kubectl describe node` shows conditions, allocatable capacity, and events; `describe pod` shows requests/limits and eviction status if applicable. Running `df` inside a container reflects only filesystems visible in the container's mount namespace and does not replace checking nodes and storage backends.

Example ephemeral storage limits on a container:

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Requests let the scheduler account for temporary storage needs during pod placement; limits cap container consumption per platform enforcement. Size requests/limits to match real logs, caches, and temp files. If an app writes critical data to the writable layer instead of a persistent volume, data is lost when the pod is replaced.

### Other Shared Resources

Checking disk capacity frequently uncovers broader contention points:

- Node or VM CPU and memory, especially when batch jobs, backups, and live traffic overlap.
- Network bandwidth and packet rates between nodes and storage backends.
- File descriptors, process/thread limits, and connection pools.
- API quotas, database connections, worker counts, and provider service limits.
- Namespace, project, tenant, or cloud account resource caps.

When one workload spikes, it can saturate shared connection pools or bandwidth, causing sibling services to time out even while filesystems have free space. Service profiles and capacity plans must document these per-layer limits instead of merely summing allocated totals.

## Setting Alert Thresholds and Forecasting Exhaustion

Alert thresholds must account for growth rate, response time, and resource expansion lead time. A static rule like "alert at 90% disk" may fire too late for a filesystem growing at 20 GB/hour, or be overly noisy on a large, static volume.

Monitor at minimum:

- Free capacity in bytes and percentage.
- Free inodes in count and percentage.
- Capacity and inode growth rates per hour/day.
- Forecasted time to warning or full thresholds.
- IOPS, throughput, latency, and queue depth.
- Remaining quotas and snapshot/backup status.
- `DiskPressure`, evictions, volume errors, and storage events.

### Estimating Time Remaining

If usage grows relatively steadily, estimate:

~~~text
Time to full =
  free capacity / capacity growth rate
~~~

For example, a filesystem with 200 GB free growing at 20 GB/day has roughly 10 days before exhaustion if growth stays constant. If provisioning extra storage takes 3 business days, do not wait until day 9 to act. Include headroom for peak hours, batch runs, snapshots, and variance.

The same math applies to inodes:

~~~text
Time to inode exhaustion =
  free inodes / inode creation rate
~~~

Calculate both forecasts independently. A filesystem can hit its inode limit before its byte limit, or vice versa.

### Choosing Appropriate Thresholds

Levels like 70%, 80%, or 90% can serve as discussion baselines, not universal standards. Thresholds depend on:

- Normal growth rate and peak-period growth rate.
- Volatility and burst potential.
- Time needed to investigate, safely clean up, expand volumes, or shift workloads.
- Service criticality and consequences of write failures.
- Mandatory reserve space for databases, filesystem metadata, backups, and recovery actions.
- Platform auto-expansion capabilities and quota ceilings.

An alert design might trigger Warning at 14 days projected time-to-threshold and Critical at 3 days or upon breaching an approved operational threshold. These numbers are illustrative; calibrate them to real growth rates and remediation times. Alerts should route to actionable owners with linked runbooks.

## Pre-Production Verification Workflow

A verification pass can follow this sequence:

### 1. Map Where the Service Reads and Writes

List mount points, volumes, PVCs, log directories, data directories, caches, temp directories, image storage, and backup locations. Record storage type, owner, environment, and whether data must persist across instance/pod lifecycles.

### 2. Measure Current Space and Inodes

Collect `df -hT`, `df -i`, volume sizes, and quotas. Record timestamp, mount point, node, pod, or workload. Verify dedicated filesystems for critical data and backend-level limits.

### 3. Identify Consumption Sources and Trends

Analyze large directories, high-file-count trees, log files, caches, temp files, database logs, and deleted-but-open files. Compare historical trends to separate normal growth from anomalies.

### 4. Test Performance and Contention

Observe IOPS, throughput, latency, queue depth, and backend metrics. Test live workloads running alongside batch jobs, backups, restores, or maintenance tasks. Identify quotas, noisy neighbors, and per-node/instance caps.

### 5. Forecast and Test Boundary Conditions

Project capacity and inodes over a timeframe matching the service lifecycle. In a safe environment, test behavior near full disk, at quota ceilings, under slow storage, or on lost mounts. Verify the application fails gracefully without corrupting data and can recover.

### 6. Confirm Operational Controls

Verify alerts, routing paths, runbooks, access permissions, volume expansion procedures, retention, backups, and restores. Ensure on-call responders know how to pinpoint growing workloads, shed load, and escalate.

### 7. Document Results and Owners

Archive measurement evidence, forecast assumptions, unverified limits, findings, severities, actions, assignees, and due dates. Findings risking inability to write critical data or recover must be evaluated against Go/Conditional Go/No-Go criteria.

## Runbook for Abnormal Space or Inode Growth

When an alert fires, responders must act safely to avoid disrupting the service or deleting essential data.

### Step 1: Confirm Scope and Impact

- Identify affected host, node, pod, filesystem, mount point, or volume.
- Check byte capacity and inodes with appropriate tools.
- Inspect application logs, kernel events, storage alerts, and pod/node status.
- Determine which operations are failing: logging, uploads, temp files, database writes, or queue processing.
- Assess which sibling services share the filesystem or backend.

### Step 2: Locate the Source of Consumption

- Compare usage by directory within safe scope.
- Check log rotation, caches, temp files, batch outputs, and local backups.
- Check deleted-but-open files if `df` and `du` diverge sharply.
- In Kubernetes, inspect which pods consume the most ephemeral storage and whether nodes show `DiskPressure`.
- For shared storage, check quotas, tenants, and backend metrics.

### Step 3: Slow Growth and Restore Headroom

Prioritize runbook-approved actions such as pausing non-essential batch jobs, throttling write rates, reducing log verbosity per policy, expanding volumes, or migrating data per procedure. If cleanup is required, remove only files confirmed disposable within retention policies. Never delete database files, WAL, journals, queues, or audit logs directly to free space.

### Step 4: Recover and Verify

After remediation, confirm block and inode headroom are restored, applications write successfully, databases operate normally, queue backlogs drain, and alerts return to healthy state. If processes or pods were restarted, verify no transactions or data were lost or duplicated.

### Step 5: Record Root Cause and Prevention

Document timeline, before/after usage, offending workload, actions taken, and user impact. Create follow-ups to adjust retention, quotas, capacity, autoscaling, alerts, or architecture if the root cause can recur.

## Example: File-Processing Service on Kubernetes

Suppose a service accepts user file uploads, writes metadata to a database, and processes files via workers. API pods write temporary files to ephemeral storage before moving them to a persistent volume; workers create many small files to track tasks. Other pods on the same node also write logs to the node filesystem.

During pre-production checks, the team records:

| Component | Illustrative observation | Risk to evaluate |
|---|---|---|
| API pod ephemeral storage | 2 GiB request, 5 GiB limit | Concurrent large uploads could breach limit |
| Node filesystem | Holds image cache, container logs, and writable layers | Multiple pods could trigger `DiskPressure` |
| Worker temp directory | Creates many small files per task | Inodes could exhaust before byte capacity |
| Persistent volume | Free space remains, but IOPS spikes during batch runs | Workers could slow down API writes |
| Shared storage backend | Multiple services share quotas and throughput | One tenant could cause noisy-neighbor impact |

The team tests with expected concurrent uploads, monitors space and inodes throughout, and runs worker batches at peak load. They confirm alerts for node filesystem, ephemeral storage, and inodes route to the right channel, and test behavior when workers pause and queue backlog grows.

Testing reveals workers create temp files and delete them only upon task completion. During prolonged failures, leftover files rapidly consume inodes. The team updates workers to enforce retention on finished temp files, cap concurrent tasks, and add inode growth-rate alerts. The runbook details how to identify task ownership of files and safe cleanup steps. ORR archives test results, request/limit configs, dashboards, and action owners.

This example shows that checking byte capacity alone misses inode exhaustion and storage contention risks. Evaluate the entire data path from request ingestion through processing completion.

## Evidence Required in Operational Readiness Reviews

Reviewers should request verifiable evidence:

- Inventory of filesystems, mount points, volumes, PVCs, quotas, and data owners.
- Measurements of byte capacity, inodes, and growth trends over an appropriate period.
- Analysis of top consumers and high-file-count directory trees.
- IOPS, throughput, latency, and quota limits of storage backends.
- Node/container metrics for ephemeral storage, image caches, writable layers, and `DiskPressure` status if using Kubernetes.
- Test results when peak workloads overlap with batch jobs, backups, or shared workloads.
- Tested alerts, routing paths, and response runbooks.
- Retention policies, log rotation, backups, restores, and volume expansion procedures.
- Residual risks, owners, due dates, and authorized sign-off if needed.

A service that has not demonstrated headroom across its projected growth cycle, lacks inode exhaustion detection, or has no procedure for full storage may not be operationally ready. If a risk threatens critical data writes or recovery, define clear deployment-blocking criteria.

## Common Mistakes

- **Checking only `df -h`:** misses inodes, quotas, separate volumes, and ephemeral storage.
- **Confusing filesystem space with volume performance:** free GB do not guarantee available IOPS or throughput.
- **Checking only the host:** containers have their own mount namespaces, writable layers, and limits.
- **Ignoring small files:** caches or queues creating millions of files can exhaust inodes.
- **Failing to reconcile `df` and `du`:** deleted-but-open files or metadata can skew numbers.
- **Using fixed percentage thresholds:** ignores growth velocity and resource expansion lead times.
- **Skipping contention tests:** batch or sibling workloads can spike storage latency even when the service's own load looks normal.
- **Cleaning up without owner approval:** risks deleting live data, audit logs, WAL, or files held open by processes.
- **Failing to verify after remediation:** space increased, yet the application, queue, or database remains stuck in error state.

## Maintaining Control After Deployment

Service owners must maintain the storage and shared-resource inventory alongside data owners. SRE/operations monitors trends, alerts, quotas, and performance; development controls how applications emit logs, caches, and temp files; platform teams manage nodes, volumes, and backends; database teams confirm data, WAL, backup, and restore requirements.

Re-evaluate after traffic increases, new tenants onboard, retention changes, storage backends migrate, volume types change, worker counts grow, or batch schedules shift. After peak events, compare actual growth against forecasts and adjust headroom. After storage-related incidents, update runbooks, alerts, and capacity assumptions.

Checking disk space, inodes, and shared resources is part of proving a service can operate reliably in production. When teams know where data is written, which layer holds each limit, how fast resources are consumed, and who acts when exhaustion looms, ORR has a concrete basis for assessing readiness and handing over responsibility.
