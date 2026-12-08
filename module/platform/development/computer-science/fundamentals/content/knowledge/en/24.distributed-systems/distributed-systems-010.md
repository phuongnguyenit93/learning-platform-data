# Availability, Fault Tolerance, and Cross-Node Coordination Cost

> **Chapter:** Distributed Systems  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to programs, operating systems, networks, databases, and practical problems.

An application running on a single machine can stop serving when that machine turns off. To increase reliability, an engineering team deploys three machines and stores data across multiple nodes. Yet a new problem emerges: machine A has written an order, while machine B has not received the replica; a flaky network connection makes C think A has died; two nodes simultaneously claim the leader role; and then the client receives a timeout even though the order may have been written successfully. **Adding nodes does not automatically eliminate faults; it changes the types of faults the system must solve.**

This lesson studies three related but **not synonymous** concepts:

- **Availability:** when a valid request arrives, can the service serve it according to the committed standard and deadline?
- **Fault tolerance:** can the system continue to satisfy certain functional, data, and safety requirements when identified faults occur?
- **Coordination cost:** how many messages must nodes exchange, how long must they wait, how much state must they hold, or how many operations must they reject to achieve shared guarantees?

~~~mermaid
flowchart LR
    U["Client: write order"] --> A["Node A"]
    A --> B["Node B"]
    A --> C["Node C"]
    B -. "Slow network / packet loss" .- C
    A --> R{"Which nodes' ACKs are needed?"}
    R --> F["Return result, timeout, or retry"]
~~~

Suppose node A has written the data and then sends it to B and C. If A **returns success immediately**, latency can be low, but a failure right afterward can lose unreplicated data. If A **waits for sufficiently strong replicas**, data safety can increase according to the protocol, but the request must pay extra round trips and may **fail to complete** when the network is partitioned. There is no single universal configuration that optimizes every type of request.

The examples in this lesson use **logical nodes, replicas, service clusters, clients, messages, and clocks**. A node can be a process, virtual machine, physical machine, or member of a storage service. When illustrating a specific system, the lesson explicitly states **assumptions** rather than treating the choice of one DBMS or consensus protocol as a universal law for all distributed systems. The Python snippets are learning examples and **were not executed when authoring the lesson**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **fault, error, failure**, availability, reliability, resilience, and fault tolerance in a concrete scenario.
2. State the **fault model** clearly before claiming a system is "fault-tolerant".
3. Analyze **crash-stop, crash-recovery, timeout, partition, packet loss/reordering, common-mode software bugs, and data corruption** faults.
4. Understand why a timeout does not prove a node is dead and why **partial failure** is a defining characteristic of distributed systems.
5. Calculate **availability fraction, downtime budget, SLI/SLO** and explain the limitations of averages.
6. Evaluate **redundancy**, failure domains, failover, and the limits of independent-probability formulas.
7. Distinguish **synchronous, asynchronous, quorum, primary–replica, and multi-leader** replication at the guarantee level.
8. Explain accurately the **CAP intuition under a network partition**, avoiding the misconception that "a system chooses only two of three properties" at all times.
9. Distinguish **linearizability, serializability, eventual consistency, read-your-writes, and convergence**, as well as the boundary of each commitment.
10. Describe why **leader election, consensus, quorum, epoch/term, fencing tokens, and leases** must work together closely.
11. Compute the **quorum intersection** condition and recognize that \(R+W>N\) **does not by itself create a linearizable register**.
12. Analyze cost components: **message count, round trips, RTT, bandwidth, log replication, lock contention, tail latency, and cross-region latency**.
13. Design **timeouts, retries, idempotency, backoff, circuit breakers, bulkheads, and backpressure** without worsening an incident.
14. Distinguish **node failover** from **durable recovery, RPO/RTO, and backups**; do not treat a replica as a backup.
15. Reason about how to handle **unknown commit outcomes**, transactions/outboxes, and side effects spanning multiple services.
16. Propose architectural models based on **invariants, failure model, consistency requirements, SLOs, and costs**, not just technology names.
17. Analyze event histories, **fault injection** testing, and identify missing evidence when observing an incident.

## 2. Distributed Systems and Units of Guarantee

### 2.1. Why is a multi-node program different from a multi-threaded program?

Within a single process, multiple threads can use shared memory and synchronization primitives under the language/OS memory model. In a distributed system, processes/nodes typically communicate via **message passing**; by default, they have neither a shared heap nor a reliable shared absolute clock.

~~~text
Single multi-threaded process      Distributed system
┌────────────────────┐             ┌──────────────────┐
│ Thread 1 Thread 2  │             │ Node A: state A  │
│    Shared memory   │             └────────┬─────────┘
└────────────────────┘                      │ Network
                                            ▼
                                   ┌──────────────────┐
                                   │ Node B: state B  │
                                   └──────────────────┘
~~~

A node cannot instantaneously read another node's local variables. It must **send a request, receive a message, read a replica, or participate in a protocol**. The other node may have already changed state while the message was in transit.

### 2.2. A node does not always correspond to a physical machine

"Three replicas" could be three processes on **one host**, three VMs on the same rack, or three machines in different geographic regions. If three processes share a single host, one host power outage can take all of them down. Therefore, the number of logical nodes is **insufficient** to conclude that the system tolerates losing a machine, an availability zone, or a region.

To claim fault tolerance, one must state the **degree of independence of failure domains**, for example:

- Process/OS instance.
- Physical host or hypervisor.
- Rack, switch, power distribution unit.
- Availability zone/data center.
- Region, WAN network, provider.
- Shared database/storage backend, DNS, or control plane.

### 2.3. Services and data can have different boundaries

A system typically has multiple layers:

~~~mermaid
flowchart TD
    C["Client"] --> L["Load balancer / gateway"]
    L --> A["App node A"]
    L --> B["App node B"]
    A --> D["Database primary"]
    B --> D
    D --> R["Database replica"]
    A --> Q["Message broker"]
    B --> Q
~~~

If B keeps running when A fails, the application layer **may remain available**. However, if the sole DB primary fails and the system has no valid failover path, both A and B may be **unable to serve write operations**. The availability condition of an entire request is a joint condition across **all dependencies on the execution path**.

### 2.4. Distinguishing fault, error, and failure

In one standard dependability terminology:

- **Fault (cause of malfunction):** hardware, software, configuration, or another agent capable of causing an error, such as a faulty NIC.
- **Error (erroneous internal state):** internal system state that diverges from the desired state, such as a replica holding a corrupted entry.
- **Failure (observable failure):** the service does not deliver the committed behavior at the evaluated boundary, such as a valid request failing to complete within its deadline.

A causal chain might look like:

~~~text
Disk fault → checksum error → data replica unavailable
           → client read timeout if no replacement replica exists
~~~

Not **every fault causes a failure**: detection, redundancy, and recovery mechanisms can mask errors from users. Not **every timeout** proves a hardware fault: the system may simply be slow due to overload or queueing.

### 2.5. Availability differs from reliability

**Availability** typically concerns the ability to serve at a given point in time or over a defined interval. **Reliability** relates to the probability that the system maintains correct behavior **continuously over a period of time** under a given model.

For example, a service that restarts every minute and serves for 59 seconds out of 60 can achieve a certain "time up" ratio, yet a 2-minute-long transaction **never completes**. High average availability on one metric does not guarantee the reliability of individual workflows.

### 2.6. Fault tolerance is not an absolute synonym for high availability

**Fault tolerance** requires stating "which types of faults are tolerated" and "which commitments are preserved." A system can:

- Tolerate one node crashing and continue accepting writes.
- Tolerate one node crashing but only allow reads.
- Preserve data correctness yet stop serving writes when the network partitions.
- Recover after a crash in a few minutes without meeting a very high availability SLO.

**High availability (HA)** emphasizes nearly continuous serving according to a target; **fault tolerance** refers to the mechanisms/properties when faults occur. A system may prioritize **safety over availability** when lacking a quorum; that can be **intended behavior by design**, not a flaw in the algorithm's correctness.

### 2.7. Safety and liveness

Two very useful classifications in distributed algorithms:

- **Safety:** bad things **do not happen**. For example, no two different leaders ever commit two conflicting write histories for the same log.
- **Liveness:** good things **eventually happen** under the required assumptions. For example, a valid request eventually completes if enough nodes are active and the network satisfies progress conditions.

A protocol may temporarily sacrifice progress to preserve safety:

~~~text
Partition occurs
  → insufficient quorum
  → reject new writes
  → avoid two conflicting commit histories
~~~

However, one cannot simply say "liveness is guaranteed" if the system can stay partitioned **indefinitely** or an adversary keeps delaying every message; one must state connectivity recovery conditions, fairness, and timing assumptions.

### 2.8. Three questions to validate a claim

When encountering the claim "the cluster is highly reliable", ask:

1. **What fault?** Single-node crash-stop, network partition, zone loss, simultaneous application bug, or data corruption?
2. **Serving what?** Reads, writes, multi-key transactions, logins, payments, analytical queries?
3. **To what extent?** Zero loss of acknowledged data, completion under 500 ms, stale values allowed, what RPO/RTO?

A verifiable promise requires **fault model + observable behavior + threshold + scope**.

## 3. Partial Failure: Not Seeing Each Other Does Not Mean Dead

### 3.1. Crash-stop and crash-recovery

**Crash-stop:** a node stops executing and **does not return** within the algorithmic model under consideration. Remaining nodes know the node is lost only through corresponding signals.

**Crash-recovery:** a node may die and then restart, potentially losing volatile state while retaining durable data. Upon returning, it must know its **log term, data version, and allowed participation state**.

A protocol safe under crash-stop **is not automatically safe under crash-recovery** if after restarting a node forgets its term and might sign off on an old decision conflicting with the committed log.

### 3.2. Networks do not guarantee absolute timing

An **asynchronous** model assumes no known fixed upper bound on:

- The time a message takes to travel between nodes.
- The time a process waits for the scheduler to run.
- The time a node takes to respond.

A request waiting 5 seconds without a response may mean the peer **has crashed**, but it can also be due to **slow network, GC pause, CPU overload, disk stall, or packet loss**.

### 3.3. A timeout is a suspicion, not proof

Example:

~~~text
T0: A sends a heartbeat to B.
T1: B pauses for 4 seconds and does not reply.
T2: A times out after 2 seconds and suspects B died.
T3: B resumes operating, believing it is still the leader.
~~~

If A immediately elects a new leader and both old and new leaders are allowed to write directly to storage without **term/fencing**, **split-brain** can occur. Thus a "heartbeat timeout" is only an input to the **failure detector and leadership-change protocol**, not proof by itself that B has stopped having side effects.

### 3.4. What is a partition?

A **network partition** is a situation where communication between groups of nodes fails to meet the system's required conditions, whether due to lost links, dropped packets, or latency/packet loss preventing nodes from communicating usefully.

~~~text
Group 1: A ↔ B       X X X       Group 2: C ↔ D
                   Partition
~~~

Both groups may still have running CPUs, intact disks, and keep receiving requests from clients in their own group. This is **partial failure**: not the entire system is dead.

A partitioned node **does not necessarily know that it itself is partitioned**; it only observes missing responses on specific links.

### 3.5. Message loss, duplication, and reordering

In realistic network models, applications must prepare for:

- Messages failing to arrive due to errors/timeouts.
- Retries causing **duplicate requests** to be sent.
- Messages arriving late after the client has already given up.
- Messages taking different routes or sessions arriving in unpredictable order.
- A TCP connection breaking after a request has been processed but before the response reaches the client.

TCP provides an ordered byte stream **within a single active connection**, but **does not guarantee exactly-once execution of business requests across reconnects/retries**.

### 3.6. Byzantine faults are not crash faults

**Crash/omission fault:** a node may stop or omit responses, but does not intentionally send arbitrary conflicting information under the model.

**Byzantine fault:** a node may send inconsistent or malicious information to different peers under the model, such as a replica signing confirmations for two different values.

Many popular consensus protocols used in DB clusters, such as the Raft family, are designed primarily for **crash faults**, not general Byzantine fault tolerance. Tolerating Byzantine faults requires **a different model, node count, authentication, and algorithm**; do not infer that "3 replicas tolerate 1 crash" equals "3 replicas tolerate 1 malicious node".

### 3.7. Common-mode failure

If three machines share:

- One power source.
- One DNS resolver or one load balancer.
- One software version containing the same bug.
- The same expiring configuration/secret.
- The same storage backend or control plane.

then a fault at the shared dependency can cause **all three to become unavailable simultaneously**. Correlated failures break the simple assumption that replicas **fail independently**. To analyze availability, one must draw the entire **dependency graph and failure domains**, not merely count nodes.

### 3.8. Clocks are not a simple source of truth

Machines have different **wall clocks** due to drift, skew, NTP adjustments, or operating conditions. A timestamp generated by A being later than a timestamp generated by B **does not guarantee event A happened after event B** without an additional protocol.

Use:

- **Monotonic clocks** to measure local elapsed time/deadlines.
- **Logical clocks / sequence numbers / terms** to track necessary ordering relationships.
- **Distributed clock assumptions** only when a protocol genuinely relies on a bounded clock skew.

A time-based lease that ignores drift, pauses, and fencing can allow an old leader to **keep writing after the lease has already been granted to another party**.

### 3.9. An incident can consist of cascading faults

~~~mermaid
flowchart TD
    A["Network latency increases"] --> B["Heartbeat timeout"]
    B --> C["Failure detector suspects leader died"]
    C --> D["Election / failover"]
    D --> E["Many clients retry simultaneously"]
    E --> F["New replica overloaded"]
    F --> G["More timeouts and retries"]
~~~

This is an example of a **fault amplification loop**. A brief network slowdown can trigger a **retry storm** that keeps the service from recovering even after connectivity improves. Fault tolerance therefore includes **load control and bounded recovery**, not just detecting dead nodes.

## 4. Measuring Availability: SLI, SLO, Downtime, and Error Budget

### 4.1. Defining what "able to serve" means

If a service returns HTTP 200 but takes 20 seconds when the contract requires under 500 ms, is it **available**? The answer depends on how the **Service Level Indicator (SLI)** is defined.

Example of a request-based SLI:

\[
\mathrm{Availability}_{\mathrm{request}}
=\frac{\text{number of valid requests completed to spec}}
{\text{total valid requests in measurement scope}}.
\]

"To spec" may require:

- Returning no server errors beyond excluded client errors.
- **Responding within the latency threshold**.
- Data not being stale beyond the allowed limit.
- Transactions not violating invariants.

An **HTTP 200 with wrong content** should not count as a success on a correctness-aware SLI; an HTTP 404 for a genuinely nonexistent resource may **not be a server availability error**.

### 4.2. Time-based vs. request-based availability

Two measurement methods are not identical:

**Time-based:** the fraction of time the service is "up" according to a probing method.

\[
A_{\mathrm{time}}
=\frac{T_{\mathrm{measured}}-T_{\mathrm{unavailable}}}
{T_{\mathrm{measured}}}.
\]

**Request-based:** the fraction of requests meeting spec in the measurement window. If an incident happens during peak hours, the request-based SLI can be much worse than the time-based SLI. A few successful health-check endpoints also **do not prove** all business paths are available.

### 4.3. "Number of nines" and downtime budget

Assuming a **30-day** month:

\[
T=30\times24\times60=43\,200\ \mathrm{minutes}.
\]

When calculating availability by time, the unavailability budget is:

\[
D=(1-A)\times T.
\]

| Availability target | Error / unavailability rate | Equivalent downtime in 30 days |
| --- | ---: | ---: |
| 99% | 1% | 432 minutes = 7 hours 12 minutes |
| 99.9% | 0.1% | 43.2 minutes |
| 99.95% | 0.05% | 21.6 minutes |
| 99.99% | 0.01% | 4.32 minutes |
| 99.999% | 0.001% | 0.432 minutes = 25.92 seconds |

The table is merely a conversion of **time-based targets for a 30-day month**, not a provider commitment. For request-based SLIs, "43.2 minutes" is not an accurate interpretation if traffic varies by hour.

### 4.4. SLO differs from SLA

- **SLI:** the metric, e.g. `successful_requests / valid_requests`.
- **SLO (Service Level Objective):** internal/technical target, e.g. at least 99.9% of requests under 500 ms and answered correctly.
- **SLA (Service Level Agreement):** agreement with customers, which may include definitions, exclusions, and remedies when missed.

SLOs are usually more detailed than a single availability number. A system can have **separate SLOs for reads, writes, ordering, payments, and recovery**, because each operation type has different paths and dependencies.

### 4.5. Error budget

If the SLO is 99.9% of valid requests in a window containing \(N=2\,000\,000\) requests:

\[
E=(1-0.999)\times 2\,000\,000
=2\,000\text{ requests}.
\]

This is the **error budget** under the chosen request-based definition. If an incident causes 2,500 requests to fail spec, the system has exceeded its budget for the window, even if the incident lasted only a few minutes.

An error budget is a **tool for managing software change risk and stability**, not "a budget allowing intentional data corruption." Monetary or safety invariants may require a **zero-violation** target independent of the availability budget.

### 4.6. MTBF and MTTR

