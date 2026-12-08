# What Is a Distributed System and How Does It Differ from a Multithreaded Process

A **distributed system** consists of multiple independent computers or processing nodes collaborating over a network to provide a service or accomplish a shared task. Each node has its own processor, memory, and execution state. Nodes exchange information via messages, such as HTTP requests, Remote Procedure Calls (RPC), or messages through a queue.

A **multithreaded process** also has multiple threads of execution working concurrently, but the threads belong to the same process and share the process's address space. They can exchange data by reading and writing shared memory directly, provided conflicting accesses are properly synchronized.

The core difference lies in the coordination boundary: threads within a single process typically rely on shared memory and operating system synchronization primitives; nodes in a distributed system rely on the network and message protocols. This difference changes how programs are designed, how failures are handled, performance, and reliability.

## 1. Recognizing a Distributed System

A system is considered distributed when multiple independent execution components collaborate so that a user or application sees a unified service. The components may reside on multiple physical machines, virtual machines, or containers; what matters is that they have separate execution boundaries and communicate with one another through a message-passing mechanism.

For example, an online store might include:

- A frontend service receiving requests from the browser.
- A catalog service providing product information.
- An order service recording purchase orders.
- A payment service communicating with a payment gateway.
- A database and a message queue storing or handing off work.

These services can run on different machines and be deployed, started, or scaled independently. When a user places an order, they coordinate over the network to complete a shared workflow.

```mermaid
flowchart LR
    U[Browser] -->|HTTP| G[API Gateway]
    G -->|Request| O[Order Service]
    O -->|Check product| C[Catalog Service]
    O -->|Request payment| P[Payment Service]
    O -->|Write order| D[(Order Database)]
    O -->|Publish event| Q[Message Queue]
    Q --> N[Notification Service]
```

This diagram illustrates the logical components. In a real deployment, a component may have multiple replicas, multiple components may reside on the same machine, and the message path may pass through load balancers or intermediary layers.

A distributed system does not necessarily span multiple countries. A server cluster inside the same data center is also a distributed system if independent nodes coordinate over a network. Conversely, a computer with multiple CPU cores or a process with multiple threads does not automatically become a distributed system.

## 2. How Does a Multithreaded Process Work?

A process is an execution environment managed by the operating system. It has a virtual address space and resources such as program code, data, heap, and open files. Threads inside a process have their own CPU state and stack, but share access to the common memory regions of the process.

For example, an application has two threads handling two parts of a job. Both can read a data structure in the heap, update a shared counter, or enqueue work into an in-memory queue. This exchange is fast because there is no need to send data over the network or transfer data to an independent process.

However, shared memory also introduces contention. If two threads update the same variable without proper synchronization, the program can suffer from a data race or execution-order bugs. Mutexes, semaphores, atomic variables, and condition variables are commonly used tools for coordination.

```mermaid
flowchart TB
    P[Application Process<br/>Single address space]
    P --> M[Shared code and data]
    P --> H[Shared heap]
    P --> T1[Thread A<br/>Private registers and stack]
    P --> T2[Thread B<br/>Private registers and stack]
    T1 -->|Read / write| H
    T2 -->|Read / write| H
    T1 -.-> L[Mutex or atomic]
    T2 -.-> L
```

The operating system schedules threads onto CPUs. On a single core, threads can interleave execution; on multiple cores, they can execute in parallel. Whether running on one or multiple cores, the threads still belong to the same process and can access shared memory according to the process's permissions.

## 3. Nodes in a Distributed System Communicate via Messages

In a distributed system, each node has its own address space. One node cannot take a pointer into another node's memory and access it directly like two threads in the same process. To exchange data, nodes must send messages over a communication medium such as Ethernet, Wi-Fi, or a data center's internal network.

A message typically goes through these steps:

1. **Create the request:** the application packages the data to send, such as customer ID and product ID.
2. **Serialization:** the data is converted into a transmittable format, such as JSON, Protocol Buffers, or a custom binary format.
3. **Transmit over the network:** sockets, HTTP, RPC, or a queueing system transfer the data to the destination node.
4. **Decode and process:** the receiving node validates, decodes the message, and then executes the work.
5. **Return a result or emit an event:** the destination node sends a response or emits a new message for another component to continue processing.

Two common communication patterns are:

- **Request–response:** the caller sends a request and waits for a result. HTTP and many RPC styles operate under this model.
- **Asynchronous communication:** the sender places a message into a queue or event stream and continues its work; the receiver processes it when ready. This reduces direct temporal coupling between two components, but requires managing delivery, ordering, and duplicate handling.

```mermaid
sequenceDiagram
    participant A as Service A
    participant N as Network
    participant B as Service B
    A->>N: Send serialized request
    N->>B: Deliver message
    B->>B: Decode and process
    B-->>N: Send response
    N-->>A: Deliver response
```

