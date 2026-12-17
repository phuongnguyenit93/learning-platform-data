# Forced Termination, Severe Failures, and Leftover Resources

## 1. When a process gets no chance to clean up itself

In graceful shutdown, a program receives a stop request, stops accepting new work, drains in-flight work, and then closes dependencies and releases resources in order. Yet a process can also disappear abruptly: terminated by the OS for running out of memory, killed by a watchdog, hitting a severe error, force-stopped by an administrator, losing the host, or losing power.

**Forced termination** is ending a process without guaranteeing that the application-controlled shutdown procedure runs completely. In such situations, `finally` blocks, destructors, cleanup callbacks, log flushes, or client-side transaction cleanup may never execute.

This does not mean every resource is left behind. Operating systems typically reclaim resources bound exclusively to the process when it terminates. However, externally written changes, temporary files, independent child processes, leases, remote locks, transactions with uncertain outcomes, and work already dispatched to other services may persist or remain in an ambiguous state.

This lesson belongs to the **Shutdown and Cleanup** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of any specific programming language. The focus is on understanding what happens when cleanup does not run, classifying resources by owner and boundary, and designing recovery so new processes can resume safely.

| Term | Meaning |
|---|---|
| **Forced termination** | Ending a process without guaranteeing application cleanup |
| **Fatal failure** | Severe error rendering the process unable to continue normal operation |
| **Crash** | Process ending outside normal termination paths |
| **Orphan process** | Child process continuing to run after its parent process ends |
| **Zombie process** | On some Unix-like systems, a finished child whose exit status has not yet been reaped by its parent |
| **Stale resource** | Leftover resource or metadata whose valid owner/lifecycle has already ended |
| **Recovery** | Procedure restoring a system to a consistent state after failure |
| **Reconciliation** | Comparing desired state against actual state and repairing discrepancies |
| **Idempotency** | Repeating an operation without creating unintended extra side effects |
| **Fencing token** | Generation/sequence value used to reject stale owners that lost a lease |
| **Durability** | Ability of confirmed written data to survive failures |

## 2. How do graceful shutdown and forced termination differ?

| Aspect | Graceful shutdown | Forced termination |
|---|---|---|
| Admission | Time to close gates and stop accepting work | May not close gates in time |
| In-flight work | Can drain, cancel, or checkpoint | May be interrupted mid-flight |
| Cleanup code | Has opportunity to run in order | Not guaranteed to run |
| Logs/telemetry | Can flush with timeout | User-space buffers can be lost |
| Local resources | Actively closed by application, remainder reclaimed by OS | OS/runtime reclaims process-owned resources once process actually exits |
| External state | Can commit/roll back/release per protocol | May leave leases, transactions, or operations with unknown outcomes |
| Recovery | Usually requires less repair of partial state | Must detect and recover partial state |

### 2.1. Forced termination is not a single failure type

A process can end via:

- An operator or supervisor requesting immediate kill.
- Grace period expiring and the orchestrator escalating from graceful stop to force kill.
- Out-of-memory killer or container memory limit.
- Watchdog detecting an unresponsive process.
- Fatal signal or unhandled fatal exception.
- Runtime abort due to an invariant violation.
- Host shutdown, kernel failure, or power loss.

These causes differ in leftover evidence, ability to run crash handlers, and scope of affected resources.

### 2.2. Process exit does not mean the system has recovered

Process exit is an event at one boundary. Queues, databases, remote services, filesystems, and child processes have their own lifecycles. Systems must inspect those boundaries before letting a new instance accept work.

## 3. Ways a process can terminate abruptly

### 3.1. External force kill

A supervisor or operator may send a termination request that prevents the application from running handlers. On Unix-like systems, `SIGKILL` cannot be caught, blocked, or ignored. On Windows, a process can be terminated via corresponding administrative APIs. Exact details vary by OS, yet the common point is that the application gets no chance to run normal cleanup.

### 3.2. Fatal signals or unhandled exceptions