In a simple **repairable system** model in steady state, where uptime and downtime cycles can be described by mean time between failures (MTBF) and mean time to repair/restore (MTTR), we often see:

\[
A\approx\frac{\mathrm{MTBF}}
{\mathrm{MTBF}+\mathrm{MTTR}}.
\]

For example, MTBF = 100 hours and MTTR = 1 hour:

\[
A\approx\frac{100}{101}\approx99.01\%.
\]

**The model's assumptions matter greatly:** this is an average model for consistently defined uptime/downtime cycles; it does not by itself derive failure-time distributions, tail latency, or the impact of correlated failures. In other literature, MTTF and MTBF follow different conventions for repairable vs. non-repairable components; terminology must be aligned.

### 4.7. Reducing MTTR is sometimes more effective than adding another replica

If a cluster has slow fault detection, failover procedures require manual intervention, and operators miss alerts, **adding another replica** may not meaningfully reduce downtime. Reducing the time for **detection → failover decision → data recovery → request rerouting** can raise availability directly.

However, shortening timeouts excessively also increases **false suspicion and churn**. A good target must balance **detection speed** against **accuracy** and leader re-election cost.

### 4.8. Latency SLO and tail latency

P50, P95, and P99 are latency percentiles under the same measurement method. P99 = 800 ms means roughly 99% of observations have latency **not exceeding that level** under the appropriate sample calculation; it does not mean every request is at most 800 ms.

A request fanning out to 20 dependencies is heavily affected by **a single slow dependency** if it must wait for all of them; the overall request's P99 can be worse than each component's P99 depending on dependency structure and correlation.

### 4.9. User journey availability differs from endpoint availability

A "successful order placement" journey may require:

~~~text
Login → product lookup → reserve inventory → payment → order confirmation
~~~

If each step has its own completion probability \(a_i\), and **assuming independence** (unrealistic for many shared failures), the probability that the whole chain succeeds is:

\[
A_{\mathrm{journey}}=\prod_{i=1}^{n}a_i.
\]

With four steps, each at 99.9%:

\[
0.999^4\approx0.996006\approx99.60\%.
\]

In real systems, faults can be **correlated**, later steps only execute if earlier ones succeed, and there are retries and fallbacks; the formula above is only a model illustration. Yet it shows why **every microservice being 99.9%** does not automatically yield a 99.9% user journey.

### 4.10. Safety metrics should also be tracked

Beyond availability:

- **Number of invariant violations**, e.g. selling the same seat twice.
- **Unknown outcome requests** not yet reconciled.
- **Replication lag** and stale-read errors.
- **Age of data in the outbox** not yet published.
- **Number of leader changes**, quorum losses, serialization failures.
- **Restore capability** and actually measured restore time.

A service that answers 100% quickly yet occasionally **accepts duplicate transactions** is not "reliable" by financial correctness standards.

## 5. Redundancy and Failure Domains: Adding Nodes Is Not Enough

### 5.1. Redundancy helps when the avoided faults are sufficiently independent

Suppose a node has probability \(q\) of **not functioning at a chosen instant**, two nodes are independent, and **at least one node** is needed to function. Then:

\[
P(\text{both fail})=q^2,
\]

\[
A_{1\text{-of-}2}=1-q^2.
\]

If \(q=0.01\), modeled availability is:

\[
A_{1\text{-of-}2}=1-0.01^2=99.99\%.
\]

**This is not a prediction for a real two-server service.** The model assumes **independent** faults, equivalent servers, working load balancer/routing, zero-downtime failover, and requests not needing a shared storage layer that could fail.

### 5.2. N replicas requiring at least k alive

If there are \(n\) independent nodes, each functioning with probability \(p\), and at least \(k\) nodes must be alive, the probability under the binomial model is:

\[
A_{\ge k}=
\sum_{i=k}^{n}\binom{n}{i}p^i(1-p)^{n-i}.
\]

With \(n=3\), \(k=2\), \(p=0.99\):

\[
A_{\ge2}
=\binom32p^2(1-p)+p^3
=3(0.99)^2(0.01)+(0.99)^3
=0.999702.
\]

The result is **99.9702%** in the live-node-count model; it does not yet account for **inter-node networking, quorum membership, latency, leader election, and client path health**.

### 5.3. Why can three nodes be less available than two?

If an operation requires **all three replicas** to respond, ideal availability when each node operates with probability \(p\) is:

\[
A_{\mathrm{all\ 3}}=p^3.
\]

With \(p=0.99\), \(p^3\approx97.0299\%\), lower than a single 99% node under the model. Adding replicas while **forcing waits on all of them** can reduce availability, while increasing durability in some cases.

Therefore, one must distinguish:

- **Replication factor:** how many copies exist.
- **Ack requirement / quorum:** how many parties must participate in an operation.
- **Failure independence:** how truly separated the replicas are.

### 5.4. Common dependencies invalidate the independence formula

Suppose three app servers sit behind **a single load balancer** and use **a single primary database**. If the load balancer or DB primary fails, all three healthy app servers may still fail to serve requests.

~~~mermaid
flowchart TD
    U["Clients"] --> L["Single load balancer"]
    L --> A["App A"]
    L --> B["App B"]
    L --> C["App C"]
    A --> DB["Single shared DB / storage"]
    B --> DB
    C --> DB
~~~

Redundancy must be **evaluated end-to-end**. Replicas at the app tier do not eliminate single points of failure in DNS, load balancers, databases, secret managers, or the network.

### 5.5. Replicas across three availability zones

One deployment layout:

~~~text
Zone 1: Replica A
Zone 2: Replica B
Zone 3: Replica C
~~~

If each zone fails independently and the protocol can operate with a **2-of-3 quorum**, the cluster can retain enough replicas when losing one zone. However, one must verify **network paths between the two remaining zones, committed data on the quorum, shared configuration sources, and client routing**.

"Deployed across 3 AZs" does not prove all geographic outages or rollout bugs are tolerated.

### 5.6. Active–passive and active–active

**Active–passive:** one node actively receives primary traffic/writes; standby nodes wait to be promoted. Requires **failover detection, data catch-up, fencing, and client rerouting**.

**Active–active:** multiple nodes serve concurrently under a contract, which may mean:

- Only co-serving reads / stateless requests.
- Co-accepting writes while coordinating via an **underlying leader/consensus log**.
- Using multi-leader replication with **conflict resolution** mechanisms.

Do not treat the active–active label as meaning **every node is allowed to write the same key without conflicts and without losing information**.

### 5.7. Software failure domains

If all three replicas receive the same update containing a data bug, they can **all fail together**. Some mitigations:

- Canary/rolling update rollouts.
- Version compatibility tests.
- Feature flags and rollback strategies.
- Keeping appropriate **immutable/out-of-band backups**.
- Testing backward/forward-compatible migrations.

Separating across hosts/AZs protects against some infrastructure faults, **not automatically against shared logic bugs**.

### 5.8. A replica is not a backup

Replication can very quickly propagate an erroneous `DELETE` command or corrupted data written by the application. **Backups** require retention policies, point-in-time recovery, separate permissions, and separate storage locations; and you must **test restores**.

Systems need both **replicas for fast serving/failover** and **backups to recover from data errors/widespread destruction**, depending on RPO/RTO.

### 5.9. A table for choosing replica counts by goal

| Deployment pattern | Can improve | Does not automatically guarantee |
| --- | --- | --- |
| Single app server | Simplicity, minimal coordination | Surviving host crash |
| Two app servers + load balancer | Serving when one app node fails if LB/routing is healthy | DB/LB no longer being SPOFs |
| Three data replicas, majority quorum | Tolerating one replica crash under protocol conditions | Full WAN partition tolerance everywhere, zero latency |
| One primary + async replica | Read scaling/failover depending on design | Zero loss of last commit on sudden primary death |
| Multi-region replicas | Ability to serve from another region after regional outage | Strongly consistent low-latency writes in every region |
| Multiple backups in separate failure domains | Recovery after accidental deletion/storage loss | Instant failover, zero RTO |

### 5.10. Is failover zero downtime?

Even when healthy data replicas exist:

1. Detect or suspect the old node is no longer serving.
2. Verify/obtain sufficient authority to **elect a new leader**.
3. Handle **fencing the old leader**.
4. Recover/integrate the required log or data.
5. Reroute clients to the new endpoint.
6. Resume serving at SLO levels.

These steps can introduce an **interruption window**. Automatic failover does not mean **zero failed requests**; retries/idempotency and end-to-end verification remain necessary.

## 6. Data Replication: Acknowledgment Cost and Freshness

### 6.1. What does replication protect?

Data residing on only a single machine's disk risks becoming inaccessible when that machine fails. **Replication** creates copies across multiple nodes, helping serve reads or recover when another copy is unavailable.

However, to know where **committed** data exists, a protocol is required:

~~~text
Client → Primary A: write X=1
A → Replica B: replicate X=1
A → Replica C: replicate X=1
When does A return success?
~~~

Answering that final question is the heart of the **latency vs. durability/consistency vs. availability** trade-off.

### 6.2. Asynchronous replication

In the simple model:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Primary A
    participant B as Replica B
    C->>A: Write X=1
    A->>A: Store/commit locally per contract
    A-->>C: Success
    A->>B: Replicate X=1 (later)
    B-->>A: ACK (may arrive later)
~~~

Common advantage: **client latency** does not wait on replicas. However, if the primary dies after the client has received success but **before sufficiently durable replicas** receive/write the data, a failover to an older replica may **lack the just-acknowledged commit**.

The amount of data that could be lost must be stated under **RPO/fault model**. Not all async replication systems share the same failover policy; some refuse to promote overly stale replicas or use supplementary mechanisms.

### 6.3. Synchronous/quorum acknowledgment

In another protocol, A reports success only once the required replicas confirm the state has reached the demanded level:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Leader A
    participant B as Replica B
    participant D as Replica C
    C->>A: Write X=1
    A->>B: Replicate log entry
    A->>D: Replicate log entry
    B-->>A: ACK
    Note over A: If A+B forms a valid quorum
    A-->>C: Success per commit contract
    D-->>A: ACK may arrive later
~~~

An **ACK** might mean "received in RAM", "written to a durable journal", "applied to the state machine", or another level. One should not say "sync replicated" without stating **which layer the ack reached**.

Synchronous/quorum acknowledgment can reduce the post-fault data loss window for the promised fault model, but **slow networks/partitions** can force commits to wait or halt progress.

### 6.4. Primary–replica reads can be stale

If a write commits on the primary and then a client reads from a replica that has not yet applied the log, it may see an older value. This is **replication lag**, not necessarily broken atomicity at the primary.

If the API promises **read-your-writes**, it needs to:

- Route reads to a replica that has caught up to the commit the client saw.
- Use a **version/log position/consistency token**.
- Or read from the leader per the system's contract.

A random round-robin router across all replicas **does not automatically guarantee** read-your-writes or linearizability.

### 6.5. Multi-leader replication

In a multi-leader model, regions can accept writes independently and then exchange changes. When two regions concurrently modify **the same record**, conflicts must be resolved:

~~~text
Region A: name = "Lan"
Region B: name = "Linh"
Network partition → both versions accepted
Heal → synchronize: what is the final result?
~~~

Strategies include last-write-wins, domain-specific merge, CRDTs, conflict queues for users, or custom rules. However, **last-write-wins can silently drop a valid update** and relies on timestamp/ordering semantics; it is unsuitable for every domain, especially monetary operations.

### 6.6. CRDTs and coordination work

Certain structures such as **CRDTs (Conflict-free Replicated Data Types)** are designed so replicas can update under specified conditions and then merge deterministically to converge, under assumptions about delivery and operations.

For example, a grow-only set can merge via union:

\[
S_{\mathrm{merged}}=S_A\cup S_B.
\]

Set union is **commutative, associative, and idempotent**:

\[
A\cup B=B\cup A,\quad
(A\cup B)\cup C=A\cup(B\cup C),\quad
A\cup A=A.
\]

Because of this, message ordering or duplicates do not alter the merge result of this set type. However, a CRDT **does not by itself enforce global invariants** such as "each ticket is sold only once" or "non-negative balance" when regions accept independent transactions; quotas/escrow or additional coordination are needed.

### 6.7. Eventual convergence does not specify a concrete deadline

In an eventual consistency protocol with progress, if no new writes occur and necessary updates are eventually transmitted/applied under its assumptions, replicas can converge. This is a property **under conditions**, not a guarantee that:

- Every read is always fresh.
- Replicas converge in **exactly 100 ms** if no bound is stated.
- Data will not be overwritten/lost during conflicts.
- All multi-key business workflows preserve invariants.

### 6.8. When to choose async vs. sync?

| Requirement | Often leans toward | Trade-offs to verify |
| --- | --- | --- |
| Profile updates not ultra-sensitive to loss | Async replication may fit | Staleness, failover data loss |
| Confirmed monetary transactions | Quorum/sync durability or suitable strong protocol | WAN latency, quorum loss, backups |
| Read-heavy catalog | Read replicas and caches | Invalidation, read-your-writes, staleness |
| Fast writes across partitioned regions | Multi-leader/eventual per domain | Conflict handling, invariants |
| One seat sold at most once | Central serialization/quorum/unique reservation | Availability when lacking quorum, contention |

There is no property of "fast, always available, immediately consistent, and coordination-free" for every workload under every network partition. Good design means **making explicit what must be protected**.

### 6.9. Replication is not erasure coding

**Replication** stores multiple copies of data (often full copies). **Erasure coding** splits data into data and parity fragments to reconstruct when up to a code-defined number of fragments are lost.

Erasure coding can save storage space compared to keeping multiple full copies, but reads/writes, reconstruction, parity updates, and recovery have **different CPU/bandwidth/coordination costs**. Storage systems often combine mechanisms based on hot/cold data and latency needs.

### 6.10. Choosing consistency levels per operation type

One application may accept:

- Content recommendations: minutes of staleness, eventual convergence.
- Inventory display: brief staleness with a "subject to change" indicator.
- Confirming sale of the last unit: must enforce the **no-overselling invariant**.
- Committed transaction history: reads must align with an appropriate point and not expose ineligible uncommitted records.

An entire system does not need a single label of "strong consistency" or "eventual". One should set a **contract per operation and data group**, then choose storage/coordination layers that satisfy it.

## 7. CAP: What Happens When the Network Partitions?

### 7.1. CAP must be read within the right model

CAP intuition: for a distributed data system model subject to **network partitions**, it is impossible to always simultaneously guarantee both:

- **C — Consistency:** in the familiar CAP formulation, this primarily corresponds to **linearizability of operations on a data object** under the contract, not "ACID consistency" in all senses.
- **A — Availability:** every valid client request sent to a **non-failing** node must receive a response under the model (without waiting forever), under the model's definitions.
- **P — Partition tolerance:** the system continues to satisfy its defined properties even when some messages between groups of nodes are lost/unable to be exchanged.

This is a **theoretical limit in a specific model**, not a "pick two of three" recipe for every situation, not an SLO scorecard, and not a claim that a strongly consistent system is always slow.

### 7.2. An example of splitting into two groups

Suppose two replicas A and B initially store \(x=0\), and then lose communication:

~~~text
Client 1 ──> A        X network partition X        B <── Client 2
               x=0                                  x=0

Client 1 requests: write x=1.
Client 2 requests: read x.
~~~

If A returns success for the write and B must immediately answer the read, B **does not know** A wrote 1. If the contract requires a **linearizable read after a completed write in real-time order**, B cannot safely return 0 as if it were the current state.

In that model, the system must choose which behavior to restrict:

- **Prioritize consistency/safety:** one side may **reject/wait** on operations it cannot prove safe.
- **Prioritize per-side availability:** allow both sides to respond, but a read may be **stale** or writes may create conflicts needing later resolution.

One cannot rely on an undeliverable message to give node B information it has not received.

### 7.3. "Partition tolerance" is not an option to disable partitions

A system running over a real network can **become partitioned** even if engineers do not "pick P." When a partition occurs, the system must define how to behave:

~~~text
Communication impossible between groups A and B.
       |
       +-- Halt/error on the side lacking authority.
       |
       +-- Keep serving on each side with potentially stale data.
       |
       +-- Serve only a subset of safe coordination-free operations.
~~~

"Choose CA, not P" is usually not a useful answer for a system facing real network partitions; systems may **assume a reliable network, or choose to stop serving on partition**, but the model and consequences must be stated explicitly.

### 7.4. CAP availability differs from a 99.99% SLO

Availability in CAP is a theoretical **liveness/response** condition; whereas an **availability SLO** has a measurement window, latency deadline, success definition, and request types. A CP system can achieve a very high request-based SLO in real infrastructure because partitions are rare, even though in the model it **rejects some requests when lacking quorum**.

An AP system can always return a response per the model yet **return stale data** or unresolved conflicts, failing the **correctness SLO** of a payment application.

### 7.5. Strong consistency is not a single label

Distinct concepts:

| Model | Core question |
| --- | --- |
| Linearizability | Can each operation appear to take effect at a single point between invocation and response, respecting real-time order of non-overlapping operations? |
| Serializability | Are transactions equivalent to some valid serial schedule? |
| Strict serializability | Transaction serializability plus the real-time ordering requirement as defined? |
| Read-your-writes | Does a client see its own writes within the promised scope? |
| Monotonic reads | Does a client avoid reading backwards to an older version than one it already observed? |
| Eventual consistency | If no new updates arrive and required messages are eventually exchanged, do replicas converge? |

