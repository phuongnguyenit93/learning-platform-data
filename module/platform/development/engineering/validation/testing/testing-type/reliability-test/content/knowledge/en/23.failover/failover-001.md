# Failover, Failback, and the Role of Each Process

In a distributed system, a component or an infrastructure zone may stop operating while users still need to continue using the service. Failover is the process of shifting workload from a failing component to a standby component capable of serving. Once the preferred component or zone has been recovered, failback is the process of shifting workload and processing authority back to the preferred location according to a controlled plan.

The two processes are related but address different points in time. Failover focuses on maintaining service when the current execution path no longer meets requirements. Failback focuses on returning the system to its desired operational state after the incident has been resolved, while preserving data generated during standby operation. Failback is not simply reversing the failover steps: during standby operation, data may have changed, replication may be running in the opposite direction, and the original component may not yet be safe to receive traffic again.

Reliability testing needs to verify both processes. A fast failover that creates split-brain or loses confirmed transactions is a failure. A successful failover followed by a failback that loses new updates or causes a prolonged outage also does not prove comprehensive resilience. This lesson presents the objectives, roles, data mechanisms, transition sequence, test scenarios, and evidence required to evaluate failover and failback against SLI/SLO, RTO, and RPO.

## 1. Distinguishing Failover and Failback

| Aspect | Failover | Failback |
|---|---|---|
| Timing | When the currently serving component/zone fails or stops meeting criteria | After the preferred component/zone has been repaired and verified |
| Shift direction | From the current primary/active to a standby/secondary or a zone still capable of serving | From the active standby location back to the preferred location or chosen operational configuration |
| Objective | Maintain or restore service during an incident | Restore the desired topology and operational roles |
| Key risks | Slow transition, wrong promotion, split-brain, missing data, or misrouting | Incomplete reverse sync, concurrent writes, premature traffic shift, second outage |
| Exit criteria | Service on the failover target meets serving criteria | Failback target is synchronized, safely takes write authority, and SLIs are stable |
| Evidence | Timeline of detection, fencing, promotion, routing, and post-switch data | Replication catch-up, data checks, authority transfer, routing, and post-checks |

For example, an ordering service runs in zone A with a replica in zone B. When zone A can no longer serve, the system transfers write authority and traffic to B: that is failover. After A is recovered, new data on B must be synchronized back to A and processing authority transferred back according to plan: that is failback.

It is possible to choose to keep B as the long-term primary zone after an incident. In that case, the service has failed over successfully without performing failback. This can be a valid operational decision if zone B meets requirements and the topology change plan is approved. Returning to the original zone should not be treated as a mandatory condition in every architecture.

## 2. Role of Each Process in the Incident Lifecycle

A lifecycle may consist of the following stages:

1. Normal operation with primary and standby according to the defined topology.
2. Fault or degradation beyond threshold detected.
3. Scope assessed and decision made on whether to fail over.
4. Failing component prevented from continuing to write or serve traffic (fencing).
5. Standby target promoted and data and dependencies verified.
6. Traffic shifted and core functionality confirmed working.
7. Operation maintained on the failover target while monitoring and resolving root cause.
8. Preferred location recovered and data synchronized back to it.
9. Controlled failback executed if returning is decided.
10. Post-transition monitoring and topology stability confirmed.

~~~mermaid
flowchart TD
    A[Normal operation] --> B[Incident detected]
    B --> C{Failover conditions met?}
    C -->|No| D[Mitigate at current location]
    D --> B
    C -->|Yes| E[Fence failed primary]
    E --> F[Promote standby]
    F --> G[Verify data and dependencies]
    G --> H[Shift traffic]
    H --> I[Serve at failover target]
    I --> J[Recover preferred location]
    J --> K[Sync data to preferred location]
    K --> L{Eligible for failback?}
    L -->|Not yet| I
    L -->|Eligible| M[Controlled authority and traffic shift]
    M --> N[Post-check and confirm stability]
