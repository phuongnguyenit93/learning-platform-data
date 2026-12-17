# Message Passing, Channels, and Data Ownership Transfer

When multiple tasks, threads, processes, or services must coordinate, they need to exchange data and control signals. One approach is accessing shared state concurrently and synchronizing with locks or atomic operations. Another approach is **message passing**: a sender transmits data or requests to a receiver through a communication mechanism with an explicit contract.

A **channel** is a common mechanism for passing messages between execution units. It provides send and receive endpoints and can define buffering, ordering, blocking behavior, closing semantics, and handling when no receiver remains. A channel may exist inside one process, connect threads/tasks, or form part of IPC and distributed systems.

When sending data, a system must also clarify **ownership**: may the sender still use the data, may the receiver mutate or free it, is data copied or transferred, and if multiple parties read it, how is lifetime guaranteed?

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtimes Independently of Programming Languages**. Here, "runtime" refers to the runtime of programs and software in general, not belonging to a single specific language. Message passing and channels may be implemented by runtimes, libraries, operating systems, middleware, or network protocols; exact API names and semantics depend on the execution environment.

## 1. What Is Message Passing?

Message passing is a way for execution units to exchange information by sending and receiving messages across a communication boundary. A sender creates a message or reference to data and passes it to the transport mechanism. A receiver pulls the message and processes it per contract.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant C as Channel / transport
    participant R as Receiver
    S->>C: Send(message)
    C->>C: Buffer / queue / route
    C-->>R: Message available
    R->>R: Validate and process
    R-->>S: Result / acknowledgement if any
~~~

A message may carry data to process, a command requesting an action, an event announcing something happened, a control signal such as cancel/stop/flush, or metadata like identifiers, version, deadline, and correlation ID.

The core idea is that sender and receiver coordinate via a protocol. They do not need to know each other's internal memory layout.

## 2. How Does Message Passing Differ from Shared Memory?

With shared memory, multiple execution units access the same region of state. With message passing, parties exchange information through a communication point; the receiver typically processes messages according to its ownership contract.

| Criterion | Shared Memory | Message Passing |
| --- | --- | --- |
| Exchange mechanism | Reading/writing the same memory region or object. | Sending messages through a channel, queue, or transport. |
| Synchronization | Locks, atomics, transactions, or custom protocols. | Send/receive semantics, mailboxes, and message protocols. |
| Ownership | Multiple readers/writers may access concurrently. | Can transfer ownership, copy, or share immutable data. |
| Cost | Can avoid copying, though prone to contention. | May incur copying, encode/decode, and queueing costs. |
| Boundaries | Often convenient within one process or shared-memory setup. | Can span tasks, threads, processes, hosts, or services. |
| Common bugs | Data races, lost updates, lock contention. | Duplicate/lost messages, backlogs, timeouts, ordering, and wrong ownership. |

Message passing is not automatically safe. A queue may be thread-safe while the payload is still mutated externally; messages may arrive duplicated; a consumer may crash after a side effect but before acknowledging. Semantics must be defined for both the channel and the data.

## 3. What Is a Channel?

A channel is an abstraction providing a communication path with a defined data type or message contract. One party sends messages; one or more parties receive messages. A channel may maintain a queue, wake waiting receivers, or apply backpressure when unable to accept more.

~~~mermaid
flowchart LR
    A["Producer A"] --> C["Channel"]
    B["Producer B"] --> C
    C --> X["Consumer X"]
    C --> Y["Consumer Y"]
~~~

A channel can define capacity, blocking behavior, ordering, supported producer/consumer counts, close semantics, failure semantics, and ownership semantics. Not every channel provides every feature. An in-memory channel may support only a single process; a distributed broker may offer durability, acknowledgements, and retries.

## 4. Synchronous vs. Asynchronous Send and Receive

**Synchronous send/receive** usually means the call waits for a specific condition before returning, such as waiting for a receiver to accept the message or waiting for buffer space. **Asynchronous send/receive** lets the caller continue and receive outcomes later via a future, callback, event, or separate receive call.

