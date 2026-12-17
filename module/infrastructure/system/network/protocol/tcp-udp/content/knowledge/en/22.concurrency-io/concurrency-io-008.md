# Data Safety When Multiple Tasks Share a Socket

A single socket can be referenced simultaneously by multiple threads, tasks, or callbacks, but that does not mean every form of concurrent access is safe at the application level. The kernel manages the socket's send and receive queues; the application still has to manage message ordering, buffer ownership, connection state, and socket closure timing.

With TCP, multiple tasks reading the same stream can split bytes unpredictably; multiple tasks writing concurrently can interleave application data without a serialization mechanism. With UDP, each send produces a distinct datagram, yet multiple readers still compete for datagrams from the same queue and worker completion order can differ from arrival order. A controllable design typically assigns a single I/O owner per socket and passes messages through bounded queues to processing workers.

After this lesson, you will be able to:

- Distinguish kernel-level socket call safety from application-protocol safety.
- Explain the risks when multiple tasks concurrently call `recv()` or `send()` on a TCP socket.
- Compare how multiple readers/writers affect TCP streams versus UDP datagrams.
- Use mutexes, queues, actors, or event loops to serialize socket access.
- Manage buffers and socket lifecycles across concurrent tasks.
- Design backpressure, timeouts, cancellation, and correlation IDs for networked applications.
- Diagnose race conditions and ordering bugs using logs, packet captures, and OS tools.

## 1. Sockets can be shared, but application data needs ownership rules

### 1.1. The kernel manages the socket; the application manages message meaning

A socket is a communication endpoint managed by the operating system. Multiple threads can hold references to the same socket handle or file descriptor. The kernel coordinates send and receive operations according to OS and protocol rules.

However, the kernel does not understand application message structure. It does not know where a frame starts, which task a request belongs to, or whether two data chunks may be interleaved. Those rules belong to the application layer.

For example, a server sends two responses over the same TCP connection:

```text
Task A wants to send: [HEADER A][BODY A]
Task B wants to send: [HEADER B][BODY B]
```

If both tasks write independently without coordination, the byte stream can contain interleaved bytes depending on scheduling and actual writes. The client may no longer be able to parse frames as expected.

### 1.2. Three safety layers to distinguish

| Layer | Question to answer | Example mitigations |
|---|---|---|
| Socket/API | Are concurrent calls supported and handled safely by the OS? | Follow API docs, avoid races with `close()`, handle errors and cancellation. |
| Byte/message | Does data preserve the boundaries and ordering required by the protocol? | Single reader, single writer, or a mutex wrapping the entire frame. |
| Application state | Are responses matched to the right request and are buffers still valid? | Correlation IDs, queues, immutable messages, and explicit buffer ownership. |

An operation can be valid at the socket layer yet broken at the message layer. For instance, two `send()` calls may both succeed while bytes of two TCP frames interleave in a way the parser rejects.

## 2. Multiple readers on a TCP socket

### 2.1. TCP provides a shared byte stream

TCP is an ordered byte stream. All bytes received on a connection belong to the same stream. If two threads concurrently call `recv()` on the same socket, each call can grab part of the waiting data. One thread may read the start of a frame while the other thread reads the rest.

Example of a server receiving one frame:

```text
Frame: [4-byte length][payload]

Thread A: recv(4)       -> gets first 2 bytes of header
Thread B: recv(4096)    -> gets remaining 2 bytes and part of payload
Thread A: recv(...)     -> gets the next part of payload
```

Bytes are distributed depending on when calls are serviced; TCP does not know that header and payload belong to the same parser. If each thread maintains its own parser, frame state can be split and corrupted.

### 2.2. Use a single reader per connection

A common design uses only one thread or one event loop to read from each TCP socket. That reader:

1. Receives bytes into a single input buffer it owns.
2. Parses framing to extract complete messages.
3. Creates standalone message objects or copies of needed data.
4. Enqueues messages to workers for processing.

As a result, the parser sees bytes in a single unified order. Workers never compete directly in `recv()` calls on the socket.

### 2.3. Parallel worker processing can still finish out of order

