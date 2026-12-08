# Restarts, Graceful Shutdown, and Data Preservation

Restarting or shutting down is a coordinated workflow across applications, system services, the kernel, filesystems, storage devices, and firmware. A proper shutdown gives components time to finish in-progress work, write required data to devices, close resources, and bring the system to a state from which it can safely start again. If power is cut abruptly or the machine undergoes a forced reset, data still held in caches may be lost and structures mid-update may require recovery.

This lesson belongs to the **System Boot** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. The topic connects process management, signals, system calls, caches, filesystems, databases, and storage devices to explain why "closing an application," "writing a file," "powering off," and "durable data" are distinct states. Understanding this workflow helps operate servers, workstations, and containerized services more safely.

After this lesson, you will be able to:

- Distinguish restart, shutdown, poweroff, halt, and forced reset.
- Describe the stages of a graceful shutdown from applications to firmware.
- Explain how a service manager asks services to stop and handles timeouts.
- Distinguish data in the page cache from data persisted durably.
- Explain the roles of fsync, writeback, journals, flush, and FUA.
- Describe database WAL, checkpoints, and recovery.
- Distinguish filesystem consistency from application-level transaction durability.
- Design a graceful shutdown workflow for applications and containers.
- Choose an appropriate restart/shutdown method and verify state after the machine comes back up.

## 1. What do restart and shutdown mean?

**Graceful shutdown** is the process where the operating system actively asks components to stop operating, finish or cleanly abort in-progress work, sync data, and close resources before transitioning to a final state. **Restart/reboot** performs a similar OS shutdown sequence and then starts the machine again. **Poweroff** requests the platform to place the machine into an appropriate powered-off state.

These terms are closely related, yet not completely synonymous:

| Term | General Meaning | Outcome |
| --- | --- | --- |
| Shutdown | Terminates an operating system session following a stop sequence | Machine moves to a powered-off or platform-selected state |
| Reboot / Restart | Stops the operating system cleanly and starts it again | Machine begins a new boot cycle |
| Poweroff | Stops the operating system and requests power off | Machine transitions to the powered-off state |
| Halt | Stops system execution | Depending on OS/platform, power may still remain supplied |
| Forced reset | Restarts hardware without completing the normal shutdown sequence | In-flight work and buffered data may be lost |
| Power loss | Unexpected loss of electrical power | No opportunity to run the shutdown sequence |

Exact names and behaviors depend on the operating system, firmware, device, and configuration. On servers, reboot and poweroff are usually distinct administrative actions; physical power buttons can also be configured to request a soft shutdown rather than immediately cutting power.

### 1.1. Graceful shutdown and forced shutdown

In a graceful shutdown, the system gets the chance to:

- Stop accepting new work.
- Complete or reject in-flight requests.
- Save state and checkpoints.
- Flush required buffers.
- Close sockets, file descriptors, and devices.
- Unmount filesystems in the proper order.

In a forced shutdown, one or more of these steps are skipped or cut short. For example, holding the power button until the machine turns off can cut hardware power without letting applications or the kernel finish writing data.

### 1.2. Closing an application differs from shutting down the machine

Closing an application window does not necessarily stop all background processes; stopping one service does not necessarily stop dependent services; and terminating a process does not by itself guarantee its data is durable on the device. Shutdown is a system-wide workflow coordinating many components in order.

## 2. Why is a graceful shutdown needed?

Computers use multiple caching layers to improve performance. Data may currently reside in:

- Application buffers.
- Runtime library buffers.
- The kernel page cache.
- Block-layer write queues.
- Caches inside an SSD, HDD, or storage controller.

A successful write call may only mean data was copied into a volatile buffer that is lost on power loss. Graceful shutdown lets these buffer layers perform writeback and asks devices to complete required operations under storage protocols.

### 2.1. What can happen on an abrupt power-off?

Suppose an application updates a file:

1. The application modifies data in its buffer.
2. The runtime transfers data to the kernel.
3. The kernel marks page cache pages as dirty.
4. The kernel schedules writing to the device later.
5. The device may continue holding data in its internal cache before writing to media.

If power fails midway, new content may not have reached persistent storage. The file may contain old data, partial new data, or a state depending on the filesystem and device. If multiple files or metadata items were updated simultaneously, the application may observe an inconsistent business state.

### 2.2. Consistency and durability are two different properties

- **Filesystem consistency:** filesystem structures still satisfy internal invariants—for instance, metadata and block references are not corrupted in a way the filesystem cannot recover from.
- **Application durability:** data that the application confirmed as committed still survives crashes according to the guarantees promised by the application.

A filesystem journal can help recover metadata after a crash, yet does not by itself guarantee every business transaction was fully written. Conversely, an application with a WAL can recover committed transactions even when some data pages had not yet been written to their final locations.

## 3. Stages of a graceful shutdown

Exact procedures vary across Linux, Windows, macOS, and embedded systems. A general model:

```mermaid
flowchart TD
    A["User / admin requests shutdown or reboot"] --> B["Service manager begins stopping the system"]
    B --> C["Stop accepting new work"]
    C --> D["Stop applications and services in order"]
    D --> E["Finish transactions, flush buffers, close files/sockets"]
    E --> F["Unmount filesystems and shut down devices"]
    F --> G["Kernel executes final steps"]
    G --> H{"Requested mode"}
    H -->|Reboot| I["Reset / restart platform"]
    H -->|Poweroff| J["Request firmware / ACPI power off"]
    I --> K["New boot sequence"]
```

The diagram shows a logical flow; operating systems may run some steps in parallel, repeat steps, or use their own ordering. Some services must stop before others—for example, an application needs the database still running to finish transactions.

### 3.1. Receiving the shutdown request

Requests can originate from a user interface, administrative command, service manager, maintenance schedule, power button, or power policy. The operating system determines which mode to execute: restart, poweroff, sleep, or hibernate.

A legitimate shutdown request typically goes through system APIs and the service manager to notify processes. Hardware resets or power losses bypass most of this path.

### 3.2. Stopping new work

Services should transition into a draining state:

- Mark the instance no longer ready to receive new requests.
- Stop accepting new connections or stop pulling messages from queues.
- Keep active connections alive for a bounded period.
- Finish requests that can complete safely; reject or cancel remaining ones per policy.
- Stop spawning new background jobs.

In multi-instance systems, load balancers or orchestrators must remove the instance from traffic rotation before the process stops completely. If a stop signal is sent while new requests still arrive, shutdown can drag on or in-flight requests can fail mid-processing.

### 3.3. Stopping services according to dependencies

Services with dependencies must be stopped in the proper order. Example:

```text
Web application
    |
    v
Message broker / cache
    |
    v
Database / storage service

When stopping:
  application stops accepting requests and flushes work
  -> worker stops fetching messages
  -> broker/database is stopped after clients finish
```

This is only a dependency example; actual ordering is determined by service manager configuration and application architecture. Stopping the database before the application finishes can cause in-flight requests to fail.

### 3.4. Syncing data and unmounting filesystems

After processes stop, the kernel and system services finish necessary writeback, close devices, and unmount filesystems. Filesystems may be switched to read-only state before unmounting, depending on the system and workflow.

### 3.5. Transitioning power state

After the kernel's final steps, the operating system requests the platform to reset or enter a powered-off state. On modern PCs, ACPI and firmware participate in controlling power states. Details depend on the motherboard, firmware, drivers, and platform; not every device follows the same hardware sequence.

## 4. Processes and signals when stopping services

On Unix-like systems, the service manager typically uses signals to ask processes to terminate. Signals are an asynchronous notification mechanism; applications can install handlers for certain signals and perform appropriate cleanup.

### 4.1. SIGTERM and SIGKILL