A message must have a format and meaning understood by both sides. Because services may be developed or deployed independently, the protocol must specify data fields, data types, versioning, error reporting, and compatibility limits.

## 4. Comparing a Distributed System and a Multithreaded Process

| Aspect | Multithreaded Process | Distributed System |
| --- | --- | --- |
| Components | Multiple threads within the same process | Multiple independent nodes or processes collaborating |
| Memory | Shares the process's address space | Each node has its own memory and address space |
| Communication | Shared-memory reads/writes, internal queues, synchronization primitives | Sending messages over the network, RPC, HTTP, or queues |
| Synchronization | Mutex, semaphore, atomic, condition variable | Protocols, distributed locks, quorums, message orchestration, or distributed transactions |
| Latency | Usually lower because network transmission is unnecessary | Usually higher and more variable due to the network and processing on another node |
| Failures | Thread or process failure; memory errors can affect the entire process | A single node or network link can fail while other nodes keep running |
| Scaling | Usually scales within the limits of a single machine, CPU, and memory | Can add machines or service replicas to increase capacity |
| Data management | Can use shared data structures | Must define storage location, replication, synchronization, and consistency rules |
| Operations | Primarily within the scope of a single machine and OS | Requires network monitoring, multi-node management, deployment, configuration, and failure recovery |

Logical boundaries do not always match hardware boundaries. Multiple independent processes on the same machine can communicate via sockets; multiple containers can run on the same host yet still communicate over a virtual network. Conversely, a multithreaded process can utilize multiple CPU cores while remaining a program running inside a single process environment.

## 5. Why Does the Network Change Failure Handling?

In a multithreaded process, if one thread needs data from another thread, it typically reads a shared memory region or waits on a synchronization condition. When two threads are on the same machine, the operating system can manage scheduling and synchronization within the same environment.

In a distributed system, when a node sends a request and receives no response, the sender cannot easily know for certain what happened. The receiving node might have shut down; the network might be interrupted; the message might have been lost; the receiving node might have finished processing but the response was lost; or the receiving node might still be processing slowly.

This is **partial failure**: part of the system can stop working while the rest keeps operating. A distributed system must be designed to detect and handle this uncertainty.

Several key principles:

- **Timeouts:** do not wait indefinitely for a response. Every network operation needs a time limit aligned with the service objective.
- **Controlled retries:** retries may be used for transient failures, typically with backoff and a maximum retry count to avoid adding load when the system is overloaded.
- **Idempotency:** design operations so that resending the same request does not cause unintended repeated side effects. For example, an order-creation request includes an idempotency key to identify retries.
- **Circuit breakers:** temporarily stop calling a service that fails repeatedly to prevent resource exhaustion and give that service time to recover.
- **Monitoring and tracing:** use logs, metrics, and distributed tracing to follow requests across multiple services.

Retries do not automatically guarantee that an operation executes only once. If the receiver completed the work but the response was lost, a retry may run the work again. To avoid creating an order or charging twice, the application must identify requests and persist processing state consistently.

## 6. Latency, Bandwidth, and Communication Limits

Network communication has a different cost profile than in-process memory access. A single service call may include data encoding time, traversal through multiple network devices, queueing at the receiving node, business processing, and response transmission. Therefore, total response time is not just the CPU time spent executing a function.

Two concepts to distinguish:

- **Latency:** the time from sending a request until receiving a response or completing an operation.
- **Bandwidth:** the amount of data that can be transmitted per unit of time.

A high-bandwidth link can still have high latency. Conversely, a small message can be transmitted quickly yet the system remains slow if it must make too many sequential service calls.

For example, a product detail page might call the catalog, pricing, and inventory services. If three independent requests are sent sequentially, the waiting time can be close to the sum of all three calls. If sent in parallel and the results combined, the waiting time can be close to the slowest call, though increased load and handling when only one service fails must be considered.

Common techniques to control communication costs include reducing the number of network calls, batching requests, caching appropriate data, processing asynchronously, limiting message sizes, and placing frequently communicating services close to each other on the network.

## 7. Data Consistency and Replication

To increase availability or fault tolerance, distributed systems often keep multiple copies of data across different nodes. For example, a database may have a primary node accepting writes and replica nodes serving reads. When data changes on the primary node, those changes must be propagated to the replicas.

Replication raises the question: when a node just wrote data, when will other nodes see the change?

- **Strong consistency:** the system enforces rules so that read operations observe write results in a guaranteed order within the chosen consistency model.
- **Eventual consistency:** if no new updates occur and data propagation continues to succeed, replicas will eventually converge to the same value. During the convergence window, a read may receive stale data.

Eventual consistency does not mean data is allowed to be permanently wrong. The system still needs conflict-resolution rules, lost-update detection, and replica recovery. Conversely, strong consistency generally requires more coordination among nodes, which can increase latency or reduce availability during a network partition.