**Linearizability differs from ACID consistency**, and serializability does not automatically respect **real-time order** in every system. A system can promise a property for **a single key**, without promising the same property for a **multi-key** transaction.

### 7.6. Linearizability and "point of occurrence"

Suppose:

~~~text
T0: Client A starts write(x=1).
T1: Server confirms write completed.
T2: Client B starts read(x), with T2 > T1.
T3: B receives the read result.
~~~

If the system guarantees a **linearizable register** and there are no other writes, B's read must see **1**. If the read starts **while the write is still overlapping** (before T1), multiple equivalent orderings may be valid; one must not assign absolute ordering solely from individual timestamps when operations overlap.

### 7.7. Eventual consistency and conflicts

If both sides accept updates during a partition:

~~~text
Initial value: 10.
Group A writes 11.
Group B writes 12.
After healing, which value should both converge to?
~~~

There is no "obviously 12" answer without a conflict resolution rule. One might choose last-write-wins, version vectors, domain merge, CRDTs, or manual reconciliation. Each preserves or discards different information.

Availability during a partition can turn into **conflict-resolution cost after healing**, rather than being "free."

### 7.8. Choosing C/A per operation

A service can:

- Allow **reading stale caches** to display a catalog.
- Reject **buying the last ticket** when ownership/quorum cannot be established.
- Allow writing events at the edge and syncing later, with IDs and merge rules.
- Preserve **monetary invariants** using coordinated transactions.

Good design typically identifies **which operations can safely degrade**, rather than stamping "CP" or "AP" onto the entire system.

### 7.9. PACELC as a mnemonic for trade-offs

A common formulation is **PACELC**: *if Partition, trade off Availability versus Consistency; Else, trade off Latency versus Consistency*. It reminds us that **even when the network is not partitioned**, coordinating to achieve certain consistency levels can increase **latency** compared to answering from a local replica.

PACELC is an **analytical framework**, not a theorem replacing all performance models; many optimizations exist such as batching, locality, caching, read leases, and pipelining. One must measure the **specific protocol**.

### 7.10. Do not use CAP to dismiss practical problems

CAP does not say:

- "It is impossible to build a DB with good consistency and high availability."
- "A system only ever has two of C/A/P at any moment."
- "Using quorum makes a system CP and every read exact."
- "Caches and strong transactions cannot coexist in the same application."
- "Every network operation must always wait for cluster-wide consensus."

Correct conclusion: **when information cannot be transmitted between groups able to receive requests, certain simultaneous strong guarantees on freshness and responsiveness are impossible**. From there, one must design **correct and explainable behavior** when faults occur.

## 8. Quorum: Coordinating via Intersecting Node Sets

### 8.1. What is a majority quorum?

With \(N\) voting replicas, a **majority quorum** contains more than half of the votes:

\[
q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

| Voting nodes \(N\) | Majority \(q\) | Node crashes tolerable if remaining nodes are sufficiently connected |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

The bound in the last column is the **crash fault tolerance by node count** assuming **remaining nodes can communicate and serve**, not proof of client reachability, latency, or durability. With \(N=4\), majority 3 still tolerates only **one fault**, just like \(N=3\); an even node count does not automatically increase crash tolerance.

### 8.2. Why do two majorities always intersect?

Given two sets \(Q_1,Q_2\) in a universe of \(N\) elements, if:

\[
|Q_1|+|Q_2|>N,
\]

then:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Reason: if the two sets were disjoint, the sum of their sizes **could not exceed N**. With majority \(q>\frac{N}{2}\), we have \(2q>N\), so **any two majorities must share at least one common node**.

### 8.3. What is quorum intersection used for?

Intersection is useful so that decisions in two different rounds/phases have **a common node carrying shared information**, allowing a protocol to protect log ordering, versions, or voting rights.

However, **mere intersection is not enough**. A protocol must also specify:

- What information the intersecting node must **hold and how durably**.
- What members are allowed to **vote for** in each term/epoch.
- On read, **which version** the client must select.
- When a write is considered committed, do the ACKs satisfy the required durability?
- Do membership changes and crash recovery preserve the quorum invariant?

Quorum is a **mathematical structure serving an algorithm**, not a complete algorithm by itself.

### 8.4. Read quorum R, write quorum W

In a simple replicated register model with \(N\) copies, designs may require:

\[
R+W>N
\]

so every read set of R nodes intersects every write set of W nodes **within the same stable membership**.

If **two write sets must also intersect**, one typically considers:

\[
2W>N.
\]

For example \(N=5\), \(R=3\), \(W=3\): \(R+W=6>5\), \(2W=6>5\). Yet **these inequalities alone do not prove linearizable reads/writes**.

### 8.5. Why does R+W>N not automatically yield strong consistency?

A read might receive versions:

~~~text
Replica A: v2
Replica B: v1
Replica C: v1
~~~

If reading 3 nodes and picking the **value held by the most nodes** (v1), it can return an older value even though write v2 had committed under its contract and was known only to a subset at read time. A correct protocol needs **version ordering, read-repair/write-back, locks, or commit conditions** depending on the model.

In systems using **sloppy quorums/hinted handoff** or placing replicas on dynamic sets, the sets returning ACKs may **not intersect as computed over N home replicas**, so one must examine the actual protocol rather than only the parameters \(R,W\).

### 8.6. Majority write and one failed replica

Suppose three voting nodes A, B, C want to write a log under leader-based majority:

~~~text
Leader A receives entry e.
A writes entry to local log.
A sends e to B and C.
B ACKs validly.
C is partitioned.
A+B = 2-of-3 → may reach quorum commit
according to the protocol's specific rules.
~~~

If A fails after commit, B can participate in choosing a new leader, and the election/log-freshness rules must protect **against losing e from the committed history**. This guarantee comes from the **consensus algorithm**, not merely counting majorities.

### 8.7. Quorum writes do not wait for every replica

One benefit of majority quorums: progress can continue when **some replicas are slow or down** without waiting for all of them. Yet commit latency still depends on:

- How fast the leader receives the request.
- Whether the local log is durable.
- How the **(q-1)-th fastest replica** among followers responds.
- Path bandwidth/RTT.
- CPU/serialization/disk flush.

If one follower is far away and one is nearby, the leader can take the nearby ACK to form a quorum in normal operation; however, once the nearby follower dies, latency can spike because it must wait for the distant region.

### 8.8. Majority and minority partitions

With 5 voters, partitioned into groups of 3 and 2:

~~~text
Group G1: A B C (3)   X   Group G2: D E (2)
~~~

Under majority-based consensus, G1 **can** form a quorum for election/commit (if sufficient leader/protocol state holds). G2 **lacks a majority**, so it must not independently commit a separate log under the same contract.

G2 can **reject writes, return errors/timeouts, or serve stale data if the API explicitly permits it**. Nodes being alive in G2 does not mean write requests reaching G2 must be accepted.

### 8.9. A "witness" node does not necessarily hold full data

A system may use a **voting witness/arbiter** to break voting ties. Yet if the witness does not store full data, having enough **election votes** does not automatically ensure the needed data has enough replicas for recovery.

Designs must distinguish **quorum for decision authority** from **quorum for data/durability**, per the system's protocol. A cluster may validly elect a leader yet be unable to serve reads/writes due to missing data copies.

### 8.10. Membership change is its own transaction

Replacing 3 voters \(A,B,C\) with \(B,C,D\) should not be done by "each node updating its member list whenever it feels like it." If one group uses the old membership and another uses the new membership uncoordinated, two **disjoint quorums under different configurations** can arise.

Algorithms like **joint consensus** or reconfiguration protocols handle membership changes safely according to their rules. This is a **hidden coordination cost** when autoscaling stateful nodes, unlike adding or removing stateless app instances behind a load balancer.

### 8.11. Counting live nodes does not replace checking quorum connectivity

Suppose 3 nodes A, B, C all have running processes, yet:

~~~text
A cannot reach B or C.
B cannot reach A or C.
C cannot reach A or B.
~~~

**Live node count = 3**, yet no group can exchange messages to reach majority under a protocol requiring connectivity. A dashboard merely counting "healthy processes: 3/3" **does not prove the write service is available**.

### 8.12. Practical quorums need time bounds

Even if a quorum eventually responds, a client has a 300 ms deadline. If RTT between replicas is 500 ms, the operation misses its **latency SLO**. Some algorithms have liveness **when the network is eventually timely**, but millisecond SLOs are a stricter requirement that must be measured and designed for explicitly.

Quorum is a tool to protect **safety under failures**; it does not eliminate **coordination time cost**.

## 9. Leader Election, Consensus, Term, and Fencing

### 9.1. Why elect a leader?

If every node independently accepts writes on the same key without a conflict protocol, two nodes can create **two conflicting data histories**. A common design routes writes through **a single leader of a replica group** at a time, then replicates the log and commits according to the protocol.

~~~mermaid
flowchart LR
    C1["Client 1"] --> L["Leader"]
    C2["Client 2"] --> L
    L --> F1["Follower B"]
    L --> F2["Follower C"]
    F1 --> L
    F2 --> L
~~~

A leader helps organize **proposal ordering** and distribute the log, yet a leader can crash or lose connectivity. The system needs **election and a mechanism to prevent an old leader from continuing to write without authority**.

### 9.2. What problem is consensus?

In general terms, **consensus** requires participants to reach a unified decision satisfying properties such as:

- **Agreement:** deciding parties do not choose two conflicting values.
- **Validity:** the decision belongs to the set of valid proposed values as defined by the protocol.
- **Termination/liveness:** appropriate participants eventually decide **under stated progress assumptions**.

A replicated state machine uses consensus so replicas **apply the same sequence of committed commands in matching order**, rather than choosing just one single value and stopping.

### 9.3. Raft at an intuitive level

A **Raft-style** consensus protocol organizes states such as leader, follower, and candidate; uses a **term** numbering elections, votes, log replication, election timeouts, and commit rules.

~~~mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: Election timeout
    Candidate --> Leader: Receives enough votes per rules
    Candidate --> Follower: Receives higher term / valid leader
    Leader --> Follower: Observes higher term
    Candidate --> Candidate: Fails to reach quorum, starts new round
~~~

This diagram is **illustrative** and omits Raft's full guard conditions. Raft is designed with critical rules regarding **log freshness, leader completeness, term, commit index, and persistent state**; without them, a naive "elect whoever gets the most votes" simulation **is no longer correct Raft**.

### 9.4. Term/epoch identifies stale authority

Suppose:

~~~text
Term 17: A is leader.
A is partitioned from B, C.
Term 18: B is elected leader by majority.
A still believes it is leader in term 17.
~~~

With a correct protocol, B/C use term information and log/vote rules to prevent A from **committing conflicting logs**. However, if A still holds permission to call an **external system outside the consensus group** (such as writing a file to shared storage), internal consensus alone **does not automatically stop** A from mutating external resources.

### 9.5. Split-brain

**Split-brain** describes a situation where multiple groups/instances simultaneously believe they hold control authority, leading to inconsistent results if **no arbitration mechanism exists**.

~~~text
A slows down and is suspected dead.
B is elected new leader.
A recovers and keeps writing to external storage.
~~~

Having two nodes **claim leadership** does not necessarily mean the consensus log lost safety: a correct consensus protocol can reject commits from the old node. Yet **external side effects** still require protection via corresponding ownership mechanisms.

### 9.6. Fencing tokens

One way to prevent an old leader from writing to external resources is to issue a **monotonically increasing token** on each leadership change. The storage/worker receiving commands must **reject tokens older than the highest token seen so far**:

~~~text
Leader A: fencing token = 41.
A pauses.
Leader B: fencing token = 42.
B sends WRITE(value=2, token=42) → storage accepts.
A wakes up, sends WRITE(value=1, token=41).
Storage sees 41 < 42 → rejects stale command.
~~~

Crucially: **tokens must be generated and checked within a consistent protocol**. Merely storing a `term` variable inside a process without a component **enforcing the token at the resource** is not real fencing.

### 9.7. Fencing tokens differ from timestamps

If A and B use different wall clocks, the old leader's timestamp **can be larger than** the new leader's timestamp. Thus "accept only the largest timestamp" can fail under clock skew.

A fencing token should come from a **monotonically increasing mechanism carrying ordering/authority** (such as a counter in a coordination service with an appropriate contract), rather than calling `time.time()` on each machine.

### 9.8. Leases

A **lease** grants time-bounded authority. For example, a coordinator grants A the right to process a job for 30 seconds under a clock/timeout contract. If A does not renew, authority can be reassigned to B.

However, A may:

1. Acquire the lease.
2. Experience a long GC pause or suspension.
3. Expire in the coordination service.
4. B acquires a new lease.
5. A wakes up and resumes the old operation.

To preserve safety, one must check **lease validity/fencing** at the moment of side effect and account for clock drift/pause bounds. Never treat "A once acquired the lease" as proof that its authority stays valid forever.

### 9.9. Why do elections need a quorum?

If an election only required a node to declare itself leader after a timeout:

~~~text
A cannot see B → A declares itself leader.
B cannot see A → B declares itself leader.
~~~

Both sides could simultaneously produce separate write histories. Quorum voting paired with persistent term/log rules helps **constrain which terms can commit**. Yet if quorum is lost, the system may have to **halt progress** on certain operations to preserve safety.

### 9.10. Failure detectors and false positives

Heartbeats are commonly used to suspect unresponsive nodes. Too short a timeout causes **false positives** during GC/disk/network slowdowns, triggering election churn and extra load; too long a timeout makes **failover slow**, increasing downtime.

Some systems use adaptive timeouts or latency statistics. Still, no finite timeout can perfectly distinguish a **dead node** from an **arbitrarily slow node** in an asynchronous model with no time bound.

### 9.11. FLP and progress limits

A famous theoretical result is **FLP impossibility**: in an **asynchronous message-passing** model, with a deterministic consensus algorithm and the possibility of **even one process crash** under the theorem's assumptions, it is impossible to guarantee **termination in every execution** while preserving the required conditions.

FLP must not be interpreted as "consensus cannot be built in practice." Practical protocols rely on **timeouts, randomized behavior, or eventual synchrony / partial synchrony assumptions** to make progress under sufficiently good operating conditions, while maintaining safety when timing assumptions fail.

### 9.12. Consensus differs from two-phase commit

| Topic | Consensus / replicated log | Two-phase commit (2PC) |
| --- | --- | --- |
| Primary question | Nodes agree on an order/decision for replicated state | Multiple resource managers jointly decide commit/abort of a transaction |
| When coordinator/leader fails | Can elect a new leader per protocol, if conditions hold | Prepared participants may block waiting for a decision |
| Durable log needed? | Yes in many crash-recovery protocols | Yes to recover the decision and prepared state |
| Solves all external side effects? | No | Only participants supporting prepare/commit |
| Can they be combined? | Yes; coordinator/metadata state can be replicated | Can coordinate with consensus at another layer |

Do not claim "consensus is always better than 2PC" or "2PC is consensus": they **solve related but distinct problems** and can appear together in distributed databases.

### 9.13. Are reads from a leader always linearizable?

Not automatically. An old partitioned leader can still serve reads from local state if it does not yet know it lost authority. A protocol wanting **linearizable reads** must verify appropriate leadership/commit conditions (such as read-index, quorum heartbeats, or a proven-safe lease) or go through a read mechanism of equivalent strength.

Therefore:

> "Reading from the node labeled leader" **is not enough** to prove you always see the latest value after failover.

### 9.14. Elections do not eliminate operational cost

A robust cluster still needs to:

- Track term/leader changes and their causes.
- Detect log lag, slow disks, and full disks.
- Manage membership/reconfiguration.
- Route requests to the new leader and drain stale connections.
- Fence writes from the old leader to external storage.
- Verify client retries and idempotency.

Safety of the consensus log and **availability of the whole application** are two distinct verification layers.

## 10. Coordination Cost: Message Count, RTT, and Critical Path

### 10.1. A local operation vs. a quorum operation

**Local read:** a node already holding appropriate data can read RAM/SSD and return the result per the API.

**Quorum write:** the receiving node may have to:

1. Forward the request to the leader if it is not the leader.
2. Serialize and append to the log.
3. Send the log entry to followers.
4. Wait for ACKs from a sufficient quorum per contract.
5. Commit/apply or confirm commit.
6. Return the response to the client.

For the same data, the second path has **more messages/round trips and waiting points**; in return, it can uphold an important invariant on ordering/durability.

### 10.2. A simple latency model

Let:

- \(T_{c\to l}\): request latency from client to leader.
- \(T_{\mathrm{log}}\): required internal log processing/writing time.
- \(T_{\mathrm{quorum}}\): time the leader waits for required replicas.
- \(T_{\mathrm{apply}}\): commit/apply time per API.
- \(T_{l\to c}\): response latency.

We have a conceptual model:

\[
T_{\mathrm{write}}
\approx T_{c\to l}+T_{\mathrm{log}}
+T_{\mathrm{quorum}}+T_{\mathrm{apply}}
+T_{l\to c}.
\]

Components **can overlap or be pipelined**, so this is a breakdown of the critical path, **not an exact formula for every protocol**. If the client is in a region far from the leader, the two client–leader legs alone can dominate latency.

### 10.3. One round trip does not equal "one packet"

A **round trip** consists of an outgoing message and a returning reply. One operation may emit **many packets** due to large payloads, retransmissions, or transport framing, while still comprising only a single synchronous phase awaited by the algorithm.

Conversely, a protocol may use **a single TCP connection** yet perform multiple logical round trips. Connection reuse reduces handshake overhead, not the wait for quorum/commit.

### 10.4. Wide-area network latency

Suppose the leader is in region A and a required follower is in region B with an 80 ms RTT. If a commit **must wait for a round-trip ACK** from B, that phase alone has a latency bound around the RTT under message-transmission assumptions before even counting queueing/disk/serialization; **no Python optimization** can make two distant machines respond instantaneously.

With `T_{\mathrm{quorum}}`, reaching quorum requires waiting for the **(q−1)-th slowest follower** in the participating set, not necessarily the slowest follower in the entire cluster. When a fast follower dies, a previously slower one can become the **node governing tail latency**.

### 10.5. A centralized coordinator reduces messages but creates a bottleneck

In a **star/leader broadcast** model:

~~~text
Follower 1 ← Leader → Follower 2
                 ↓
             Follower 3
~~~

The leader sends roughly \(N-1\) messages for one broadcast round to N nodes, in a model excluding ACKs and retries. However, the leader may have to handle **all requests, log replication, and routing**, creating a **CPU/bandwidth hot spot**.

In an **all-to-all** model where every node sends to every other node, the outbound message count for one full round is:

\[
M=N(N-1)=O(N^2).
\]

This is a **message-counting model**; not every consensus protocol uses all-to-all and not all messages are the same size. Many systems use dissemination trees, gossip, batching, or hierarchical dissemination to trade off **message count, critical path, and complexity**.

### 10.6. Fan-out and slow-node latency

If one request must call **ten services and wait for all of them**, one slow service can slow down the whole request. For random variables \(T_1,\ldots,T_{10}\):

\[
T_{\mathrm{fanout}}\gtrsim\max(T_1,\ldots,T_{10})
\]

before accounting for steps before/after the fan-out. If each service independently has probability \(p=0.99\) of **responding within the deadline**, the probability all 10 meet the deadline under the independence model is:

\[
p^{10}=0.99^{10}\approx0.9044.
\]

The **~90.44%** figure illustrates how fan-out multiplies tail effects, not a real-world forecast: latencies and errors can be **correlated**, and requests may have fallbacks/quorums instead of waiting for all.

### 10.7. Fast-k quorums have pros and cons

If 3 out of 5 ACKs are needed and there are no special replica-placement constraints, the leader can respond once the **first three valid votes** are confirmed. This reduces the impact of two slow nodes.

However, one must check:

- Do those ACKs come from replicas with the right **data durability contract**?
- Are those three nodes in the same failure domain?
- Does accepting fast ACKs only from nearby nodes yield poor RPO upon regional loss?
- Is there sufficient **membership/fencing** to guarantee the current term?

Quorum speed does not equal **failure-domain diversity** if placement is weak.

### 10.8. Batching and group commit

If every write flushes the log individually, overhead can be high. **Batching/group commit** can group multiple entries into one write/replication batch:

~~~text
Requests A, B, C, D arrive within a short window.
       ↓
Batch / append log
       ↓
One network flush / disk sync batch per protocol
       ↓
Return results to requests eligible for commit
~~~

Batching can raise throughput and lower amortized overhead, yet adds **batch wait time**, increases rollback/redo size, or alters tail latency. Never batch unboundedly or return ACKs before the batch is actually committed per contract.

### 10.9. Replication bandwidth cost

Suppose the leader must replicate each write payload of \(S\) bytes to \(r\) followers at rate \(w\) writes/s. Ignoring headers, compression, and compaction, minimum outbound replication bytes under a **simple full-copy broadcast model**:

\[
B_{\mathrm{out}}\approx w\cdot r\cdot S.
\]

For example, \(w=1000\) writes/s, \(r=2\), \(S=4096\) bytes:

\[
B_{\mathrm{out}}\approx1000\times2\times4096
=8\,192\,000\ \mathrm{bytes/s}.
\]

That is roughly **8.192 MB/s** in decimal units before overhead. However, log records, indexes, WAL, compression, and network ACKs can make **actual traffic substantially different**.

### 10.10. Storage and recovery cost

A replication factor \(f\) for full copies can make raw storage demand around \(f\) times the original data before metadata/logs/indexes/backups in a simple model. Adding replicas also requires:

- **Catch-up** of data when a new node joins the cluster.
- Snapshot transfer and log replay.
- Checksum/corruption verification.
- Shard rebalancing.
- Managing compaction, checkpoints, and disk pressure.

A new replica **does not immediately become a safe replica counted toward quorum** before it is synchronized/configured per protocol.

### 10.11. Coordination and hotspots

A single counter that every request must increment in strict order can become a **single-key hot spot** even across 100 nodes. Replication improves read resilience and state durability, but does not remove the **requirement to serialize updates to the same invariant**.

**Sharded counters/CRDT counters** can be used when the business allows merging and stale reads; do not use them unconditionally for rules like "never sell more seats than capacity."

### 10.12. Reducing coordination by reframing the problem

Some data may not need global ordering:

- Metrics can be aggregated per node and merged over windows.
- Logs can be appended with IDs and processed asynchronously.
- Catalog caches can be read stale within bounds.
- Analytics can use snapshots/versions.

Some data needs a global invariant:

- An inventory unit cannot be sold twice.
- A payment ID cannot be charged multiple times.
- A leader must not write to storage after losing authority.

**The biggest coordination optimization is sometimes narrowing the scope of invariants requiring coordination**, rather than making consensus wait shorter with a timeout flag.

### 10.13. Cross-region traffic is a financial and operational cost

Cross-region replication costs not only RTT and bandwidth, but also **egress fees, infrastructure, encryption, compliance, operations, and backups**. A system choosing "every write must reach quorum across three regions" must justify that requirement against **latency/availability/cost** instead of applying it uniformly everywhere.

### 10.14. Measure the critical path, not just CPU

If a write takes 300 ms:

~~~text
20 ms app processing
15 ms local WAL append
210 ms waiting quorum
30 ms apply/commit work
25 ms client/network overhead
~~~

This is a **hypothetical breakdown**, not measurements from a real DB. If the bottleneck is `waiting quorum`, speeding up JSON parsing from 20 ms to 10 ms **saves at most ~10 ms** without removing the 210 ms network leg. Phase-by-phase tracing weighed against correctness requirements is needed.

## 11. Designing Fault Tolerance at the Service Layer

### 11.1. Timeouts must sit inside an overall deadline

A request crossing multiple services:

~~~text
Client → Gateway → Order service → Inventory service → Database
~~~

Suppose the client gives only 1 second, yet each service sets its own 5-second timeout. If Inventory hangs, Gateway and Order service may keep working **after the client has already given up**, tying up threads/connections and generating wasted load.

One should distinguish:

- **Connect timeout:** waiting to establish a connection.
- **Read/write timeout:** waiting for I/O progress.
- **Per-attempt timeout:** bounding a single attempt.
- **Overall deadline:** the final point at which the entire operation still matters.

A downstream service should receive the **remaining time budget**, rather than granting itself unlimited extra time. Use a **monotonic** clock to measure durations.

### 11.2. Timeout does not mean cancellation succeeded

When the client's deadline expires:

~~~text
Client: timeout → stops waiting.
Server: may still be processing, writing to DB, and committing.
~~~

A request can be canceled at the protocol/app layer yet have already crossed the **point of no return**. Therefore operations with side effects need a **request ID, idempotency, and a way to query status**, not merely larger timeouts.

### 11.3. Retry only the right failure types

Retries can help when:

- A node is temporarily unavailable.
- A route just failed over.
- The network experienced brief packet loss/delay.
- A transaction aborted due to conflict and the contract permits retrying.

However, retries **do not fix** invalid input schemas, insufficient balance, missing permissions, violated business invariants, or an overloaded service if every request retries immediately. Classify **transient vs. permanent vs. unknown outcome**, maintaining both a time budget and an attempt limit.

### 11.4. Retry amplification

Suppose three layers A→B→C each allow **up to 3 attempts** to the next layer down. One client request can trigger multiple attempts reaching C under a simple worst case:

\[
3\times3=9
\]

across two retry hops; if an upper caller layer also retries 3 times:

\[
3^3=27.
\]

Attempt counts grow **as the product of retries across layers**. When C is overloaded, a retry storm can make it **even harder to recover**. Assign a **clear retry owner at one or few layers**, cap attempts, and avoid unconditional independent retries at every layer.

### 11.5. Exponential backoff with jitter

One idea:

\[
d_k=\min(d_{\max},d_0 2^k),
\]

where \(d_0\) is base delay, \(k\) is retry attempt, and \(d_{\max}\) is the cap. Add **jitter** so clients do not wake up together:

\[
\mathrm{wait}_k\sim U(0,d_k).
\]

For example, \(d_0=100\) ms, \(d_{\max}=1.6\) s: delay caps are 100, 200, 400, 800, 1600 ms. This is an **illustrative backoff formula**, not parameters suitable for every service. Always respect the **overall deadline** and honor `Retry-After` or server hints if provided by the protocol.

### 11.6. Circuit breaker

A **circuit breaker** can temporarily stop calling a failing dependency to avoid consuming more resources:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors exceed threshold in window
    OPEN --> HALF_OPEN: Wait timer expires
    HALF_OPEN --> CLOSED: Probes succeed per policy
    HALF_OPEN --> OPEN: Probe fails
~~~

State names:

- **CLOSED:** allows requests through.
- **OPEN:** rejects/falls back fast, avoiding pushing load onto the dependency.
- **HALF_OPEN:** lets a controlled number of probes through to assess recovery.

Circuit breakers improve **fault containment** under suitable conditions; they can **reduce apparent availability** for requests that might have succeeded if thresholds/probes are misconfigured. Measure and tune them rather than treating them as self-healing magic.

### 11.7. Bulkhead isolation

If every request shares a single 100-thread pool and one slow dependency occupies all 100, endpoints **not even depending on it** may run out of workers.

**Bulkheads** partition resources:

~~~text
API process:
  Pool payment: 20 slots
  Pool catalog: 40 slots
  Pool reporting: 10 slots
~~~

When one group saturates, the others **keep their budget**. Trade-off: fixed small pools can leave one service out of slots while overall resources sit idle; weighted limits or dynamic quotas can be used as needed.

### 11.8. Backpressure

If a producer emits 20,000 messages/s while a consumer handles only 5,000 messages/s, the queue grows on average by:

\[
\Delta q=20\,000-5\,000=15\,000
\quad\text{messages/s}.
\]

After 60 seconds under a constant-rate model:

\[
\Delta Q=15\,000\times60=900\,000\text{ messages}.
\]

If each message has a 1 KB payload, payloads alone are around **900 MB** in decimal KB, excluding object/log/index overhead. Adding producer replicas can even make the queue **grow faster**.

You need **bounded queues, admission control, rate limiting, backpressure propagation, or durable buffering** with quotas. Do not let processes crash with OOM and treat autoscaling as the fix.

### 11.9. Load shedding

When a system cannot serve all requests within SLO, it can **reject some requests early** with appropriate errors/retry hints rather than letting every request wait too long and time out.

Examples:

- Prioritize payment confirmation over analytics queries.
- Return `429` or `503` with proper protocol semantics when load exceeds capacity.
- Disable non-essential recommendations.
- Serve stale caches within **permitted bounds**.

Load shedding does not mean **silently dropping an already-confirmed transaction**. Rules must clearly define which operations are rejected prior to commit.

### 11.10. Conditional fallback

If the product recommendation service fails, the application can display a default list. Yet if the payment system cannot verify a balance, it must not "fall back" to **accepting the transaction despite invariants**.

A sound fallback must define:

- How old can stale data be?
- Is the operation sensitive/monetary?
- Can a degraded result be returned clearly labeled?
- Is there a reconciliation mechanism once the service recovers?

### 11.11. Hedged requests

One technique to reduce tail latency is **sending a second request** to another replica if the first is slower than a threshold, taking the valid response per contract and canceling/ignoring the other.

It can help for **read-only/idempotent operations** across replicas with matching consistency, but:

- It increases traffic and can worsen overload.
- Total hedge volume must be capped.
- Do not blindly use it for **payments/writes with side effects**.
- Do not pick the "fastest" response if the fast replica returns **stale data violating consistency requirements**.

### 11.12. Health checks and readiness

A **liveness check** asks whether the process is healthy enough to keep running or needs a restart. A **readiness check** asks whether the instance should **receive new traffic**. These are two different questions:

~~~text
Node is alive yet lost DB/quorum:
  liveness: may be TRUE
  readiness for writes: FALSE
~~~

Restarting a process may not help if the cause is a **cluster-wide network partition**, and may even increase election churn. Health checks should match **capabilities per request type**; readiness for reads and writes can be separated where supported.

### 11.13. Degraded mode must have clear bounds

A service using a cache when the DB is down can:

- Allow catalog reads labeled "updated 2 minutes ago."
- Reject price/inventory edits.
- Accept an offline queued operation with a **durable ID and pending status**, if the protocol allows.

Do not reuse `success` for both "durably written" and "will try to write later": **success conditions must be distinct**.

### 11.14. Graceful shutdown and rolling restarts

When replacing a node:

1. Switch **readiness** to stop accepting new work.
2. Wait/drain in-flight requests within a deadline.
3. If it is a consensus member, transfer role/leadership or perform a **membership change** per protocol.
4. Close connections and flush/checkpoint per contract.
5. Wait for the replacement node to catch up on data before treating it as an eligible voting replica.

A rolling restart that accidentally **brings down too many voters at once** can lose quorum; safe rollouts require **max-unavailable constraints and replacement ordering**.

### 11.15. Stateless autoscaling differs from stateful autoscaling

Adding 10 stateless app instances can increase request capacity if the DB still has headroom. Yet adding 10 replicas to a consensus group can:

- Increase message/replication fan-out.
- Complicate reconfiguration.
- Require snapshot catch-up and bandwidth.
- Fail to increase write throughput on a hot key.

One usually distinguishes **replication group size** (ensuring safety/liveness) from **shard/partition count or stateless workers** (scaling capacity). Scaling one does not automatically solve the other's bottleneck.

## 12. Failover, Recovery, RPO/RTO, and Durable State

### 12.1. Failover and recovery are not synonymous

**Failover:** shifting traffic or control authority from a failed component to another component.

**Recovery:** restoring state/data/serving capability from logs, replicas, snapshots, or backups after an incident.

A system can fail over very quickly yet **lose the last few updates** if the replica was lagging; or keep data safe yet require many minutes of recovery before serving again.

### 12.2. Recovery time has multiple components

Model:

\[
T_{\mathrm{restore}}
\approx T_{\mathrm{detect}}
+T_{\mathrm{elect}}
+T_{\mathrm{recover\ data}}
+T_{\mathrm{reroute}}
+T_{\mathrm{warmup}}.
\]

Steps can overlap, so this is an analytical breakdown rather than an exact equality in every system. For example:

~~~text
Fault detection: 2 s
Election/fencing: 3 s
Log recovery: 5 s
Client reroute: 2 s
Warm caches: 8 s
~~~

Some requests can be served before cache warmup finishes, though P99 latency may be worse. Thus **"node is Ready"** and **"full SLO restored"** may occur at different times.

### 12.3. RPO

**Recovery Point Objective (RPO)** is the target for the **maximum data loss point** when recovering from an incident within a defined scope.

For example, a 5-minute RPO means the organization can tolerate restoring to a point at most 5 minutes old under the stated fault model. RPO 0 for a given fault type requires ensuring **acknowledged commits survive on an allowed recovery path**; saying "sync replication" is not enough if all copies can fail together.

### 12.4. RTO

**Recovery Time Objective (RTO)** is the target time to **restore service availability** after an incident. A system with RPO 0 can still have a long RTO if it must rebuild terabytes of data or wait for storage repair.

Conversely, a few-second failover can have a low RTO yet poor RPO if the promoted replica **had not received the latest commits**.

### 12.5. Asynchronous failover and lost commits

~~~text
T0: Primary A commits order 123, returns success.
T1: Replica B has not yet received entry 123.
T2: A fails unrecoverably.
T3: B is promoted.
T4: Client queries order 123 on B → does not exist.
~~~

This is a **possible scenario** under async replication + a failover policy allowing promotion of lagging replicas. Avoiding it under a concrete fault model requires appropriate **commit/quorum protocols, promotion policies, synchronous replication, or reconciliation mechanisms**.

### 12.6. Backups differ from replicas

Replication copies state for serving/failover. Backups retain **recovery points** to handle faults such as:

- Accidental deletion.
- Faulty schema migrations that already committed.
- Ransomware/logic corruption propagating to replicas.
- Loss of all replicas in the same failure domain.

Backups must have **verified restore procedures**, proper access controls, encryption, and storage in an appropriate failure domain. An online replica receiving a drop-table command **is not a historical pre-drop backup**.

### 12.7. Log recovery and durability

For a replicated log, a restarting node may have to:

1. Read **persistent term, vote, and log** per protocol.
2. Verify the committed portion of the log.
3. Catch up missing entries.
4. Apply them in the right order to the state machine.
5. Serve reads/writes only once API safety conditions are met.

Do not immediately serve stale data just because the TCP port opened. **Process alive** does not mean **replica is fresh and safe**.

### 12.8. Rebuilding a replica imposes load

A new node needing a 100 GB snapshot over an effective 100 MB/s link faces an ideal lower bound of:

\[
T\ge\frac{100\,000\ \mathrm{MB}}
{100\ \mathrm{MB/s}}=1000\ \mathrm{s}
\]

or roughly **16 minutes 40 seconds**, excluding snapshot creation, checksums, retries, log replay, and production load. If multiple nodes rebuild at once, data transfers can **saturate shared network/storage**, impacting surviving nodes.

Mitigations include throttling, staged recovery, incremental snapshots, and prioritizing **serving capacity preservation**; overly aggressive recovery can widen the incident.

### 12.9. Failback also carries risks

When the old primary A recovers, leadership cannot be returned to A automatically just because it was the original primary. A may lack newer committed entries, hold an old term, or have diverged data. It must **rejoin/catch up and go through membership/election protocols** before taking an appropriate role.

Switching leaders repeatedly just to "move back to the main machine" can increase downtime and log churn.

### 12.10. Limits of a single-region cluster

Three replicas in one region can survive certain host/AZ failures, yet during a **region-wide outage**, both data plane and control plane may stop working. If cross-region disaster recovery is required, you must design:

- Multi-region data placement.
- Failover routing/DNS/global traffic management.
- Guarantees on which committed data survives regional loss.
- Authentication, secrets, certificates, and dependency services in the backup region.
- Periodic restore/failback drills.

No backup region helps if all **credentials/configuration** reside solely in the lost region.

### 12.11. Recovery requires drills

A runbook should answer:

1. Identify the symptom and which fault domain?
2. What evidence authorizes safely **promoting a replica**?
3. Must the **old leader be fenced** at external storage/APIs?
4. What is the estimated RPO and which client requests have unknown outcomes?
5. How is routing switched, and is there a rollback/failback path?
6. How are **data invariants, replication lag, and latency SLOs** verified post-recovery?

A system that "has replicas" yet has never tested failover/restore may miss its RTO in a real outage.

## 13. Correctness Across Nodes: Retries, Idempotency, and Uncertain Commits

### 13.1. A request may have succeeded even when the client sees an error

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as App node A
    participant D as Quorum database
    C->>A: create_order(id=O-123)
    A->>D: Write order O-123 and COMMIT
    D-->>A: COMMIT succeeded
    Note over A,C: Connection broken before response
    C--xA: Timeout / reset
~~~

The client receives no response, yet the order **has committed**. If the client generates a new ID and retries, the system may create **two orders**. Hence **a timeout is an unknown-outcome state on the client side**, not proof of abort by itself.

### 13.2. Client-visible outcome vs. durable outcome

Three states must be distinguished:

- **Completed:** sufficient evidence that the business operation committed.
- **Rejected/aborted:** evidence that the operation was rejected per contract.
- **Unknown/pending:** not yet provably completed or rejected.

When the outcome is unknown, the API should allow **querying status via a stable ID** or retrying with the same ID through a proper idempotent mechanism. Never casually return "failed, try again with a new ID."

### 13.3. Idempotency keys

Suppose every transfer request carries a `transfer_id` unique within the user/tenant scope. The database stores within the **same transaction**:

~~~text
transfer_id = TX-001
source = A, target = B, amount = 300000
state = COMPLETED
result = ...
~~~

When receiving `TX-001` again:

1. Verify the **ID belongs to the right identity/tenant**.
2. Compare **business parameters** against the previous request.
3. If identical, return the stored durable result without executing the transfer again.
4. If ID matches but payload differs, report a **conflict**.
5. If still processing, return/poll status per protocol; do not run twice in parallel.

Some requests may be naturally idempotent, but side effects like **charging payments, sending emails, incrementing counters** usually require explicit deduplication design.

### 13.4. A unique key is a coordination point

The pattern of `SELECT` to check if an ID exists followed by `INSERT` has a race condition:

~~~text
Client A: SELECT id=TX-001 → not found.
Client B: SELECT id=TX-001 → not found.
A: INSERT TX-001.
B: INSERT TX-001.
~~~

A `SELECT` alone does not stop two clients from inserting the same record. A **unique constraint/transaction serialization** on the ID protects the invariant. Yet status must be persisted **together with the business effect** in one transaction so a crash cannot leave "ID recorded but money not transferred."

### 13.5. At-least-once, at-most-once, and exactly-once

| Concept | Intuition | Risks / additional requirements |
| --- | --- | --- |
| At-most-once | Each request/event processed at most once within protocol scope | May be **lost** without retries |
| At-least-once | Retry until sufficient evidence under progress conditions | May cause **duplicate processing**, requires idempotency |
| Exactly-once | Each defined effect occurs once within the defined scope | Requires suitable protocols and state; not free from TCP |

These labels only have meaning when tied to an **observable target**: message delivery, log append, database update, or payment side effect. A broker promising "exactly-once processing" within its own boundary does not automatically ensure **an external HTTP API is called only once**.

### 13.6. Transactional outbox

Problem:

~~~text
DB COMMIT order.
Process crashes before publishing event.
~~~

If the DB and broker are two systems without a global transaction, publishing after commit can lose events; publishing before commit can emit events for nonexistent orders.

A **transactional outbox** writes **order + outbox record** in the same local transaction. A separate worker reads the outbox, publishes the event, and marks it per protocol.

~~~mermaid
sequenceDiagram
    participant A as App
    participant D as DB
    participant O as Outbox dispatcher
    participant B as Broker
    A->>D: BEGIN; INSERT order + outbox; COMMIT
    D-->>A: Commit ACK
    O->>D: Read pending outbox
    O->>B: Publish(event_id)
    B-->>O: ACK
    O->>D: Mark published
~~~

If the dispatcher crashes **after broker ACK but before marking published**, the event can be **re-published**. Therefore consumers need **idempotent processing** by event ID; do not treat the outbox as automatic end-to-end exactly-once proof.

### 13.7. Acknowledge messages after durable writes

With an at-least-once delivery broker:

~~~text
Consumer receives event E.
BEGIN DB TRANSACTION.
Claim event_id=E via unique key.
If not yet processed → update business state.
COMMIT.
ACK broker per contract.
~~~

If the process dies after COMMIT but before ACK, the broker may redeliver E, and the consumer recognizes **the ID was already processed**. If ACKing **before COMMIT**, crashing after ACK can **lose the business effect** because the message is not redelivered.

This is a model diagram; each broker has specific rules for leases, visibility, replay, and acknowledgments. Verify the contract.

### 13.8. Distributed transactions and 2PC

When two databases must commit together, **two-phase commit (2PC)** may be considered if both are resource managers supporting **prepare/commit prepared** and the system has an appropriate coordinator/recovery mechanism.

~~~text
Prepare on DB X and DB Y
  → all vote YES?
  → write durable COMMIT decision
  → notify participants to commit
~~~

However, when the coordinator loses contact after prepare, participants may have to **wait for the decision** while holding locks. This is the **blocking/in-doubt state**, the availability cost of this type of atomic commit protocol.

Do not equate 2PC with consensus: consensus agrees on decisions/logs within a fault model, whereas 2PC is an **atomic commit protocol across resource managers**. Both can coexist in a distributed DB.

### 13.9. Sagas across services lacking global transactions

A travel booking workflow:

~~~text
Reserve hotel → Reserve flight → Charge payment
                  |
                  +-- Failure → Cancel hotel reservation
~~~

Each step can be a **committed local transaction**. The cancellation step is a **compensation**, not an atomic rollback of the whole system. It can fail, lag, be retried, or fail to erase every historical effect.

Sagas require **durable workflow state, idempotency, timeouts, leases, and reconciliation**. A "reservation hold" needs a TTL in case the client dies before canceling.

### 13.10. Business safety may require rejecting operations

Suppose only one seat remains in inventory:

~~~text
Region A receives command to buy seat S.
Region B receives command to buy seat S.
Network between A and B partitions.
~~~

If both regions confirm the purchase **without shared ownership/quorum or partitioned quotas**, **double booking** risks occurring. A safety-preserving design can:

- Allow only one **home region/leader/quorum** to confirm the last seat.
- Reject or return pending in regions lacking authority.
- Pre-allocate **inventory quotas/escrow tokens** invariant to total capacity, coordinating only when quotas deplete.

Escrow/partitioned quota models can reduce coordination for operations within allocated quotas, but require quota-transfer and recovery protocols that never mint extra quota.

### 13.11. Reconciliation

Not all distributed state can be kept immediately consistent like a single DB transaction. Asynchronous systems need **reconciliation**:

1. Compare durable IDs/versions across systems.
2. Detect missing/duplicate events or jobs in conflicting states.
3. Repair via replay, retry, compensation, or manual review per policy.
4. Keep an audit trail and prevent repair jobs from re-running into duplicate side effects.

Reconciliation is a **post-fault correctness mechanism**, not proof a design lacks rigor. Still, one cannot simply say "we'll reconcile later" if an invariant requires **never** being violated even during a partition.

### 13.12. Data locality and transaction scope

One way to reduce coordination cost is placing data **frequently updated atomically** within the same shard or aggregate boundary:

~~~text
Order + OrderItems + Outbox event in the same local DB transaction.
~~~

If an invariant spans 20 shards across 5 regions, transactions may require more participants, round trips, and locks. Choosing sound **aggregate boundaries** reduces coordination breadth while preserving invariants, at the trade-off of potential **hot shards** or less flexibility as data grows.

### 13.13. A commitment boundary table

| Observable event | Can conclude | Cannot automatically conclude |
| --- | --- | --- |
| TCP `sendall` succeeds | Client passed bytes to transport per API | DB has committed |
| Quorum protocol reports commit | Specific protocol commit condition met | Email was sent |
| Client receives HTTP 200 | Server returned a success response per contract | All replicas/caches are fresh |
| Broker ACKs publish | Broker acknowledged per delivery contract | Consumer committed business logic |
| Consumer DB commit | Consumer wrote result per DB contract | Upstream surely received ACK |
| Saga compensation returns success | A compensating action completed per API | All historical effects were erased |
| Replica is promoted | Node assumed role per protocol | Guaranteed RPO 0 under every fault model |

### 13.14. Conclusion on retries

When the network fails, "retrying" can **increase availability** if the operation is safe and load permits. Yet operations with side effects require stable request identity, durable results, and a **clear definition of unknown outcome**. Raising retry counts without deduplication may simply make the system **fail faster into incorrectness**.

## 14. Practical Design Scenarios and Trade-Off Choices

### 14.1. Case A — Website with three app servers but one DB

**Context:** three app instances run on three different hosts, a load balancer distributes requests, yet all operations call one primary database with no failover.

**Incident:** app host A dies. Load balancer drops A, B/C keep serving: **availability can remain good** for the app tier.

**Another incident:** primary DB stops responding. B/C are alive yet DB-backed operations fail; three app replicas **cannot mask** a storage single point of failure.

**Lesson:** evaluate the **end-to-end dependency path**. An availability diagram must include **DNS, load balancer, secret manager, DB, broker, and network**, not just app pod counts.

### 14.2. Case B — Three DB replicas, one node dies

**Context:** consensus group A/B/C uses 2-of-3 majority for commits. A is leader, B/C are followers; logs and persistent state obey the protocol.

**Incident:** C dies while A/B can still communicate. A new entry **can** achieve A+B majority if all other conditions hold; the system retains write capability.

**If A also dies:** only B remains, **lacking majority**. B must not unilaterally commit new entries under the same protocol, even if local data looks fine. Restoring writes requires recovering voters, changing membership **via a valid protocol**, or following a planned disaster recovery procedure.

**Lesson:** tolerating **one** crash in 3 voters does not mean tolerating **two** crashes.

### 14.3. Case C — 2–1 partition and reads from the minority side

**Context:** A/B can reach each other, C is isolated. A client sits near C.

**Operation:** the client wants the latest value of an order recently updated on A/B.

**Possibilities:** C can return its stale local copy quickly; however, if the API demands a **linearizable read**, C must verify conditions with the leader/quorum or **reject/timeout**. It must not silently serve a stale value labeled "latest."

**Lesson:** proper degradation depends on the **operation's contract**, not on whether process C is still alive.

### 14.4. Case D — Network merely slow, election churn

**Context:** during peak load, several nodes experience 3-second GC pauses; election timeout is configured to 500 ms.

**Consequence:** followers suspect the leader died, triggering repeated elections even though the leader is still running. Each election interrupts the write path, increases retried requests, triggers more GC/CPU, and can create a **feedback loop**.

**Remediation:** measure heartbeat/GC/disk latency; set appropriate timeouts, distinguish load spikes from crashes, consider adaptive detectors and cap retries; do not simply "restart every slow node."

### 14.5. Case E — Old leader keeps writing to shared storage

**Context:** coordinator grants a lease to worker A; A stalls for 40 seconds. The lease is reassigned to B, yet A wakes up still holding credentials to write shared storage.

**Risk:** B writes new state, A keeps writing old values, causing **stale writes** even though the coordination service successfully elected B.

**Remediation:** the resource actually accepting writes must verify a **monotonic fencing token** or equivalent authority mechanism; revoking credentials/leases must ensure the old owner cannot produce unauthorized side effects.

### 14.6. Case F — Multi-region catalog and payments

**Context:** a company operates a global product catalog and payment system.

**Catalog:** tolerates up to 2 minutes of cache staleness. Can use replicas close to users and background replication with timestamp/age labels; during faults it can serve valid cached data.

**Payments:** clients must never be double-charged; transactions need durable request IDs and status reconciliation with the payment provider. If a region cannot verify authority/quorum, **returning pending/unavailable** may be better than returning fake success.

**Lesson:** one application can use **two different consistency/availability strategies** while staying business-consistent.

### 14.7. Case G — Two regions both accept writes for a single seat

**Context:** A and B receive `buy(seat=S1)` nearly simultaneously; WAN connectivity drops.

**If both commit independently** and merely rely on last-write-wins, one buyer loses their seat after receiving success. That can violate **never oversell a seat** and customer contracts.

Options:

- One owner/home shard per seat, outside of which writes cannot be confirmed.
- Quorum/consensus among eligible voters.
- Pre-splitting **distinct inventory partitions**, if each seat belongs to one protected owner.
- Returning "reservation pending" instead of "purchase completed" during a partition.

**Lesson:** define invariants **before** picking a replication mode.

### 14.8. Case H — New replica causes a network storm

**Context:** a replica storing 3 TB of data is lost; the system immediately spins up three replacement nodes, all downloading snapshots from the leader.

**Risk:** leader bandwidth/disk I/O saturates, client read/write latency spikes. If health checks treat the slow leader as failed, recovery itself triggers an election.

**Handling:** limit concurrent recoveries, diversify snapshot sources, rate-limit transfers, prioritize serving capacity, monitor lag, and add voting members **only after catch-up** per protocol.

### 14.9. Case I — Rolling deploy loses quorum

**Context:** a 5-voter cluster requires a majority of 3. Automated deployment stops 3 pods at once.

**Consequence:** 2/5 remain, unable to commit under the majority protocol. A routine software rollout turns into an **availability incident**.

**Remediation:** cap unavailable voters, drain/transfer leadership, let each new node catch up its log and achieve readiness before replacing the next; understand membership reconfiguration before changing voter counts.

### 14.10. Case J — Broker goes down while database stays healthy

**Context:** an API must save an order and then publish an event. The broker is down for 20 minutes.

**If publishing sits on the critical path and waits indefinitely**, user requests time out even though the DB works.

**If using an outbox:** the API can commit the order and outbox, returning a **success status defined as "recorded"**, while the event awaits publication. Yet the outbox backlog grows, needing quotas, retries, and downstream SLOs; **never claim email/fulfillment has already completed**.

**Lesson:** moving a dependency off the critical path can improve availability/latency yet shifts part of the work to **eventual completion**, requiring accurate status semantics.

### 14.11. Case K — Asynchronous failover loses a confirmed write

**Context:** primary A returns `success` after a local commit; replica B lags by 5 seconds; A permanently loses storage within that window; B is promoted.

**Possible consequence:** B lacks the final write that the client was told succeeded. This is an **RPO/failover policy** question, not just swapping proxy routes.

**Handling:** define true RPO, apply synchronous replication/quorums for sensitive operations, enforce durable acknowledgments, use policies forbidding promotion of overly stale replicas if violating commitments, and recover data from other sources if available.

### 14.12. Case L — DNS switches endpoints while clients hold old connections

**Context:** after failover, DNS/service discovery points to the new node; some clients keep **connection pools** to the old node or cache DNS too long.

**Symptom:** some users get served while others keep timing out.

**Remediation:** configure client reconnect policies, connection lifetimes, and discovery refresh intervals; have proxies/gateways drain connections; do not treat a DNS update as **a mechanism that severs all existing TCP connections**.

### 14.13. Case M — Cache staleness exceeds budget

**Context:** price cache has a 1-minute TTL; the backend loses quorum for 10 minutes. The application allows stale-while-revalidate without capping data age.

**Risk:** customers see prices from 10 minutes ago and check out based on invalid prices.

**Choice:** enforce a **maximum staleness budget**; catalog browsing may continue showing reference prices, yet checkout must verify price/inventory invariants at an authoritative source before confirming. When verification is impossible, display **pending/unavailable**.

### 14.14. Case N — Shared control-plane incident

**Context:** multiple data-plane replicas are healthy, yet a shared control plane / DNS / secret provider loses connectivity.

**Consequence:** opening new connections, issuing certificates, or shifting routes can fail even while replicas have spare RAM/CPU. Existing connections may keep working for a while, creating **intermittent symptoms**.

**Lesson:** evaluate the resilience of the **control plane and data plane separately**, including the ability to sustain established operations when the control plane fails.

### 14.15. Case O — Designing availability around the business journey

**Context:** a purchase flow requires login, inventory, payment, and email confirmation.

**Analysis:**

- If login is down, users with existing sessions may still buy per contract, while new sessions may fail.
- If inventory is down, shopping carts may stay usable, yet **sales cannot be confirmed**.
- If payment outcome is unknown, return **processing/unknown** with a request ID.
- If email is down, the order can still commit; the system sends notifications later via outbox.

**Lesson:** SLIs/SLOs should measure **each step and user journey**, not just microservice health; one auxiliary service failing need not drag down the entire workflow if success boundaries are well defined.

### 14.16. Summary of architectural choices per case

| Problem | Must protect | Can trade off |
| --- | --- | --- |
| View-count analytics | Approximate count convergence per period | Instant freshness, strict ordering |
| Product catalog | Bounded staleness | Serving labeled stale cache |
| Last-seat inventory | No double-booking, non-negative | Rejecting writes when lacking authority/quorum |
| Payment | No double-charging, durable outcome | Higher latency, pending status when lacking evidence |
| Search indexing | Eventual updates, durable retries | Published index lag |
| Critical audit log | Zero loss of acknowledged records per fault model | Waiting for quorum or durable storage |
| Live chat | Ordering/acks per conversation contract | Allowing offline queuing in some modes |
| Video streaming | Perceived quality and continuity | Dropping stale frames, lowering bitrate |

The chosen technique **depends on the request type**, not just node counts or technology preference. "Every operation must be strongest" may miss latency/availability targets, whereas "everything eventually consistent" can break unrecoverable invariants.

## 15. Hands-On Python Simulation: Computing Quorums and Fencing

### 15.1. Why simulate before writing a cluster?

To study majority conditions and probabilities, you do not need to spawn multiple TCP processes or implement Raft from scratch. You can **model with mathematics and pure data structures**, checking simple properties without mistaking them for a real distributed database.

The examples below illustrate only:

- Majority calculations.
- Intersecting quorum conditions.
- Probability of at least k live nodes **in an independence model**.
- A fencing token in **a single-threaded object**.
- An idempotency key in a **sequential model**.

They **do not run a network, do not implement consensus, do not provide durable transactions, and do not verify correctness under concurrent processes**. Learners may copy them to a separate scratch file in their own environment if desired, though authoring this lesson neither creates nor executes such a file.

### 15.2. Computing majority and tolerated crashes

~~~python
def majority(voters: int) -> int:
    if type(voters) is not int or voters <= 0:
        raise ValueError("voters must be a positive integer")
    return voters // 2 + 1


def tolerated_crashes(voters: int) -> int:
    return voters - majority(voters)


assert majority(1) == 1
assert majority(2) == 2
assert majority(3) == 2
assert majority(4) == 3
assert majority(5) == 3
assert tolerated_crashes(3) == 1
assert tolerated_crashes(5) == 2
~~~

`tolerated_crashes(N)` returns only the **threshold by remaining voter count** in the majority model. It does not verify that:

- Remaining nodes **have network connectivity to each other**.
- Logs are persisted **durably** per contract.
- Clients can connect to the **right group**.
- Elections/commits finish within the **deadline**.
- Members are synchronized replicas eligible to vote.

### 15.3. Checking intersection with sets

~~~python
from itertools import combinations


def all_quorums_intersect(n: int, quorum_size: int) -> bool:
    if n <= 0 or not 1 <= quorum_size <= n:
        raise ValueError("Invalid size")

    members = tuple(range(n))
    quorums = [
        set(c) for c in combinations(members, quorum_size)
    ]

    return all(
        left.intersection(right)
        for left in quorums
        for right in quorums
    )


assert all_quorums_intersect(3, 2)
assert not all_quorums_intersect(4, 2)
assert all_quorums_intersect(5, 3)
~~~

For small N, the code enumerates **all subsets** to verify empirically. Complexity grows rapidly as N grows:

\[
\text{number of quorums of size }q=\binom{N}{q}.
\]

Checking all pairs with nested loops takes on the order of:

\[
O\!\left(\binom{N}{q}^2\cdot q\right)
\]

under an approximate \(O(q)\) set-intersection cost model. For large N, use the **set proof \(2q>N\)** instead of enumerating. This connects **correctness-proof thinking with algorithmic complexity analysis**.

### 15.4. Independent availability model

~~~python
from math import comb


def at_least_k_alive(n: int, k: int, p_alive: float) -> float:
    if type(n) is not int or type(k) is not int:
        raise TypeError("n, k must be integers")
    if not (n > 0 and 0 <= k <= n and 0 <= p_alive <= 1):
        raise ValueError("Parameters out of valid range")

    return sum(
        comb(n, alive)
        * p_alive ** alive
        * (1 - p_alive) ** (n - alive)
        for alive in range(k, n + 1)
    )


assert abs(at_least_k_alive(2, 1, 0.99) - 0.9999) < 1e-12
assert abs(at_least_k_alive(3, 2, 0.99) - 0.999702) < 1e-12
~~~

This is the **binomial calculation** for the probability of enough **independent nodes with identical \(p\)** being alive. It is **not application availability** when also depending on load balancers, leader election, quorum connectivity, disks, control planes, or correlated faults.

### 15.5. Simulating a shared failure domain

Suppose three replicas are independent **only when the shared power supply works**. Power works with probability \(p_{\mathrm{power}}\), and the conditional availability of having enough replicas given healthy power is \(A_{\mathrm{replicas}\mid\mathrm{power}}\).

By the law of conditional probability in a simple model:

\[
A_{\mathrm{total}}
=p_{\mathrm{power}}\cdot A_{\mathrm{replicas}\mid\mathrm{power}}.
\]

If power has 99% availability and the 2-of-3 group given healthy power reaches 99.9702%:

\[
A_{\mathrm{total}}
=0.99\times0.999702
\approx0.989705
=98.9705\%.
\]

Despite having three replicas, whole-service availability under the model **drops below 99%** due to the shared dependency. This example assumes power loss renders all replicas unavailable and omits backup power mechanisms.

### 15.6. Fencing token in a single-threaded object

~~~python
from dataclasses import dataclass


@dataclass
class ToyFencedRegister:
    max_seen_token: int = -1
    value: str = ""

    def write(self, token: int, value: str) -> bool:
        if type(token) is not int or token < 0:
            raise ValueError("Invalid token")
        if token < self.max_seen_token:
            return False  # Command from stale owner.

        self.max_seen_token = token
        self.value = value
        return True


reg = ToyFencedRegister()
assert reg.write(41, "state-from-A")
assert reg.write(42, "state-from-B")
assert not reg.write(41, "stale-from-A")
assert reg.value == "state-from-B"
~~~

This pattern illustrates the **principle of checking tokens where write side effects occur**. However, it is **not yet a distributed fence**:

- Tokens 41/42 are assigned **externally**, without a durable, unique token-issuing mechanism.
- The object lives in **a single process's memory**, not persisted across crashes.
- Compare-and-write is unprotected across concurrent threads/processes.
- It neither authenticates owners nor prevents forged tokens from clients.
- For **two writes with the same token**, the code permits both; real systems must enforce owner authority and operation serializability.

A real system needs a **fencing authority + atomic/durable enforcement at the resource**. This marks the boundary between **simulating a local invariant** and a fault-tolerant distributed system.

### 15.7. Idempotency in a sequential model

~~~python
class ToyRequestStore:
    def __init__(self):
        # ID -> (payload, result)
        self.completed = {}
        self.counter = 0

    def apply_increment(self, request_id: str, amount: int) -> int:
        if not request_id or type(amount) is not int or amount <= 0:
            raise ValueError("Invalid request")

        if request_id in self.completed:
            old_amount, old_result = self.completed[request_id]
            if old_amount != amount:
                raise ValueError("Reused ID with changed payload")
            return old_result

        self.counter += amount
        result = self.counter
        self.completed[request_id] = (amount, result)
        return result


store = ToyRequestStore()
assert store.apply_increment("REQ-1", 5) == 5
assert store.apply_increment("REQ-1", 5) == 5
assert store.counter == 5
~~~

This logic is **correct in a sequential, crash-free, single-instance model**: the same request ID does not increment the counter twice. However, if two processes concurrently inspect separate dicts, both can still increment; if the process restarts, the dict is lost. In a real system, **request ID + counter/result must be protected by a local transaction/unique key or durable storage protocol**, while also authenticating the ID's owner.

### 15.8. A deadline-bounded retry algorithm — pseudocode

~~~python
# PSEUDOCODE — backend_* functions are not defined.
request_id = stable_id_for_one_logical_operation()
deadline = monotonic_now() + total_budget
attempt = 0

while monotonic_now() < deadline:
    try:
        outcome = backend_submit_or_query(request_id)
        if outcome.is_committed:
            return outcome
        if outcome.is_rejected:
            raise BusinessError(outcome)
        # Pending/unknown: continue querying status after waiting.
    except TransientNetworkError:
        # Do not conclude the previous attempt rolled back.
        pass

    attempt += 1
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        break
    sleep(min(remaining, randomized_backoff(attempt)))

raise UnknownOutcome(request_id)
~~~

This example shows the **control structure**, not standalone runnable Python. The request ID is created **once before the loop**, never regenerated after each timeout. The backend must have a **durable query/deduplication mechanism**; otherwise the code merely resends blindly without resolving unknown commits.

### 15.9. Tracing a partition schedule with a state table

An initial way to check safety is writing out a schedule:

| Time | Node A | Node B | Node C |
| --- | --- | --- | --- |
| T0 | Leader term 7 | Follower term 7 | Follower term 7 |
| T1 | Loses contact with B, C | Communicates with C | Communicates with B |
| T2 | Still thinks it is leader | Elects term 8 | Votes for term 8 |
| T3 | Sends write in term 7 | Leader term 8 | Follower term 8 |
| T4 | Lacks quorum to commit | Achieves B+C quorum for new entry | ACKs term 8 |

Question: can A's command at T3 be treated as a valid commit? In a consensus protocol properly protecting majority logs and terms, **no**, because A cannot reach quorum under term/commit rules. Yet if A has an **alternate write path to external storage**, a **fencing token** at the storage layer is still required to reject the stale command.

### 15.10. What do simulations prove and not prove?

Pure simulations:

- Are useful for finding **counterexamples** and verifying combinatorial invariants.
- Are easy to replay deterministically under controlled schedules.
- Help isolate **logical correctness** from networking bugs.

Yet simulations **are not sufficient by themselves** because they:

- Do not cover every interleaving without systematic model checking.
- Do not test real-world kernel/driver/disk/crash behaviors.
- Do not model every delay, packet loss pattern, and common-mode fault.
- Do not test integration across APIs, DBs, caches, brokers, and clients.

Evaluating a real system requires combining **proofs/protocol specs, unit tests, integration tests, model checking where suitable, safe fault injection, and production observability**.

## 16. Observability, Diagnosis, and Testing Under Faults

### 16.1. An incident can look different from each vantage point

One incident may manifest differently to each party:

~~~text
Client:      write timeout.
App node:    observed DB commit success.
Replica B:   has log entry, not yet applied.
Replica C:   lost connection to leader.
Gateway:     stopped routing to one node.
~~~

Reading logs from only one process easily leads to wrong conclusions. A good incident report separates **measured events**, **inferences**, **assumptions**, and **unverified items**.

### 16.2. Foundational metrics

| Category | Useful metrics | Question answered |
| --- | --- | --- |
| Request success | Success/error rate per operation | Who is failing to be served and why? |
| Latency | P50/P95/P99 per endpoint | Is latency degraded at the tail or median? |
| Resource | CPU, memory, disk, network | Is any node overloaded? |
| Replication | Lag by time/log index/bytes | Is the replica keeping up with the leader? |
| Consensus | Term, leader changes, election failures | Is the cluster churning or split-suspicious? |
| Quorum | Count of available/connected voters | Can any group satisfy commit conditions? |
| Storage | WAL fsync, disk latency, disk full | Are commits blocked on log/storage? |
| Coordination | Quorum ACK latency, RPC retries | Which phase is waiting? |
| Application | Queue depth, circuit breaker, rejected requests | Is there a retry storm or overload? |
| Recovery | Time to detect/elect/catch-up/reroute | Are RTO targets met? |
| Correctness | Conflicts, duplicate IDs, invariants | Were safety invariants broken or is reconciliation needed? |
| Disaster recovery | Backup freshness, restore tests | Can recovery meet RPO? |

Metrics should carry **node ID, cluster ID, service version, zone/region, request ID, and timestamp** per security/logging policies. A metric like `replica_lag=0` can be computed differently across DBMSs, so one must understand its **units and reference point**.

### 16.3. Distributed tracing

A request traversing multiple services can carry a **trace ID** and spans:

~~~text
Trace order-123
  Gateway        0–450 ms
    Order API    20–430 ms
      DB write   30–300 ms
        Quorum wait 45–270 ms
      Outbox    310–420 ms
~~~

This is an **illustrative example**, not a real trace. If clocks drift across nodes, take care when comparing absolute timestamps; tracing infrastructure can reconstruct causal relationships without making wall clocks truly synchronized.

For unknown outcomes, the trace ID helps follow the path, yet the **durable state of the business request ID** remains the authoritative proof of commit per contract.

### 16.4. Causal order matters more than wall-clock timestamps

Log lines:

~~~text
Node A log: 10:00:00.100 — wrote entry 15
Node B log: 10:00:00.090 — acked entry 15
~~~

Do not conclude B "acked before A wrote" merely because B has a smaller timestamp; **wall clocks can skew**. Use **terms, log indices, sequence numbers, trace links, and Lamport/happens-before** to infer logical ordering within an appropriate scope.

In the *happened-before* model: order within the same process, message send preceding message receipt, and transitivity define causal relationships. Without a causal path, events may be concurrent; **a larger clock value does not prove reverse causality**.

### 16.5. How to write an incident report

~~~text
Observation: clients in region B hit write timeouts starting 12:00:03.
Observation: voters A/C continued committing in term 22.
Observation: voter B could not reach A/C.
Observation: B reported local process healthy.
Hypothesis: network partition between B and majority group.
Unverified: whether gateway in B retried correctly toward A/C.
Risk: timed-out clients have unknown commit outcomes.
Action: inspect request IDs before retrying writes.
~~~

This style avoids **equating "process healthy" with "write service available"** and avoids asserting root causes without network evidence.

### 16.6. Safe fault injection

A testing strategy:

1. Pick the invariant to protect.
2. Document topology, voter count, leader, write path, and fault model.
3. Inject **bounded** faults in staging/lab: kill one node, add latency, drop packets, sever links, fill disk, pause a process.
4. Record all request IDs and outcomes.
5. Verify **data invariants, recovery time, quorum progression, and duplicate side effects**.
6. Restore the environment and verify node catch-up.

Do not run **network partitions, disk faults, process kills, or power cuts** on production just to learn without clear authorization and safety procedures. No real network is needed to practice the combinatorial/quorum problems in Section 15.

### 16.7. Fault–behavior matrix

| Simulated fault | What to verify | Unacceptable behavior |
| --- | --- | --- |
| Leader crash | Remaining majority elects/catches up and serves within RTO | Losing committed entries violating contract |
| One follower crash | Leader continues committing with remaining quorum | Committing based on invalid votes |
| Minority partition | Minority group does not write violating consensus | Two conflicting commit histories |
| Majority partition | May lose liveness yet preserves safety | Returning success without sufficient commit |
| Leader GC pause | Fencing/term blocks stale writes | Old leader overwrites external storage |
| Replica restart | Durable term/log and proper catch-up | Voting wrongly after forgetting persistent state |
| Duplicate messages | Safe retries/deduplication | Duplicate payment/order |
| Outbox dispatcher crash | Events not lost and duplicates handled | DB state committed yet event lost without trace |
| Broker down | Backpressure and bounded backlog | OOM or silent data loss |
| Disk full | Reject commits if not durable | Returning success before durable persistence violating contract |
| Slow replica | Quorum latency within SLO or clean degradation | Unbounded busy-spin/retry storm |
| Region loss | Failover/restore per RPO/RTO | Claiming RPO 0 while promoting overly stale replica |
| Schema rollout | Compatibility between old and new versions | Old node misinterprets new log/message |

### 16.8. Distinguishing safety tests and liveness tests

**Safety test:** can two transactions ever be confirmed for the same seat? Can two leaders ever commit conflicting histories? Can a committed entry ever be lost after failover in violation of the contract?

**Liveness/performance test:** when one node is lost, how long does recovery take? How many requests time out? What is the P99 quorum latency?

A system can **PASS safety yet FAIL liveness** during a prolonged partition. Conversely, a system returning continuous successes while **double-booking** can score high raw availability SLI yet **FAIL correctness**.

### 16.9. A few test runs cannot cover every interleaving

With N nodes, many messages, crashes/restarts, timers, and concurrency, possible schedules grow explosively. Running an integration test 100 times on a clean localhost network **does not prove** timing bugs are gone.

Combine:

- **Unit/property-based tests** for ID, version, and quorum logic.
- **Deterministic simulation** with a controlled message scheduler.
- **Model checking** on a small but state-exhaustive model, where appropriate.
- **Fault injection** covering network/disk/process faults.
- **Production observability** and post-incident reviews.

### 16.10. Model checking has boundaries

A model in TLA+/PlusCal, Alloy, or a similar tool can describe node states, delayed/dropped messages, election/append/commit actions, and safety invariants such as **no two conflicting committed values**.

However, a model checker verifies only **the written model**, not the entire production codebase if the two diverge. An invariant **forgotten from the spec** can still be violated in production while the model reports PASS.

### 16.11. Measuring latency at the right boundary

If a client calls `submit(order)` and gets `accepted` in 50 ms while fulfillment finishes 10 minutes later, you need **two distinct SLIs**:

- **Admission latency:** time to return `accepted` after writing durable intent.
- **Completion latency:** time from submission to completed business fulfillment.

Do not advertise admission P99 as **fulfillment latency**. This boundary is critical in systems using outboxes, queues, and sagas.

### 16.12. Alerting on symptoms and causes

An alert "leader changed 4 times" signals risk, yet users may not be failing. Alerts should connect:

- **User-facing SLO burn rate**.
- Quorum loss/lag/election churn.
- DB/storage errors.
- Unknown-outcome backlog.
- Outbox/queue backlog and retry rates.

Combining these avoids two extremes: excessive alerts on harmless technical events, or noticing failures only after losing **business transactions**.

### 16.13. Post-incident checks go beyond "is the service up?"

A recovery checklist:

1. Is there a valid leader/quorum with intact **persistent state**?
2. Have replicas caught up to the necessary commit point?
3. Are there **unknown** requests needing reconciliation?
4. Were any duplicate events/payments/orders created?
5. Is the system retrying past budget or holding an oversized queue?
6. Have P99, throughput, and error rate returned to SLO?
7. Are backups and the DR path still usable?
8. Can you explain **root cause, blast radius, and recurrence prevention**?

A green cluster on a dashboard does not prove business states **have recovered cleanly**.

## 17. Common Misconceptions and How to Audit Reasoning

### 17.1. Comparison table of dangerous misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Three servers tolerate three server failures." | A 2-of-3 majority tolerates **one** voter crash given sufficient connectivity. |
| "Adding nodes always increases availability." | It can increase dependency/quorum size and cost; examine k-of-n, failover, and common-mode failures. |
| "Three replicas on one host survive host failure." | The host is a shared failure domain; all three can go down together. |
| "Load balancer healthy means the service is available." | DB, broker, DNS, auth, or client paths may still fail. |
| "A healthy process is a voter that can commit." | A voter needs valid authority, log state, and quorum connectivity. |
| "Heartbeat timeout proves a node is dead." | The node may be slow, paused, or partitioned; timeout creates only suspicion. |
| "Old leader surely stops writing after a new election." | Requires terms and **fencing at the target resource**. |
| "Expired lease means the old owner stopped running." | Old owner can wake up after a pause; needs fencing/ownership checks. |
| "Largest timestamp always belongs to the newest leader." | Clock skew makes wall-clock timestamps unreliable for comparing authority. |
| "R+W>N means every read is linearizable." | Quorum intersection alone is insufficient; needs version/commit/read validation protocols. |
| "Majority means waiting for all replicas." | Majority requires only more than half of valid votes. |
| "Quorum works because enough processes are alive." | Processes must also be able to communicate per protocol. |
| "Adding a fourth voter to a group of three tolerates one more crash." | A 3-of-4 majority still tolerates at most one crash under majority rules. |
| "Async replication loses no data because copies exist." | Commits may not have reached replicas when the primary is lost. |
| "A surviving replica surely holds every confirmed commit." | Depends on replication/ack/failover contracts and log freshness. |
| "Synchronous replication always prevents data loss in all disasters." | Must specify ack level, fault model, failure domains, and storage. |
| "A replica is a full backup." | Accidental deletes and corruption replicate too; backups need history and restore testing. |
| "Network partitions can be turned off via CAP settings." | Partitions are environmental faults that happen; systems need handling rules. |
| "CAP means pick two of three at all times." | Statement applies specifically to behavior under partitions and defined consistency/availability models. |
| "CAP's C is ACID consistency." | CAP C is typically tied to linearizability in the data model; ACID C concerns invariants. |
| "CP means the system is never available." | Can achieve high SLOs outside partitions; restricts operations only when lacking quorum. |
| "AP means every result is business-correct." | Data can be stale/conflicted; requires resolution and invariant design. |
| "Eventual consistency means updates finish in 100 ms." | No time bound exists unless the protocol explicitly provides one. |
| "Strong consistency always needs one global transaction for everything." | Scope can be per-key/shard; other operations carry separate contracts. |
| "Snapshot isolation is serializable." | Write skew can occur across disjoint rows. |
| "Consensus and 2PC are the same algorithm." | Two different problems; can be combined, with distinct failure modes. |
| "Raft is just picking the leader with the most votes." | Needs persistent terms/logs, election, replication, and commit rules for safety. |
| "Consensus guarantees progress under any network partition." | Liveness requires connectivity/time-progression assumptions; safety may pause commits. |
| "FLP proves consensus cannot be built in reality." | FLP bounds deterministic termination in an asynchronous model with specific assumptions. |
| "TCP send success means the transaction committed." | Transport success differs from application/DB outcome. |
| "Timeout means the request certainly was not processed." | Request may have committed while the response was lost. |
| "Retrying with a new request ID always fixes timeouts." | Can cause duplicate side effects; requires stable IDs/idempotency. |
| "Outbox guarantees the broker publishes exactly once." | Can re-publish after crash; consumers still need deduplication. |
| "Broker ACK means downstream DB committed." | Must understand which layer acked; does not prove business outcome. |
| "Circuit breakers always increase availability." | Can reject potentially succeeding requests if thresholds/probes are wrong. |
| "More retries are always better." | Retry amplification can push an overloaded system deeper into failure. |
| "Unbounded queues protect against overload." | Growing backlogs can cause OOM; use bounded queues and backpressure. |
| "Green health check means zero failures." | Must separate liveness, readiness, per-operation availability, and correctness. |
| "Rolling deploys of stateless apps match rolling deploys of voters." | Voters must preserve quorum, membership, and log catch-up. |
| "RPO 0 means RTO 0." | Zero data loss can still require long recovery time to resume serving. |
| "A record with a newer timestamp happened later." | Clock skew and concurrent events prevent inferring causality blindly. |
| "Each service's P99 equals the workflow P99." | Fan-out, queueing, and dependencies compound and alter tail latency. |
| "Faster benchmark means better system." | Must match isolation/durability, workload, correctness, and failure models. |

### 17.2. Auditing a "zero downtime" claim

When an architecture is described as **zero downtime**, ask:

1. **Scope:** a single node crash, a whole zone outage, or a whole region?
2. **Request types:** read-only, writes, multi-key transactions, payments?
3. **Latency:** during failover, do any requests time out or exceed SLO?
4. **Data:** can committed records be lost? How large is replica lag?
5. **Client path:** do DNS, caches, and connection pools switch endpoints in time?
6. **Safety:** is the old leader fenced, and are duplicate requests idempotent?
7. **Evidence:** have chaos/failover tests been executed on that exact topology?

"Zero downtime observed in one test" **does not prove** zero downtime across all failure executions.

### 17.3. When a problem demands both consistency and availability

Instead of concluding "impossible so it cannot be built," decompose:

**Parts allowed to serve stale:** product catalogs, images, reference content, metrics.

**Parts requiring strong invariants:** unique ID allocation, selling the last seat, idempotent charging, leader authority changes.

**Parts allowed to report pending:** shipping fulfillment, sending emails, generating reports, indexing.

Then design **clear commit paths, durable versions/IDs, state machines, and policies when quorum is missing**. Many real systems deliver good UX because **each operation is assigned the right consistency boundary**.

### 17.4. An invariant-driven decision diagram

~~~mermaid
flowchart TD
    A["New operation"] --> B{"Global invariant that must never break?"}
    B -->|"No"| C["Consider local replica/cache/async + convergence"]
    B -->|"Yes"| D{"Can authority/quotas be pre-allocated?"}
    D -->|"Yes"| E["Escrow/partitioned ownership with limits"]
    D -->|"No"| F["Coordinated quorum/leader/transaction"]
    C --> G["Define staleness, retries, SLOs"]
    E --> G
    F --> G
    G --> H["Choose fault model and test"]
~~~

This diagram is a **thinking framework**, not an automatic DB selection algorithm. Security, compliance, privacy, storage compatibility, and cost constraints may apply beyond these branches.

### 17.5. Five technical questions when reading database documentation

1. When the server returns `COMMIT succeeded`, **where has the ACK been durably persisted**?
2. If the leader dies at time t, **which replicas are allowed to become the new leader** and why?
3. If a client reads from a follower, **what proof shows the data is fresh enough**?
4. If quorum is unavailable, **will writes/reads be rejected, blocked, or served stale**?
5. If the commit response is lost, **which ID does the client use to verify the outcome**?

Without answers to these five questions, "ACID, sync, quorum, HA" remain **buzzwords**, not a testable contract.

### 17.6. A minimum design checklist

Before shipping a critical feature across multiple nodes:

- Are **business invariants** stated in words/formulas and tested?
- Are **data/control paths**, failure domains, and single points of failure diagrammed?
- Are **SLIs/SLOs and RPO/RTO** tied to workloads and fault models?
- Are **replication, quorum, membership, and leader fencing** properly scoped?
- Are **timeouts, retry budgets, backoff, and idempotency** defined?
- Are **backpressure, bounded queues, and load shedding** in place?
- Are **durability/backup/restore drills** covered?
- Are **tracing, logs, and metrics on quorum/lag/commit** instrumented?
- Are **tests for partitions, crash-recovery, rolling updates, stale reads, and unknown outcomes** planned?

If something is missing, you need not immediately adopt heavy technology; prioritize **identifying missing boundaries and concrete risks** before selecting a solution.

## 18. Guided Exercises and Solutions

### Exercise 1 — Availability vs. reliability

**Problem:** A service runs for 59 minutes, then restarts for 1 minute, repeating for many hours. Under a simple time-based model, what is its availability? Does that prove a workflow requiring two continuous hours of execution will succeed?

**Answer:** availability:

\[
A=\frac{59}{59+1}
=\frac{59}{60}
\approx98.33\%.
\]

No. If a workflow needs **120 continuous minutes** while restarts happen every 60 minutes, it may **never finish** despite ~98.33% availability. One must distinguish **point-in-time serviceability** from **reliability of a long-running journey**.

### Exercise 2 — 99.9% downtime budget

**Problem:** Over an exact 30-day window with a 99.9% time-based SLO, what is the maximum equivalent unavailable minutes?

**Solution:**

\[
D=30\times24\times60\times(1-0.999)
=43.2\ \mathrm{minutes}.
\]

This conversion applies to an **assumed 30-day month**. If the SLO is request-based, count spec-compliant requests rather than converting directly into minutes.

### Exercise 3 — Request-based error budget

**Problem:** A system handles 5,000,000 valid requests with a 99.95% success SLO. What is the budget of non-compliant requests?

**Solution:**

\[
E=5\,000\,000\times(1-0.9995)
=2500\text{ requests}.
\]

If 3,000 requests fail spec, the SLO is breached in this window under the chosen definition.

### Exercise 4 — Two independent servers

**Problem:** Two independent servers each have a 2% probability of being unavailable at a given moment. Only one server is needed to serve. Compute the probability both fail and the layer's availability in the model.

**Solution:**

\[
P(\text{both fail})=0.02^2=0.0004,
\]

\[
A=1-0.0004=0.9996=99.96\%.
\]

This result holds only if failures are **truly independent**, load balancers/routing do not fail, and failover is seamless. If both servers share one power feed, that independence formula cannot be directly applied.

### Exercise 5 — Majority needed for three voters

**Problem:** A cluster has \(N=3\) voting replicas. If one node dies, can a majority still remain? What if two nodes die?

**Answer:** \(q=\lfloor3/2\rfloor+1=2\). Losing one leaves **2/3**, which can form a quorum if connected and in valid state. Losing two leaves **1/3**, below majority, so commits cannot proceed under a majority-requiring algorithm.

### Exercise 6 — Why does adding a fourth voter not increase tolerated crashes?

**Problem:** Compare majority and tolerated crashes for \(N=3\) and \(N=4\).

**Solution:**

- \(N=3,\ q=2,\ f=1\).
- \(N=4,\ q=3,\ f=1\).

Under majority crash tolerance, both tolerate at most **one voter crash**. Adding a fourth voter does not automatically raise the threshold; it can even add reconfiguration and replication overhead.

### Exercise 7 — Do two majorities intersect?

**Problem:** With \(N=5\), two sets have three nodes each. Prove they cannot be completely disjoint.

**Solution:** if disjoint, total elements would be \(\le5\), yet \(3+3=6>5\). Thus:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Intersection guarantees only **at least one shared node**, which is insufficient to claim a protocol preserves a linearizable log if the shared node fails to store/vote/read versions per protocol rules.

### Exercise 8 — Read/write quorums

**Problem:** \(N=5,\ R=2,\ W=4\). Check \(R+W>N\) and \(2W>N\). Do those conditions by themselves prove linearizable reads?

**Solution:** \(2+4=6>5\), \(2\times4=8>5\). Read/write sets and pairs of write sets **intersect under a fixed-membership model**. However, this **does not** by itself prove linearizability: one still needs proper handling of **versions, commit visibility, reads, concurrent writes, membership changes, and ACK durability**.

### Exercise 9 — Quorum lost due to network even while processes live

**Problem:** Three nodes A/B/C all have healthy CPU and RAM, yet all links between them are severed. Does a 2-of-3 quorum exist mathematically as a set of nodes? Is it enough to run consensus?

**Answer:** the sets **{A,B}, {A,C}, {B,C}** still exist as sets, yet no group can **exchange votes/logs/ACKs** to run the protocol. Thus there is **no working quorum connectivity**. Counting live processes is insufficient.

### Exercise 10 — CAP and split partition

**Problem:** Two replicas A/B are partitioned. A returns success for write \(x=1\); B has not received that update yet must answer a read immediately. If the read begins after the write finishes, is B guaranteed to answer linearly?

**Answer:** **no**. Without additional guarantees/authority/valid communication paths, B does not know about write x=1. To preserve linearizable reads, B can **reject/wait or forward to an authoritative node**; returning local x=0 violates the freshness requirement for that schedule.

### Exercise 11 — Is CAP C the same as ACID C?

**Problem:** A student claims "CAP C is literally ACID's `balance >= 0` constraint." Correct this misunderstanding.

**Answer:** in the standard CAP model, **C** corresponds to **linearizability / observing a consistent single-copy record across nodes**, whereas **ACID C** refers to **data invariants/constraints**. They are not identical. A DB can enforce `balance>=0` on the primary while having a stale replica; conversely, a linearizable register can store a business-invalid value if the application wrote one.

### Exercise 12 — Is last-write-wins suitable for payments?

**Problem:** Regions A and B each deduct an amount from the same balance during a partition. After healing, the system keeps the record with the largest wall-clock timestamp. Does that preserve all transactions?

**Answer:** no. LWW can **silently discard a valid update**, and clock skew makes timestamps unreliable for real-time ordering. Payments require **idempotent ledgers, transactions, ownership, or invariant-preserving protocols**, not blind overwrites.

### Exercise 13 — Old leader after losing a lease

**Problem:** A holds token 10 and pauses. B receives token 11 and writes to storage. A wakes up with token 10. If storage enforces monotonically increasing tokens, will A's command be accepted?

**Answer:** storage must **reject** A's command since 10 is smaller than the highest applied token 11. Still, keeping tokens only on clients is insufficient; enforcement must happen at the **target resource**, and tokens must be issued by a reliable authority.

### Exercise 14 — Heartbeat false positive

**Problem:** A leader pauses for 4 seconds while the election timeout is 1 second. Followers may think the leader died. Does that prove it actually crashed?

**Answer:** no. It may have experienced a GC pause, CPU starvation, disk stall, or slow network. Failure detectors produce only **suspicion**; safety depends on terms, quorums, and fencing rather than treating an unprovable timeout as confirmed death.

### Exercise 15 — What does FLP say?

**Problem:** Someone claims "FLP proves consensus cannot be deployed in the cloud." Is that true?

**Answer:** no. FLP bounds **deterministic termination in every execution** under an asynchronous message-passing model with crash possibilities as defined in the theorem. Practical protocols use **timeouts, randomization, and eventual/partial synchrony** to achieve progress under suitable conditions while keeping safety.

### Exercise 16 — Counting all-to-all messages

**Problem:** In a simple all-to-all broadcast round among N nodes, each node sends one message to every other node. For N=8, how many outbound messages are sent?

**Solution:**

\[
M=N(N-1)=8\times7=56.
\]

This counts **56 outbound messages**, excluding responses/retries and without implying every consensus protocol uses all-to-all. In a leader-broadcast model to 7 followers, one leader broadcast round sends ~7 messages before ACKs.

### Exercise 17 — Replication bandwidth

**Problem:** A leader has 2 followers and writes 2,000 payloads per second, each payload 2 KiB. Under a full payload copy model, how many outbound bytes/s of replication are needed before overhead?

**Solution:**

\[
B=2000\times2\times2048
=8\,192\,000\ \mathrm{bytes/s}.
\]

Roughly **8.192 MB/s** in decimal units, excluding headers/logs/ACKs/compression. Actual traffic can be higher or lower depending on encoding, compression, and protocol.

### Exercise 18 — Quorum latency and a slow follower

**Problem:** A cluster has leader A and followers B/C. It needs 2-of-3 ACKs, and A has its local vote. B responds in 25 ms, C in 200 ms. Without extra placement requirements, must A wait for C?

**Answer:** **not necessarily**. A+B forms a valid majority in the model; the quorum phase can finish once B returns a valid ACK, around 25 ms plus local processing. If B dies, A must wait for C, and latency can rise. One must also verify whether **the ACK is genuinely durable and committed per protocol**.

### Exercise 19 — Fan-out and probability of being fast enough

**Problem:** A request must wait for all 5 dependencies. Each independent dependency has a 98% probability of finishing within the deadline. Calculate the probability all 5 meet the deadline.

**Solution:**

\[
P(\text{all fast})=0.98^5\approx0.90392
\approx90.39\%.
\]

This result assumes **independence**, not real-world correlation. If dependencies share bottlenecks or correlated load spikes, probabilities differ. Quorums or fallbacks can replace "wait for all."

### Exercise 20 — RTT cost

**Problem:** A commit needs one leader→follower→leader round trip where the follower is in another region with 90 ms RTT. Can that phase finish within 10 ms solely by optimizing leader code?

**Answer:** not under the **assumption requiring that round trip**. Physical/queue/network RTT already exceeds 10 ms; CPU optimization trims only local processing. One could change **replica placement, quorum topology, or contract** if business rules allow, rather than trying to code away propagation delay.

### Exercise 21 — Retry amplification

**Problem:** Gateway, Service A, and Service B each allow up to 3 attempts to the layer below in a three-tier retry structure. Under worst-case multiplicative amplification, how many calls can reach the final dependency?

**Solution:**

\[
3^3=27\text{ attempts}.
\]

If the dependency is overloaded, 27 attempts per request can worsen the outage. Systems need **retry budgets, clear retry ownership, backoff + jitter, and overall deadlines**.

### Exercise 22 — Queue accumulation

**Problem:** A producer emits 12,000 messages/s while the consumer processes 7,000 messages/s. Over 3 minutes at constant rates, by how many messages does the queue grow?

**Solution:**

\[
\Delta Q=(12\,000-7\,000)\times180
=900\,000\text{ messages}.
\]

An unbounded queue can lead to OOM or disk exhaustion. Use **bounded queues, backpressure, load shedding, and durable buffering** with clear policies instead of merely adding producer nodes.

### Exercise 23 — RPO and RTO

**Problem:** A system tolerates losing at most 2 minutes of data upon losing a region and requires service restoration within 30 minutes. Name both targets.

**Answer:** **RPO = 2 minutes** and **RTO = 30 minutes** under the stated "region loss" fault model. RPO measures **data loss window**; RTO measures **time to restore service**. Only failover/restore testing tells whether the system truly meets both.

### Exercise 24 — Async replica and unknown commit

**Problem:** Primary A returned `success` for order 123, yet replica B had not received the entry; A loses all storage and B is promoted. What can happen?

**Answer:** B may **lack order 123**, violating user expectations that `success` is durable across failures. Eliminating this risk under that fault model requires **stronger ack/durability/replication/failover policies** and verified RPO, not merely having an async replica.

### Exercise 25 — Unknown outcome after a network timeout

**Problem:** A client sends transfer request `transfer_id=TX-9`; the DB commits, yet the response is lost. What should the client do?

**Answer:** keep the **same transfer ID**, query the durable outcome, or retry through an idempotent API verifying ID/payload. Do not generate a new ID and transfer again. If the outcome remains unverified, treat it as **pending/unknown** rather than assuming rollback.

### Exercise 26 — Transactional outbox

**Problem:** An app commits an order and crashes before publishing the event. Propose a simple design change to durably record publish intent, and explain why consumers still need deduplication.

**Answer:** write the **order and outbox record** in the same local transaction, with a dispatcher publishing after commit. If the dispatcher crashes **after publishing but before marking published**, it can re-publish. Consumers need **event IDs + durable deduplication** and commit business effects per contract before ACKing.

### Exercise 27 — Is a circuit breaker an availability win?

**Problem:** A dependency fails 50% of requests, the circuit breaker trips OPEN, and the gateway immediately rejects 100% of requests needing that dependency. Can you claim the endpoint's availability increased?

**Answer:** not on that endpoint's raw success metric; its **success rate may have dropped** while OPEN. Yet it reduces queueing, protects unrelated services, and gives the dependency time to recover. Distinguish **fault containment** from **direct per-operation availability**, and tune thresholds/probes.

### Exercise 28 — Rolling deploy and majority

**Problem:** A 5-voter cluster has majority 3. A deployment tool simultaneously stops 3 voters, leaving 2 healthy voters. Does a quorum still exist, and what must change?

**Answer:** **no**, 2 is below majority 3. Enforce max-unavailable policies for voters, drain/transfer leadership, wait for each new node to catch up sufficiently before replacing the next voter, and run membership changes per protocol.

### Exercise 29 — Replica reads and linearizability

**Problem:** A client receives write(x=1) success, then immediately reads from a replica returning x=0. If the API promises linearizable reads and no other writes occurred, is this valid?

**Answer:** **no** if the read started after the write completed in real-time order. The replica may be stale. Preserving the contract requires routing reads through a **sufficiently strong read path**, such as leadership/quorum verification, read-index, or consistency tokens per protocol.

### Exercise 30 — Designing a fault-tolerant ticketing service

**Problem:** A unique-seat ticketing service must handle 10,000 requests/s across three availability zones and guarantee no seat is sold twice. Users in a partitioned zone can still browse pages, yet must never receive purchase success without sufficient authority. Propose an architecture and test plan.

**Suggested solution:**

1. **Invariant:** each seat has at most one committed reservation/owner; payments are idempotent by ID.
2. **Data partitioning:** each seat is assigned to a shard/owner or consensus group with a protocol enforcing uniqueness.
3. **Voters:** place replicas across suitable failure domains, e.g., 3 voters with majority 2; verify AZ connectivity.
4. **Write path:** conditional updates/unique constraints inside transactions or a correct replicated state machine—never let two zones confirm independently.
5. **Reads:** seat maps may display approximate status if clearly labeled, while checkout uses authoritative state.
6. **Partitions:** groups lacking quorum return `unavailable` or `pending`, never confirming seat purchase.
7. **Idempotency:** durable request IDs, payload validation, and status lookup when responses are lost.
8. **Payments:** payment intents/provider IDs, sagas/compensations where needed, never treating the payment API as part of a DB transaction.
9. **Outbox:** write ticketing events in the same transaction then dispatch; consumers deduplicate.
10. **Backpressure:** admission control, bounded queues, retry budgets, and circuit breakers for dependencies.
11. **Recovery:** verify log commits/failover, fence old leaders, check RPO/RTO, backups, and node rejoins.
12. **Fault tests:** 1-AZ loss, 2–1 partition, leader pause, duplicate messages, crashes before/after commit, and broker down; prove invariants hold.

A single **10,000 requests/s** number alone does not dictate node count: one must separate **reads, writes, per-seat contention hotness, network round trips, DB lock contention, and peak workloads**.

### 18.1. Quick Self-Check Questions

**1. Is a node missing heartbeats guaranteed to be dead?**  
No. It may face a GC pause, disk stall, or network partition.

**2. Can a 3-of-5 majority tolerate three crashes?**  
No; at most two by node count and under suitable connectivity.

**3. Does quorum intersection guarantee linearizable data?**  
No; proper log/version/commit/read protocols are required.

**4. Does CAP availability mean the same thing as a 99.9% uptime SLO?**  
No; theoretical model conditions and operational metrics differ.

**5. Can two regions both accept writes during a partition without losing information?**  
Potentially, if the domain supports suitable merges/CRDTs/quotas; not by default with LWW.

**6. Does synchronous replication eliminate all data-loss risks?**  
No; fault models, ACK durability, placement, and backups still matter.

**7. Are RPO and RTO the same?**  
No; one measures allowable data loss, the other measures recovery time.

**8. Is a higher leader term alone enough to stop an old leader from writing to external storage?**  
Not if the storage layer fails to enforce tokens/authority.

**9. Are retries after timeouts always safe?**  
Not for side effects without stable IDs and idempotency.

**10. Does an outbox guarantee consumers never receive duplicates?**  
No; consumers still must deduplicate per contract.

**11. Do unbounded queues solve overload?**  
No, they turn load into backlog and risk exhausting RAM/disk.

**12. Can a healthy service be unready for writes?**  
Yes, e.g., when lacking quorum even though the process is alive.

**13. Does adding a follower in a distant region always make commits faster?**  
No. It can raise latency when ACKs from that region are needed, plus bandwidth/recovery cost.

**14. Can a live data replica be stale?**  
Yes; freshness depends on replication/commit/read contracts.

**15. After failover, can requests have unknown outcomes?**  
Yes; clients losing responses near the commit boundary must query status by ID.

**16. Does strong safety guarantee the system always makes progress?**  
No; a system may halt writes when lacking quorum to preserve safety.

## 19. Summary: Availability and Correctness Must Travel with Boundaries

### 19.1. Twelve most important principles

**One — Distributed systems experience partial failure.** A node can remain alive while unreachable from another node; a timeout is only **suspicion**, not proof of crash.

**Two — Availability must be measured per operation and over time.** SLIs/SLOs must specify success criteria, latency thresholds, scope, and windows; a server being "up" does not prove the user journey succeeds.

**Three — Fault tolerance requires stating the fault model.** Three processes on one host do not survive host failure; three replicas with the same bug do not avoid common-mode failure.

**Four — Replicas and backups address different fault classes.** Replication supports serving/failover; backups with history and tested restores protect against accidental deletion, spreading corruption, and storage loss per fault model.

**Five — CAP is an information limit under partitions.** Both sides cannot simultaneously answer immediately and guarantee seeing the latest linearizable value when node groups cannot exchange required information.

**Six — Majority quorum is a set structure.** Two majorities intersect, yet **intersection does not automatically create a correct data protocol**; log/term/ACK/read/version semantics are required.

**Seven — Consensus maintains a decided order within its scope.** It does not prove an old leader has ceased all side effects; external resources must enforce **fencing or ownership**.

**Eight — Safety and liveness are distinct goals.** Writes may be refused upon losing quorum to protect invariants; once connectivity recovers, progress resumes per protocol.

**Nine — Coordination carries real costs.** Cross-region RTTs, network bytes, WAL/fsync, leader bottlenecks, and quorums waiting on slower nodes all impact latency/throughput/tail performance.

**Ten — Service-tier fault tolerance requires bounding load.** Timeouts, retry budgets, backoff/jitter, circuit breakers, bounded queues, and load shedding prevent small faults from escalating into retry storms/OOMs.

**Eleven — Commit outcomes may be unknown to clients.** TCP timeouts do not prove rollback; operations with side effects need **stable IDs, durable outcomes, and idempotency**.

**Twelve — Fault testing must verify both correctness and serviceability.** After failover, check committed entries, duplicate side effects, backlogs, and latency SLOs — not merely "is the process up."

### 19.2. Table distinguishing five boundaries

| Boundary | Protected under sound design | Not automatically protected |
| --- | --- | --- |
| Process | Memory, handles, local lifecycle | State of other nodes |
| TCP connection | Ordered byte stream within a session per transport | Business-level exactly-once across reconnects |
| Local DB transaction | Atomicity/isolation/durability per DB contract | External emails, brokers, or out-of-scope DBs |
| Consensus group | Agreed log/decisions per protocol and fault model | External side effects, backups, client availability |
| Application workflow | Business invariants and progress per state machine | Does not arise automatically from chaining HTTP calls |

When designing a new step, identify **which boundary the operation falls within**; if it crosses boundaries, add an explicit protocol.

### 19.3. A pragmatic selection framework

| Requirement | A potentially suitable approach | Costs to watch |
| --- | --- | --- |
| Higher availability for stateless APIs | Multiple app instances, load balancing, readiness | DB/LB dependencies, failover, health checks |
| Survive one replica crash on writes | 3 voters, sound majority protocol | Leader election, quorum latency, WAL |
| Fast reads near users | Read replicas/caches with staleness contract | Read-your-writes, invalidation, lag |
| Never double-sell a seat | Authoritative owner/quorum/unique reservation | Write availability under partitions, contention |
| Deliver events after DB commit | Transactional outbox + deduplication | Dispatch lag, duplicate publishing |
| Multi-region disaster recovery | Replication + backups + DR runbook | RPO/RTO, region failover, egress, testing |
| No double-charging on client retries | Idempotency keys + durable results | Storage/unique constraints, provider contract |
| Stay healthy under overload | Backpressure, bounded queues, load shedding | Controlled request rejections |
| Reduce coordination | Domain aggregate design, locality, CRDTs where fitting | Conflict handling and invariant limits |

There is no single **universal optimal architecture** for all workloads. The goal is not "always having the most nodes," but having **just enough nodes, coordination, and commitment levels to uphold correct business behavior within an accepted fault model**.

### 19.4. Final checklist for distributed system design

Before calling a service "highly available and fault-tolerant," verify:

1. **Operation contract:** do reads/writes/payments share the same consistency requirement?
2. **SLOs:** where are success and deadlines measured, request-based or time-based?
3. **Safety invariants:** what must absolutely never happen, even under partitions?
4. **Fault model:** tolerating single process, host, AZ, region, partition, crash-recovery, or data corruption?
5. **Placement:** which failure domains hold replicas, and what dependencies are shared?
6. **Quorum/consensus:** which protocol governs majority, membership, terms, committed logs, and reads?
7. **Leader fencing:** can an old owner still mutate external resources?
8. **Durability:** where and on which media are ACKs durably persisted?
9. **RPO/RTO:** after data or zone loss, how many commits can be lost and how long does recovery take?
10. **Cost:** RTT, bandwidth, disk flushes, message amplification, and cross-region traffic?
11. **Retries:** stable IDs, timeout budgets, jitter, deduplication, and unknown states?
12. **Load protection:** bounded queues, bulkheads, circuit breakers, and fail-fast behavior?
13. **Recovery:** snapshot catch-up, backup restores, failback, and membership changes?
14. **Observability:** trace IDs, quorum/leader metrics, lag, error budgets, and invariant violations?
15. **Tests:** leader pauses, partitions, stale reads, duplicates, full disks, broker down, and rolling deploys?

An unanswered item is a **risk to clarify**, not guaranteed proof the system is broken. Yet one should never claim a guarantee without **specifying its conditions and verification methods**.

### 19.5. Conclusion

**Availability** keeps users served, **fault tolerance** keeps the system upholding chosen commitments as components fail, and **cross-node coordination** lets isolated states arrive at shared decisions. These three forces trade off against one another: waiting for quorums can raise commit reliability yet costs RTTs and may block writes during partitions; answering from local replicas can be faster and more available yet requires managing staleness and conflicts; adding nodes helps redundancy yet also adds components, operational effort, log/recovery traffic, and correlated failures.

Durable solutions begin with **business specifications**: what must hold across every execution schedule, how much staleness is acceptable, whether pending responses are permitted, which faults acknowledged data must survive, and how long users can wait for service. Only then should one select **replication, quorums, consensus, caches, idempotency, outboxes, sagas, circuit breakers, and backups** for the right boundaries.

Seen from computer science fundamentals, this is where **invariant logic, asynchronous computation models, complexity analysis, time and probability, concurrency, network protocols, durable storage, and algorithm design** intersect. Understanding information limits and coordination costs helps engineers build not just a cluster that "stays running," but **a system that can explain when it will answer, when it must wait or reject, and why data remains correct after an incident**.
