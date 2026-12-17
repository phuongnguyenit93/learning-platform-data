# Flushing Data, Completing Writes, and Guarantee Limits at Termination

When a program stops, calling a write function or receiving a successful return from an API does not necessarily mean the data has been stored durably. Data may still sit in an application buffer, a library buffer, the operating system page cache, a device queue, or a remote service's memory cache. If the process is terminated abruptly, the machine loses power, or a dependency encounters an error before these layers finish, part of the data may be lost or only partially written.

Therefore, shutdown requires a clear procedure to stop accepting new work, complete or cancel running work, flush buffers, commit transactions, close resources, and verify what guarantees were actually achieved. These operations have different meanings: **flush** usually pushes data out of a buffer; **close** ends usage of a resource; **commit** completes a transaction under the system's contract; **sync** asks the storage layer to synchronize data according to platform semantics; and **acknowledgement** confirms another component has received or processed data at a defined level.

There is no single universal flush call that guarantees all program data sits safely on storage media or has been processed by remote systems. The guarantee level depends on the API, filesystem, device, database, message broker, network protocol, replication configuration, and failure model. A sound design must specify which data must be preserved, which data may be lost, which point marks completion, and how to recover when shutdown does not finish cleanly.

This lesson belongs to the **Shutdown and Cleanup** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, not tied to a single programming language. The focus is on flushing data, completing writes, and understanding the limits of guarantees when a program terminates.

## Learning objectives

After this lesson, learners can:

1. Explain why data written via an API may still not be durable.
2. Distinguish application buffers, library buffers, kernel page cache, and device caches.
3. Distinguish write, flush, close, sync, commit, and acknowledgement.
4. Explain durability, atomicity, ordering, and consistency properties.
5. Design shutdown around quiesce, drain, flush, close, and release phases.
6. Handle partial writes, delayed errors, timeouts, and cancellation.
7. Describe how to complete file updates, database transactions, logs, and message queues.
8. Understand the difference between graceful shutdown, forced termination, and crash.
9. Set deadlines and resource-closing order according to dependencies.
10. Design retries, checkpoints, and idempotent cleanup for safe recovery.
11. Clearly state the limits of flush and sync under power loss or device failure.
12. Test data preservation across shutdown, crash, and restart.

## 1. Why a successful write does not mean data is safe

A program usually does not write individual bytes directly to storage hardware at the moment an API is called. Data can pass through several intermediate layers to reduce I/O operations and improve performance.

### 1.1. Common buffer layers

A general write path may consist of:

```mermaid
flowchart TD
    A["Application data"] --> B["Application / object buffer"]
    B --> C["Library / runtime buffer"]
    C --> D["Kernel page cache / socket buffer"]
    D --> E["Filesystem / network stack"]
    E --> F["Device controller / remote service"]
    F --> G["Persistent media or committed remote state"]
```

These layers may be merged, skipped, or ordered differently depending on the API and platform. For instance, a buffered writer API has its own buffer; another API writes directly to the kernel yet still passes through the page cache; a database has its own write-ahead log.

### 1.2. Application buffer

An application may batch data in memory before calling an underlying API:
- Grouping multiple records into a batch.
- Buffering logs to reduce syscalls.
- Accumulating output before serialization.
- Holding data in a worker queue.
- Buffering part of a file being constructed.

If the process crashes before the buffer is pushed out, data living only in process RAM can be completely lost.

### 1.3. Library or runtime buffer

I/O libraries may hold their own buffers for optimization:
- Buffered file writers.
- Text encoders.
- Compression streams.
- Archive writers.
- Logging frameworks.
- Database client batches.
- Network client write queues.

Calling write on a wrapper may only copy data into the wrapper's buffer. Know which API flushes that buffer and where flush errors are returned.

### 1.4. Kernel buffer and page cache

After a library passes data to the kernel, the kernel may hold data in the page cache or a socket buffer. A successful write operation typically indicates the kernel accepted the data under the API contract; it does not automatically prove the storage device finished writing.

For files, the kernel may write dirty pages down to the filesystem/device later. For networking, the kernel may queue data in the send buffer for later transmission.

### 1.5. Device cache and remote buffer

Storage devices can have their own caches. Some devices may report completion before data reaches non-volatile media, depending on cache policy and power-protection capabilities.

Remote services may also accept data into an in-memory queue before committing or replicating. A successful response must be interpreted according to that service's contract.

### 1.6. Map of questions to ask

At each layer, ask:
- Where is the data currently held?
- What has the API confirmed?
- Which buffers still need flushing?
- At which step can errors surface lazily?
- What happens if the process crashes?
- What happens if the kernel, host, or device loses power?
- Which component can confirm the data reached the required durability level?

## 2. Distinguishing write, flush, close, sync, commit, and acknowledgement

These terms are often used interchangeably in casual conversation, yet their semantics can differ drastically.

### 2.1. Write

