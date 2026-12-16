# One-way and two-way network partitions

## Lesson objectives

A network partition occurs when system components cannot exchange data over one or more network paths, even though individual machines or processes are still running. A partition can be asymmetric: A can send to B, while B cannot send to A. It can also be symmetric: both directions between two groups are disrupted. These two failure modes produce different behaviors in TCP, RPC, heartbeats, replication, quorum, and failover mechanisms.

A system may still pass local health checks while failing to complete end-to-end requests. If each node infers a peer is dead solely from timeouts, multiple nodes may simultaneously claim write authority, creating split-brain or inconsistent data. Reliability testing must proactively inject partitions by direction, scope, protocol, and duration, and then verify that the system preserves invariants and recovers properly once connectivity returns.

After this lesson, you can:

- Distinguish one-way, two-way, partial partitions, and complete disconnection.
- Explain the impact of forward and return paths on TCP, RPC, and heartbeats.
- Design fault injection scenarios by direction, port, node group, and duration.
- Analyze timeouts, retries, failure detectors, quorum, leader election, and split-brain.
- Verify consistency, replication lag, fencing, and write ownership during a network partition.
- Measure goodput, latency, error rates, recovery time, and lost or duplicate data.
- Collect network and application evidence before, during, and after a partition.

## 1. What is a network partition?

A network partition is a state where part of a system cannot communicate with the rest over required paths. Processes may still be alive, CPUs active, and some dependencies reachable. Thus, a network partition is a communication failure between components, not necessarily a process or host crash.

### 1.1. One-way partition

A one-way (asymmetric) partition occurs when data transmission differs by direction. For example:

- A can send packets to B, but packets from B to A are blocked.
- A can initiate packets toward B, but responses from B cannot return.
- Heartbeats from leader to follower arrive, yet ACKs or heartbeats from follower to leader are lost.
- One subnet can send to the database, while the database cannot return responses to that subnet.

Crucially, "A can send to B" may apply only to one packet type or one flow direction. Standard TCP requires bidirectional exchange to establish and transfer data. Therefore, allowing SYN in one direction while blocking SYN-ACK in the reverse direction will not establish a working TCP connection.

Some systems can still observe one-way data, such as UDP telemetry or unidirectional replication streams designed for fixed directionality. However, if a protocol requires ACKs, responses, or reverse control messages, the flow may hang or time out.

### 1.2. Two-way partition

A two-way (symmetric) partition occurs when both communication directions between two groups are severed. A cannot send to B, and B cannot send to A.

Examples:

- Firewalls drop traffic in both directions between two subnets.
- Network routes between two availability zones are lost.
- ACLs block both requests and responses between two nodes.
- Two node groups are isolated from each other while each still reaches separate dependencies.

A two-way partition does not mean the entire network is down. A and B may still serve clients or reach other nodes. It is precisely because each side continues operating independently that split-brain and divergent writes arise.

### 1.3. Partial partition

A partition may affect only:

- Specific nodes or subnets.
- A single port or protocol—for instance, blocking the database port while allowing the health endpoint.
- One direction of a connection.
- One availability zone or region.
- A subset of requests by source/destination IP.
- A portion of packets, causing packet loss or high latency instead of a total drop.

Partial scenarios mirror real incidents more closely than disabling an entire network interface. Document the exact fault scope so results remain reproducible.

### 1.4. Distinguishing partitions from other network faults

| Fault type | Symptom | Investigation question |
|---|---|---|
| One-way partition | One direction blocked or degraded | Which request and response direction still works? |
| Two-way partition | Two groups cannot reach each other in either direction | Which dependencies can each group still reach? |
| Packet loss | A fraction of packets are dropped | Does loss rate drive up retransmissions or timeouts? |
| High latency | Packets arrive late | Do deadlines and failure detectors distinguish slow from dead? |
| DNS failure | Cannot resolve names or receives stale records | Does connecting by IP work? |
| Route blackhole | Packets routed to a dead-end path | Are route changes observed and converged? |
| Connection reset | Active connection is reset | Does the client reconnect and retry safely? |
| Host/process failure | Node or process stopped | Can a dead node be distinguished from an isolated node? |