Two questions must be kept separate:

1. Does the send operation block the caller?
2. Does message processing complete before the send call returns?

A send may return immediately once the message enters a buffer, while the consumer has not processed it yet. An async API may complete as soon as the channel accepts the message, without implying the receiver's business logic has committed.

| Behavior | Common Completion Condition | What Cannot Be Assumed |
| --- | --- | --- |
| Blocking send to buffer | Message accepted into buffer or taken by receiver. | Receiver finished processing. |
| Async send | Promise/future indicates message accepted per API. | Side effects committed. |
| Rendezvous send | Receiver shook hands/accepted message. | Receiver completed processing logic. |
| Request/reply | Response received per protocol. | All external side effects completed unless guaranteed by response. |

Always read the exact contract: does send return when queued, when received, or when processed/committed?

## 5. Unbuffered Channels and Rendezvous

An **unbuffered channel** holds no messages in a positive-capacity queue. Send and receive must meet to exchange; this is often called **rendezvous** or handoff.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant C as Unbuffered channel
    participant R as Receiver
    S->>C: Send(message)
    Note over S,C: Sender waits for receiver
    R->>C: Receive()
    C-->>R: Message transferred
    C-->>S: Send completes per handoff semantics
~~~

Advantages include no backlog accumulation in the channel, a clear coordination point at handoff, and natural backpressure. The trade-off is that senders must wait for ready receivers; throughput depends on rendezvous speed; if a receiver stalls or stops receiving, senders can block long. Rendezvous covers only message handoff—not necessarily completion of receiver processing logic.

## 6. Buffered Channels: Decoupling Send and Receive Timing

A buffered channel has a finite capacity greater than 0. A sender can send before a receiver is ready as long as buffer space remains. Receivers pull messages from the buffer when ready.

~~~mermaid
flowchart LR
    P["Producer"] -->|"send"| Q["Buffer<br/>capacity = N"]
    Q -->|"receive"| C["Consumer"]
    Q --> F["When full: sender waits or send fails"]
~~~

Buffering absorbs short-term rate mismatches between producers and consumers, reduces per-message waiting for receivers, and can increase pipeline throughput.

When full, however, the channel must block, reject, drop, or apply another policy. An oversized buffer can mask slow consumers and inflate memory footprint, message age, and latency. Capacity is part of the load and backpressure contract—not merely a performance tuning knob.

## 7. Bounded vs. Unbounded Channels

| Type | Behavior When Producer Outpaces Consumer | Advantages | Risks |
| --- | --- | --- | --- |
| **Bounded** | When full, send waits, rejects, or applies overflow policy. | Bounds memory and creates backpressure. | Producers can block or error if full state is unhandled. |
| **Unbounded** | Queue keeps growing as messages are sent. | Sends rarely block on capacity. | Backlog can grow without bound, causing memory exhaustion and high latency. |
| **Rendezvous** | No buffer; sender and receiver must meet. | Clear handoff, no queue accumulation. | Tightens timing coupling and can block senders. |

Unbounded does not mean the system has infinite processing capacity. Memory, disk, connections, CPU, and operational limits remain finite. If producers persistently outpace consumers, the backlog grows until another limit breaks.

## 8. Backpressure: Regulating Rate Between Producer and Consumer

**Backpressure** is feedback telling producers to slow down, wait, or stop generating work when downstream cannot keep up.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -->|"Processing rate / capacity"| Q
    Q -->|"Backpressure when nearly full"| P
~~~

Common policies:

- **Block:** sender waits until space opens.
- **Reject:** reject message and require caller retry or error handling.
- **Drop newest:** discard incoming message when buffer is full.
- **Drop oldest:** evict oldest queued message to retain fresher data.
- **Coalesce:** merge multiple updates into one latest message.
- **Throttle:** rate-limit the producer.
- **Load shedding:** reject a portion of work under overload.

