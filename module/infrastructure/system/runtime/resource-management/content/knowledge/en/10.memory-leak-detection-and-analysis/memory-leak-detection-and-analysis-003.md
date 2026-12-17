# Preparing Heap Dumps and Provisioning Storage Capacity

A heap dump is a record describing the objects and reference relationships inside a JVM heap at a point in time. It helps investigate memory leaks, growing retained objects, caches holding data too long, or near-exhausted heaps. However, creating a heap dump can cause pauses, generate heavy I/O, and produce a multi-GiB file. If the dump path sits on a volume lacking free space, write permissions, or persistence across container replacement, collection can fail right when the evidence is needed most.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, heap dump preparation is part of managing heap, filesystems, and container resources. The goal is to decide in advance how dumps are created, where they are stored, reserve capacity, access permissions, retention duration, and how data is transferred to analysis tools without exposing the running system to unnecessary risk.

## 1. What Does a Heap Dump Contain?

A heap dump typically records information about objects in the heap, their classes, fields, and reference relationships. Analysis tools can use this data to find:

- Which object types occupy the most heap.
- Which objects remain reachable and are retained by GC roots.
- Reference paths preventing objects from being reclaimed.
- Dominators and retained heap of an object or object group.
- Collections, caches, queues, listeners, or ThreadLocals holding data too long.
- Object groups exhibiting abnormal count or size growth.

A heap dump is a point-in-time snapshot. It does not directly tell you when objects were created, how long they have lived, or the memory growth trajectory over time. To understand trends, correlate the dump with GC logs, JFR, heap metrics, and load information at the time of capture.

A heap dump is also not a copy of the entire process memory. It focuses on heap objects per the dump format. Metaspace, thread stacks, native allocations, direct memory, and other memory regions may require separate tools or metrics.

## 2. When Should You Prepare and Capture a Heap Dump?

A heap dump is useful when there is evidence of an object retention issue or when you need the heap structure at the time of an incident. Typical situations:

- Post-GC occupancy climbs steadily over multiple cycles under comparable load.
- Heap frequently approaches **-Xmx**, GC runs heavily, or **OutOfMemoryError: Java heap space** occurs.
- A cache, map, queue, or session store shows signs of unbounded growth.
- You need to compare the object graph before and after a deployment.
- You need to identify which object holds references to expired buffers, requests, or user data.

Do not capture a dump solely because heap used rises briefly. Heap used may contain temporary objects not yet reclaimed by GC. Before dumping, inspect post-GC occupancy, GC logs, allocation rate, and live-set trends to clarify the question you want to answer.

Generating a heap dump can significantly impact the application. Depending on the JVM, collector, heap size, and dump method, the JVM may perform a full GC or pause during collection. The file must also be written to storage, generating I/O that can slow other workloads sharing the same volume.

## 3. Ways to Generate a Heap Dump

Two common approaches exist: enabling automatic dumps when the JVM throws `OutOfMemoryError`, or proactively requesting a dump during an investigation.

### 3.1. Automatic Dump on OutOfMemoryError

The JVM can be configured at startup:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/diagnostics/heap
~~~

The JVM will attempt to write a heap dump when an `OutOfMemoryError` occurs. The path must exist, be writable by the user running the JVM, and reside on storage with sufficient free space. When configured as a directory, the JVM typically creates a file named with the PID; verify the exact naming convention for your JVM version.

These flags can be placed in environment variables or service startup scripts, but you must verify they are actually passed to the Java process. Inspect the running command line or startup logs rather than relying solely on config files.

Example running the application:

~~~bash
java \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/heap \
  -jar app.jar
~~~

Automatic dumps are a helpful fallback, but they do not guarantee a dump will always be produced. Collection can fail in the following situations:

- The volume runs out of space or hits a quota.
- The directory does not exist or the JVM user lacks write permissions.
- The container is OOM-killed by the kernel or orchestrator before the JVM handles `OutOfMemoryError`.
- The process is forcefully killed, the node loses power, or the volume is detached.
- The filesystem encounters errors or remounts read-only.
- The JVM lacks sufficient resources or runtime state prevents completing the operation.

In particular, a container-level OOM-kill differs from a JVM-thrown `OutOfMemoryError`. If the cgroup memory limit is exceeded and the kernel terminates the process, the **HeapDumpOnOutOfMemoryError** hook may never have a chance to run. Therefore, do not treat automatic dumps as a replacement for memory and storage monitoring.

### 3.2. On-Demand Dump with jcmd

When the JVM is still running and you need to snapshot the heap at a specific point in time, use **jcmd**:

~~~bash
jcmd -l
jcmd <pid> help GC.heap_dump
jcmd <pid> GC.heap_dump /var/diagnostics/heap/incident-2026-12-04.hprof
~~~

Replace **<pid>** with the Java process PID. The help command shows the exact syntax and options for the running JDK. Use tools from a compatible JDK and execute as a user permitted to attach to the process.

On many HotSpot builds, **GC.heap_dump** may require a full GC before generating the dump, unless an option to include unreachable objects is used. Behavior and options vary across JVM versions; check the help output before running. Dumping only reachable objects is usually appropriate when analyzing the live set and reference retention paths. Dumping unreachable objects as well can produce larger files and answer different questions.

The dump command can have a high impact on the application. Record the timestamp, PID, instance, heap usage, GC state, and active load before running it. If the service is latency-sensitive, choose a low-traffic window or use a replica that can tolerate the impact.

### 3.3. Other Tools

Some environments still use **jmap** to generate HPROF dumps. Syntax and impact depend on the JDK; check the help output for the exact version. On modern JVMs, **jcmd** is usually a more convenient starting point because command help can be queried directly from the target process.

Analysis tools such as Eclipse Memory Analyzer (MAT) typically read the HPROF file after collection. Separate dump creation from analysis to avoid running heavy analysis tools on the same instance experiencing the incident.

## 4. Estimating Dump File Size

Do not assume the heap dump size equals **-Xmx**. Actual size depends on:

- Number of objects and number of references recorded.
- Size of live data at the moment of the dump.
- Whether only reachable objects or unreachable objects are also dumped.
- Format and options of the tool.
- JVM version and file metadata.
- Compression method and level if supported by the tool.

A dump recording only reachable objects can be significantly smaller than max heap if the live set is low. Conversely, metadata and reference structures can make the file size differ from the displayed heap used. A dump including unreachable objects can be larger than one containing only live objects.

**The best estimation method is to take a test dump in a representative environment**, with the same JDK, collector, heap configuration, workload, and planned dump type. Measure the largest size across several scenarios, including peak traffic or large batches. Use that measurement as the capacity baseline, then add headroom for object graph fluctuations and file processing operations.

If no sample dump is available yet, you can use max heap as an initial storage planning baseline, but do not treat it as a guaranteed upper bound. Add a margin and verify via testing before relying on that configuration in production.

### Capacity Planning Formula

One way to estimate required free space:

~~~text
Required free space
  >= concurrent dumps x max dump size
   + copy/staging space
   + operational reserve
~~~

Where:

- **Concurrent dumps:** number of JVMs or replicas that might write dumps to the same volume during an incident.
- **Max dump size:** the largest size measured in a representative scenario.
- **Copy/staging:** space required when copying, compressing, or holding both original and processed files.
- **Operational reserve:** space for logs, filesystem metadata, temporary files, and size fluctuations.

Do not assume compressed files are always smaller by a fixed ratio. If keeping the original file while creating a compressed copy, plan as if the compressed file could approach the original file size in incompressible data scenarios.

### Capacity Calculation Example

Suppose representative testing shows the largest dump is 5.5 GiB. One volume may receive dumps from two replicas concurrently. The investigation procedure also retains one staging copy and requires 8 GiB of reserve for logs, temp files, and operational headroom.

