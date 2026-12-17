# Inter-Process Communication via Data Channels or Shared Memory

When software is split into multiple processes, those processes typically need to exchange data and coordinate work. One process may send requests to another, receive results, signal events, or jointly access a data region. These mechanisms are collectively called **Inter-Process Communication (IPC)**.

Two common organizational groups are **exchanging data over a communication channel** and **sharing a memory region**. A communication channel typically transfers data through a send/receive interface; shared memory allows multiple processes to access the same data region, yet requires synchronization mechanisms to avoid inconsistent reads/writes.

This lesson belongs to the **Processes** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this lesson refers to the runtime of programs and software in general, not tied to a single programming language. Illustrative APIs may differ across operating systems; what matters is understanding exchange models, data ownership, synchronization, and error handling.

## 1. Why do processes need to communicate?

On operating systems with process management, each process typically has its own virtual address space. This isolation mechanism limits one process from directly reading or writing another process's private memory. In return, if they need to coordinate, the system must provide a controlled way to exchange data.

Common scenarios:

- A UI process sends requests to a background processing process.
- A service receives data and dispatches jobs to workers.
- Multiple components read a shared cache or state table.
- A controller process launches a child process and collects results.
- A program isolates sensitive processing into a separate process to restrict permissions.
- Services on the same machine or across different machines exchange messages.

IPC lets components remain **separated in lifecycle or execution permissions** while still cooperating. Splitting into multiple processes also has costs: data transfer, synchronization, connection management, handling dead processes, and more complex state observability.

## 2. Two basic models: sending data over channels and sharing memory

### 2.1. Data channels (message/data channel)

With the channel model, one process writes or sends data into a communication mechanism; another process reads or receives data from that mechanism. The system may copy data, manage buffers, store messages in a queue, or transmit data over sockets.

Characteristics:

- Both sides communicate via a send/receive or read/write interface.
- A channel can be unidirectional or bidirectional.
- Data may be organized as a byte stream, records, or distinct messages.
- The mechanism may live in the kernel, system libraries, a broker, or an intermediary program.
- Receiving data often produces a separate copy or buffer on the receiving side, though details depend on the mechanism.

### 2.2. Shared memory

With the shared memory model, the operating system or platform creates a memory region that can be mapped into the address spaces of multiple processes. Processes read and write that region according to a shared protocol.

Characteristics:

- Data can be accessed directly through the mapped memory region, avoiding resending the entire payload through a channel on every access.
- Processes must agree on data layout, state markers, and ownership rules.
- Synchronization is required to avoid reading partially written data or overwriting each other's state.
- The memory region's lifecycle can be independent of any single process; you must define who creates, opens, closes, and destroys it.

### 2.3. Comparison diagram

```mermaid
flowchart LR
    subgraph CH["Exchange via channel"]
        A1["Process A"] -->|"Send data"| Q["Channel / buffer / queue"]
        Q -->|"Receive data"| B1["Process B"]
    end
    subgraph SH["Shared memory"]
        A2["Process A"] <-->|"Read / write per protocol"| M["Shared memory region"]
        B2["Process B"] <-->|"Read / write per protocol"| M
        S["Synchronization mechanism"] -.-> M
    end
```

Neither model is universally better. Data channels typically encapsulate communication boundaries cleanly; shared memory can be efficient for large data volumes or frequent access, yet demands more careful synchronization protocols and lifecycle management.

## 3. Common types of communication channels