~~~

The diagram is a conceptual model. Some systems automate many steps; others require operator approval. Whether automated or manual, each step must have entry conditions, success criteria, timeouts, and evidence.

## 3. Roles in a Failover Topology

The terms primary, standby, active, and passive describe roles at a given point in time; they are not necessarily fixed server names.

| Role | Responsibility | What to verify |
|---|---|---|
| Primary/active | Receives main workload, usually holds write or coordination authority | Currently the valid owner and able to serve |
| Standby/secondary | Maintains readiness to take over if primary fails | Data is sufficiently fresh, configuration compatible, sufficient capacity |
| Witness/quorum member | Assists membership/leadership decisions in some architectures | Does not make conflicting promotion decisions during disconnect |
| Load balancer/DNS/router | Routes clients to the active target | Does not send traffic to a fenced or unready node |
| Replication channel | Propagates changes between replicas | Lag, sync errors, and catch-up capability are observed |
| Control plane/orchestrator | Coordinates health, election, promotion, or routing | Coordination state is consistent and does not create loops |
| Application/client | Reconnects, retries, and handles ambiguous outcomes | Safe retries, reasonable timeouts, and no duplicate side effects |

A node may hold the primary role for one shard and standby for another. In active-active, multiple nodes may serve traffic concurrently, yet each piece of data or partition still requires clear ownership rules. Therefore, write authority must not be inferred solely from node names or process status.

## 4. Common Deployment Models

### 4.1. Active-passive

One component serves primary traffic; the standby component synchronizes data or maintains readiness to take over. On failover, the standby is promoted and takes the workload.

The advantage is relatively clear ownership and transition paths. Risks include insufficient standby capacity, lagging data, configuration drift from primary, or an untested promotion procedure.

### 4.2. Active-active

Multiple components serve traffic concurrently. Failover may mean shifting traffic away from a failing component to the remaining ones or changing partitioning/ownership.

Remaining capacity, session affinity, traffic distribution, write conflicts, and consistency must be checked. Active-active does not automatically mean every node can write all data without conflict.

### 4.3. Hot, Warm, and Cold Standby

| Standby type | Pre-incident state | Failover characteristics |
|---|---|---|
| Hot | Running, usually continuously synced and able to take over quickly | RTO can be low; replication and capacity must be ensured |
| Warm | Prepared, though may require extra startup or scaling steps | Longer RTO; startup, catch-up, and readiness must be measured |
| Cold | Resources not running or only backups/configuration exist | RTO depends on resource provisioning, restore, and verification time |

Naming may vary across platforms. Describe the actual state of resources, data, and startup procedures rather than simply labeling them hot/warm/cold.

## 5. Failover Trigger Conditions

Failover may be triggered automatically or by operator decision. A single signal such as a failed ping is not always enough to conclude that the primary has lost serving capability. A network fault between the monitor and the primary can leave both sides running while unable to see each other.

Trigger conditions should be based on multiple appropriate pieces of evidence:

- Health checks from multiple observation points.
- End-to-end SLIs such as transaction success rate and latency.
- Data read/write capability according to contract.
- Replication and quorum status.
- Availability of mandatory dependencies.
- Duration of sustained failure and blast radius.
- Ability to fence the old primary before promoting the new target.

### 5.1. Automatic vs. Manual

Automatic failover reduces response time when conditions are measured accurately and fencing is reliable. However, false positives or network partitions can trigger incorrect promotions. Manual failover allows context assessment but depends on detection time, human operators, and decision-making procedures.

Some architectures combine both: automatic detection and preparation, but requiring approval before transferring write authority. Whichever approach is chosen, measure the time from impact to detection, decision, fencing, promotion, and service restored.

### 5.2. Hysteresis and Anti-Oscillation

If health status oscillates around a threshold, the system may continuously fail over and fail back. Sustained duration, consecutive checks, recovery thresholds different from degradation thresholds, and cooldown periods can be used. Testing should inject intermittent faults to verify that unintended back-and-forth transitions do not occur.

