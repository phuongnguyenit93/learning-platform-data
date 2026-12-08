# Failure Detection Using Timeouts and False Suspicion Possibilities

In a distributed system, a server may stop operating, a process may hang, or the network may delay messages. When a service sends a request and does not receive a response on time, it must decide whether to treat the component on the other end as non-operational or continue waiting.

Systems commonly use a **timeout** to detect situations where no response arrives within a given duration. However, a timeout does not prove that the remote process has failed. It only indicates that the system has not observed a response before the set deadline. A server may still be running while overloaded, paused by garbage collection, experiencing packet loss, or isolated by a network partition. Therefore, failure detection in distributed systems is usually a process of **forming suspicions based on incomplete evidence**, then adjusting decisions when new information arrives.

This topic helps distinguish real failures from latency, understand how to choose timeouts, and reduce the impact of false suspicion. It is foundational for building fault-tolerant services, cluster orchestrators, health-check mechanisms, and coordination protocols across nodes.

## 1. What does a timeout tell us?

A **timeout** is the time limit an operation is allowed to wait before the system concludes that the operation did not complete on time. For example, service A sends a request to service B with a 2-second timeout. If A has not received a response after 2 seconds, the call may return a timeout error.

A timeout tells us:

- The response has not arrived at the caller within the specified deadline.
- The request may have been lost, delayed, or is taking longer than expected to process.
- The remote component may have stopped, hung, become overloaded, or become unreachable.

A timeout **does not by itself prove**:

- That the remote process has terminated.
- That the remote server has lost power.
- That the request was not executed.
- That data was not written or the transaction was not committed.

The last point is especially important. A request may have already been processed and written to storage by service B, yet the response was lost on the way back. A times out and thus does not know whether the operation succeeded. If A resends an order-creation request without deduplication, B might create two orders.

Therefore, a timeout is an observation about time and reachability. It is a signal to trigger error-handling policies, not absolute proof of the remote component's internal state.

## 2. Why is it hard for distributed systems to determine whether a node has failed?

In a program running on a single machine, the operating system can provide information about processes and resource states. In a distributed system, nodes exchange messages solely over the network. One node usually cannot directly inspect the CPU, memory, or process state of another node.

Suppose node A sends a message to node B and receives no response. There are many possibilities:

1. B has stopped or suffered a hardware failure.
2. B is still running but overloaded and has not yet processed the request.
3. B sent a response, but the packet was lost.
4. The network between A and B is disrupted or partitioned.
5. B is experiencing a long pause due to garbage collection, swapping, VM snapshots, or scheduling.
6. A is slow or paused, preventing it from processing the response on time.
7. The link or an intermediate component such as a proxy or load balancer is having an issue.

From A's perspective, several of the above situations produce the exact same symptom: no response before the timeout. If the system lacks reliable upper bounds on network latency and processing time, A cannot always distinguish a dead B from a slow B.

In an *asynchronous system* model, messages can be delayed arbitrarily long and processes can run arbitrarily slowly. Under that model, no finite timeout can simultaneously guarantee detecting every failure in finite time and never falsely suspecting a live node. Real-world systems must choose trade-offs based on operational assumptions and service objectives.

## 3. Failure detection with timeouts

A simple failure detector can operate in the following sequence:

1. Node A sends a request or probe message to node B.
2. A records the start time and waits for a response.
3. If a response arrives before the deadline, A considers B reachable at that moment.
4. If the deadline expires without a response, A marks B as *suspected*.
5. The system applies an appropriate policy, such as retrying the request, shifting traffic to another node, or gathering more evidence.
6. If B responds later, the system can clear the suspicion state or revise its assessment.

    Node A                                     Node B
      |                                          |
      |---------- Probe / Request -------------->|
      |                                          |
      |             wait for response            |
      |                                          |
      |<------------- Response ------------------|
      |
      | If response arrives before deadline: reachable
      | If deadline expires: suspected

A successful response only proves B was reachable at the moment of response; it does not guarantee B will stay healthy in the future. Conversely, a timeout only creates a suspicion, and that suspicion may need to be updated when new messages arrive.

### Timeouts in request and response

For request-response communication, a timeout typically spans multiple components:

- Time spent waiting to establish a connection or session.
- Time spent sending the request.
- Time the request sits in queues.
- Time spent by the service processing it.
- Time spent sending the response back.
- Time for the caller to receive and process the response.

If an application only sets a timeout for part of the operation, the actual total wait time may be longer than expected. Thus, per-stage timeouts must be distinguished from the overall request deadline.

### Heartbeat

