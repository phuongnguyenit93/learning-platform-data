# Distributed Systems, Independent Nodes, and Partial Failures

## 1. A Service Across Multiple Machines: Why Is It Harder Than a Single Program?

Imagine an online learning platform serving thousands of students. A "complete lesson" request might pass through multiple components:

~~~text
Student browser
        |
        v
   API Gateway / Load balancer
        |
        v
   Learning Progress Service
        |
        +-------------------> Primary database
        |
        +-------------------> Event queue
                                  |
                                  v
                            Certificate worker
                                  |
                                  v
                            Notification service
~~~

These components may run in **different processes, servers, deployment zones, or administrative domains**, communicating over a network. If the network between the API and the DB is slow, the API may time out. If the certificate worker stops, the student can still view the lesson, but the certificate is not issued yet. If the success response is lost, the browser does not know whether the operation was saved.

That is the fundamental difference: in a **distributed system**, components can **operate, slow down, fail, or recover independently**; no single node can directly observe every state at one exact common instant.

This lesson belongs to the **Distributed Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. The goal is to build computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; and from there connect these concepts to how programs operate on operating systems, networks, databases, and real-world problems.

The lesson focuses on three ideas:

1. A **distributed system** consists of multiple nodes exchanging messages to coordinate toward a shared goal.
2. **Independent nodes** have their own state, clock, execution schedule, and failure/restart behavior; independent does not mean sharing no dependencies.
3. **Partial failure** occurs when part of the system has a problem while other parts keep working, making the overall system state **harder to reason about** than a "stop everything together" failure.

### 1.1. Learning Objectives

After this lesson, learners can:

- Explain what node, process, service, message, network link, cluster, and replica mean.
- Distinguish a node's **local state** from the entire system's **global state**.
- Analyze a request path and list the points that can fail independently.
- Distinguish **crash**, **omission**, **delay**, **network partition**, **crash-recovery**, and **Byzantine behavior** at an introductory level.
- Explain why a timeout is **suspicion** rather than certain proof that a node has died.
- Identify the milestones **sent**, **received**, **processed**, **committed**, and **responded**.
- Understand why retries can create duplicate messages and why idempotency/acknowledgment must be designed according to a contract.
- Briefly distinguish replication, consistency, availability, quorum, and network partition without assuming every system has the same guarantees.
- Read a failure propagation diagram and choose appropriate timeouts, retries, circuit breakers, queues, or failover mechanisms.
- Design a practical workflow that records learning progress, emits events, and recovers when a service fails.
- Propose metrics, traces, and test cases to detect **partial failure**.

### 1.2. Scope and Limitations

This is an **introductory** lesson. Topics such as Raft, Paxos, consensus proofs, linearizability proofs, and transaction protocols are introduced intuitively to show relationships between concepts; they do not replace full protocol specifications or implementations.

The Python code examples illustrate mechanisms and design rules, not a production service with built-in TLS, authentication, persistent storage, and full fault tolerance. Claims about a specific system must always be checked against the **contract of the DBMS, API, library, and deployment environment** in use.

## 2. Definition of a Distributed System

A pragmatic understanding:

> A distributed system is a collection of computing nodes capable of operating relatively independently, communicating via messages and coordinating to provide a shared function.

From this definition, there are key elements:

- **Multiple nodes:** each node holds its own portion of state/execution.
- **Communication:** data travels across channels such as a network, IPC, or message broker depending on the boundary under consideration.
- **No obvious shared memory:** two different machines do not automatically read each other's `counter` variable directly like two threads in the same process.
- **Local progress and time:** each node has its own scheduler, memory state, and message arrival times.
- **Shared goal:** the set of nodes cooperates to fulfill requests that users perceive as a single service.

### 2.1. Familiar Examples

| System | Nodes/parts that can be independent | Coordinate to do what? |
| --- | --- | --- |
| E-commerce website | Frontend, API, DB, cache, queue, payment service | Create and pay for orders |
| Learning platform | Student API, progress DB, grading worker, notification | Record and notify results |
| Distributed file system | Storage nodes, metadata servers, clients | Split data and maintain multiple copies |
| Chat service | Gateway, message services, DB, push workers | Send/sync messages |
| Replicated database | Primary/leader and replicas | Replicate data, serve reads/failover |
| Batch analytics | Coordinator, multiple workers, storage | Partition data and aggregate results |

Components do not have to be in **different cities**. Two independent processes on the same machine can also use a message-passing architecture; however, if they lose power together or share a kernel, they do not experience the same independent failure modes as two machines in different zones.

### 2.2. What Is Not Enough to Be Called Distributed?

A program with 100 threads in **one process** has concurrency/parallelism, but does not automatically have all the characteristics of a multi-node networked system. Threads typically share memory, can use mutexes, and share certain process-level failures.

A website with many endpoints where all logic runs in one process and one DB is not automatically considered "distributed" just because it has many modules. You must examine the actual **execution, communication, and failure boundaries**.

### 2.3. "One Service" Is Not Necessarily "One Node"

An API service might run 20 **replica instances** across 20 machines/pods. Conversely, one machine might run multiple service processes. Therefore:

- `service` is the provided function/contract.
- `instance` is a single running execution of a service.
- `node` is typically a unit considered in a protocol or deployment: a process, machine, or cluster member depending on context.

Always state clearly **what is being treated as a node** when discussing how many failures a system can tolerate.

## 3. Why Use Multiple Nodes?

Main motivations:

1. **Scalability:** distribute request or data load across multiple machines.
2. **Availability:** aim to keep serving when some components fail.
3. **Durability:** store multiple copies and use suitable recovery mechanisms.
4. **Geographic latency:** place components or replicas closer to users/data sources.
5. **Separation of responsibilities:** isolate grading, progress, reporting, and email-sending services.
6. **High-volume processing:** split batch/map-reduce/stream processing tasks.

But every benefit has a **cost**:

- Must handle **network failures** and requests with unknown outcomes.
- Must determine which data is the source of truth and which replicas may be stale.
- Observability and debugging are harder because logs reside on multiple nodes.
- Limits on direct synchronization between nodes make event ordering harder to reason about.
- Deploying and securing multiple components is more complex.
- Network, serialization, consensus, or cross-service transaction overhead can be large.

**Do not turn every small application into microservices** just because splitting across many nodes looks flexible. Without a specific need, a well-designed monolithic application can be simpler, easier to keep transactional, and easier to operate.

## 4. Independent Nodes: Independent in What Aspects?

In a distributed system, nodes do not need to synchronize step-by-step using a single clock or a single shared variable.

### 4.1. Independent Execution Schedules

Node A may be executing on CPU, node B waiting on file I/O, and node C restarting. Each node makes progress according to its scheduler and resources.

~~~text
Relative time ------->
Node A: process --- send M1 ------- process M2 ---+
Node B: wait ------ receive M1 --- write DB ------+
Node C: --------------- restart ---- receive M3 --+
~~~

There is no rule that "A's third step happens at the same time as B's third step."

### 4.2. Local State

Each node knows more reliably about:

- Its own memory/state.
- Results of local operations confirmed by local APIs.
- Messages it **has received** or successfully handed off at the communication boundary in use.
- Its own local clock and counters.

Node A **does not directly know** whether B's DB has committed, unless the protocol gives A a sufficiently reliable result per the contract.

### 4.3. Independent Failure Paths

One process can crash while another host remains alive. One subnet can lose connectivity to the DB while nodes inside that subnet can still call one another. A nearly full disk stops node X from writing while node Y keeps returning results.

### 4.4. "Independent" Does Not Mean Having No Shared Dependencies

Two instances on two machines may still depend on:

- The same DB primary.
- The same DNS server or certificate authority.
- The same power source, network zone, or availability zone.
- The same secrets/configuration service.
- The same load balancer.
- The same network storage system.

This is **shared fate** or common-mode failure: a failure in a shared component can disable both instances even if neither instance crashed on its own.

### 4.5. Independent Nodes Still Need Coordination Contracts

Coordination can rely on:

- Request/response over HTTP/gRPC.
- Message queues/event streams.
- Shared databases or distributed storage.
- Leader/replication protocols.
- Synchronized transactions or state machines.

Independence is a property of **lifecycle and execution paths**, not a promise that nodes will always produce consistent results without a protocol.

## 5. Local State and Global State

Consider two nodes:

~~~text
Node A: order_status = "submitted"
Node B: order_status = "paid"
~~~

Without knowing which portion of data A and B hold, how update versions work, and which messages are in transit, you cannot look at those two strings alone and declare the whole system right or wrong.

### 5.1. What Does Global State Include?

Intuitively, **global state** includes:

- The local state of all nodes within the scope under consideration.
- The state of message channels: messages in transit, sent but not yet received, etc.
- Protocol information about ordering/versions needed for interpretation.

No single node can take a snapshot of "the entire system at the exact same nanosecond" merely by reading its own local variables.

### 5.2. Example: Transferred Money Not Yet Appearing at the Receiver

~~~text
A sends record-progress command -> message on the network -> B not yet received

A observes: send called, succeeded in local buffer.
B observes: no update yet.
Global state: message may be in transit.
~~~

If you only read A and B and ignore **messages in transit**, you might mistakenly think the message was lost.

### 5.3. Why Is Observing Global State Hard?

- There is no perfectly accurate global physical clock.
- Querying each node's state also takes time.
- State changes while you are measuring it.
- Messages may arrive in a different order.
- A node may not respond because the network is slow or because it crashed.

**Distributed snapshot** problems address capturing a consistent state under specific assumptions; you cannot simply call three APIs simultaneously and treat the result as an atomic snapshot.

## 6. Network Messages Differ from In-Process Function Calls

In a local program:

~~~python
result = calculate_score(submission)
~~~

If the function is pure, with no I/O or external state, the result is tied fairly clearly to the local execution flow and memory.

When replaced by a service call:

~~~text
result = remote_score_service.calculate(submission)
~~~

the actual operation may involve:

~~~text
serialize request
     |
     v
network send
     |
     v
remote kernel receive
     |
     v
remote service decode / validate
     |
     v
remote processing / DB
     |
     v
serialize response
     |
     v
network return
     |
     v
client decode response
~~~

### 6.1. Potential Failure Points

- Serialization incompatible with schema/version.
- DNS, routing, or TLS handshake error.
- Connection refused/dropped or timed out.
- Remote service busy, crashed, or lacking permissions.
- Remote DB slow or rejecting the transaction.
- Response generated but fails to reach the client.
- Client receives response but does not understand the protocol version.
- Caller times out even while the remote side is still working.

Therefore, a remote call should not be designed like a local function call that is merely "slightly slower." It must have appropriate **timeouts, error contracts, retry policies, idempotency, and observability**.

### 6.2. "Sent" Differs from "Processed"

| Milestone | What can be known | What is not yet certain |
| --- | --- | --- |
| Client puts request into send buffer | Local API accepted bytes per contract | Whether the server has read it |
| Server receives full request | Data reached the server's receive layer | Whether business logic succeeded |
| Server starts processing | Handler is running | Whether it will commit |
| DB reports commit success | Transaction reached commit per DB contract | Whether the client received the notice |
| Server sends response | Response was handed to the send layer | Whether the client received/read/recorded it |
| Client receives application ACK | Server committed a state described by the ACK | Whether all replicas or secondary systems are updated |

Protocol design must define **which milestone an ACK confirms**, rather than merely naming a message `success`.

## 7. Network: Latency, Bandwidth, and Uncertainty

Two nodes typically connect over a network with finite **latency** and **bandwidth**.

### 7.1. Latency vs. Bandwidth

- **Latency:** the time interval from sending a request to a defined response milestone.
- **Bandwidth:** the amount of data that can be transmitted per unit of time.

A small message can take noticeable time due to round-trips, handshakes, or scheduling. A large data stream, on the other hand, can be limited by bandwidth.

### 7.2. Latency Variability

Network latency varies due to:

- Router/switch queues.
- Bandwidth contention.
- Retransmissions.
- Load balancers and TLS.
- Garbage collection or process scheduling on the server.
- DB locks/I/O on the request path.
- Faults and routing changes.

A slow request **does not immediately prove** the network path is slow; the cause may be the server or the DB.

### 7.3. The Network Does Not Promise Every Message Arrives Exactly Once

Depending on protocol/layer:

- UDP can lose, duplicate, or reorder datagrams.
- TCP provides an ordered byte stream within **one active connection**, but has no built-in knowledge of application message boundaries and does not promise a business request is executed exactly once.
- A message broker may redeliver after a timeout/consumer crash depending on its contract.
- Switching to a new connection does not automatically recover the semantics of "whether the old request committed."

