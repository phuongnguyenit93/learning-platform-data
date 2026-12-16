# Active-Passive or Active-Active Models Requiring Verification

Failover is the process of shifting a service to a standby component when the currently serving component fails or stops meeting criteria. Two common models are active-passive and active-active. Both aim to maintain service during faults, but their traffic distribution, state management, data synchronization, and handling of old nodes differ. Therefore, testing cannot simply confirm that a standby node came up. It must prove that roles transferred properly, data remains valid, two sides did not write concurrently by mistake, and the service met its recovery objectives.

In reliability testing, a failover model must be evaluated with measurable evidence: trigger conditions, detection time, traffic shift time, RTO, RPO, in-incident SLI/SLO, data consistency, and ability to return to normal operating state. This lesson presents what needs verification in both models, common pitfalls, and how to build test scenarios.

## 1. How Do the Two Failover Models Work?

### 1.1. Active-passive

In an active-passive model, one component or group of active components handles primary traffic. The passive component is maintained in a standby state, synchronizing data or configuration as needed, and only assumes the serving role when the system decides to switch.

Basic flow: Client → Traffic router → Active node → Data store. The passive node receives replicated data or standby state. When active fails, the router shifts traffic only after passive is promoted and granted serving authority.

The passive node can be at one of three readiness levels:

- **Hot standby:** processes are already running, data is updated near real time, and it can receive traffic quickly.
- **Warm standby:** part of the service is ready, though additional time is needed to start up, warm caches, or catch up on data.
- **Cold standby:** resources or processes are provisioned only when an incident occurs, typically yielding a longer recovery time.

These variants differ in cost and RTO. Hot standby usually shortens switchover time but requires continuous resources and reliable synchronization. Cold standby saves resources, yet startup and recovery time can be lengthy.

What must be verified:

- At any time, only the valid entity is permitted to write or coordinate transactions.
- The passive node has sufficiently fresh data and compatible configuration to take over.
- Failure detection does not fail over due to a single transient signal.
- The traffic router or discovery mechanism updates destinations within the allowed time.
- The old node is prevented from writing after losing active authority.
- During failback, data and roles are synchronized before shifting traffic back.

### 1.2. Active-active

In an active-active model, multiple nodes or zones process traffic concurrently. The router distributes requests across active components; when one component fails, the remaining ones continue serving and absorb additional load.

Basic flow: Client → Load balancer → Active node A and Active node B → Shared or replicated data. When A fails, the router removes A and distributes requests to B and remaining healthy nodes.

Active-active can increase serving capacity and reduce single-node dependency, but requires solving concurrency issues:

- Two nodes may update the same record or business entity.
- Retried requests may hit a different node than the original request.
- Asynchronously replicated data may temporarily differ across zones.
- A node disconnected from the rest may still believe it is active.
- When one node is lost, load shifting to remaining nodes may exceed reserve capacity.

What must be verified:

- Every node can serve correctly according to the system's consistency contract.
- Traffic distribution and failed-node eviction rules work properly.
- Concurrent writes are resolved according to a clear policy.
- Retries and duplicate requests do not create duplicate side effects.
- The system properly handles network partitions or loss of connectivity between nodes.
- Remaining capacity can handle the load after losing a node or zone.

### 1.3. Comparing Verification Scope

| Aspect | Active-passive | Active-active |
|---|---|---|
| Normal traffic distribution | Primarily to active | Split across multiple nodes |
| Standby role | Passive waits to take over | Remaining nodes continue serving |
| Role transition | Detect fault, grant active authority, and shift traffic | Remove failed node, redistribute traffic, and handle in-flight state |
| Data synchronization | Passive must catch up to required level before taking role | Nodes handle concurrent state and tolerate replication lag |
| Prominent risks | Old active and new passive both write; passive not fresh enough | Split-brain, conflicts, load surge, and data divergence |
| Capacity check | Does passive have enough resources when taking full load? | Can remaining nodes withstand load after losing part of the cluster? |
| Failback | Sync old node then transfer role in controlled manner | Rejoin node to cluster without unexpected rebalance or conflicts |
| Key evidence | Single write authority, replication lag, role switch duration | Consistency, conflict resolution, quorum, capacity, and traffic distribution |

