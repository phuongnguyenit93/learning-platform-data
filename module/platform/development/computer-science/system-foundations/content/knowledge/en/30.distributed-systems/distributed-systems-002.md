# Independent Nodes, Network Latency, and the Lack of an Instant Global View

## 1. How Does a Distributed System Differ from a Single Computer?

An application on a personal computer can call functions, read memory, and update data within a single process. Operations typically occur inside one execution space managed by a single operating system. When an application is deployed across multiple computers, these assumptions no longer hold: each machine has its own CPU, memory, operating system, and state; machines exchange information over a network where messages can arrive late, be lost, arrive duplicated, or fail to reach their destination.

A **distributed system** is a collection of independent computers or processes collaborating via a communication mechanism to provide a service or complete a shared task. Each component can continue executing independently while waiting for messages from other components.

Three characteristics create many of the core challenges:

1. **Independent nodes:** each node has local resources and local state, can run its own processes, and does not directly share physical memory with other nodes.
2. **Network latency and uncertainty:** message transmission times vary; a request may be delayed, lost, or retransmitted.
3. **Lack of an instant global view:** no node inherently knows the exact current state of every node or the absolute order of all events across the entire system.

These characteristics affect how protocols, storage, synchronization, failure handling, and consistency guarantees are designed. They also explain why an operation that is simple in a local application can become a complex workflow when data and services are distributed across multiple machines.

## 2. Independent Nodes and Local State

### 2.1. What Is a Node?

A **node** is a component capable of executing and participating in communication within a distributed system. A node can be a physical server, virtual machine, container, process, or network device depending on the scope of the model under consideration.

Each node typically has:

- Its own CPU and memory.
- Its own operating system or runtime environment.
- Local state, such as data in RAM, queues, and storage contents.
- An identity or address so other components can send requests.
- A mechanism for sending and receiving messages over a network or IPC.

Nodes do not need to run at the same speed. One machine may process quickly while another is under heavy load; a node may restart while the remaining nodes continue operating.

### 2.2. No Shared Memory by Default

In a multithreaded program on the same machine, threads can access the same memory region and coordinate using mutexes, semaphores, or condition variables. In a distributed system, two processes on two machines generally cannot read and write directly to the same RAM address.

Instead, they exchange **messages**. Messages can carry requests, data, results, or events. The receiver parses the message and updates its own local state.

For example, an order service and an inventory service may run on two nodes:

- The order service stores order states.
- The inventory service stores stock quantities.
- When a customer places an order, the order service sends a reservation request to the inventory service.
- The inventory service checks the quantity and responds with acceptance or rejection.

The two services have separate states. Changing inventory state does not automatically appear in the order service's memory; information must be transmitted through a protocol.

### 2.3. Message Passing Instead of Direct Function Calls

Local function calls usually have relatively low overhead and clear return semantics: the function executes within the same process, or an error occurs within that process. Calling a remote service requires serializing the request, transmitting over the network, waiting for the remote machine to process it, and receiving a response.

A Remote Procedure Call (RPC) attempts to provide an interface resembling a function call, yet the network still introduces special cases. The caller may time out while the target machine is still processing; the response may be lost even though the operation completed.

Therefore, remote APIs must clearly define timeouts, retry behavior, error codes, request identifiers, and behavior when the outcome is uncertain.

## 3. Network Latency: Communication Is Not Instantaneous

### 3.1. Latency and Throughput

**Latency** is the time from when a communication operation begins until a result or relevant data is received. **Throughput** describes the amount of data or number of requests processed per unit of time.

The two quantities are related but distinct. A high-throughput link can still have high latency; a small request may have to wait a long time even if it transmits only a few bytes.

The duration of a network request typically includes multiple components:

- Processing time at the sending application.
- Queueing and processing time at the operating system, network interface card, or intermediary devices.
- Signal propagation time over the network link.
- Processing time at the receiving machine.
- Waiting and transmission time for the response to return.

For an operation that calls multiple services sequentially, latencies add up. If a request must wait for service A, then B, then C, the minimum completion time is typically dominated by the sum of the sequential hops.

### 3.2. Variable Latency and Queueing

Transmission time is not fixed. It changes with distance, network routing, load level, message size, queues, packet loss, and retransmissions. A system can have low average latency while occasionally experiencing very slow requests.

Percentiles such as p50, p95, and p99 help describe latency at different levels:

- p50 is the threshold at which half of the requests complete in that time or faster.
- p95 is the threshold at which 95% of requests complete in that time or faster.
- p99 focuses on the slowest group of requests in a measurement set.