You must distinguish **byte delivery**, **message delivery**, and **business effect**.

### 7.4. Common Confusion About Timeouts

If a client sets a 500 ms timeout and gets no response, several possibilities exist:

~~~text
(1) the request never reached the server.
(2) the request arrived but is waiting in a queue.
(3) the server is running and will finish at 700 ms.
(4) the server already committed, but the response was lost.
(5) the server crashed before committing.
(6) the client could not read the response in time because it was busy itself.
~~~

A timeout only indicates **no result was seen before the deadline** from the caller's perspective.

## 8. Concurrency and Nondeterminism of Event Ordering

Multiple nodes can process messages interleaved. Without a sufficiently strong causal relationship or ordering protocol, two observers may see different orders.

### 8.1. Two Requests Updating the Same Object

~~~text
Client A: sends "set status = completed"
Client B: sends "set status = cancelled"

Service X receives A before B.
Service Y receives B before A.
~~~

If both services are allowed to overwrite status arbitrarily without conflict resolution/versioning rules, data can diverge.

### 8.2. Send Order Is Not Necessarily Processing Order

Even if one node sends M1 then M2, the two messages may travel through different channels/queues or be handled by workers with different latencies. **Completion order does not automatically equal send order**.

On the same TCP connection, bytes keep order within the connection stream per contract, but **application processing** can still run in parallel and produce side effects in a different order.

### 8.3. When Is Ordering Needed?

Not everything needs a global order:

- Counting views from independent students may allow parallel processing.
- Updating the state of the **same submission** may require versions or a state machine.
- Payments may require serializable/atomic constraints on the involved accounts.
- Investigation logs may require correlation IDs and causality, not just timestamps.

**Do not pay the cost of system-wide coordination** if the real requirement is only preserving order per business key.

## 9. What Is Partial Failure?

**Partial failure** occurs when some components cannot perform their work as expected while other components can still operate.

~~~text
                User
                  |
            Load balancer
              /       \
           API A      API B
             |          |
             X          v
        Cannot reach   Cache still
            DB          readable
             |
       Writes interrupted
~~~

In the example, API B can still serve some cache reads while API A cannot write to the DB. You cannot simply slap a single `system_up=True/False` label on it and describe the whole situation adequately.

### 9.1. Partial Failure Differs from Total Failure

A single-process crash typically stops every function running inside that process together. In a distributed system, one node may crash while another group of nodes keeps running; one network link may drop while others keep working.

Consequences:

- The system can **serve some functions while failing others**.
- Nodes can observe **different states** for an event.
- A workflow can **partially succeed**.
- One node may **not know** whether another node is dead or merely slow.

### 9.2. An Alive Process Is Not Necessarily Ready to Serve

An instance returning 200 on a `/health` endpoint does not prove the DB, queue, and dependencies are all ready. You should distinguish:

- **Liveness:** the process/mechanism is still running.
- **Readiness:** the instance is eligible to receive traffic per contract.
- **Dependency health:** whether dependent systems are usable.
- **Business health:** whether actual business flows succeed.

### 9.3. Example of Partial Success

~~~text
(1) DB records lesson progress completed      -> SUCCESS
(2) Worker issues certificate                 -> FAILED
~~~

If completing the lesson is the core task, the system can keep step (1) and retry step (2). If business rules require both to be inseparable, an appropriate coordination/commit mechanism must be designed. **Two calls to two services do not implicitly form an atomic transaction.**

## 10. Common Failure Models

| Failure type | Example | What to watch for |
| --- | --- | --- |
| **Crash-stop** | Node stops and does not return in the model | Peers may not yet know it stopped |
| **Crash-recovery** | Node stops then restarts | RAM is lost; durable state may recover |
| **Omission** | Fails to send/receive a message | May be due to sender, network, receiver, or middleware |
| **Timing failure** | Reply arrives after deadline | Late differs from wrong result |
| **Network partition** | Two groups of nodes cannot coordinate over the network | Either group may still run internally |
| **Byzantine failure** | Node sends arbitrarily wrong or conflicting info | Stronger than crash faults; needs dedicated fault tolerance |
| **Common-mode failure** | Multiple replicas fail together due to misconfiguration | Nodes do not fail independently |

### 10.1. Crash-Stop and Crash-Recovery Are Not the Same

In **crash-stop**, once a node stops it does not rejoin in the model. In **crash-recovery**, a node can reboot and continue, but must handle sessions, leases, logs, checkpoints, and unfinished state.

A restarted worker may re-read old work or receive duplicate messages; restarting **does not automatically tell it** whether the operation before the crash committed.

### 10.2. Omission and Message Loss

Absence of an ACK does not prove a message never arrived. Possibilities include the sender never sent it, the message is in transit, the receiver is busy, the receiver committed but the ACK was lost, or a protocol error occurred.

### 10.3. Network Partition

~~~text
Group A                         Group B
+-----------------+             +-----------------+
| Node 1   Node 2 |   X X X X   | Node 3   Node 4 |
+-----------------+             +-----------------+
       |                               |
    Nodes A                         Nodes B
  still talk                      still talk
  internally                      internally
~~~

Each side may believe the other is down. If both claim write authority without coordination, **split brain** can occur.

### 10.4. Byzantine Is Not the Default Failure Model for Every System

A Byzantine node can send different values to different peers or behave arbitrarily with respect to the protocol. Protocols that only tolerate crash faults **do not automatically tolerate** Byzantine faults. When saying "tolerates f faults," you must state the **failure model and assumptions**.

### 10.5. Correlated Failures

Three instances on three machines that share one DB, one broken configuration, or one DNS server can still fail together. Replica count alone does not create fault tolerance if all replicas have a **single point of failure**.

## 11. Timeouts Do Not Prove a Node Is Dead

A sends a request to B and receives no response after 2 seconds:

~~~text
Node A                                   Node B
  |-------------- request -------------->|
  |                                      |
  |          ... no ACK seen ...         |
  |                                      |
  |---- TIMEOUT on A's side              |
~~~

Multiple scenarios yield this same observation:

1. The request was lost before reaching B.
2. The request reached B and is waiting in a queue/DB.
3. B committed, but the response was lost.
4. B is paused by the scheduler/GC.
5. B crashed before or after the operation.
6. A has a network issue or could not read the response in time.

**A timeout only says A did not receive a result in time**; it is insufficient to prove B is dead or that the operation definitely did not happen.

### 11.1. Synchronous and Asynchronous Models

- **Synchronous model:** assumes known upper bounds on processing/transmission time within the model.
- **Asynchronous model:** no known fixed bound on message delay/scheduling; a finite timeout cannot reliably distinguish slowness from a crash.
- **Partially synchronous model:** suitable timing bounds may hold after an unknown period, or a bound exists whose exact value is unknown.

Distributed theorems and protocols depend heavily on these assumptions.

### 11.2. Short or Long Deadlines Both Have Trade-offs

| Short deadline | Long deadline |
| --- | --- |
| Detects suspicion/fallback faster | Avoids some false positives under slow load |
| Easily times out healthy nodes by mistake | Users wait longer when a node truly fails |
| Easily triggers retry storms | Holds resources waiting longer |
| Easily causes failover churn | Slow to restore service when a peer is lost |

Set deadlines based on p95/p99, end-to-end budgets, common failures, and retry policies. No single optimal value fits every network.

### 11.3. Do Not Equate Timeout with Failure

For a write command, distinguish `SUCCEEDED`, `FAILED` when certain, and `UNKNOWN/PENDING` when inconclusive. If the state is UNKNOWN, **looking up by request ID** or reconciliation is usually safer than "writing again as a brand-new command."

## 12. Heartbeats and Failure Detectors

A **heartbeat** is a periodic message a node sends to report that it is still operating according to part of a protocol.

~~~text
Node B sends:   t=0 HEARTBEAT
                t=1 HEARTBEAT
                t=2 HEARTBEAT
                t=3 [network slow]
                t=4 HEARTBEAT arrives late

Node A sees:    t=2 last seen
                t=3.5 suspects B
                t=4 B heartbeat resumes
~~~

### 12.1. Failure Detectors Can Suspect Wrongly

Under slow network conditions, A may **suspect** B even though B has not crashed. Missing heartbeats quickly enough **is not absolute proof of death** without strong timing assumptions.

### 12.2. Python Model Measuring Only Local Time

~~~python
import time


class HeartbeatObserver:
    def __init__(self, suspect_after: float):
        if suspect_after <= 0:
            raise ValueError("suspect_after must be positive")
        self.threshold = suspect_after
        self.last_seen = {}

    def observe(self, node_id: str) -> None:
        self.last_seen[node_id] = time.monotonic()

    def suspected(self, node_id: str) -> bool:
        last = self.last_seen.get(node_id)
        if last is None:
            return True
        return time.monotonic() - last > self.threshold


observer = HeartbeatObserver(suspect_after=3.0)
observer.observe("node-B")
print(observer.suspected("node-B"))  # Usually False right after observe.
~~~

This is only a local memory model. There is no real network I/O, no distributed failure detector, no leader election, and absolute `time.monotonic()` values from two different machines cannot be compared directly.

### 12.3. Heartbeats Also Do Not Prove Business Readiness

A node can send heartbeats while unable to write to the DB, out of disk space, or lacking permissions. Therefore distinguish **liveness**, **readiness**, **dependency readiness**, and **business-level correctness**.

### 12.4. Suspicion Is Not Authority to Become Leader

From A suspecting B, A cannot unilaterally grant itself permission to write to all replicas; coordination, epoch/quorum/lease, and fencing per protocol are required. Otherwise, a partition can lead both A and B to believe they are primary.

## 13. Failure Domains and the Risk of Multiple Nodes Failing Together

A **failure domain** is a set of components that can be affected together by a single incident.

~~~text
Region R
  |
  +-- Zone A
  |    +-- Host A1: Node 1, Node 2
  |    +-- Host A2: Node 3
  |
  +-- Zone B
       +-- Host B1: Node 4
~~~

A process crash may affect only one process. A host crash affects processes on that host. A zone outage can affect multiple hosts. A misconfiguration deployed system-wide can affect multiple zones.

### 13.1. Multiple Replicas Are Not Automatically Multiple Fault Domains

Three instances on the same host still share host failures. Three instances on three hosts sharing one DB primary still have a **common point of failure at the DB**. If durability/availability is the goal, you must account for dependencies like DNS, certificates, power, storage, and network.

### 13.2. Failures Can Be Correlated

Examples of common-mode failure:

- The same software version contains a bug that crashes on a specific input.
- A deploy command accidentally deletes configuration across all machines.
- A secret expires everywhere simultaneously.
- A shared cloud control plane becomes unavailable.
- Shared storage fills up.
- An upstream API rate-limits the entire cluster.

Assuming "each node fails independently with probability 1%" is **a model to be verified**, not a default property of real systems.

### 13.3. Reducing Blast Radius

Common organizational approaches:

- Spread replicas across sensible fault domains.
- Canary/staged rollouts instead of updating everything simultaneously.
- Limit concurrent requests/tasks per service.
- Circuit breakers and bulkheads to prevent cascading failures.
- Backups and tested restores.
- Defined and tested failover plans.

Each measure protects against **one class of faults** and has costs; none makes a system "incapable of failing."

## 14. Split Brain: When Multiple Sides Are Confident They Are Right

Suppose a system storing learning results has a primary write node `P` and a standby `S`:

~~~text
             Network partition
       P                         S
  old primary  X X X X X X    standby
      |                           |
  Continues taking          Self-promotes
     writes                   to primary
      |                           |
  score = 8.5                score = 9.0
~~~

If both accept writes independently and the network later recovers, we must resolve **two conflicting versions**. If business rules require a single write order, you cannot just say "take the latest data by clock" and call it done.

### 14.1. Why Are Heartbeats Not Enough?

One side may fail to hear the other's heartbeat because:

- The peer crashed.
- The network partitioned.
- A scheduler/GC pause occurred.
- The heartbeat channel was blocked.
- The peer is overloaded.

Automatically granting primary authority based solely on timeout can leave **both sides** serving writes concurrently.

### 14.2. Common Protective Concepts

- **Quorum-based decision:** a decision requires enough participating members per protocol.
- **Term/epoch:** monotonically increasing leadership generation numbers to distinguish old and new leaders.
- **Fencing token:** a control value allowing the resource to reject writes from an outdated owner.
- **Lease:** temporary time-bounded authority, requiring clock/timeout assumptions and mechanisms against stale owners returning.
- **Conflict resolution:** a resolution contract when the system actually allows multiple writers and reconciles afterward.