A single reader preserves arrival and framing order, yet handing messages off to multiple workers means processing completion times can differ from arrival order.

Example:

```text
Reader receives: Message 1 -> Message 2 -> Message 3
Worker A processes Message 1 (takes 80 ms)
Worker B processes Message 2 (takes 10 ms)
Worker C processes Message 3 (takes 20 ms)

Completion order: Message 2 -> Message 3 -> Message 1
```

If business logic requires ordered processing, use a single sequential worker, key-based partitioning, or application-level sequence/reordering mechanisms. TCP byte order does not automatically guarantee task completion order once the application dispatches messages.

## 3. Multiple writers on a TCP socket

### 3.1. TCP does not preserve `send()` boundaries

TCP carries a byte stream; one `send()` call is not one message. A call can accept fewer bytes than the buffer, and writes from multiple tasks have no frame boundaries preserved by TCP.

Suppose two tasks send concurrently:

```text
Task A: send(header_A + body_A)
Task B: send(header_B + body_B)
```

If the application does not serialize the entire frame, bytes entering the stream can interleave in the order writes occur. This can make a header point to the wrong payload or desynchronize the parser.

### 3.2. Locks must span the entire frame

If multiple writers are used, a mutex must protect the whole send sequence of a frame, not just a single `send()` call:

```python
import threading

send_lock = threading.Lock()

def send_frame(sock, frame):
    with send_lock:
        sock.sendall(frame)
```

Each task calls `send_frame()` with a complete frame. The lock prevents two tasks' `sendall()` calls from interleaving at the application layer.

If you write your own `send()` loop to handle partial writes, the entire loop must remain inside the same lock region. Releasing the lock after each partial write lets another task inject bytes mid-frame.

### 3.3. A single writer and queue is often easier to manage

Another design gives each connection one output queue and one dedicated writer:

```text
Task A ---- message A ----+
Task B ---- message B ----+--> bounded output queue --> socket writer --> TCP
Task C ---- message C ----+
```

The writer pulls one message at a time, encodes framing, and writes the entire message before pulling the next. This centralizes partial writes, ordering, timeouts, and error handling in one place.

The queue should be bounded. If producers generate data faster than the writer can send, an unbounded queue grows memory continuously. When the queue is full, the application needs a clear policy: wait, reject messages, drop droppable data, or apply backpressure to producers.

### 3.4. Do not retry an entire frame after an error with unclear progress

If `sendall()` or a send loop fails after part of the bytes were accepted by the kernel, the application may not know how many bytes the peer received. Resending the whole frame on the same stream can create duplicate data or break parser framing.

When a TCP connection hits an unrecoverable send error, usually treat the connection as failed and re-establish it according to application recovery procedures. If business logic requires request retries, use message IDs/correlation IDs and application-level idempotency rules; do not assume a `send()` error means the peer received nothing.

## 4. Multiple readers on a UDP socket

### 4.1. Each datagram is delivered to one receive call

Unlike TCP, UDP preserves datagram boundaries. If multiple threads call `recvfrom()` on the same socket, each datagram is retrieved by a single receive operation. Threads compete on the same queue; one datagram is not split across multiple readers like a TCP byte stream.

Nevertheless, the application must not rely on a specific distribution order across workers. Which thread receives which datagram depends on scheduling and how the OS wakes waiters. If processing order per source or message ID is needed, coordinate at the application layer.

### 4.2. Single reader and multiple workers

A single UDP reader can:

1. Call `recvmsg()` or `recvfrom()` to receive one datagram.
2. Check truncation, length, and peer address.
3. Validate headers and extract a partition key such as client ID or flow ID.
4. Enqueue the datagram into the corresponding bounded queue.

Workers process datagrams from queues. To keep per-client ordering, route all datagrams sharing a client ID to the same sequential queue. Different clients can still execute in parallel.

### 4.3. Multiple readers can help under high load

Some systems run multiple UDP reader workers to leverage multiple CPU cores or mechanisms like `SO_REUSEPORT` on supported platforms. This is a deliberate design requiring an understanding of how the OS distributes datagrams and how per-flow state is maintained.

