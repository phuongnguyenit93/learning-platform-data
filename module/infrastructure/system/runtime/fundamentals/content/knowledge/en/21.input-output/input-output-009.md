# Closing Channels, Flushing, and Data Processing Guarantees

## 1. Why Does a Successful Write Not Mean Data Is Safe?

When a program writes data to a file, socket, pipe, or device, a `write` call usually means only that one layer of the system accepted some portion of the data. The bytes may still sit in a runtime buffer, library buffer, kernel queue, device cache, or receiving buffer. They are not guaranteed to be persisted to durable storage, delivered to the remote host, or processed by the peer application.

Operations like **flush**, **close**, **sync**, and **acknowledgement** address distinct phases of the I/O lifecycle:

- **Flush:** push buffered data from one layer down to the next layer per API contract.
- **Close:** end usage of a channel or handle, run protocol teardown steps, and release owned resources.
- **Sync/durable commit:** instruct the storage layer to finish writing to the durability level provided by the platform.
- **Acknowledgement:** receive confirmation from another layer that data arrived or was processed up to a defined milestone.

This lesson belongs to the **Input/Output** chapter of the **RUNTIME_FUNDAMENTALS** module, studying the runtime of programs and software in general, independent of programming language. The focus is distinguishing data processing guarantees, understanding what happens during flush and close, and selecting appropriate operations for files, network channels, database transactions, and asynchronous I/O.

| Term | Meaning |
|---|---|
| **I/O channel** | A data exchange channel such as a file, socket, pipe, stream, or device |
| **Buffer** | Temporary memory holding data before forwarding to the next layer |
| **Write** | Submit data to an API or I/O layer; may transfer partially or enter a buffer |
| **Flush** | Request pushing buffered data down to the next layer |
| **Close** | Terminate a handle/channel and perform cleanup per API contract |
| **Sync** | Request synchronizing data/state with storage or device per API |
| **Durability** | Ability of data to survive failures within a defined failure model |
| **Acknowledgement (ACK)** | Confirmation from a receiving layer that a delivery/processing milestone was reached |
| **Commit** | Finalize a transactional unit per system semantics, e.g., a database transaction |

**There is no universal `flush` operation guaranteeing everything from application buffers down to disk or the remote application has completed.** Always know which layer an API flushes and what is guaranteed upon return.

## 2. Data Crosses Multiple Layers Before Reaching Its Destination

A write typically traverses several layers. For files, the general path may look like:

~~~mermaid
flowchart TD
    A["Application produces data"] --> B["Runtime / library buffer"]
    B --> C["OS system call"]
    C --> D["Kernel page cache"]
    D --> E["Block layer / device queue"]
    E --> F["Device cache / controller"]
    F --> G["Durable storage"]
~~~

For network channels, the destination layers differ:

~~~mermaid
flowchart TD
    A["Application data"] --> B["Runtime / protocol buffer"]
    B --> C["Kernel socket send buffer"]
    C --> D["Network stack"]
    D --> E["NIC / network"]
    E --> F["Peer TCP / transport stack"]
    F --> G["Peer application"]
    G --> H["Application-level acknowledgement"]
~~~

Both diagrams illustrate how a single write call can finish at an intermediate layer. A successful `write` does not imply data hit the device; a stream `flush` does not imply the remote application received it; a TCP ACK does not prove remote business logic committed.

### 2.1. Completion Milestones by Layer

Distinguish these milestones:

| Milestone | What Has Happened | What Is Not Yet Guaranteed |
|---|---|---|
| **Accepted by application buffer** | Runtime/library placed data into its buffer | Kernel has not received the data |
| **Flushed to OS** | User-space buffer pushed data to the API/kernel | Data may still sit in page cache or socket buffers |
| **Accepted by kernel** | Kernel accepted data or registered the I/O request | Device/peer may not have completed |
| **Device/transport completion** | Device or protocol layer reported a completion milestone | Data may not be durable or processed by peer app |
| **Durable storage confirmation** | Sync/commit API reported completion per durability contract | Not guaranteed against failures outside the contract |
| **Application acknowledgement** | Application received confirmation per business protocol | Commit/durability scope still depends on receiver semantics |