An incrementing sequence number alone must not be considered true fencing if the underlying storage **does not check and reject** old tokens.

### 14.3. When Can Both Sides Continue?

Some systems allow multiple writers and then **merge** data using a specific model; for instance, certain counters or event data can use deterministic merge operations. However, operations like payments, balances, or a single exclusive state may not tolerate simple merges.

"Correctness" depends on **data semantics and the consistency contract**, not merely on having replication.

## 15. A Request Has Multiple Distinct Success Milestones

Look at a score-update call:

~~~text
Client             API              Database
  |                  |                 |
  | POST /score      |                 |
  |----------------->|                 |
  |                  | BEGIN/UPDATE    |
  |                  |---------------->|
  |                  | COMMIT          |
  |                  |---------------->|
  |                  |<---- SUCCESS ---|
  |<--- HTTP 200 ----|                 |
~~~

The milestones are:

1. Client hands bytes to local send API.
2. Request crosses network and API receives it completely.
3. Handler processes/checks permissions.
4. DB receives the command.
5. DB confirms transaction commit per contract.
6. API builds and sends response.
7. Client actually receives response.
8. Client records the received state in its own logic.

### 15.1. Crash After Commit, Before Response

~~~text
Client                API                 DB
  |------ request ---->|                  |
  |                    |-- COMMIT ------->|
  |                    |<-- COMMIT OK ----|
  |                    X crash            |
  |   timeout          |                  |
~~~

The client sees no ACK, yet the data **may already have committed**. If it resends "add +1 score" as a new request, the effect can happen twice.

### 15.2. Crash Before Commit

If the transaction rolled back before commit, the score may not have changed. However, **the exact same timeout symptom on the client** can appear in both committed and uncommitted cases.

### 15.3. Unknown Outcomes Should Not Be Lumped into Failures

A business state machine should consider:

~~~text
UNKNOWN/PENDING
    | query by request ID
    +---> SUCCEEDED
    +---> FAILED
    +---> STILL_UNKNOWN / RETRY_LATER
~~~

No ACK is not certain proof that the transaction was rejected. When a request has side effects, **querying the prior outcome** or idempotent retry is often more important than a single success/failure boolean.

## 16. Retries and Guarantee Levels

Retrying after a network error can help serve a request, but also creates **duplicate messages** or executes side effects multiple times.

### 16.1. Three Commonly Cited Models

| Model | Goal within stated scope | Trade-off |
| --- | --- | --- |
| **At-most-once** | Never applied more than once per mechanism | May be dropped on failure |
| **At-least-once** | May retry/redeliver to increase chance of processing | May produce duplicates |
| **Exactly-once effect** | A business effect is applied once per mechanism | Requires dedup/transactions or other techniques with clear scope |

**Exactly-once effect does not appear automatically just by using TCP, HTTP 200, queues, or futures.** Guarantees depend on ACK milestones, crash models, durable storage, idempotency, and system assumptions.

### 16.2. Retry Storm

If 1,000 clients time out together and each retries immediately 5 times, an already overloaded server can receive thousands more calls in a short window.

Mitigate risk with:

- Retrying only errors likely to be transient.
- **Exponential backoff + jitter**.
- Limiting retry attempts and overall deadline.
- Admission control, circuit breakers, and concurrency limits.
- Idempotent mechanisms for operations with side effects.
- Distinguishing retry attempts from unique business requests in metrics.

### 16.3. End-to-End Deadline

If a user has a 3-second deadline, you should not retry five times, waiting a full 3 seconds each time, and claim the request still respects the deadline. Retries must consume **the same time budget** or transition to a queryable asynchronous state.

### 16.4. Setting a Value Differs from Incrementing a Value

- `SET completed = true` can have the same repeated effect if all conditions are equivalent.
- `INCREMENT counter BY 1` run twice increases by two units.
- `SET score = 8` can also be wrong if it overwrites a newer score version due to a late-arriving old request.

Therefore, besides idempotency, you must also consider **version/order/valid state transitions**.

## 17. Idempotency: One Request ID and One Protected Effect

An **idempotent operation** is an operation that, when repeated with the same input per contract, produces an effect equivalent to executing it once, within a defined scope.

### 17.1. Example: Student Completing a Lesson

Business rule: a `(student_id, lesson_id)` pair only has one final "completed" state.

This can be modeled with unique constraints:

~~~sql
-- Illustrative PostgreSQL syntax.
CREATE TABLE lesson_completions (
    student_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    request_id UUID NOT NULL UNIQUE,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, lesson_id)
);
~~~

The client sends the same `request_id` when retrying the same request. The table has two constraints for different purposes:

- `PRIMARY KEY(student_id, lesson_id)`: one student–lesson pair does not get duplicate completion records.
- `UNIQUE(request_id)`: one request ID cannot be used to create two different rows.

### 17.2. Recording Without Duplicating Rows

~~~sql
-- Assumes UUID and student_id/lesson_id have been authenticated.
INSERT INTO lesson_completions
    (student_id, lesson_id, request_id)
VALUES
    (101, 12, '00000000-0000-4000-8000-000000000001')
ON CONFLICT (student_id, lesson_id) DO NOTHING;
~~~

This statement avoids inserting a duplicate **primary key pair**. If `request_id` collides on a different pair, the `UNIQUE(request_id)` constraint can still raise an error: this is a signal to check, not something to silently convert into success.

**Deeper note:** for a complete idempotent API, the server should verify `request_id` is bound to the **same payload/caller**, store the necessary result/response in the appropriate same transaction, and handle concurrent requests. In a "each student completes strictly once" protocol, the business PK solves part of it, but does not replace the full state machine.

### 17.3. Why Is an In-RAM Set Not Enough?

~~~python
# Local simulation code, NOT safe for distributed dedup:
seen = set()

def handle(request_id):
    if request_id in seen:
        return "already_done"
    seen.add(request_id)
    return "applied"
~~~

If two instances run, they have **two different `seen` sets**. Restarts also lose the data, and an unsynchronized check-then-add can race. A **durable and atomic** constraint is needed where writers coordinate, or an appropriately designed distributed mechanism.

### 17.4. Idempotency Keys Must Have Clear Expiration/Scope

Questions to answer:

- Is the key unique per user, operation type, tenant, or entire system?
- If a key is reused with a different payload, does the server error or how does it handle it?
- How long is dedup state retained; could it be deleted before a late retry arrives?
- If the server committed but lost the response, can it **return the old result**?
- Do multiple regions see the same dedup state per the desired consistency guarantee?

Designing the key is only the first step; **the semantics and storage of dedup state** determine real effectiveness.

## 18. Ordering, Clocks, and Causality

Inside one process, it is tempting to assume a single clock determines the order of all events. Yet physical clocks on multiple machines can diverge due to configuration, drift, time synchronization, and system changes.

### 18.1. Timestamps Are Not Absolute Proof of Order

~~~text
Node A executes event E1 at local clock = 10:00:02
Node B executes event E2 at local clock = 10:00:01
~~~

You cannot conclude E2 occurred before E1 **in real time** without knowing the clock error bounds. In particular, `ORDER BY created_at` across two machines does not guarantee reconstructing the true causal order of all events.

### 18.2. Happens-Before Intuitively

We can deduce causal order when:

1. Two events occur in the same process in program order.
2. A message is sent before it is received.
3. Transitivity: if A happens before B and B before C, then A happens before C.

Notation:

\[
a \rightarrow b
\]

to denote event `a` **happened-before** `b` under the defined causal relation, not subtraction or timestamp magnitude.

### 18.3. Causally Unrelated Events Can Be Concurrent

If two independent nodes update two different lessons without communicating, there may be no happened-before relation between the two operations. We call them **concurrent** in the causal sense, even if physical clocks show different times.

### 18.4. Lamport Logical Clocks at an Introductory Level

One way to label events uses a logical counter:

- Each local event: increment the counter.
- When sending a message: attach the counter value.
- When receiving a message with timestamp `t`: update the local clock to `max(local,t)+1`.

Example:

~~~text
A: local event -> L=1
A: send M     -> L=2, M carries 2
B: before recv -> L=4
B: receive M  -> L=max(4,2)+1=5
~~~

If `a \rightarrow b`, then `a`'s Lamport timestamp is less than `b`'s. **The converse is not true in general**: a smaller timestamp does not prove a causal relationship. To distinguish concurrency/causality more richly, mechanisms like vector clocks exist.

### 18.5. Terms and Versions Are Not Physical Time Automatically

A leader term or record version helps compare **protocol-managed order**, not "the true instant on every machine." Data versions should be used under a contention-checking contract (such as compare-and-swap), rather than slapping on a timestamp and assuming all ordering issues are solved.

## 19. Replication: Multiple Copies of the Same Data

**Replication** is keeping multiple copies of data or state on nodes to support availability, durability, read scaling, or recovery.

~~~text
                Write
                  |
                  v
             Leader / Primary
                /         \
         replicate        replicate
             v               v
        Replica A         Replica B
~~~

Key questions:

- Which copy is allowed to accept writes?
- When is a write considered successful?
- Which copy has the latest data according to the protocol?
- If a replica stops receiving messages, how does it recover?
- During a network partition, which copies continue serving requests?

### 19.1. Primary–Replica

A common model uses one **primary/leader** handling writes and pushing updates to replicas. Replicas can serve reads depending on policy.

Benefit: easier to define the write stream than a design where everyone writes. Risk: the primary can fail, replicas can **lag**, and failover needs coordination to prevent two primaries from writing simultaneously.

### 19.2. Synchronous and Asynchronous Replication

**Synchronous replication** under a contract may require one or more replicas to acknowledge a milestone before reporting write success. It can increase latency and reduce the ability to make progress if required replicas are unreachable.

**Asynchronous replication** lets the primary confirm a write before replicas receive/apply all updates. It can reduce write-path latency, but if the primary fails before updates are durably replicated, some ACKed changes **may not yet appear on the promoted replica**, depending on the system contract.

Do not treat the labels synchronous/asynchronous as identical durability guarantees across all DBMSs. You must know whether the ACK reaches **received, appended, persisted, or applied**.

### 19.3. Replication Differs from Backup

- Replication keeps **live** copies and can shorten failover time.
- Backups create **restore points** on a schedule/retention and dedicated design.

If a valid-syntax but erroneous delete is replicated to all nodes, all replicas can lose the data together. Hence replication **does not replace backup**.

### 19.4. Replicas Are Not Automatically Writable

A system having five copies does not mean five endpoints can all accept writes and return consistent results. Many protocols require a leader/quorum to **maintain a valid write order**.

## 20. Consistency: Do Nodes See the Same World?

**Consistency** in distributed systems refers to **guarantees about observable values and ordering** across clients/replicas. The term is used in multiple contexts; always specify the model under discussion.

### 20.1. Linearizability — Intuition

A **linearizable** system gives the appearance as though operations complete at a single point in time between invocation and response, respecting the real-time order of non-overlapping operations.

For example, if client A received confirmation "write score=9 succeeded," and **afterward** client B begins a read on that object, under a linearizable model with no other competing writes, B must see 9, not the old 8.

An out-of-date read replica may fail this requirement if it returns 8 in that scenario.

### 20.2. Eventual Consistency — Intuition

In an eventually consistent system under suitable conditions, if **no new updates occur** and components remain connected/synced per assumptions, replicas eventually converge to a consistent state according to the conflict resolution mechanism.

It does not mean:

- Every read always sees the newest value.
- Data automatically converges if messages keep being lost forever.
- There is a fixed guaranteed convergence deadline.
- The system automatically knows how to resolve every business conflict.

### 20.3. Session Guarantees

Guarantees between strong and weak can be useful:

- **Read-your-writes:** after a client successfully writes, subsequent reads by the same client within the session see that write.
- **Monotonic reads:** a client does not observe state older than what it previously saw according to the model.
- **Monotonic writes:** writes from the same client are applied in the required order.
- **Causal consistency:** causally related operations are observed in an appropriate order.

These do not automatically equal linearizability and must be defined specifically for each system.

### 20.4. DB Consistency Differs from Business Correctness

In ACID, "C" usually denotes the DB preserving declared **constraints and invariants** alongside correct transaction logic. In distributed systems, "consistency" can refer to observation order across nodes.

A DB with proper FKs/UNIQUE constraints can still have **lagging replica reads**, and a replica linearizable per operation can still hold an invalid business state if the application wrote bad logic.