## 6. Fencing and Preventing Split-Brain

Split-brain occurs when two components both believe they hold primary or write authority for the same data. This can cause conflicts, lost updates, or two data branches that cannot be automatically merged.

Before promoting a standby, the system must ensure the old primary cannot continue writing. Mechanisms may include:

- Increasing fencing tokens or epochs validated by storage.
- Quorum/consensus so only one leader is elected.
- Revoking write permissions or credentials of the old node.
- Isolating the old node from the network or storage via a designed mechanism.
- Time-bounded leases with rules rejecting expired writers.

Changing DNS or load balancers alone does not necessarily fence the old primary. Stale clients, open connections, or background workers may still send commands to that node.

### 6.1. Fencing Token

A fencing token is a monotonically increasing value representing a generation of ownership. When a new node is promoted, it receives a new token. Storage or the write path rejects operations carrying an old token. This prevents an old node from continuing to write after its lease has expired.

Testing should simulate an old node being temporarily isolated, a new node being promoted, and the old node reconnecting. Verify that storage rejects writes from the old token and that two writers cannot operate concurrently.

### 6.2. Quorum and Witness

Some systems use quorum to decide the leader or members permitted to operate. When testing, consider losing one node, losing connectivity between node groups, and losing the witness. Do not assume a majority is always sufficient if the topology or quorum policy has additional conditions.

## 7. Replication, Data Lag, and RPO

Failover is only safe when it is clear what data has been replicated to the target. Replication can be synchronous or asynchronous:

- **Synchronous replication:** write operations are acknowledged only after meeting the configured synchronization condition. This can reduce the risk of losing acknowledged data, but increases latency and depends on connectivity between replicas.
- **Asynchronous replication:** the primary can acknowledge before the replica has received all changes. Upon failover, some recent updates may not yet exist on the target.

Replication lag must be measured by sequence, commit timestamp, or equivalent metric. An average lag metric can hide a partition or shard falling far behind.

### 7.1. Actual RPO

RPO (Recovery Point Objective) is the maximum acceptable data loss window after recovery. In testing, record confirmed transactions or events prior to the incident, then reconcile which IDs/sequences still exist on the failover target.

Do not use backup timestamps or a point-in-time lag value alone to conclude RPO. Verify actual data after promotion, including client-acknowledged transactions and related side effects.

### 7.2. Ambiguous Outcomes

A request may have committed on the primary while the response failed to reach the client. If the failover target lacks that record, the client may retry and create another side effect. Define policies for handling ambiguous transactions, idempotency keys, transaction IDs, and reconciliation procedures.

### 7.3. Consistency Boundaries

Databases, queues, outboxes, caches, and object storage may replicate or back up at different points. Restoring a database without restoring corresponding offsets/queues can cause messages to be skipped or replayed. Identify the consistent set of state that must be recovered together and the required replay/reconciliation steps.

## 8. Controlled Failover Procedure

A general procedure may include:

1. Detect the incident and determine blast radius.
2. Confirm failover trigger criteria are met.
3. Prevent the failing primary from continuing to write via fencing/quorum.
4. Verify the standby has eligible data and configuration.
5. Promote the standby or activate the serving role.
6. Check databases, queues, caches, and mandatory dependencies.
7. Shift traffic according to the routing strategy.
8. Run smoke tests and controlled end-to-end transactions.
9. Monitor SLI/SLO, error rate, latency, and capacity.
10. Reconcile data and determine actual RPO.

Do not shift traffic just because the promotion command returned success. The new target must be ready at the business level, have no active old writer, and have sufficient capacity for the expected workload.

### 8.1. Traffic Shift

Traffic can be shifted via load balancer, service discovery, DNS, routing policy, or client-side discovery. Understand DNS cache TTL, connection pools, keep-alive, and client retries. Some clients may continue using the old endpoint after routing has changed.

