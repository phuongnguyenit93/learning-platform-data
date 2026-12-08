# Synchronous and Asynchronous Communication and Timing Assumptions

## 1. Why Does Communication Style Matter in Distributed Systems?

A distributed system consists of multiple processes or services running on different machines. They coordinate by sending data over networks, queues, or message-passing channels. Unlike function calls within the same process, network communication is affected by latency, packet loss, dropped connections, overloaded servers, and failures occurring on one side before the other side knows.

Two common communication styles are:

- **Synchronous communication**: the caller waits for a response or waits for a completion condition before continuing the current execution flow.
- **Asynchronous communication**: the sender can continue after sending or handing off a message; processing and any response happen later, potentially in another process.

This choice affects user-perceived latency, coupling between services, failure handling, load resilience, and operational complexity. Synchronous communication is often simpler when an immediate result is needed, while asynchronous communication decouples components and absorbs load over time.

This topic belongs to the Distributed Foundations chapter of Computer Science System Foundations. It connects computer networking, processes, queues, synchronization, reliability, and observability to explain how components coordinate when there is no perfect global clock or global state.

## 2. Distinguishing Synchronous, Asynchronous, Blocking, and Non-Blocking

These terms are often used interchangeably. Two questions should be separated:

1. **Coordination style between components**: does the sender wait for the receiver to process or return a result?
2. **Behavior of a call within a thread**: is the current thread blocked until the operation finishes?

**Blocking** describes a call that holds the current thread waiting for a condition, such as data readiness or I/O completion. **Non-blocking** describes a call that returns control early if it cannot finish immediately, allowing the thread to do other work or check back later.

A non-blocking API can still execute an application-level synchronous request-response protocol: the client sends a request, continues other work, and then awaits a future/promise before using the result. Conversely, an asynchronous communication operation can be invoked using a blocking API if the calling thread waits until the message is placed into a queue.

| Concept | Primary Question | Examples |
|---|---|---|
| Synchronous communication | Does the caller need the result before completing the business operation? | HTTP request-response, RPC |
| Asynchronous communication | Can the sender proceed before work at the receiver completes? | Enqueueing a job, publishing an event |
| Blocking I/O | Does the thread sleep/wait during the I/O call? | Blocking socket read |
| Non-blocking I/O | Does the call return if data is not yet ready? | Non-blocking socket, event loop |

Therefore, one should not conclude that "synchronous is always blocking" or "asynchronous is always non-blocking." Be explicit about whether you are describing protocol coordination or how an API uses threads.

## 3. Synchronous Communication: Request-Response

A common synchronous pattern is **request-response**. The client sends a request to the server and waits for a response to decide the next step.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request
    Note over C: Wait for result
    S->>S: Process request
    S-->>C: Response
    Note over C: Continue processing
~~~

Example: a ticketing app calls a seat-availability service. The client needs the result before showing the confirmation step. Request-response fits because the response is part of the interactive flow.

### 3.1. RPC and Remote Procedure Calls

**Remote Procedure Call (RPC)** allows one process to invoke an operation in another process with an interface resembling a function call. An RPC framework typically handles serialization, message transport, routing, timeouts, and returning results or errors to the client.

~~~text
Client code
    |
    v
RPC stub / client library
    |
    v
Serialize request
    |
    v
Network transport
    |
    v
Server stub -> application handler
    |
    v
Serialize response -> network -> client
~~~

RPC hides network details, but does not make a remote call identical to a local function call. A remote call can be thousands of times slower, time out, return an ambiguous status, or fail due to an intermediate component. Client code must treat RPC as an operation with failures and latency.

### 3.2. Advantages of Request-Response

- Easy to express business flows that need an immediate result.
- Client receives the result or error within the same interaction.
- Control flow is easy to follow and debug in simple cases.
- Status codes and response bodies can express outcomes.

### 3.3. Costs and Limitations

- The client depends on the response time of the server and downstream services.
- A chain of sequential calls increases total latency step by step.
- If the server is slow, the client may hold connections, workers, or resources while waiting.
- When many requests wait simultaneously, concurrency increases and can exhaust connection pools or thread pools.
- A failure in a dependency can propagate upstream as failures across many calling services.