A **heartbeat** is a periodic message sent by a node to signal that it is still alive or reachable. For example, node B sends a heartbeat to monitoring node A every second. If A does not receive a heartbeat within a given window, A can mark B as suspected.

Heartbeats can be dedicated messages or piggybacked onto normal traffic. They help detect node silence, but also have limitations:

- Heartbeats can be lost or delayed even while B is still operating.
- B may send heartbeats successfully while the application service inside B is hung.
- A small heartbeat may get through while large data transfers or another dependency are failing.
- If the system sends heartbeats too frequently, the probing traffic itself can increase load.

Therefore, a heartbeat should reflect the component that actually needs monitoring. If the goal is to check overall serving capability, checking only that the process is alive is insufficient; application-level health checks or representative operation checks are needed.

## 4. Choosing a timeout: fast detection or fewer false suspicions?

Short timeouts help the system react quickly when a node genuinely fails, but easily trigger false suspicions when the network or service is merely temporarily slow. Long timeouts reduce false suspicions but delay failure detection and work rerouting.

| Choice | Benefit | Risk |
|---|---|---|
| Very short timeout | Quickly detects non-responsive situations | Sensitive to jitter, traffic spikes, and network latency |
| Long timeout | Fewer false suspicions under normal latency variations | Slow failure detection and recovery |
| Adaptive timeout | Can track changes in latency | Requires solid statistics, safety bounds, and avoiding learning from prolonged overload |

No single timeout value fits every system. When choosing one, consider:

- The actual response-time distribution, not just the mean.
- Network latency across zones or data centers.
- Load levels and reasonable peak service processing times.
- The *recovery time objective*.
- The acceptable frequency of false suspicions.
- Concurrency levels and the cost of retries.

A starting approach is to measure latency under normal conditions and high load, then pick a timeout with headroom above an appropriate latency percentile (such as p99 or p99.9 depending on goals). However, past percentiles do not guarantee future latency; the system still requires monitoring and tuning.

Timeouts must be considered alongside the time budget of the entire request. If the client waits at most 3 seconds, having every service layer wait 3 seconds can push total time far past the client's deadline.

## 5. False suspicion

**False suspicion** occurs when a failure detector marks a node as down or unreliable while that node is still alive and capable of serving. It is a natural consequence of making decisions from timeouts in environments with uncertain latency.

Example:

1. B is still operating, but its CPU is overloaded.
2. Heartbeats from B are delayed in network queues.
3. A misses the heartbeat before timeout and marks B as suspected.
4. The orchestrator removes B from the serving pool.
5. Shortly afterward, B's heartbeat or response arrives; B never actually stopped.

False suspicion can have significant consequences:

- Traffic shifts to other nodes, overloading them in turn.
- A node is repeatedly removed from and re-added to the cluster, causing membership flapping.
- The system creates unnecessary replicas or executes unneeded failovers.
- If write permissions or leader election are unprotected, two components may both believe they hold coordination authority (*split brain*).
- Simultaneous retries can generate additional load right when the system is degraded.

False suspicion is not just a status display issue. It can turn a temporary slowdown into a widespread outage if the system overreacts.

### Distinguishing suspected state from confirmed failure state

A cautious design can use multiple states:

| State | Meaning | Common action |
|---|---|---|
| Healthy / Alive | Recent evidence shows the node is responsive | Continue using per policy |
| Suspected | Signal missed on time or abnormal signs observed | Increase monitoring, limit new work depending on risk |
| Unreachable | Cannot be reached over the current check path | Shift traffic in a controlled manner, try alternate paths |
| Failed / Removed | Cluster policy decided to remove the node from membership | Perform controlled recovery or rebalancing |

State names and counts vary across systems. What matters is not turning a single timeout into an irreversible decision if the action could cause data loss or split coordination authority.

## 6. Ways to reduce false suspicions

### 6.1. Use metric-based timeouts with headroom

Measure response times across multiple load levels, network zones, and high-latency scenarios. Choose timeouts based on distributions rather than just averages. Update metrics periodically, but prevent prolonged overload periods from causing timeouts to grow without bound.

### 6.2. Confirm across multiple checks

Instead of removing a node after a single timeout, the system can require several consecutive failed checks or wait an extra confirmation period. This reduces the impact of isolated packet loss, though it slows detection of true failures.

Signals can be combined:

- Periodic heartbeats.
- Active probes from one or more other nodes.
- Application-level health checks.
- Connection errors and response times observed on real requests.
- Information from the orchestrator or infrastructure monitoring.

Multiple checks are not truly independent if they all traverse the same network link or intermediate component. Therefore, increasing probe counts does not automatically eliminate all false suspicions.

### 6.3. Use multiple observers