In services with multiple dependent calls, tail latency is especially important. If a data aggregation page must wait for multiple services to reply together, just one slow service can delay the entire request.

### 3.3. A Timeout Does Not Prove the Target Machine Failed

Suppose node A sends an update request to node B. A waits 2 seconds without receiving a response and times out. There are multiple possibilities:

1. The request never reached B.
2. The request arrived, but B is processing slowly.
3. B updated the data, but the response was lost.
4. The response is on its way back, but delayed.
5. B has stopped operating, or the network between A and B is disrupted.

From A's perspective, these cases can look identical: no response has arrived. A cannot rely solely on a timeout to know for sure whether B executed the operation.

This is a critical difference between local function calls and remote calls. With remote calls, **receiving no response does not mean the operation did not happen**.

### 3.4. Retries and the Risk of Duplicate Execution

Retries help overcome transient failures, but if the first request completed and the response was lost, a retry may execute the operation a second time.

For example, a customer clicks "Pay" and the browser sends a request. The server creates the transaction, but the response is lost. If the browser resends the request as a new transaction, the customer could be charged twice.

A common approach is an **idempotency key** (a key identifying safe repeated operations). The client generates a unique code for a logical operation; the server stores the result under that key. If it receives the same key again, the server returns the recorded result or safely continues the workflow instead of producing the side effect again.

Retries should follow key principles:

- Only retry errors that are likely transient.
- Use backoff, typically with jitter, to prevent many machines from retrying simultaneously.
- Set limits on the number of attempts and total duration.
- Attach a stable request ID for a single logical operation.
- Design operations to be idempotent or provide deduplication where appropriate.

## 4. Partial Failure: Part of the System Fails While Other Parts Keep Running

### 4.1. What Is Partial Failure?

On a single computer, when the operating system or power stops, many components lose the ability to operate together. In a distributed system, a single node or link can fail while other nodes continue running. This is **partial failure**.

Common situations include:

- A process crashes while the physical host remains up.
- A server becomes unreachable due to network loss.
- A node keeps running but processes extremely slowly.
- A storage volume fails while the network service remains operational.
- A response is lost on the return path even though the request was executed.

Partial failure is difficult to handle because active components cannot always distinguish whether the remote node has crashed or is merely slow.

### 4.2. Failure Detection Is Only an Informed Guess

Systems typically use heartbeats, health checks, or timeouts to evaluate whether a node is still alive. For example, a coordinator sends periodic heartbeats and marks a node as suspected when no response arrives within a time window.

However, delayed heartbeats can result from network congestion, CPU overload, or a temporarily paused process. If a healthy node is marked failed too early, the system may remove a node that is still processing; if it waits too long, the service may fail to switch to a standby node in time.

Therefore, many systems use states such as **healthy**, **suspected**, and **unavailable** rather than asserting certainty from a single timeout. Failure detection policy is a balance between reaction speed and the risk of false failure reports.

### 4.3. Network Partitions

A **network partition** occurs when some groups of nodes cannot communicate with one another over the network, even though each group can still operate internally. For example, a three-node cluster splits into a group of two nodes and a group of one node.

In this situation, the two-node group can communicate internally but receives no new information from the remaining node. The isolated single node might also continue processing requests if no mechanism stops it from acting independently. If both sides allow writes, state can diverge and cause conflicts when connectivity recovers.

The design must specify which side is allowed to continue processing, which operations must be rejected or delayed, and how state is reconciled after the network returns. Some systems prioritize consistency by requiring a quorum; others accept a weaker consistency level to preserve availability.

### 4.4. Distinguishing Crash Failures and Omission Failures

- **Crash failure:** a process or node stops operating and ceases sending messages.
- **Omission failure:** a message or send/receive operation is dropped, such as a lost packet or a node failing to send a response.
- **Timing failure:** a component responds, but too late relative to the time bound required by the system.
- **Byzantine failure:** a component can behave arbitrarily or send conflicting information, whether due to bugs or malicious control.

Not every system needs to tolerate Byzantine failures. The fault model must be defined according to requirements and deployment environment; overly strong assumptions can make the design unnecessarily expensive, while overly weak assumptions can miss real-world risks.

## 5. No Instant Global View

### 5.1. Distributed State Lives in Multiple Places

In a centralized system, one component can manage the primary state. In a distributed system, state is divided among nodes. Each node knows its local state and the messages it has received, but does not necessarily know every change that just occurred on other nodes.