Neither model automatically guarantees higher reliability across all architectures. The right choice depends on latency requirements, consistency, load capacity, geography, cost, and operational complexity. Testing must adhere to the actual design and service commitments.

## 2. Failover Mechanism Components Requiring Verification

### 2.1. Health Checks and Failure Detection

Health checks can inspect:

- **Liveness:** is the process alive and able to keep running?
- **Readiness:** is the instance ready to accept traffic?
- **Dependency health:** are essential dependencies responding?
- **End-to-end health:** can a representative operation complete from start to finish?

A live process is not necessarily capable of serving requests. Conversely, a secondary dependency failing does not always mean the entire instance should be removed from traffic. Distinguish local faults, dependency faults, and faults that genuinely prevent the service from responding.

Testing must verify whether probes accurately detect failure conditions, whether timeouts and failure counts are appropriate, whether a brief latency spike removes a node prematurely, whether probes themselves add significant load, and that nodes only re-enter traffic after readiness meets criteria.

### 2.2. Failure Detector, Quorum, and Decision Authority

In a distributed cluster, a node receiving no response from another cannot always tell whether the other has crashed or is merely disconnected. Failure detectors typically rely on heartbeats, timeouts, thresholds, and other signals. Too short a timeout creates false failovers; too long a timeout prolongs outages.

Some architectures use quorum or consensus to decide roles and ensure only one group holds write authority. Quorum is the number of votes or members required to make a decision. Verification items include:

- The cluster still reaches quorum under supported node-loss scenarios.
- A network partition lacking quorum stops accepting writes if the design requires halting writes to protect consistency.
- Leader election decisions are unique per term/epoch or equivalent mechanism.
- A newly restarted member does not use stale role state.
- Quorum restoration does not produce two leaders or out-of-order replay.

Quorum does not automatically imply all data types have been durably replicated. Understand the commit and replication policies of each data system separately.

### 2.3. Fencing and Preventing the Old Node from Continuing to Write

A major risk is that the old node is deemed failed by the orchestrator yet can still reach storage or dependencies. If the new node assumes the active role while the old node still writes, the two sides can cause split-brain.

Fencing is the mechanism that prevents an entity that lost authority from continuing to affect shared resources. Implementations may use leases, monotonically increasing fencing tokens, epochs, distributed locks, or storage-enforced access control. Verify that the write destination actually rejects old tokens; merely updating state in the control plane is insufficient if the data plane still accepts writes.

For example, node A holds epoch 41. On role switch, node B receives epoch 42. Storage or the write layer only accepts operations with the current epoch; late operations from A with epoch 41 are rejected. Test both when A loses connectivity and when it later resumes and attempts to write with old credentials.

### 2.4. Replication and Data Lag

Replication can be synchronous or asynchronous. With synchronous replication, writes may wait for multiple replicas to acknowledge, increasing latency while reducing the risk of losing confirmed data per policy. With asynchronous replication, writes may complete before replicas receive data; premature failover can lose recent writes.

Metrics to monitor:

- Replication lag by time and by record/byte count.
- Sent, received, and applied log positions.
- Number of transactions awaiting replication.
- Sync conflict or retry rates.
- Catch-up time after a node returns.
- Latest acknowledged and recoverable data point.

Zero replication lag at one instant does not prove every transaction is safe across all failures. Clarify what client acknowledgment means regarding where data is persisted and how many replicas must confirm.

### 2.5. Routing, Service Discovery, and Connection Draining

After fault detection, traffic must shift to serving nodes. Check:

- Load balancer, DNS, service discovery, or client-side routing updates endpoints on time.
- Old connection pools close or reconnect appropriately.
- In-flight requests complete, retry, or fail per policy.
- New nodes do not receive traffic before they are ready.
- DNS cache, keep-alive, and connection reuse do not keep traffic on removed nodes.
- Connection draining has a time limit and does not lose in-flight writes.

Do not measure only control plane update times. Measure from the client perspective: which requests still hit the old node, which succeed on the new node, and how long until the error rate returns to threshold.

## 3. Invariants to Define Before Testing Failover

Before injecting faults, explicitly write down what the system must preserve. For example:

- Only one leader or entity holds write authority per shard/resource at a time, if the architecture requires a single-writer.
- No confirmed successful request is lost beyond RPO.
- No transaction or side effect is executed twice due to retries or node switching.
- Every serving node enforces the same authentication, authorization, and validation rules.
- Post-failover data satisfies constraints and is reconcilable.
- Traffic is sent only to nodes that pass readiness.
- After failback, a returning node does not overwrite newer data or improperly replay old events.
- The service meets SLI/SLO again within the defined recovery window.

Separate:

- **Safety:** no split-brain, duplicate writes, data loss beyond commitments, or invalid state.
- **Liveness:** the system detects faults, shifts traffic, drains backlogs, and resumes serving within allowed time.

A model may prioritize safety by halting writes when ownership is uncertain. That behavior may be correct by design, though it must be reflected in SLIs and RTO. Conversely, continuing to accept writes on both sides to preserve availability increases conflict risk. Testing must evaluate against the published consistency contract.

## 4. Test Scenarios for Active-Passive

### 4.1. Verifying Standby Readiness

Before injecting a fault, verify the passive node:

- Is started and in the designed standby state.
- Runs compatible application versions, schemas, secrets, and configuration.
- Has received data up to the required position; replication lag is within threshold.
- Has sufficient CPU, memory, connections, and storage for expected load.
- Receives no business traffic if the design requires passive standby to remain idle.
- Has an independent health signal indicating readiness to assume the role.

A passive node running for a long time without updates or checks can become an outdated replica. Include periodic readiness checks and verify actual ability to receive traffic.

### 4.2. Failover When Active Stops

Basic scenario:

1. Generate representative load and record request IDs along with initial data state.
2. Confirm active is serving, passive is in standby, and replication lag is recorded.
3. Stop active via a selected fault type, such as process termination or network isolation.
4. Record timestamps for fault detection, failover decision, active authority grant, and routing change.
5. Confirm passive achieves readiness and receives traffic.
6. Monitor success rate, p95/p99, throughput, retries, and queues throughout the process.
7. Reconcile transactions confirmed right before the incident and in-flight transactions.
8. Verify the old active cannot continue writing when restarted or reconnected.

Do not collapse all milestones into a single failover duration number. Record detection time, decision time, promotion time, routing update time, and time for service to meet criteria separately. This breakdown reveals which phase consumes RTO.

### 4.3. Failback Testing

Failback returns the service to the preferred topology or node after the incident is resolved. Failback carries risk if the old node has not caught up or still retains stale authority state.

Before shifting traffic:

- Sync data from the currently active node to the node preparing to reclaim the role.
- Verify replication lag and data integrity.
- Start or inspect the old node in a state without write authority.
- Execute controlled role transfer and fence the old authority.
- Shift traffic gradually if supported by the architecture.
- Monitor SLIs, queues, and replication during the shift.
- Reconcile data post-failback and verify no unintended event replay occurred.

Do not fail back just because the old node is online. The node must catch up on state, reach readiness, and hold valid authority per the orchestration mechanism.

## 5. Test Scenarios for Active-Active

### 5.1. Load Distribution and Capacity on Node Loss

Under normal conditions, record request ratios and resource usage per node. Generate representative load including routes or request types with varying costs. Then remove one node from traffic and verify:

- Load balancer stops sending new requests to the failed node.
- Remaining nodes receive traffic per distribution policy.
- No node exceeds resource thresholds or triggers cascading failure.
- p95/p99 and error rate stay within target or recover within limits.
- When the node returns, rebalancing does not create excessive spikes.

Do not merely check that remaining nodes accept traffic. Calculate reserve capacity. If each node runs at 70% CPU when both serve, a single remaining node may lack capacity for full load. Tests should run at normal load, peak load, and expected post-loss levels.

### 5.2. Concurrent Writes and Conflicts

Active-active often allows multiple nodes to process writes. Define rules when two nodes update the same entity:

- Single-writer per key or shard.
- Optimistic concurrency via version/ETag.
- Pessimistic locks or transactions at storage.
- Conflict-free data types or defined merge rules.
- Last-write-wins based on timestamps, if accepted by business logic and clocks are controlled.

No single conflict strategy fits all data. Last-write-wins may be acceptable for display states, yet could lose a credit/debit if applied directly to an account balance. For financial or inventory domains, model updates with transactions, events, or additive operations and verify invariants.

Scenarios must create concurrent updates to the same business key from multiple nodes, then check versions, ordering, application counts, and final outcomes. Include cases where a timed-out request is retried on another node.

### 5.3. Network Partition and Split-Brain

A network partition occurs when nodes or zones cannot communicate with each other, even though each side may remain running. One side may consider the other dead; if both continue accepting writes without authority control, data can diverge.

Scenarios must verify:

- The side with quorum continues as designed.
- The side without write authority is prevented from creating unmergeable changes.
- Fencing tokens or epochs block the old node from writing after authority shifts.
- When the network heals, data reconciles per defined rules.
- No events or side effects are applied twice during merging.

If the architecture permits writes on both sides during a partition, conflict resolution rules must be clearly defined and tested with representative business data. Checking only that both nodes eventually come back online is insufficient.

### 5.4. Rolling Restarts and Returning Nodes

Test each node leaving and rejoining the cluster while other nodes continue serving. Verify readiness, schema version, replication catch-up, rebalancing, cache warm-up, and connection pools. An old node must not receive traffic or write data before catching up and meeting cluster join criteria.

## 6. Data and Replication Verification

### 6.1. Distinguishing RPO from Replication Lag

RPO is the maximum acceptable data loss, usually expressed as a time window. Replication lag is the delay of a replica relative to the source. The two quantities are related but not identical.

A system with 3 seconds of replication lag does not necessarily lose exactly 3 seconds of data on failover; the outcome depends on acknowledgments, commit points, log positions, open transactions, and promotion method. Conversely, zero replication lag at one measurement does not prove no writes are lost in a different partition scenario.

To verify RPO:

1. Generate transactions with unique IDs and timestamps.
2. Record which transactions received client success acknowledgments.
3. Inject an incident at a controlled point.
4. Promote or fail over to a remaining node per actual procedure.
5. Query the authoritative data source after recovery.
6. Compare confirmed transactions against surviving transactions.
7. Record the lost data window, unresolved transactions, and handling steps.

Do not infer RPO solely from replication dashboards. Reconcile business transactions.

### 6.2. Consistency Checks

Select invariants appropriate for the domain:

- No records reference non-existent entities.
- Total quantities or balances are conserved per business rules.
- One business key does not create unintended duplicate entities.
- Versions do not regress or get overwritten by stale data.
- Applied events are not applied a second time.
- Read-after-write satisfies the committed consistency level.
- Data eventually converges within allowed time if eventual consistency is used.

With eventual consistency, immediate equality across all replicas is not required. Define maximum convergence time, read behavior before convergence, and behavior under new writes. Testing must confirm proper convergence without losing valid updates.

### 6.3. In-Flight Data Checks

When failover occurs, some requests may have been received without returning results. Classify requests not yet written, requests inside a transaction, requests committed whose response missed the client, requests already acknowledged, and messages published but unacknowledged by consumers.