Faults like invalid memory access, illegal instructions, or stack overflow can cause the runtime/OS to terminate the process. Some runtimes generate exception reports or core dumps; certain conditions make crash handlers unsafe or impossible to run.

### 3.3. Out-of-memory termination

When a process exceeds memory limits or the system cannot satisfy memory pressure, the OS/container manager may kill the process. The application may receive no opportunity to clear caches or write shutdown logs. Rely on exit status, kernel/container events, and metrics to diagnose the cause.

### 3.4. Watchdogs or health managers

Watchdogs can kill processes when heartbeats stop, event loops block, or health checks fail. Yet a timeout does not automatically prove a process is dead; sometimes it is merely slow. Watchdog policies must avoid false kills during overload or long pauses.

### 3.5. Host or power failures

On power loss or kernel crashes, processes cannot run cleanup. The kernel may also fail to flush buffered data. After reboot, recovery must rely on filesystem/database journals, transaction logs, checkpoints, and reconciliation mechanisms.

## 4. Cleanup handlers are not the final guarantee

Mechanisms like `finally`, destructors, scope guards, `defer`, shutdown callbacks, or signal handlers help along controlled exit paths. They are not guaranteed to execute across every form of process termination.

### 4.1. When can cleanup code fail to run?

- Process is force-killed.
- Host loses power or kernel crashes.
- Runtime aborts immediately amid memory corruption.
- Stack overflow leaves insufficient stack for handlers to run.
- Process is OOM-killed before getting a chance to handle anything.
- Fatal errors leave the runtime in an unsafe state.

### 4.2. Signal handlers are constrained

On some systems, signal handlers are permitted only a very narrow set of safe operations. Never arbitrarily allocate, lock, run complex logging, make network calls, or call non-async-signal-safe runtime APIs inside handlers. A buggy handler can deadlock or further corrupt process state.

### 4.3. Crash handlers should do minimal work

When platforms support crash handlers, their goal is typically recording minimal info and handing off to the system's crash-reporting facility. Do not rely on crash handlers to finish transactions, upload large logs, or clean up all resources.

### 4.4. Cleanup requires an external recovery layer

Critical tasks—completing transactions, reclaiming leases, deleting temporary files, and determining whether operations committed—must be designed so another process or management service can handle them after a crash.

## 5. What does the OS reclaim automatically?

Once a process actually ends, the OS usually reclaims resources belonging exclusively to it:

- Process address space and memory mappings.
- OS threads belonging to the process.
- File descriptors/handles held by the process.
- Certain kernel object references when the last handle closes.
- Socket handles and connection states belonging to the process.
- Certain quotas/accounting tied to the process.

Reclamation follows OS and resource-type semantics. If a resource is shared or referenced by another process, it may persist.

### 5.1. Process memory

Private process address space is reclaimed on exit. However, data the process already wrote to files, shared memory, databases, or remote services is not automatically undone.

### 5.2. File descriptors and handles

The OS closes handles belonging to the process on termination. Yet if a handle was duplicated, inherited, or passed to another process, the underlying resource can remain held by live references.

### 5.3. Sockets and remote peers

Local socket handles are handled by the OS on exit. Peers may see disconnect/reset or notice only after timeouts depending on protocols and network state. Closing a socket does not mean remote operations rolled back.

### 5.4. Threads

Threads inside the process do not keep running independently after the process ends. Separate spawned child processes, however, are distinct processes and may continue living without a process-tree management policy.

## 6. Local resources left behind as files and metadata

The OS reclaiming handles does not mean it deletes files created by the process. Filesystem artifacts can linger:

- Temporary files.
- PID files.
- Application-created lock files.
- Partial downloads or partial outputs.
- Unrotated log files.
- Incomplete checkpoints.
- Directories created for jobs.
- Pre-publish staging files.

### 6.1. Handles close, files remain

A file created on disk is data with its own lifecycle. When a process dies, its descriptor closes yet the file is not automatically deleted. If an application uses that file as a "currently running" marker, the next startup may mistake the stale marker for a live process.