Policy must match message semantics. Dropping occasional telemetry samples may be fine, whereas arbitrarily dropping payment instructions or critical business events is not.

In multi-queue pipelines, backpressure should propagate backward from slow stages to producers. If every stage forwards into an unbounded queue, the backlog simply shifts rather than being controlled. Track queue depth, message age, enqueue/dequeue rates, and reject/drop rates.

## 9. Single Producer, Multiple Consumers, and Message Distribution

Channels can support multiple producers or consumers. When multiple consumers read from one shared queue, standard semantics deliver each message to a single consumer for processing rather than broadcasting to everyone.

Models to distinguish:

- **Work queue / competing consumers:** each message is taken by one consumer in the group.
- **Broadcast:** each eligible subscriber receives a copy or notification.
- **Publish/subscribe:** publishers emit events to a topic; broker/channel distributes per subscription.
- **Fan-out:** one input is distributed across multiple processing branches.
- **Fan-in:** multiple sources feed into one receiver or aggregation stream.

~~~mermaid
flowchart TD
    P["Producer"]
    P --> Q["Work queue"]
    Q --> A["Consumer A"]
    Q --> B["Consumer B"]
    P --> T["Publish / topic"]
    T --> X["Subscriber X"]
    T --> Y["Subscriber Y"]
~~~

Work queues balance load without guaranteeing completion order across consumers. Broadcast delivers copies to multiple subscribers, carrying its own costs and semantics when subscribers are slow or offline.

## 10. Ordering: How Far Are Message Order Guarantees Kept?

A channel may guarantee FIFO (first-in, first-out), yet the exact scope of FIFO must be specified: within a single producer's sends, globally across producers, per partition/key, by broker arrival order, by consumer start order, or by consumer completion order.

These orders differ. A queue can dispatch messages FIFO while two consumers process concurrently and finish out of order.

~~~text
Queue order:       M1 -> M2 -> M3
Consumer start:    A(M1)  B(M2)  C(M3)
Completion order:  M2 -> M3 -> M1
~~~

If business logic requires sequential updates per entity, partition by key, use a single-writer model, or enforce version checks. Do not rely on global FIFO if the transport guarantees FIFO only per partition.

## 11. Delivery Semantics: How Many Times Can a Message Be Delivered?

Messaging systems typically describe delivery guarantees as:

- **At-most-once:** delivered zero or one time; messages can be lost if failures happen at an unfortunate moment.
- **At-least-once:** retried until acknowledged or retry limits expire; messages may be delivered multiple times.
- **Effectively-once:** the application combines idempotency, deduplication, or transactions so the business outcome equals a single execution within a defined scope.
- **Exactly-once:** refers to a very specific guarantee within a bounded protocol/system; never interpret it as ensuring every external side effect everywhere happens literally once.

~~~mermaid
sequenceDiagram
    participant B as Broker / queue
    participant C as Consumer
    participant D as Durable store
    B->>C: Deliver message M
    C->>D: Commit side effect
    D-->>C: Commit succeeds
    C--xB: Ack lost on the wire
    B->>C: Redeliver M
    Note over C,D: Consumer needs idempotency or deduplication
~~~

If a consumer commits a side effect and crashes before acknowledging, the broker can redeliver the message. Consumers must handle duplicates safely or coordinate commit and acknowledgement via an appropriate protocol.

### 11.1. Idempotency

An idempotent operation can be executed repeatedly while yielding a final business outcome equivalent to executing once, within a defined scope.

For example, instead of adding 100 points every time a message arrives, store the operation ID and apply it at most once per ID. Idempotency keys require explicit scope, retention window, and conflict handling.

## 12. Send Accepted, Received, Processed, and Committed

A major source of confusion is treating all of these stages as equivalent:

1. **Created:** message constructed on the sender side.
2. **Accepted/enqueued:** channel or broker accepts the message.
3. **Delivered/received:** consumer receives the message.
4. **Processed:** consumer executes processing logic.
5. **Committed:** results are durably persisted or side effects confirmed per contract.
6. **Acknowledged:** consumer/broker records completion per protocol.

