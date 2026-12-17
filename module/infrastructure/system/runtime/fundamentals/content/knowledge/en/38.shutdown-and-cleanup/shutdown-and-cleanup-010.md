# Distinguishing Application Cleanup from Operating System Resource Reclamation

## 1. Why distinguish the two types of cleanup?

When a process terminates, the operating system typically reclaims many resources owned by that process: address space, kernel threads, file descriptors, socket handles, and kernel objects attached to closed handles. That keeps a process's resources from being held indefinitely.

However, process exit does not mean all work the application started completed cleanly in business terms. The OS cannot know how a file must be flushed according to its format, whether a transaction should commit or roll back, whether a message needs an ack or requeue, or whether a remote lease must be returned.

This lesson belongs to the **Shutdown and Cleanup** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming languages. Runtime in this module means the runtime of **programs and software in general**, not tied to any single programming language.

**Core idea:** OS cleanup mainly reclaims kernel-managed resources when a process or handle ends. Application cleanup finishes protocols, data, transactions, notifications, leases, and obligations that only the application understands. Both layers complement one another; process exit cannot substitute for all application cleanup.

## 2. Two layers of responsibility

Responsibilities fall into two groups:

- **Application-level cleanup:** the application or runtime calls APIs to flush, commit/roll back, ack/nack, unsubscribe, release leases, close pools, write checkpoints, or notify peers.
- **OS-level resource reclamation:** the kernel reclaims address spaces, thread states, handle-table entries, socket descriptors, memory mappings, and process-owned resources according to OS semantics.

An application cleanup operation can ask the OS to perform work. For instance, the application calls close on a file descriptor; the kernel closes the descriptor and drops a reference to the open file description. Yet calling close does not mean the application guaranteed durable storage.

## 3. Process exit is not a business transaction

The OS views a process as an execution entity. It knows which memory, threads, handles, and permissions a process has; it does not know the semantics of business operations the process was running.

For example, when a process stops mid-way through a money transfer:

- The kernel can reclaim the process's threads and sockets.
- The database may roll back uncommitted transactions per its semantics.
- If the database already committed yet the response never came back, the client's view of the outcome is uncertain.
- A published message without received confirmation may still exist on the broker.
- An external service may have executed side effects before the client stopped.

Process exit shows only that the process terminated. It does not indicate whether all external side effects committed, rolled back, or were compensated.

## 4. Classifying resources by ownership

| Category | Examples | Primary cleanup owner |
| --- | --- | --- |
| Process-local memory | Heap, stack, private address mappings | Reclaimed by OS on process exit; runtime may clean earlier |
| Kernel handles | File descriptors, socket handles, event handles | Actively closed by application; closed by OS when process/handle owner ends per contract |
| Application buffers | Unflushed buffers, serialization state | Application/runtime |
| Persistent data | Files, database rows, checkpoints | Application and storage/database contracts |
| Remote state | Sessions, leases, subscriptions, transactions | Application sends release/close; peers enforce separate timeouts/recovery |
| Child execution | Child processes, jobs, external workers | Supervisor/process manager and application |
| Shared/named resources | Shared memory, named semaphores, temp files | Owner must unlink/remove per semantics; OS may reclaim only mappings/handles |

A single resource can span multiple layers. For instance, a database connection comprises a kernel-managed socket, a runtime-managed wrapper, and a database-server-managed session.

## 5. What the OS typically reclaims on process exit

Depending on OS and resource type, upon process termination the kernel typically:

- Tears down execution contexts and reclaims process kernel threads.
- Reclaims private address spaces and mappings attached to the process.
- Closes file descriptors/handles in the process handle table.
- Decrements references to kernel objects held by the process.
- Releases certain process-owned IPC/resource objects per platform semantics.
- Reclaims process accounting and quota usage.
- Records exit status and notifies the parent/supervisor.

This is a vital foundational safeguard. Still, objects that are shared, named, or have process-independent lifetimes can continue existing after the process's handles close.

## 6. Address space, heap, and stack

