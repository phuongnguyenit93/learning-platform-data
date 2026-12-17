# Managing Ephemeral Storage, Volumes, and Diagnostic File Capacity

A Java application in a container does not consume only heap and CPU. It also writes temporary files, logs, heap dumps, GC logs, JFR recordings, thread dumps, on-disk caches, and data inside mounted volumes. These files can fill the container's writable layer or the node's ephemeral storage, causing Pod eviction, failed writes, or inability to generate diagnostic artifacts precisely during an incident.

Managing ephemeral storage requires knowing where files are written, who owns them, how long they live, which capacity limits apply, and when they must be deleted or offloaded to durable storage. In the **RUNTIME_RESOURCE_MANAGEMENT** module, the goal is to manage file and volume lifecycles alongside threads, heap, sockets, connection pools, and buffers so disk space never becomes a bottleneck or cascading failure.

## 1. What Is Ephemeral Storage?

Ephemeral storage is temporary storage space tied to the lifecycle of a container, Pod, or node. Data can persist while the workload runs yet is not guaranteed to survive after the container/Pod is replaced or the node is lost.

In container environments, common sources include:

- The container image's writable layer.
- Log files collected by the container runtime.
- Node-disk-backed `emptyDir` volumes.
- Temporary directories such as `/tmp`.
- File caches, spools, temporary uploads, and intermediate files.
- Heap dumps, GC logs, JFRs, and other diagnostic artifacts.

Ephemeral does not mean files delete themselves the instant a request finishes. The application must still manage lifecycles, retention, and cleanup.

## 2. Distinguishing Writable Layer, `emptyDir`, `tmpfs`, and Persistent Volumes

Storage types differ in lifecycle and resource accounting:

| Type | Location/characteristic | Typical lifecycle |
|---|---|---|
| Container writable layer | Writable layer of the container image | Lost when the container is recreated |
| Disk-backed `emptyDir` | Temporary volume directory on the node | Lives with the Pod; deleted when the Pod leaves the node |
| `emptyDir` medium `Memory` | `tmpfs` backed by RAM | Lives with the Pod; consumes memory |
| `PersistentVolume` (PV/PVC) | Storage provisioned or attached from a backend | Can persist across Pod recreations depending on reclaim policy |
| `HostPath` | Direct path on the node | Follows node lifecycle and administration |

Do not treat these types as interchangeable. Temp files can use `emptyDir`; data that must survive Pod replacement should use persistent storage or object storage per contract.

## 3. The Writable Layer Is Not for Long-Term Data

Container images are typically built from read-only layers. The runtime adds a writable layer for changes made inside the container.

Writing heavy files into the writable layer can:

- Consume node local storage.
- Introduce I/O and copy-on-write overhead.
- Push the container past its `ephemeral-storage` limit.
- Lose data when the container is replaced.
- Make investigations harder when artifacts vanish after restarts.

Applications should write temporary data to explicitly designed directories or volumes rather than arbitrarily into the working directory. Data worth keeping should be shipped to PVs or object storage with retention policies.

## 4. Lifecycle of `emptyDir`

`emptyDir` is created when a Pod is assigned to a node and can be mounted into one or more containers in the same Pod.

Key properties:

- Files persist across container restarts within the Pod as long as the Pod stays on the node.
- Files are deleted when the Pod is removed from the node.
- Containers mounting the same `emptyDir` can share files subject to filesystem permissions.
- Disk-backed `emptyDir` consumes local ephemeral storage.
- `emptyDir` with medium `Memory` uses `tmpfs` and consumes memory.

`emptyDir` suits intermediate files, scratch data, or artifacts needed only during the Pod's lifetime. Do not use it to store data that must survive Pod rescheduling.

## 5. `tmpfs` and `emptyDir` Medium `Memory`

When configuring `emptyDir` with medium `Memory`, Kubernetes creates an in-memory filesystem (`tmpfs`) for that volume. Files written here consume memory rather than local disk.

This helps when low-latency scratch files are needed or disk writes must be avoided, yet carries risks:

- Data competes with heap, direct memory, and native memory.
- Can push the container past its memory limit.
- Creates memory pressure and triggers OOM kills.
- Data still remains ephemeral to the Pod lifecycle.