| Mechanism | Data model | Typical scope | Strengths | Caveats |
| --- | --- | --- | --- | --- |
| **Anonymous pipe** | Ordered byte stream | Typically between parent/child processes or transferred handles | Simple, well-suited for pipelines | Usually unidirectional; requires application-level framing if data has records |
| **Named pipe / FIFO** | Byte stream or platform pipe mechanism | Can work between unrelated processes on the same machine | Has a name/access point for independent processes to connect | Access permissions, opening modes, and behavior when the peer closes depend on OS |
| **Message queue** | Framed messages | Usually on the same machine; some systems support broader scope | Preserves message boundaries; may support queuing and priorities | Size limits, capacity, ordering, and queue-full policies |
| **Local socket** | Byte stream or datagrams | Between processes on the same machine | Flexible communication interface; can support bidirectional communication | Requires managing connections, permissions, timeouts, and data protocols |
| **Network socket** | Byte stream or datagrams over network | Same machine or across machines | Scales out to distributed systems | Network errors, latency, disconnects, authentication, and encryption |
| **Signal / notification** | Small event notification | Usually within OS or process scope | Signals events or control requests | Unsuitable for large payloads; must follow signal-handling rules |

### 3.1. Pipes and FIFOs

Pipes typically provide a byte stream. The writer pushes bytes in; the reader pulls bytes out in the order guaranteed by the mechanism. A pipe does not necessarily know whether the data represents a business message.

For example, process A sends:

```text
ORDER 1001\n
ORDER 1002\n
```

Process B must determine line boundaries or record formats itself. A single read may receive part of a message, one message, or multiple messages at once; the program must not assume every read corresponds to exactly one write.

When no writers remain, reader behavior (such as returning EOF) depends on the pipe type and platform. If a process keeps a write-end handle open unexpectedly, the reading process may wait indefinitely without receiving EOF. Thus, **closing unused pipe ends** is a key part of lifecycle management.

### 3.2. Message queues

Message queues preserve discrete message units. The sender places a message into the queue; the receiver pulls a message according to system policy.

Advantages include clear data boundaries, optional classification by type or priority, and decoupling send time from receive time. However, queues have bounded capacity. When full, a send operation may block, fail, or require handling per a specific policy.

A queue does not automatically solve every business problem: a message can be received yet the process dies before finishing processing; if the system supports acknowledgments and redelivery, the application must still design idempotent handling.

### 3.3. Sockets

A socket is a communication endpoint provided by the operating system or environment. Local sockets let processes on the same machine exchange data without traversing a physical network; network sockets allow communication over network protocols.

With stream sockets, sender and receiver see a byte stream; send boundaries are not preserved as distinct messages. The application needs a framing protocol, such as payload length, delimiters, or frame headers. With datagrams, each packet has its own boundary yet may face size limits and packet loss/duplication depending on the protocol.

Socket communication must handle cases such as connection refused, peer closing connection, timeouts, partial reads/writes, send/receive errors, and authenticating the remote peer.

## 4. Shared memory: sharing data directly

Shared memory is typically used when processes need to access a large data region or update state frequently. Rather than sending every payload over a message channel, both map the same memory region and use offsets or agreed data structures.

### 4.1. General workflow

1. A process or management component creates a shared memory region with appropriate size and permissions.
2. Authorized processes open or receive a handle to that region.
3. Each process maps the region into its own address space; virtual addresses may differ across processes.
4. Processes access data via relative offsets or compatible structures.
5. Synchronization is used to publish new data, protect update regions, and coordinate read/write access.
6. When no longer needed, the memory region is unmapped and destroyed per ownership rules.

### 4.2. Same physical region, different virtual addresses

Suppose a shared memory region has a data offset of `0x100`. Process A maps the region at virtual address `0x50000000`, while process B maps the same region at `0x70000000`.

| Process | Virtual mapping base | Offset | Virtual address to access |
| --- | --- | --- | --- |
| A | `0x50000000` | `0x100` | `0x50000100` |
| B | `0x70000000` | `0x100` | `0x70000100` |

Both processes access **the exact same logical location in the shared region**, even though their virtual addresses differ. Therefore, do not store an absolute virtual pointer from process A into shared memory and assume process B can use that value directly. Instead, store relative offsets from the start of the region and let each process compute its own virtual address.

This is a core principle when designing shared memory data structures that may be mapped at different base addresses.

### 4.3. Data layout must have a shared contract

Processes jointly accessing a memory region must agree on:

- Structure version and size.
- Alignment, integer representation, and byte order if exchanging across different architectures.
- Representation of strings and variable-length payloads.
- Storing offsets instead of process pointers when mapping bases differ.
- Slot/buffer states: empty, writing, ready, reading, consumed.
- Handling cases where a process dies mid-update.

Do not assume every language data type or runtime object can be placed directly into shared memory. An object containing pointers into a private heap, internal handles, or incompatible lock state may be unusable from another process.

## 5. Synchronization: ensuring data is observed consistently

Communication channels usually encapsulate send/receive through system calls or libraries. Shared memory lets processes read/write the region together, yet **seeing the same data region does not automatically make operations safe**.

### 5.1. Race conditions

Suppose A updates two fields:

```text
balance = 100
version = 8
```

While A is updating, B reads `balance = 100` yet `version = 7`. B has observed an invalid intermediate state according to the application's protocol. This is a race condition caused by missing synchronization or data-publication rules.

### 5.2. Mutexes and semaphores

- **Mutex:** protects critical sections: at any moment only the lock owner enters the protected region, per the primitive's rules.
- **Semaphore:** represents a count of access permits or available events/resources; can be used to wake the receiver when data arrives.
- **Condition variable / event:** allows a process to wait until a condition changes, usually combined with a mutex or appropriate synchronization mechanism.
- **Atomic operation:** provides indivisible read/write/update operations per platform guarantees; proper memory ordering must be chosen when synchronizing data.

Inter-process primitives must be configured and implemented for cross-process use; not every ordinary mutex is automatically shareable across processes. A lock living solely in one process's private memory cannot protect shared memory for another process.

### 5.3. Producer-consumer example with shared memory

A memory region can hold a ring buffer consisting of multiple slots. The producer writes a payload into an unused slot, then publishes the slot as ready. The consumer awaits a signal, reads the published slot, and marks the slot as consumed.

```mermaid
sequenceDiagram
    participant P as Producer (Process A)
    participant M as Shared ring buffer
    participant C as Consumer (Process B)
    P->>M: Check free slot via lock/atomic
    P->>M: Write payload into slot
    P->>M: Publish READY state
    P-->>C: Signal data available (semaphore/event)
    C->>M: Wait and check READY slot
    C->>M: Read payload
    C->>M: Mark slot FREE
    C-->>P: Signal free space
```

The critical ordering is **write data first, then publish ready status** using a synchronization mechanism that guarantees visibility ordering. If the consumer sees the READY flag before the payload is fully published, it may read stale or partial data.

## 6. Comparing data channels and shared memory

| Criterion | Data channel | Shared memory |
| --- | --- | --- |
| Model | Send/receive or read/write over a communication point | Multiple processes access the same memory region |
| Data boundaries | Can be a byte stream or distinct messages depending on mechanism | Defined by memory layout and protocol |
| Data copying | Typically involves copying or intermediate buffers; some optimizations reduce copies | Can avoid copying payloads across processes once mapped |
| Synchronization | Partially built into send/receive, yet still needs application protocol | Application must explicitly design synchronization |
| Performance | Depends on message size, syscalls, buffers, and load | Can be efficient for large data/high frequency; synchronization and cache contention can be costly |
| Isolation | Send/receive boundary helps encapsulate data | A process with write access can corrupt shared data |
| Observability | Easy to log messages, counts, and send/receive errors | Requires custom tools/metadata to inspect buffer state |
| Lifecycle | Endpoints, connections, queues, or pipes to manage | Memory regions, handles, mappings, and locks to manage |
| Best fit | Request/event communication, moderate payloads, component isolation | Sharing large datasets, repeated access, low-latency requirements |

Do not choose shared memory merely to be "faster". If the data protocol is complex, exchanges are infrequent, or synchronization is hard, development costs and operational bugs may outweigh the benefits. A bounded message queue can be far easier to maintain.

## 7. Message protocols: format, versioning, and reliability

Even when using pipes, sockets, or message queues, both parties still need a **data protocol**.

A message frame may include:

```text
+----------------+----------------+--------------------+
| Version        | Message type   | Payload length     |
+----------------+----------------+--------------------+
| Correlation ID | Flags          | Payload bytes      |
+----------------+----------------+--------------------+
```

Commonly useful fields:

- **Version:** identifies schema/protocol version.
- **Message type:** kind of request, response, or event.
- **Length:** payload length so the receiver knows when it has read enough.
- **Correlation ID:** links a response back to the original request.
- **Flags/status:** state, options, errors, or priority level.
- **Payload:** business data encoded per an agreed schema.

### 7.1. Byte streams do not preserve message boundaries

With pipes or stream sockets, one send may arrive across multiple reads, or multiple sends may arrive in a single read. The receiver needs a buffer and frame parser:

1. Read the full header.
2. Verify the length falls within allowed limits.
3. Read the full payload according to the declared length.
4. Validate version, message type, and data.
5. Dispatch the complete message to the handler.

Never allocate memory based on an unvalidated length field, as a buggy or malicious sender could request an excessively large size.

### 7.2. Successful send does not mean successful processing

A successful send call usually confirms only that data was accepted by one layer of the channel. It does not prove that the receiving process read, processed, or durably stored the data.

If the business flow needs confirmation, the protocol should include explicit responses, such as:

- **Received:** receiver received the message.
- **Accepted:** receiver accepted responsibility to process it.
- **Completed:** work finished per contract.
- **Failed:** work failed, with an appropriate error code.

These confirmation levels carry different meanings. When a connection drops after the receiver completes work yet before the sender gets the response, the sender cannot be sure whether the work occurred. Unique request IDs and idempotency mechanisms handle retransmissions safely.

### 7.3. Ordering, duplicate delivery, and message loss

Guarantees depend on the mechanism:

- Pipe streams preserve byte order within the stream per platform rules, yet the application still needs framing.
- Message queues can guarantee order within a given scope; multiple consumers or partitions can alter global order.
- Datagrams can be lost, duplicated, or arrive out of order.
- Shared memory has no automatic "message delivery"; the application must manage slot state and synchronization.

Do not label every mechanism "exactly once". Achieving business semantics close to exactly-once typically requires combining unique identifiers, durable processing state, transactions, or deduplication. A single transport channel does not solve the entire problem.

## 8. Lifecycle, failures, and process recovery

IPC must account for a party terminating unexpectedly:

| Scenario | Data channel | Shared memory |
| --- | --- | --- |
| Sender process dies | May close endpoint, EOF, write error, or lost connection | Written data may remain, yet slot state may be incomplete |
| Receiver process dies | Channel may fill up or lose reader; sends may fail | Producer may not know whether a slot was consumed |
| Process dies mid-write | May leave an incomplete message depending on protocol | May leave data region and status flags inconsistent |
| Both restart together | Needs rules to recreate endpoints and handle existing data | Needs rules for stale memory regions, versions, and state recovery |

### 8.1. Endpoint lifecycle management

For pipes/sockets/queues, specify:

- Who creates the endpoint and who is permitted to connect.
- When the endpoint is advertised to other processes.
- Who closes the read/write ends or sockets.
- What happens when the peer closes or loses connection.
- Whether reconnecting, recreating queues, or draining leftover messages is needed.

Failing to close endpoints properly can leave the other side waiting forever, missing EOF, or holding OS resources longer than expected.

### 8.2. Shared memory recovery

For shared memory, specify:

- Which process creates and owns the memory region.
- How region version and size are identified.
- How to handle owner termination.
- Whether inter-process locks support owner-dead/robust recovery states.
- How to detect and repair a slot left mid-write.
- When deleting the region is permitted and how to avoid deleting while another process still uses it.

A robust locking mechanism can help the next process detect that the previous owner died, yet the application must still recover whatever state the data was left in. Reacquiring a lock does not automatically make a half-written payload valid.

### 8.3. Timeouts and cancellation