### 6.2. PID files can go stale

A PID file is merely metadata recording a process ID. After a crash, the file may stay behind even though the process is dead. The OS can also reuse that PID for another process. Never conclude a matching PID belongs to the old process solely because it exists; verify identity/generation or use proper lock primitives.

### 6.3. Lock files vs. kernel locks

A file named `service.lock` may just be an application-created marker; it does not magically become a kernel lock. Some advisory/file locks are released automatically by the kernel when descriptors/processes close, yet the marker file remains. Distinguish metadata marker files from real lock primitives.

### 6.4. Partial outputs

If a process writes directly to the destination file and crashes midway, the file contains partial data. A safer approach writes to a separate staging file, flushes per durability requirements, verifies, and publishes via an atomic operation suited to the filesystem. Directory metadata and crash durability still require verification per OS/filesystem.

## 7. Written data and durability

A process can end after calling write yet before data is durably persisted. Distinguish:

- Data still in application buffers.
- Data handed over to the kernel.
- Data residing in the page cache or filesystem cache.
- Data flushed per contract.
- Data confirmed durable by storage.

### 7.1. Successful write does not always equal durable

A successful write API call usually indicates data was accepted at some layer, not always that it rests durably on hardware. For critical data, understand flush/fsync/barrier semantics and the storage stack.

### 7.2. Atomicity and durability are distinct properties

Atomic rename or atomic pointer swaps avoid partial visibility at the namespace/concurrency level, yet do not automatically guarantee persistence after power loss. Account for both atomicity and durability.

### 7.3. Journals and write-ahead logs

Databases/filesystems can use journals or write-ahead logs to restore structure after a crash. Applications can likewise use logs/checkpoints to replay or determine how far operations progressed.

## 8. Shared memory, IPC, and kernel objects

Not every resource has a lifetime tied strictly to the creating process:

- Shared memory segments.
- Named semaphores/events.
- Named pipes or IPC endpoints.
- Memory-mapped files.
- Message queues.
- Device contexts or accelerator resources.
- Handles passed to other processes.

### 8.1. Shared memory can outlive the process

Process death does not necessarily delete shared memory if created with persistent semantics or while other processes remain attached. Some APIs require explicit unlink/delete; some objects live until the final reference closes.

### 8.2. Named objects

Named semaphores, events, or IPC objects can persist according to platform namespaces and policies. Know whether objects are reclaimed on process exit, handle count zero, explicit unlink, or system reboot.

### 8.3. Device resources

Drivers may reclaim some contexts when file/device handles close, yet submitted work or device states may carry separate semantics. GPUs, accelerators, and peripherals require driver/API-specific recovery; never assume all commands canceled instantaneously when the client process died.

## 9. Child processes and process trees

A process can spawn child processes to run workers, shell commands, encoders, or helpers. When the parent dies, children do not necessarily exit automatically.

### 9.1. Orphan processes

An orphan is a child still running after its parent exits. On some Unix-like systems, children may be reparented to a managing process such as init/subreaper. Reparenting does not automatically kill the child.

### 9.2. Zombie processes

On Unix-like systems, a zombie is a child that has exited whose exit status has not yet been collected via wait/reap by its parent. If the parent already died, the new managing process may assume reaping duties per system mechanics. Zombies are not running processes and normally do not hold address space like live processes.

### 9.3. Managing process groups or job objects

If a workload spans a parent and multiple children, manage them as one unit:

- Unix-like: process groups/sessions or an appropriate supervisor.
- Windows: Job Objects with child-process management policies.
- Containers/orchestrators: PID namespaces and runtime process policies.

Details vary by platform. Never store only the parent PID and assume all children vanish when the parent exits.

### 9.4. Children can hold ports, files, or leases

Orphan children can still hold sockets, descriptors, locks, or credentials. A new instance may fail to bind a port, or two workers might process the same job if the old process tree was never stopped.

## 10. Network connections and leftover remote operations

Process death closes local connection handles via the OS, yet remote systems may not detect it immediately or may already have received requests before disconnection.