Traffic may be shifted gradually or all at once depending on architecture. Gradual shifting allows early observation but requires compatible data and ownership across targets. For systems with centralized write authority, ensure only one target accepts writes at a time.

### 8.2. Dependency Order

A service may depend on databases, brokers, caches, secrets, DNS, and authentication services. Startup and verification order must follow the dependency graph. For example, workers should not consume messages if the state store is not ready; APIs should not receive write traffic if the database has not been promoted and verified.

## 9. Roles and Responsibilities in Failover

In a test exercise or real incident, clear role assignment helps prevent conflicting concurrent actions.

| Role | Primary responsibility |
|---|---|
| Incident commander / test lead | Coordinates, confirms start/stop conditions, approves transition decisions |
| Detection/observability owner | Monitors alerts, SLI/SLO, timeline, and telemetry completeness |
| Infrastructure/operator | Executes fencing, promotion, routing, and infrastructure checks |
| Data owner/DBA | Monitors replication, write authority, consistency, RPO, and reconciliation |
| Application owner | Verifies requests, retries, readiness, degraded mode, and business logic |
| Messaging owner | Checks brokers, consumers, offsets, backlog, and redelivery |
| Evidence recorder | Records timestamps, command results, correlation IDs, and artifacts |
| Communications owner | Updates status and impact scope for stakeholders |

In small teams, one person may hold multiple roles. However, promotion decisions, data verification, and recovery conclusions require clear evidence and an accountable owner.

## 10. Failback Starts with Recovering the Preferred Location

After failover, the original location may still be faulty, misconfigured, or hold stale data. A process or node restarting does not mean it is eligible to receive traffic.

Before failback, you must:

- Confirm the incident root cause has been resolved or mitigations prevent recurrence.
- Check hardware, network, storage, and control plane health.
- Verify software versions, schema, and configuration compatibility.
- Ensure the preferred location has no old writer or inconsistent state.
- Identify the current authoritative data source.
- Establish replication from the active location back to the preferred location.
- Wait for replication catch-up to meet defined criteria.
- Check data, dependencies, and readiness before shifting traffic.

Key point: after failover, new data may have been written only at the standby location. Therefore, never bring the old location back as primary and accept write traffic before syncing changes created during failover.

## 11. Controlled Failback Procedure

A reference procedure:

1. Keep the failover location as the authoritative data source and continue serving.
2. Recover the preferred location in the secondary/standby role.
3. Sync data from the current active to the preferred location.
4. Monitor replication lag and resolve sync errors.
5. Reconcile transactions, sequences, queue offsets, and derived replicas.
6. Confirm the preferred location has sufficient capacity and readiness.
7. Plan the cutover window and abort criteria.
8. Throttle or pause writes via the designed mechanism if needed to reach a consistent point.
9. Fence the old writer or transfer authority via a consistent ownership mechanism.
10. Shift partial or full traffic back to the preferred location.
11. Run smoke tests and check SLI/SLO.
12. Monitor post-switchover behavior, backlog, replication, and data.
13. Keep the pre-failback location in the new standby role and verify replication in the new direction.

~~~mermaid
flowchart TD
    A[Serving at failover target] --> B[Recover preferred location]
    B --> C[Place preferred location into standby]
    C --> D[Replicate from active to standby]
    D --> E{Caught up and reconciled?}
    E -->|No| D
    E -->|Yes| F[Check capacity and readiness]
    F --> G{Eligible to switch?}
    G -->|No| A
    G -->|Yes| H[Transfer authority and traffic]
    H --> I[Smoke test and monitor SLIs]
    I --> J[Re-establish replication]
    J --> K[Failback complete]
~~~

The exact sequence depends on technology. Some platforms support near-zero-downtime switchover; others require a brief write pause to ensure data consistency. Platform-supported procedures must be used and actual impact measured.

### 11.1. Replication Catch-Up