Every IPC operation may need a timeout: connect, send, receive, lock wait, or event wait. A timeout does not mean the peer died; it only indicates the operation did not finish within the allotted interval. Appropriate status checks or retry policies are needed.

When canceling a pending request, determine whether the message was already sent/accepted. If unknown, the sender may need to query status by correlation ID before retrying to avoid duplicate side effects.

## 9. Security and access permissions

IPC creates an access surface between components. Consider:

- **Peer authentication:** does the connecting process have the expected identity?
- **Authorization:** what request types or read/write regions is the peer allowed?
- **Endpoint permissions:** do socket files, named pipes, queues, and shared memory have appropriate permissions?
- **Data validation:** length, schema, message type, and parameters must be validated.
- **Resource limits:** cap payload sizes, queues, connection counts, and send rates.
- **Fault isolation:** prevent one peer from corrupting the state of multiple components.

With shared memory, any process with write permission to the shared region can corrupt data trusted by others. Separate read/write permissions if supported by the platform, define field ownership, and validate state before use.

With sockets or pipes, never trust data merely because it comes from a process on the same machine. Another user or process on the same host could attempt to connect to the endpoint if access permissions are not restricted.

## 10. End-to-end example: order-intake service and processing worker

Suppose software is split into two processes:

- **API process:** receives external requests, validates them, and creates jobs.
- **Worker process:** pulls jobs, validates them, and writes orders to the data store.

### 10.1. Using a message queue

The API sends a `CreateOrder` message to the queue. The worker pulls the message, processes it, and sends a result or writes completion status to a response channel.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API process
    participant Q as Message queue
    participant W as Worker process
    participant D as Database
    C->>A: Send create-order request
    A->>A: Authenticate and validate input
    A->>Q: Enqueue CreateOrder
    Q-->>A: Acknowledge per queue contract
    A-->>C: Return request ID / accepted status
    W->>Q: Receive job
    W->>D: Write order using idempotency key
    D-->>W: Commit result
    W->>Q: Acknowledge completion / update status
