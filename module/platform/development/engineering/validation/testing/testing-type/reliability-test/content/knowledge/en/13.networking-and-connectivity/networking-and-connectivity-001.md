# Latency, jitter, packet loss, and bandwidth constraints

Network connection quality directly affects a service's responsiveness. A dependency may still be operational yet respond slowly, exhibit fluctuating response times, drop some packets, or have insufficient link bandwidth for the current load. These issues increase latency, timeouts, retries, and backlogs; when multiple components depend on the same network path, degradation can cascade into a widespread incident.

Reliability testing needs to inject and measure each type of degradation individually to understand how the service reacts. This lesson focuses on latency, jitter, packet loss, and bandwidth constraints, while connecting them to disconnections and network partitions. The goal is to build reproducible scenarios, measure from both client and server perspectives, and verify SLIs/SLOs, retries, timeouts, circuit breakers, failover, and data correctness.

## 1. Four network characteristics to distinguish

### 1.1. Latency — transmission and response time

Latency is the time required for data to traverse a transmission path or for an operation to complete. In applications, distinguish between:

- **One-way delay:** the time a packet takes to travel from source to destination. Accurate measurement usually requires clock synchronization between both ends.
- **Round-trip time (RTT):** the time from sending to receiving a response. RTT is usually easier to measure because it only requires a clock at one end.
- **Network latency:** the portion of time caused by transmission and processing across network devices.
- **Application response time:** total application processing time, including network, queue, CPU, dependencies, and serialization.

An API request may take 300 ms even when the RTT between two services is only 20 ms, because the remainder is spent in queues or server-side processing. Conversely, a very lightweight request can still be slow if RTT is high or if it traverses many hops.

Latency is commonly reported using percentiles such as p50, p95, and p99. Averages can hide a small group of very slow requests. For reliability testing, p95/p99 are typically critical because timeouts and poor user experiences concentrate in the tail of the distribution.

### 1.2. Jitter — latency variation

Jitter describes the variation in latency or arrival times between consecutive packets. Exact definitions and calculations depend on the protocol and tooling. In practice, you can track:

- Differences in RTT across consecutive measurements.
- Standard deviation or percentiles of latency within a window.
- Inter-arrival variation between incoming packets.
- Jitter as defined by the media/real-time protocol in use.

Two network paths can both have an average RTT of 40 ms yet behave differently: the first stays steady around 40 ms; the second fluctuates from 10 ms to 200 ms. The second path has high jitter, which can challenge real-time systems, force buffer sizes to grow, or cause request deadlines to be missed unpredictably.

Jitter is especially important for voice, video, gaming, streaming, real-time telemetry, and flows requiring ordered processing. For typical APIs, jitter may manifest as elevated p99 latency even while the median remains stable.

### 1.3. Packet loss — dropped packets

Packet loss occurs when a packet is sent but does not arrive at the destination or is not validly recognized. Causes can include:

- Congestion filling queues on a router, switch, or network interface.
- Physical faults, interference, or poor link quality.
- Incompatible MTU or fragmentation issues.
- A firewall, ACL, or intermediate device dropping packets.
- A network interface or kernel unable to process packets fast enough.
- Route changes or partial network disconnection.

With TCP, packet loss typically triggers retransmission, increasing effective RTT and potentially reducing transmission speed. With UDP, packet loss is usually handled by the application or an upper-layer protocol if needed; otherwise, data may be missing. Therefore, the same packet loss rate can have different impacts depending on the protocol and workload type.

Do not equate packet loss with request error rate. TCP may retransmit successfully so requests still complete, albeit slower. Conversely, a request may fail due to an application timeout even when measured packet loss is low.

### 1.4. Bandwidth — transmission rate limit

Bandwidth is the maximum data transmission capacity of a link under given conditions, typically expressed in bits per second. Throughput is the actual rate of data transmitted; goodput is the rate of useful application data after excluding overhead and retransmissions.

For example, a 100 Mbit/s link does not mean an application always receives 100 Mbit/s of payload. Capacity is shared across multiple flows, protocol overhead, retransmissions, encryption, and other activities. If multiple services share one link, each service's throughput also depends on sharing behavior and congestion control.

When bandwidth is constrained:

- Large transfers take longer.
- Queues on network devices can grow.
- RTT can increase due to queueing (bufferbloat).
- TCP reduces its sending rate when detecting congestion or loss.
- Retries can consume additional bandwidth.
- Small, low-latency flows can be impacted by large transfers.