## 21. CAP: What Happens During a Network Partition?

The CAP theorem is often explained in a distributed data model regarding the trade-off among:

- **Consistency (C):** commonly understood as **linearizability** in the familiar phrasing of CAP.
- **Availability (A):** every request to a **non-failing** node within the model eventually receives an appropriate response, not merely arbitrary error codes counted as success.
- **Partition tolerance (P):** the system still has to face the possibility that messages between groups of nodes are lost or delayed without a known bound in the model.

### 21.1. During a Partition, a Hard Choice Must Be Made

Suppose there are two replicas A and B, and the A–B link is severed:

~~~text
Client X -> Replica A: write v=2
                        X partition
Client Y -> Replica B: read v?
~~~

If B **still returns v=1** immediately after A's write was reported successful and Y's request started afterward, the system can violate linearizability.

To preserve strong consistency, B may have to **fail to serve some operations** until sufficient coordination is available. If B keeps serving every request despite missing information, it may return stale data.

### 21.2. CAP Is Not "Pick Two of Three Checkboxes"

It is incorrect to say a system can pick "CA" and **configure away real-world partitions**. Partitions are a fault that can happen; what matters is **how the system behaves when one occurs**.

It is also incorrect to treat CAP as proof that every system must always choose between latency and consistency at all times; that is a different scope, with other models such as PACELC for discussing non-partition trade-offs.

### 21.3. Choices Often Differ by Operation

A service may:

- Require strong consistency for **recording grades/collecting payments**.
- Allow reading course description data from a stale cache for a short interval.
- Allow buffering events into a durable queue for later processing.
- Reject or hang until deadline on certain operations when quorum is lacking.

Therefore, do not label "this system is only AP" or "only CP" while ignoring **rules per object, operation, and configuration**.

### 21.4. Do Not Equate Error Codes with Availability in the CAP Definition

A node always returning HTTP 503 may "respond" at the transport level, yet fail the promise to **provide the requested functionality** in the corresponding availability definition. You must clarify which layer is being discussed.

## 22. Quorum: Multiple Nodes Confirming a Decision

A **quorum** is a sufficiently large set of members participating in an operation/agreement according to protocol rules.

Suppose `N=3` nodes and we want a majority:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1=2.
\]

Any two majority sets in the same three-node membership **always intersect in at least one node**.

~~~text
Nodes: A, B, C
Quorum 1: {A, B}
Quorum 2: {B, C}

Intersection: {B}
~~~

### 22.1. Why Is Intersection Useful?

If decisions require a quorum, two intersecting quorums can support invariants such as preventing two conflicting valid leaders under the same protocol rules, when combined with appropriate log term/vote/storage rules.

**Quorum intersection alone does not prove a system is linearizable or split-brain-proof.** You also need definitions for written data, versions, ordering, crashed member handling, and recovery.

### 22.2. Read Quorum, Write Quorum

Some replication models have `N` copies, reading from `R` and writing to `W` copies, with the commonly stated condition:

\[
R+W>N
\]

so that read and write sets intersect within the same membership. Yet intersection **does not automatically guarantee reading the newest version** without an appropriate protocol/commit definition/versioning/read repair.

### 22.3. Majorities Are Only Defined Over the Right Membership Set

If cluster membership changes during failover, you cannot independently compute quorums on two configurations and assume they are safe. Real protocols need **joint consensus/reconfiguration** rules or suitable techniques to preserve intersection across membership transitions.

### 22.4. Two Out of Three Alive Nodes Does Not Mean the Service Is Completely Healthy

If two nodes can still communicate, some quorum-based operations can proceed; yet DB, storage, DNS, or application logic can still fail. Quorum is a **condition of a specific protocol**, not a general SLA for every API.

## 23. Consensus: Deciding Together Despite Failures

**Distributed consensus** is the problem of getting multiple nodes to reach a **unified decision** under assumptions about communication and failures.

Application examples:

- Electing a write leader.
- Choosing the order of records in a replicated log.
- Synchronizing cluster configuration.
- Deciding a committed state value per protocol.

### 23.1. Safety and Liveness

Two crucial classes of properties:

- **Safety:** bad things do not happen; for example, no two nodes commit conflicting values for the same log position per protocol.
- **Liveness:** progress eventually happens when the model's necessary conditions are met.

A protocol may preserve safety during a network partition while **temporarily lacking liveness** if quorum is missing. This can be an intentional choice to prevent two sides from confirming conflicting writes.

### 23.2. Raft/Paxos Conceptually

Many real systems use a consensus protocol like Raft or Paxos to coordinate log order/leadership. Details like **term, vote, commit index, log matching, membership reconfiguration, persistence, and recovery** are essential to correctness; you cannot implement consensus with a few lines of `if heartbeat timeout: leader = self`.

### 23.3. What Does FLP Say, and What Does It Not Say?

The FLP result states, in an appropriately scoped summary: **no deterministic consensus protocol guarantees both agreement and termination in a completely asynchronous message-passing model if even one process can crash**, under the theorem's standard assumptions.

This does **not** mean:

- Practical consensus is unusable.
- No system can elect a leader.
- All consensus protocols lose safety.
- You can ignore the theorem because "networks are usually fast."

Practical protocols add assumptions of partial synchrony, failure detectors, randomization, or other progress conditions. Separate **safety that must always hold** from **liveness guaranteed only when required conditions are restored**.

## 24. Partial Failure in Multi-Service Transactions

Suppose completing a lesson involves:

1. Saving progress to a database.
2. Deducting quota from an assessment service.
3. Issuing a certificate.
4. Sending an email.

If each step is a different service/DB, a local `BEGIN/COMMIT` statement on DB A **does not automatically cover** operations on DB B and the email system.

### 24.1. 2PC Conceptually

**Two-phase commit (2PC)** is a distributed transaction coordination protocol typically consisting of:

1. **Prepare:** the coordinator asks participants to prepare to commit and record state per contract.
2. **Decision:** the coordinator decides commit/abort and notifies participants.

2PC can help achieve atomic commit in an appropriate deployment model, but has overhead and **can block** when the coordinator fails under certain conditions; 2PC alone does not solve all availability or crash recovery problems without proper logging/timeouts/recovery protocols.

### 24.2. Saga — A Chain of Operations with Compensating Actions

A **Saga** splits a workflow into local transactions and defines **compensation** for certain steps when work fails.

~~~text
T1: reserve seat        -> success
T2: charge payment      -> success
T3: issue certificate   -> fail

Business compensations:
C2: refund payment       (can fail/arrive late)
C1: release seat         (also needs retry/idempotency)
~~~

**Compensation is not an atomic rollback**. The outside world may already have observed T1/T2; a refund is **a new transaction**. If compensation fails, the system must persist state to retry/reconcile.

### 24.3. Workflow State Must Be Durable

A saga may need states such as:

~~~text
PENDING -> RESERVED -> CHARGED -> COMPLETED
                |         |
                v         v
         COMPENSATING -> COMPENSATED/NEEDS_REVIEW
~~~

It is not enough to keep workflow state in one instance's RAM and hope a restarted process will know which step comes next.

### 24.4. Prefer Simpler Designs First

Not every multi-step workflow needs 2PC or a Saga. If business rules allow **writing core state in a single DB transaction** and emitting retryable asynchronous notifications, that design is usually easier to reason about than cross-service coordination.

## 25. Transactional Outbox: Bridging the Gap Between DB and Events

A common problem:

~~~text
(1) DB Commit: lesson completed
(2) Publish event: LessonCompleted
~~~

If the process crashes **after (1) and before (2)**, progress is saved but the event is never published. Reversing the order also carries risk: publishing the event first and then having the DB commit fail.

### 25.1. The Outbox Idea

Write **business state** and the **outbox event** in the **same local transaction**:

~~~text
BEGIN
  UPDATE lesson_progress ...
  INSERT INTO outbox_events (...)
COMMIT
~~~

Then a publisher/worker reads the outbox and forwards the event to the broker.

### 25.2. Conceptual PostgreSQL Example

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

A simple transaction example (assuming `lesson_progress` already exists and the selected row is valid):

~~~sql
BEGIN;

UPDATE lesson_progress
SET completed = TRUE
WHERE student_id = 101 AND lesson_id = 12;

INSERT INTO outbox_events
    (event_id, event_type, aggregate_id, payload)
VALUES
    (
      '00000000-0000-4000-8000-000000000002',
      'LessonCompleted',
      101,
      '{"student_id":101,"lesson_id":12}'::jsonb
    );

COMMIT;
~~~

**Example limitation:** this code does not check whether the `UPDATE` actually changed state; on retry, it might insert multiple events with different IDs or insert an event even when no progress row existed. In production, an outbox must be combined with **idempotency, transaction conditions, aggregate versions, and event IDs** per business logic.

### 25.3. Outbox Does Not Create Broker Exactly-Once Delivery

The publisher can:

1. Publish the event successfully.
2. Crash before updating `published_at`.
3. Restart and republish the same event.

Therefore, consumers typically need **idempotent processing/dedup** by `event_id`, and the system must define ACKs, retries, retention, and ordering.

### 25.4. The Core Guarantee of Outbox

Outbox helps avoid the situation where **DB commit succeeds without a record of the intent to publish an event**, provided both the business change and the outbox record are written properly within the same suitably durable transaction.

It **does not** guarantee emails arrive immediately, that a consumer sees an event only once, or that the message broker never goes down.

## 26. Service Discovery and Load Balancing: Which Node to Call?

A service may run multiple instances. Clients need to find a **valid endpoint** to send requests without hardcoding individual machine IPs.

~~~text
               Client
                  |
             Service name
                  |
            Discovery / DNS
                  |
             Load balancer
           /      |       \
       API-1    API-2    API-3
       ready    ready    not-ready
~~~

### 26.1. Service Discovery

Common mechanisms:

- DNS or DNS-based discovery.
- Service registry with health/membership.
- Control plane of a container/orchestration platform.
- Environment-based endpoint configuration.

Discovery must account for **TTL/caching**, stale addresses, replaced instances, network partitions, and propagation delay. Having a stable hostname does not guarantee every instance behind it is healthy.

### 26.2. Load Balancing

A load balancer may pick an instance using:

- Round-robin.
- Active connection count.
- Weights/capacity.
- Health check results.
- Affinity/stickiness when required by business logic.

The instance selection policy does not automatically solve **consistency**. If instances write to different DBs without coordination, a load balancer can route requests to places holding out-of-sync state.

### 26.3. Health Checks Can Give False Signals

If a health endpoint only checks that the process is running, a load balancer may keep sending write requests to a node that lost its DB. Conversely, if a health check waits on every dependency and a non-essential auxiliary service fails, the system might remove **all healthy instances for the primary function**.

Define health/readiness by **traffic type and essential dependencies**.

### 26.4. Long-Lived Connections and Old Nodes

A client holding a long-lived TCP connection may keep calling a node removed from the registry if the connection is not closed. You need connection draining during deploys, timeouts, health checks, and contract-based retries. A DNS update does not immediately switch all open connections.

## 27. Fault Isolation: Bulkhead, Circuit Breaker, and Fallback

A small failure can snowball into a large outage when all requests **wait on a broken service** and tie up all resources.

### 27.1. Cascading Failure

~~~text
Service A has 100 worker threads
     |
     v
Service B slows down to 30 seconds
     |
     v
100 A workers wait on B
     |
     v
A cannot serve even requests that do not need B
     |
     v
Clients retry -> A's queue grows further
~~~

This is a **cascading failure**: slowness in B exhausts A's resources and spreads to services calling A.

### 27.2. Bulkhead Isolation

Separate workers, connection pools, semaphores, or queues for different kinds of work:

~~~text
Incoming requests
   |
   +-- Learning progress: dedicated pool/quota
   |
   +-- Email notifications: dedicated pool/quota
   |
   +-- Analytics reports: dedicated pool/quota
~~~

If the email provider is slow, do not let it consume all capacity meant for recording progress. However, **bulkheads do not automatically separate** shared CPU, DB, or common dependencies; you must examine fault domains at every layer.

### 27.3. Circuit Breaker

A **circuit breaker** monitors errors/timeouts of a dependency and temporarily stops sending certain requests when signals indicate the dependency is failing or overloaded.

An intuitive state machine:

~~~text
CLOSED
  | errors exceed threshold
  v
OPEN ----- wait interval -----> HALF_OPEN
  ^                              |
  | probe still fails            | probes succeed steadily
  +------------------------------+------> CLOSED
~~~

State names:

- **Closed:** allows requests normally.
- **Open:** blocks/fails fast or falls back instead of continuing to hammer the dependency.
- **Half-open:** allows a limited number of probe requests to assess recovery.

A circuit breaker **does not fix** service B's bug; it protects A and B from certain load surges, at the risk of rejecting requests that might have succeeded if state assessment is wrong.

### 27.4. Fallbacks Must Preserve Semantics

If a course recommendation service fails, you can return a cached recommendation list. If the grade-recording DB fails, you must not "fall back to returning a fake success," because that corrupts the learner's progress.

Each feature must define whether it **can degrade gracefully** or **must reject to preserve correctness**.

### 27.5. Timeouts, Retries, and Circuit Breakers Must Coordinate

A retry policy blind to the circuit breaker can keep pumping requests at a failing service. A timeout that is too long holds every permit. You must cap **total retries**, **outstanding concurrency**, and **deadlines**, while observing actual errors rather than just call counts.

## 28. Backpressure: When a Node Processes Slower Than the Sender

A producer service generates 1,000 events/second while a consumer only processes 600/second over an extended period. If all events are kept with no other limit:

\[
\Delta Q \approx (1000-600)\times t.
\]

After 10 seconds:

\[
\Delta Q\approx4000\text{ events}.
\]

If each event takes 20 KiB in RAM, backlog growth alone is roughly:

\[
4000\times20\text{ KiB}\approx78.1\text{ MiB}.
\]

This is a simple model ignoring metadata, copies, compression, and queues at other layers.

### 28.1. Queues Are Not Infinite Resources

A queue is bounded by:

- Message count.
- Total bytes.
- Pending requests.
- Disk retention capacity.
- Consumer/partition count and retention duration.

A durable queue can reduce the risk of losing work on process crash, yet still has **capacity limits, I/O costs, and latency**.

### 28.2. Responses to Overload

| Response | Appropriate when | Risk |
| --- | --- | --- |
| **Wait producer** | Connections and deadlines can be held | Increases sender latency |
| **Reject with status** | Work cannot yet be committed | Caller must retry validly |
| **Write to durable queue** | Can finish later, not immediately | Queue/storage must be monitored |
| **Drop events** | Telemetry loss is acceptable | Information loss |
| **Coalesce events** | Only latest state matters | Invalid when full history is needed |
| **Throttle by quota** | Multiple producers/tenants exist | Requires fair distribution |

### 28.3. Admission Must Reflect Commitment

If an API returns "accepted for processing" and only keeps the job in an in-memory queue vulnerable to crash loss, the system may **fail to honor its commitment**. To guarantee recovery, there must be an appropriate durable milestone **before ACK** or explicit documentation that the work is best-effort.

### 28.4. Retries Can Defeat Backpressure

If a producer is rejected and retries immediately, the queue takes on even more load. The system needs **retry-after/backoff, jitter, rate limits**, and overload alerts—not just larger queues.

## 29. Stateful and Stateless Services

A **stateless service** is an instance that does not need to keep **unique long-lived state for a user** inside that instance's own memory across requests, per the architectural contract. It still has local variables, caches, connections, and per-request state.

A **stateful service** maintains data/state over time or has more complex affinity/ownership constraints.

### 29.1. Stateless APIs Are Easier to Replace in Some Cases

~~~text
Client -> Load balancer -> API 1 -> Shared DB
                         -> API 2 -> Shared DB
~~~

If session/progress is durably stored in a shared DB, any authorized and eligible API instance can handle a new request using saved data, reducing the need for sticky sessions.

However, if the shared DB fails, **both API 1 and API 2** lose DB-dependent functionality: stateless APIs do not automatically make the backend highly available.

### 29.2. Stateful Workers Need Ownership Recovery

A worker holding a lease to process a job or a replica holding a leader term needs to:

- Identify the current owner.
- Save checkpoints/progress when needed.
- Avoid applying side effects twice after reassignment.
- Prevent an old worker from continuing to write after losing its lease.
- Recover after crash using logs/snapshots and protocol.

This is deeper than an in-RAM `busy` boolean.

### 29.3. Local Cache Is a Form of State

A stateless API can still cache data in memory; that cache is cleared on restart. If cached information can go stale, appropriate TTL/invalidation/versioning is needed. Cache data must not be treated as the **sole source of truth** if losing it would violate durability requirements.

### 29.4. When Is Data Partitioning Needed?

When data grows large, it can be partitioned by a **shard/partition key** such as `student_id` to spread load across nodes. Yet sharding introduces additional issues:

- Routing requests to the right shard.
- Cross-shard transactions.
- Rebalancing when adding nodes.
- Hot keys/hot shards.
- Replication and backups per shard.
- Aggregate queries across multiple shards.

Sharding is not a free speedup; apply it only when workload and resource limits justify it.

## 30. Durability, Checkpoints, Logs, and Crash Recovery

Durable data helps a node recover state after a process dies, but you must distinguish **log records**, **checkpoints**, **snapshots**, and **backups**.

### 30.1. In-RAM-Only State

A worker holds a variable:

~~~python
pending = {"job-101": "running"}
~~~

If the process is killed, local variables do not automatically survive in a new worker. If business rules require knowing the job was accepted, state must be written to durable storage or be **reconstructible** from another source per contract.

### 30.2. Write-Ahead Logs and Recovery

A DB or replication system can use a WAL/replicated log to:

- Record intents/changes in an order.
- Recover after a crash.
- Synchronize with other copies per protocol.
- Rebuild state from logs and checkpoints.

**Writing to a log** has multiple milestones (buffered, persisted, replicated, committed); do not assume every returned append is durable across all machines.

### 30.3. Checkpoints and Snapshots

A checkpoint saves state at a point in time to reduce how much log must be replayed. Distributed snapshots may need to handle **messages in transit**, timestamps/versions, and coordination to avoid capturing inconsistent parts of state.

### 30.4. Backups Are Still Needed Despite Replication

Replication can propagate an accidental delete to every replica. Tested backups and restores help recover prior states according to chosen RPO/RTO.

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured as a recovery point in time.
- **RTO (Recovery Time Objective):** target time to restore functionality.

These are **operational objectives**, not automatic guarantees just from having multiple replicas.

### 30.5. Fencing When an Old Worker Returns

A worker that lost its lease due to a network partition may still be running. Once a new worker is assigned the job, the old worker may send late writes causing duplicates.

An increasing **fencing token** must be checked by the write target to block operations carrying stale tokens. If the DB/storage does not enforce token checks, merely printing tokens into logs protects nothing.

## 31. Inter-Node Security: Internal Does Not Mean Automatically Trusted

Many systems have a public gateway and internal services. Never assume "a message from the internal network is definitely trustworthy."

### 31.1. Authentication and Authorization at Every Boundary

A request updating student progress must verify:

- Who is the sender?
- Is the sender authorized to update this `student_id`?
- Is the downstream calling service authorized to perform that operation?
- Is an audit log needed for grade or certificate changes?

TLS/mTLS can help protect channels and verify endpoint identity per configuration, but **does not replace** business-level authorization checks.

### 31.2. Retries and Replay Attacks

An old request may be resent due to network errors, queue redelivery, or an attacker. Idempotency keys, nonces, timestamp windows, contract signatures, and authorization checks can all matter depending on the protocol.

You cannot rely solely on "non-duplicate message ID" if a client can arbitrarily send a new message ID to repeat an unauthorized operation.

### 31.3. Version and Schema Validation

A node running a new release may send messages an old node does not understand. You need:

- Versioning/backward compatibility.
- Input type and size validation.
- Rules for handling unknown fields.
- Payload limits to prevent DoS.
- Coordinated rollouts or forward–backward compatibility where needed.

### 31.4. Secrets and Observability

Distributed logs/traces often carry request IDs, tokens, payloads, and errors across many services. Do not log passwords, secrets, access tokens, or sensitive data; use bounded identifiers, masking/redaction, and access controls.

## 32. Multi-Zone Deployment: Latency and Fault Domains

Placing replicas across multiple availability zones/regions can reduce shared-fault risk in one area, while also increasing network and coordination costs.

### 32.1. Same Region, Multiple Zones

Multiple zones can be used to survive host/zone failures per target, with inter-zone latency depending on infrastructure. However, a cluster with leader/quorum coordination must choose **storage/log placement and majority rules** carefully.

### 32.2. Multi-Region

Multi-region can let users read closer and improve disaster recovery in some configurations. Yet synchronous cross-region writes can incur large latency; independent writes across regions may require conflict resolution or specific consistency guarantees.

### 32.3. Geographic Boundaries Are Also Data Boundaries

Some data has legal/contractual residency, retention, and access requirements. Replication mechanisms must not automatically move data into another region if doing so violates policy.

### 32.4. Adding Regions Does Not Solve Common Logic Bugs

If a bad release sends a command deleting all students to every region, the incident can spread cluster-wide. You need staged rollouts, guardrails, and backups isolated from the same failure.

### 32.5. Fault Tolerance Levels Must Be Defined

"Running across three zones" does not by itself answer:

- Can it survive losing an entire zone?
- When a zone is lost, do new writes remain consistent?
- Can users in surviving zones write, or only read?
- How long does recovery take?
- Is data ACKed prior to the outage preserved?

Evaluation must match the actual **protocol, replica count, quorum, fault domain, and SLA**.

## 33. Observability: What Can You See When Only Part of the System Fails?

A request traversing five services can appear in **five different log locations**. Looking only at one host's CPU makes it hard to tell whether the request slowed down in the network, queue, lock, DB, or application logic.

Three tool groups are commonly combined:

- **Metrics:** aggregated measurements, such as request rate, p99 latency, queue depth.
- **Logs:** contextual event records.
- **Distributed traces:** timeline of a request flowing across services/spans.

### 33.1. Correlation and Trace IDs

~~~text
trace_id = tr-001
  |
  +-- Gateway span: 25 ms
  |
  +-- Progress API span: 180 ms
          |
          +-- DB query: 120 ms
          |
          +-- Outbox insert: 15 ms
~~~

If the same trace ID is propagated properly across boundaries, operators can see the request path and where time was spent.

**Traces are not absolute proof:** sampling may omit some traces, clocks across nodes may skew, and a service may crash before exporting a span. Observability data must be interpreted according to source reliability.

### 33.2. Metrics Should Distinguish Requests from Business Events

| Metric | What it helps detect |
| --- | --- |
| Request rate/response codes | Errors and load per endpoint |
| p50/p95/p99 latency | Typical and tail latency |
| Deadline exceeded/timeout count | Requests missing results on time |
| Retry attempts per request | Retry storms, transient errors |
| Circuit breaker state | Which dependency is isolated |
| Queue depth and oldest item age | Consumers falling behind |
| Replica lag | Replicas lagging updates |
| Leader changes/terms | Failover churn, false suspicion |
| Quorum availability | Ability to proceed with quorum operations |
| DB transaction commits/rollbacks | Which milestone writes reached |
| Idempotency duplicate hits | Retried/redelivered requests |
| Outbox pending/published age | Events not yet forwarded to broker |
| Error budget burn | Rate of SLO error budget consumption |
| Host/process resource health | CPU, memory, disk, network errors |

### 33.3. Observing Partial Failure Along the Path

For example, clients time out, API health still returns 200, and the outbox queue grows:

- Maybe the DB transaction succeeded, but the event publisher is stuck.
- Or the API cannot reach the broker.
- Or the broker accepted the event, but the consumer did not ACK.
- Or metrics are delayed.

Check **specific milestones**: did the DB commit the event? Is outbox pending? Did the broker accept? Did the consumer process? Was the certificate generated? Was the user notified?

### 33.4. Do Not Equate Timestamps Across Machines

If A logs an event at `10:00:01.200` and B logs at `10:00:01.100`, you cannot assert B occurred before A without considering time sync/skew. Correlation IDs, parent-child spans, sequences, logical clocks, and versions help reconstruct **causality** more reliably.

### 33.5. Failures Without Exceptions Can Still Be Detected

A job sitting in a queue for 30 minutes with no worker picking it up may not have raised any exception. A replica that stopped applying logs may still have a healthy process. Therefore measure **progress/lag/age**, not only total exception counts.

## 34. Testing Partial Failure and Chaos Engineering

If a system is tested only when all components are healthy and the network is fast, many design flaws only surface during real incidents.

### 34.1. Controlled Fault Injection

Useful tests:

1. Stop a service instance mid-request.
2. Slow down the network between API and DB.
3. Disconnect a replica without stopping its process.
4. Make the DB return temporary errors/timeouts.
5. Make the broker stop accepting publishes.
6. Crash a consumer after commit but before ACK.
7. Drop responses after the server commits.
8. Have the load balancer keep routing to a not-ready instance.
9. Create retry bursts from multiple clients.
10. Fill queues and check rejection/backpressure policies.
11. Introduce replica lag to test read-your-writes.
12. Restore from backup or restart a worker with checkpoints.

Each test needs defined **scope, duration, rollback, observability, and stop conditions**. Do not arbitrarily inject partitions in production without operational plans and authorization.

### 34.2. Distinguish Fault Injection from Measured Results

A test may intentionally inject a 100 ms network delay, yet request latency will not necessarily increase by exactly 100 ms. Retries, queues, and timeouts can increase latency nonlinearly. Collect **actual measurements** and verify invariants rather than merely confirming "the fault was enabled."

### 34.3. Partial Failure Test Matrix

| Injected fault | Guarantee to verify |
| --- | --- |
| API crashes before DB commit | Do not report success if uncommitted |
| API crashes after commit before response | Retry does not duplicate business effect |
| Outbox publisher crashes after publish | Consumer is idempotent by event ID |
| Worker crashes mid-job | Job recovers/is marked per contract |
| Leader–replica link lost | No two leaders write conflictingly when forbidden by protocol |
| Replica lag | Reads stay consistent with published contract |
| DB connection pool full | Backpressure/timeout instead of unbounded queue |
| DNS holds stale endpoint | Client handles failed connection/re-discovery properly |
| One zone lost | Functions stay available per designed SLO |
| Node timestamps skewed | Ordering rules do not blindly depend on wall clock |

### 34.4. Safety First, Then Liveness

In a partition test, it may be acceptable for writes to be **temporarily unavailable** to preserve consistency. Verify safety: no two conflicting writes are confirmed per protocol. Once the network recovers, verify liveness: the system **eventually resumes progress** within expected conditions and deadlines.

### 34.5. Simulation Does Not Replace Production-Like Testing

Unit tests replacing every network call with stubs do not reproduce latency, packet loss, TLS, schedulers, disk, clock skew, or runtime interactions. Combine:

- Unit/model tests for state machines.
- Integration tests with real DBs/brokers in a test environment.
- Failure injection within authorized scope.
- Load tests and recovery checks.
- Backup/restore and rollback checks.

## 35. Integrated Case Study: Learner Completes a Lesson, Certificate Worker Fails

Problem in the **COMPUTER_SCIENCE_FUNDAMENTALS** module: a learner clicks **"Complete lesson"**, the API must save progress, and then generate a certificate when eligible.

### 35.1. Business Contract

1. Each student–lesson pair is recorded as completed only once per the model.
2. The API returns **completion recorded** only after the DB transaction reaches the appropriate commit milestone.
3. If the response is lost and the client retries, no duplicate progress/points are created.
4. The certificate worker can fail independently; progress remains saved.
5. Certificate-issuance events may be delivered more than once; the worker must be idempotent.
6. Learners can query certificate status: `PENDING`, `ISSUED`, or `FAILED/RETRYING` per contract.
7. Never send a "certificate issued" notification before confirming the corresponding milestone.

### 35.2. Diagram

~~~text
              Student
                 |
                 v
            API Gateway
                 |
                 v
            Progress API
                 |
       +---------+----------+
       | DB transaction      |
       |  - lesson progress  |
       |  - outbox event     |
       +---------+----------+
                 |
             DB COMMIT
                 |
           HTTP success
                 |
          Outbox publisher
                 |
             Event broker
                 |
          Certificate worker
                 |
          Certificate DB/store
                 |
         Notification service
~~~

**Important:** the arrow from HTTP success to the outbox publisher **does not mean the API must wait for the event to be published**. The publisher can run asynchronously after commit.

### 35.3. Which Nodes Can Fail Independently?

| Component | Failure example | Expected impact |
| --- | --- | --- |
| Gateway | Instance restart | Request may need to be resent |
| Progress API | Crash after DB commit | Client times out, yet progress may already be saved |
| DB | No quorum/writes rejected | Must not report fake write success |
| Outbox publisher | Crash before/after publish | Event may be delayed or duplicated |
| Broker | Refuses publishes | Outbox backlog grows; monitor age |
| Certificate worker | Crash mid-processing | Bounded/idempotent retries |
| Certificate store | Write failure | Must not report certificate issued |
| Notification service | Email provider error | Does not lose already-issued certificate |

### 35.4. Normal Flow

1. Client sends `request_id` and lesson data.
2. API authenticates user and write permissions.
3. DB transaction writes progress state with UNIQUE/idempotency and related outbox event.
4. DB commits; API returns "completed."
5. Publisher reads outbox, emits event with stable ID.
6. Certificate worker receives event, checks eligibility, writes certificate using unique business key.
7. Notification service sends notification; notification delivery status is tracked separately.

### 35.5. Failure Scenario A: API Crashes After Commit

~~~text
DB already has completion + outbox event.
API dies before client receives response.
Client retries old request_id.
~~~

Handling approach:

- API uses transaction/idempotency to recognize the prior request.
- Returns the known business outcome.
- Does not double-add score/count.
- Outbox event still exists for the publisher to process.

### 35.6. Failure Scenario B: Publisher Crashes After Sending Event

~~~text
Broker received event_id = E100.
Publisher dies before marking published.
Publisher restarts -> resends E100.
~~~

Handling approach:

- Consumer uses `event_id` and business key to deduplicate.
- Saves result and processed marker inside the appropriate transaction/write target.
- Does not create two certificates just because of two message copies.
- Tracks duplicate counts in metrics; do not treat duplicates alone as errors under an at-least-once contract.

### 35.7. Failure Scenario C: Certificate Worker Slow

Progress is saved successfully, while the certificate stays in `PENDING`. If business rules allow eventual consistency between progress and certificates, the API should **report the true state** and let users query status or receive notification later.

Never return `certificate_issued=true` merely because the job entered a queue.

### 35.8. Failure Scenario D: Network Loss Between Two Regions

If one region can still read a stale cache while unable to reach the strongly consistent DB, the API can:

- Serve cached learning content with a notice that data may be stale, if appropriate.
- Reject progress updates if valid writes cannot be guaranteed.
- Or record intent into a **durable queue** with a clear contract that the request is pending processing, not yet committed progress.

Choose behavior by **correctness of each operation**, not by the goal "every endpoint always returns 200."

### 35.9. Metrics for This Case

- `progress_commit_success_total` / `progress_commit_error_total`.
- `progress_unknown_outcome_total`.
- `idempotency_duplicate_total`.
- `outbox_pending_count` and `outbox_oldest_age`.
- `event_publish_retry_total`.
- `certificate_pending_count` and `certificate_issue_latency`.
- `certificate_duplicate_suppressed_total`.
- `notification_failure_total`.
- p95/p99 API latency and DB transaction latency.
- Reconciliation results: valid completion count vs. corresponding certificates per rules.

### 35.10. What Constitutes System-Wide Success?

At least **two milestones** must be separated:

1. **Lesson completion recorded:** DB committed per contract.
2. **Certificate issued:** certificate written to the certificate subsystem's source of truth.

The two milestones may be separated by seconds or longer during incidents. A distributed model should **represent this gap** as observable state/queues rather than pretending every component succeeds at the exact same instant.

## 36. How to Reason About a Request When the System Can Fail Partially

A systematic analysis approach:

### Step 1. List Nodes and Boundaries

Trace the path from caller to services, DBs, brokers, and storage. Clarify which components are **instances**, which are **quorum-replicated**, and which are **single points of failure**.

### Step 2. Define Success Milestones

Is it when the API receives the message, DB commits, broker ACKs, worker writes data, or user receives email? Do not collapse all of them into one word "done."

### Step 3. Define Unknown States

If a timeout occurs between two milestones, what can the client know and not yet know? Are `UNKNOWN/PENDING`, status lookup by ID, or reconciliation mechanisms needed?

### Step 4. Identify Invariants

For example:

- Each student–lesson pair gets at most one completion record.
- No certificate created before eligibility is met.
- An event is applied at most once in terms of business effect.
- Only a valid leader/quorum can confirm writes.

Enforce invariants at the DB/protocol execution layer, not just in the UI.

### Step 5. Choose Behavior When a Component Is Missing

- **Fail closed** for writes requiring strong consistency.
- **Serve stale** for reads that permit staleness.
- **Queue for later** for jobs that can run asynchronously per contract.
- **Reject with retry guidance** when admission cannot be committed.

### Step 6. Limit Failure Propagation

Set overall deadlines, per-hop timeouts, bounded queues, circuit breakers, concurrency limits, and backoff. Never let thousands of requests hold workers indefinitely.

### Step 7. Verify Recovery

Test crashes at every point: before commit, after commit, before ACK, after ACK, mid-retry, and during network partitions. Verify correctness after all nodes recover, not only response capability when the whole system is healthy.

## 37. Solved Practice Exercises

The exercises below are at the **introductory distributed systems** level, based on the assumptions stated in each problem. Whenever you see the word "guarantee," always ask **under which protocol, failure scope, and ACK milestone**.

### Exercise 1. Are Multiple Threads Necessarily a Distributed System?

**Problem:** A Python process spawns 20 threads sharing a dictionary in RAM. Can we conclude the program already exhibits the properties of a multi-machine distributed system?

**Solution:** No. This is primarily a **concurrent** program within one process, able to share memory. It does not automatically face all problems of message delay, network partition, and independent machine crashes.

### Exercise 2. Distinguish Service and Node

**Problem:** A progress service has 10 replicas running on 10 machines. How many logical services and how many instances are there?

**Solution:** There can be **one logical service** per API contract and **10 instances**. "Node" must be defined by protocol/deployment boundaries; do not assume one service equals one node.

### Exercise 3. Local State and Global State

**Problem:** Node A logs "sent event E1"; node B has not logged "received E1." Can we conclude E1 was permanently lost?

**Solution:** No. E1 could still be in transit, waiting in a broker, delayed, or lost. Deducing global state requires accounting for **messages in transit** and protocol milestones at each node.

### Exercise 4. Partial Failure

**Problem:** The DB-writing API fails while the cache-reading API still serves some pages. Can this be partial failure?

**Solution:** **Yes.** Part of the functionality failed while another part remains active. Do not apply a blanket "system completely down" label without describing scope.

### Exercise 5. Crash-Stop and Crash-Recovery

**Problem:** Node X dies and restarts after 30 seconds, losing RAM state but keeping its WAL. Is this closer to crash-stop or crash-recovery?

**Solution:** **Crash-recovery.** The node can rejoin and must recover from durable state, handle unfinished jobs, and reconcile prior ownership if applicable.

### Exercise 6. Crash vs. Network Partition

**Problem:** Node A cannot reach B, but C can reach both. Is that sufficient proof that B crashed?

**Solution:** No. The A–B link may be broken, ACLs/firewalls/routing may differ, or A may have a fault. Unreachability must always be interpreted **from a specific perspective and network path**.

### Exercise 7. Heartbeat False Suspicion

**Problem:** B is still running but pauses for 5 seconds; A suspects B after 3 seconds without a heartbeat. Is A necessarily right that B died?

**Solution:** No. This can be a **false positive** of the failure detector caused by scheduling/GC/network slowness.

### Exercise 8. Timeout

**Problem:** A client receives no HTTP response after 1 second. Can we be sure the server did not record the score?

**Solution:** No. The server may have committed and lost the response, or never received the request. From the caller's perspective the outcome is **indeterminate**, requiring idempotency/lookup by ID.

### Exercise 9. ACK at Which Layer?

**Problem:** `socket.send(payload)` returns the number of accepted bytes. Is it certain the receiver processed the business logic?

**Solution:** No. API-level send success typically only indicates bytes were accepted by the **local send layer**. An application acknowledgment confirming the processed/committed milestone is needed if business logic requires it.

### Exercise 10. Counter Retry

**Problem:** A client sends "increment completion count by 1"; the server records it, but the response is lost. What will a retry without dedup cause?

**Solution:** It can increment a **second time**. A request ID/transaction or data model change is needed to turn the operation into an appropriate idempotent effect.

### Exercise 11. Idempotency Key

**Problem:** Two requests share the same `request_id`, but one marks lesson A complete and the other marks lesson B. Should the server silently treat them as one valid identical command?

**Solution:** No. You must verify the **scope and payload of the key**; key reuse with a different payload must be detected and handled explicitly, never merged into wrong business logic.

### Exercise 12. Dedup with an In-RAM Set