Do not simply spawn many threads reading one socket and assume load balances evenly or order stays intact. Measure throughput, queue drops, CPU, latency, and datagram distribution per worker on your deployment OS.

## 5. Multiple writers on a UDP socket

### 5.1. Each send is an independent datagram

With UDP, a successful send typically transmits one datagram as a single unit. If two tasks call `sendto()` concurrently, each call's datagram retains its own boundary; data from two sends is not merged into a single datagram at the UDP layer.

However, arrival order at the peer is not guaranteed. Scheduling, network paths, routing, and queues can deliver datagrams in a different order than tasks created them. UDP also does not guarantee datagram delivery.

### 5.2. Application data still needs correlation

If multiple tasks send datagrams to the same peer, the receiver needs to know which message or request each datagram belongs to. Payloads can include fields such as:

- Message ID or request ID.
- Client/session ID if the protocol has logical sessions.
- Application sequence number if loss or reordering must be detected.
- Timestamp or deadline if messages expire.
- Header version and length for compatible parsing.

UDP provides no ACK, sequence numbers, or retransmission at the transport layer. If the application needs those features, it must design them or choose a more suitable protocol.

### 5.3. Avoid unintentionally splitting one UDP message across multiple sends

If an application message must be a single datagram, encode the entire message into one buffer and make a single `sendto()`/`send()` call. Never send header and body in two separate calls expecting the receiver to stitch them together; two sends produce two independent datagrams.

If a large message must be split across multiple datagrams, design chunk IDs, chunk ordering, total length, and reassembly/timeout policies. Each chunk must be self-describing enough for the receiver to identify which message it belongs to.

## 6. Buffer synchronization and data ownership

### 6.1. Do not modify a buffer while I/O still uses it

In some asynchronous APIs, the application passes a buffer to a send operation and receives a completion callback later. The buffer must remain alive and unmodified until the API confirms completion or confirms data was copied per the API contract.

Bug example:

```text
Task A: submit async send(buffer_A)
Task B: reuse buffer_A for a new message before completion
Kernel/runtime: still reading bytes from buffer_A
```

The peer may receive mid-flight mutated data, or the runtime may exhibit undefined behavior under the API. Fixes include allocating a separate buffer per operation, transferring buffer ownership until the completion callback, or copying payloads before submission.

### 6.2. Immutable messages and ownership transfer

An easy-to-reason-about model forbids the producer from mutating a message after creation. The producer transfers message ownership into the queue; the consumer retrieves the message and frees it once processing/sending finishes.

```text
Producer creates immutable message
          |
          v
bounded queue (queue owns message)
          |
          v
socket writer pulls message
          |
          v
send completes -> release buffer
```

If using a buffer pool to cut allocations, enforce a rule returning buffers to the pool only after I/O completion. Never return a buffer to the pool right after submitting an async operation.

### 6.3. Data races in shared data structures

Beyond the socket itself, multiple tasks may concurrently update parser state, sequence counters, pending-request maps, or statistics. Without proper synchronization, the application can suffer data races, lost updates, or torn reads.

Pick an explicit strategy for each structure:

- Single owner updating state.
- Mutex/read-write lock guarding shared access regions.
- Queues passing messages between owners.
- Atomics for simple counters when semantics match.

Never substitute atomics for a mutex over a multi-field structure requiring consistent updates.

## 7. Socket lifecycle management and cancellation

### 7.1. Closing a socket while other tasks are using it

If one thread calls `close()` while another thread is blocked in `recv()` or sending, behavior depends on the API and OS. The blocked operation may wake with an error, be cancelled, or behave differently depending on the handle/file descriptor model. File descriptor reuse after close can even cause severe bugs if other code accidentally operates on a newly opened descriptor with the same number.

Applications need an explicit shutdown flow:

1. Mark the connection as stopping so it accepts no new work.
2. Stop producers or reject new messages.
3. Cancel/wake pending I/O using the platform-appropriate cancellation mechanism.
4. Wait for readers/writers and callbacks to complete or exit cleanly.
5. Close the socket exactly once when no active owner remains.
6. Release buffers and related state once asynchronous operations finish.