For example, a request sequentially calls three services with latencies of 80 ms, 120 ms, and 100 ms. Excluding internal processing and network overhead, the sequential time is already around 300 ms. If the calls are independent and executed in parallel, the wait time can approach the slowest call, though parallelization is only valid when business logic and data do not depend on the previous step's result.

## 4. Asynchronous Communication: Send and Process Later

In asynchronous communication, the sender hands a message or task to an intermediary or receiver and proceeds without waiting for the work to finish.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Message Queue
    participant W as Worker
    P->>Q: Publish message
    Q-->>P: Acknowledge accepted
    Note over P: Continue work
    Q->>W: Deliver message
    W->>W: Process message
    W->>Q: Ack processed
~~~

Example: after a customer creates an order, the order service emits an `OrderCreated` event. Other workers send emails, update metrics, sync inventory, or generate invoices. The order service can confirm the order-creation request once the order state is durably saved and the event is recorded according to the system's contract.

### 4.1. Message Queues

A **message queue** is an intermediary buffer storing messages so producers and consumers can operate independently in time. Producers send messages; a broker or queue receives and holds them; consumers fetch messages to process.

Queues can support:

- Buffering: absorbing sudden load spikes.
- Delivery retry: redelivering messages when a consumer fails or does not acknowledge.
- Consumer groups: distributing work across multiple workers.
- Persistence: durably storing messages depending on configuration.
- Backpressure: limiting or throttling send rates when consumers fall behind.

Not all queues guarantee the same durability, ordering, or delivery semantics. Read the broker's contract carefully regarding replication, acknowledgment, visibility timeouts, retention, and delivery semantics.

### 4.2. Publish-Subscribe and Event-Driven Architecture

In the **publish-subscribe (pub/sub)** model, a publisher emits an event to a topic or channel; multiple subscribers can receive the same event according to their subscriptions.

~~~mermaid
flowchart LR
    A["Order Service"] --> T["Topic: OrderCreated"]
    T --> B["Email Consumer"]
    T --> C["Inventory Consumer"]
    T --> D["Analytics Consumer"]
~~~

The publisher does not need to know the exact list of subscribers. This reduces direct coupling between services and makes adding new consumers easier with minimal changes to the publisher.

An event should describe something that has happened, such as `OrderCreated` or `PaymentSettled`. A command typically describes a request to perform something, such as `ReserveInventory`. Distinguishing events from commands clarifies who owns the business decision and who is responsible for handling it.

### 4.3. Advantages and Costs

Advantages:

- Producers do not wait for all consumers to finish processing.
- Queues absorb load and help smooth out traffic rates.
- Components can scale or deploy independently.
- One event can be processed by multiple consumers for different purposes.

Costs:

- Results are not immediately available in the sending flow; users may need to view a processing status.
- Requires managing retries, duplicate messages, ordering, and dead-letter queues.
- Cross-service debugging is harder; requires correlation IDs and distributed tracing.
- The system must handle intermediate states, eventual consistency, and compensating workflows when steps do not share a transaction.

## 5. Common Communication Patterns

| Pattern | Description | Suitable Scenarios |
|---|---|---|
| Request-response | Send a request and wait for the corresponding response | Lookups, confirming an operation needing an immediate result |
| One-way message | Send a message without waiting for a business result | Logging, emitting events, requesting background processing |
| Queue / work queue | A message is delivered to one worker in a group | Background tasks, thumbnail generation, sending emails |
| Pub/sub | One event can be received by multiple subscribers | Service integration, analytics, notifications |
| Streaming | Continuous stream of data or multiple messages over time | Telemetry, logs, sensor data, real-time events |
| Callback / webhook | Receiver calls back a URL when a result or event is ready | Payments, status notifications, external integrations |

Real-world systems often combine multiple patterns. For example, a synchronous API receives a report-generation command, saves the job, and returns a `job_id`; a worker processes it asynchronously; the client polls status or receives a webhook upon completion.

## 6. Synchronous Send and Asynchronous Send at the Message Level

In some message-passing literature, "synchronous send" has a narrower meaning: the send operation completes only when the receiver has accepted the message or when a handshake (rendezvous) occurs. "Asynchronous send" may return immediately after the message is copied into a local buffer or handed off to the runtime.

Message-passing APIs may distinguish:

- **Synchronous send**: the sender may wait until the receiver is ready or confirms receipt.
- **Asynchronous/buffered send**: the sender puts the message into a buffer and continues; the receiver retrieves it later.
- **Blocking receive**: the receiver waits until a message is present.
- **Non-blocking receive**: the receiver checks and returns immediately if no message is available.

These are send/receive operation semantics. They differ from the business question of whether the client waits for the final processing outcome. A message can be sent via buffered asynchronous send while the system still provides a separate response once the work completes.

### 6.1. Buffering and Rendezvous

With a buffer, the sender can send before the receiver calls receive, as long as the buffer has space. If the buffer is full, the sender may block or receive an error depending on the API. In a rendezvous, sender and receiver must meet at the same point in time; the send operation may wait for the receiver to participate.

~~~text
Buffered:
Sender ---- message ----> [Buffer] ---- later ----> Receiver

Rendezvous:
Sender ---- send waits ---- Receiver
             meet
~~~

Buffering reduces temporal coupling between two processes, but consumes memory and requires a full-buffer policy. Rendezvous provides direct synchronization between both sides, but makes the sender depend on the receiver's availability.

## 7. Latency in Distributed Communication

A network communication call involves more than server processing time. End-to-end latency can include:

~~~text
Total time =
    queueing time
  + serialize/deserialize time
  + network transmission time
  + server processing time
  + dependency wait time
  + response creation and transmission time
~~~

Network transmission time is influenced by geographic distance, routing, hop count, congestion, retransmissions, and connection quality. The server may also wait for CPU, disk, databases, locks, or worker pools.

### 7.1. Latency and Round-Trip Time

**Latency** is the time for an operation or message to traverse a processing path. **Round-trip time (RTT)** is the time for a message to travel from source to destination and for a response to return to the source.

With request-response, the client usually observes roughly RTT plus server and intermediary processing time. With one-way messages, the sender may observe only the handoff time, while final processing time must be measured at the consumer or via job state.

Do not equate RTT with business processing time. A server can process very quickly yet RTT remains large due to the network; conversely, low RTT does not guarantee the database or background tasks finish quickly.

### 7.2. Variable Latency and Tail Latency

Latency is not constant. Two identical requests can take different amounts of time due to queueing, cache misses, garbage collection, CPU scheduling, network congestion, or dependency load.

When measuring performance, look at percentiles:

- **p50**: half of requests finish in this time or faster.
- **p95**: 95% of requests finish in this time or faster.
- **p99**: 99% of requests finish in this time or faster.

A service with a p50 of 40 ms yet a p99 of 2 seconds can still create a poor experience for a subset of users. This is **tail latency**: the slow tail of the latency distribution.

If a synchronous request calls multiple dependencies in parallel and must wait for all of them, the probability that at least one dependency is slow increases with the number of dependencies. For instance, if each dependency has a 1% chance of exceeding a threshold, waiting on 20 independent dependencies can make the probability of at least one exceeding the threshold much greater than 1%. Thus, fan-out requests can worsen the p99 of the overall request.

### 7.3. Queueing and Load

When message arrival rate exceeds consumer processing rate over a period, queue length grows. A queue absorbs short bursts, but cannot solve sustained overload if processing capacity remains permanently below arrival rate.

Queue depth and the age of the oldest message are critical indicators. If a queue grows continuously, one must increase consumer capacity, throttle producers, optimize processing, or shed load cleanly. Merely increasing queue size postpones failure and makes wait times grow steadily longer.

## 8. Why Cannot Perfect Global Time Be Assumed?

On a single computer, threads can use clocks or synchronization primitives within the same OS. In a distributed system, each machine has its own oscillator and clock. Clocks can run faster or slower than one another, get resynchronized over the network, and have no guarantee that all machines observe the exact same point in time.

Common dangerous assumptions:

- Two machines' clocks are always identical.
- A message sent earlier is guaranteed to arrive earlier.
- If no response arrives in one second, the server is dead.
- An operation has a fixed execution time.
- A larger timestamp always means the event happened later.

Distributed systems must be designed to tolerate clock skew, variable latency, late messages, and partial failures.

## 9. Physical Clocks: Wall Clock, Monotonic Clock, Skew, and Drift

### 9.1. Wall Clock

A **wall clock** (calendar clock) represents date and time relative to a reference such as UTC. It is useful for logs, schedules, business timestamps, and displaying times to humans.