When a process terminates, the OS reclaims its virtual address space and page mappings. This avoids requiring applications to manually free every single object right before exit merely to avoid leaking RAM forever.

Yet three concepts must be kept separate:

1. **Memory reclamation:** the OS reclaims memory the process no longer owns.
2. **Application cleanup:** the application frees objects or native resources early to support normal lifecycle operation.
3. **Secure erasure:** wiping sensitive data from memory copies per security requirements.

OS address-space reclamation does not guarantee secrets were securely wiped from all copies, swap, dumps, logs, or other memory regions. When zeroization is needed, use appropriate mechanisms and understand compiler, allocator, and OS limits.

## 7. Managed heap and garbage collection

GC reclaims unreachable objects under the runtime's memory model. This is runtime-layer cleanup, typically happening while the process continues running.

When the process exits, the OS reclaims the process's address space even if GC has not finished or objects remain reachable. Therefore, running a full GC solely to return all process memory to the OS before exit is unnecessary.

However, GC does not replace cleanup of resources carrying side effects or needing deterministic lifetimes:

- Files and sockets.
- Database connections.
- Native memory and GPU resources.
- Transactions and remote leases.
- Subscriptions and timers.
- Child processes.

While a program keeps running cleanly before shutdown, these resources must close per contract rather than waiting for process exit.

## 8. File descriptors and OS handles

On Unix-like OSes, processes have file descriptor tables. When a process exits, the kernel closes remaining descriptors. On Windows, handles in the process handle table close on termination.

This stops process-local handles from lingering forever. Still, understand:

- Descriptors can represent sockets, pipes, files, or other object types.
- Handles can be duplicated or shared with other processes.
- Underlying kernel objects can stay alive while other processes still hold references.
- Closing a handle does not necessarily delete named objects.
- Closing a handle is not synonymous with finishing application protocols.

Thus, OS cleanup drops references belonging to the process; the underlying object's lifetime can outlast the process.

## 9. File close vs. file durability

Applications commonly use buffered writers or runtime streams. Data may still sit in application buffers when a process ends abnormally.

When an application calls flush/close properly per API:

- Application buffers push down to lower layers per contract.
- The runtime may finalize encoding, compression, or framing.
- The OS receives written data via system calls.
- The kernel may keep data in the page cache before writing to hardware.

Consequently, a successful close does not always ensure data sits durably on storage media. Durability requirements may demand `fsync`/`fdatasync` or equivalent APIs while accounting for filesystems, storage controllers, and hardware.

## 10. OS closing file descriptors does not delete files

On process exit, the kernel closes descriptors while named files on the filesystem usually persist.

The application must decide for itself:

- Is the file long-lived data or temporary?
- Should it be atomically renamed after writing finishes?
- Should temporary files be deleted on failure?
- Should the file and directory be fsynced to guarantee metadata?
- Is the file shared with other processes?

The OS cannot deduce which files are temporary and which are essential data. Cleaning up named files, checkpoints, or artifacts belongs to application policy and filesystem APIs.

## 11. Temporary files and unlinked files

Temporary files may be created with filesystem names or via anonymous/unlinked file mechanisms depending on platform.

- Named temporary files usually remain after process exit if the application did not delete them.
- Unlinked files may still be accessed through open descriptors under certain filesystem semantics; space is reclaimed only when the final reference closes.
- Temp directories may be swept by applications, OS services, or administrative jobs, yet never assume every temp file vanishes instantaneously on process exit.

Applications should manage temp files with owners, dedicated prefixes/paths, TTLs, and post-crash recovery rules.

## 12. Buffered output, logs, and unflushed data

Applications may buffer logs in memory, batch events, or queue logs. If a process is killed before flushing:

- Logs remaining in application buffers can be lost.
- Enqueued events not yet sent by exporters can be lost if the queue is memory-only.
- The OS can write only bytes already delivered to the kernel; it does not know how to finish logger batches or protocols.

Loggers can implement flush-on-shutdown with bounded flush timeouts. Yet if the deadline expires or the process is force-killed, delivery of every final log to the backend cannot be guaranteed.

## 13. Socket handles and TCP connections