Write asks a layer to accept data. Depending on the API, a successful result can mean:
- Data was copied into an application/library buffer.
- Data was accepted by the kernel.
- Part of the data was written.
- The entire payload was accepted per the API contract.

Never assume every write writes the full buffer. Some APIs may return fewer bytes processed than requested; the caller must continue writing the remainder or handle errors.

### 2.2. Flush

Flush typically asks a specific buffer to push data down to the next layer. It has no single uniform semantics across all APIs.

For example:
- Flushing a text writer may push bytes from the library buffer to the kernel.
- Flushing a compression stream may finish a block without ending the archive.
- Flushing a logging framework may push events to an exporter or file writer.
- Flushing a network client may move bytes into the socket send buffer.

Flushing one layer does not necessarily flush layers beneath it. A successful library flush may still leave data in the kernel page cache or a device queue.

### 2.3. Close

Close ends usage of a resource or handle. Close may:
- Flush final buffers.
- Write file format footers/indexes.
- Complete a protocol handshake.
- Release descriptors/handles.
- Report delayed write errors.

However, close is not by default equivalent to durable sync. Read the API contract and inspect close errors, because some errors only surface when the final data is pushed out.

### 2.4. Sync or durable sync

Sync asks the system to synchronize data or metadata to a storage level defined by the platform. APIs may differ on:
- File contents.
- Metadata such as size, permissions, or timestamps.
- Directory entries.
- Device cache flushes.
- Ordering between operations.
- Scope of a single file vs. an entire filesystem.

Do not assume a function with "sync" in its name protects all layers against every form of power loss. Semantics depend on the OS, filesystem, mount options, device, and hardware contract.

### 2.5. Commit

Commit completes a transaction under the contract of a transaction manager or service:
- Database transaction commit.
- Message broker transaction commit.
- Configuration generation activation.
- Batch import commit.

Commit can guarantee atomicity and durability within configured bounds. For example, a database may confirm commit after writing its WAL per durability policy, yet asynchronous commit settings or replication modes can alter the guarantee level.

### 2.6. Acknowledgement

Acknowledgement (ack) is confirmation from another component:
- The server received the request.
- The broker received the message.
- The consumer processed the message.
- A replica received a log entry.
- The client received the response.

An ack only means what the protocol defines. An ack of "received in memory" differs from "committed to durable storage", and differs from "confirmed by replicas".

### 2.7. Comparison table

| Operation | Typical meaning | Not automatically guaranteed |
| --- | --- | --- |
| Write | Send data to the next receiving layer. | All bytes were written durably. |
| Flush | Push one layer's buffer down to the layer below. | Lower layers synced to media. |
| Close | End the resource; may flush and report delayed errors. | Durable storage or remote processing. |
| Sync | Request synchronization per OS/storage API semantics. | Zero data loss across all hardware or firmware faults. |
| Commit | Complete a transaction under the system's contract. | Replication or backup unless included in the contract. |
| Ack | Another component confirms a specific state. | Any stronger state than the ack defines. |

## 3. Durability, atomicity, ordering, and consistency

To describe write outcomes, separate properties that are often conflated.

### 3.1. Durability

**Durability** is the ability to retain a confirmed change across a stated failure class. A failure model may cover process crashes, OS crashes, power loss, device failures, or node loss.

A system may preserve data across a process crash yet lose it on power loss. A database may guarantee commit on the local node without guaranteeing a replica in another region has received it.

Therefore, "is it durable?" must be paired with: durable against which failure class and within what scope?

### 3.2. Atomicity

**Atomicity** means an operation/transaction is observed as completing entirely or not at all per contract. It is not synonymous with data being durable.

For example, an atomic rename ensures readers see either the old file or the new file rather than a half-written file, yet if file contents and directory metadata were not synced, outcomes after power loss still depend on filesystem semantics.

### 3.3. Ordering

**Ordering** is the order in which changes are persisted or observed. A program may need to ensure:
1. Write file contents.
2. Sync the file.
3. Rename the file.
4. Sync the directory.
5. Publish a pointer to the new generation.

Executing the steps without ordering guarantees can leave metadata pointing to unpersisted contents after a crash.

### 3.4. Consistency

**Consistency** means data satisfies application invariants or rules before and after a transaction. A write can be durable while still recording an invalid logical state. Conversely, data can be valid in RAM while not yet durable.

Validation, transaction boundaries, schemas, and recovery logic protect consistency.

### 3.5. These properties do not substitute for one another

| Property | Question |
| --- | --- |
| Atomicity | Can a partial operation be observed? |
| Durability | After the considered failure, does the confirmed change still exist? |
| Ordering | Are changes observed in the required order? |
| Consistency | Do data invariants still hold? |
| Acknowledgement | Who confirmed, and up to what level? |

A design can achieve atomicity without durability, durability without consistency, or receive an ack at a layer that is not the final layer.

## 4. Graceful shutdown and forced termination

Shutdown is a controlled state transition process, not merely returning from the main function.