Wall clocks can be adjusted by time synchronization services, administrators, or virtualization hosts. Time can jump forward or backward when a clock is stepped aggressively. Therefore, do not use a wall clock to measure short durations or compute in-process timeouts if the clock can change.

### 9.2. Monotonic Clock

A **monotonic clock** is a clock used to measure elapsed time, whose value does not move backward within the platform's contract. It is suitable for measuring timeouts, deadlines, and execution durations:

~~~text
start = monotonic_now()
perform_operation()
elapsed = monotonic_now() - start
~~~

Monotonic clocks on two different machines do not necessarily share an epoch and their timestamps cannot be compared directly. Use a monotonic clock within each process to measure elapsed time; use UTC/wall clock for timestamps that need to be exchanged or displayed.

### 9.3. Clock Skew and Clock Drift

**Clock skew** is the offset between the clock values of two machines at the same instant in real time. If machine A shows 10:00:00.100 while machine B shows 10:00:00.350, the skew at that instant is about 250 ms.

**Clock drift** describes the rate at which a clock runs faster or slower relative to a reference time. Two clocks may initially match closely, but gradually diverge due to oscillator variance, temperature, hardware, or virtualization environments.

Skew is an instantaneous difference; drift is a difference in rate that accumulates over time. Periodic time synchronization reduces deviation, but does not eliminate it completely.

### 9.4. NTP and PTP

**Network Time Protocol (NTP)** synchronizes clocks over a network and is widely used across servers, workstations, and Internet infrastructure. Accuracy depends on configuration, network path quality, time sources, and system load.

**Precision Time Protocol (PTP, IEEE 1588)** can achieve higher accuracy in supported network and hardware environments, often used in industrial, telecom, or measurement systems. PTP requires compatible infrastructure and appropriate configuration.

NTP/PTP bring machines closer in physical time, but do not produce a perfect global clock. Systems still need uncertainty bounds, handling for out-of-order timestamps, and must not rely on a single timestamp to prove causal order.

## 10. Timing Assumption Models

A distributed system can be analyzed by its level of timing assumptions:

### 10.1. Synchronous System Model

In the theoretical synchronous model, the system has known bounds:

- Processing time per step has a known upper bound.
- Message transmission time has a known upper bound.
- Clock drift rate has a known bound.

If a bound is exceeded, the algorithm can conclude a specific condition occurred under the model. This is a useful assumption for proving algorithms, but real-world Internet and cloud infrastructure rarely guarantee a strict upper bound on network latency in every scenario.

### 10.2. Asynchronous System Model

In the pure asynchronous model, there is no known upper bound on processing or message transmission time. A process may be scheduled slowly; a message may be delayed arbitrarily. If the channel does not guarantee reliable delivery, messages may also be lost.

When a process does not respond, other processes cannot rely solely on wait duration to reliably distinguish:

- The process has crashed.
- The process is alive but paused.
- The network is partitioned or messages are delayed.

This is a fundamental problem in distributed systems: **silence is not sufficient to prove a process is dead**.

### 10.3. Partially Synchronous Model

Many practical systems are modeled closer to **partial synchrony**. During normal operation, latency and processing speeds generally fall within a predictable range; during disruptions, latency can spike dramatically. After some period or once the network stabilizes, the system returns to a nearly synchronous state.

Practical algorithms often use timeouts to raise suspicions, retries, and recovery mechanisms, while accepting that a slow process may occasionally be falsely suspected as failed.

## 11. Timeouts and Failure Detection

A **timeout** is a wait time limit for an operation. If time runs out without a result, the caller stops waiting or cancels the parts of the work it still controls.

Timeouts are essential because without limits, a thread could wait indefinitely and hold connections, workers, or resources. However, a timeout only indicates that a result did not arrive within the specified interval; it does not prove the server is dead or that the operation was not performed.

### 11.1. Timeouts Produce Suspicion, Not Absolute Truth

Suppose a client sends a request and sets a 1-second timeout. After 1 second, no response arrives. Several possibilities exist:

- The request did not reach the server.
- The request arrived and is waiting in a queue.
- The server is taking a long time to process.
- The server finished processing, but the response was lost.
- The server stopped or the network is partitioned.