For example, the inventory service just reduced stock from 10 to 9, while the reporting service has not yet received the update event and still displays 10. Both nodes have a valid local view based on their point in time and the messages they have received; there is no automatically shared instantaneous snapshot across the entire system.

### 5.2. No Perfect Global Clock

Each machine has its own physical clock. Clocks can diverge due to oscillator error, configuration, synchronization delay, and time adjustments. NTP or other time synchronization protocols help reduce skew, but do not turn all clocks into a single perfect and absolute time source.

If machine A records an event at 10:00:00.100 and machine B records an event at 10:00:00.090, one cannot conclude with certainty that B's event occurred before A's event without knowing clock error bounds and synchronization behavior.

Timestamps are useful for observability and business processing, but should not be used as the sole proof of causal order in every system.

### 5.3. Causal Order and the Happens-Before Relation

Instead of attempting to establish an absolute chronological order for all events, a distributed system can describe causal relationships:

- Two events within the same process are ordered by execution order.
- Sending a message happens before receiving that message.
- If A happens before B and B happens before C, then A happens before C by transitivity.

This relation is called **happens-before**. Two events with no happens-before relation in either direction can be considered concurrent in the causal model, even if physical clocks show different times.

For example, node A updates an order and then sends a message to node B. The update on A happens-before B receives the message. However, an independent event on node C may have no causal relationship with those two events.

### 5.4. Lamport Logical Clocks

A Lamport clock assigns a logical counter to events to ensure that if A happens-before B, then A's timestamp is less than B's timestamp. Basic rules:

1. Each node maintains a counter L.
2. Before each local event, increment L by 1.
3. When sending a message, attach the current value of L to the message.
4. When receiving a message carrying timestamp T, update L = max(L, T) + 1.

Lamport clocks preserve causal order in one direction: if A happens before B, then L(A) is less than L(B). The converse does not hold; L(A) less than L(B) is not sufficient to prove A is causally related to B.

To represent causal relationships in finer detail, some systems use **vector clocks**. A vector clock stores counters per node or component; comparing two vectors can indicate whether one event happened before, after, or is incomparable with another. In return, vector size and management overhead grow with the number of tracked components.

## 6. Implications for Protocol and Data Design

### 6.1. Clearly Define State and Data Ownership

When multiple nodes store or update data together, the system must define which data is the source of truth, which node has write authority, and how changes propagate to replicas.

Options may include:

- A single node or group of nodes coordinating write authority.
- Partitioning data by key or range.
- Replicating data across multiple nodes to increase read capacity and fault tolerance.
- Using an event log or synchronization mechanism to propagate changes.
- Using a quorum or consensus protocol to agree on certain decisions.

No single organization fits every workload. The system must balance latency, throughput, availability, consistency level, and operational cost.

### 6.2. Consistency and Availability Under Partitions

When a network is partitioned, nodes on the two sides cannot exchange the information needed to know each other's full state. A system must choose a response aligned with its goals:

- Reject or delay some write operations to protect consistency.
- Continue serving some local reads or writes, then synchronize and resolve conflicts later.
- Require a quorum for an operation to be accepted, preventing a side without enough members from deciding on its own.

The CAP theorem is often used to discuss the choice during a network partition: a distributed system cannot simultaneously guarantee responses to all read/write requests (availability as defined by CAP) and linearizability under all partition scenarios. CAP does not mean a system simply picks two out of three properties at all times; the key point is that when a partition occurs, the design must define which priority is preserved.

### 6.3. Idempotency, Deduplication, and Request Handling

Because responses can be lost, clients often must retry. The system needs to distinguish a new request from a retransmission of the same logical request.

A payment API may accept an `Idempotency-Key`. The server stores the key along with transaction state and result. When it receives an already-processed key, it returns the previous result rather than creating a new payment. For the mechanism to be correct, checking the key and recording the side effect must be coordinated atomically within authoritative storage.

A request identifier does not replace authentication and authorization. The server must still verify that the caller has permission to perform the operation and that the idempotency key is scoped to the right account or session context.

### 6.4. Timeouts, Deadlines, and Backpressure

A timeout bounds how long a component waits for a response. A **deadline** is the final point in time at which the overall operation is still valid. When a request calls across multiple services, the deadline should be propagated or computed consistently to avoid each hop adding another long wait.

**Backpressure** is a mechanism that signals upstream senders to slow down when the receiver or queue cannot process more work. Without bounded queues and backpressure, a system can continue accepting requests, consuming memory and increasing latency until collapse.