- **SIGTERM:** requests the process to terminate. The process can catch the signal, stop accepting work, finish in-progress work, and release resources.
- **SIGKILL:** forces the kernel to terminate the process. The process cannot catch, block, or ignore this signal, so it has no opportunity to run cleanup handlers.

Other signals have distinct meanings; for instance, SIGINT is typically tied to terminal interrupts. Do not treat every signal as a graceful shutdown request.

### 4.2. Sample service shutdown workflow

A server service may handle SIGTERM with these steps:

1. Set a shutting_down flag to prevent creating new work.
2. Remove the instance from readiness/health checks.
3. Stop accepting new connections and stop pulling new messages.
4. Wait for in-flight requests within a time limit.
5. Commit or rollback open transactions.
6. Flush logs and required persistent state.
7. Close files, sockets, threads, and resources.
8. Exit the process with an appropriate status code.

Pseudocode example:

```python
def graceful_shutdown_coordinator():
    server.set_ready(False)
    server.stop_accepting()
    worker_queue.stop_fetching()

    worker_queue.wait_for_inflight(timeout=20)
    database.close_after_transactions()
    logger.flush()
    server.close_connections()
    exit_process()
```

This is pseudocode illustrating the coordinator's shutdown sequence, not a built-in API of any specific framework. Real signal handlers must follow runtime safety rules; many applications simply set a flag or wake an event loop in the handler and let a coordinator perform cleanup in a safe context.

### 4.3. Timeouts and forced termination

A service manager cannot wait indefinitely for a hung service. It usually grants the process a grace period. Once time expires, the system may send SIGKILL or use an equivalent mechanism to terminate the process.

Too short a timeout can kill a service before it finishes transactions or flushes data. Too long a timeout can delay the whole machine from shutting down, extending maintenance windows. Set timeouts based on real processing times and maintain metrics to detect slow shutdowns.

### 4.4. Child processes and leftover resources

Parent processes must manage their workers and child processes. Terminating only the parent without coordinating with workers can cut background work short or leave incomplete state. On Unix, init/the service manager also adopts and reaps orphaned processes; however, reaping does not replace application-level cleanup.

## 5. Linux and systemd: a typical workflow

On many Linux distributions using systemd, systemctl sends requests to systemd PID 1 to transition the system to the corresponding shutdown target. systemd stops units according to configured dependencies and ordering, then performs the final shutdown steps.

### 5.1. Common commands

```bash
# Restart the machine
sudo systemctl reboot

# Power off the machine
sudo systemctl poweroff

# Schedule shutdown in one minute
sudo shutdown -h +1

# Cancel a pending scheduled shutdown
sudo shutdown -c
```

Command names and execution privileges depend on the system. Before running them on a remote machine, verify you are on the right host, have console access or a recovery plan, and have no critical tasks running. The commands above are educational examples only; this lesson does not execute commands on a machine.

### 5.2. systemd stopping units

systemd manages services, mounts, swap, sockets, timers, and other units. During shutdown, it transitions through targets and stops units by dependency/order. For services, properties such as TimeoutStopSec, KillMode, and SendSIGKILL affect how processes are asked to stop and handled on timeout.

Do not assume every service receives the same signal sequence or the same timeout. Behavior depends on the unit file, systemd version, and service configuration.

### 5.3. Checking services before maintenance

Useful observation commands:

```bash
systemctl --failed
systemctl status my-service
journalctl -u my-service --since "1 hour ago"
```

These commands only read status and logs. They help identify failed services or abnormal activity before shutting down. On production machines, combine these with application health checks, replication status, queues, and operational alerts.

## 6. Windows and other operating systems

Windows also performs a graceful shutdown sequence: notifying applications and services, waiting for them to stop, flushing required system data, and transitioning the platform to the corresponding power state. Applications can receive session-ending notifications or service-stop events to clean up.

Example Windows administrative commands:

```powershell
# Shut down after 60 seconds
shutdown.exe /s /t 60

# Restart after 60 seconds
shutdown.exe /r /t 60

# Abort a scheduled shutdown request
shutdown.exe /a
```

Real options may also include force, reason, and comment flags. Options that force-close applications can cause loss of unsaved data; use them only when you understand the impact. Windows UI and policies may differ by version, domain policy, and user permissions.

Across macOS, Linux, embedded operating systems, and hypervisors, command names and service workflows differ, yet the general principles remain the same: stop accepting work, stop services, sync data, close devices, and transition power state.

## 7. Buffers, writeback, and data durability

To understand why shutdown must sync data, trace the path of a file write.

```text
Application
  |
  | write()
  v
Kernel page cache (dirty pages)
  |
  | writeback
  v
Block layer / I/O queue
  |
  v
Controller / device cache
  |
  v
Flash cells / magnetic media
```

A successful write() usually does not mean data has reached persistent media. The kernel may simply accept data into the page cache and write it to the device later.

### 7.1. Dirty pages and background writeback

The page cache holds file data pages in RAM. When an application writes, the kernel may mark pages dirty and schedule writeback. Writeback runs in the background to reduce unwritten data and avoid waiting for full device latency on every write.

If the machine shuts down gracefully, the kernel gets the opportunity to complete required writes. On sudden power loss, dirty pages existing only in RAM are lost. Journaling or copy-on-write mechanisms can protect certain filesystem structures, but do not automatically recover unwritten application data.

### 7.2. close() does not mean durable

Closing a file descriptor releases process resources and may cause the runtime/kernel to handle some state. However, ordinary close() is not a guarantee that data has been stored durably on the device. Applications must use appropriate synchronization APIs if durability is required.

### 7.3. fsync() and fdatasync()

On Unix-like systems:

- fsync(fd) requests synchronization of file data and the metadata required to retrieve that data.
- fdatasync(fd) focuses on data and metadata required to read the data back; metadata not affecting retrieval may not need synchronization.

A successful return is a guarantee under the operating system and storage stack's contract. If the device or firmware falsely reports completion while data remains in a volatile cache, actual protection may be lower than expected.

C example:

```c
int fd = open("state.bin", O_WRONLY | O_CREAT, 0600);
if (fd < 0) {
    /* handle error */
}

if (write(fd, buffer, length) != length) {
    /* handle partial write and error */
}

if (fsync(fd) < 0) {
    /* do not treat data as durable */
}

if (close(fd) < 0) {
    /* handle close error */
}
```

This is a simplified example. Real code must handle partial writes, EINTR, errors on every call, file permissions, and existing files. For large files, loop write until all data is written.

### 7.4. Atomic rename and directory synchronization

A common safe file-update pattern is:

1. Write new content to a temporary file on the same filesystem.
2. fsync() the temporary file to request file data be persisted durably.
3. Rename the temporary file to the target name via rename.
4. fsync() the parent directory to synchronize directory entry changes if durability across crashes is required.

```text
state.tmp --write + fsync--> new durable file
    |
    | rename within same filesystem
    v
state.dat --fsync parent directory--> new name synchronized
```

Rename within the same filesystem is typically atomic with respect to namespace observation: readers see the name pointing to either the old file or the new file, rather than a half-updated name. Yet rename atomicity does not by itself guarantee durability after power loss; file and directory synchronization are needed per the OS/filesystem contract.

### 7.5. Storage devices and volatile caches

SSDs, HDDs, and controllers can have their own write caches. Storage protocols provide flush commands or the Force Unit Access (FUA) mechanism to request that data reach non-volatile storage according to the device contract. If a device disobeys commands or has buggy firmware, software alone cannot create absolute physical guarantees.

Devices with power-loss protection (PLP) can use capacitors or backup power to finish buffered writes when power fails. This is a useful hardware feature for systems requiring durability, though proper device configuration and testing are still necessary.

## 8. Journaling, filesystems, and crash consistency