The client cannot reliably distinguish these cases using only a timeout. In distributed systems, a **failure detector** typically outputs a suspicion that a process or node is unresponsive. That output can be wrong when the system is unusually slow.

### 11.2. Choosing Timeouts

Timeouts should be based on observed latency distributions, user experience goals, and remaining processing time in downstream layers. One can choose a percentile like p99 latency as a starting point and add a safety margin, while testing under real load and failure conditions.

Too short a timeout:

- Causes many false timeouts when the system is only slightly slow.
- Increases retries and amplifies load.
- Aborts work that was nearly complete.

Too long a timeout:

- Holds workers and connections for a long time.
- Makes users wait long before receiving an error.
- Causes request queues to back up.

Distinguish connection timeouts, read/write timeouts, per-attempt timeouts, and overall deadlines. Per-layer timeouts must align with the end-to-end deadline.

### 11.3. Timeouts and Work Cancellation

When a client times out, the client may stop waiting while the server continues processing. Canceling a future on the client does not automatically cancel a transaction or job on the server unless the protocol supports cancellation and the server honors it.

For long-running tasks, APIs can provide a job ID and a separate cancel operation. The server must check cancellation status at safe points; some already-committed work cannot be reversed and requires a compensating workflow instead of forced cancellation.

## 12. Deadlines and Propagating Remaining Time

A **deadline** is the final point in time at which an operation remains worth continuing. Unlike individual timeouts, a deadline applies to the entire workflow, including dependency calls, queueing time, and backoff.

For example, a request has a 1.5-second budget. The gateway spent 200 ms, service A spent 300 ms, and service B needs to call C. Service B only has about 1 second left for the remainder, rather than starting a fresh 1.5-second timeout.

~~~text
Total deadline: 1,500 ms

Gateway       200 ms
Service A     300 ms
Service B     200 ms
Dependency C  at most 800 ms remaining
~~~

When propagating over a network, protocols usually pass the deadline or remaining timeout rather than directly sending the sender's monotonic timestamp. Monotonic clocks on different machines do not share a reference epoch for comparison. If using a UTC wall-clock deadline, clock skew must be accounted for with a safety margin.

One implementation approach:

1. At ingress, create an internal deadline using a monotonic clock.
2. Before calling a dependency, compute the remaining time.
3. Pass the remaining time via request metadata or context.
4. The receiver bounds its processing time by the received value and local policy.
5. When insufficient time remains, reject early instead of creating work guaranteed to miss the deadline.

Remaining time sent over the network may also be delayed in transit before reaching the receiver. The receiver should subtract estimated transit/elapsed time per protocol or use a UTC deadline with skew tolerance; the transmitted number should not be assumed intact.

## 13. Physical Clocks Are Insufficient to Determine Event Ordering

A larger timestamp does not always prove an event happened after another event. If two machines have clock skew, the machine with a fast clock may record a larger timestamp for an event that happened earlier causally.

For example:

- Machine A sends message M when A's clock reads 10:00:00.200.
- Machine B receives M, then processes event N when B's clock reads 10:00:00.150.

N's timestamp is smaller than M's even though N occurred after B received M. Clock skew causes timestamp order to misrepresent causal relationships.

### 13.1. The Happens-Before Relation

In distributed systems, the **happens-before** relation (causally precedes), often denoted by an arrow from A to B, represents ordering deducible from program execution and message passing:

- If two events A and B occur in the same process and A precedes B, then A happens before B.
- If A is sending a message and B is receiving that same message, then A happens before B.
- If A happens before B and B happens before C, then A happens before C (transitivity).
- If neither A happens before B nor B happens before A can be inferred, the two events may be causally concurrent.

Happens-before does not require physical clocks on all machines to be perfectly synchronized.

### 13.2. Lamport Logical Clocks

A **Lamport logical clock** assigns a counter to events to preserve happens-before ordering:

1. Each process keeps its own logical counter.
2. Before each local event, increment the counter.
3. When sending a message, attach the current counter value.
4. When receiving a message with timestamp T, update the counter to the maximum of the local counter and T, then add 1.

If A happens before B, A's Lamport timestamp is less than B's timestamp. The converse does not always hold: a smaller timestamp does not prove two events are causally related. To form a total order, Lamport timestamps can be paired with process identifiers, though that order is merely a tie-breaking rule and does not turn concurrent events into real causal relationships.