When using `tmpfs`, set `sizeLimit` and factor file sizes into the memory budget. Do not treat `tmpfs` as free capacity outside the heap.

## 6. `PersistentVolume` Differs from Ephemeral Storage

A `PersistentVolume` can be backed by network storage, block storage, or other storage systems. Data can survive Pod replacement depending on volume type, reclaim policy, and how claims are managed.

PVs suit application data that must outlive a Pod, yet do not automatically solve everything:

- Backends still have capacity and quotas.
- IOPS, throughput, and latency may be bounded.
- Multiple Pods may not be permitted to mount read-write concurrently depending on access mode.
- A PVC can fill up even when node ephemeral storage has space.
- Cleanup and retention remain the responsibility of the application or operations team.

Do not store heap dumps or logs indefinitely on a PV simply because it is persistent. Diagnostic artifacts need dedicated retention and offloading.

## 7. Kubernetes `ephemeral-storage` Requests and Limits

Kubernetes lets you declare `ephemeral-storage` requests and limits under each container's `resources`. Kubelet also monitors total Pod usage across storage accounted to containers and volumes in the Pod.

- Request helps the scheduler account for local ephemeral storage demand when placing Pods.
- Limit defines the usage threshold kubelet can use to trigger eviction.
- Nodes also have allocatable ephemeral storage and eviction thresholds.
- Total usage may include the writable layer, container logs, and disk-backed `emptyDir` per kubelet measurement.

`ephemeral-storage` limits are typically enforced through kubelet monitoring and eviction rather than a hard filesystem quota blocking every exact write immediately. Detection timing and eviction depend on node filesystem layout, kubelet configuration, and usage measurement.

Illustrative configuration example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-worker
spec:
  containers:
    - name: app
      image: example/runtime-app:1.0
      resources:
        requests:
          ephemeral-storage: "2Gi"
        limits:
          ephemeral-storage: "5Gi"
      volumeMounts:
        - name: scratch
          mountPath: /work
        - name: diagnostics
          mountPath: /diagnostics
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "2Gi"
    - name: diagnostics
      emptyDir:
        sizeLimit: "1Gi"
~~~

This is an illustrative example, not default sizing. Account for the writable layer, logs, scratch files, and diagnostics; summing per-volume limits does not replace Pod/container `ephemeral-storage` limits.

## 8. Setting Requests, Limits, and `sizeLimit` Deliberately

Three settings play distinct roles:

| Setting | Meaning |
|---|---|
| `ephemeral-storage` request | Demand used for scheduling |
| `ephemeral-storage` limit | Usage threshold that can lead to Pod/container eviction |
| `emptyDir.sizeLimit` | Capacity cap of that specific `emptyDir` volume |

If requests are too low, the scheduler may pack too many Pods onto a node relative to real storage demand. If limits are too high, one Pod can hog local storage and put the node under disk pressure. If `sizeLimit` is too small, writing scratch or diagnostic files can fail prematurely.

Pick values from measurements under real load, bursts, largest artifacts, and retention periods; do not copy one number blindly across all workloads.

## 9. Disk-Backed `emptyDir` Counts Toward Ephemeral Storage

Default `emptyDir` typically uses disk-backed storage. Data inside this volume is part of local ephemeral storage monitored by kubelet.

If an application writes temp files into `emptyDir` without cleaning up, usage climbs over time even while heap and CPU look normal. A Pod can be evicted for ephemeral storage before its memory limit is ever touched.

Monitor each volume individually if possible, especially scratch, upload staging, and diagnostics directories. Total usage determines the limit, yet a breakdown identifies which owner drives growth.

## 10. Container Logs Also Consume Local Storage

`stdout`/`stderr` are typically written by the container runtime to log files on the node. Consequently, excessive logging can exhaust ephemeral storage even if the application creates no log files inside the container itself.

Common causes of log growth:

- Debug logging left enabled long-term in production.
- Repeated stack traces inside retry loops.
- Access logs recording full requests.
- Large payloads or bodies being logged.
- Health checks or polling logging too verbosely.
- Many replicas logging simultaneously during an incident.