Do not conclude a network partition from a single timeout. Cross-check telemetry from both ends, routes, packet directions, and process status.

## 2. Forward path and return path of a connection

A network request has a forward path from client to server and a return path from server back to client. Both paths may traverse different routes, firewalls, NATs, proxies, or security groups.

### 2.1. TCP requires bidirectional exchange

TCP setup typically begins with a handshake:

1. Client sends SYN.
2. Server replies with SYN-ACK.
3. Client sends ACK.

If SYN reaches the server but SYN-ACK is blocked on the return path, the client cannot complete the handshake. If the handshake succeeds but response packets are blocked later, the client may wait, retransmit, or time out depending on connection state and configuration.

An established connection does not guarantee the path remains functional. Routes or firewalls can change post-handshake; stateful firewalls can lose state; NAT mappings can expire; one direction may drop after the connection opened.

### 2.2. Requests get through, responses do not return

This is an easily misunderstood situation:

- The client sends a request and the server receives it.
- The server may execute side effects or commit a transaction.
- The response is lost on the return path.
- The client times out without knowing whether the operation completed.

If the client retries a non-idempotent operation, duplicate side effects can occur. Hence, a one-way network partition can cause data corruption even when the server processed the request cleanly.

### 2.3. Responses get through, new requests are blocked

On an existing flow, some in-flight responses or data may continue arriving while new connections fail to establish. This creates inconsistent behavior between existing connection pools and new requests.

Tests should separate:

- New connections.
- Already-established connections.
- New requests on existing connections.
- Responses for operations started before the fault.
- Reconnects after the fault is cleared.

### 2.4. UDP and unidirectional protocols

UDP has no handshake and provides no transport-layer guarantees for delivery, ordering, or retransmission. A telemetry stream can send one way without needing responses. However, applications must know whether packet loss is acceptable and whether custom sequence numbers or acknowledgments exist.

Do not assume one-way UDP always behaves safely. If data requires acknowledgment or ordering, the application itself must enforce those mechanisms.

## 3. Impact on RPC, heartbeats, and health checks

### 3.1. RPC timeout does not prove the server is dead

An RPC timeout only indicates the caller did not receive a result within its deadline. Causes may include:

- The request never reached the server.
- The server received it and is processing slowly.
- The server committed, but the response was lost.
- The return path is blocked.
- A proxy or load balancer timed out before the application.
- The caller thread or event loop stalled.

On timeout, operation status may be unknown. For side-effecting operations, use idempotency keys or status lookups to avoid retry duplicates.

### 3.2. Asymmetric heartbeats

If node A sends heartbeats to B while reverse heartbeats/ACKs are blocked, A and B can hold conflicting views of each other's health. One node may consider the peer alive; the other marks it unreachable.

Timeout-based failure detectors may suspect a node when the network is slow or asymmetric. Suspicion is not proof that the node stopped.

### 3.3. Health checks can mislead

A local health endpoint can return OK even when the node cannot reach quorum, the database, or peers. Conversely, a readiness probe tied to a remote endpoint may fail while independent functions remain operational.

Design health signals by purpose:

- Liveness: does the process need a restart?
- Readiness: should this instance receive new traffic?
- Dependency health: does the path to a dependency work in the required direction?
- Quorum/leadership health: does the node hold consensus authority for operations requiring it?
- Business health: are logical operations completing accurately?

Do not collapse everything into a single "healthy" boolean if operational actions require distinguishing these states.

### 3.4. Dual-ended observation

To confirm a one-way partition, collect evidence from both source and destination:

- Connect/send results at the source.
- Packet receipt or application logs at the destination.
- Response/ACK sends at the destination.
- Response receipt at the source.
- Route, ACL, firewall counters, and proxy logs.
- Timestamps and correlation IDs for the same operation.

Observing only one end makes it difficult to determine whether packets dropped on the way in or on the way back.

## 4. Quorum, consensus, and split-brain

Network partitions are particularly dangerous for multi-node systems capable of coordination or writes.

### 4.1. Quorum

Quorum is the minimum number of votes or members required for a decision to be valid under the system's algorithm. In a cluster of $N$ equal voting members, a majority quorum is typically:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