When the preferred location returns, it may lag behind the current active. Monitor lag by sequence or commit timestamp. Do not simply wait for a lag metric of 0 if the system uses replication with natural latency; set a threshold sufficient for the business and verify critical data.

If replication fails due to schema, version, or network issues, do not shift traffic. Resolve discrepancies or rebuild the replica using a verifiable process.

### 11.2. Write Authority Transfer

Transferring write authority requires a clear ownership point. If both locations accept writes during the transition, conflicts may arise. Use fencing tokens, quorum, transaction barriers, or platform-supported authority transfer mechanisms.

### 11.3. Phased Traffic Shift

Traffic may be shifted by percentage or client group if the architecture allows. Monitor error rate, latency, connection resets, sessions, and consistency at each stage. If abort criteria are breached, there must be a way to shift traffic back to the previous active without creating two writers.

## 12. When Not to Fail Back Immediately?

Failback is not a goal to complete as quickly as possible. You may continue running at the failover location when:

- The preferred location is unstable or root cause is unresolved.
- Replication catch-up is incomplete.
- Unexplained data discrepancies exist.
- Application versions or schemas are incompatible.
- Capacity or dependencies at the preferred location are insufficient.
- Transition timing carries higher risk than operational benefit.
- No safe rollback or abort plan exists.

In such cases, maintain appropriate redundancy, monitor risks of continuing at the current zone, and agree on a re-evaluation time. Any decision to keep the failover location as the long-term primary must be reflected in configuration and operational documentation so both sides do not assume different roles.

## 13. RTO, RPO, and Exit Criteria

RTO and RPO must be measured separately for failover and failback if both are within service requirements.

- **RTO:** maximum time to restore functionality within the defined scope.
- **RPO:** maximum data window that can be lost after recovery.

Milestones that may need recording:

| Milestone | Meaning |
|---|---|
| T_impact | First impact at the user or business boundary |
| T_detect | Incident detected |
| T_decision | Failover decision made |
| T_fence | Old primary no longer holds serving/write authority |
| T_promote | Standby target promoted |
| T_route | Traffic starts shifting to the new target |
| T_service | Core functionality recovered per SLI |
| T_data | Data reconciled against criteria |
| T_ready_old | Preferred location recovered and ready as standby |
| T_catchup | Replication catch-up reaches threshold |
| T_failback | Authority and traffic transferred back to preferred location |
| T_stable | SLI/SLO stable after transition |

Service recovery time can be calculated as:

\[
\text{Failover RTO} = T_{service} - T_{impact}
\]

Failback duration should be reported separately, for example from starting the failback procedure until traffic and SLIs stabilize at the preferred location. Do not adjust or shift milestones after seeing the results.

To verify RPO, reconcile transaction IDs, event IDs, sequences, or commit timestamps confirmed before the incident against data at the target. For failback, reconcile all changes created during failover operation before transferring authority back.

## 14. Designing Failover Test Scenarios

Each scenario needs a hypothesis, scope, fault, workload, trigger criteria, fencing method, promotion criteria, and exit criteria.

| Scenario | Fault or condition | Expected verification outcome |
|---|---|---|
| Primary process loss | Primary stops or becomes unresponsive | Detection, fencing, promotion, and routing |
| Asymmetric network loss | Primary and part of the system cannot communicate | No split-brain; quorum and ownership remain valid |
| Increasing replication lag | Replica falls behind primary | Actual RPO and decision on whether to promote |
| Insufficient standby capacity | Failover target has resource limits | Capacity checks, scaling, and post-switch SLIs |
| Zone dependency failure | Database or broker in primary zone becomes unavailable | Dependency and application recovery order |
| Slow traffic routing | DNS/LB/clients retain old endpoint | Convergence time and request errors during transition |
| Intermittent fault | Primary recovers then degrades again | Hysteresis, cooldown, and anti-oscillation failover |

### 14.1. Split-Brain Testing