Not every channel has every milestone. Local pipes have no durable storage; files have no remote application ACK; database transactions have their own commit semantics.

## 3. Buffering: Why Is Data Not Sent Immediately?

### 3.1. Buffering Reduces Small I/O Calls

Runtimes or libraries coalesce many small writes into larger ones. Instead of sending individual bytes or records down to the kernel, the program writes into a user-space buffer; data moves onward only when the buffer fills, is flushed, or the stream closes.

~~~text
Application writes:
    write("A")
    write("B")
    write("C")

User-space buffer:
    [ A | B | C | ... ]

Flush:
    send accumulated data down to the next layer
~~~

Buffering cuts system calls, boosts throughput, and shapes block sizes. Conversely, if the process crashes before flushing, data sitting only in user-space buffers can be lost.

### 3.2. Common Buffering Types

| Type | General Behavior | Typical Examples |
|---|---|---|
| **Unbuffered** | Forwards data through the API immediately per call, though the kernel may still buffer | Raw APIs or streams configured without buffering |
| **Line-buffered** | May flush on newline or interactive conditions | Terminal output in certain libraries |
| **Fully/block-buffered** | Accumulates data until full, explicit flush, or close | Regular file streams in many runtimes |
| **Application-managed buffer** | Program manually batches and decides when to send | Batch writers, serializers, or network framing |

These are general categories. Default buffering and auto-flush triggers depend on runtime, library, stream type, and configuration.

### 3.3. Multi-Layer Buffers

A program may have buffers in a serializer, compression layer, TLS layer, runtime stream, kernel socket, and device. Flushing an outer wrapper might push data only into the wrapper below; to drain the entire stack, layers must flush in sequence or the outer API must propagate flush through all layers.

For example, a compressing writer might hold an incomplete compressed block. Flushing the outer writer asks the compressor to emit the current block and push compressed bytes into the underlying stream—yet that stream might still place those bytes into a kernel buffer.

## 4. Flush: Pushing Buffers to the Next Layer

### 4.1. Flush Meaning Follows the API Boundary

Flushing generally asks a component to stop holding pending data in its internal buffer and forward it to the component below. Examples:

- Flushing a text writer encodes buffered characters into bytes for the output stream.
- Flushing a compression stream emits pending compressed data per compressor semantics.
- Flushing a logging handler pushes log records out of the handler's buffer.
- Flushing a buffered socket writer pushes bytes to the socket API/kernel.

Flush does not necessarily invoke storage sync, wait for physical device writes, or wait for peer application processing.

### 4.2. Flush Can Be a No-Op

If the buffer is empty, flush may return right away. Streams without buffering or flush concepts may implement flush as a no-op. That does not mean data is durable; it simply means that layer holds no buffered data needing forwarding under its contract.

### 4.3. Flush Can Surface Deferred Errors

An earlier `write` may have merely populated a buffer and returned success. When flush actually pushes data downward, errors like disk full, broken pipe, closed socket, or encoder failures finally surface. Check flush outcomes, not just write outcomes.

### 4.4. Flush Is Not Always a Transaction Boundary

Flushing a log stream sends bytes to the OS, yet does not make multiple records an atomic transaction. If the process stops mid-way, the file can hold partial data. Atomicity requires separate mechanisms—transactions, framing, checksums, temp-file + rename, or protocol commits as appropriate.

## 5. Close: Terminating Channels and Releasing Resources

### 5.1. What Does Close Usually Do?

Depending on API and channel type, close may:

- Prevent new reads/writes through that handle.
- Flush internal buffers or ask wrappers to finalize buffered data.
- Send protocol termination signals.
- Release owned descriptors, handles, buffers, or metadata.
- Report deferred errors encountered while finishing I/O.

Not every close API auto-flushes every layer. Closing buffered stream wrappers often flushes first; raw handles lack buffers; some wrappers close only themselves or also close the underlying stream depending on ownership options.

### 5.2. Close Does Not Equal Durable