On process exit, the OS closes socket descriptors/handles owned by the process. The kernel handles transport state per TCP/socket semantics—potentially sending FIN, reset, or performing close behavior depending on state, configuration, and timing.

This differs from application-level sessions:

- HTTP keep-alive state.
- WebSocket close handshakes.
- Database sessions.
- RPC streams.
- Subscriptions or application heartbeats.

The OS understands socket state; it does not know which close frames, unsubscribes, or workflow completion notices the application needs to send.

## 14. Remote peers may still hold state

Closing a client-side socket does not mean the remote application immediately drops the session or learns the last operation finished.

Remote peers may:

- Receive FIN or reset and close transport.
- Detect disconnection only after a timeout.
- Keep sessions alive until idle timeout.
- Keep executing requests if the server never received cancellation.
- Have already committed side effects before connection loss.

If the protocol supports graceful close, send the appropriate closing message before closing transport. Otherwise, rely on timeouts, lease expiry, or reconciliation.

## 15. Database connections and server-side sessions

A database connection typically has at least three layers:

1. Application/runtime wrapper or pool entry.
2. OS-managed socket and transport state.
3. Database-server-managed session/connection state.

Process exit normally closes client sockets, yet the database server may need time to notice disconnection and clean up sessions. A proxy or pooler may hold a different connection than what the application sees.

Applications should close pools during normal shutdown, stop granting new leases, and wait for active transactions/requests using connections to finish. OS socket closure on process death serves as a fallback when cleanup does not run.

## 16. Transactions: the OS does not know commit or rollback

Transactions are business state managed by databases or transaction coordinators. The kernel has no idea which phase a transaction is in.

During graceful shutdown, applications should:

- Stop starting new transactions.
- Wait for finishable transactions within budget.
- Commit when operations finished and contracts call for commit.
- Roll back open transactions when safely determinable.
- Record unknown transaction outcomes for reconciliation.

If a process is killed, the database may roll back uncommitted transactions upon noticing connection loss. Yet if commit executed before the acknowledgement returned, the client cannot determine the outcome from socket closure alone.

## 17. Unknown outcomes and idempotency

A critical scenario:

1. The application sends a commit command or side-effecting request.
2. The server executes it successfully.
3. The response is lost or the process dies before receiving it.
4. The client does not know whether the operation succeeded.

This is an unknown outcome. OS socket cleanup cannot resolve business-level ambiguity.

Mitigations:

- Use transaction IDs or operation IDs.
- Use idempotency keys/deduplication.
- Query status after restarting.
- Reconcile with external systems.
- Design retries per semantics rather than resending blindly.

## 18. Message brokers and acknowledgements

Message brokers maintain message state broker-side. Consumer processes may hold delivery/leases while processing.

When a consumer exits:

- The broker may detect connection loss.
- Unacked messages may be redelivered after visibility timeouts or lease expirations.
- Acked messages generally are not resent per broker semantics.
- Side effects may already have occurred before ack was sent.

The OS closes only sockets or IPC handles. It never sends application-level nacks, acks, or requeues. Consumers must stop polling, finish current messages, ack once side effects meet durability contracts, or let brokers redeliver.

## 19. Child processes do not necessarily stop with the parent

Parent exit carries no universal rule that all children terminate immediately. On many systems, children get reparented to init/service managers or keep running.

If an application spawns child processes, define:

- Who owns the child lifecycle?
- Are children permitted to live independently?
- Who waits/reaps exit status?
- Is there a process group/job object to terminate together?
- How will supervisors handle orphan processes?

The OS manages process trees and parent relationships per platform semantics, yet applications/supervisors must define child lifecycle policies.

## 20. Process groups, job objects, and supervisors

Some platforms offer mechanisms to group processes for collective management:

- Process groups/sessions on Unix-like OSes.
- Job Objects on Windows.
- Cgroups or container workload grouping on Linux.
- Service managers or container orchestrators.

These mechanisms can enforce resource caps, signal delivery, group termination, or status collection. Still, whether children stop alongside parents depends on configuration and APIs used.