Mechanisms such as concurrency limits, bounded queues, rate limiting, circuit breakers, and load shedding help control overload. They do not eliminate network latency, but make the system react in a controlled manner.

## 7. Integrated Example: Distributed Ordering Service

Suppose an e-commerce platform has three services:

- Order Service manages orders.
- Inventory Service manages stock.
- Payment Service processes payments.

An order request may go through these steps:

1. The browser sends an order-creation request to Order Service.
2. Order Service creates an order ID and sends a stock-reservation request to Inventory Service.
3. Inventory Service checks stock and responds.
4. Order Service requests Payment Service to process the payment.
5. Payment Service returns a success or failure status.
6. Order Service updates the order status and returns the result to the browser.

At each step, nodes act independently and exchange messages. One service may time out while another continues running. If Payment Service has already charged the customer but the response is lost, Order Service cannot conclude that the payment failed solely because the wait timed out.

The design needs transaction IDs and idempotency mechanisms to prevent duplicate charges; order states must represent pending or reconciliation-needed steps; services need timeouts, bounded retries, and operational state observability.

If Inventory Service is temporarily unreachable, the system must decide whether to accept the order in a pending-reservation state or reject it immediately. If the network is partitioned, services cannot share an instant global view of the order. Update events may arrive late and reporting dashboards may temporarily show stale data.

This example shows that reliability comes not from assuming the network always works, but from clearly defining intermediate states, failure handling, and recovery rules.

## 8. Common Misconceptions

**"A timeout means the server did not execute the request."** A timeout only indicates that the caller did not receive a response within the time limit. The server may have already completed the operation.

**"Resending a request is always safe."** Retries can create duplicate side effects if the request is not idempotent or lacks deduplication.

**"A missing heartbeat proves the other node is dead."** Missing heartbeats can result from a stopped node, network disruption, or slow processing. It is a signal for suspicion, not absolute proof in an asynchronous environment.

**"Machine clocks are the same, so timestamps determine event order."** Physical clocks have skew and drift. Causal order must be inferred from send/receive relationships or appropriate logical clocks.

**"A distributed system always has an up-to-date global state."** Each node only knows its local state and received messages. Data replicas may lag, and there is no free instantaneous snapshot.

**"CAP requires every system to pick exactly two properties."** CAP focuses on the trade-off between linearizability and availability during a network partition. Outside partition events, systems can achieve various combinations of properties.

**"More nodes always mean a faster system."** Distribution can increase scalability, but network communication, synchronization, replication, and coordination add latency and overhead.

## 9. How to Analyze a Distributed System

When reviewing an architecture or investigating an incident, ask these questions in order:

1. **Components:** what nodes and services exist? Which state does each node own?
2. **Communication:** do nodes use request/response, message queues, streams, or another protocol?
3. **Latency:** which hops lie on the sequential path? Are p95/p99 and deadlines measured?
4. **Failures:** what happens if a request or response is lost, a node restarts, or the network partitions?
5. **Retries:** are requests idempotent? How does the system detect duplicate submissions?
6. **Time and ordering:** is causal ordering required? Are physical timestamps sufficient or are sequence numbers, Lamport clocks, or vector clocks needed?
7. **Data:** where is the source of truth? How are replicas updated? What consistency level does the system accept?
8. **Overload:** are queues bounded? Are backpressure, rate limiting, and load shedding in place?

Not every application needs distributed consensus, vector clocks, or multi-region architecture. Mechanisms should be chosen based on actual requirements and the failure model the system must tolerate.

## 10. Connecting to Computer System Foundations

The characteristics of distributed systems extend concepts covered in other areas:

- **CPU, processes, and threads:** each node has local execution scheduling and resource contention.
- **Operating systems:** sockets, network buffers, timeouts, and drivers form the foundation for processes to communicate over the network.
- **Memory and storage:** each node has separate RAM state and persistent data; replicating data introduces replica synchronization challenges.
- **Computer networks:** latency, packet loss, routing, throughput, and partitions directly impact service behavior.
- **Virtualization and containers:** multiple logical nodes may run on the same physical infrastructure, yet host failures and shared failure domains must still be accounted for.
- **Cryptography and secure channels:** node authentication, message protection, and replay protection make inter-service communication more trustworthy.
- **Data management:** transactions, WAL, replicas, and recovery must coordinate when data is stored across multiple nodes.

A distributed system lacks an instant global view because each node observes only its local state and messages arriving with non-constant latency. Accepting this characteristic as a design condition enables clearer protocols for timeouts, synchronization, consistency, and failure recovery.