For example, a 5-node cluster needs 3 votes for a majority quorum. If a partition splits it into a 3-node group and a 2-node group, the 3-node group can continue making quorum decisions; the 2-node group lacks authority to commit new majority decisions.

This is only an illustrative model for majority quorum. Real systems may use weighted quorums, witnesses, joint consensus, or other membership rules.

### 4.2. Split-brain

Split-brain occurs when multiple node groups act as independent authorities for coordination or writes, producing two divergent update histories.

A dangerous scenario:

1. The cluster splits into two groups.
2. Neither group receives heartbeats from the leader or peers.
3. Both groups elect leaders or continue accepting writes under an unsafe policy.
4. Each group accepts different writes.
5. When the network heals, data conflicts and cannot be auto-merged.

Not every system must halt completely during a partition. Systems may continue certain reads or writes if proper ownership, quorum, and consistency rules exist. Tests must verify the exact system policy.

### 4.3. Fencing tokens and leases

Time-bounded leases can constrain leader authority. However, an old node may keep running past lease expiration if it missed notifications or experienced clock/network issues.

A fencing token is a monotonically increasing value tied to ownership. Storage or downstream services reject operations carrying older tokens. This prevents a stale leader from writing after authority transferred.

Verify:

- New tokens are strictly greater than old tokens per contract.
- Storage checks tokens at the commit boundary.
- An old node cannot write merely because its process is still alive.
- Clock skew or long GC/process pauses do not erroneously extend a lease.

### 4.4. Consensus and commit authority

In consensus systems, only a valid leader/term/epoch per protocol may commit. A network partition can strip the old leader of quorum. A new leader must be elected per rules, and uncommitted writes must be handled properly.

Do not verify solely by checking that "a leader exists." Verify term/epoch, commit index, quorum membership, and rejection of writes from the old leader.

## 5. Data consistency during partitions

Partitions can cause replicas to diverge temporarily or produce conflicts if multiple groups accept writes.

### 5.1. Replication lag

If one-way replication is disrupted, the primary may continue writing while replicas miss logs. Once the path returns, replicas must catch up via the replication mechanism.

Monitor:

- Replication lag by time or log position.
- Acknowledged writes vs. durable writes.
- Replica state and recovery state.
- Number of records requiring replay.
- When a replica becomes eligible to serve reads or be promoted.

Do not promote a replica just because it is reachable. Verify received data completeness and failover RPO.

### 5.2. Reading from an isolated replica

Clients may read from a replica missing recent updates, yielding stale reads or read-your-writes violations. If the application requires read-your-writes, reads may need routing to the leader or version/consistency tokens.

### 5.3. Both groups accepting writes

If both groups allow writes, a pre-designed merge or conflict resolution model is required. For data that cannot safely merge—such as balances, inventory, or payment states—dual-sided writes may be unsuitable.

Tests must verify:

- Which group holds write authority during the partition.
- Whether rejected writes return clear errors.
- Whether fencing or version checks exist.
- How conflicts are detected and resolved upon heal.
- That no data is silently overwritten.

### 5.4. RPO and RTO

RPO is the maximum tolerable data loss per recovery objectives; RTO is the target time to restore service. In partition tests, document:

- Which writes were acknowledged to clients.
- Which writes committed on the primary.
- Which writes reached replicas.
- Which replicas are eligible for promotion.
- Elapsed time from fault until the service operates safely again.

A system with low RTO that loses acknowledged writes beyond RPO still fails recovery objectives.

## 6. Classifying partition scenarios by direction

Design tests by source/destination pair and protocol. Do not describe faults vaguely as "cut the network."

### 6.1. Direction matrix

| Scenario | A → B | B → A | What to verify |
|---|---|---|---|
| Baseline | Allow | Allow | Normal connectivity and request/response behavior |
| One-way A to B | Allow | Block | Does request arrive; are responses/ACKs lost? |
| One-way B to A | Block | Allow | Does A time out; does B see any requests? |
| Two-way partition | Block | Block | Do both groups detect the partition and preserve invariants? |
| Asymmetric loss | Partial loss | Different loss rate | Do retries, timeouts, and failure detectors remain stable? |
| Asymmetric latency | Slow | Normal or different delay | Do deadlines and heartbeats avoid false positives? |
| Port-specific | Block one port | Allow another port | Does an open health port mask data-plane failure? |