Use appropriate log levels, sampling, rate limiting for repeated errors, and platform log rotation/retention. Do not assume `stdout` logs consume no disk.

## 11. `java.io.tmpdir` and the JVM Temporary Directory

Java typically uses the `java.io.tmpdir` system property to locate the default temporary directory for several APIs. The actual value can be configured via system property or environment/container image.

Check from inside the process:

~~~java
String tempDir = System.getProperty("java.io.tmpdir");
logger.info("java.io.tmpdir={}", tempDir);
~~~

Do not assume the directory is always `/tmp` or backed by disk storage. In a container, `/tmp` may live on the writable layer, `emptyDir`, or `tmpfs` depending on image and mounts.

Configure an explicit temp path suited to the workload and mount a volume with an appropriate quota.

## 12. Creating and Deleting Temp Files with Proper Lifecycles

`Files.createTempFile()` creates a unique temporary file, yet the file is not automatically deleted merely because a stream or channel closes.

~~~java
Path temp = Files.createTempFile(
        Path.of(System.getProperty("java.io.tmpdir")),
        "runtime-",
        ".tmp"
);

try {
    Files.write(temp, payload);
    process(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

This example requires bounding payload size and ensuring `process()` does not retain the file after returning. If handing the file off to another owner, transfer ownership explicitly rather than deleting in `finally`.

Use try-with-resources for streams/channels and `finally` for file deletion. Closing a handle and deleting a file are two distinct operations.

## 13. `deleteOnExit` Does Not Replace Active Cleanup

`File.deleteOnExit()` registers a file to be deleted when the JVM exits normally. It does not ensure timely cleanup in a long-lived process.

Limitations:

- Files keep occupying disk for the entire JVM lifetime.
- An internal registry retains registered filenames and can grow with file count.
- Cleanup is not guaranteed on `kill -9`, node crashes, or abrupt container termination.
- Unsuitable for millions of temp files created across long-running workloads.

Use `deleteIfExists()` or lifecycle-based cleanup coordinators. A startup janitor can purge old files in a dedicated directory after verifying owner and file age.

## 14. Using Separate Directories for Each File Category

Do not dump all files into a shared directory and delete with broad wildcards. Separating directories by function enables dedicated quotas, retention, and permissions:

- `/work`: intermediate files for requests or batches.
- `/cache`: reconstructible caches.
- `/diagnostics`: heap dumps, JFR, thread dumps, and GC logs.
- `/uploads`: files being received or awaiting processing.
- `/logs`: only when the application manages log files directly.

Each directory needs an owner, cleanup policy, maximum size, maximum age, and dedicated metrics. Avoid letting a cleanup job accidentally delete artifacts still used by another task.

## 15. Writing Files Safely and Atomically

When writing files for another consumer to read, prevent the consumer from seeing partially written files. A common pattern is writing to a temp file on the same filesystem and atomically moving it to the final name when complete.

~~~java
Path directory = Path.of("/work");
Path temp = Files.createTempFile(directory, "result-", ".part");
Path target = directory.resolve("result.bin");

boolean published = false;
try {
    Files.write(temp, resultBytes);
    Files.move(
            temp,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
    );
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
~~~

`ATOMIC_MOVE` is supported only when the filesystem/provider satisfies the contract; moving across filesystems can fail or be non-atomic. Create the temp file in the same directory/filesystem as the target when atomic rename is required.

If the file must survive crashes or power loss, consider `flush`/`fsync` and durability semantics of the filesystem/storage backend; an atomic rename alone does not guarantee data is durable on the physical device.

## 16. Cleaning Up Files After Errors and Cancellations

A request may time out while writing a file. Cleanup must know whether the task has finished writing.

Safe procedure:

1. The task creates the temp file and holds ownership.
2. The task writes data.
3. On success, publish the file and transfer ownership to the consumer.
4. On error/cancellation before publish, the task closes streams/channels and deletes the temp file.
5. If cancellation arrives during active I/O, wait for the owner to stop accessing before deleting.
6. If the process is killed, a startup janitor or platform cleanup handles orphan files per policy.

Do not delete a file from a timeout callback while a worker is still writing to it. On some operating systems, deleting open files has different semantics; on Linux, the directory entry may vanish while the file continues occupying disk until the last handle closes.

## 17. Heap Dumps Can Be Very Large

A heap dump records the object graph in the heap and can approximate used heap size, or be larger/smaller depending on format, compression, and contents. Actual size cannot be predicted accurately from `Xmx` alone.

A heap dump can:

- Consume substantial disk.
- Generate heavy I/O and spike latency.
- Fill the diagnostics volume or ephemeral storage.
- Contain sensitive data such as tokens, emails, payloads, or credentials.
- Fail to complete if the process/node runs out of space or gets killed.

Generate heap dumps only when disk budget, writable path, restricted permissions, and safe transfer/storage plans are in place.

## 18. Enabling Heap Dumps on `OutOfMemoryError`

HotSpot supports commonly used flags:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
~~~

The path must exist or be creatable by the JVM per version contract, the mount must be writable, and the volume must have sufficient capacity. Verify beforehand in the production image rather than waiting for an OOM to discover an invalid path.

A heap dump might not be produced if the filesystem is full, the process is killed before dumping finishes, or the error happens in a state the JVM cannot handle. This is not a guarantee that an artifact will always exist.

## 19. Using a Separate Volume for Diagnostics

Do not place heap dumps beside ordinary temp files if they have different retention requirements. Mount a dedicated diagnostics volume with an independent `sizeLimit` or quota within the Pod's bounds.

The design should specify:

- Maximum size per dump.
- Number of dumps retained.
- Whether concurrent dumps are allowed.
- Who has read access to artifacts.
- Retention duration and deletion method.
- How artifacts are shipped to object storage or analysis systems.
- Behavior when the volume is full.

A separate volume simplifies observation and retention management, yet if backed by disk-based `emptyDir`, it still consumes node local ephemeral storage.

## 20. GC Logs Need Rotation and Retention

GC logs can grow unboundedly unless rotation is enabled. With JDK 9 and later, unified logging can configure file count and maximum size:

~~~text
-Xlog:gc*:file=/diagnostics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

This example keeps roughly five rotating files, up to roughly 20 MB each per JVM logging mechanics. Verify exact syntax and support details against the JDK version.

With JDK 8, logging flags differ by update/vendor; do not copy JDK 9+ unified logging syntax verbatim across all JDK 8 builds.

Rotation caps log files managed by the JVM. If a log collector or sidecar copies files elsewhere, retention of those copies must be managed separately.

## 21. JFR Recordings Also Require Size Limits

Java Flight Recorder can write recordings to files to analyze CPU, allocations, lock contention, and runtime events. Long recordings or high-volume events can produce large artifacts.

Example bounded recording configuration:

~~~text
-XX:StartFlightRecording=filename=/diagnostics/runtime.jfr,maxsize=256m,maxage=1h,dumponexit=true
~~~

Options and continuous recording capabilities depend on JDK/JFR version. Check via `jcmd JFR.help` or documentation for the exact runtime.

Set appropriate `maxsize`/`maxage`, avoid recording sensitive payloads, and define how recordings are exported before Pods are deleted. Recordings stored in `emptyDir` vanish with the Pod.

## 22. Thread Dumps and Diagnostic Snapshots

Thread dumps are usually smaller than heap dumps yet can be captured repeatedly during an incident. Multiple timestamped snapshots can accumulate unless cleaned up.

Tools like `jcmd Thread.print` or `jstack` can capture thread dumps. Write files into a bounded diagnostics path and avoid writing new files every few seconds indefinitely.

Thread dumps can contain thread names, stack traces, class names, SQL, or endpoint details. Treat them as internal artifacts requiring access control and retention.

## 23. Diagnostic Dumps Must Have Admission Control

Two simultaneous requests triggering heap dumps can generate huge I/O and disk usage. One safeguard is permitting only a single heavy diagnostic capture at a time while verifying free space before starting.

A `Semaphore` or diagnostic coordinator can cap:

- Concurrent heap dumps.
- Total bytes being written.
- Concurrent JFR recordings.
- Retained thread dumps.
- Captures within a time window.

If diagnostic capacity is exhausted, reject or defer captures and log the reason. Never leave diagnostic endpoints open for arbitrary calls by any user or tenant.

## 24. Disk Full and Inode Exhaustion Are Two Separate Problems

A filesystem can run out of data blocks or run out of inodes:

- Out of blocks: no byte capacity left to write file data.
- Out of inodes: cannot create new files even when free bytes remain.

A workload creating millions of small files can exhaust inodes before filling disk space. A single huge heap dump can exhaust blocks despite very few files.

On Linux, inspect:

~~~text
df -h
df -i
du -xhd1 /path
~~~

`df -h` shows block capacity; `df -i` shows inodes. `du` finds directories consuming space yet must run on the right filesystem and can incur I/O cost.

## 25. Deleted Files Still Occupying Disk

On Unix-like systems, unlinking a file removes its directory entry, yet the file's disk space can remain allocated until the last open file descriptor is closed.

This commonly happens when log rotation deletes/renames a file while a process keeps writing to the old handle. `du` may no longer see the file while `df` still reports the filesystem as full.

Tools like `lsof` can locate unlinked-but-open files if permissions and tooling are available. Resolution usually involves signaling the process to reopen logs or restarting per runbook; do not delete handles externally.

## 26. File Descriptor Limits Differ from Disk Capacity

A file descriptor is a process handle used to access files, sockets, pipes, and other resources. Disk capacity is the filesystem's blocks/inodes.

A process can have plenty of disk space yet run out of file descriptors; conversely, a process can hold few file descriptors on a full filesystem.

Track separately:

- Open file descriptors and `ulimit` caps.
- Socket and connection counts.
- Disk bytes/inodes.
- File counts in temp/log directories.
- Handles holding unlinked files.

Do not use disk free metrics to conclude a process can still open files or sockets.

## 27. Cleaning Up Old Files with Bounded Policies

A janitor can purge expired temp files inside a dedicated directory. Policies should rely on:

- Application-owned prefix/namespace.
- Maximum age.
- Task/lease state.
- Owner process or job ID.
- Maximum bytes and file count.
- Exclusions for files currently in use by consumers.

Do not delete files based solely on name or broad wildcards inside shared directories. Use lock/lease markers or atomic renames into a quarantine directory before deleting when races with consumers exist.

The janitor must be rate-limited so cleanup does not cause I/O spikes competing with the primary workload.

## 28. Startup Cleanup and Orphan Files

If a process is killed or a node restarts, `finally` blocks may not execute. Temp files and unpublished artifacts can remain if the volume outlives the container, such as an `emptyDir` inside a Pod when one container restarts.

Startup cleanup can delete orphan files if:

- The directory is dedicated exclusively to the application or workload.
- Files have naming conventions and metadata identifying owners.
- Files exceed an age threshold.
- No active task/lease owns the file.
- Cleanup does not touch diagnostic files meant to be preserved.

Do not wipe the entire diagnostics directory on container restart if you need to preserve a heap dump from the previous crash inside the same Pod. Separate scratch and diagnostic retention paths.

## 29. Copying Artifacts Can Temporarily Double Disk Usage

When shipping a heap dump from a local volume to object storage, naive copying can keep both source and destination copies briefly. Copying through a staging directory on another filesystem may require extra space for intermediate files.

Account for peak disk usage:

- Original artifact.
- Staged or compressed copy.
- Files actively being written.
- Active GC logs and JFRs.
- Application logs and temp files.
- Safety reserve.

Delete the original only after upload succeeds, checksum/size is verified, and retention policy allows. If upload fails, retain the artifact within retry and allocated capacity bounds.

## 30. Sizing Diagnostics Storage

A minimum capacity estimate:

~~~text
diagnostics budget
    >= max concurrent heap dumps
       x estimated maximum dump size
       + retained JFR files
       + rotated GC logs
       + thread dumps
       + staging/temporary copies
       + safety reserve
~~~

Heap dump size should come from tests with realistic heap occupancy and format. If reliable estimation is difficult, provision a quota large enough and allow only one dump at a time while keeping headroom for application logs/temp files.

Do not use the entire `ephemeral-storage` limit as the diagnostics budget. Leave room for the writable layer, logs, and scratch data.

## 31. Access Control and Protecting Diagnostic Data

Heap dumps, JFRs, and thread dumps can contain sensitive information. Diagnostic volumes need:

- Access restricted to authorized service accounts or operators.
- Least-privilege filesystem permissions.
- No read-write mounts for containers that do not need them.
- Encryption at rest or in transit if policy requires.
- Policy-driven retention and secure deletion.
- Auditing of artifact creation, download, and deletion.
- Avoiding public uploads or writing to uncontrolled buckets.

Run containers non-root where possible. Configure `runAsUser`, `runAsGroup`, and `fsGroup` compatible with the volume driver; do not use `chmod 777` as a default permission workaround.

## 32. Read-Only Root Filesystem and Writable Mounts

Some workloads enable `readOnlyRootFilesystem` to reduce writable attack surface. In that case, the application cannot write arbitrarily to the root filesystem.

Mount explicit writable volumes for paths needing writes:

- Temp directory.
- Application scratch.
- Diagnostics.
- Log files if not using `stdout`/`stderr`.
- Caches if disk caching is permitted.

For example, security contexts can enable a read-only root filesystem while mounting `emptyDir` at `/tmp` or `/diagnostics`. Each mount needs an appropriate `sizeLimit` and ownership permissions.

Do not disable `readOnlyRootFilesystem` merely to fix a file-write error when proper mounts can be configured.

## 33. Monitoring Ephemeral Storage in Kubernetes

When a Pod faces disk pressure or eviction, inspect Pod status, Events, and node conditions.

Useful information:

- Pod status/reason may show `Evicted` and ephemeral-storage usage.
- Node condition `DiskPressure`.
- Container writable layer usage.
- Container log size.
- `emptyDir` usage.
- Node filesystem available bytes and inodes.
- Kubelet eviction events and threshold configuration.

Illustrative diagnostic commands:

~~~text
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Requires appropriate Kubernetes API permissions. Output depends on cluster version and runtime. Do not inspect only Pod logs; eviction can occur before the application flushes its final logs.

## 34. Metrics to Monitor

A storage dashboard should include:

| Metric | Meaning |
|---|---|
| `container_fs_usage_bytes` | Filesystem space used by the container |
| `container_fs_limit_bytes` | Reported filesystem limit |
| `pod_ephemeral_storage_usage_bytes` | Ephemeral storage usage per Pod |
| `node_filesystem_avail_bytes` | Free blocks on node filesystem |
| `node_filesystem_files_free` | Free inodes |
| `emptydir_volume_usage_bytes` | `emptyDir` usage if exported |
| `temp_files_count` | Temp files managed by the application |
| `temp_files_bytes` | Total temp file bytes |
| `diagnostic_artifact_bytes` | Diagnostic artifact size |
| `diagnostic_capture_total` | Captures by type |
| `diagnostic_capture_failures_total` | Dump/recording creation failures |
| `diagnostic_upload_pending_bytes` | Artifact bytes awaiting upload |
| `cleanup_deleted_bytes_total` | Total bytes cleaned up |
| `cleanup_failures_total` | Cleanup failures |
| `log_bytes_written_total` | Log bytes written |

Metric names depend on exporters and instrumentation. Distinguish bytes, file counts, and inodes. Use low-cardinality labels like volume, artifact type, and workload class; avoid full file paths or arbitrary tenant IDs as labels.

## 35. Alerting Before Storage Fills Up

Alerts should not wait until the filesystem hits 100%. Use thresholds based on both percentage and absolute capacity, plus growth rate.

Example signals:

- Free bytes below reserve across multiple intervals.
- Low free inodes.
- Ephemeral storage growing faster than cleanup rate.
- Pending diagnostics exceeding quota.
- Heap dump/JFR capture failing due to I/O.
- Pod eviction or node `DiskPressure`.
- Log rotation stalled or log files growing continuously.
- Unlinked-but-open files causing `df` and `du` to diverge.

Set thresholds based on write rate and operator response time. If files grow at 1 GiB per minute, alerting at 95% may already be too late.

## 36. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing temp files unchecked into the writable layer | Container local storage grows | Use scratch volumes with `sizeLimit` |
| Treating `emptyDir` `Memory` as disk | Memory limit breached | Budget into memory budget |
| Treating `emptyDir` as persistent | Data lost when Pod is deleted | Use PV/object storage |
| Leaving diagnostics unbounded | Heap dumps/JFRs fill the node | Dedicated volumes, quotas, and retention |
| Only enabling `HeapDumpOnOutOfMemoryError` | Dump fails when path/volume is full | Verify path, capacity, and permissions |
| GC logs without rotation | Logs grow indefinitely | `filecount`/`filesize` or log platform |
| Using `deleteOnExit` for temp files | Files persist for JVM lifetime | Explicit cleanup |
| Closing streams without deleting files | Temp files accumulate | Delete per owner lifecycle |
| Wildcard cleanup in shared directories | Accidentally deletes active artifacts | Separate directories and ownership markers |
| Ignoring inodes | Cannot create files despite free bytes | Monitor `df -i` |
| Using `du` to judge total disk usage | Misses deleted-open files | Compare `df`, `du`, and `lsof` |
| Copying dumps without accounting for staging | Peak storage exceeds limit | Account for source, copy, and reserve |
| Writing world-readable diagnostics | Sensitive data exposure | Least-privilege permissions and access control |
| Omitting storage requests/limits | Pods consume unexpected node disk | Declare and test `ephemeral-storage` budgets |

## 37. Procedure for Designing Storage Lifecycles for JVM Containers

1. **Map paths:** identify `java.io.tmpdir`, working directory, logs, caches, scratch, and diagnostics.
2. **Classify data:** ephemeral, persistent, reconstructible, or diagnostic evidence.
3. **Choose volumes:** writable layer, disk-backed `emptyDir`, `tmpfs`, PV, or object storage.
4. **Set quotas:** requests/limits, `emptyDir` `sizeLimit`, file counts, and byte budgets.
5. **Define owners:** the component creating a file is responsible for closing handles and deleting/handing off.
6. **Set retention:** age, max count, max bytes, and startup janitor.
7. **Bound diagnostics:** concurrent dumps, max JFR/GC logs, and upload queues.
8. **Protect data:** filesystem permissions, non-root, encryption, and auditing.
9. **Observe:** bytes, inodes, file counts, cleanup rate, `DiskPressure`, and evictions.
10. **Test failures:** disk full, inode full, process kills, upload failures, Pod replacement, and diagnostic captures.

## 38. Review Checklist

- [ ] Writable layer, disk `emptyDir`, `tmpfs`, and persistent volumes are distinguished.
- [ ] `java.io.tmpdir` and all runtime file paths are identified.
- [ ] Temp files have clear owners and cleanup paths.
- [ ] Closing streams is distinguished from deleting files.
- [ ] `deleteOnExit` is not relied upon for long-term cleanup.
- [ ] Temp files are created in dedicated directories with size limits.
- [ ] Cancellation does not delete files while workers are still writing.
- [ ] `emptyDir` has an appropriate `sizeLimit`.
- [ ] `tmpfs` is accounted for in the memory budget.
- [ ] Pods/containers declare `ephemeral-storage` requests and limits.
- [ ] Container logs have rotation and retention.
- [ ] Heap dump path exists, is writable, and has sufficient capacity.
- [ ] GC logs have rotation enabled.
- [ ] JFR has `maxsize`/`maxage`.
- [ ] Diagnostic captures have concurrency caps and access control.
- [ ] Uploads/staging account for peak capacity.
- [ ] Cleanup does not delete artifacts currently in use.
- [ ] Both disk bytes and inodes are monitored.
- [ ] Procedures exist for investigating deleted-open files and `DiskPressure`.
- [ ] Disk full, inode full, process kills, and Pod replacement have been tested.

Ephemeral storage is part of the runtime budget just like heap, threads, and connections. Place each file category on a volume with a matching lifecycle, bound capacity and retention time, clean up by ownership, and carve out dedicated quotas for diagnostics. Heap dumps, GC logs, and JFRs are only useful if they can be written safely during an incident; verify paths, permissions, capacity, rotation, uploads, and retention beforehand instead of waiting until a node runs out of disk.