Closing a file ends the stream and frees the file descriptor/handle. If data remains in the kernel page cache or device caches, however, close does not guarantee persistence on physical media. Durability requires appropriate sync/flush-to-device APIs and understanding filesystem, kernel, and device contracts.

### 5.3. Close Can Return Errors

Certain write failures surface only when buffers flush or the system finalizes close. Ignoring close results can miss deferred write errors. For important data, inspect errors from write, flush, sync, and close per API.

### 5.4. Close Exactly Once Per Ownership

Handles need clear owners. If a wrapper owns the underlying stream, closing the wrapper closes the underlying stream too. If created in leave-open/borrowed mode, closing the wrapper releases only the wrapper. Check ownership contracts to prevent double-closing or prematurely closing a resource used elsewhere.

## 6. How Flush, Close, and Sync Differ

| Operation | Primary Purpose | Milestone Typically Reached | Not Automatically Guaranteed |
|---|---|---|---|
| **Write** | Submit data to an API | Receiving layer accepted part or all of the bytes | Buffer is empty, data is durable, or peer processed it |
| **Flush** | Push current layer's buffer downward | Data leaves the flushed layer's buffer | Device persisted durably or remote app processed it |
| **Close** | End channel/handle | Channel closes per contract and resources release | Data is durable or business action committed |
| **Sync** | Synchronize data with storage layer | Storage layer reports completion per sync API | Immunity against hardware or firmware bugs outside contract |
| **Commit** | Finalize transaction per system semantics | Transaction confirmed per durability/isolation settings | Other replicas/consumers processed it unless contracted |
| **ACK** | Confirm a milestone on receiving side | ACK issuer received/processed per protocol | Deeper milestones not covered by the ACK |

APIs can combine these operations, yet never equate them based solely on function names.

## 7. Durability: How Persistently Is Data Stored?

### 7.1. Durability Requires a Failure Model

"Data is safe" must be defined relative to which failures must be survived:

- Process crash while the OS stays up.
- OS/kernel crash or reboot.
- Sudden power loss.
- Storage device or controller failure.
- Node or replica failure in a distributed system.

An operation might survive a process crash without surviving power loss. A database commit might guarantee a local durable log without replicating to remote nodes yet. Always state the durability contract explicitly.

### 7.2. Conceptual Levels

~~~text
Level 1: Data produced by application
       |
Level 2: Buffered in runtime/library
       |
Level 3: Accepted by kernel
       |
Level 4: Device reports write completion
       |
Level 5: Guaranteed durable per storage contract
       |
Level 6: Confirmed by receiver/replica/application per protocol
~~~

These are mental milestones, not a rigid universal order for all I/O. Level 6 need not always follow Level 5: a peer may ACK receiving into memory before durable storage, or a database may ACK commit upon reaching a configured quorum.

### 7.3. Durability Is Not Visibility

Data may become visible to another thread in the same process before becoming durable. Conversely, a file may be durable before a consumer reads or processes it. Visibility, durability, and application processing are separate properties.

## 8. File I/O: From Buffered Writes to Durable Storage

### 8.1. Buffered File Streams

With a buffered file writer, data may traverse:

1. Application writes text/records to the writer.
2. Writer encodes characters and buffers bytes in user space.
3. Flush pushes bytes to the file API/kernel.
4. Kernel may hold data in page cache and mark pages dirty.
5. Writeback later pushes data to the block device.
6. Storage stack and device complete writes via internal mechanisms.

Hence, stream flushing normally clears only runtime/library buffers. It does not substitute for syncing the file.

### 8.2. `fsync` and `fdatasync` on Unix-Like Systems

On many Unix-like systems, `fsync` requests synchronizing file data and required metadata per OS semantics; `fdatasync` focuses on file data and metadata needed to retrieve that data. Exact behavior depends on OS/filesystem and API docs.

A durable file write sequence might need:

~~~text
write_all(file, bytes)
flush(user_space_writer)
fsync(file_descriptor)
close(file_descriptor)
~~~

This is conceptual flow, not a portable API. If the writer owns the descriptor, sync the appropriate handle before closing; if multiple wrappers stack, ensure upper buffers flush before syncing the file layer.