Filesystems must update both file data and metadata such as inodes, directory entries, allocation bitmaps, and extents. If power fails midway, structures can become inconsistent without a recovery mechanism.

### 8.1. Journaling

A journaling filesystem writes certain changes to a journal before or alongside updating primary metadata. After a crash, the filesystem can replay or discard incomplete journal transactions to restore structural invariants.

Different journaling modes protect different scopes. Some filesystems journal metadata while file data can still be stale or partially written after a crash. Thus, "journaled filesystem" does not mean every file write is durably committed.

### 8.2. Metadata consistency and application consistency

For example, an application saving an order updates:

- order.json.
- payment.log.
- an index file pointing to the order.

The filesystem can recover metadata for all three files so the directory structure is valid, yet does not guarantee the three contents reflect the same transaction. If only two files were updated before power loss, the application may see inconsistent business data.

Applications need their own transactions, logs, write protocols, or atomic update mechanisms to preserve business invariants.

### 8.3. fsck and recovery

After an unclean shutdown, the system may:

- Automatically replay the filesystem journal.
- Run filesystem checks when deemed necessary.
- Mark filesystems as needing checking.
- Boot into recovery mode on severe errors.

Tools like fsck can check/repair filesystem structures depending on filesystem type and mount state. Do not run filesystem repair commands on a filesystem mounted read-write unless tool documentation explicitly allows it.

## 9. Databases: WAL, commits, and checkpoints

Databases typically need to guarantee that acknowledged transactions are not lost after a crash. A common technique is **Write-Ahead Logging (WAL)**.

### 9.1. The write-ahead principle

WAL requires log information sufficient to recover changes to be durably written before the corresponding data pages are written to their final locations. On commit, the database writes a commit record to the log and syncs the log according to durability configuration. After a crash, the database uses the log to redo or undo necessary changes.

```text
Transaction
   |
   v
Write WAL records
   |
   v
Write commit record
   |
   v
Flush WAL per durability policy
   |
   v
Return commit acknowledgment

Data pages can be written later
```

This is a general model. Details vary by database, synchronous/asynchronous commit modes, group commit, replication, and storage configuration.

### 9.2. Checkpoints

A checkpoint records a recovery point and helps bound the amount of WAL that must be scanned upon restart. The database can push dirty data pages to storage, write a checkpoint record, and update related metadata.

A checkpoint does not necessarily mean old logs are deleted immediately; the database can only reuse or truncate logs when recovery, replication, and backup conditions allow.

### 9.3. Database shutdown

When stopped cleanly, a database typically:

- Stops accepting new connections or transactions per policy.
- Waits for or aborts active transactions.
- Writes/flushes required WAL records.
- Performs a checkpoint or shutdown checkpoint depending on the engine.
- Closes files and releases locks.

If a database is forcibly killed or loses power, the next startup may run crash recovery. WAL helps recover transactions according to configured guarantees; it does not mean uncommitted transactions are preserved.

### 9.4. WAL synchronization and replicas

A replicated database may acknowledge a commit after the log is written on the primary node, or after a number of replicas confirm, depending on consistency/durability policies. Shutting down a node must account for replication lag and quorum. Stopping too many nodes simultaneously can cause a cluster to lose availability or quorum even if each node shut down cleanly.

## 10. Shutdown in services, containers, and orchestration

Modern applications often run in containers managed by an orchestrator. Container shutdown is part of the service-stopping workflow, not a replacement for host shutdown.

### 10.1. Containers receiving SIGTERM

When a runtime requests a container to stop, the main process typically receives SIGTERM first. The runtime waits for a grace period; if the process does not exit in time, the runtime may send SIGKILL.

Applications inside containers must:

- Handle SIGTERM in PID 1 or an appropriate init.
- Set readiness to false.
- Stop accepting new requests/messages.
- Complete or roll back in-flight work.
- Flush data/logs and close resources.
- Exit before the grace period expires.