If children must terminate with the workload, explicitly configure groups/jobs/supervisors rather than assuming parent exit stops children automatically.

## 21. Shared memory and mappings

On process exit, the OS typically unmaps shared memory from the process address space and reclaims private mappings. Yet the underlying shared memory object can keep living if other processes remain attached or named/object references persist.

Examples on Unix-like OSes:

- POSIX shared memory objects can persist by name until unlinked.
- System V shared memory segments can persist until marked for deletion and all attachments detach per semantics.
- File-backed mappings remain tied to the underlying file.

The OS reclaims per-process mappings; applications/owners must unlink or remove named objects once no consumers remain.

## 22. Named semaphores, events, and IPC objects

Some synchronization/IPC objects carry names or lifetimes independent of processes holding handles:

- Named semaphores.
- Named shared memory.
- Named pipes.
- Events or synchronization objects.
- Message queues.

Closing a handle may only decrement a reference. Named objects can stay alive for other processes to reopen. Deletion rules depend on OS/API.

Applications must identify creators/owners, permissions, unlink/remove rules, and post-crash cleanup for leftovers. Never delete an object purely by matching name if another live instance might be using it.

## 23. Locks and file locks

Locks come in several forms:

- In-process mutexes or semaphores.
- Kernel synchronization objects.
- Advisory file locks.
- Mandatory locks per platform/configuration.
- Distributed locks managed by external services.

When a process terminates, the OS normally releases certain locks bound to the process or open handles per specific semantics. Yet you cannot generalize that all locks auto-release identically.

Distributed locks or leases on external services can stay active until the client sends release or the lease expires. Use owner tokens, fencing tokens, or expiry so stale clients cannot continue operating after ownership changed.

## 24. Timers and event registrations

Runtime timers may be mere event-loop entries or wrap OS timer handles. Event registrations can hold callback references or kernel resources.

On process exit, the OS reclaims process-owned kernel objects. During normal lifetime, however, applications must cancel timers, unsubscribe events, and remove I/O registrations to:

- Prevent callbacks running after owners are destroyed.
- Avoid retaining object graphs or buffers longer than needed.
- Prevent handle/registration counts from climbing.
- Avoid leaving components waiting for events no longer emitted.

The OS does not know which callbacks lost business relevance.

## 25. Device handles and active device work

Processes can hold handles to GPUs, cameras, audio devices, accelerators, or specialized hardware. When handles close or processes exit, drivers/OSes may reclaim contexts and mappings per driver contracts.

Yet already-submitted commands may:

- Complete asynchronously after the caller submitted them.
- Be canceled or reset depending on driver capability.
- Leave unsynchronized outputs on the host.
- Require fences/events to confirm completion.

Await completions/fences or invoke device cleanup APIs when results must be preserved. Never free buffers the device might still read or write.

## 26. Native libraries and callback registrations

Native libraries can spawn threads, register callbacks, open handles, or allocate memory outside the runtime heap.

If an application merely drops references to a wrapper:

- Native allocations may remain unfreed.
- Callbacks may remain registered.
- Native threads may keep executing.
- Handles may remain held inside the library.

Process exit helps the OS reclaim process-owned resources, yet while the process runs, call the proper unregister/close/free APIs. If a library spawns threads or external processes, understand the library's shutdown contract.

## 27. Runtime finalizers do not replace application cleanup

Finalizers or destructors can run when the runtime reclaims objects, yet timing is usually nondeterministic and may be skipped before forced termination.

Never rely on finalizers to:

- Commit transactions.
- Ack messages.
- Send mandatory protocol closes.
- Return distributed leases.
- Flush durability-sensitive data.
- Stop child processes.

These actions must be invoked explicitly in the application lifecycle. Finalizers may serve as a safety net for certain resource wrappers, never as the primary cleanup plan.

## 28. Crash, force kill, and graceful exit

Three termination paths carry distinct characteristics:

| Exit path | Application cleanup | OS reclamation |
| --- | --- | --- |
| Graceful exit | Chance to run shutdown hooks, flush, close, and handle transactions | Reclaims process-owned resources after exit |
| Crash/abnormal termination | May not run or only run partially | OS typically reclaims process-owned resources |
| Force kill | Do not expect cleanup code to run | OS reclaims after process is terminated |