### 7.2. TCP half-close

TCP supports closing one direction independently using `shutdown()` (such as `SHUT_WR` on POSIX). One side can stop sending while continuing to receive data. This differs from closing the entire socket.

If multiple tasks share a connection, one owner must decide when half-close is allowed. One task should not shut down the send direction just because its own work finished while other tasks still need to send responses.

### 7.3. Cancellation in async I/O

In an event loop or async runtime, task cancellation must coordinate with socket state. Cancelling a coroutine awaiting a read does not automatically mean closing the entire socket; however, cancelling a writer mid-frame can leave a partial frame on the TCP stream if the connection stays open.

A safe option lets the writer own the entire frame-writing process and accept cancellation only at message boundaries. If an error makes it impossible to know how much of a frame was sent, mark the connection broken and do not send new frames on that stream.

## 8. I/O organization patterns

### 8.1. One reader and one writer per TCP connection

This is a simple, easy-to-verify model:

```text
                +--------------------+
Network <-----> | TCP socket          |
                +---------+----------+
                          |
                 +--------+--------+
                 |                 |
             reader             writer
                 |                 ^
                 v                 |
          input/parser       output queue
                 |                 ^
                 v                 |
             worker tasks ----------+
```

The single reader holds parser state and emits complete messages. Workers process business logic. The single writer serializes frames, handles partial writes, and sends. This pattern reduces the need for direct locking around the socket.

### 8.2. Actor owning the socket

Each connection can be modeled as an actor or an object with a mailbox. Tasks send commands into the mailbox; the single actor reads, writes, and updates socket state.

Advantages:

- Single place managing socket lifecycle.
- No multiple parsers reading the same stream.
- Command ordering can be controlled inside the mailbox.
- Timeouts, retries, closing, and telemetry share a single enforcement point.

The drawback is that the actor must manage backpressure and avoid letting a long-running message block the entire connection. Heavy tasks should be offloaded to workers that post results back to the actor.

### 8.3. Event loop and non-blocking I/O

An event loop can manage many sockets on one thread using readiness notifications or completion mechanisms. Each socket still needs explicit state: input buffer, output queue, parser state, and closing status.

An event loop prevents multiple threads from racing on reads/writes to the same socket, yet it does not make application logic safe if callbacks share state or buffers without clear ownership. Callbacks must not hold the event loop too long; CPU-bound work should move to workers.

### 8.4. When are multiple readers or writers needed?

Multiple readers/writers can be used when the platform and protocol support it, workloads have been measured, and the application enforces clear distribution rules. For instance, a UDP server using `SO_REUSEPORT` with independent receive sockets or a flow-sharded worker architecture.

For a single TCP stream, multiple readers usually complicate parsing and byte ordering. Multiple writers require a frame serialization mechanism. Before increasing I/O tasks, identify whether the bottleneck is message-processing CPU, network speed, lock contention, or socket I/O.

## 9. Backpressure and queue limits

### 9.1. Unbounded queues cause memory growth

If the reader receives data faster than workers process it, the input queue grows. If producers generate messages faster than the writer sends them, the output queue grows. Unbounded queues can expand memory until the process is impacted.

Bounded queues surface pressure explicitly:

- Producers wait until space opens.
- Producers receive a `queue full` error and decide whether to retry or reject.
- Messages can be dropped if newer updates supersede stale ones.
- Connections can be closed if peers violate protocol limits or send too fast.

Pick policies matching data semantics. Never arbitrarily drop transactional messages requiring reliability.

### 9.2. Separating application backpressure from TCP flow control

TCP flow control uses the receive window to protect the receiver's buffer; congestion control caps load on the network. Internal application queues are a separate layer.

If the application reads TCP fast while workers process slowly, the kernel receive buffer empties promptly because the reader keeps draining, while the application queue grows. TCP may not advertise a Zero Window because the socket reader is still consuming bytes. Therefore, bound queues and propagate backpressure to readers/producers when appropriate.

With UDP, there is no built-in receive window or retransmission. If application queues fill or kernel queues overflow, datagrams get dropped; the application must measure and define handling policies.