### 8.3. Writing a Temp File Then Renaming

A safer update pattern writes new content to a temporary file, syncs the temp file, renames it to the target name, and syncs the parent directory if needed to ensure the renamed entry survives crashes on platforms supporting these semantics.

~~~text
create temporary file
write complete content
flush application buffers
sync temporary file
close temporary file
rename temporary → final
sync parent directory (where required)
~~~

Atomic rename and durable rename are distinct issues. Rename can prevent observers from seeing half-written files per filesystem semantics, whereas ensuring the new name persists after power loss can require syncing directory metadata. Exact rules depend on OS/filesystem.

### 8.4. Sync Does Not Eliminate All Hardware Risks

Sync APIs are requests to the storage stack. Real durability also depends on whether the filesystem, driver, controller, and device honor flush/barrier/FUA commands and possess power-loss protection. Misreporting devices or buggy firmware can weaken guarantees expected by software.

## 9. Network Socket Close and Shutdown

### 9.1. Flushing a Socket Writer

For sockets with user-space buffering, flush pushes bytes down to the socket API/kernel send buffer. The kernel handles transmission via the network stack. When flush returns, bytes may still reside in the send buffer or in transit.

### 9.2. What Does a TCP ACK Confirm?

A TCP ACK confirms that bytes reached the peer's receiving TCP stack per transport mechanics. It does not prove the peer application read, parsed, stored, or committed the data. Applications need protocol-level acknowledgements to know peer business logic processed the message.

~~~text
Sender application
    write / flush
        |
        v
Sender kernel send buffer
        |
        v
Network
        |
        v
Peer TCP receive buffer  -- TCP ACK
        |
        v
Peer application reads and processes
        |
        v
Application ACK / response
~~~

### 9.3. Half-Close

TCP supports closing one direction. `shutdown` on the send side (e.g., `SHUT_WR` on corresponding APIs) signals the sender will send no more bytes; TCP can transmit previously queued bytes and send a FIN. The sender can still read responses if the receive direction remains open.

Half-close suits protocols where a client sends a complete request and waits for the server's response. It differs from closing the entire socket.

### 9.4. Close Does Not Prove the Peer Processed Data

Closing a socket terminates the local handle per OS/runtime semantics. Previously sent data may continue being delivered by transport or get lost depending on connection state and errors. Knowing whether the peer application finished requires an application-level response/ACK with defined semantics.

### 9.5. TLS and Protocol Shutdown

With TLS, a clean shutdown may require sending a `close_notify` alert per the TLS protocol. Closing the raw TCP socket without completing TLS shutdown can leave the peer unable to tell clean termination from truncation. `close_notify` signals end of the TLS stream per protocol; it still does not confirm business commit on the other side.

## 10. Pipes, Terminals, and Standard Output

### 10.1. Flushing So Prompts Appear on Time

A CLI program may print a prompt without a newline. If `stdout` is line-buffered or fully buffered in the current environment, the prompt may not show on the terminal immediately. Flushing `stdout` before waiting for user input pushes the prompt out of user-space buffers.

~~~text
write("Enter password: ")
flush(stdout)
read_line(stdin)
~~~

Never assume `stdout` is always line-buffered. Redirecting output to a file or pipe often switches buffering behavior compared to an interactive terminal.

### 10.2. Pipes Have Their Own Backpressure

Pipes have bounded kernel buffers. If the consumer reads slowly or stops reading, the writer can block when the buffer fills or receive an error if all read ends close, depending on the API. Flushing a user-space writer pushes bytes into the pipe; it does not prove the consumer read or processed them.

### 10.3. Broken Pipe

If all readers of a pipe close, the writer can encounter broken pipe or a corresponding signal/error. Errors can appear on write or flush, especially when the writer buffered bytes earlier. Handle errors and clean up rather than assuming close always succeeds.

## 11. Database Transactions: Flush Does Not Replace Commit

### 11.1. Sending Statements and Committing Are Two Separate Milestones

A database client can send statements to the server, which processes them inside an uncommitted transaction. If the transaction rolls back, changes are not committed even though every client statement sent successfully.