### 6.2. Scope matrix

- One client to one server.
- One application instance to one database node.
- Leader to one follower.
- Follower to leader.
- One availability zone to another zone.
- One region to another region.
- One subnet to a quorum member.
- Control plane vs. data plane.

### 6.3. Duration matrix

Run faults across multiple durations:

- Shorter than the heartbeat interval.
- Longer than several heartbeat intervals but shorter than the lease.
- Longer than the lease or failure detector threshold.
- Spanning a full retry/backoff cycle.
- Lasting long enough to trigger failover.
- Clearing the fault while requests/replication are in flight.

Durations must reflect real timeouts, heartbeats, leases, and SLOs. Do not pick arbitrary durations and conclude failover works.

## 7. Designing safe and reproducible fault injection

Network partition tests can sever management connectivity or affect out-of-scope workloads if rules are overly broad. Run in isolated environments, constrain targets, and ensure an independent fault-removal mechanism.

### 7.1. Defining scope

Before injecting a fault, specify:

- Source IP/subnet or workload identity.
- Destination IP/subnet/service.
- Direction blocked or degraded.
- Protocol and port.
- Affected node/zone/region.
- Duration and stop conditions.
- Traffic that must remain unaffected.

Use explicit allowlists/denylists and verify actual targets before activation.

### 7.2. Choosing an injection mechanism

Options include:

- Network policies or firewall rules in a test environment.
- Service mesh fault policies when service/route-level control is needed.
- Test proxies to delay, drop, or reset connections.
- Linux network emulation such as netem inside an isolated namespace or test host.
- Dedicated cloud network ACLs/security groups for test subnets.
- Test harnesses simulating transport failures at the client.

Each mechanism acts at a different layer. Proxy faults may not replicate kernel/route failures; network policies may not control individual packets the same way. Choose the mechanism matching your hypothesis.

### 7.3. Kill switches and management paths

- Prepare and verify rule-removal commands before applying faults.
- Keep management paths outside the fault scope.
- Set automatic expiration timeouts on test rules where appropriate.
- Record rule IDs and targets for exact rollback.
- Avoid wildcards or cluster-wide rules when testing a single node pair.
- Verify out-of-scope traffic continues working.

### 7.4. Verifying the fault actually occurred

After applying the fault:

1. Attempt a connection in the blocked direction.
2. Attempt a connection in the reverse direction.
3. Send an application request with a correlation ID.
4. Check logs/counters at both source and destination.
5. Verify ports outside the scope still work.

If transmission direction cannot be verified, mark the experiment inconclusive. Never infer fault injection succeeded solely from a tool's exit code.

## 8. Application behaviors to test

### 8.1. Timeouts and deadlines

Timeouts must be bounded and aligned with end-to-end deadlines. When one direction is blocked, requests may miss responses even though the server processed them. Persist operation state so callers can look it up or perform idempotent retries.

### 8.2. Retries and backoff

Retries can add load during partitions. Use exponential backoff, jitter, attempt limits, and retry budgets. Do not continuously retry non-idempotent operations without verifying the prior attempt's outcome.

### 8.3. Circuit breakers

Circuit breakers prevent callers from hammering failing dependencies. However, a one-way partition may allow some operations to succeed while others time out. Breakers need representative signals to avoid flapping open and closed on mixed outcomes.

### 8.4. Connection pools and stale connections

Pools may hold connections opened before the partition. An old connection may blackhole rather than reset immediately. Verify:

- Validation/keepalive behavior.
- Borrow timeouts and connection lifetimes.
- Pool eviction after errors.
- Reconnect rates after healing.
- Absence of reconnect storms when many connections go stale simultaneously.

### 8.5. Idempotency and unknown operation states

If a request reached the server but the response was lost, the caller does not know whether the operation committed. Idempotency keys, operation status APIs, or durable request records enable safe retries.

Do not treat a timeout as proof of operation failure. For critical writes, reconcile by operation ID before re-issuing side effects.

## 9. Partition scenarios for quorum and leaders

### 9.1. Splitting groups with and without quorum