~~~text
2 x 5.5 GiB + 1 x 5.5 GiB + 8 GiB
= 24.5 GiB free space
~~~

This is an example based on the assumptions above. If each replica has its own volume, the concurrent dump count per volume may differ. If a pipeline creates multiple copies or multiple pods can OOM simultaneously, recalculate based on the actual file count.

Calculate based on **usable free space**, not merely nominal volume size. Filesystem reservations, quotas, snapshots, logs, and other workloads can reduce actual available capacity.

## 5. Choosing Where to Store Dumps

The dump path should be provisioned in advance and have a clear lifecycle. Options include:

| Location | Advantages | Risks / What to Check |
|---|---|---|
| Dedicated persistent volume | Isolated from app data, survives restarts | Must manage capacity, mount, quota, and access controls |
| Shared network storage | Can aggregate dumps from multiple replicas in one place | I/O and network may be slow; verify throughput and consistency |
| Container writable layer | Easy initial configuration | Data can be lost when container is replaced; easily fills ephemeral storage |
| Node **emptyDir** | Convenient for short-term staging | Relies on node ephemeral storage; deleting the pod can lose files |
| Memory/tmpfs **emptyDir** | Fast access | Dump consumes node/container memory and can increase OOM risk |

For production, a dedicated managed diagnostic volume with defined capacity and access controls is usually preferable. In Kubernetes, distinguish a PersistentVolumeClaim from **emptyDir** and the writable layer. **emptyDir.medium: Memory** uses tmpfs; it is unsuitable for multi-GiB heap dumps because that space can be counted toward the pod's memory usage.

If local-disk staging is required before uploading, ensure the node has sufficient ephemeral storage and that a workflow moves files to durable storage before the pod or node is replaced.

Do not store dumps on the same small volume holding logs or critical data if a single dump could fill the volume and disrupt other components. Separating volumes isolates risk and allows dedicated quotas/retention.

## 6. Verifying the Filesystem Before an Incident Occurs

Do not wait for an `OutOfMemoryError` to verify the path. During deployment, verify:

- The directory exists before the JVM starts.
- The user/group running the JVM has permission to create and write files.
- The expected volume is mounted rather than falling back to a container directory.
- Free space is sufficient for concurrent dump scenarios.
- Sufficient inodes remain if the filesystem has an inode limit.
- User, project, or volume quotas are not lower than planned capacity.
- The filesystem is not mounted read-only.
- Storage write speed is adequate to shorten dump duration.
- Monitoring tracks disk usage and alerts before thresholds are reached.

Example on Linux:

~~~bash
df -h /var/diagnostics/heap
df -i /var/diagnostics/heap
mount | grep diagnostics
test -w /var/diagnostics/heap
~~~

The last command exits with success if the current user can write to the directory. Run these checks as the exact user and inside the exact container/namespace the JVM uses; checking from the host can produce different results.

You can test writing a small file to the directory to verify the mount and write permissions. You do not need to create a large heap dump just to test permissions, though you should run an actual capacity test in staging.

## 7. Preparing in Containers and Kubernetes

In containers, an absolute path inside the container is not automatically durable storage. If a dump is written to the writable layer, the file can be lost when the container is deleted or replaced. If a pod runs on a node with limited ephemeral storage, the dump can exhaust node disk and affect other pods.

A deployment configuration should specify:

1. Which volume is mounted to the dump directory.
2. PVC capacity or ephemeral storage request/limit.
3. User/group and security context needed for the JVM to write.
4. Policy when multiple pods write concurrently.
5. How dumps are transferred to an investigation storage repository.
6. Retention and cleanup after safe storage is verified.

If multiple replicas share a directory, filenames must be unique by pod, container, PID, and timestamp. Avoid having two processes write to the same filename. With shared volumes, verify connection limits, throughput, and behavior when multiple large files are written simultaneously.