If the application ignores signals, the runtime may have to forcibly terminate it. If PID 1 inside the container is a shell script that fails to forward signals properly, the child application may not receive the stop request as intended.

### 10.2. Kubernetes and termination grace periods

In Kubernetes, when a Pod is deleted or replaced, kubelet runs a termination sequence. A preStop hook (if configured) runs during termination; the container receives a termination signal and is granted time according to terminationGracePeriodSeconds. When time expires, remaining processes may be forcibly terminated.

This time must be sufficient for:

- Load balancers/service endpoints to stop routing traffic to the Pod.
- The application to drain in-flight requests.
- Workers to complete messages or safely return messages to the queue.
- Database transactions and logs to close cleanly.

Do not assume every platform delivers signals, updates endpoints, and runs hooks at the exact same instant. Applications should tolerate new requests arriving during a brief transition window.

### 10.3. Host shutdown and container shutdown

When a host shuts down, the container runtime and orchestrator on the host must stop containers per policy. If the host loses power or undergoes a hard reset, containers have no chance to handle SIGTERM. Therefore, durable data must be protected at the application, volume, and storage layers; graceful shutdown reduces risk rather than replacing backups or crash recovery.

## 11. Application restarts, service restarts, and machine reboots

Restart operations have different scopes:

| Scope | What is restarted | Main Impact |
| --- | --- | --- |
| Worker restart | One worker process | In-flight requests/jobs must be drained or retried |
| Service restart | One service and its related processes | Connections and in-memory state of the service are recreated |
| Container/Pod restart | A container or workload instance | May change IP, node, or local state; volumes may be preserved depending on configuration |
| Host reboot | The entire operating system on the machine | Every process and service on the host stops and starts again |
| Power cycle | Power off and power back on | Stronger hardware impact than a logical reboot; may lose volatile caches without protection |

Restarting a single service is usually faster and limits blast radius, yet does not resolve kernel, driver, or hardware errors. A host reboot may be required when updating the kernel, firmware, or resolving system states unrecoverable by restarting a service.

### 11.1. Rolling restarts

With a multi-node cluster, nodes can be restarted in batches:

1. Check health, quorum, replication lag, and capacity.
2. Drain the node from traffic or mark it unready.
3. Drain requests and stop services gracefully.
4. Restart the node.
5. Verify services, replication, and health after the node comes back up.
6. Return the node to traffic and move to the next node.

Rolling restarts must ensure remaining nodes hold enough capacity and quorum. If an application runs a single instance or a database lacks redundancy, restarting can cause downtime.

## 12. Pre- and post-shutdown checklists

### 12.1. Before shutting down or rebooting

- Confirm the correct host, environment, and maintenance window.
- Notify users or dependent systems when necessary.
- Check running jobs, transactions, batches, and queues.
- Check database status, replication, quorum, and backups.
- Stop accepting new traffic and drain connections.
- Ensure applications have an adequate graceful shutdown window.
- Save critical configurations or data per application procedures.
- Confirm console access or recovery options if the machine fails to boot back up.

### 12.2. After the machine restarts

- Check boot logs and filesystem/recovery errors.
- Check service and process status.
- Check database recovery, WAL replay, and replication lag.
- Check mounts, volumes, free space, and permissions.
- Confirm health checks and readiness.
- Check logs to see whether the prior shutdown completed cleanly or hit a timeout/kill.
- Run appropriate business checks or smoke tests.

### 12.3. Signs of an unclean shutdown

Some indicators:

- Logs show processes were killed by SIGKILL or timed out.
- Databases report crash recovery or WAL replay on boot.
- Filesystems require journal replay or checks.
- Temporary files, locks, or incomplete transactions remain.
- Services fail to start due to invalid dependencies or corrupted data.
- Event logs record power loss, bugchecks, or unexpected resets.

Crash recovery does not necessarily mean data is corrupted; many systems are designed to recover after crashes. However, verify state after recovery and investigate the cause of the abnormal shutdown.