In a 5-node majority-quorum cluster, partition into 3 nodes and 2 nodes. Verify:

- The quorum group continues operating per policy.
- The non-quorum group does not commit new writes.
- No two valid leaders exist for the same term/epoch.
- Clients routed to the non-quorum group receive errors or fail over to the quorum group.
- Upon healing, membership and logs/replication converge.

Do not assume every system uses a 5-node majority quorum. Base tests on the actual topology and consensus algorithm.

### 9.2. Asymmetric partitions around the leader

Block heartbeats/responses in one direction between leader and follower. Verify whether both sides hold differing views of leader health, whether the follower is excluded from quorum, and whether the leader continues committing per rules.

### 9.3. Old leader continuing to write

After the new group elects a leader, intentionally keep the old leader process running while network-isolated. Attempt writes from the old leader and verify storage/downstream rejects operations carrying stale terms, epochs, or fencing tokens.

### 9.4. Lease expiry and clock skew

Combine partitions with process pauses or clock skew in test environments if those are supported failure modes. Verify the old node cannot keep writing after lease expiration. Do not rely purely on local clocks when the protocol requires storage-level fencing.

## 10. Partition scenarios for databases and replication

### 10.1. Primary cannot send logs to replica

Block the primary → replica direction. Observe replication lag rising, the replica missing new writes, and health status reflecting stale state.

### 10.2. Replica cannot send ACKs or heartbeats to primary

Block the replica → primary direction. The primary may suspect the replica is dead even though the replica still receives data. Check replication protocol behavior, retries, and whether the replica is removed from topology.

### 10.3. Failover during a partition

Execute failover per runbook in the test environment. Verify the promoted candidate holds data meeting RPO and the old node is fenced before accepting new writes.

### 10.4. Read consistency

Send a write to the primary, then read from the partitioned replica. Verify the read policy:

- Eventual consistency: stale reads may be acceptable within bounds.
- Read-your-writes: read routing or tokens/versions guarantee caller visibility.
- Strong consistency: never return uncommitted or stale results violating the contract.

### 10.5. After healing

Compare log positions, transaction IDs, row counts, and business invariants. Verify replicas catch up before rejoining the read pool or failover candidate pool.

## 11. Service-to-service partition scenarios

### 11.1. Request arrives, response is blocked

Allow requests from service A to B while blocking responses from B to A. B may execute side effects; A times out and retries. Verify idempotency, operation status lookup, and duplicate prevention.

### 11.2. New requests blocked, responses on existing connections still flow

Inject faults by flow or timing to verify connection pool and retry behavior. Distinguish failure to establish new connections from in-flight data still arriving over old connections.

### 11.3. One dependency port blocked

Keep the health/metrics port open while blocking the data port. Verify readiness does not report false healthy and alerts reflect the data-plane failure.

### 11.4. Partial region connectivity

One region loses contact with a dependency while remaining able to reach other services. Verify routing, failover, tenant isolation, and uninterrupted service for flows not relying on the isolated component.

## 12. Workflow for running a partition test

### 12.1. Preparation

1. Define the hypothesis and invariants to protect.
2. Map source, destination, traffic directions, ports, and relevant dependencies.
3. Select an isolated environment, nodes, and workload.
4. Record baselines for connectivity, latency, error rates, goodput, and data state.
5. Verify management paths and kill switches.
6. Prepare correlation IDs and dual-ended evidence collection.

### 12.2. Applying the fault

1. Enable rules for the exact source/destination/direction.
2. Probe both the blocked direction and the reverse direction.
3. Run representative requests or replication probes.
4. Record the fault-effective timestamp.
5. Monitor application state, quorum, queues, and data invariants.

### 12.3. Observing during the partition

- Request timeouts and error classifications.
- Retry attempts and retry budgets.
- Heartbeat/failure detector states.
- Leader, term/epoch, quorum, and fencing.
- Replication lag and read freshness.
- Queue backlogs, consumer lag, and goodput.
- Duplicates, missing writes, or conflicts.
- Flows outside the fault scope.

### 12.4. Clearing the fault

1. Remove the exact rules using saved IDs.
2. Verify bidirectional connectivity is restored.
3. Check routes, connection pools, and topology refresh.
4. Observe leader/quorum convergence.
5. Wait for replication catch-up per policy.
6. Restore traffic in line with capacity and consistency gates.