**Commit** ends the transaction per database semantics. It may involve writing transaction logs/WAL and syncing according to the database's durability configuration.

### 11.2. Commit Durability Depends on Configuration

Databases offer synchronous commit, group commit, asynchronous commit, or replication acknowledgements with varying guarantees. A successful commit might guarantee local durable WAL persistence, or another level per config. Replication may require one or more replicas to acknowledge.

Never infer durability from flushing the client socket or receiving a TCP ACK. Understand the database's commit and replication policies.

### 11.3. Batching and Group Commit

Databases can group multiple transaction commits into a single disk sync to boost throughput. This ties commit latency and durability to group-commit configuration while still ensuring transactions ACK only after durable logging per contract.

### 11.4. Idempotency When Connectivity Drops Around Commit

If the client loses connection after sending commit but before receiving the response, the client does not know whether the transaction committed. Blind retries can apply the business action twice. Use transaction IDs, idempotency keys, or status queries to determine outcomes.

## 12. Async I/O: Flush and Close Are Asynchronous Operations

In asynchronous runtimes, flush or close may return a future/promise/task instead of finishing synchronously. Callers must await completion per API before assuming buffers drained or handles closed.

### 12.1. Asynchronous Flush

~~~text
await writer.write(data)
await writer.flush()
continue_after_flush_completion()
~~~

`await flush()` guarantees only the milestone defined by that flush API. It might wait only for runtime buffers to reach the kernel or protocol layer—not durable storage or remote application acknowledgement by default.

### 12.2. Asynchronous Close

Async close may need to wait for:

- Buffers to finish sending or drain per policy.
- Protocol shutdown to finish.
- Outstanding operations to cancel or complete.
- Resource handles to be released.

If a caller ignores the close task/promise, deferred errors can go unobserved and resources may not yet be released when the caller assumes they are closed.

### 12.3. Cancellation During Flush/Close

Cancellation may stop the caller from waiting, yet not necessarily cancel I/O already submitted to the kernel or device. Distinguish:

- Cancelling the coroutine awaiting the result.
- Cancelling the underlying runtime/OS operation if supported by API.
- Cancelling data already sent downstream.
- Closing the resource to prevent new operations.

An already-submitted operation can still finish after the caller times out. Knowing the final state requires completion notifications or confirmation protocols.

## 13. Partial Write Errors and Retries

### 13.1. Write Can Transfer Only Part of the Data

A write API can return fewer bytes written than requested. That is not necessarily an error; the caller must send the rest per contract. With non-blocking I/O, the API can return would-block or require waiting for writability.

~~~text
offset = 0
while offset < data.length:
    n = write(channel, data[offset:])
    if n > 0:
        offset += n
    else:
        handle_no_progress_or_error()
~~~

This is pseudocode. Handle interrupted, would-block, zero-progress, cancellation, and closed-channel states per the real API.

### 13.2. Retry Carefully After Flush/Close Errors

If flush fails, part of the data may already have reached lower layers before the error appeared. Retrying the entire payload can produce duplicates. Know what the API guarantees about accepted bytes, and use framing, sequence numbers, or idempotency to avoid duplicate writes.

### 13.3. A Close Error Does Not Mean Nothing Was Written

A close error can occur after partial or complete data was written; actual persisted state can be ambiguous at the application layer. For important files, use recovery protocols or formats with checksums/versions; for networks, use application ACKs or idempotency keys to query state.

## 14. Wrapper Ownership and Underlying Channels

An I/O pipeline can stack multiple wrappers:

~~~text
Application
    |
Text writer
    |
Compression stream
    |
Buffered stream
    |
Underlying file/socket
~~~

Each wrapper can own or merely borrow the wrapper below. Closing the outer layer may:

- Flush and close the entire chain.
- Flush and close the outer wrapper while leaving the underlying stream open.
- Release only internal wrapper state without closing the underlying resource.

Behavior depends on API and ownership configuration. Clarify who holds final ownership of the file descriptor/socket and who is responsible for calling close.

### 14.1. Closing Order

Usually finish the outermost writer first so it emits buffered data down through lower layers, closing the underlying resource last. Closing the underlying stream first prevents upper wrappers from flushing retained data.