## 13. Common misconceptions

| Common Misconception | Accurate Understanding |
| --- | --- |
| "Closing a file means data is on the SSD." | close() does not guarantee durability; synchronization APIs and devices honoring flush/FUA are needed. |
| "Calling sync once makes all application operations atomic." | Syncing data does not create transaction atomicity across multiple files or operations. |
| "A filesystem journal guarantees no file data loss." | Journals usually protect certain filesystem invariants; application data can still be stale or partially written. |
| "Both SIGTERM and SIGKILL give apps time to clean up." | SIGTERM can be handled; SIGKILL terminates the process without running handlers. |
| "Restart and power cycle are the same." | A logical reboot does not necessarily cut power completely; a power cycle takes hardware through power-off/power-on states. |
| "Database returning commit means data pages are at their final places." | With WAL, the commit log may be durable while data pages are written later. |
| "A clean host shutdown always preserves all data." | Shutdown reduces risk; hardware, firmware, software, or durability-config bugs can still cause data loss. |
| "Deleting a container always loses volume data." | Data lifecycle depends on filesystem/volume types and storage config; a container's writable layer differs from a persistent volume. |
| "Rolling restart just means rebooting each node." | You must verify quorum, capacity, replication, traffic draining, and readiness between steps. |

## 14. Self-check questions

**Question 1.** How does graceful shutdown differ from a forced reset?

**Answer:** Graceful shutdown gives applications, services, the kernel, and devices time to stop, sync data, and close resources. A forced reset can skip these steps.

**Question 2.** Why does a successful write() not guarantee data is durable?

**Answer:** Data may only have been copied into a runtime buffer or the kernel page cache, to be written to the device later.

**Question 3.** How does SIGTERM differ from SIGKILL?

**Answer:** SIGTERM is a termination request that an application can handle; SIGKILL cannot be caught or ignored and does not let the process run cleanup handlers.

**Question 4.** What is the role of fsync()?

**Answer:** It requests the operating system to synchronize file data and required metadata to the storage layer per the system contract; actual durability also depends on devices and caches.

**Question 5.** Why is updating a file via temp file, fsync, rename, and directory fsync safer than overwriting directly?

**Answer:** This combines durability of the new content with the atomicity of rename within the same filesystem and directory entry synchronization to improve crash resilience.

**Question 6.** How does WAL help a database recover?

**Answer:** WAL writes change and commit records before data pages must be written to their final positions; on startup, the database uses the log to redo/undo per engine rules.

**Question 7.** Why can a journaled filesystem still leave an application seeing inconsistent business data?

**Answer:** Journals mainly protect filesystem structure; they do not automatically provide atomic transactions across multiple files or business steps.

**Question 8.** When Kubernetes stops a Pod, why must a termination grace period be set?

**Answer:** So the application has time to stop receiving traffic, drain requests, finish work, flush data, and exit before being forcibly terminated.

**Question 9.** Is rebooting the host necessarily the best measure when a single service fails?

**Answer:** No. If the fault lies only within the service, restarting the service may suffice and limits blast radius. A reboot is more appropriate when the issue involves the kernel, drivers, firmware, or system-wide state.

## Takeaways

Graceful shutdown is a workflow stretching from applications down to hardware: stop accepting new work, drain in-flight work, stop services by dependency, sync data, close resources, unmount filesystems, and transition the platform to reboot or poweroff. SIGTERM gives processes a chance to clean up; SIGKILL and power loss deny that chance.

A successful write or file close does not ensure data is durable. Page cache, writeback, device caches, fsync, flush/FUA, filesystem journals, and database WAL each solve different pieces of the puzzle. Filesystem consistency does not replace application transaction durability. For services and containers, design readiness/draining, appropriate timeouts, and safe recovery. After a machine comes back up, inspect logs, filesystems, databases, replication, and health before returning the system to service.