If using a sidecar or debug container to capture a dump, verify that it sees the correct PID namespace, filesystem mount, and attach permissions. A tool on the host that cannot see the container's PID/namespace may fail to connect to the JVM.

## 8. Access Control and Protecting Dump Data

A heap dump can contain sensitive data held by the application in the heap:

- Access tokens, session IDs, cookies, and credentials.
- Personal data, addresses, emails, or transaction information.
- Request/response contents and business payloads.
- SQL parameters, configuration, or internal details.
- Keys or sensitive secrets if the application holds them in objects.

Therefore, treat heap dumps as sensitive data. Apply the following:

- Store on volumes or buckets encrypted at rest.
- Restrict read access to an approved investigation group.
- Use TLS when transferring files over the network.
- Enable auditing for read, download, and delete operations where supported.
- Never send dumps via email, public chat, or unapproved storage.
- Set a retention deadline and securely delete dumps after the investigation completes.
- Never commit dump files into repositories or public artifacts.
- Retain checksums and metadata without exposing dump contents.

If sharing with a vendor or external team is required, use an organization-approved channel and confirm the scope of permitted data. Never assume a dump is safe simply because it is a technical file.

## 9. Establishing a Controlled Collection Procedure

An incident procedure should record context before taking a dump:

- Service, environment, version/build, and instance/pod.
- JVM PID, JDK version, collector, and heap flags.
- Timestamp and timezone.
- Heap used, committed, max, and latest post-GC occupancy.
- GC logs, allocation rate, CPU, and container memory.
- Traffic, concurrency, batch jobs, or recent events.
- Reason for the dump and the investigative question.

Then:

1. Confirm the volume is mounted, has sufficient free space, and the JVM user has write access.
2. Check that no other concurrent dumps on the same volume will exceed capacity.
3. Choose an instance and timing that can tolerate the impact.
4. Generate the dump via the verified automatic mechanism or on-demand command.
5. Wait for the command to finish; do not copy or compress the file while the JVM is still writing.
6. Verify the file exists, has a non-zero size, and a plausible modification time.
7. Compute the checksum, copy to investigation storage, and verify the destination checksum.
8. Record the path, size, checksum, timestamp, and operator.
9. Delete the staging copy only after the durable copy is verified.

Do not run multiple heap dumps concurrently on the same JVM or across many replicas without fully accounting for CPU, pause, I/O, and storage impact. If comparing multiple instances, collect sequentially or limit concurrency.

## 10. Verifying That a Dump Is Usable

A file ending in **.hprof** is not guaranteed to be a complete dump. If the process is killed or the filesystem runs out of space during writing, the file can be truncated.

After the dump finishes, verify:

- The dump command exited successfully.
- File size is plausible relative to heap usage and prior test results.
- File size is no longer changing.
- Checksum is computed after writing finishes.
- The transferred copy's checksum matches the original.
- The analysis tool can open the file and read the object graph.

If the analysis tool reports a format error or truncated file, inspect dump creation logs, filesystem space, quotas, and whether the process was terminated mid-dump. Do not use a corrupted file as sole evidence for object graph conclusions.

You can check the checksum on Linux:

~~~bash
sha256sum incident-2026-12-04.hprof
~~~

Save the checksum alongside incident metadata. When copying to other storage, recompute the checksum to confirm data integrity.

## 11. Managing Retention and Cleanup

Heap dumps are typically large and should not be kept indefinitely on application volumes. Define a clear retention policy:

- Maximum number of dumps retained per instance or volume.
- Staging retention duration.
- Retention period in the investigation repository.
- Deletion criteria: dump verified, incident closed, and no remaining retention requirement.
- Owner responsible for cleanup.
- Alerts when capacity approaches thresholds.

Do not delete files solely based on age while an incident is still under analysis. Conversely, do not let old dumps accumulate until the volume fills up and the next capture fails.