### 4.1. Graceful shutdown

Graceful shutdown gives the runtime an opportunity to:
- Stop accepting new requests/jobs.
- Report readiness false or drain from load balancers.
- Wait for running operations to finish within limits.
- Drain queues or handle received messages.
- Flush logs and output.
- Commit transactions or checkpoints.
- Close network/file/database handles.
- Release resources and exit the process.

This procedure requires a deadline because dependencies can hang or work may never complete.

### 4.2. Forced termination

Forced termination occurs when the process ends without running cleanup handlers—for example, forced kill, crash, fatal runtime error, or host shutdown exhausting its deadline.

In that case:
- Buffers in process memory can be lost.
- Shutdown hooks may not run.
- Uncommitted transactions may roll back or remain in an unknown state to the client.
- Files may be left partially written.
- Messages may be redelivered.
- Temporary resources may remain behind.

Designs must rely on post-restart recovery, not exclusively on cleanup handlers.

### 4.3. Shutdown hooks are best effort

Signal handlers, finalizers, destructors, or shutdown hooks can be useful to initiate cleanup. However:
- Not every failure runs hooks.
- Hooks can be cut off by deadlines.
- Some operations are unsafe inside signal handlers.
- Hooks can deadlock if acquiring locks already held.
- A failing hook can block later steps if failures are not isolated.

Use hooks to trigger a controlled shutdown procedure; never treat hooks as a guarantee that data will be saved.

### 4.4. Failure model

| Failure | Can cleanup run? | Main risk |
| --- | --- | --- |
| Controlled shutdown request | Usually yes | Deadline expiration or hanging dependencies. |
| Process force-killed | Possibly not | Buffers and in-RAM state lost. |
| Process crash | Unreliable | Partial writes, uncommitted transactions. |
| OS crash | No | Kernel cache may not be synced. |
| Power loss | No | Device/controller cache may be lost. |
| Storage/network failure | May be detected late | Partial completion or unknown outcomes. |

## 5. Phases of a shutdown procedure

A clear shutdown procedure should have defined phases and state transition conditions.

### 5.1. Phase 1: Quiesce

Quiesce prevents new work from starting:
- Shut down listeners or stop accepting new connections.
- Mark the instance no longer ready.
- Drain traffic from load balancers.
- Stop taking new messages/jobs.
- Reject or redirect new requests.
- Stop schedulers from creating periodic tasks.

Quiesce must be announced before draining so no new producers keep growing queues.

### 5.2. Phase 2: Drain

Drain completes or handles already-accepted operations:
- Wait for in-flight requests.
- Wait for workers to finish tasks.
- Process or requeue messages.
- Wait for transactions to finish.
- Wait for callbacks or async operations.
- Close admission to internal queues.

Draining needs a time bound and policies for unfinished work: finish, cancel, persist checkpoint, or return to queue.

### 5.3. Phase 3: Flush and commit

Once producers have stopped and final data has been produced:
- Flush application/library buffers.
- Commit still-valid transactions.
- Write checkpoints or state markers.
- Flush logging pipelines.
- Finish protocol messages.
- Sync files or metadata if durability is required.

Flushing too early while producers are still writing can miss data arriving after the flush.

### 5.4. Phase 4: Close

Close resources in dependency order:
- Close consumers before producers, or vice versa according to architecture.
- Flush before closing writers.
- Close cursors/transactions, then connections.
- Stop workers, then free queues.
- Close sockets after protocol shutdown finishes.
- Unload modules once callbacks/frames are no longer active.

Close can uncover delayed write errors; inspect the result.

### 5.5. Phase 5: Release and exit

Finally:
- Release handles and mappings.
- Safely clean up temporary files.
- Write final shutdown state.
- Report to the supervisor that the process ended.
- Ensure exit codes reflect critical errors per policy.

Never delete old recovery markers or checkpoints before new state has been committed.

### 5.6. Shutdown diagram

```mermaid
flowchart TD
    A["Shutdown requested"] --> B["Quiesce: stop new work"]
    B --> C["Drain in-flight work"]
    C --> D{"Enough deadline left?"}
    D -->|Yes| E["Flush buffers / commit / checkpoint"]
    D -->|No| F["Cancel or persist unfinished work"]
    F --> E
    E --> G["Close resources and check errors"]
    G --> H["Release state and exit"]
    H --> I["Supervisor observes exit"]
```

## 6. Deadlines, timeouts, and cancellation during shutdown

Shutdown cannot wait forever. Establish an overall deadline and time budgets for each phase.

### 6.1. Overall deadline

For example, a supervisor gives a process 30 seconds to shut down. The runtime can allocate:
- 5 seconds to quiesce and drain traffic.
- 15 seconds to drain operations.
- 7 seconds to flush/commit/close.
- 3 seconds reserve for exit/reporting.

This is only an example. Budgets should be based on actual latency, workload types, and deployment platform deadlines.

### 6.2. Nested deadlines