A successful send generally proves only one of the early steps, depending on the API. It does not prove the business operation committed. When designing APIs, name outcomes explicitly—accepted, received, completed, or committed—avoiding an ambiguous `success` flag.

## 13. Request/Reply and Correlation IDs

A message may be a fire-and-forget command, an event notification, or a request expecting a reply. For request/reply, the sender attaches a correlation ID to match responses to the original request.

~~~mermaid
sequenceDiagram
    participant A as Requester
    participant C as Channel / broker
    participant B as Responder
    A->>C: Request(id=R-17)
    C->>B: Deliver request
    B->>B: Process
    B->>C: Reply(correlation_id=R-17)
    C->>A: Matching response
~~~

Request/reply designs must define timeouts, late-response handling, cancelling pending requests, duplicate responses, correlation ID uniqueness scope, and whether retries create duplicate side effects.

A timeout does not mean the request definitely went unprocessed. The caller may time out while the responder continues and commits. Retries therefore require idempotency or status lookup mechanisms.

## 14. Ownership When Sending Messages

Sending a message does more than transfer bytes; it governs usage rights and data lifetimes. Several models are common.

### 14.1. Copy

The sender creates an independent copy for the channel or receiver. After sending, the sender can keep modifying its original without affecting the copy, provided the copy is truly independent per contract.

The benefit is clean ownership boundaries. The trade-off is CPU and memory cost, especially with large payloads or high throughput.

### 14.2. Move / Transfer Ownership

The sender transfers ownership of the data to the channel or receiver. Afterward, the sender no longer has rights to use the data per contract unless the runtime explicitly defines a separate handle/borrow mechanism.

~~~mermaid
flowchart LR
    A["Sender owns buffer"] -->|"transfer / move"| C["Channel owns message"]
    C -->|"deliver"| B["Receiver owns buffer"]
    B --> D["Process then release"]
~~~

Moving avoids large copies and clarifies single-owner lifetimes. Define what happens if sending fails: does ownership return to the sender, stay with the sender, or does the API return a handle containing the unsent data?

### 14.3. Borrow / Reference

A channel may pass a reference or borrow to data owned elsewhere. The receiver may use it only within specified duration and access permissions. The owner must keep the data alive and prevent conflicting mutations while the borrow exists.

Borrowing across threads/processes/networks is harder than synchronous scoped borrowing because lifetimes and cancellation can extend arbitrarily. Never pass references to temporary stack/local buffers asynchronously if they could be freed before the receiver uses them.

### 14.4. Shared Immutable

Multiple parties can read an immutable object concurrently. Mechanisms include reference-counted objects, read-only shared memory, immutable snapshots, or lifetime-managed buffers.

This avoids copying while requiring guarantees that the object is genuinely never mutated and stays alive throughout all reads.

### 14.5. Shared Mutable

Multiple parties retain references to mutable data. Passing a reference over a channel does not eliminate data races. Locks, atomic protocols, transactions, or a strict single-writer rule remain necessary.

| Model | Can Sender Keep Using? | Can Receiver Mutate? | What Must Be Guaranteed? |
| --- | --- | --- | --- |
| Independent copy | Yes | Yes, on its own copy | Deep enough copy or explicit copy semantics |
| Move/transfer | Usually no | Yes if granted ownership | Ownership transfer rules and send-failure handling |
| Borrow/reference | Per borrow limits | Per borrow permissions | Lifetime and absence of conflicting accesses |
| Shared immutable | Yes | No | Immutability and lifetime |
| Shared mutable | Possibly | Yes | Synchronization, ownership, and invariants |

## 15. Ownership Transfer Within One Process vs. Across Process Boundaries

Within one process, a runtime or library can transfer an object/buffer without copying payloads—by passing handles, reassigning owners, or sending managed references.