Bandwidth constraints do not necessarily cause immediate packet loss. A link can hold packets in queues, driving up latency before queues fill and begin dropping packets.

## 2. How network characteristics interact

Latency, jitter, loss, and bandwidth rarely appear in isolation. For example:

1. Bandwidth is constrained while load increases.
2. Queues on network devices lengthen, increasing RTT.
3. Queues fill up, and packets start getting dropped.
4. TCP retransmits and shrinks its congestion window.
5. Throughput drops, transfer times lengthen, and jitter rises.
6. The application hits timeouts, retries requests, and generates new load.

This is an amplification loop: retries increase traffic right when the network already lacks capacity. If multiple layers retry concurrently, a minor network glitch can trigger a retry storm and overload a dependency even after the link has begun recovering.

Disconnection or a network partition is a more severe case: part or all of a network path becomes unavailable. However, partitions can also be asymmetric. Service A may be able to call B while B cannot call A; a zone may reach the database while failing to reach the identity provider. Testing must specify the traffic direction and exact dependencies affected.

## 3. Measuring from the right perspective

### 3.1. Measuring at both client and server

To separate network delay from application processing time, observe both ends:

- The client records request start time, end time, timeout, and outcome.
- The server records request receipt time, processing start, dependency calls, and response send time.
- Network probes measure RTT, loss, and path where possible.
- Telemetry at proxies/load balancers reveals queues, connections, resets, and upstream latency.
- Dependencies record request receipt time and result return time.

Clock synchronization helps correlate events across multiple machines. If adequate synchronization cannot be guaranteed, use RTT or durations measured within the same process to avoid wrong conclusions from skewed timestamps.

### 3.2. Metrics to collect

| Category | Metrics |
|---|---|
| Latency | RTT, one-way delay if reliable, request duration, p50/p95/p99 |
| Jitter | RTT variation, inter-arrival variation, windowed latency distribution |
| Packet | Packet loss, retransmissions, duplicates, out-of-order packets, and connection resets |
| Bandwidth | Link capacity, throughput, goodput, bytes in/out, and utilization |
| Queue | Queue depth, queueing delay, drops, buffer occupancy |
| Transport | TCP handshake time, retransmission timeout, congestion window if available |
| Application | Timeouts, retries, error rate, in-flight requests, and connection pool |
| Dependency | Upstream latency, quota, availability, and errors per endpoint |
| User | Request success rate, completed business operations, and SLO |

Not every environment provides all metrics. Document the measurement source, unit, sampling interval, and limitations. For example, packet loss from an ICMP probe does not necessarily represent application TCP/UDP traffic; a firewall may treat ICMP differently from API traffic.

### 3.3. Separating network delay from server delay

If the client measures a 500 ms request duration while the server processes in 80 ms, the difference may lie in the network, proxy, pre-server queues, or wait time before the server records the request. Add timestamps at gateways and dependencies to break down the path.

Do not subtract timestamps from two different machines unless synchronization error is known. Use trace span durations, RTT, or synchronized timestamps with appropriate accuracy.

## 4. Establishing a baseline before injecting faults

A baseline shows the normal behavior of the network path and application. Before fault injection:

1. Select representative workloads: small/large requests, reads/writes, streaming, or real-time protocols.
2. Record route, zone, instance, dependency, protocol, and payload size.
3. Measure latency p50/p95/p99, RTT, jitter, loss, throughput, and goodput.
4. Record timeouts, retries, connection reuse, and concurrent requests.
5. Verify that load generators are not bottlenecked on CPU, network, or file descriptors.
6. Repeat enough times to understand natural variation over time.

The baseline must be measured over the exact same path planned for fault injection. If normal traffic traverses a load balancer but the test bypasses it, the results will not represent user traffic.

Separate low-load baselines from near-capacity baselines. A link may appear stable at 10 requests/second yet exhibit bufferbloat or loss during large data transfers at high load.

## 5. Designing fault injection for each characteristic

### 5.1. Increasing latency

The goal is to verify how the application reacts when a dependency or network path is slower than normal.

Design:

- Inject fixed delay to test timeouts and deadlines.
- Inject random delay to test latency distributions.
- Slow only one direction if supported by the tool, to test asymmetry.
- Increase latency gradually across multiple levels, holding each level long enough to measure.
- Run both small requests and requests with multiple dependency calls.

Expectations:

- Timeouts are enforced properly at each layer.
- Deadlines propagate down to dependencies and are not arbitrarily reset.
- Workers and connections are not held indefinitely.
- Retries are bounded and use backoff.
- Circuit breakers open when slow calls meet policy thresholds.
- SLIs and fallbacks accurately reflect outcomes.