### 12.5. Post-heal reconciliation

Verify acknowledged transactions, committed writes, replica catch-up, operation statuses, and side effects. If conflicts occurred, verify conflict resolution ran and no data was silently overwritten.

Do not end the test just because ping succeeds. Recovery must be proven at the application and data layers.

## 13. Comprehensive test matrix

| ID | Fault | Direction/scope | Key assertion |
|---|---|---|---|
| NET-P01 | Drop response | B → A | A times out; retries create no duplicate side effects |
| NET-P02 | Drop request | A → B | B receives no new requests; A detects failure properly |
| NET-P03 | One-way heartbeat loss | Follower → Leader | No erroneous leader decision or unauthorized writes |
| NET-P04 | Two-way node partition | Node group A ↔ B | Quorum and split-brain policies are upheld |
| NET-P05 | DB replication path loss | Primary → Replica | Lag increase is observed; replica is not improperly promoted |
| NET-P06 | ACK path loss | Replica → Primary | Replication state is not misinterpreted |
| NET-P07 | Data port blocked, health port open | App → DB | Readiness reflects data-plane failure |
| NET-P08 | Asymmetric latency/loss | Differing directions | Timeouts, retries, and breakers do not oscillate abnormally |
| NET-P09 | Partition then heal | Node pair | Reconnect, catch-up, and reconciliation succeed |
| NET-P10 | Old leader isolated | Old leader ↔ new quorum | Fencing blocks the old leader from continuing writes |

## 14. SLIs/SLOs and goodput during partitions

Measuring connectivity alone is insufficient to evaluate reliability. Track logical operations and result correctness.

### 14.1. Network metrics

- Connect successes/failures by direction.
- Packet loss and retransmissions.
- RTT and asymmetric latency.
- TCP resets, timeouts, and connection establishment times.
- Route/ACL changes and network policy counters.
- DNS resolution and service discovery latency.

### 14.2. Application metrics

- Request successes/errors/timeouts per dependency.
- p95/p99 latency.
- Retry attempts per logical operation.
- Circuit breaker state and half-open probe results.
- Connection pool active/idle/pending counts.
- Goodput and unknown operation statuses.

### 14.3. Cluster and data metrics

- Quorum availability and leader/term changes.
- Fencing rejections and stale leader write attempts.
- Replication lag, commit index, or log position.
- Consumer lag and queue age.
- Duplicate/missing writes and consistency violations.
- Recovery convergence time.

### 14.4. Reference pass criteria

- Partition matches defined direction and scope.
- Non-quorum nodes do not commit out-of-policy writes.
- No two valid writers concurrently mutate exclusive data.
- Timeouts are not mistaken for guaranteed operation failure.
- Retries create no duplicate side effects.
- RPO and RTO remain within targets.
- After healing, routes, topology, and replicas converge.
- Goodput and latency return to target ranges.

Specific thresholds must align with the system's SLOs, consistency model, and capacity.

## 15. Evidence to collect

### 15.1. Fault metadata

- Run ID and experiment ID.
- Source/destination nodes, IPs, or workload identities.
- Direction, protocol, port, and fault mechanism.
- Start, effective, and end timestamps.
- Rule IDs and rollback evidence.
- Workload, build, configuration, and topology versions.

### 15.2. Dual-ended evidence

- Source send/connect outcomes.
- Destination receive/application logs.
- Destination response/ACK sends.
- Source response receipts/timeouts.
- Firewall, proxy, route, or network policy counters.
- Scoped and data-protected packet captures.

### 15.3. Cluster and data evidence

- Leader, term/epoch, and quorum membership timelines.
- Fencing tokens or stale-write rejections.
- Replication log positions and lag.
- Transaction IDs, operation IDs, and result statuses.
- Post-heal reconciliation reports.
- Goodput, latency, retry, and error charts.

### 15.4. Data protection

Packet captures and network logs may contain payloads, internal addresses, or sensitive metadata. Collect minimally, restrict retention, and exclude secrets/tokens from artifacts. Use known synthetic test payloads instead of real user data whenever possible.