Across process boundaries or networks, addresses and pointers from the sending process are invalid in the receiving process. Data usually must be copied, serialized, placed in protocol-managed shared memory, or referenced by an identifier the receiver uses to fetch data.

Options:

- **Serialize/copy:** strong isolation, incurs encode/decode and memory costs.
- **Shared memory:** avoids some copying, but requires explicit layout, synchronization, ownership, and crash recovery.
- **File/object reference:** send an ID or URI; receiver fetches payload when needed.
- **Zero-copy transport:** uses API-managed shared buffers/descriptors; lifetimes and access rules must be strictly obeyed.

Never send a raw pointer over a socket expecting it to be valid on a remote machine. Pointers carry meaning only within their corresponding address space.

## 16. Channel Close, End-of-Stream, and Draining

Channels require a termination protocol. Closing typically indicates no new messages will be sent; receivers can keep pulling buffered messages and then receive an end-of-stream signal once the queue empties.

Questions to clarify:

- Who is permitted to close the channel?
- Does one sender closing close it, or must all senders close?
- Do receivers get end-of-stream immediately or after draining the buffer?
- Does sending after close return an error, reject, or behave differently?
- Can a closed channel be reopened?
- If a producer crashes without closing, how do consumers detect it?

~~~mermaid
flowchart TD
    A["Channel open"]
    A --> B["Accept new messages"]
    B --> A
    A --> C["Close: reject new sends"]
    C --> D["Drain buffered messages"]
    D --> E["Queue empty"]
    E --> F["End-of-stream / receiver finishes"]
~~~

**Close** and **drain** are distinct actions. Closing stops accepting new messages; draining processes or discards previously accepted messages per policy. Clean shutdown generally requires both.

## 17. Cancellation and Timeouts

A sender may cancel a blocked send; a receiver may cancel waiting for messages; or an entire pipeline may be told to stop.

Cancellation must define:

- Are already-enqueued messages removed?
- Must a receiver already holding a message abort processing?
- Can in-progress side effects roll back?
- If an ack was sent right as the caller timed out, how is state queried?
- Does cancellation propagate to child tasks?
- Who releases buffers or resources whose ownership was transferred?

Not every cancellation is reversible. If a consumer already sent a payment request to an external system, cancelling the local task does not guarantee the payment was cancelled. Compensation or state querying may be necessary.

Timeouts likewise bound only one side's wait time. They do not necessarily stop work on the other side.

## 18. Failure Handling and Recovery

Message passing introduces numerous failure points:

- Send fails because the channel is closed or full.
- Receiver vanishes before receiving.
- Consumer crashes after receiving but before committing.
- Consumer commits and crashes before acknowledging.
- Broker/transport restarts.
- Corrupted message schema or payload.
- Duplicate or out-of-order messages.
- Retries amplify load and push an overloaded system further down.

A resilient messaging workflow typically needs unique message IDs within a defined scope, bounded retry policies with delay/backoff, idempotency or deduplication, dead-letter queues or quarantine for poison messages, acknowledgements placed at a well-defined processing milestone, durable storage if messages must survive restarts, and observability showing each message's state.

Not every in-memory channel requires durability. If business rules forbid losing messages across process restarts, however, pure RAM channels are insufficient.

## 19. Message Ordering, Retries, and Duplicates

Retries can alter observed ordering. For example, M1 fails and is re-queued while M2 succeeds. Without key-based ordering, consumers may process M2 before M1.

Techniques:

- Partition by entity/key to preserve order within each group.
- Sequence numbers to detect stale or missing messages.
- Version checks to reject updates derived from stale state.
- Idempotency keys to handle duplicates safely.
- Separate retry queues or delayed retries.
- Dead-letter handling to isolate unprocessable messages.
- Consumer serialization for keys requiring sequential updates.

Never assume retrying simply replays an identical world. Retries may execute after state has moved forward, so handlers must validate current versions and state.

## 20. Message Schemas and Versioning