### 10.1. Client disconnect does not prove the server stopped

An HTTP/RPC request may already have reached the server and be executing. Client death does not guarantee the server cancels the operation. The server may complete side effects even though the caller never receives the response.

### 10.2. Operation outcomes can be ambiguous

For example, a client sends a payment request, the server commits the transaction, and the response is lost. When the client restarts, it does not know whether the operation committed. Blindly resending can create duplicate transactions.

### 10.3. Idempotency keys and operation status

For operations with side effects, request IDs/idempotency keys and status-lookup APIs help new processes verify whether work already occurred. Servers must retain outcomes by key with clear TTLs and semantics.

### 10.4. Socket state is not application state

TCP close, reset, or TIME_WAIT describes transport state. It does not indicate whether business transactions committed, jobs finished, or remote resources were released.

## 11. Abandoned database transactions and connections

When a client process dies, the database may detect the broken connection and roll back uncommitted transactions per database semantics. Yet you cannot assume every transaction always rolls back at every instant.

### 11.1. Commit and lost response

If the server committed before the client died awaiting the acknowledgement, the client sees an ambiguous outcome. Committed transactions are not automatically undone merely because the caller vanished.

### 11.2. Open transactions

Databases may hold transactions/sessions until detecting connection closure or hitting timeouts. Meanwhile, server-side locks and resources may remain held.

### 11.3. Connection pools after restart

The old process's pool disappears with the process. The server needs to detect closed old connections; the new process builds a fresh pool. Slow server-side session cleanup can temporarily occupy capacity.

### 11.4. Business-operation recovery

Use transaction logs, idempotency keys, operation tables, outbox/inbox, or reconciliation to determine whether side effects occurred. Never rely on the assumption "client crash means the database rolled everything back".

## 12. Distributed locks, leases, and remote ownership

A process may hold distributed locks or leases in databases, caches, coordinators, or cloud services. Process death does not mean remote services immediately receive release notices.

### 12.1. Lease expiry

Bounded leases expire automatically if owners stop renewing. This aids post-crash recovery, yet duration must balance fast recovery against falsely declaring healthy owners dead during network pauses.

### 12.2. Fencing tokens

Once a lease is re-granted, the new owner needs a strictly higher token/generation. Resource servers must reject operations carrying older tokens. Relying on TTLs alone risks an old process waking from a pause and writing concurrently with the new owner.

### 12.3. Local cleanup does not replace remote lease protocols

Processes can attempt to release locks in graceful shutdown, yet crash paths cannot depend on those callbacks. Lease expiry, fencing, and reconciliation must protect systems when release never occurs.

## 13. Message queues and dispatched work

A process can die at many points in a message lifecycle:

1. Before publishing.
2. After sending yet before receiving broker acknowledgement.
3. After broker receipt yet before the caller records success.
4. After consumer receipt yet before finishing processing.
5. After processing side effects yet before acknowledging.

Each point can cause duplicates or lost work if semantics are unclear.

### 13.1. Ambiguous publish outcomes

If a producer gets no ack, the broker may already have received the message. Retrying publish can create duplicates. Producers need idempotency/deduplication or appropriate transactional messaging.

### 13.2. Consumer crash before acknowledgement

The broker may redeliver messages after visibility timeouts/lease expirations. Consumers need idempotent processing or transactional handoffs so side effects do not repeat unintendedly.

### 13.3. Consumer crash after premature acknowledgement

Acking before side effects become durable risks losing messages despite unfinished work. Ack timing must follow the delivery contract and durable outcomes.

## 14. Resources in containers and orchestrators

Containers/orchestrators typically stop processes in steps: sending a graceful termination signal, waiting a grace period, and force-killing. If the process fails to exit before the deadline, the orchestrator proceeds per platform policy.

### 14.1. Grace periods are not infinite

Grace periods should suffice for normal draining while remaining bounded. If shutdown hangs, orchestrators force-terminate. Applications must design recovery for this case.