### 14.2. Do Not Use Handles After Close

After close succeeds per contract, never read, write, or flush the handle again. Some APIs fail explicitly; others exhibit undefined behavior. If multiple consumers share a channel, use ownership/reference counting or a dedicated shutdown protocol.

## 15. Atomicity, Ordering, and Durability Are Three Distinct Guarantees

An I/O operation may require three properties:

- **Ordering:** data A is delivered before data B in the intended sequence.
- **Atomicity:** observers never observe a partially updated state within the defined scope.
- **Durability:** committed data survives the defined failure model.

For instance, flushing a file can preserve byte order in the stream without making a large record atomic if a crash hits mid-write. Syncing can make data durable without preventing readers from seeing a half-written new file during writes. Atomic rename or transactions provide atomicity at a different layer.

| Guarantee | Question |
|---|---|
| Ordering | Which byte/record is processed first? |
| Atomicity | Can a partially updated state be observed? |
| Durability | After crash or power loss, does confirmed data survive? |
| Delivery | Did the receiver get the bytes/message? |
| Processing | Did the receiving application execute the business logic? |

No generic flush operation provides all of these properties automatically.

## 16. Designing a Protocol Confirming Data Was Processed

If the sender needs to know the peer application processed a message, the protocol should include application-level acknowledgements:

~~~text
Sender:
    message_id = unique_id()
    send(message_id, payload)
    wait_for_ack(message_id)

Receiver:
    receive(message_id, payload)
    validate(payload)
    process_or_commit(payload)
    send_ack(message_id, outcome)
~~~

ACKs must define the exact confirmation milestone:

- Message parsed.
- Message enqueued internally.
- Processed in memory.
- Database transaction committed.
- Replicated to a quorum/set of nodes.

If the sender requires "durably committed," the receiver should ACK only after fulfilling that durability contract. Sending an ACK immediately on enqueue tells the sender only that the message entered a queue—not that business work succeeded.

### 16.1. At-Least-Once and Duplicates

If the sender misses an ACK due to network failure, it may retry even though the receiver already processed the message. At-least-once protocols therefore need idempotency keys or deduplication to avoid executing business effects twice.

### 16.2. Exactly-Once Must Be Scoped

"Exactly once" cannot be inferred from TCP or a single ACK alone. Systems typically coordinate message identities, durable state, transactions, and deduplication within a defined scope. Specify whether exactly-once applies to enqueueing, business processing, or data commit.

## 17. Example: Logging Critical Changes Before Confirming a Request

Suppose a service receives a balance update request and must ensure the change is recorded before returning success:

1. Receive request and inspect idempotency key.
2. Begin a database transaction.
3. Update data and write transaction logs per database semantics.
4. Commit the transaction with the required durability policy.
5. Return a success response only after commit succeeds.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    C->>S: Update request + idempotency key
    S->>DB: Begin transaction
    S->>DB: Update balance / append log
    S->>DB: Commit
    DB-->>S: Commit result
    S-->>C: Success response
~~~

If the service merely writes a log into a memory buffer and returns success, a process crash can lose unflushed data. If it merely flushes the socket to the database without awaiting commit response, it does not know whether the transaction succeeded. Confirmation milestones must match business requirements.

## 18. Measuring and Diagnosing Flush/Close

Useful metrics:

| Metric | Meaning |
|---|---|
| **Buffered bytes** | Volume held in user-space/runtime buffers |
| **Flush count/rate** | Frequency of flushes |
| **Flush latency** | Time for flush calls to complete per API |
| **Write bytes / partial writes** | Bytes accepted and partial write counts |
| **Sync latency** | Time spent in storage sync/durability calls |
| **Close errors** | Errors surfaced during close |
| **Queue/send-buffer depth** | Data waiting at OS/protocol layers if observable |
| **ACK latency** | Time from send until receiving acknowledgement |
| **Unacknowledged messages** | Messages that have not yet reached required ACK milestone |
| **Retry/duplicate rate** | Frequency of retries and duplicate messages |

### 18.1. Diagnostic Patterns