### 13.3. Vector Clocks

**Vector clocks** use a vector of per-process counters to track causal relationships more precisely. When a local process has an event, it increments its own element; when sending a message, it includes the vector; when receiving, it merges each element by taking the maximum and then increments its local element.

Comparing two vectors:

- If every component of V is less than or equal to the corresponding component of W and at least one component is strictly smaller, V happens before W.
- If each vector has at least one component larger than the other vector, the two events may be concurrent.

Vector clocks can detect certain causal conflicts in distributed systems, but metadata size grows with the number of processes or tracked groups. Large systems typically use variants or versioning schemes suited to their tracking scope.

## 14. Timestamps, Message Ordering, and Data Synchronization

Networks do not guarantee that all messages arrive in send order across multiple connections, retries, or varying paths. A message sent later can arrive before an earlier message. Protocols must define the scope in which ordering is meaningful.

Common approaches:

- **Sequence numbers**: attach sequence numbers per producer, partition, or stream.
- **Partition ordering**: guarantee ordering within a partition or key, though not necessarily across partitions.
- **Version numbers**: accept updates only with matching expected versions.
- **Causal metadata**: store causal relationships when concurrent updates must be detected.
- **Reordering buffers**: hold early-arriving messages until missing sequence numbers arrive or a timeout expires.

Events should not be sorted solely by wall-clock timestamps when business logic requires true causal order. For updates to the same entity, sequence numbers issued by the data owner are generally more reliable than timestamps from multiple machines.

## 15. Leases and the Limits of Relying on Time

A **lease** is a right to use a resource for a bounded duration. For example, a node is granted a lease to act temporarily as leader or hold write authority. When the lease expires, that authority ceases to be valid under the system's rules.

Leases are useful because ownership can expire automatically if the holding node loses connectivity. However, leases depend on assumptions about clocks, network latency, and renewal timing. If node A thinks its lease is still valid while other nodes consider it expired and grant authority to node B, both may act simultaneously unless extra safeguards exist.

### 15.1. Fencing Tokens

One way to protect resources is using a **fencing token**: each time authority is granted anew, the system increments a monotonic version number. The target resource remembers the highest token accepted and rejects operations with older tokens.

Example:

| Actor | Token | Result at Storage |
|---|---:|---|
| Node A holds old lease | 41 | Accepted initially |
| Node B gets new lease | 42 | Accepted and replaces token 41 |
| Node A resumes activity | 41 | Rejected because token is stale |

Fencing tokens prevent an old node from continuing to write after authority has transferred. Tokens must be issued in strictly monotonic order by a reliable mechanism and checked at the protected resource itself. Checking lease expiration only on the client is insufficient.

## 16. Message Delivery and Processing Outcomes

Asynchronous communication must distinguish between the broker receiving a message and the consumer finishing business processing. An acknowledgment may confirm only broker receipt or consumer completion, depending on the protocol.

Common delivery semantics:

| Semantics | Meaning | Implications |
|---|---|---|
| At-most-once | Message is delivered no more than once | Messages may be lost if failures happen at an inconvenient time |
| At-least-once | Message is delivered at least once until ACKed or policy expires | Duplicates can occur; consumers need idempotency/deduplication |
| Exactly-once effect | Business effect is guaranteed not to repeat within a defined scope | Requires coordinating transactions, idempotency, broker, and storage; should not be interpreted as the network magically delivering once |

A consumer might commit a database change and then crash before ACKing. The broker redelivers the message and the consumer sees the same message again. Without deduplication, the effect may be applied twice.

To reduce risk, systems can store the processed message ID alongside the business change in one transaction, or use idempotency keys on target operations. With a **transactional outbox**, the service writes business state and an event record in the same transaction; a relay process publishes events from the outbox afterward. This reduces the risk of committed data with lost events across systems.

## 17. Choosing Communication Patterns by Business Requirements

No single communication style fits every case. Start from requirements for outcomes, latency, durability, and dependencies:

| Requirement | Candidate Approach | What Must Be Designed |
|---|---|---|
| User needs an immediate answer | Request-response / RPC | Timeouts, deadlines, error handling, concurrent load |
| Work can finish later | Queue or async job | Job ID, status, retries, DLQ |
| Multiple systems need to know an event occurred | Pub/sub | Schemas, versioning, subscriptions, duplicate handling |
| Continuous data over time | Streaming | Partitions, offsets, ordering, retention, backpressure |
| Resource held by one node for a bounded time | Lease with fencing token | Clock uncertainty, renewal, and token validation |
| Updates require causal order | Sequence/version or causal metadata | Ordering scope and conflict resolution |

A common design uses request-response at the edge to accept a command and return a job ID, followed by a queue for long-running work. The client can poll status by job ID or register a webhook. This keeps the API responsive without assuming background work has already finished.

## 18. Integrated Example: Creating and Processing an Order

Suppose an online store receives an order request. The flow can combine synchronous and asynchronous communication:

1. The client sends an order-creation request to Order API.
2. Order API validates input, checks prerequisites, and writes the order in Pending status.
3. In the same transaction, the service writes an event record to the transactional outbox.
4. The API returns the order ID and processing status.
5. An outbox relay publishes the OrderCreated event to the broker.
6. The Inventory consumer reserves stock; the Payment consumer processes payment; the Notification consumer sends alerts.
7. Consumers update state based on results and emit follow-up events.
8. The client queries order status or receives a webhook when the workflow completes.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order API
    participant DB as Order DB + Outbox
    participant B as Broker
    participant I as Inventory
    participant P as Payment
    U->>O: Create order
    O->>DB: Save Pending order + outbox event
    DB-->>O: Commit
    O-->>U: order_id, Pending
    DB->>B: Publish OrderCreated
    B->>I: Deliver event
    B->>P: Deliver event
    I->>B: InventoryReserved / Rejected
    P->>B: PaymentSettled / Failed
    Note over O,I,P: Order service updates status from events
    U->>O: Query order status
    O-->>U: Current status
~~~

In this design, request-response at the edge lets the client get an order ID quickly. Background work runs asynchronously so the API does not block on all dependencies. In return, the order has intermediate states and data across services becomes consistent after a delay.

### 18.1. Assumptions That Must Be Explicit

- The API returns success only after the order and outbox event commit in the same transaction.
- The broker has durability and acknowledgment policies matching business requirements.
- Consumers can receive duplicate events and must be idempotent.
- Event ordering for the same order is controlled via keys, versions, or sequence numbers.
- The client does not assume Pending means payment and reservation are already complete.
- The order-creation request deadline is not necessarily the deadline for the entire background workflow; the two intervals have separate contracts.

### 18.2. Handling Partial Outcomes

If inventory reservation succeeds but payment fails, the system cannot simply retry forever. It needs business workflows such as releasing reserved stock, marking the order failed, or requiring manual intervention. This is **saga/compensation** at the conceptual level: each step has its own effect and a compensating action when the workflow cannot complete.

Asynchronous communication makes intermediate states explicit. APIs and UIs must represent these states rather than only immediate success/failure.

## 19. Observing Communication and Timing

To operate a distributed system, observe both wait times and completion times.

Useful metrics for request-response:

- Request rate, error rate, and p50/p95/p99 latency.
- Timeouts by dependency and timeout type.
- In-flight requests, active connections, and thread/worker pool utilization.
- Retry counts, open circuit breakers, and early-rejected requests.

Useful metrics for asynchronous communication:

- Messages published, delivered, ACKed, and redelivered.
- Queue depth, oldest message age, and consumer lag.
- Time from publish to first processing attempt.
- Consumer processing duration and time from receipt to business completion.
- Dead-letter queue counts, retry counts, and duplicate processing rate.

Timing-related metrics:

- Clock offset and NTP/PTP synchronization status.
- Clock step events or system time changes.
- Timestamp skew across components when reliably measurable.
- End-to-end request duration compared to individual span durations.

Logs should include request ID, correlation ID, message ID, producer/consumer, attempt count, and timestamps with time zone or UTC format. Traces should link spans across services and propagate trace context in message metadata. Do not use standalone log timestamps to prove causal relationships if machine clocks can skew.