Every shutdown operation must receive the remaining deadline rather than creating a timeout longer than the overall deadline. If flushing a log sink can block for 60 seconds while the process has only 5 seconds left, the runtime needs a timeout policy or priority-based sink dropping.

### 6.3. Cancellation

When drain time expires:
- Cancel operations that can be safely canceled.
- Persist checkpoints if available.
- Requeue unfinished work.
- Mark incomplete status.
- Return errors or let callers retry per contract.

Do not cancel inside critical sections or transactions without knowing recovery semantics.

### 6.4. Prioritizing data

Data can be categorized:
- Critical: must commit or checkpoint before exit.
- Important: flush if budget remains.
- Best effort: may be lost when the deadline expires.
- Reconstructible: can be discarded and rebuilt.

Priorities must be decided before an incident. Never let cleanup arbitrarily choose which buffers to preserve.

### 6.5. When the deadline expires

If unable to finish, the runtime must exit under a clear policy:
- Report shutdown incomplete.
- Emit final metrics/logs if still possible.
- Never claim durability if sync/commit did not happen.
- Let recovery processes handle partial state.
- Avoid cleanup that destroys recoverable data.

## 7. Writing files safely and finalizing metadata

File updates clearly illustrate the difference between write, flush, sync, rename, and durability.

### 7.1. Writing temporary files

Instead of overwriting critical files directly:
1. Create a temporary file with a unique name on the same filesystem or an appropriate directory.
2. Write the full contents.
3. Check for partial writes and errors.
4. Flush library buffers.
5. Sync the file if durability is required.
6. Close the file and inspect errors.
7. Validate contents if possible.

Temporary files prevent readers from seeing partially written new contents.

### 7.2. Atomic rename

Once the temporary file is complete, rename/replace lets readers observe either the old file or the new file rather than a half-written state, provided the filesystem/API supplies atomic rename under those conditions.

Atomic visibility does not automatically guarantee persistence after power loss. Understand filesystem and directory metadata semantics.

### 7.3. Syncing directory metadata

When a rename creates or replaces a directory entry, some platforms/filesystems require syncing the directory to guarantee the filename change is persisted durably per contract. Syncing only file contents may be insufficient to ensure the new name exists after a crash/power loss.

### 7.4. General ordering

A common sequence for critical files:

```text
create temporary file
write all bytes, handling partial writes
flush application/library buffers
sync temporary file when required
close and check delayed errors
rename temporary file to final name
sync parent directory when required
publish the new generation
```

Exact ordering and APIs depend on the OS/filesystem. Some systems offer dedicated transaction or replace APIs with different semantics.

### 7.5. Atomicity and durability of rename

A rename can be atomic to observers yet not guaranteed durable across power loss if directory metadata was not synced. Conversely, syncing a file before renaming does not automatically persist the final name. Account for both file contents and directory entries.

### 7.6. Temp file cleanup

If the process crashes before renaming, temporary files may remain behind. Recovery can:
- Identify staging names/prefixes.
- Verify generation and checksums.
- Keep recoverable files.
- Delete incomplete files per policy.
- Never delete temporary files belonging to other active processes.

Use unique names, locks/leases, or ownership metadata to avoid accidental deletion.

## 8. Database transactions and durability

Databases typically provide transaction APIs, yet the durability level depends on configuration and storage architecture.

### 8.1. Commits and client buffers

A database client may buffer statements or batches before sending them. Calling flush on the client may merely send the request to the server. The server may continue buffering transaction logs or data pages.

Distinguish:
- Client sent the request.
- Server received the request.
- Transaction committed.
- Commit log synced per policy.
- Replicas confirmed.
- Backups/checkpoints finished.

### 8.2. Write-ahead logs

Many databases use a write-ahead log (WAL): writing log records describing changes before main data pages are written. On commit, the database may need to sync the WAL per durability policy. After a crash, the database uses the WAL to redo/undo and recover a consistent state.

Details depend on the database engine and configuration. Never infer durability solely from a commit API returning success without understanding the commit mode.

### 8.3. Synchronous vs. asynchronous commit

Synchronous commit usually waits for a specific durability condition before confirming. Asynchronous commit may return success before the log is synced, cutting latency at the risk of losing the most recent transactions on crash.

Names and semantics vary across systems. Check actual database documentation, settings, and failure models.

### 8.4. Replication acknowledgement

Replication acks may confirm that a replica received, logged, flushed the log, or applied the transaction. These levels differ.

If surviving node loss is required, specify quorum, replica counts, consistency levels, and ack policies. An ack from one node does not necessarily guarantee data survives losing an entire region.

### 8.5. Open transactions during shutdown

Shutdown should:
- Stop starting new transactions.
- Wait for current transactions to commit/roll back within the deadline.
- Cancel unsafe transactions per policy.
- Close cursors/sessions.
- Close connections and inspect errors.

Never blindly try to commit every open transaction. A transaction may be in an error state or contain partial work that must not be confirmed.