- Fast write, slow flush: buffers are accumulating or lower layers are congested.
- Fast flush, slow sync: kernel accepts data quickly, while storage persistence lags.
- Fast socket flush, slow application ACK: peer, network, or remote business processing is slow.
- Close returns error: deferred write failure or protocol shutdown failure.
- Queue/send buffer grows: sender outpaces receiver or network cannot keep up.
- Retries climb after timeouts: inspect dropped ACKs, duplicate handling, and overload.

### 18.2. Measure the Right Milestone

When benchmarking, specify from when the application calls write to which milestone: flush return, close return, sync return, TCP ACK, or application ACK. Without defining the milestone, two measurements of "write latency" may reflect entirely different guarantees.

## 19. I/O Channel Design Checklist

Before building a critical write channel, answer:

1. Which layer is buffering data?
2. Which layer does the API's flush push data to?
3. Does close auto-flush, and can it report deferred errors?
4. Who owns the underlying handle and who must close it?
5. Is durability required across process crash, OS crash, or power loss?
6. Which sync API provides the required guarantee on the target platform?
7. For networks, do you need a transport ACK or an application-level ACK?
8. If write/flush/close fails, how many bytes may already have been sent?
9. Can retries produce duplicates, and are idempotency/deduplication in place?
10. Do async flush/close calls need to be awaited to completion?
11. Does cancellation stop actual I/O or merely stop the caller from waiting?
12. Are atomic updates or transactions needed beyond flush/sync?

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Write returning success means data hit disk." | Write may only place bytes into user-space or kernel buffers. |
| "Flush means data is durable." | Flush usually pushes only the current layer's buffer down one layer. |
| "Close always flushes all layers automatically." | Close behavior depends on API/wrapper; read contracts and check errors. |
| "Closing a file ensures survival across power loss." | Usually requires sync/durability APIs and compliant storage contracts. |
| "TCP ACK means the remote application processed it." | TCP ACK confirms transport receipt; business milestones need application ACKs. |
| "Flushing a socket means the peer read everything." | Bytes may still sit in kernel/network buffers or peer receive buffers. |
| "One write always writes all bytes." | APIs can write partially; callers must continue per contract. |
| "Failed flush means zero bytes were sent." | Part of the data may have traveled downward before the error surfaced. |
| "Retrying everything after failure is always safe." | Can duplicate effects; requires sequences/idempotency and tracking sent state. |
| "Atomic rename equals durable rename." | Atomic visibility and directory metadata persistence are two separate issues. |
| "Sending a database statement commits the transaction." | Commit is a separate milestone, and durability depends on DB configuration. |
| "Async close returning means the resource is closed." | Awaiting the completion task/promise may be required per API. |
| "Caller cancellation cancels already-submitted I/O." | Downstream operations can continue unless cancelled at the protocol/OS level. |
| "Flush means the same thing on every stream." | Semantics depend on buffer layers and channel types. |

## 21. Mental Model for Closing Channels and Data Guarantees

~~~text
APPLICATION PRODUCES DATA
          |
          v
      WRITE / ENQUEUE
          |
          v
   USER-SPACE BUFFERING
          |
        FLUSH
          |
          v
    OS / PROTOCOL / KERNEL
          |
      DEVICE OR NETWORK
          |
     +----+----------------+
     |                     |
  STORAGE              REMOTE PEER
     |                     |
  SYNC / COMMIT       TRANSPORT ACK
     |                     |
  DURABILITY          APPLICATION ACK
     +----------+----------+
                |
          CLOSE / RELEASE
          (per ownership contract)
~~~

Flush pushes data out of a layer's buffer; close ends the channel and frees resources per ownership contract; sync/commit supplies storage guarantees; acknowledgement confirms a milestone on the receiving side. These steps cooperate yet never substitute for one another.

When designing I/O, identify **which layer holds the data, which call advances it, what errors close can report, what durability level is needed, how far ACKs confirm, and how retries handle duplicates**. Defining completion milestones accurately prevents data loss, duplicate writes, premature resource closure, and confusion among "sent," "received," "durably stored," and "processed"—independent of programming language.