Each group needs distinct retry/replay rules. Use request IDs, idempotency keys, transaction IDs, and event IDs for reconciliation. A retry must not create a second side effect if the initial operation already committed.

## 7. Measuring RTO, SLI, and SLO During Failover

### 7.1. Breaking Down RTO into Milestones

RTO is the service recovery time objective after disruption. For meaningful measurement, clearly define start and end points:

| Milestone | Meaning |
|---|---|
| t0 | Incident starts as defined by the scenario |
| t1 | System detects or health check reports failure |
| t2 | Orchestrator decides to switch |
| t3 | New node/region is granted role or becomes ready |
| t4 | Routing starts sending traffic to the new target |
| t5 | Service meets defined serving criteria again |

Detection time is t1 - t0; decision time is t2 - t1; promotion time is t3 - t2; routing update time is t4 - t3; service stabilization time is t5 - t4. RTO should be measured up to t5, not merely when the new process starts or an endpoint starts returning HTTP 200.

Criteria for t5 may require request success rate, latency, throughput, queues, and data checks to meet thresholds within a stabilization window. Define that window before testing.

### 7.2. SLI/SLO During Switchover

Track request success rate over time, p50/p95/p99 latency, throughput, in-flight request count, timeouts, retries, errors by type, queue depth, time to drain backlog, replication lag, data state, ready node count, and resource utilization.

A failover result may meet RTO yet significantly impact SLO if error rates are high during transition. Report both recovery time and total SLI/error budget impact over the measurement window.

### 7.3. Measuring RPO Using Confirmed Data

RPO must be based on transactions confirmed prior to the incident and data state after recovery. Record the timestamp of the latest surviving confirmed transaction; confirmed transactions no longer present; unconfirmed transactions that may have committed; replayed or reprocessed transactions; and reconciliation outcomes.

Distinguish client-acknowledged data from data merely sent by the application to storage. This is essential for evaluating durability commitments.

## 8. Failover Does Not End When Traffic Shifts

After switchover, the system may still need to process backlogs, retries, replica sync, cache warming, and background task recovery. A new node receiving traffic without sufficient data or connections may serve slowly and generate further errors.

Post-failover checks:

- Do queues and backlogs drop back to normal levels?
- Do retries stop increasing without triggering a retry storm?
- Do replicas catch up and does data converge?
- Does cache warming cause stampedes or load spikes?
- Do background tasks resume from correct checkpoints?
- Is a returning failed node synced before rejoining?
- Do alerts and dashboards reflect the new topology?
- Is failback executed via a separate procedure with rollback capability?

Distinguish **service recovery** from **system stabilization**. Service recovery is when the service meets serving criteria; stabilization is when backlogs, replication, resources, and related tasks also return to expected operating ranges. Depending on SLOs and architecture, the two milestones may differ and both should be reported.

## 9. Example: Two-Region Order Service

Suppose an order system is deployed across two regions. In active-passive, region A receives traffic while region B holds a data replica awaiting promotion. In active-active, both A and B receive traffic, data replicates asynchronously, and requests can route to either region.

General test scenario:

1. Generate representative read/write load, attaching unique IDs to each order and payment.
2. Record baseline SLIs, throughput, resources, replication lag, and node status.
3. Inject a disconnect fault between one region and remaining components.
4. Observe health checks, quorum, fencing, and routing.
5. Confirm new requests are processed per the designed model.
6. Resend timed-out requests using the same idempotency keys.
7. Restore connectivity, check replication catch-up and reconciliation.
8. Reconcile orders, payments, events, and consumer states.

For active-passive, verify region B is promoted only with valid authority and region A cannot continue writing. Measure replication lag at promotion, surviving confirmed transactions, and time until the service reaches target SLIs. When A returns, A must catch up to B before assuming roles or traffic.

For active-active, verify each region can serve the load when the other is lost. If both write to an order or update inventory concurrently, verify conflict rules and business invariants. During a partition, the side without write authority must follow the consistency policy; if the system allows writes on both sides, test merge/reconciliation and side effects.