In an isolated environment, create a situation where the old primary loses communication with the control plane while still able to access storage or a group of clients. Trigger failover using the test mechanism, then reconnect the old node. Verify that fencing or tokens prevent the old node from continuing to write and that only one valid owner exists.

### 14.2. Unreplicated Data Testing

Generate transactions with monotonically increasing sequences, record confirmed transactions, then inject a fault while replication has lag. After failover, reconcile surviving transactions and calculate actual RPO. Verify handling of ambiguous transactions; do not assume a client timeout means data did not commit.

### 14.3. Load Testing During Failover

Maintain a representative workload during transition. Monitor request rate, error rate, p95/p99, queue age, connection resets, and capacity. A failover only passes when the new target handles the workload within set limits, not merely when promotion completes.

## 15. Designing Failback Test Scenarios

Failback requires separate testing because data and roles changed during failover.

| Scenario | Execution method | Expected verification outcome |
|---|---|---|
| Failback after catch-up | Recover preferred location and sync from current active | No lost updates, safe authority transfer |
| Slow replication catch-up | Throttle bandwidth or create test data backlog | Does not switch before conditions are met |
| Data discrepancy | Create a set of records/versions needing reconciliation | Detects and resolves discrepancies before switching |
| Preferred location unready | Dependencies or capacity insufficient | Procedure safely halts/defers failback |
| Partial traffic shift | Shift by client group or traffic percentage | SLIs, consistency, and abort work properly |
| Interrupted failback | Halt operation mid-step | System retains one active owner and can resume |
| Recurring post-switch fault | Inject fault during post-switch window | Can stop or revert via a safe procedure |

### 15.1. Pre- and Post-State Verification

Record:

- Which node/zone is currently the authoritative data source.
- Current owner/epoch/fencing token.
- Replication direction and lag.
- Last synchronized transaction/sequence.
- Queue offsets, outbox, and consumer state.
- Cache versions and invalidation state.
- Traffic split and open connection counts.

After failback, verify that ownership, replication direction, and routing have been updated. A common mistake is shifting traffic back to the preferred location while replication still runs in the old direction or the new standby fails to receive all changes.

### 15.2. Abort and Returning to a Safe State

Before switching, define abort conditions such as rising replication lag, failed data checks, error rate exceeding threshold, or insufficient capacity. Know how to stop traffic shifting and keep the current active as the authoritative source.

Do not start a second failback or promote another location while ownership status of the previous switch is unclear. First identify the valid writer and synchronize data.

## 16. End-to-End Example: Failover and Failback of an Order Service

Suppose an order service runs in zone A, with zone B as standby. The database in A receives writes; B receives asynchronous replication. Queues and caches have their own replicas or recovery mechanisms.

### 16.1. Failover

1. Generate workload including product reads, order creation, and status lookups.
2. Record transaction IDs and event sequences for confirmed transactions.
3. Inject a fault causing zone A to stop meeting serving criteria.
4. Confirm detection and failover decision.
5. Fence write authority of A.
6. Check replication lag and promote the database in B per RPO policy.
7. Restore queues/consumers and check cache per freshness policy.
8. Shift traffic to B.
9. Run end-to-end transactions and measure SLI, latency, and error rate.
10. Reconcile transaction/event IDs to calculate actual RPO.

### 16.2. Operating in Zone B

While B is active, all new changes must have a clear authoritative source. Record replication/backups, queue offsets, and cache data. Do not allow A to reclaim write authority simply because the node started up.

### 16.3. Failback to A

1. Recover A and check network, storage, database version, schema, and capacity.
2. Place A into the standby role.
3. Sync changes from B back to A.
4. Monitor lag and reconcile transactions, events, and queue offsets.
5. Verify A achieves readiness and sufficient capacity.
6. Execute fencing/ownership transfer via a consistent mechanism.
7. Shift traffic back to A according to the chosen strategy.
8. Run smoke tests and representative workload.
9. Configure B as standby in the new replication direction.
10. Monitor SLI/SLO, lag, and data during the stabilization window.