## 9. Logging, telemetry, and output streams

Logs are often written asynchronously to reduce overhead. That creates a gap between when the application emits an event and when it reaches its final destination.

### 9.1. Logging pipeline

A pipeline may look like:

```mermaid
flowchart LR
    A["Application event"] --> B["Logger queue"]
    B --> C["Formatter / batcher"]
    C --> D["Local file or exporter"]
    D --> E["OS / network buffer"]
    E --> F["Log storage / collector"]
```

Flushing the logger may only push the queue to a file writer or exporter. The exporter may buffer further. Know whether the logging framework's shutdown API waits for queue drain and sink acks.

### 9.2. Log loss and duplicates

If the process crashes:
- Events still in the logger queue can be lost.
- Events sent but unacked may be resent.
- Retries can produce duplicates.
- Collectors may receive events before storage commits them.

If logs are audit-critical, choose suitable delivery semantics and storage durability. If logs are debug-only, best-effort loss may be acceptable if explicitly documented.

### 9.3. Flushing and closing loggers

A typical sequence:
1. Stop producers from generating new logs.
2. Wait for workers/requests to finish or cap final logs.
3. Drain the logger queue.
4. Flush each sink.
5. Wait for acks per policy.
6. Close sinks and inspect errors.

Closing sinks before producers stop can lose new events or trigger write errors.

### 9.4. stdout and stderr

In containers, stdout/stderr are typically collected by the runtime or a logging agent. A successful write may just mean bytes entered a pipe buffer. If the collector stops or the pipe fills up, the process can block or error depending on configuration.

Shutdown should let loggers flush per contract, yet enforce a deadline so it does not hang indefinitely when downstream stops reading.

### 9.5. Crash dumps and final diagnostics

Crash dumps or final reports may need to write large files. Never assume time or disk space is always available. Prioritize minimal essential info, cap sizes, and protect sensitive data.

## 10. Network writes and acknowledgements

Network writes have multiple confirmation layers. A successful send does not prove the remote application processed the payload.

### 10.1. Levels of completion

A request/message may travel through:
1. Application writes to client buffer.
2. Client flushes to socket.
3. Kernel accepts bytes into send buffer.
4. Network stack transmits packets.
5. Remote kernel receives bytes.
6. Remote process reads bytes.
7. Remote application validates and processes.
8. Remote storage commits.
9. Remote application sends ack.

Each level has its own failure modes. The connection can break after the server commits but before the client gets the ack, leaving the client unsure whether the operation completed.

### 10.2. Unknown outcomes

If a client sends a request and times out before receiving an ack, you cannot always conclude the server never processed it. Blind retries can cause duplicate side effects.

Use idempotency keys, request IDs, deduplication, or operation status queries to resolve unknown outcomes.

### 10.3. Half-close and protocol shutdown

Some protocols let a client signal it will send no more data while continuing to read responses. Closing the socket immediately can lose the final response or protocol trailers.

Follow the protocol's shutdown sequence: stop sending, flush output, half-close if appropriate, read required responses/acks, and then close.

### 10.4. Message brokers and consumer acks

With message brokers, distinguish:
- Producer publish accepted by broker.
- Broker persisting the message per durability settings.
- Broker replicating the message.
- Consumer receiving the message.
- Consumer finishing processing and acking.
- Offsets/positions being committed.

Acking too early risks losing messages if the consumer crashes before processing. Acking too late can cause redeliveries. Consumers need idempotent processing or suitable transaction boundaries.

## 11. Queues, workers, and pending work

Shutdown must control both running work and work sitting in queues.

### 11.1. Stop producers before draining

If workers drain a queue while producers keep enqueueing, the queue may never empty. The order usually is:
1. Stop accepting new input.
2. Stop internal producers from generating new tasks.
3. Mark the queue as closing.
4. Drain or persist queued work.
5. Wait for workers to finish.
6. Close resources workers depend on.

### 11.2. In-memory queues

Tasks living only in an in-memory queue are lost on process crash. If tasks matter, use:
- Durable queues.
- Persisted checkpoints.
- Requeueing on shutdown.
- Leases/visibility timeouts.
- Post-restart recovery scans.

An empty queue does not necessarily mean every task is finished; tasks may still be inside workers or awaiting acks.

### 11.3. Backpressure during shutdown

During shutdown, the system may need to reject new inputs or throttle producers. Backpressure keeps queues from growing and enables draining within the deadline.

### 11.4. Active workers

Workers can:
- Finish if enough time remains.
- Cancel at safe cancellation points.
- Save checkpoints.
- Requeue tasks with idempotency keys.
- Mark tasks uncertain if side effects may have occurred.

Never treat thread/process exit as proof that tasks completed.

## 12. Ordering and dependencies among resources

Flush/close ordering is critical when resources depend on one another.

### 12.1. Close following the dependency graph

Examples:
- Request handlers depend on the worker pool.
- Workers depend on database connections and loggers.
- Logger exporters depend on network clients.
- Database clients depend on the event loop.