Suppose the RTO objective is 120 seconds and RPO is 30 seconds. If traffic shifts after 70 seconds yet p99 and success rate only return to threshold after 150 seconds, RTO fails against serving criteria. If the system meets SLIs after 90 seconds yet one confirmed transaction is lost, RTO passes while RPO or safety invariants fail. Both results must be reported separately.

## 10. Common Design and Testing Mistakes

- **Checking only that processes are alive:** processes can be alive yet accept no traffic or lack data access.
- **Checking only that routing changed targets:** fails to verify the new node has valid data and write authority.
- **Not testing the old node returning:** the old node may write using stale state or leases.
- **Not testing network partitions:** process-stop tests do not uncover split-brain.
- **Not measuring post-loss load:** the system may fail over properly yet overload remaining nodes.
- **Looking only at average replication lag:** data loss at incident time can be masked by aggregate metrics.
- **Not retrying in-flight requests:** committed transactions with lost responses can trigger duplicate side effects.
- **Not testing failback:** returning to the initial topology can overwrite new data or cause a second outage.
- **Confusing RTO with startup time:** an answering endpoint does not equal stable service delivery.
- **Skipping business reconciliation:** healthy nodes and green dashboards do not prove orders, balances, or messages are correct.

## 11. Checklist for Failover Reports

| Group | Items to verify |
|---|---|
| Model | Active-passive or active-active; hot/warm/cold standby; topology and regions |
| Failure detection | Health checks, heartbeats, timeouts, thresholds, and transition decisions |
| Write authority | Leader/epoch/lease, quorum, fencing, and old-node behavior |
| Replication | Sync/async mode, lag, commit acknowledgment, and catch-up |
| Routing | Load balancer, service discovery, DNS, connection draining, and readiness |
| Capacity | Normal load, peak load, and load upon node/region loss |
| Data correctness | Lost/duplicate transactions, conflicts, versions, events, checkpoints, and reconciliation |
| SLI/SLO | Error rate, latency, throughput, queues, and error budget impact |
| RTO | Milestone t0 to when the service meets defined stability criteria |
| RPO | Surviving confirmed transactions and lost data window |
| Failback | Sync, fencing, role transfer, routing, and post-switch checks |
| Evidence | Timestamps, request IDs, event IDs, node/region IDs, logs, metrics, and traces |

## 12. Conclusion Template

**Model and scope:** [active-passive/active-active, topology, versions, load, and dependencies].

**Injected incident:** [fault type, affected components, start time, and confirmation evidence].

**Transition:** [detection, decision, promotion/node removal, routing, and readiness].

**Data:** [replication lag, confirmed transactions, lost/duplicate transactions, conflicts, and reconciliation].

**Service outcomes:** [SLI/SLO, error rate, p95/p99, throughput, queues, and post-failover capacity].

**RTO/RPO:** [milestone measurement definitions, actual results, and targets].

**Failback and stabilization:** [old node catch-up, write authority, backlog, caches, and post-switch state].

**Conclusion:** [invariants passed/failed, scenario limitations, and follow-up testing].

Conclusions must stay tied to the tested situation. "Active-active works" does not mean all network partitions are safe; "passive promoted" does not prove the latest data was preserved; "traffic shifted" does not prove SLO and RTO were met.

## 13. Key Takeaways

Active-passive must prove standby readiness, single active authority, sufficiently fresh replication, proper routing shift, and old-node fencing. Active-active must prove nodes serve properly together, handle concurrent writes and conflicts per policy, maintain quorum or partition rules, and retain enough capacity when losing part of the cluster.

For both models, test failure detection, routing, replication, in-flight data, retry/idempotency, failback, and post-recovery state. RTO must be measured until the service meets defined serving criteria; RPO must be reconciled with confirmed transactions. Only when safety, liveness, SLI/SLO, and data are all verified in a specific scenario do results serve as valid evidence of failover capability.