Messages can outlive the software version that produced them. Consumers may run a different version than producers, or messages may sit in a broker across deployments.

An envelope typically includes:

~~~text
message_id:
message_type:
schema_version:
correlation_id:
causation_id:
created_at:
deadline:
partition_key:
payload:
headers:
~~~

Schemas should define required vs. optional fields, how absent/null/default values are distinguished, types and valid ranges, unknown-field rules, versioning and migration paths, size/depth limits, and invalid message handling.

Do not let internal class/struct refactors silently break message contracts. Treat message formats as formal contracts between components.

## 21. Channels and Mailboxes in the Actor Model

In the actor model, each actor owns private state and receives messages via a mailbox. An actor processes messages sequentially or per runtime scheduling rules; other actors do not directly mutate its internal state.

A mailbox is usually a queue, though its semantics can differ from general channels: only the owning actor may receive from its mailbox; messages may be classified or prioritized; the runtime may supervise actors and manage restarts; mailboxes may define capacity and overflow policies; actors may process one message then yield to the scheduler.

Actors do not automatically guarantee bounded mailboxes, durable messages, or exactly-once side effects. Those properties must be configured or built using the runtime and middleware.

## 22. Building Processing Pipelines with Channels

A pipeline can split work across multiple stages. Each stage receives messages from a channel, processes them, and sends outputs to the next stage.

~~~mermaid
flowchart LR
    I["Input producer"] --> Q1["Channel 1"]
    Q1 --> V["Validate"]
    V --> Q2["Channel 2"]
    Q2 --> T["Transform"]
    T --> Q3["Channel 3"]
    Q3 --> W["Write / persist"]
    W --> O["Output"]
~~~

Each channel can specify its own capacity. If the Write stage slows down, Q3 fills; once full, backpressure propagates upstream to Transform, Validate, and Input producer.

Design per-stage capacity, worker counts per stage, whether ordering must be preserved or stages can run concurrently, where failed messages go, how cancellation propagates across stages, how close/drain works when input ends, and how final results and errors are collected.

When stages scale independently, channels decouple load. Overly deep queues, however, hide bottlenecks and inflate end-to-end latency.

## 23. Diagnosing Issues in Message-Passing Systems

| Symptom | Possible Cause | Data to Inspect |
| --- | --- | --- |
| Sends block for long periods | Buffer full or slow consumer | Capacity, queue depth, consumer rate |
| Queue grows continuously | Producer faster than consumer | Enqueue/dequeue rates, message age |
| Message processed twice | Redelivery, lost ack, or retry | Message ID, delivery count, idempotency |
| Messages lost on restart | RAM-only channel or premature ack | Durability, commit/ack sequence |
| Replies delivered to wrong request | Correlation ID or routing bug | Request ID, correlation ID, partition key |
| Wrong update order | Multiple consumers, retries, or wrong partitioning | Sequence, partition, completion order |
| Consumer sees mutated data | Unsafe borrowed/shared mutable payload | Ownership contract, buffer lifetime |
| Memory usage climbs sharply | Unbounded queue or retained large payloads | Queue capacity, payload size, age |
| Shutdown hangs | Open senders, undrained consumers, or non-cancellable handlers | Active senders, queue depth, task states |
| Retries overload system | Missing backoff or retry storm | Retry rate, error classes, concurrency |

Logs should capture message ID, correlation ID, type, schema version, producer/consumer, attempt, enqueue time, delivery time, processing duration, and commit/ack outcome. Avoid logging full sensitive payloads.

## 24. Choosing the Right Channel or Transport