If only node A cannot reach B, the A–B network path might have an isolated fault. If multiple independent nodes all fail to reach B, the evidence that B is experiencing an incident is stronger.

A membership system can exchange suspicion information via gossip. Node A announces that it suspects B; other nodes can probe B from their own network paths and report results. This reduces reliance on a single observer, though stale information, delayed messages, and conflicting observations must still be handled.

### 6.4. Allow suspicion state to be refuted

If a suspected node later sends a valid heartbeat, the system can restore its status. Event ordering and membership versions must be clearly defined so stale messages do not accidentally overwrite newer decisions.

Some systems use an epoch, generation number, or incarnation number. When a node restarts or refreshes its state, its generation number increases. Information tagged with older generations can be ignored to avoid confusing old messages with current state.

### 6.5. Limit actions taken after a timeout

When a timeout occurs, the initial action may simply be to stop sending new requests to that node briefly while continuing to check it. For writes or membership changes, add consensus protocols, leases, fencing tokens, or version checks to prevent two nodes from acting as leader at the same time.

Traffic shifting must also avoid dumping all requests onto one remaining node. Load limits, load balancing, and controlled rejection are needed when remaining capacity is insufficient.

## 7. Adaptive timeouts and phi accrual failure detectors

A fixed timeout may be unsuitable when latency varies by load or time of day. Some systems use an *adaptive failure detector* to evaluate how abnormal a heartbeat silence interval is.

One example is the **phi accrual failure detector**. Rather than simply returning alive or failed, the detector computes a phi value representing suspicion level that rises as time passes without a heartbeat.

Suppose the detector collects intervals between previous heartbeats and estimates a cumulative distribution function F(t). If time Δ has elapsed since the last heartbeat, the suspicion value can be expressed conceptually as:

    phi(Δ) = -log10(1 - F(Δ))

Here F(Δ) represents the probability that a normal heartbeat interval does not exceed Δ under the estimated model. As Δ grows larger relative to the observed distribution, the tail probability 1 - F(Δ) shrinks and phi increases.

The system can choose a phi threshold to decide when to transition to the suspected state. A high threshold makes the detector less sensitive to latency spikes but slower to detect failures; a low threshold reacts faster but increases false suspicions.

Phi accrual does not turn failure detection into a certainty. It only provides a conditional suspicion score based on a statistical model and observed data. If the network changes abruptly or historical data does not represent current conditions, the assessment can still be wrong.

## 8. Retry, backoff, and request safety

After a timeout, a client often considers resending the request. Retries can overcome packet loss or transient errors, but improper retries can overload the system or execute an operation multiple times.

### 8.1. Not every timeout means the request did not run

Suppose a client sends a request to transfer 100,000 VND:

1. The server receives the request and records the transaction successfully.
2. The server sends a success response.
3. The response is lost on the network.
4. The client times out and does not know whether the transaction was recorded.

If the client sends a new request, the server may record the transaction a second time. This is why operations with side effects must be designed to handle retries safely.

### 8.2. Idempotency key

A common approach is for the client to send a unique **idempotency key** for a single business intent. The server stores the result associated with that key. When receiving another request with the same key, the server returns the stored result or recognizes that the request was already processed instead of repeating the side effect.

Example:

    POST /payments
    Idempotency-Key: order-2026-00042

    { "amount": 100000, "currency": "VND" }

The key must be generated and stored in an appropriate scope, with a retention period and rules for handling two concurrent requests carrying the same key. Sending the same key string without the server storing or checking it does not achieve idempotency.

### 8.3. Exponential backoff and jitter

If many clients retry immediately after an outage, they can create a new load spike on the newly recovering service. **Exponential backoff** increases the wait interval after each failure, typically exponentially up to a maximum cap.

For example, the base wait time can grow from 200 ms to 400 ms, 800 ms, and 1,600 ms, stopping at a configured cap. **Jitter** adds randomness to the wait time so clients do not all retry at the exact same moment.

A commonly used full jitter formula:

    delay = random(0, min(cap, base * 2^attempt))

Retries need a limit on attempts, an overall deadline, and error classification. Infinite retries or retrying every error—such as authentication errors or invalid requests—should be avoided. For overload errors, aggressive retries can make things worse.

## 9. Multi-layer deadlines and timeouts

In a multi-service architecture, a request may traverse an API gateway, service A, service B, and a database. If each layer sets an independent timeout without knowing the original request's deadline, total processing time can exceed what the user tolerates.

A **deadline** is the final point in time by which the entire operation must complete. Each layer should use the remaining time until the deadline to decide whether to continue work, wait on dependencies, or retry.