## 16. Example YAML test plan

```yaml
experiment:
  id: ASYMMETRIC-PARTITION-003
  environment: isolated-reliability-test
  source: app-a
  destination: app-b
  protocol: tcp
  port: 8443
fault:
  type: directional_drop
  direction: destination_to_source
  duration_seconds: 90
  require_scope_verification: true
workload:
  operation: create-order
  request_rate_per_second: 20
  idempotency_key_enabled: true
expected:
  source_request_reaches_destination: true
  response_reaches_source: false
  client_timeout_is_bounded: true
  duplicate_business_effects: 0
  operation_status_reconcilable: true
  recovery_after_heal: true
evidence:
  - source_client_timeline
  - destination_request_log
  - network_rule_counters
  - operation_id_and_database_result
  - retry_and_goodput_metrics
```

This illustrates a one-way fault. For TCP, carefully check the packet/flow semantics of the injection tool; blocking the response path may block handshakes as well if enabled before connections are established.

## 17. Investigation example: request processed, caller timed out

Suppose Service A calls Service B to create a reservation. A network policy permits A to send requests to B while blocking responses from B back to A.

### 17.1. Symptoms

- A records a timeout.
- B logs receipt of the request and commits the reservation.
- A retries because no response arrived.
- B receives the same logical operation again.

### 17.2. Evidence to correlate

1. Correlation ID and idempotency key on the initial request.
2. Timestamps when A sent and B received the request.
3. Transaction/operation ID of the committed reservation.
4. Timestamp B sent the response and drop counters on the return path.
5. Retry attempts from A and outcomes at B.

### 17.3. Expected outcome

B recognizes the idempotency key and returns the already-committed operation result without creating a second reservation. A can query status or retry safely. After healing, new requests and responses work normally, and no operations remain in an unknown state beyond the recovery window.

## 18. Common mistakes

- **Testing only with ping:** ping may use a different protocol or route from the application data plane.
- **Blocking one direction without checking the other:** the actual fault may be two-way or inactive.
- **Assuming request timeout means the server did not process:** the server may have committed before the response dropped.
- **Retrying non-idempotent operations:** produces duplicate side effects.
- **Treating heartbeat timeouts as dead nodes:** network partitions and process crashes may be indistinguishable.
- **Allowing both groups to keep writing:** causes split-brain and divergent data.
- **Testing only leader election:** overlooks terms, quorum, and fencing of the old leader.
- **Promoting a replica solely because it is reachable:** the replica may lack data exceeding RPO.
- **Health checks inspecting only the process:** misses blocked data ports or quorum paths.
- **Ignoring old connections:** pools may retain stale connections after routes change.
- **Clearing faults without checking catch-up:** connectivity recovered, yet data remains out of sync.
- **Using overly broad rules:** breaks management paths or out-of-scope workloads.
- **Failing to store dual-ended evidence:** prevents determining where packets were lost.

## 19. Completion checklist

- [ ] Source, destination, direction, protocol, and port are specified.
- [ ] One-way, two-way, and partial partitions are distinguished.
- [ ] Request path and return path are verified separately.
- [ ] Liveness, readiness, dependency, and quorum health are separated.
- [ ] Timeouts and retries use deadlines, backoff, jitter, and budgets.
- [ ] Side-effecting operations use idempotency or status reconciliation.
- [ ] Quorum and leader policies are tested during the partition.
- [ ] Fencing blocks stale leaders or old writers from committing.
- [ ] Replication lag and RPO are verified before failover.
- [ ] Fault injection has scope, a kill switch, and independent rollback.
- [ ] Fault is verified from both source and destination.
- [ ] Short, long, asymmetric, and healing partition phases are tested.
- [ ] Data, operation IDs, replication, and cluster states are reconciled post-recovery.
- [ ] Goodput, latency, retries, RTO/RPO, and consistency meet targets.
- [ ] Artifacts exclude secrets or unnecessary sensitive payloads.

One-way and two-way network partitions can produce conflicting views of peer liveness, request outcomes, and write authority. Testing by traffic direction—combining dual-ended evidence with quorum, fencing, idempotency, and data reconciliation—verifies that the system withstands partitions and recovers without split-brain or duplicate side effects.