| Need | Suitable Mechanism | Key Verification Points |
| --- | --- | --- |
| Direct handoff without buffering | Rendezvous/unbuffered channel | Blocking, cancellation, and deadlock |
| Absorb short bursts | Bounded buffered channel | Capacity, overflow, and backpressure |
| In-process job queue | Work queue | Consumer count, ordering, shutdown |
| Broadcast events to many subscribers | Pub/sub or broadcast | Slow subscribers, replay, and durability |
| Actor coordination | Mailbox | Ordering, supervision, and mailbox limits |
| Cross-process communication | IPC channel, pipe, socket, or shared memory | Serialization, permissions, process crashes |
| Cross-service communication | Message broker or network protocol | Delivery, retries, schemas, and idempotency |
| Large payload transfer | Shared buffer, file/object reference, or streaming | Ownership, lifetime, memory, and flow control |

No single channel fits every situation. Choose based on required semantics rather than merely the shortest API.

## 25. Message and Ownership Design Checklist

- [ ] Message intent is clear: command, event, data, or control signal.
- [ ] Schema, message ID, and version exist where needed.
- [ ] Defined whether send completes at accepted, received, or processed.
- [ ] Intentionally chose bounded, unbounded, or rendezvous channel.
- [ ] Defined FIFO and ordering scope.
- [ ] Policies exist for full queues, backpressure, and load shedding.
- [ ] Explicit rules exist for copy, move, borrow, or shared immutable.
- [ ] Mutable payloads have clear ownership and synchronization.
- [ ] Timeouts, cancellation, and close semantics are defined.
- [ ] Drain or discard policies exist for shutdown.
- [ ] Delivery guarantees and acknowledgement points are clear.
- [ ] Retries have backoff, caps, and idempotency/deduplication.
- [ ] Poison messages, dead-lettering, or quarantine are handled.
- [ ] Payload size limits and validation exist.
- [ ] Metrics track queue depth, message age, retries, and processing latency.
- [ ] Tests cover duplicates, crashes, timeouts, overload, and shutdown.

## 26. Misconceptions to Avoid

**"Send returning success means the receiver finished processing."** No. Send may mean only that the message was accepted or enqueued.

**"A thread-safe channel means payloads are thread-safe."** No. The channel protects transport mechanics; payload ownership and access still require explicit rules.

**"Buffered channels solve overload."** No. They only absorb bursts up to capacity; producers still need backpressure or full-queue policies.

**"Unbounded queues prevent message loss."** No. They can grow until memory runs out; durability and delivery guarantees are separate concerns.

**"FIFO means consumers finish in exact order."** No. Multiple consumers processing concurrently can finish out of order.

**"At-least-once means no duplicates."** No. Retries can redeliver messages; consumers need idempotency or deduplication.

**"Exactly-once means every side effect happens literally once."** No. Guarantees always have defined scopes; external side effects outside transactions require separate coordination protocols.

**"Move and copy are the same."** No. Move transfers usage/ownership rights per contract; copy produces independent data if copy semantics guarantee it.

**"Sending a pointer across processes is enough."** No. Pointers are meaningful only within their process's address space; IPC/network requires serialization, shared memory, or specially designed handles.

**"Cancelling on the caller guarantees cancelling work on the receiver."** No. The consumer may have already received or committed; cancellation needs explicit protocols and compensation where needed.

## 27. Key Takeaways

**Message passing** lets execution units coordinate via messages rather than mutating shared state directly. **Channels** provide send/receive endpoints with semantics covering capacity, blocking, ordering, closing, and failure handling.

When designing, answer four groups of questions:

1. **Communication:** Who sends, who receives, is the message a command/event/data, and at what milestone does send complete?
2. **Flow control:** Is the channel buffered, bounded vs. unbounded, and how are backpressure and overflow handled?
3. **Ownership:** Is data copied, moved, borrowed, or shared immutably; who governs lifetimes and who may mutate?
4. **Reliability:** What semantics apply to ordering, retries, duplicates, acknowledgements, durability, cancellation, and shutdown?

Message passing does not automatically eliminate all races or bugs. It shifts focus from synchronizing memory accesses to contracts around communication, ownership, delivery, and error handling. When those contracts are explicit, channels cleanly decouple work and build more controllable concurrent systems—applicable to the runtime of programs and software in general, independent of programming language.