```

The API can reply "request received" before the order is finished writing. The interface must distinguish **accepted** from **completed**. If the worker dies after writing data yet before acknowledging the queue, the message may be redelivered; the write operation must be idempotent or have duplicate detection.

### 10.2. Using shared memory for frequent data exchanges

If two processes on the same machine need to process a large data stream, they can use a ring buffer in shared memory:

- The API process writes the payload into a free slot.
- Once finished writing, it publishes the slot and signals a semaphore/event.
- The worker wakes up, inspects the slot, reads the data, and marks the slot consumed.
- When space opens up, the worker signals back so the producer continues.

This model can reduce payload copy overhead, yet requires a slot protocol, synchronization, structure versioning, and recovery if a process dies mid-operation.

### 10.3. Which model to choose?

| Condition | Queue/channel | Shared memory |
| --- | --- | --- |
| Work consists of independent messages, moderate payloads | Natural fit | Likely overly complex |
| Needs queuing and redelivery after worker failure | Durable queue fits better if platform supports it | Must build persistence/recovery yourself |
| Large data, continuous access on the same machine | Can incur high copy overhead | Can fit well if synchronization is well designed |
| Needs component isolation and easy observability | Explicit message protocol | Requires extra tools to inspect memory state |
| Needs communication across multiple machines | Sockets/brokers | Shared memory does not work directly across independent machines |

No single choice fits every system. They can be combined: a message queue coordinates work, while shared memory exchanges large payloads on the same machine. When combining them, define who owns the payload and when the memory region may be reused.

## 11. Diagnosing IPC failures

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Receiver gets no data | Wrong endpoint, not connected, empty queue, sender did not flush/send | Check connection state, message counts, permissions, and send logs |
| Sender blocks | Pipe/queue full, peer not reading, socket congested | Check buffer capacity, consumer speed, timeouts, and backpressure |
| Receiver reads incomplete or misframed data | Assumed one read equals one message, framing bug | Check buffer handling, length, delimiters, and parser state |
| Shared memory data inconsistent | Race condition, memory ordering, slot published out of order | Inspect producer-consumer protocol and synchronization primitives |
| Waiting on lock forever | Deadlock or dead owner | Track lock owner, lock ordering, robust mutexes, and timeouts |
| Jobs processed twice | Retry after lost response, ambiguous acknowledgment | Check correlation/idempotency keys and commit state |
| IPC fails after one process restarts | Stale endpoint or shared state, incompatible versions | Check handshake, version, cleanup, and reinitialization |
| High CPU when idle | Polling too aggressively or busy waiting | Check polling frequency and switch to proper blocking waits |

Diagnostic procedure:

1. Identify which two processes communicate, their send/receive roles, and the IPC mechanism used.
2. Verify endpoints, permissions, connection status, and handle lifecycles.
3. Verify framing/schema or shared memory layout and version.
4. Verify synchronization, data publication order, locks, and owner status.
5. Measure queue depth, wait times, producer/consumer rates, and timeouts.
6. Reproduce a kill or restart of either side mid-send, mid-write, mid-read, and mid-ack.
7. Verify business outcomes, not merely that the IPC call returned success.

## 12. Common points of confusion

**"IPC is only message passing."** Incorrect. IPC also includes shared memory, signals, synchronization, handle passing, and other coordination mechanisms.

**"Shared memory is fast so it does not need locks."** Incorrect. Shared access reduces some copy costs, yet requires synchronization and publication rules to avoid race conditions.

**"Every write corresponds to one read."** Incorrect for byte streams such as pipes or stream sockets. The receiver must handle framing and partial reads.

**"Successful send means processing succeeded."** Incorrect. Sent, received, accepted, and completed are distinct states.

**"Pointer addresses in shared memory work the same in every process."** Incorrect. Regions can map at different virtual addresses; relative offsets are generally appropriate instead of absolute pointers.

**"Same machine means authentication is unnecessary."** Incorrect. Other processes or users on the same machine can still access an endpoint if permissions are unrestricted.

**"Queues guarantee exactly-once."** Cannot be assumed. Delivery guarantees depend on the system; business effects require unique IDs, acknowledgments, and idempotent handling.

## 13. Self-check

**Question 1.** Two processes need to exchange a small structured message and do not need continuous shared state. Which model should be considered?

**Answer:** Pipe, message queue, or socket depending on message boundary, scope, durability, and connection requirements. A message channel generally makes the protocol clearer than shared memory in this case.

**Question 2.** Why does shared memory still need semaphores or other synchronization mechanisms?

**Answer:** Because multiple processes can read/write concurrently. Synchronization ensures publication ordering, region ownership, and prevents reading partially updated state.

**Question 3.** Process A sends 100 bytes over a stream socket in a single send. Is process B guaranteed to receive all 100 bytes in a single read?

**Answer:** No. Streams do not preserve send boundaries; B must loop reading until the required bytes arrive per the protocol or until connection close/error is detected.

**Question 4.** Two processes map the same shared memory at two different virtual addresses. Can they still access the data together?

**Answer:** Yes, provided they use shared offsets/layout and proper mapping. The virtual addresses differ yet still refer to the shared memory region.

**Question 5.** A worker wrote an order successfully yet died before acknowledging the queue. What can happen?

**Answer:** The queue may redeliver the message, leading to duplicate processing. An idempotency key, transaction, or mechanism to detect already-completed requests is needed.

**Question 6.** A process keeps a pipe's write end open even though it sends no more data. Why might the reading process fail to receive EOF?

**Answer:** Because the system still sees an open write end. EOF usually occurs only after all relevant write ends are closed and remaining buffered data has been read.

**Key takeaways:** **Data channels** allow processes to send/receive per a protocol; **shared memory** lets multiple processes access the same memory region while managing layout and synchronization themselves. Both require contracts for format, permissions, lifecycle, timeouts, errors, and recovery. Choose IPC based on data size, exchange frequency, isolation level, reliability, and operational cost of the software.