Never treat crash handlers or shutdown hooks as absolute guarantees. Processes can die from kernel faults, power loss, force kills, or host failures that leave cleanup code zero chance to run.

## 29. OS cleanup is not synonymous with durable writes

The kernel can accept written data into the page cache. On process exit, descriptors close, yet storage durability depends on:

- Filesystem semantics.
- Writeback behavior.
- Flushes/barriers.
- Storage controller caches.
- Devices and power-loss protection.
- Durability APIs invoked by the application.

If data must survive crashes/power loss, use proper durability protocols—such as `fsync` or equivalent APIs—and check errors. Relying solely on the OS closing file descriptors is insufficient.

## 30. OS cleanup does not erase remote side effects

A process may have:

- Sent emails.
- Written database records.
- Created cloud resources.
- Published messages.
- Established remote sessions.
- Registered webhooks/subscriptions.
- Held leases or distributed locks.

When the process dies, the OS reclaims only local resources it manages. Remote side effects need separate release/delete/compensate APIs, timeouts, or reconciliation.

Some remote states carry TTLs so they auto-expire; TTL is a mechanism of the external service, not OS cleanup.

## 31. Cleanup by ownership and lifetime

Every resource needs a clear owner:

- Which component creates it?
- Who may use it?
- Who is responsible for closing/releasing it?
- Can the resource be shared or transferred?
- If the owner crashes, who recovers it?
- Are there TTLs, lease expiries, or orphan cleanups?

Clear ownership prevents two bugs:

- **Leaks:** nobody takes responsibility for releasing.
- **Premature cleanup:** one consumer closes a resource while another still uses it.

OS reclamation on process exit is a safety net for process-owned resources, not a substitute for ownership contracts while the process lives.

## 32. Application cleanup ordering

Cleanup order should follow the dependency graph:

1. Stop accepting new work.
2. Stop producers/schedulers from generating extra work.
3. Drain or persist running work.
4. Complete/cancel I/O, transactions, and message handling.
5. Close application streams/wrappers.
6. Close connection pools, broker clients, and remote sessions.
7. Unregister callbacks, timers, and events.
8. Stop native workers/threads and child processes.
9. Flush required logs/telemetry.
10. Exit the process so the OS reclaims remaining resources.

Actual order depends on dependencies. Do not close database pools while requests still need them; do not free buffers while I/O still references them.

## 33. Cleanup must tolerate repeated invocation

Shutdown can trigger multiple times, or cleanup can run after partial failures. Cleanup APIs must have clear semantics under repeated calls:

- Is closing an already-closed resource safe?
- What does releasing an expired lease return?
- Is double-unsubscribing accepted?
- What state does rollback after commit return?
- Can cleanup run concurrently with completion callbacks?

Idempotent cleanup reduces risks of double closes and races. Yet never assume every API is idempotent; check contracts and guard state transitions.

## 34. Post-crash recovery

Because application cleanup may not run, systems need recovery:

- Scan and remove orphan temp files per owner/age rules.
- Reconcile transactions with unknown outcomes.
- Requeue unacked messages.
- Resume jobs from checkpoints.
- Wait for lease expiry or reclaim with owner tokens.
- Detect orphan child processes via supervisors.
- Clean named IPC objects lacking live owners.
- Inspect remote resource states before recreating them.

Recovery must be safe across multiple runs and avoid deleting resources still actively used by other instances.

## 35. Orphan resources and out-of-process garbage collection

Some resources can outlive dead owner processes:

- Named temp files.
- Named shared memory objects.
- Named semaphores.
- Remote sessions or leases.
- Reparented child processes.
- Cloud resources or subscriptions.
- Database sessions before the server detects disconnect.

A janitor/reaper/background controller may be needed to locate and clean orphan resources. Such mechanisms need ownership metadata, TTLs, heartbeats, or generation IDs to avoid deleting live resources.