### 5.2. Increasing jitter

The goal is to test the system when latency fluctuates sharply even if the mean barely rises.

Design:

- Use a delay distribution with clear variance.
- Keep the same average RTT across two runs while changing variance to isolate jitter impact.
- Test timing-sensitive workloads such as streaming or requests with tight deadlines.
- Observe p95/p99 and inter-packet delay.

Expectations:

- Buffers or reordering mechanisms operate within bounds.
- Requests do not time out merely from brief delay spikes if sufficient deadline remains.
- Real-time streams do not accumulate unbounded delay.
- The application detects and reports degraded connection quality.

### 5.3. Injecting packet loss

The goal is to verify retransmission behavior, timeouts, retries, and data integrity when packets are lost.

Design:

- Increase loss from low to high levels.
- Test random loss and burst loss if supported by the tool.
- Separate request-path and response-path loss when needed.
- Test TCP and UDP separately if the system uses both.
- Monitor retransmissions, RTT, goodput, and application errors.

Expectations:

- TCP retransmissions are time-bounded and do not excessively overrun request deadlines.
- UDP or application protocols handle packet loss per contract.
- Messages or transactions are not silently lost.
- Retries do not push call counts beyond budget.
- Once loss is cleared, connections recover and backlogs drain in a controlled manner.

### 5.4. Constraining bandwidth

The goal is to verify the application when the link lacks sufficient capacity for current traffic.

Design:

- Cap bandwidth below baseline traffic load.
- Run small flows and large data transfers concurrently.
- Increase concurrency to observe queueing and fairness.
- Test caps on egress, ingress, or both directions.
- Observe goodput, queues, RTT, and packet drops.

Expectations:

- Large flows do not monopolize full capacity if the system defines priority policies.
- Queues and buffers are bounded.
- Timeouts and backpressure take effect.
- The service sheds load or rejects work appropriately when unable to keep up.
- No retry storm adds further traffic.

### 5.5. Disconnection and network partition

The goal is to test when a path is completely or partially severed.

Design:

- Block connectivity to a target test dependency.
- Cut one traffic direction to create an asymmetric partition.
- Sever existing connections and test new connections separately.
- Break DNS resolution or alter routes in the test environment.
- Restore connectivity after a defined interval.

Expectations:

- Timeouts terminate within bounds.
- Circuit breakers and failovers work properly.
- No split writes occur if the architecture requires a single writer.
- Requests with unknown outcomes are handled via idempotency or reconciliation.
- When the network recovers, connection pools and DNS caches refresh properly.

## 6. Scenario and criteria matrix

| Scenario | Expected impact | Key evidence |
|---|---|---|
| Increased fixed latency | Requests slow down but remain bounded | RTT, p99, timeouts, deadlines |
| Increased jitter | Latency fluctuates, wider tail distribution | RTT variation, p95/p99, inter-arrival |
| Increased packet loss | Retransmissions or protocol-level errors | Loss, retransmissions, resets, goodput |
| Reduced bandwidth | Throughput throttled, queues grow | Link utilization, goodput, queueing delay |
| Burst loss | Consecutive intervals disrupted | Windowed loss, timeouts, and recovery |
| One direction blocked | Asymmetric connectivity | Bidirectional probes, handshake, and responses |
| Dependency disconnected | Breaker opens or failover triggers | Breaker state, dependency calls, RTO |
| Network restored | Traffic returns to steady state | Connection success, queue drain, SLI |

For each run, record the hypothesis, varied parameter, fault level, duration, workload, pass criteria, and stop conditions. Increasing latency, loss, and reducing bandwidth simultaneously makes it difficult to determine which factor caused the result.

## 7. Impact on TCP, UDP, and application protocols

### 7.1. TCP

TCP provides ordered delivery and retransmission mechanisms. When packets are lost, TCP may retransmit, shrink its congestion window, or adjust its sending rate. Consequently:

- Packet loss can reduce throughput even when nominal link bandwidth is unchanged.
- High RTT increases acknowledgment time and can affect throughput.
- Jitter can cause completion times to fluctuate.
- A half-open or blackholed connection may only terminate after a timeout.
- Connection pools may retain unusable connections if health detection is slow.

Testing should observe connection establishment time, data transfer time, and failed-connection detection time.

### 7.2. UDP

UDP does not inherently guarantee retransmission, ordering, or delivery. Applications may build custom mechanisms or tolerate partial data loss. Therefore, criteria must be based on the protocol contract:

- Media streams may mask minor packet loss using concealment.
- Telemetry may tolerate sample loss within limits.
- Business protocols over UDP may require sequence numbers, acknowledgments, and retries.

Do not apply a "every packet must arrive" criterion to every workload. Define acceptable loss thresholds and business impact.

### 7.3. HTTP, RPC, and service-to-service

HTTP/RPC typically runs over TCP or another transport. Applications need an overall request timeout, per-dependency timeouts, retry budgets, idempotency, and circuit breakers.

One request may call multiple dependencies sequentially or in parallel. If calling three dependencies sequentially, total latency can accumulate; if calling in parallel, the request may wait on the slowest dependency. Testing should use traces to identify which dependency dominates p99.

## 8. Bufferbloat, queueing, and capacity limits

When network devices hold too many packets in buffers, packets are not dropped but must wait a long time. This phenomenon is commonly called bufferbloat. It can cause RTT to spike sharply under load even while packet loss remains low.

Signs include:

- RTT is low when idle but spikes sharply during uploads/downloads.
- Throughput remains high, yet small interactive requests become slow.
- Queueing delay rises alongside buffer occupancy.
- Latency drops back down once bulk data transfers finish.

Testing should measure RTT both when idle and when the link is saturated. Do not only evaluate how many Mbit/s of bandwidth are achieved; test the latency of small requests while large flows occupy bandwidth.

Queueing also occurs in application gateways, proxies, and connection pools. Measuring only at the network interface can miss waiting times in upper layers. Traces and queue metrics help distinguish these points.

## 9. Timeouts, retries, circuit breakers, and backpressure

### 9.1. Budgeted timeouts

An overall request has a deadline. Child calls must share the remaining time budget. If each dependency is granted a timeout longer than the overall deadline, the request may keep executing after the caller has already given up.

For example, an API has a 2-second deadline and calls two dependencies sequentially. If the first dependency takes 1.5 seconds, the second dependency should not be given another 2 seconds. Propagate remaining time or an absolute deadline via a reliable mechanism.

### 9.2. Bounded retries

Retries can help overcome brief glitches, but when loss or latency persists, retries generate extra traffic. A policy should include:

- Maximum attempt count.
- Exponential backoff and jitter.
- Per-request or per-service retry budget.
- Retrying only recoverable errors.
- Idempotency for write operations.
- No concurrent retries across multiple layers without accounting for total call amplification.

### 9.3. Circuit breakers and backpressure

A circuit breaker blocks calls to a dependency when error rates or slow-call rates reach a threshold. Backpressure asks upstream callers to slow down or wait when downstream lacks capacity. Load shedding rejects excess work that cannot be handled safely.

During network fault injection, verify all three mechanisms:

- Does the breaker open properly when the dependency is slow or disconnected?
- Does upstream slow down or receive rejection responses?
- Are queues bounded rather than growing indefinitely?
- After the network recovers, do probing and admission reopen gradually?

## 10. Workflow for executing a network testing campaign

**Step 1 — Define the objective.** Select the dependency, workload type, SLIs/SLOs, and network characteristics to test. Decide whether to test API requests, streams, transactions, or failover.

**Step 2 — Map the path.** Document clients, proxies, load balancers, gateways, services, dependencies, DNS, routes, and zones. Identify request/response directions and fault injection points.

**Step 3 — Establish a baseline.** Measure RTT, latency percentiles, jitter, loss, throughput/goodput, queues, and application errors at representative load levels.

**Step 4 — Select a single fault variable.** Increase latency, jitter, packet loss, or cap bandwidth one run at a time. If testing a partition, specify direction and affected endpoints.

**Step 5 — Ramp levels carefully.** Start mild, increase gradually, and hold each level long enough to measure. Do not exceed defined stop conditions.

**Step 6 — Observe reactions.** Correlate network metrics with request success, p95/p99, timeouts, retries, breakers, queues, and resources.

**Step 7 — Verify data.** Reconcile write requests, messages, transactions, and unknown states. Verify retries do not cause duplicate side effects.

**Step 8 — Clear the fault and confirm recovery.** Check the link, new connections, DNS, breakers, queue drain, and post-recovery SLIs.

**Step 9 — Report.** Document fault configuration, scope, duration, results, limitations, and evidence. Clearly state what was verified and what remains untested.

## 11. Example: API calling an inventory service over a degraded network

An order API calls an inventory service to reserve stock. Baseline:

- RTT between the two services: 15 ms.
- Inventory response p99: 90 ms.
- API request p99: 180 ms.
- Success rate: 99.95%.
- Dependency timeout: 800 ms.
- Maximum retries: once for recoverable errors.

Experiment A: add 250 ms latency in each direction. RTT increases by roughly 500 ms plus processing time; API p99 approaches the deadline. Verify overall timeouts do not exceed budget and requests do not hold workers too long.

Experiment B: add jitter with variable delay. Average RTT may remain acceptable while p99 spikes sharply. Check percentiles rather than averages alone; identify which requests miss deadlines.

Experiment C: 2% packet loss on the test path. TCP retransmissions may slow responses without immediately producing HTTP errors. Monitor retransmissions, RTT, goodput, and application timeouts.

Experiment D: cap bandwidth below total traffic. A bulk data sync job can slow down inventory reservation requests. Check queueing delay, fairness, and prioritization of transactional flows.

Experiment E: completely block connectivity to inventory. The breaker should open once the threshold is reached; new requests must fail fast or take a business-approved fallback. Never auto-confirm a reservation if inventory has not confirmed it.

After each run, restore the network, verify the breaker transitions HALF-OPEN then CLOSED per policy, queues drain, and reservation states are reconciled. A timed-out reservation may have been created in inventory with the response lost; query by idempotency key before resending a reservation request.

## 12. Stop conditions and safety during fault injection

Before injecting faults:

- Use only designated test environments and endpoints.
- Scope faults by workload, namespace, proxy, or route.
- Document how to remove the fault and automatic expiration times.
- Set maximum load, duration, and degradation limits.
- Have an operator monitor SLIs and stand ready to abort.
- Ensure test data causes no out-of-scope side effects.

Stop the test if:

- The fault accidentally impacts out-of-scope systems.
- Error rates or latency exceed abort thresholds.
- Resources or queues grow uncontrollably.
- The fault injection tool or management channel loses control.
- Test data exhibits severe corruption or anomalies.
- The scheduled test duration expires.

After stopping, remove the fault and verify from the service under test itself that the network path works again. Do not assume disabling a rule means all stale connections, DNS caches, or routes have refreshed.

## 13. Report checklist

| Category | Verification question |
|---|---|
| Scope | Are client, service, dependency, route, zone, and protocol clearly documented? |
| Baseline | Were RTT, p95/p99 latency, jitter, loss, throughput, and goodput measured? |
| Fault | Which fault type, level, direction, and duration were injected? |
| Network evidence | Are packet loss, retransmission, queue, bandwidth, and connection metrics captured? |
| Application evidence | Are timeouts, retries, error rates, in-flight counts, and dependency latency captured? |
| SLI/SLO | Did request success, latency, and business operations meet targets? |
| Resilience | Did timeouts, retries, breakers, backpressure, load shedding, and failover work properly? |
| Data correctness | Were unknown-outcome requests, messages, and transactions reconciled? |
| Recovery | Was the fault removed; did connections, DNS, queues, and SLIs stabilize? |
| Limitations | Did any load generator, probe, telemetry, or environment limits skew results? |
| Evidence | Were timestamps, request IDs, experiment ID, fault config, and results saved? |

## 14. Conclusion template

**Objective:** [network characteristic, dependency, and SLIs/SLOs to verify].

**Path and workload:** [client, proxy, service, dependency, protocol, payload, and load level].

**Baseline:** [RTT, p50/p95/p99, jitter, packet loss, throughput/goodput, and queues].

**Fault injection:** [latency/jitter/loss/bandwidth/partition, level, direction, scope, and duration].

**Application response:** [timeouts, retries, breakers, backpressure, shedding, failover, and SLIs].

**Data correctness:** [confirmed transactions, unknown states, messages, and reconciliation].

**Recovery:** [fault removal timestamp, connection recovery, queue drain, and stabilized SLIs].

**Limitations and conclusion:** [what was proven, what was untested, measurement skew, and next steps].

## 15. Key takeaways

Latency measures time; jitter measures variation in time; packet loss measures the fraction of packets not reaching the destination; bandwidth describes maximum transmission capacity. They interact with queueing, congestion, retransmissions, timeouts, and retries, so they must be tested individually before combining them.

A reliable network test requires a baseline, a clear path, scoped fault injection, measurements at both client and server, and evidence of application and data behavior. Evaluation cannot rely solely on packet metrics: you must prove SLIs/SLOs, timeouts, retries, circuit breakers, failover, and recovery all perform as designed. After clearing the fault, confirm that connections, backlogs, and business state have returned to a safe state.