## 20. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating RPC like a local function call | Ignores timeouts, network errors, and ambiguous outcomes | Design errors and deadlines as part of the API |
| Equating synchronous with blocking | Chooses the wrong threading and communication model | Separate protocol semantics from API behavior |
| Using request-response for very long workflows | Holds connections and workers for extended periods | Return a job ID and process in the background when appropriate |
| Treating broker ACK as business completion | Clients mistakenly assume the message was processed | Distinguish accepted, delivered, and processed |
| Assuming messages arrive only once | Effects are duplicated upon redelivery | Use idempotency, deduplication, and appropriate transactions |
| Growing queues unboundedly when consumers are slow | Latency and memory grow continuously | Use backpressure, bounded queues, and load shedding |
| Using wall clock to measure timeouts | Clock jumps corrupt measured durations | Use a monotonic clock inside processes |
| Relying on timestamps to prove causal order | Clock skew reverses apparent order | Use sequence numbers, Lamport/vector clocks, or causal metadata |
| Treating timeouts as proof of server death | May wrongly remove nodes that are merely slow | Treat timeouts as suspicion and use proper membership/failure detection |
| Using leases without fencing | Old authority holder can keep writing | Validate fencing tokens at the target resource |
| Setting independent timeouts at every layer | Total duration exceeds the original deadline | Propagate deadlines or remaining timeouts |
| Failing to monitor queue age and tail latency | Misses backlogs or slow tails | Monitor p95/p99, consumer lag, and message age |

## 21. Communication Design Process

When designing an inter-service flow, answer:

1. Does the sender need the business result immediately or only acknowledgment of receipt?
2. Is the communication request-response, one-way, queue, pub/sub, or streaming?
3. Are the send/receive APIs blocking or non-blocking? Which threads will wait?
4. Where are messages durably stored and which stage does an acknowledgment confirm?
5. How does the system handle duplicate, lost, late, and out-of-order messages?
6. What is the end-to-end deadline and how is it propagated across layers?
7. Does a timeout only stop waiting on the client or trigger server-side cancellation?
8. Which times require a wall clock and which require a monotonic clock?
9. Are ordering requirements per arrival, per key, or causal?
10. Which metrics, logs, and traces reveal whether slowness is in the network, queue, or processing?

Answers should align with the business contract. An API may be synchronous at intake yet asynchronous for completion; a system may require per-order ordering without needing global ordering across all orders.

## 22. Self-Check

1. How do synchronous and asynchronous communication differ regarding when the sender receives the result?
2. How does blocking/non-blocking differ from synchronous/asynchronous?
3. Why does RPC lack the same guarantees as a local function call?
4. How do queues absorb load, and why do queues not solve sustained overload?
5. How does broker message receipt differ from consumer processing completion?
6. Why does a timeout not prove a server has failed?
7. What purposes should wall clocks and monotonic clocks each be used for?
8. How does clock skew differ from clock drift?
9. Why are physical timestamps insufficient to prove causal order?
10. Which property does a Lamport clock preserve, and what does it not indicate?
11. What issues can leases face when clocks or networks are slow?
12. How do fencing tokens prevent an old node from writing data?
13. How does at-least-once delivery require consumers to be designed?
14. Why must end-to-end deadlines be propagated across layers?

**Answer hints:** Synchronous typically waits for the result while asynchronous allows continuing after handoff; blocking/non-blocking refers to whether the thread is suspended during the call; RPC suffers from network errors and latency; queues absorb short bursts yet backlogs still grow if arrival rate persistently exceeds capacity; broker ACK may confirm only receipt; timeouts only produce suspicion; wall clocks are for calendar timestamps while monotonic clocks measure durations; skew is offset while drift is clock rate difference; timestamps do not preserve causality; Lamport preserves happens-before but not the converse; leases can leave two nodes believing they hold authority; fencing tokens increase monotonically and are checked at storage; at-least-once requires idempotency/deduplication; propagating deadlines prevents each layer from resetting the time budget.

## 23. Conclusion

Synchronous communication fits when the caller needs a result within the same business flow; asynchronous communication fits when work can be handed off and processed later. Blocking and non-blocking describe call behavior and are not synonymous with the two communication styles above. In distributed systems, variable latency, timeouts, and partial failures require timing assumptions to be made explicit. Wall clocks are useful for timestamps, monotonic clocks are suited for measuring durations, and Lamport clocks and vector clocks help describe causal relationships that physical timestamps cannot guarantee. Sound designs specify communication contracts, deadlines, ordering, acknowledgments, duplicate handling, and telemetry so components coordinate reliably even when networks and servers fail to respond on schedule.