If compressing files, account for temporary space while both original and compressed files coexist. If analyzing directly on shared storage, monitor I/O and avoid running multiple analysis processes competing with live applications.

## 12. Common Failure Scenarios

| Scenario | Possible Cause | Prevention |
|---|---|---|
| No file after OOM | Process was OOM-killed instead of JVM throwing OOME; flag not enabled | Monitor cgroup OOM, verify startup flags, and keep an on-demand dump plan |
| Dump file is 0 bytes or too small | Out of disk space, write error, or process killed | Reserve capacity, monitor filesystem, and verify file after writing |
| JVM cannot write | Wrong permissions, missing directory, read-only mount | Check as the exact user and container namespace |
| Dump fills log volume | Shared volume without quotas | Separate diagnostic volume and allocate dedicated capacity |
| Pod replacement loses dump | File stored in writable layer or ephemeral storage | Use persistent volume or upload immediately after capture |
| Multiple pods overwrite/collide on filenames | Shared fixed path | Generate unique names per instance, PID, and timestamp |
| Severe application slowdown | Dump triggers heavy GC/pause and I/O | Pick timing, limit concurrent dumps, and test impact |
| Cannot open HPROF | File truncated or incompatible with tool | Check command exit, checksum, JDK, and analyzer version |
| Sensitive data exposure | Dump shared or stored without controls | Encryption, ACLs, auditing, retention, and approved transfer channels |

## 13. Example Capacity Plan for a Service

Suppose a service has 4 replicas, each with an 8 GiB max heap. Testing under high load shows the largest reachable dump is 5.5 GiB. An incident could affect two replicas simultaneously. The operations team wants to keep two original dumps and create one staging copy for transfer to investigation storage.

Storage plan calculations:

- Two original dump files: 2 × 5.5 GiB.
- One staging copy: 1 × 5.5 GiB.
- Reserve for logs, metadata, temp files, and operational headroom: e.g., 8 GiB.

The target free space in this example is 24.5 GiB. If the workflow also creates a compressed copy while keeping the original, include space for the compressed file based on measured sizes or conservatively assume it could approach the original size.

If each replica has its own volume, each volume might only need to accommodate one dump, but ensure the node/storage backend can provision two volumes simultaneously. With a shared volume, plan for two concurrent dumps and verify write throughput when two JVMs write simultaneously.

Before deploying the plan to production, run a test dump in staging with an equivalent JVM configuration. Measure creation duration, size, pause impact, I/O, and whether the analyzer opens the file. Then rehearse a near-full storage scenario to verify alerts and handling procedures.

## 14. Checklist Before Enabling Heap Dumps in Production

- [ ] Identified scenarios requiring dumps and investigative questions.
- [ ] Verified JDK version, **jcmd** syntax, and dump options.
- [ ] Enabled **HeapDumpOnOutOfMemoryError** if aligned with operational policy.
- [ ] **HeapDumpPath** points to a mounted, writable volume.
- [ ] Verified that container-level OOM-kills may not produce a dump.
- [ ] Measured dump size on a representative workload.
- [ ] Calculated concurrent dumps, staging copies, and reserve headroom.
- [ ] Volume has sufficient free space, inodes, and quota.
- [ ] Volume is not tmpfs sharing the container's memory budget.
- [ ] Filenames will not collide across replicas or incidents.
- [ ] Metrics/alerts exist for disk capacity and write errors.
- [ ] Verification, checksum, and file transfer procedures exist.
- [ ] Access controls, encryption, and retention are enforced.
- [ ] Rehearsed generating a dump and opening it in the analysis tool.

Preparing heap dumps is more than enabling a single JVM flag. It requires adequate storage, write permissions, persistence across container lifecycles, data protection, and a verification workflow. Once dump size, application impact, and transfer paths are tested ahead of an incident, operations teams can collect memory leak evidence on time without turning the investigation into a new storage outage.