### 16.4. Illustrative Pass Criteria

- Only one zone holds valid write authority at any time.
- Failover meets the set RTO and actual RPO is within limits.
- Confirmed transactions are reconciled; ambiguous transactions are handled per procedure.
- Failover target has sufficient capacity and ready dependencies.
- Failback loses no changes generated while running in B.
- Post-failback replication direction and roles match the expected topology.
- Traffic, queues, caches, and SLIs remain stable after both transitions.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating failback as reversing failover | Misses new data at current active | Reverse-sync and reconcile before switching |
| Promoting standby before fencing old primary | Split-brain and write conflicts | Verify fencing/quorum before promotion |
| Relying on a single node health check | False positives or missed business errors | Combine SLIs, quorum, and multiple vantage points |
| Looking only at average replication lag | Misses lagging shards/partitions | Check sequences and lag per scope |
| Shifting traffic when standby is unready | Request errors immediately after promotion | Smoke tests and end-to-end readiness |
| Assuming clients switch endpoints immediately | Stale connections continue sending traffic | Measure DNS/LB/client convergence and drain connections |
| Failing back too early | Preferred location unstable or not caught up | Enforce gates and abort conditions |
| Not checking queues/caches alongside database | Derived data or jobs drift out of sync | Reconcile all related state |
| Not measuring RPO from actual transactions | Reporting based on inaccurate estimates | Use confirmed IDs/sequences |
| Not maintaining standby after failback | System loses redundancy | Verify replication and readiness in new direction |

## 18. Evidence and Timeline to Retain

A failover/failback report should retain:

- Experiment ID, hypothesis, scope, and stop conditions.
- Topology, roles, versions, and replication configuration.
- Health/SLIs before, during, and after the incident.
- Timestamps for detection, decision, fencing, promotion, routing, and service restored.
- Replication lag, sequences, transaction IDs, and event IDs.
- Quorum, leader/owner, fencing tokens, or epochs.
- Queue offsets, backlog, retries, and dead-letter counts.
- Cache freshness, versions, and invalidation.
- Traffic split, connection resets, and client convergence time.
- Timeline of preferred location recovery, catch-up, failback, and post-checks.
- Actual RTO/RPO, data discrepancies, and reconciliation results.
- Logs, metrics, traces, audit events, and operator actions.

Timestamps should be recorded in UTC or with explicit timezone rules. Distinguish event time from ingestion time. If a milestone is recorded manually, mark its source and estimated error margin. Do not save only dashboard screenshots; save queries or raw data needed to reproduce results.

## 19. Pre-Conclusion Checklist

- [ ] Primary, standby, active, owner, and authoritative data source are clearly defined.
- [ ] Failover and failback objectives are distinguished.
- [ ] Trigger conditions and transition decisions are predefined.
- [ ] Fencing/quorum prevents the old primary from continuing to write.
- [ ] Replication lag and actual data are verified before promotion.
- [ ] Failover target has sufficient capacity, dependencies, and readiness.
- [ ] Traffic routing and client reconnection are verified.
- [ ] Ambiguous transactions, queue offsets, caches, and side effects are reconciled.
- [ ] RTO/RPO are calculated from actual milestones and data.
- [ ] Preferred location is recovered into standby role before failback.
- [ ] Data from current active is synced back to preferred location.
- [ ] Catch-up, consistency, and capacity pass gates before authority transfer.
- [ ] Failback has abort conditions and one clear active owner.
- [ ] Traffic, replication direction, and standby role are verified post-failback.
- [ ] SLI/SLO remain stable in the post-check window and evidence is saved.

Failover keeps the service running when the current location can no longer meet requirements; failback returns the system to its preferred topology once that location is recovered and synchronized. Both require clear ownership, fencing against split-brain, measurable replication, controlled routing, and data reconciliation. Only by measuring actual impact, RTO/RPO, transaction states, and post-transition outcomes can the team prove the system both fails over safely and returns to stable operation.