### 14.2. OOM kills

Containers can be killed for breaching memory limits even when the host has spare memory. Cleanup callbacks may never run. Gather container termination reasons, memory metrics, and kernel events externally to the process.

### 14.3. Restarts do not wipe external state

New containers get fresh filesystem layers, yet persistent volumes, databases, queues, network services, and remote leases can persist. Restarting a container does not reset the entire system.

### 14.4. Ephemeral storage

Files in writable layers or ephemeral volumes can disappear when containers are deleted; persistent volumes remain. Know which data is scratch and which must survive restarts.

## 15. Recovery when a process restarts

Recovery determines leftover state after an incident and restores the system to a valid state before admitting new work.

A general sequence:

1. Identify the reason and generation of the previous process.
2. Inspect persistent journals/checkpoints.
3. Detect stale temporary files, markers, and resources.
4. Check for still-living old child processes or workers.
5. Inspect leases/locks and fencing generations.
6. Look up operations with ambiguous outcomes.
7. Reconcile queues, databases, and external services.
8. Restore or discard partial work per policy.
9. Open admission only once recovery finishes.

### 15.1. Recovery must finish before admitting new work if state is unsafe

If a new instance takes requests before knowing whether an old transaction committed, it can trigger duplicate side effects or read inconsistent state. Startup may need a `RECOVERING` state prior to `READY`.

### 15.2. Recovery needs deadlines and observability

Recovery itself can fail or run slowly. Log phases, items to process, recovered items, errors, and duration. If recovery cannot complete, policy may hold the instance unready for operator intervention.

## 16. Journals, checkpoints, and write-ahead logs

A process must not keep critical state solely in memory if crash recovery is required.

### 16.1. Write-ahead logs

WAL records intent/changes to a durable log before applying or confirming data per protocol. After a crash, recovery reads the log to replay or roll back unfinished parts.

### 16.2. Checkpoints

Checkpoints save progress state at a recoverable point. For long jobs, checkpoints let new workers resume from completed work instead of restarting from scratch.

### 16.3. Atomic publish

A common pattern writes new data to a staging file, verifies/flushes per durability requirements, and publishes via an appropriate rename/manifest/version pointer. Readers observe only published versions.

### 16.4. Checkpoints require versioning and validation

Old checkpoints may be incompatible with new program versions or schemas. Include metadata for format version, source job, generation, and checksums, alongside migration/compatibility policies.

## 17. Idempotency and exactly-once expectations

Crashes leave callers unsure how far operations got. Idempotency enables safe retries:

- Associate logical operations with stable IDs.
- Servers persist state/results by ID.
- Duplicate requests return known outcomes or skip repeating side effects.
- Retain keys for windows matching retry/recovery horizons.
- Verify payload consistency when the same ID is reused.

### 17.1. Exactly-once is usually narrow-scoped semantics

In distributed systems, network failures leave callers unsure whether work ran. Many systems achieve effectively-once via idempotency, deduplication, transactions, or outbox/inbox within a defined boundary, rather than an absolute guarantee of zero duplicates across every layer.

### 17.2. At-least-once and at-most-once

- **At-least-once:** retries reduce work-loss risk; duplicates can happen.
- **At-most-once:** avoids duplicate execution; work can be lost if failures happen before completion.
- **Effectively-once:** pairs retries with deduplication/idempotent side effects inside a defined boundary.

### 17.3. Outbox/inbox

Outbox writes business changes and publishable events inside the same database transaction; a publisher forwards events afterward. Consumer inbox/deduplication handles duplicates. This narrows the window of desynchronization between database commits and message publishes.

## 18. Detecting and cleaning stale resources safely

Recovery may need to clean temporary files, PID files, lock markers, orphan jobs, or remote leases. Cleaning too early deletes resources of live owners; cleaning too late causes disk exhaustion or conflicts.

### 18.1. Verify owner/generation

Do not rely solely on filenames or PIDs. Verify:

- Process identity and start time.
- Instance ID or boot ID.
- Generation/fencing token.
- Lease expiry and coordinator state.
- Actual lock primitives.
- Job ID and durable status.

### 18.2. Do not delete purely because a file is old

An unmodified old file can still be a valid artifact. Before deleting, confirm no valid owner remains, no process uses it, and retention policies allow deletion.

### 18.3. Cleanup must be idempotent

Recovery itself can crash again. Every cleanup step should tolerate reruns without harming valid data—for instance, deleting old-generation staging artifacts only after verifying the new output is published.

### 18.4. Quarantine before deletion

For uncertain data, move items to quarantine or flag for review before permanent deletion. This helps during forensics or critical data recovery.

## 19. Crash diagnostics and post-incident evidence

When a process dies, valuable evidence may exist outside the process:

- Exit codes or termination signals.
- OS event logs/kernel logs.
- Container termination reasons and cgroup events.
- Core dumps/minidumps if configured.
- Supervisor/watchdog logs.
- Application logs flushed beforehand.
- Metrics and traces from monitoring systems.
- Database/queue audit logs.
- Deployment versions, build IDs, and configuration revisions.

### 19.1. Core dumps

Core dumps capture memory and thread states at crash time. They aid analysis yet can be large and hold secrets or user data. Enforce proper access controls, retention, encryption, and redaction.

### 19.2. Crash logs do not replace durable audits

Logs sitting in user-space buffers can vanish on force kills. Critical events must be persisted durably or logged off-process per contract. Still, synchronously writing every event carries overhead and requires balance.

### 19.3. Correlation IDs and operation IDs

Correlation IDs stitch logs/traces across the prior process, new process, and downstream services. Operation IDs/idempotency keys query side effects when callers die mid-flight.

## 20. Recovery of multi-instance services

When one replica dies, orchestrators can spin up a replacement. Systems must prevent two instances from believing they simultaneously own one job or writing concurrently to the same resource.

Helpful mechanisms:

- Expiring leases.
- Monotonically increasing fencing tokens per generation.
- Durable queues with visibility timeouts.
- Checkpoints and job ownership records.
- Idempotent operations.
- Startup reconciliation.
- Holding health/readiness false until recovery finishes.

A new replica must never conclude an old replica stopped all operations purely because it disappeared from service discovery. Network partitions or orphan processes can leave two owners active simultaneously.

## 21. Example: process dying after sending a request yet before receiving the response

Suppose service A asks service B to create an invoice:

~~~text
1. A sends create_invoice(operation_id=INV-42)
2. B creates the invoice and commits the database transaction
3. B sends response
4. A is killed before receiving the response
5. A restarts and does not know whether the invoice exists
~~~

If A retries with a new operation ID, B may create a second invoice. If A reuses the same operation ID and B supports idempotency, B returns the already-committed outcome.

Key point: process A dying does not roll back B's committed transaction. Recovery must query or retry using an idempotent protocol.

## 22. Example: stale PID file and orphan child

A supervisor launches a main process; the main process spawns a child encoder. Then the parent is force-killed:

- The parent's PID file stays on disk.
- The child encoder keeps running and holding files/sockets.
- A new instance reads the PID file and thinks the old process is still alive.
- Merely deleting the PID file and launching a new worker can leave two encoders running concurrently.

Safe recovery verifies process identity/generation, manages process groups/job objects or supervisor ownership, checks whether old children still run, and only then removes markers and assigns jobs to the new instance.

## 23. Example: crashing while writing output files

A worker writes results directly to the destination file and crashes midway. The file exists yet is incomplete; a new process cannot treat file existence as proof of job completion.

A better design:

1. Write output to a staging path tagged with job ID/generation.
2. Flush and verify contents per durability requirements.
3. Write a manifest/checkpoint indicating the output is complete.
4. Publish via atomic rename or version pointer appropriate to the filesystem.
5. On restart, check manifests and checksums.
6. Clean up old-generation staging artifacts after confirming no owner remains.

Readers treat only published outputs as valid results.

## 24. Testing forced termination and recovery