## 10. Concurrent request/response over one connection

### 10.1. Correlation IDs

One TCP connection can carry multiple in-flight requests if the application protocol supports multiplexing. Each request needs a unique ID so responses match the right caller.

Example application header:

```text
+------------+------------+--------------+----------------+
| Length (4) | Request ID | Message type | Payload        |
+------------+------------+--------------+----------------+
```

The reader parses frames and extracts the Request ID. A `pending_requests` map maps IDs to waiting futures/promises. When a response arrives, the reader looks up the ID and completes the matching future.

### 10.2. Do not rely on completion order

The server may finish a later request before an earlier one. If the protocol allows out-of-order responses, correlation IDs let clients match results accurately. If the protocol requires ordered responses, the server needs a response ordering queue or appropriate serialization mechanism.

### 10.3. Avoiding races in the pending map

When multiple tasks concurrently insert, remove, or time out requests, the pending map must be guarded by a mutex or owned solely by one event loop/actor. When a response arrives right as a timeout triggers, enforce a rule so only one side completes the future and frees state.

A common workflow:

1. Generate a unique Request ID.
2. Register the future in the pending map before sending the request.
3. Enqueue the frame into the output queue.
4. Reader receives the response, parses the ID, and removes the corresponding future.
5. Timeout/cancellation removes the entry atomically.
6. Late responses whose ID is no longer in the map follow policy, usually discard or log.

## 11. Python example: one reader, multiple workers, one writer

The snippet below illustrates the structure. It assumes TCP frames use a 4-byte length header, blocking sockets, and independent worker processing. Production code must add timeout limits, shutdown coordination, error handling, and message size limits.

```python
import queue
import socket
import struct
import threading

MAX_FRAME = 1_000_000
STOP = object()

def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("peer closed during frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)

def reader_loop(sock, input_queue):
    while True:
        header = recv_exact(sock, 4)
        (length,) = struct.unpack("!I", header)
        if length > MAX_FRAME:
            raise ValueError("frame too large")
        payload = recv_exact(sock, length)
        input_queue.put(payload)  # bounded queue applies backpressure

def worker_loop(input_queue, output_queue):
    while True:
        message = input_queue.get()
        try:
            if message is STOP:
                return
            response = handle_message(message)
            output_queue.put(response)
        finally:
            input_queue.task_done()

def writer_loop(sock, output_queue):
    while True:
        payload = output_queue.get()
        try:
            if payload is STOP:
                return
            frame = struct.pack("!I", len(payload)) + payload
            sock.sendall(frame)
        finally:
            output_queue.task_done()

input_queue = queue.Queue(maxsize=256)
output_queue = queue.Queue(maxsize=256)
```

In this example, only `reader_loop` calls `recv()` and only `writer_loop` calls `sendall()` on the connection. Queues are bounded to prevent unbounded memory growth. `handle_message()` represents application logic to be defined; if processing order must be preserved, use a single worker or key-partition messages.

Note: when the reader hits EOF or an error, the system needs a coordinated shutdown signal for workers and the writer. Do not simply push sentinels and close the socket immediately if responses still need to flush. Shutdown must coordinate across queues, threads, and the socket owner.

## 12. Diagnosing race conditions and ordering bugs

### 12.1. Logs need IDs and order

To investigate, logs should include:

- Connection ID or local/remote address tuple.
- Task/thread/worker ID.
- Message ID, request ID, or application sequence number.
- Timestamps for receive, enqueue, processing start, completion, and response send.
- Bytes read/written, offsets, and partial I/O status.
- Timeout, cancellation, shutdown, and socket error events.
- Queue depth and dropped/rejected message counts.

These fields distinguish out-of-order network arrival from out-of-order processing completion.

### 12.2. Wireshark and tcpdump

For TCP, Wireshark displays byte sequences, ACKs, payload lengths, retransmissions, FIN/RST, and TCP streams. Useful filters:

```text
tcp.stream eq 0
tcp.len > 0
tcp.analysis.retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

For UDP:

```text
udp
udp.length > 0
```

Packet captures show packets and bytes appearing at the observation point. They do not directly show which task called `recv()` or `send()`, or which worker processed a message. Correlate timestamps and message IDs in application logs.

### 12.3. Operating system tools

Linux:

```bash
ss -tin
ss -u -a -m
```

Windows:

```powershell
Get-NetTCPConnection
netstat -ano
```

These commands show connections, socket states, and platform-specific memory/statistics details. They do not replace application-level ownership and queue logs.

### 12.4. Investigation checklist

1. Identify how many tasks read from and write to the same socket.
2. Check whether parser state has a single owner or is shared.
3. Verify TCP frames are serialized completely, even when `send()` writes partially.
4. For UDP, trace which worker receives each datagram and whether ordering is required.
5. Check whether buffers are reused before I/O completes.
6. Check for races among `close()`, `shutdown()`, cancellation, and pending operations.
7. Measure queue depth, wait time, drop counts, and processing latency.
8. Cross-reference message ID logs with packet captures to separate network order from processing order.
9. Generate controlled concurrent load and verify correctness before scaling workers or changing architecture.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Multiple threads sharing a socket makes app data automatically safe | The kernel manages I/O; the application must still protect framing, ordering, state, and buffers. |
| Two TCP `recv()` calls each receive one message | TCP is a byte stream; each call can grab an arbitrary slice of the stream. |
| Two TCP `send()` calls never interleave | TCP does not preserve `send()` boundaries; serialize complete frames in the application. |
| A mutex around each individual `send()` call is enough | If a frame needs multiple writes, hold the lock across the whole frame or use one writer. |
| Multiple UDP readers split a single datagram among them | Each receive grabs one whole datagram; readers compete for different datagrams. |
| UDP preserves worker processing order | Datagrams can be dispatched or finish processing out of order; use sequences/correlation if required. |
| A single reader guarantees workers complete in order | Parallel workers can finish out of arrival order. |
| Buffers can be modified right after submitting async send | Reuse only after the API confirms the buffer is no longer in use. |
| Closing a socket from any task is safe | A single owner and clear shutdown/cancellation sequence are required. |
| Infinitely large queues prevent data loss | Unbounded queues exhaust memory; use bounded queues and backpressure. |

## 14. Self-check

**Scenario 1:** Can two threads calling `recv()` concurrently on one TCP socket reliably receive two separate complete messages?

**Hint:** There is no such guarantee. Each call pulls an arbitrary slice of the waiting byte stream; TCP does not preserve message boundaries. Use one reader and a shared parser.

**Scenario 2:** Two tasks concurrently send TCP frames made of headers and bodies across multiple `send()` calls. Where must locking occur?

**Hint:** Hold the mutex across the entire frame transmission, including all partial writes; or push frames into an output queue drained by a single writer.

**Scenario 3:** Two workers receive datagrams from the same UDP socket. Can one datagram be split between both workers?

**Hint:** No. One receive operation retrieves one datagram; workers compete for datagrams from the queue. Worker processing order still needs management if business logic requires it.

**Scenario 4:** An async send is in flight, yet the producer mutates the buffer before the completion callback. What is the risk?

**Hint:** The runtime/kernel may still be reading the buffer; the peer could receive mutated bytes. Retain ownership until completion or copy the buffer.

**Scenario 5:** A single TCP reader dispatches messages to three workers; responses finish in order 2, 3, 1. Did TCP reorder bytes?

**Hint:** Not necessarily. TCP may have delivered bytes in order while workers finished at different times. Use correlation IDs or serialization if response ordering is required.

## Conclusion

Sharing a socket across multiple tasks requires clear rules for readers, writers, messages, buffers, and connection lifecycles. With TCP, one reader lets the parser see the byte stream in a single order; one writer or a mutex spanning entire frames prevents bytes of different messages from interleaving. With UDP, each send/receive preserves datagram boundaries, yet multiple readers still contend on queues and processing order is not guaranteed. Bounded queues, ownership transfer, correlation IDs, and shutdown workflows keep concurrency under control. When parallelizing, dispatch messages only after a socket-owning component receives and frames them, and measure backpressure and ordering with telemetry.