## 36. Security during cleanup

Cleanup can also introduce security risks:

- Temp files containing secrets left behind.
- Core dumps containing credentials or user data.
- Shared memory holding sensitive data.
- Final logs printing payloads or tokens.
- Overly permissive sockets/IPC endpoints remaining open.
- Unreleased remote leases extending access windows.

Apply safeguards:

- Minimal file permissions and dedicated directories.
- Delete or zeroize sensitive data per requirements and platform capabilities.
- Restrict core dumps and dump access.
- Redact secrets in logs.
- Keep TTLs/leases appropriately short.
- Inspect orphan resources after crashes.

OS memory reclamation does not equal secure erasure; deleting files does not necessarily guarantee all copies on storage were overwritten.

## 37. Observing cleanup results

A system should record:

- Cleanup phase start/end.
- Resource counts before and after shutdown.
- Close/flush/commit/rollback outcomes.
- Whether child processes still exist.
- Message ack/requeue status.
- Remote session/lease release results.
- Unknown outcomes needing reconciliation.
- Leftover temp/named resources.
- OS exit code and termination reason.

Never log just "shutdown complete" if operations with unknown outcomes remain. Classify clean exits, exits with pending recovery, and forced terminations.

## 38. Comprehensive example: service processing files and writing to a database

A service receives a file, saves a temp file, processes contents, and writes metadata to a database.

| Resource/side effect | Application cleanup | OS cleanup on process exit |
| --- | --- | --- |
| Managed objects | Drop references/close required lifecycles | Reclaims process address space |
| File streams | Flush/close per contract | Closes leftover descriptors/handles |
| Named temp files | Delete or keep per recovery policy | Usually not auto-deleted on process exit alone |
| Database transactions | Commit/roll back/reconcile | Closes local sockets; DB handles sessions/transactions per semantics |
| Database pools | Stop acquires, drain, and close | Reclaims leftover socket handles |
| Message deliveries | Ack/nack/requeue per durability | Closes connections; broker handles leases/redelivery |
| Child converter processes | Wait/terminate/reap per policy | Children do not automatically stop with parent by default |
| Log buffers | Flush within budget | Reclaims memory; unsent bytes can be lost |

If the process is force-killed between database commit and response, temporary files may stay behind, transaction outcomes may be ambiguous, and messages may be redelivered. Recovery requires operation IDs, idempotency, checkpoints, and controlled temp-file cleanup.

## 39. Cleanup design and verification workflow

1. **Inventory resources:** memory, handles, files, sockets, processes, locks, IPC, devices, and remote state.
2. **Identify owners:** application, runtime, OS, drivers, or external services?
3. **Define lifetimes:** when created, invalidated, and due for release?
4. **Classify persistence:** process-local, kernel objects, named objects, durable data, or remote state?
5. **Define cleanup APIs:** close, flush, commit, roll back, ack, release, unlink, or terminate.
6. **Set ordering:** by dependency graph and ownership.
7. **Set deadlines:** never let cleanup block indefinitely.
8. **Design crash recovery:** handle orphan resources and unknown outcomes.
9. **Test every exit path:** normal exit, exceptions, cancellation, crashes, and force kills.
10. **Verify results:** confirm local resources are reclaimed and external side effects reconcile.

## 40. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "The OS reclaims everything on process exit." | The OS reclaims process-owned resources; files, remote state, named objects, and side effects can persist. |
| "Running GC or exiting the process is enough cleanup." | Transactions, messages, leases, protocol closes, and durable writes require application semantics. |
| "Closing a file descriptor means data is durable." | Close does not necessarily flush data to stable storage; durability needs dedicated APIs. |
| "OS closing a socket means the server dropped the session." | Remote peers may require timeouts or application close protocols. |
| "Parent exit always stops child processes." | Children can continue or be reparented; supervisor/process-group policies are needed. |
| "Shared memory vanishes when one process exits." | That process's mapping detaches, yet named/shared objects may retain other owners or need unlinking. |
| "All locks auto-release the same way." | Semantics depend on lock type, OS, and remote lock services. |
| "A transaction without a response definitely rolled back." | Commit may have succeeded; unknown outcomes need reconciliation. |
| "Unacked messages are lost when consumers die." | Brokers typically offer redelivery/lease semantics, yet check configuration and durability contracts. |
| "Temp files vanish automatically when a process closes." | Named files usually linger unless deleted by the app or a janitor. |
| "Finalizers are reliable cleanup mechanisms." | Finalizers can run late or be skipped prior to forced termination. |
| "Deleting a file means data was securely erased." | Filesystems/storage may keep copies, journals, snapshots, or unoverwritten blocks. |