A system must choose its consistency model according to business requirements. Leaderboards or view counts may tolerate brief update delays; account balances or payment states usually require stricter rules to avoid invalid outcomes.

## 8. Coordinating Without Shared Clocks or Shared Memory

Machines in a distributed system have their own clocks. Clocks can drift apart and their rates can vary. Therefore, timestamps from two machines are not always sufficient to determine accurately which event happened first. Time synchronization via NTP or other mechanisms reduces skew, but does not create a perfect global clock.

When logical ordering is needed, systems can use monotonically increasing sequence numbers, data versions, ordered logs, or logical clocks. In systems requiring agreement on a value, consensus algorithms such as Raft or Paxos allow a group of nodes to reach a shared decision under specific fault and network assumptions.

Consensus algorithms incur message-passing overhead and require enough active nodes to form a quorum. They do not eliminate network failures; they provide rules so nodes can continue making safe decisions under modeled failure conditions.

## 9. Scalability and Reliability

Distributed systems are often built to increase processing capacity or keep a service available when a component fails.

- **Vertical scaling (scale up):** increasing CPU, RAM, or storage capacity on a single machine.
- **Horizontal scaling (scale out):** adding machines or service replicas to share the load.
- **Load balancing:** distributing requests across multiple active replicas.
- **Redundancy and failover:** keeping standby components to continue serving when the primary component fails.
- **Data partitioning (sharding):** splitting data into parts placed on multiple nodes to increase storage or processing capacity.

These techniques introduce coordination overhead. For instance, adding read replicas can increase read throughput, but requires data synchronization. Adding application servers can increase request handling capacity, yet downstream services such as the database may become a bottleneck. Simply having multiple machines does not guarantee high reliability if all of them depend on a single database or a single network path.

## 10. Containers and Virtual Machines in Distributed Systems

Virtual machines and containers help package, deploy, and isolate system components. A service can run inside a container, be orchestrated across multiple hosts, and communicate with other services over the network. A virtual machine provides its own guest operating system environment; a container typically shares the host operating system's kernel while using namespaces and cgroups for isolation and resource limits.

Placing two containers on the same machine does not turn them into two independent physical machines. Nevertheless, if they are designed as two separate services communicating over network protocols, they still have communication boundaries similar to a multi-service system. When evaluating reliability, one must distinguish container failures, process failures, host failures, and network zone failures: multiple containers on the same machine can still fail together if the host goes down.

Orchestration platforms such as Kubernetes support deploying multiple replicas, service discovery, internal load balancing, and restarting workloads. They aid in operating distributed systems, but do not automatically solve every problem regarding data consistency, business transactions, or duplicate message handling.

## 11. When to Use Multithreading, When to Distribute?

A multithreaded process is suitable when tasks need to share data frequently, run within a single application, and can exploit the CPU or I/O of a single machine. It is usually simpler and has lower communication overhead, though it requires managing memory contention and the resource limits of that machine.

A distributed architecture is suitable when there is a need to deploy independent services, scale beyond a single machine's limits, serve users across multiple regions, or increase fault tolerance using multiple nodes. In return, the design must account for network latency, partial failures, data replication, secure communication, and operating multiple components.

Both approaches can coexist. A distributed service may run across multiple machines; on each machine, each process uses multiple threads to utilize CPU cores. In that case, the application must both synchronize memory within each process and design protocols and failure handling across nodes.

## 12. Illustrative Scenario: Order Processing

Suppose an application receives a purchase order request. Inside the order service, a thread pool may handle multiple requests concurrently. The threads share connection pools and an in-process cache; these structures require appropriate synchronization.

When inventory checks and payment processing are needed, the order service sends requests over the network to the inventory service and the payment service. These services may reside on different machines, have their own databases, and be deployed independently. If the payment request times out, the order service cannot conclude solely from the timeout that the transaction failed: the payment side may have already charged the account while the response was lost. A unique transaction ID, idempotent operations, and a reconciliation process help handle that situation more safely.

This example shows two coordination layers existing side by side:

1. **Inside a process:** threads share memory and synchronize using OS or language primitives.
2. **Between services:** processes exchange messages over the network, managing timeouts, retries, transaction states, and partial failures.

## Key Takeaways

- A distributed system consists of multiple independent nodes or processes collaborating over a network to provide a shared service.
- Threads within the same process share an address space; distributed nodes have separate memory and communicate via messages.
- The network introduces latency, message loss, and partial failures; timeouts and retries must be paired with idempotency design and monitoring.
- Data replication increases capacity or fault tolerance, but introduces consistency and conflict-resolution challenges.
- Distributed systems can use containers, virtual machines, and multiple threads inside each service; these techniques solve different layers of problems.
- Choosing multithreading or distribution depends on data-sharing requirements, scalability, reliability, and operational cost.