**Problem:** Two API instances each have their own `seen=set()`. Can they guarantee not processing the same `request_id` twice when a load balancer sends two requests to two different instances?

**Solution:** No. Each instance has separate state. You need a **shared, durable, sufficiently atomic** dedup store or a suitable distributed protocol.

### Exercise 13. Timestamp Ordering

**Problem:** A's clock is 2 seconds ahead of B's. A logs timestamp `10:00:02`; B logs `10:00:01`. Is B's event guaranteed to have occurred before A's?

**Solution:** No. Physical timestamps from two skewed clocks do not prove real-time order or causality.

### Exercise 14. Lamport Clock

**Problem:** Node A sends M with logical timestamp 7; B has logical clock 11 right before receiving M. What is B's clock after receive under Lamport's rule?

**Solution:**

\[
L_B=\max(11,7)+1=12.
\]

Lamport timestamps preserve the direction of causality, yet **a smaller timestamp alone does not prove two events are causally related**.

### Exercise 15. Independent Nodes and Shared Fate

**Problem:** There are three API replicas on three machines, all depending on one DB primary. If the DB loses write capability, do the replicas automatically ensure the system can still write?

**Solution:** No. The DB is a **shared dependency**; replicating the API does not create high availability for DB writes.

### Exercise 16. Asynchronous Replication

**Problem:** The primary ACKs a write before a replica receives it. The primary dies right after ACK, and the replica lacking the write is promoted. What is the risk?

**Solution:** Depending on the protocol, **acknowledged writes may be lost on failover** or require a different recovery mechanism. You must read the exact durability/replication acknowledgment contract.

### Exercise 17. Replication vs. Backup

**Problem:** An accidental delete is replicated to all three copies. Is old data guaranteed to remain on one replica?

**Solution:** No. Replication can propagate accidental deletes. Independent **backups/snapshots/history** and recovery procedures are required.

### Exercise 18. Linearizability

**Problem:** A receives an ACK for writing `value=9`. After A gets the ACK, B starts reading the same object with no competing writes, yet B gets 8. Is this consistent with linearizability?

**Solution:** **No**, under the problem's object and ACK assumptions. Linearizability requires a new read after a completed write to see the new result or a valid state from a subsequent write, of which there is none here.

### Exercise 19. Eventual Consistency

**Problem:** A replica still holds stale data 10 seconds after the primary writes. Does this automatically refute eventual consistency?

**Solution:** No. Eventual consistency does not promise a fixed deadline in its general definition; you must check convergence conditions, product-specific delay bounds, and whether copies remain able to communicate.

### Exercise 20. Read-Your-Writes

**Problem:** A learner just updated their name, and an immediate read request is load-balanced to a stale replica returning the previous name. What might be violated?

**Solution:** **Read-your-writes** for that session, if that is a published product guarantee. Sticky reads, leader reads, or other session-versioning techniques per DBMS may be needed.

### Exercise 21. CAP Under Partition

**Problem:** Two replica groups cannot communicate; both allow conflicting writes and ACK immediately without reconciling via a linearizable protocol. Can linearizability still hold by default?

**Solution:** No. During a partition, continuing to serve all operations on both sides can conflict with strong consistency; the CAP model shows a trade-off must be made per specific guarantee and request type.

### Exercise 22. Three-Node Majority Quorum

**Problem:** A cluster has three members A, B, C. How large is a majority quorum?

**Solution:**

\[
Q=\lfloor3/2\rfloor+1=2.
\]

Any two sets of two nodes intersect in at least one node within the same membership.

### Exercise 23. Five-Node Majority Quorum

**Problem:** A cluster has five members. How many nodes does a majority quorum require? Can it survive two crashes by node count and still have a majority?

**Solution:**

\[
Q=\lfloor5/2\rfloor+1=3.
\]

Considering live node count alone, three nodes remain after two crashes so a majority still exists, **provided they can communicate and other resources/protocols meet requirements**. Do not automatically assume every API stays up.

### Exercise 24. R+W>N

**Problem:** With three replicas, if `R=2` and `W=2`, do read and write quorums always intersect within the same membership?

**Solution:** Yes, because `2+2>3`. However, quorum intersection **is not enough by itself to guarantee linearizability** if the protocol does not specify versions/commits/ordering and concurrent write handling.

### Exercise 25. Safety and Liveness

**Problem:** A cluster lacks quorum so it rejects writes, avoiding confirming two conflicting states. Which property does this behavior protect?

**Solution:** **Safety**. **Liveness** may be temporarily interrupted because the system lacks progress conditions; once quorum recovers, the protocol can resume under its assumptions.

### Exercise 26. Does FLP Mean Consensus Is Useless?

**Problem:** Does the FLP theorem prove every real-world Raft/Paxos cluster cannot reach consensus?

**Solution:** **No.** FLP bounds guaranteed termination in a fully asynchronous model with possible crashes and deterministic protocols. Practical implementations add timing/failure detector assumptions and progress conditions while maintaining protocol safety.

### Exercise 27. Split Brain

**Problem:** During a network split, both nodes P and S promote themselves to primary based solely on timeouts. What is the main risk?

**Solution:** **Two spurious valid writers**, writing conflicting data on both sides. Consensus/quorum/epoch/fencing or an explicit merge contract is required.

### Exercise 28. Fencing Token

**Problem:** Worker A holds lease/token 10; worker B is granted token 11. A wakes up late and sends a write with token 10. Does the token protect anything if storage performs no check?

**Solution:** **No.** The write target must reject operations carrying stale tokens per policy; merely incrementing a token in logs does not stop a stale owner.

### Exercise 29. 2PC

**Problem:** Two DBs need to commit the same business action. Why does a separate `BEGIN/COMMIT` in DB A not make DB B commit atomically with A?

**Solution:** A local transaction does not span independent data sources. An appropriate atomic commit protocol (like 2PC where supported) or another workflow/compensation design is needed. 2PC has limits regarding blocking and recovery.

### Exercise 30. Saga Compensation

**Problem:** Refunding money after collecting payment is a complete "erase from history" rollback or a compensating transaction?

**Solution:** It is a **compensation**—a new action that can fail or arrive late. It does not erase the fact that payment occurred or every observed side effect.

### Exercise 31. Dual-Write Gap

**Problem:** The API commits progress to the DB and crashes before publishing `LessonCompleted`. What happens to the event without an additional mechanism?

**Solution:** It may **never be published**, even though the DB recorded it. A transactional outbox writes the event intent in the same DB transaction so it can be published after a crash.

### Exercise 32. Can Outbox Publish Twice?

**Problem:** A publisher successfully sends event E100 and crashes before marking E100 published. Can a restart resend it?

**Solution:** Yes. Outbox avoids losing event publication intent, **it does not automatically guarantee delivering exactly once**. Consumers need idempotency/dedup by event ID.

### Exercise 33. Circuit Breaker

**Problem:** Service B is slow, and A's requests to B tie up all of A's workers. How can a circuit breaker help?

**Solution:** It temporarily blocks/caps requests to B when failure signals appear, **isolating pressure** and reducing cascading failures. It does not fix B itself and may reject requests that would have succeeded.

### Exercise 34. Backpressure

**Problem:** A producer sends 1,000 events/s while a consumer handles 600 events/s for 10 seconds with no drop/reject. Roughly how much does the backlog grow?

**Solution:**

\[
(1000-600)\times10=4000\text{ events}.
\]

If each event takes 20 KiB, payload alone grows by roughly `4000*20/1024=78.125 MiB`. Queue limits, backpressure, or real capacity increases are needed.

### Exercise 35. Stateless API

**Problem:** Two API instances keep no in-RAM sessions and share one DB. Can all write capability be lost if the DB primary fails?

**Solution:** **Yes.** Stateless APIs make replacing instances easier, yet the DB remains a shared dependency.

### Exercise 36. Clock Ordering

**Problem:** A trace on A records 09:00:01; a trace on B records 09:00:00. Can this be taken as proof B executed before A?

**Solution:** No. You must consider clock skew, correlation/causality, and send/receive relationships, not merely compare wall-clock timestamps.

### Exercise 37. Dedup and Authorization

**Problem:** A client resends a request ID but changes `student_id` to another student. Can a dedup system just look at the ID and return "OK" without checking anything?

**Solution:** It should not. It must check **identity, access permissions, and the idempotency key's payload/scope**; otherwise it could merge erroneously or create an authorization flaw.

### Exercise 38. Testing After Commit Before ACK

**Problem:** To verify the system does not double-record scores when responses are lost, where should the fault be injected?

**Solution:** Let the DB commit succeed, then **drop the response or crash the API before the ACK reaches the client**; then have the client retry with the same request ID and verify the DB has only one effect and the API returns the appropriate status.

### Exercise 39. Does Multi-Zone Guarantee No Shared Failures?

**Problem:** Three replicas sit in three zones, yet the same secret expires everywhere simultaneously. Can all three stop serving?

**Solution:** **Yes.** This is a common-mode failure not solved by zone count. Staged rotation, expiry checks, rollback capability, and secret management are needed.

### Exercise 40. Choosing Behavior by Business Logic

**Problem:** When the DB loses quorum, a system has two endpoints: `GET course descriptions` and `POST grade change`. Must both respond identically?

**Solution:** **No.** You can serve course descriptions from a stale cache if the product allows it, while rejecting/waiting on grade changes to preserve correctness. Degradation rules must be **defined per operation**.

## 38. Common Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "Having many threads makes it a multi-node distributed system." | Concurrent threads in one process do not inherently exhibit network partitions and independent machine failures. |
| "One service is always one node." | A service can have many instances; a node can run multiple services depending on context. |
| "Independent nodes mean no shared resources." | Multiple nodes can share a DB, network, DNS, power, or configuration. |
| "Every node immediately knows the true state of the whole system." | Nodes only have local views and received messages; remote information can be delayed. |
| "Message sent successfully means the receiver finished processing." | Send milestones at one layer differ from business commit/ACK. |
| "Two machines showing identical seconds means timestamps order accurately." | Clock skew and delays prevent wall clocks from automatically proving causal order. |
| "TCP guarantees business logic executes once." | TCP provides a byte stream within a connection; it does not prevent duplicate effects on retry. |
| "A timed-out request means the server definitely did not run." | The server may be running, may have committed, or the response may have been lost. |
| "Missing heartbeats means the node is definitely dead." | Failure detectors can produce false positives due to network/scheduling. |
| "Health check 200 means every feature is healthy." | Liveness differs from readiness/dependencies/business correctness. |
| "Restarting a node always restores all RAM state." | Volatile state can be lost; logs/checkpoints/storage are needed. |
| "A network partition means all nodes died together." | Groups can still operate internally, causing state divergence. |
| "All failures are equivalent to crash-stop." | Crash-recovery, omission, timing, and Byzantine failures have different assumptions. |
| "A protocol tolerating one crash automatically tolerates one Byzantine failure." | Byzantine is a stronger fault model. |
| "Three replicas on the same host survive a host failure." | Shared failure domain means they can die together. |
| "Three replicas across hosts means no single point of failure remains." | Primary DB, DNS, secrets, or control plane can still be common points. |
| "The newest replica is always available at failover." | Async replication can lag; ACK/commit milestones determine guarantees. |
| "Replication replaces backups." | Accidental deletions can replicate to every copy. |
| "Read replicas can return any stale value and remain linearizable." | A read starting after a completed write must respect real-time order under linearizability. |
| "Eventual consistency means always converging in exactly 1 second." | No fixed deadline exists in the general definition; convergence conditions are required. |
| "Consistency in ACID and CAP share the same definition." | ACID C refers to invariants; CAP C typically refers to linearizability under the model. |
| "CAP means pick any two of three properties regardless of network." | The crux is the limit under partitions and the model's requirements. |
| "Returning HTTP 503 means the system is always available under CAP." | Having a transport response does not equate to providing valid functional results for the request. |
| "Quorum intersection alone proves linearizability." | Protocol version/commit/read semantics are needed, not just a count formula. |
| "Two live nodes in a three-node cluster guarantee every task runs." | Communication, storage, and protocol conditions are still required. |
| "Without heartbeats, a node can seize primary authority on its own." | Easy split brain; proper leadership protocol/fencing is required. |
| "A fencing token in logs is enough." | The write target must check and reject outdated tokens. |
| "A smaller Lamport clock proves causality." | Only happened-before ⇒ smaller timestamp is the basic guarantee. |
| "FLP says no practical consensus system can work." | FLP bounds deterministic consensus termination under full asynchrony/crashes. |
| "Quorum-based consensus always progresses even without a majority." | Safety can hold, while liveness pauses when quorum is lacking. |
| "A transaction on DB A automatically covers DB B and sending email." | Independent sources require dedicated coordination/workflow design. |
| "Saga compensation undoes the past as if nothing happened." | Compensation is a new action that can fail and leaves traces. |
| "Outbox always publishes exactly once." | Publishers can republish after crashes; consumers need idempotency. |
| "Just generating a UUID for a request makes it idempotent." | Durable, atomic dedup storage and key/payload/result rules are required. |
| "A `seen` set in each API's RAM prevents cluster-wide duplicates." | Instances have separate state and lose RAM on restart; shared coordination/state is needed. |
| "More retries always increase success." | Retry storms can overload downstream further. |
| "Queues are always unbounded." | Queues have RAM/disk/retention limits and need backpressure. |
| "A stateless API means having zero state." | It still has local/cached state, just not sole durable session state pinned to an instance. |
| "Adding regions removes all common failures." | Logic/config/secret bugs can propagate across all regions. |
| "Circuit breakers fix downstream services automatically." | They mainly limit propagation and reduce load; they do not fix root causes. |
| "A complete trace is always captured even when nodes crash." | Sampling, logging, network, and crashes can leave traces incomplete. |
| "Testing on a healthy network proves fault tolerance." | Fault injection, recovery, invariants, and realistic load are needed. |
| "API returning success and certificate appearing immediately is one atomic step." | Going through DB/outbox/broker/worker creates intermediate states. |