## 41. Self-check

**Question 1.** Which process-owned resources does the OS normally reclaim on process exit?

**Question 2.** Why can the OS not automatically commit or roll back all application transactions?

**Question 3.** How does closing a file descriptor differ from ensuring file durability?

**Question 4.** Why can remote sessions persist after a client process dies?

**Question 5.** Why does parent process exit not guarantee child processes have stopped?

**Question 6.** How do shared memory mappings differ from named shared memory objects?

**Question 7.** When a consumer dies before acking a message, how can the broker handle it?

**Question 8.** Why do transaction commits with unknown outcomes require idempotency or reconciliation?

**Question 9.** Which resource types require explicit application cleanup despite OS reclamation mechanisms?

**Question 10.** What should a system check after a crash to clean up orphan resources safely?

### Suggested answers

1. The OS typically reclaims address spaces, kernel threads, handles/descriptors, and process-owned resources per platform semantics.
2. The kernel lacks knowledge of business semantics or transaction state; databases/coordinators manage commit/rollback.
3. Close frees descriptors and pushes already-sent data down to the kernel per contract; durability may require `fsync` or equivalent APIs.
4. Servers may not yet detect disconnection, keep sessions until idle timeout, or have executed side effects before disconnect.
5. Children can continue running or be reparented; process groups/jobs/supervisors are needed to manage them.
6. Mappings are regions attached to a process address space; named shared objects have independent lifetimes and can survive after the last mapping detaches until unlinked/removed.
7. Brokers can redeliver after visibility timeouts/lease expirations; consumers need idempotency to handle duplicates.
8. Servers may commit before responses are lost; blind retries risk duplicate side effects.
9. Files/temp files, transactions, message acks, remote sessions/leases, subscriptions, child processes, device operations, native resources, and log flushes.
10. Inspect owner metadata, age/TTL, generation/heartbeats, process liveness, remote state, and dependencies before deletion; recovery must be idempotent.

## 42. Key takeaways

When analyzing cleanup, ask:

1. **Who manages the resource?** Application, runtime, kernel, driver, or external service?
2. **What does process exit reclaim?** Which address spaces, threads, descriptors, and handles are process-exclusive?
3. **What can outlive exit?** Named files, shared objects, child processes, remote sessions, transaction outcomes, or messages?
4. **Which business obligations remain unfinished?** Flushes, commits/rollbacks, acks/requeues, unsubscribes, lease releases, or protocol closes?
5. **Does data require durability or secure erasure?** Do close/unmap/reclaim satisfy those demands?
6. **Who owns it and what is the cleanup order?** Are any consumers still using the resource?
7. **If cleanup does not run, how does recovery work?** Are TTLs, janitors, checkpoints, idempotency, and reconciliation in place?
8. **Have crash paths been tested?** Are force kills, host loss, unknown outcomes, and orphan resources handled?

Operating systems typically reclaim memory mappings, threads, descriptors, and handles owned by a process upon termination. Yet the OS does not understand temporary files, transactions, messages, remote sessions, leases, subscriptions, or child workloads; these states can persist or carry ambiguous outcomes. Application cleanup must finish protocols and side effects per contract, while OS reclamation acts as local resource recovery and a safety net. Sound design demands clear ownership, ordered cleanup, deadlines, idempotency, and post-crash recovery.

For **the runtime of programs and software in general**, distinguishing application cleanup from OS resource reclamation prevents data loss, orphan resources, duplicate side effects, and false assumptions about what gets released when a process exits.