Stop upstream producers first, drain work, and only then close downstream dependencies. Closing the network client before the logger can prevent final logs from being sent.

### 12.2. Flush before close

If a writer is buffered, flush usually must happen before close or close must have clear flush semantics. Even when close flushes automatically, check close errors because delayed write failures may surface only there.

### 12.3. Ordering between data and markers

If writing data and then writing a "complete" marker, publish the marker only after the data reaches the required durability level. If the marker becomes durable before the data, recovery may falsely believe an operation finished.

### 12.4. Checkpoints and watermarks

Checkpoints/watermarks usually mark completed processing positions. Ensure:
- Work before the checkpoint has committed or can replay safely.
- Checkpoints never advance ahead of durable data.
- Checkpoint updates follow proper ordering.
- Recovery handles old and new checkpoints after a crash.

### 12.5. Final cleanup

Delete temporary files, WAL segments, recovery markers, or old generations only after the new state has committed and no readers/workers still need the old data.

## 13. Flush failures, partial writes, and delayed errors

A shutdown procedure must treat write errors as real operational failures, not just log warnings and declare success.

### 13.1. Partial writes

A write may process only part of a buffer. Callers must:
- Track offsets/remaining bytes.
- Keep writing remaining bytes when the API permits.
- Handle interrupted operations.
- Stop on non-retryable errors.
- Avoid duplicating bytes already written successfully.

### 13.2. Delayed errors

Errors can appear after write returns:
- Buffer flush fails.
- Close returns an error.
- Sync reports an I/O error.
- Device reports a writeback failure.
- Network exporter times out.
- Remote commit response never arrives.

Checking only the initial write can let the program report shutdown success even though final data was never written.

### 13.3. Retries

Retries must account for whether the operation is idempotent:
- Writing the same bytes at the same offset may be safe under some conditions.
- Appending can create duplicates.
- Sending messages can cause duplicate delivery.
- Commits may have succeeded even though the client lost the response.
- Renames may have happened before the error was observed.

Use operation IDs, generations, checksums, or queryable states to distinguish retries from first-time execution.

### 13.4. Error aggregation

One shutdown can suffer multiple errors: log flush fails, a worker times out, and closing a resource fails. Never let the last error overwrite an earlier critical error.

Collect a list of errors by resource/phase, classify critical vs. best-effort, and return exit status per policy. Even when one step fails, continue cleaning up independent resources that can be closed safely.

### 13.5. Do not hide errors with silent fallbacks

If syncing an important file fails, never report "shutdown complete" as if data were safe. Transition to degraded/incomplete state, keep recovery artifacts, and require operator intervention.

## 14. Idempotence and post-crash recovery

Shutdown does not always run completely. Recovery logic must handle partial state and tolerate running multiple times.

### 14.1. Idempotent cleanup

An idempotent cleanup operation can be invoked repeatedly without causing further corruption:
- Delete temporary file if it exists.
- Close handle if still open.
- Unregister resource if registered.
- Conditionally mark a generation retired.
- Release leases by owner/token.

Avoid deleting resources purely by name if another process might own them.

### 14.2. Checkpoints and journals

Journals or checkpoints reveal which work completed:
- Operation ID.
- Input offset/sequence.
- Transaction ID.
- Data generation.
- Commit marker.
- Last acknowledged position.
- Recovery state.

Journals also require ordering and durability. A journal less durable than the data it describes can mislead recovery into wrong decisions.

### 14.3. Recovery on restart

When restarting:
1. Detect leftover staging/temp state.
2. Read journals/checkpoints.
3. Verify checksums/versions.
4. Classify operations as committed, pending, or uncertain.
5. Replay or roll back per policy.
6. Announce service readiness only after state satisfies invariants.

### 14.4. Exactly-once in operational reality

In distributed systems, end-to-end exactly-once typically requires transactions, deduplication, and protocol support throughout. Many real-world systems provide at-least-once or at-most-once at a given boundary.

Applications should design idempotency and deduplication rather than assuming shutdown/acks eliminate all duplicates or losses.

## 15. Guarantee limits of flush and sync

Flush and sync are valuable, yet only within the contract each layer enforces.

### 15.1. Process crash

Flushing application buffers before a process crash can protect data pushed down to the kernel, whereas unflushed data is lost. If the process crashes abruptly, shutdown hooks never get a chance to run.

### 15.2. OS crash

Data in the kernel page cache may not have been written down to hardware. Prior successful syncs increase guarantees per contract, yet still depend on the filesystem, drivers, and storage hardware.

### 15.3. Power loss

Devices may contain volatile write caches. If a device or controller reports completion in violation of durability contracts, data can still be lost on power loss. Power-loss protection, flush commands, and hardware guarantees shape outcomes.

### 15.4. Filesystems and mount options

Filesystems differ in journaling, copy-on-write, ordering, and mount policies. Journals protect metadata or consistency per design, which does not automatically mean all application data has been synced.