For example, if the original request has a 3-second deadline and A has spent 1 second processing, A only has about 2 seconds left for B and subsequent steps. If B sets its own 3-second timeout, B may keep running after the client has already given up.

We should distinguish:

- **Connection timeout:** maximum time to establish a connection.
- **Read/response timeout:** maximum time to wait for data or a response.
- **Idle timeout:** time a connection remains without activity.
- **Request timeout:** maximum time for a single request.
- **Overall deadline:** time limit for the entire chain of work.

Not all libraries define these timeouts identically. Always verify exact API semantics and propagate deadlines across services when the protocol supports it.

Time measurements within a process should rely on a *monotonic clock* when calculating elapsed intervals. A *wall clock* can be adjusted by NTP synchronization or administrative changes, skewing timestamp subtraction. Deadlines transmitted over the network must be represented and interpreted under a consistent protocol; one should not assume machine clocks are perfectly synchronized.

## 10. Network partitions and split-brain risk

A **network partition** is a situation where the network splits into groups of nodes unable to exchange messages with each other, even though nodes within each group remain operational. The two sides may then form conflicting observations about the state of the same node.

For example, a cluster has three nodes A, B, and C. A cannot reach B, but B can still reach C. A may suspect B has failed, while C still receives heartbeats from B. This is a difference in observability, not necessarily a process failure on B.

If both sides elect a new leader and allow independent writes, the system can fall into **split brain**. When connectivity is restored, the two branches may have conflicting write histories.

To reduce this risk:

- Use a quorum or consensus protocol so only a side with enough votes can make critical decisions.
- Use epochs, terms, or fencing tokens to prevent an old leader from continuing to write after leadership has moved.
- Distinguish an unreachable node from a node confirmed removed from membership.
- Define clear consistency and availability policies during network partitions.

A quorum does not always mean a simple majority; vote counting, member configuration, and membership change handling depend on the protocol. The key principle is never allowing a local timeout to grant exclusive write authority to two sides simultaneously.

## 11. Synthesis example: monitoring a service in a cluster

Suppose a cluster has three nodes running the same service. Each node sends periodic heartbeats to the remaining nodes. If a node does not receive a heartbeat from B within the configured window, it transitions B to the suspected state.

A cautious workflow can proceed as follows:

1. A does not receive a heartbeat from B before the deadline and records a suspicion.
2. A sends additional probes or asks another node whether it can reach B.
3. If C still receives heartbeats from B, the system considers the possibility of an isolated network path fault between A and B.
4. If multiple nodes cannot reach B, the suspicion level rises.
5. The membership protocol or coordinator decides whether to remove B from the serving group according to defined policy.
6. If leader election or write-authority transfer is needed, the system uses quorum and epochs to prevent two leaders from operating simultaneously.
7. When B reconnects, the system checks its incarnation/epoch and synchronizes data before returning B to service.

This workflow separates **detecting anomaly signals** from **making decisions that affect data and coordination authority**. Separating the two gives the system a chance to gather more verification before taking hard-to-reverse actions.

## 12. Common misconceptions

- **A timeout does not prove the process is dead.** It only shows that a response did not arrive before the deadline.
- **Missing a heartbeat does not mean the application service is broken.** Heartbeats may pass while business logic is failing, or heartbeats may be lost while the service still runs.
- **Increasing probe count does not completely eliminate false suspicions.** Probes can share the same faulty network path or intermediary component.
- **Retrying does not guarantee an operation executes only once.** A response can be lost after the side effect has already completed.
- **Per-layer timeouts do not replace an overall deadline.** Layers must coordinate the time budget of the same request.
- **Multiple nodes suspecting a target does not necessarily prove the target node is dead.** Those nodes may sit behind a shared faulty network path or infrastructure layer.
- **False suspicions can trigger secondary outages.** Wrongly removing nodes, simultaneous retries, or unsafe leader elections can degrade the system much more severely.

## 13. Self-check

1. What does a timeout prove, and what does it fail to prove about a remote node?
2. State three reasons why a live node might fail to send a response before timeout.
3. Why can a short timeout speed up failure detection while also increasing false suspicions?
4. How does a heartbeat differ from an application-level health check?
5. What information does a phi accrual failure detector use to raise suspicion levels?
6. Why can retrying a payment request after a timeout create a duplicate transaction?
7. What problems do idempotency keys, exponential backoff, and jitter solve?
8. How can a network partition lead to split brain, and how do quorums or fencing tokens reduce that risk?
9. Why should services in a processing chain share an overall deadline?

When you can answer these questions, you can explain timeouts as suspicion signals rather than absolute proof, choose appropriate failure-detection policies, identify causes of false suspicion, and design safer retries, membership, and coordination mechanisms in distributed systems.