Do not test graceful shutdown alone. Simulate process death at critical points:

- After creating a temporary file yet before publishing.
- After sending a remote request yet before receiving the response.
- After database commit yet before acknowledgement.
- After consumer receives a message yet before ack.
- While holding a distributed lease.
- While child processes are running.
- During transactions or file writes.
- When memory limits are exceeded.
- When shutdown grace periods expire.
- Killing the new process while cleanup/recovery itself is running.

### 24.1. Verifying post-restart invariants

After each fault injection, check:

- No unintended duplicate side effects.
- No loss of durably confirmed work.
- No two owners concurrently mutating exclusive resources.
- No unwanted child processes.
- Stale files/markers handled safely.
- Queue messages redelivered or finished per semantics.
- Instances accept no new work before required recovery finishes.

### 24.2. Testing repeated recovery paths

Recovery can be interrupted. Rerun recovery repeatedly to verify cleanup and reconciliation are idempotent, neither deleting valid data nor duplicating side effects.

## 25. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "When a process dies, all resources vanish automatically." | The OS reclaims many process-owned resources; files, remote leases, children, and external state can remain. |
| "Destructors/finally always run when a process ends." | Force kills, power loss, and some fatal failures skip application cleanup. |
| "The OS automatically deletes temp files." | Descriptors close, yet files/markers usually remain. |
| "A leftover PID file means the process is alive." | PID files can go stale and PIDs can be reused. |
| "When the parent dies, children die too." | Children can continue as orphans depending on platform/process policies. |
| "Zombies are still-running processes." | Zombies have exited; only status awaits reaping on certain OSes. |
| "Client crash rolls back remote transactions." | Servers may have committed before clients lost responses. |
| "Closing a socket cancels remote operations." | Peers may have received and kept processing requests. |
| "Leases will be released by cleanup callbacks." | Crash paths require expiry/fencing; callbacks are not guaranteed to run. |
| "Unacked publish means the broker definitely never received the message." | Publish/ack outcomes can be ambiguous; retries can create duplicates. |
| "File existence means output is complete." | Files can be partial artifacts; manifests/checkpoints/validation are needed. |
| "Restarting a container resets all state." | Volumes, databases, queues, and remote resources can still exist. |
| "Core dumps always exist and are safe to share." | Dumps need configuration and can contain sensitive data. |
| "Recovery just means deleting old files." | Databases, queues, children, leases, and external side effects must reconcile. |
| "Exactly-once is an automatic queue guarantee." | Boundaries must be defined with idempotency/deduplication/transactions. |

## 26. Mental model for forced termination and leftover resources

~~~text
             FATAL FAILURE / FORCE KILL
                       |
             APPLICATION CLEANUP SKIPPED
                       |
             PROCESS TERMINATES
                       |
          OS RECLAIMS PROCESS-OWNED STATE
                       |
          EXTERNAL / DURABLE STATE REMAINS?
                 /             \
               NO               YES / UNKNOWN
               |                    |
          START CLEANLY        RECOVERY / RECONCILE
                                    |
                         VERIFY OWNER / GENERATION
                                    |
                         IDEMPOTENT CLEANUP / REPLAY
                                    |
                         RESTORE CONSISTENT STATE
                                    |
                             OPEN ADMISSION
~~~

Forced termination can bypass all application cleanup code. Operating systems still normally reclaim address space, threads, handles, and sockets belonging to the process once it truly ends; yet files, child processes, shared resources, committed transactions, remote operations, leases, and message states have independent lifecycles. You cannot infer "process died" means "everything rolled back" or "every resource disappeared".

When designing a resilient runtime, identify **which resources are process-exclusive and OS-reclaimed, which can be shared or live externally, which side effects carry ambiguous outcomes, which children/leases need fencing, which data requires WALs/checkpoints, which artifacts can go stale, and when recovery must finish before opening admission**. Idempotency, durability, reconciliation, and fault-injection testing allow systems to continue safely after crashes in software runtimes in general, independent of any specific programming language.