## 39. Checklist for Designing a Distributed Flow

Use this checklist to review an architecture, workflow, or partial-failure bug:

1. **What is the unit of a node?** Process, VM, pod, host, or consensus member?
2. **Which services have multiple instances, and which have only one?**
3. **What local state does each node hold?** Can it be lost on restart?
4. **Where is the source of truth for business data?**
5. **Which network hops, DBs, and brokers do messages traverse?**
6. **Does each hop have distinct "accepted," "processed," and "committed" milestones?**
7. **Which milestone does a response/ACK actually confirm?**
8. **Is there an UNKNOWN state when the remote outcome is unclear?**
9. **Has an end-to-end deadline been defined?**
10. **Does each timeout reflect actual p95–p99 latency/queue times and SLAs?**
11. **If the caller times out after commit, is retrying safe?**
12. **Is there an idempotency key with proper scope and payload validation?**
13. **Is dedup state durable, atomic, and shared at the right scope?**
14. **If an event is delivered twice, will the consumer cause duplicate side effects?**
15. **If a message is lost before reaching the broker, is the publish intent persisted?**
16. **If the publisher crashes after publishing, is the event retried/deduped?**
17. **Are the failure domains of instances, DBs, queues, networks, and DNS known?**
18. **Are there shared dependencies that can cause common-mode failures?**
19. **Do replica/leader/quorum rules specify the failure model?**
20. **During a partition, which parts can still read and which must halt writes?**
21. **Is there a risk of split brain or a stale leader continuing writes?**
22. **If leases/fencing are used, does the write target reject old tokens?**
23. **What is the exact consistency contract?** Linearizable, read-your-writes, or eventual?
24. **Do stale replica reads affect business correctness or permissions?**
25. **Does the system need per-entity/key ordering or global ordering?**
26. **Is anything relying on untrusted physical timestamps?**
27. **Do cross-service transactions have valid compensations/recovery?**
28. **Is workflow state durably stored and queryable?**
29. **Do queues and in-flight requests have count/byte/deadline limits?**
30. **Do backpressure, rejection, and retry-after/backoff coordinate?**
31. **Do circuit breakers/bulkheads limit cascading failures?**
32. **Are there semantically invalid fallbacks giving false success notices?**
33. **Can service discovery/health leave failed endpoints in rotation?**
34. **Are liveness, readiness, and business correctness distinguished?**
35. **Are authentication, authorization, and TLS enforced across necessary boundaries?**
36. **Are message/schema versions compatible during rolling deployments?**
37. **Are replica lag, oldest queue age, retries, and timeouts measured as metrics?**
38. **Are trace IDs propagated properly across APIs, brokers, and workers?**
39. **Are backups, restores, and RPO/RTO tested?**
40. **Are crashes tested before/after commit and before/after ACK?**
41. **Are partitions, message delays, duplicates, and node restarts tested?**
42. **Do fault tests verify both safety and liveness upon recovery?**
43. **Is system behavior known when quorum is lost rather than just returning 200?**
44. **If a zone goes down, are ACKed writes preserved per contract?**
45. **Is business completion state separated from notification delivery?**
46. **Do claims about once-only, zero data loss, and always-available state clear conditions?**

## 40. Core Terminology

| Term | Brief explanation |
| --- | --- |
| **Distributed system** | A system of relatively independent nodes coordinating via messages to provide a shared function |
| **Node** | A computing unit/participant within a defined protocol boundary |
| **Process** | An operating system unit of execution and resources |
| **Service** | A capability with an interface/contract toward other components |
| **Instance/Replica** | A running execution or state copy depending on context |
| **Cluster** | A group of nodes organized as a coordinated unit |
| **RPC** | Remote Procedure Call, invoking a function across process/network boundaries |
| **Message** | Data/intent exchanged between nodes per protocol |
| **Protocol** | A set of rules for format, order, states, errors, and acknowledgment milestones |
| **Local state** | State a node maintains and observes within its own scope |
| **Global state** | Combined state of nodes and message channels within scope |
| **Message in transit** | Message sent but not yet received/applied at the point considered |
| **Latency** | Time between defined execution/transmission milestones |
| **Bandwidth** | Amount of data transmitted per unit time |
| **Partial failure** | Part of the system fails while other parts still make progress |
| **Crash-stop** | Model where a node halts and does not recover within scope |
| **Crash-recovery** | Model where a node can halt and then restart |
| **Omission failure** | Failure where message sending/receiving does not occur as expected |
| **Timing failure** | Failure from responding/executing past time bounds |
| **Network partition** | Some node groups cannot communicate sufficiently to coordinate |
| **Byzantine failure** | Node behaves arbitrarily wrong/conflictingly relative to protocol |
| **Failure domain** | Group of resources that can be affected together by one fault |
| **Common-mode failure** | Shared fault impacting multiple nodes/replicas simultaneously |
| **Shared fate** | Components seemingly separate that depend on a common failure source |
| **Heartbeat** | Periodic message indicating a node's progress/presence per protocol |
| **Failure detector** | Mechanism inferring node availability state from observations |
| **False positive** | Suspecting a node failed when it has not actually crashed |
| **Liveness check** | Check whether a process/mechanism is still running |
| **Readiness check** | Check whether a node is eligible to receive traffic |
| **Timeout** | Wait time limit for an operation |
| **Deadline** | Latest completion time for a request/workflow per contract |
| **Retry** | Re-attempting an operation on failure or unknown outcome |
| **Backoff** | Increasing the interval between retries per policy |
| **Jitter** | Random component in retry timing to avoid synchronized load spikes |
| **Idempotency** | Repeating the same operation per contract without repeating business effects |
| **Idempotency key** | Identifier used to recognize a single business request across attempts |
| **Deduplication** | Detecting/handling duplicate messages or requests |
| **Acknowledgment** | Confirmation of reaching a protocol milestone |
| **At-most-once** | Applied/delivered no more than once within scope; may drop |
| **At-least-once** | Retried/redelivered to increase chance; may duplicate |
| **Exactly-once effect** | Business effect applied once within clear scope/assumptions |
| **Replication** | Maintaining copies of data/state across multiple nodes |
| **Primary/Leader** | Node chosen to hold coordination/write authority per protocol |
| **Follower/Replica** | Node receiving/updating copies per protocol |
| **Replication lag** | Delay of a replica behind the source/commit considered |
| **Consistency model** | Guarantees on observable order and values of operations |
| **Linearizability** | Strong model respecting real-time order of completed operations |
| **Eventual consistency** | Conditional convergence guarantee once updates stop |
| **Read-your-writes** | Client sees its own writes per session contract |
| **Causal consistency** | Respects causal order between operations per model |
| **CAP** | Result about consistency/availability under network partitions per assumptions |
| **Quorum** | Set of members large enough to participate in a decision/operation per protocol |
| **Quorum intersection** | Required quorums share overlapping members within membership |
| **Consensus** | Multiple nodes agreeing on a decision under a failure/timing model |
| **Safety** | Forbidden bad thing does not happen |
| **Liveness** | System eventually makes progress under required conditions |
| **FLP** | Result bounding deterministic consensus termination in fully asynchronous crash-prone systems |
| **Split brain** | Multiple sides simultaneously believe they hold exclusive roles, risking conflicting writes |
| **Term/Epoch** | Generation number distinguishing leadership/state eras |
| **Lease** | Temporary time-bounded right granted per protocol |
| **Fencing token** | Token enabling a resource to reject operations from an old owner/leader |
| **Happened-before** | Causal ordering relation between events |
| **Lamport clock** | Logical counter preserving basic causal direction |
| **Vector clock** | Logical structure capable of representing richer causal information |
| **2PC** | Two-phase commit, atomic commit coordination protocol with known limitations |
| **Saga** | Sequence of local transactions and compensating actions in a workflow |
| **Compensation** | Business compensating action after failure, not an absolute physical rollback |
| **Transactional outbox** | Recording event-publish intent and business change in one DB transaction |
| **Outbox publisher** | Component forwarding saved events from outbox to broker |
| **Event broker** | Component storing/forwarding messages per contract |
| **Service discovery** | Finding available instances/endpoints of a service |
| **Load balancer** | Distributing requests to instances per policy |
| **Circuit breaker** | Mechanism temporarily isolating a dependency on observed errors/overload |
| **Bulkhead isolation** | Partitioning capacity to reduce fault spread across work groups |
| **Backpressure** | Throttling data producers when consumers cannot keep up |
| **Cascading failure** | Failure/slowness in one component spreading to fail many components |
| **Stateless service** | Instance not relying on unique durable session state in memory |
| **Stateful service** | Service with state/ownership that must be intentionally maintained/recovered |
| **Shard** | Data partition/processing scope assigned to part of a system |
| **WAL** | Write-ahead logging, log mechanism for recovery/replication depending on DB |
| **Checkpoint/Snapshot** | Saved state milestone for recovery/observation |
| **RPO** | Recovery Point Objective, maximum tolerable data-loss point |
| **RTO** | Recovery Time Objective, target recovery time |
| **Distributed tracing** | Tracking a request across services/spans via context |
| **Correlation ID** | Identifier linking related records of the same request |
| **Fault injection** | Intentionally creating controlled faults for testing |
| **Chaos engineering** | Practice of testing system behavior under controlled anomalies |
| **Graceful degradation** | Keeping functions serviceable within contract when part fails |

## 41. Summary: Uncertainty Is a Property That Must Be Designed For

A distributed system consists of multiple **nodes with separate execution schedules, states, and failure paths**. They do not directly see a single "current global state," but learn information through messages that can be **delayed, lost, duplicated, or arrive after they are no longer useful**.

**Partial failure** is the foundational problem: a node can be alive yet unable to write to the DB; a request can commit yet the client receives no response; a replica can return stale data; an auxiliary service can fail while core functionality stays up.

Key takeaways:

- **A timeout is an observation of no timely response, not proof that a node died or a transaction failed to commit.**
- **Retries require idempotency, deadlines, and backoff**, because a request may have executed before the ACK was lost.
- **Replication is not automatically consistency or backup**; understand ACK milestones, lag, and failover.
- **Partitions make coordination harder**; quorums/consensus are techniques under specific assumptions, not one-size-fits-all formulas.
- **A multi-service workflow is not automatically a transaction**; outbox, Sagas, compensation, or appropriate coordination may be needed.
- **Each function needs explicit failure behavior**: reject to preserve correctness, serve permitted stale data, or enqueue work for later processing.
- **Fault tolerance must be verified** using telemetry, crash/timeout/partition tests, backup/restore checks, and data invariants.

When designing a distributed operation, ask four questions:

1. **Which node knows what, and via which message?**
2. **If a message is lost/delayed or a node restarts, what outcomes remain possible?**
3. **At which milestone is the success contract confirmed, and is repeating the operation safe?**
4. **How will the system recover cleanly without duplicate effects, conflicts, or data loss?**

Final principle: **"You cannot assume all components are alive together, see one state together, and finish at once; turn the uncertainty of partial failure into explicitly defined states, constraints, limits, and recovery procedures."**