### 15.5. Remote storage

Remote services may ack before replicating or persisting. Understand consistency/durability levels, quorums, and failure domains. Network timeouts can produce uncertain states.

### 15.6. Backups and replication are not sync

- Sync typically synchronizes data within a single storage path or file.
- Replication copies data to another node or failure domain.
- Backups create point-in-time copies for restoration.

Data durable on one disk can still be lost if that disk fails. Replication can replicate deletions or corruption. Backups need retention and restore testing.

### 15.7. Failure models must be explicitly stated

A commitment should clarify:
- Which data is protected.
- After which operation it counts as committed.
- Does it survive a process crash?
- Does it survive an OS crash/power loss?
- Is there replication/quorum?
- What are the recovery point objective and recovery time objective?
- Which failures fall outside the guarantee?

## 16. Testing shutdown and durability

Normal tests only prove the happy path under tested conditions. Test failures between steps as well.

### 16.1. Testing flush and close

- Buffered data is flushed before exit.
- Flush errors are detected.
- Close errors are inspected.
- Partial writes are handled.
- Writers are never closed before producers.
- Shutdown never reports success when critical sinks did not finish.

### 16.2. Testing file durability

- Write temp file and rename.
- Inject crashes before/after file sync.
- Inject crashes before/after rename.
- Verify directory metadata behavior per platform.
- Verify checksums and generations after restart.
- Verify either old or new file per recovery contract, rejecting fake-complete states.

### 16.3. Testing databases

- Transaction commit before shutdown.
- Transaction rollback on cancel.
- Connection loss during commit.
- Client timeout after server commit.
- Crash/restart and WAL recovery.
- Replication lag or unavailable replicas.
- Verify data under the deployed durability mode.

### 16.4. Testing queues and messages

- Shutdown with tasks in queue.
- Shutdown with active workers.
- Ack before/after commit.
- Broker disconnect before response.
- Redelivery and duplicate processing.
- Checkpoints never exceeding completed work.

### 16.5. Testing deadlines

- Unresponsive dependencies.
- Hung logger sinks.
- Workers failing to stop on time.
- Repeated shutdown invocations.
- Supervisor force-killing past deadline.
- Insufficient time for critical flushes.
- Runtime reporting shutdown incomplete and recovery succeeding.

### 16.6. Testing power-loss semantics

Power-loss behavior is hard to test with process kills alone. It requires environments capable of simulating resets/power loss, or verification against filesystem/device documentation and suitable fault-injection tooling. Separate process-crash tests from OS/power-failure tests.

## 17. Comprehensive example: service writing data and logs before stopping

A service receives a message, updates a database, writes an audit log, and sends an acknowledgement to the broker.

### 17.1. Normal processing flow

1. Receive message carrying a message ID.
2. Validate payload.
3. Begin database transaction.
4. Write business data and audit record.
5. Commit transaction per durability policy.
6. Ack message per delivery contract.
7. Flush logs per policy if the audit pipeline requires separate confirmation.

### 17.2. Shutdown flow

1. Mark the service not-ready.
2. Stop accepting new messages.
3. Wait for workers to finish within the deadline.
4. For unfinished messages, roll back/requeue or persist checkpoints.
5. Drain audit logger and flush sinks.
6. Close database connections.
7. Close broker consumer/connections.
8. Record shutdown result and exit.

### 17.3. Timeout with unknown outcome

If the database commit succeeded yet the process lost connectivity before receiving the response, the worker does not know whether the transaction committed. On restart, query by message ID or operation ID before reprocessing. If the message is redelivered, idempotency/deduplication prevents duplicate writes.

### 17.4. What is guaranteed?

Commitments must distinguish:
- Database commits are durable per database configuration.
- Broker acks happen only after commit.
- Audit logs may carry separate delivery guarantees.
- Uncommitted messages may be redelivered.
- Duplicate deliveries are handled idempotently.
- Process shutdown does not create exactly-once by itself if protocols and storage do not support it.

## 18. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Write returning success means data hit disk." | The API may only confirm data entered a buffer or kernel. |
| "Flush equals durable." | Flush usually only pushes one layer's buffer; lower layers may still cache. |
| "Close always syncs files." | Close may flush, yet does not by default guarantee durable storage. |
| "Sync protects against all data loss." | Guarantees depend on the OS, filesystem, device, and failure model. |
| "Commit and ack are the same." | Commit finishes a transaction; ack confirms a protocol-defined state. |
| "Atomic rename means data definitely survives power loss." | Atomic visibility differs from durability of file contents and directory metadata. |
| "Shutdown hooks always run." | Crashes or forced termination can bypass cleanup hooks. |
| "Empty queue means all work is finished." | Tasks may still be running or sent without yet being acked/committed. |
| "Network send success means the server processed it." | Bytes may only be in the kernel send buffer; application-level acknowledgement is required. |
| "Retrying after timeout is always safe." | The operation may have succeeded with a lost response; idempotency/deduplication is required. |
| "Flushing the logger means logs are in final storage." | Loggers may still have exporter, socket, or collector buffers. |
| "Every open transaction should commit on shutdown." | Failed or incomplete transactions must roll back/cancel per semantics. |
| "Process kill tests prove power-loss durability." | Process crashes do not simulate OS crashes, power loss, or volatile device caches. |
| "Replication replaces backups." | Replication can replicate corruption/accidental deletes; backups provide point-in-time recovery. |
| "Successful shutdown just needs exit code 0." | Clearly define whether critical flushes/commits succeeded and report status honestly. |

## 19. Self-check exercises

### Exercise 1. Distinguishing buffer layers

An application writes data to a buffered writer. Write returns success, yet the process crashes before flush is called.

- Where could the data be sitting?
- Why was a successful write not enough?
- Which portion of data can recovery recover?

**Hint:** Data may still reside in application/library buffers and be lost on process crash. Only data that reached durable layers per contract can be recovered.

### Exercise 2. Flush or sync?

An application needs to write a critical checkpoint file before reporting shutdown complete.

- What does flushing the library buffer do?
- When is file sync needed?
- In what situation might directory sync be needed?

**Hint:** Flush pushes buffers to the layer below; sync asks the OS to synchronize the file per OS semantics. When creating/renaming new files, directory entries may need syncing.

### Exercise 3. Atomic rename

An application writes a temporary file, syncs it, and renames it to the target name.

- What does atomic rename protect against?
- Why must directory metadata still be considered?
- What should recovery inspect after a restart?

**Hint:** Readers see either the old or new file instead of a partial write. Durability of the new name depends on directory sync semantics; check generations, checksums, and staging files.

### Exercise 4. Lost commit response

A database commit may have succeeded while the client timed out before receiving the response.

- Can the client know for sure the transaction did not commit?
- What risk does retrying carry?
- What mechanism resolves the outcome?

**Hint:** No. Retrying can duplicate side effects; use transaction/operation IDs, idempotency keys, or committed-state queries.

### Exercise 5. Shutdown with queued tasks

A service has 100 tasks in a queue and 5 active workers. The supervisor allows only 10 seconds for shutdown.

- Where should quiescing happen?
- How should unfinished tasks be handled?
- Why is waiting for an empty queue insufficient?

**Hint:** Stop accepting and producing new tasks first, drain workers within the deadline; persist/requeue/cancel the remainder. An empty queue does not mean workers finished or side effects committed.

### Exercise 6. Logging pipeline

A logger writes asynchronously. Shutdown calls flush, yet the exporter is still waiting on the network.

- Which layer might flush have reached?
- What deadline and ack policy are needed?
- If audit logs are critical, what else is required?

**Hint:** Flush may only drain the application queue or push to the socket. A deadline and contract-based ack check are needed; critical audits require durable sinks and explicit delivery guarantees.

### Exercise 7. Process crash and power loss

A process-kill test shows the file is still intact. Can you conclude the file is power-loss safe?

- Why not?
- Which layers may still hold the data?
- What kind of testing or evidence is needed?

**Hint:** Kernel page caches and volatile device caches may still hold data. Appropriate OS/power-failure testing or reliance on filesystem/device contracts and sync APIs is required.

### Exercise 8. Writing a shutdown contract

A service updates a database, publishes a message, and writes an audit log. Write a shutdown contract covering:
- New work admission conditions.
- Handling in-flight transactions.
- Commit and ack ordering.
- Which logs must be durable?
- Deadlines and expiration behavior.
- Recovery when commit outcomes are unknown.

**Hint:** Explicitly specify durability levels for database, message broker, and audit separately; ack after commit as required; use idempotency IDs; report shutdown incomplete when critical guarantees are unmet.

## Key takeaways

- A successful write does not necessarily mean data is durably stored; data can remain in multiple buffer layers.
- Flush usually pushes one layer's buffer to the layer below; close ends a resource; sync requests synchronization per platform semantics.
- Commits and acknowledgements have separate contracts; know who confirms what.
- Atomicity, durability, ordering, and consistency are distinct properties.
- Graceful shutdown should quiesce, drain, flush/commit, close, and release in dependency order.
- Shutdown hooks are best effort; post-crash recovery must work even when cleanup does not run.
- Critical files may need temp files, flushes, file syncs, renames, and directory syncs per filesystem semantics.
- Databases, loggers, networks, and message queues have multiple distinct buffer/ack levels.
- Partial writes, delayed errors, timeouts, and unknown commit outcomes must be handled explicitly.
- Retries require idempotency or deduplication to prevent duplicate side effects.
- Shutdown deadlines must prioritize critical data and honestly report incomplete work.
- Flush/sync do not protect against every failure; distinguish process crashes, OS crashes, power loss, device failures, and remote failures.
- These principles apply to **the runtime of programs and software in general**, not tied to any single programming language.
