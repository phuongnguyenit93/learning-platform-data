# Leader Election, Health Checks, and Preventing Split-Brain

In a multi-replica system, one node or process may be designated as leader to coordinate data writes, assign work, or manage a set of resources. When the leader encounters a fault, remaining nodes must determine whether the leader has truly lost operational capability or is merely slow or network-isolated. If two nodes simultaneously believe they are leader, the system can create two independent write streams, perform conflicting data updates, or dispatch the same job multiple times. This situation is called **split-brain**.

Leader election, health checks, and split-brain prevention must be designed as a unified part of failover. Health checks provide signals on node status; leader election selects one node with coordination authority; quorum, term/epoch, leases, and fencing protect ownership during network partitions or when an old node returns. Reliability testing must verify this entire chain, including data, write authority, and post-recovery behavior.

This lesson belongs to the **Failover** chapter of the **Reliability Testing** module. Its goal is to understand leader election, evaluate health checks, identify split-brain, design protective mechanisms, and build experiments verifying safe failover against SLI/SLO, data consistency, and RTO/RPO.

## 1. Leaders and Followers in Distributed Systems

In a leader-based model, a group of nodes jointly manages a service or dataset. At any time, one node is elected leader; remaining nodes act as followers or candidates depending on algorithm state.

A leader may be responsible for:

- Receiving and ordering write requests.
- Distributing jobs to workers.
- Managing cluster metadata or configuration.
- Coordinating replication or commits.
- Granting temporary ownership over a resource.
- Broadcasting state changes to followers.

Followers typically receive heartbeats, track terms/epochs, and replicate state from the leader. When a follower detects the leader has stopped responding within a defined timeout, it can transition to candidate and participate in an election.

Not all systems use a single global leader. A system may have multiple partitions, each with its own leader; some systems use active-active or multi-writer designs with different conflict resolution mechanisms. This lesson focuses on resource scopes requiring one primary coordination or write authority at a time.

### 1.1. Why Is a Leader Needed?

A single leader within a scope helps:
- Serialize write operations so two nodes do not independently decide ordering.
- Designate one coordinator for work dispatch or lease issuance.
- Simplify metadata management and state transitions.
- Support failover when the node acting as leader fails.

In return, the leader requires special protection. The system must detect when a leader stops operating, elect a new leader, and prevent the old leader from continuing to write after ownership has transferred.

### 1.2. Leader Election Does Not Equal Failover Completion

A successful election only determines which node holds leadership under the algorithm. The service has truly failed over safely only when:

- The new node holds the required state and data.
- Old write authority is invalidated or fenced.
- Routing and clients know the new endpoint or leader.
- Followers converge per the replication protocol.
- Business journeys can proceed.
- No conflicting writes or duplicate side effects occur.
- SLIs recover and remain stable.

Therefore, separately measure detection time, leader election time, write authority transfer time, and user journey recovery time.

## 2. How Does Leader Election Work?

A leader election algorithm determines which node holds coordination authority in a group. Implementations vary, but typically rely on heartbeats, timeouts, quorum, and terms/epochs or equivalent mechanisms.

A simplified cycle:

1. The current leader sends heartbeats or leadership renewal messages.
2. Followers monitor heartbeat arrival times and leader state.
3. If a follower receives no heartbeat within the election timeout, it suspects the leader is down.
4. One or more followers become candidates and request votes.
5. Nodes vote according to algorithm rules, typically checking terms and log state.
6. A candidate receiving sufficient votes per quorum becomes leader.
7. The new leader broadcasts heartbeats with the new term/epoch and begins coordinating under the new authority.
8. When the old node returns, it must recognize the newer term and relinquish old leadership.

This is a conceptual summary. Do not hand-roll an election algorithm using simple heartbeats and timeouts if strong consistency is required. Consensus protocols such as Raft or Paxos add rules for terms, logs, quorum, and commits to protect distributed state.

### 2.1. Heartbeats and Election Timeouts

Heartbeats are periodic messages letting followers know the leader remains reachable. Election timeout is how long a follower waits before initiating an election when valid heartbeats stop arriving.

If the timeout is too short:
- Network jitter or packet loss can trigger unnecessary elections.
- A busy leader or one experiencing a GC pause may be mistaken for dead.
- Repeated elections reduce availability and increase load.

If the timeout is too long:
- The system takes too long to detect a non-functioning leader.
- Failover drags on and may violate RTO.
- Clients keep sending requests to an unserving node.

Many algorithms randomize election timeouts to reduce the chance of multiple candidates starting elections simultaneously. Timeout values must be based on network latency, processing time, workload characteristics, and failover requirements; do not copy defaults without measuring.

### 2.2. Terms, Epochs, and Generations

A term or epoch is an increasing sequence number representing an era of leadership. When a new leader is elected, the new term helps nodes distinguish current decisions from stale ones.

For example:
- Leader A operates in term 7.
- A network partition causes a group of nodes to start an election.
- The quorum group elects leader B in term 8.
- A returns and sends messages under term 7.
- Nodes aware of term 8 reject stale messages and require A to update its state.

Terms/epochs identify stale information, but work only if every component with decision or write authority actually checks them. If databases or storage still accept writes from the old leader without validating current authority, split-brain can still happen.

## 3. Quorum and Decision Authority

Quorum is the minimum number of votes or members needed for a decision to be accepted. For a group of N members requiring a simple majority, quorum is typically:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

A majority-quorum group can tolerate losing contact with some members while preserving a single group with decision authority, provided topology and algorithm are properly designed.

| Member count | Majority quorum | Members that can be lost while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

The table assumes majority quorum over a fixed membership group. Real systems may use joint consensus, weighted voting, or different membership configurations.

### 3.1. Why Two-Node Groups Struggle with Fault Tolerance

With two nodes and a majority quorum of two, if one node loses connectivity, the remaining node lacks enough votes to decide safely. If the remaining node self-declares leader, both sides of a network partition may believe they hold authority.

A witness or third voter can arbitrate which group holds quorum, though you must understand how the witness participates in decisions and whether it sits in an independent failure domain.

### 3.2. Quorum Sacrifices Minority Availability to Protect Consistency

When a network splits into two sides, the side with quorum can continue electing a leader or committing per protocol. The side without quorum must reject operations requiring decision authority, or switch to read-only mode if allowed by design.

This is a key trade-off: the system may reject operations on the minority side to prevent two groups from writing concurrently. Testing must verify whether this behavior is clear to clients, time-bounded, and recoverable once the network heals.

Do not treat one side continuing to answer requests as proof of good availability if that side accepts writes violating consistency rules.

## 4. Health Checks: Does Being Alive Mean Fit to Lead?

Health checks provide signals about process, node, or service state. However, a single health check cannot prove a node is qualified to serve as leader.

Distinguish check types:

- **Liveness:** is the process running and not hung by local criteria?
- **Readiness:** can the instance accept new requests or jobs?
- **Dependency health:** are necessary dependencies reachable and responsive?
- **Replication health:** does the node have sufficient state/logs to participate or serve per protocol?
- **Leadership health:** does the node hold valid leadership per current term, lease, or quorum?
- **Business health:** do critical business journeys actually function correctly?

A process can pass liveness while its database connection pool is exhausted. A follower can answer a health endpoint while lagging too far in replication to be safely promoted. A leader can serve reads while having lost quorum and thus commit authority.

### 4.1. Overly Simple Health Checks Cause Bad Failovers

If a health check tests only TCP port or process existence, it may report healthy even when:
- Thread pools are wedged.
- Requests cannot complete.
- Essential dependencies time out.
- Replication lag exceeds thresholds.
- The leader has lost quorum.
- Storage cannot commit.
- Internal data or state is corrupted.

Conversely, requiring every secondary dependency to be healthy can mark a service unhealthy when a non-essential feature fails, triggering cascading restarts or failovers.

Health check design must match usage. Liveness should check local forward progress; readiness should reflect traffic-handling capability; leader promotion requires additional checks on quorum, term, log freshness, and data state.

### 4.2. Health Checks Are Imperfect Failure Detectors

In distributed systems, timeouts do not prove a node is dead. A node may be:
- Slowed by CPU starvation or garbage collection.
- Network-isolated yet still running.
- Missing heartbeats due to packet loss.
- Overloaded and processing heartbeats late.
- Operating normally while responses are delayed in transit.

Therefore, health checks act as suspicion-based failure detectors, not absolute proof that a node has stopped. Election algorithms must handle this uncertainty using quorum and write-protection mechanisms.

## 5. What Is Split-Brain and Why Is It Dangerous?

Split-brain occurs when two nodes or node groups both believe they hold leadership authority over the same resource scope. This can happen during network partitions, dropped heartbeats, misconfigured timeouts, or incomplete fencing.

Example:
- Cluster has leader A and follower B.
- A network partition isolates A from B.
- B or another group elects a new leader.
- A stays running and keeps accepting writes from clients still able to reach A.
- B also accepts writes from other clients.
- When the network heals, two branches hold divergent state with no single valid write order.

Consequences can include:
- Lost updates when one branch is overwritten.
- Duplicate execution of the same job.
- Inconsistent account balances or inventory counts.
- Two database primaries accepting independent writes.
- Files or objects modified into divergent versions.
- Clients reading different data depending on node.
- Difficult recovery because not all conflicts can be merged automatically.

Split-brain is not just two processes logging "I am leader." The core problem is two nodes simultaneously exercising exclusive authority or accepting writes for the same resource.

## 6. Mechanisms to Prevent Split-Brain

A safe design usually layers defenses rather than relying on a single health check or an in-memory leader flag.

### 6.1. Quorum and Consensus

Quorum guarantees only one group holds configured decision authority. Consensus protocols maintain log ordering and commit rules so nodes do not unilaterally accept conflicting states.

In majority groups, any two valid quorums intersect. This intersection prevents members from voting for two conflicting histories in the same term under protocol rules. However, this guarantee relies on correct implementation, safe membership changes, and protocol adherence.

When quorum is lost, the system must reject operations needing leadership or commits. If the minority side still allows writes to the same resource, election-layer quorum fails to protect data.

### 6.2. Term/Epoch Validation

Every write decision or coordination operation should carry the current term/epoch. The receiving component validates the term and rejects stale commands.

For example, storage receives a write carrying term 12. Once it has accepted term 13, storage rejects all commands with term 12. This stops an old leader from exercising expired authority.

Terms must be persisted and updated durably per protocol. Storing them only in RAM risks losing the highest seen term upon restart.

### 6.3. Fencing Tokens

A fencing token is a monotonically increasing value issued whenever ownership transfers. Protected resources accept operations only from the newest token.

Example:
- Leader A receives token 41.
- A's lease expires or authority is revoked.
- Leader B is issued token 42.
- Storage records token 42.
- If A resumes and sends writes with token 41, storage rejects them.

Fencing is especially vital when an old leader pauses, drops off the network, or hangs and suddenly resumes. Leases can expire by time, yet the old node does not necessarily know it lost authority. Target-side fencing blocks stale-writer operations.

Tokens must be checked where side effects actually occur. Checking tokens only at the API gateway while workers or databases have alternate write paths leaves fencing bypassable.

### 6.4. Time-Bounded Leases

A lease is time-bounded ownership. A leader is authorized while its lease remains valid and meets renewal rules. If unable to renew, it must cease operations requiring leadership.

Leases automatically revoke authority when a node drops off, but must address:
- Clock drift and skew.
- Long pauses from OS scheduling or garbage collection.
- Network delays during renewal.
- Lease expiration unknown to the old node.
- Lease validation at the write execution point.
- Granting new leases without creating overlap windows where two entities are accepted.

Do not rely solely on local node wall-clocks to decide exclusive write authority. Use a consistent lease issuer together with fencing tokens or equivalents at the protected resource.

### 6.5. Centralized Write Authority and Storage-Side Validation

Systems may route all writes through a component capable of validating leader/term. Databases, storage, or brokers must reject commands from stale leaders. If applications can bypass validation paths, split-brain can still cause side effects.

Inspect all write paths:
- Direct APIs.
- Background workers.
- Batch jobs.
- Admin tools.
- Replication or repair processes.
- Callbacks from dependencies.
- Post-timeout retry paths.

Protection must cover every place capable of mutating state.

## 7. Safe Failover Procedure

A failover procedure may include:

1. **Detect:** detect heartbeat timeouts, health degradation, or quorum loss.
2. **Quiesce/fence old leader:** prevent old leader from continuing writes or exclusive actions.
3. **Elect:** elect new leader per quorum and protocol.
4. **Validate state:** verify logs, replication position, data, and needed dependencies.
5. **Grant new authority:** issue new term/epoch, lease, or fencing token.
6. **Route:** update clients, load balancers, or service discovery.
7. **Resume work:** allow writes or job processing once authority and state are valid.
8. **Observe:** verify SLI/SLO, error rate, latency, replication, and business invariants.
9. **Reconcile:** resolve requests, messages, or transactions with ambiguous status.
10. **Failback when safe:** if returning to old node is needed, sync and transfer authority via a controlled procedure.

Exact ordering depends on the protocol. Some systems elect first then fence via terms; others revoke old authority before granting new authority. What is mandatory is that no window exists where two nodes are simultaneously accepted as valid writers by the target resource.

### 7.1. Failover and Failback

Failover shifts serving authority from a failed node or site to a standby node or site. Failback returns the system to its original configuration or node after the incident is resolved.

Failback also carries risks:
- Old node holds stale data or a lower term.
- Replication has not converged.
- Routing still caches old endpoints.
- Both sides think they hold write authority.
- Traffic shifting creates another load spike.
- Leases or fencing tokens are not updated consistently.

Do not automatically fail back just because the old node reports healthy. Verify the node synced state, received the current term/token, and cannot write using old authority.

## 8. Health Checks During Election and Failover

A sound design uses multiple signals with explicit purposes.

| Check | Question answered | Role in failover |
|---|---|---|
| Process liveness | Is the process making local progress? | Detects wedged or crashed processes |
| Readiness | Can the instance accept new traffic? | Controls routing |
| Heartbeat | Is the leader reachable per protocol? | Triggers suspicion and election timeout |
| Quorum status | Does the group have enough members to decide? | Permits or blocks elections/commits |
| Replication freshness | Is the node's state fresh enough? | Decides whether promotion is safe |
| Lease/term status | Does the node hold current leadership? | Blocks stale leaders |
| Storage write probe | Can writes commit per protocol? | Verifies actual write path |
| Business synthetic check | Do business journeys work properly? | Verifies recovery from user perspective |

A node may pass liveness while lacking quorum; it must not keep writing if the protocol requires quorum. A node may pass readiness for reads while ineligible to become leader. Thus, "healthy" needs specific semantics rather than one boolean for every decision.

### 8.1. Avoiding Health-Check Flapping

Flapping occurs when healthy/unhealthy status toggles repeatedly due to short timeouts, jitter, or fluctuating load. It can cause repeated elections, oscillating routing, and longer recovery times.

Flapping can be reduced via:
- Timeouts and heartbeat intervals tuned to real latency.
- Consecutive failure thresholds before changing state.
- Hysteresis between unhealthy and healthy thresholds.
- Jitter in election timeouts.
- Rate limits on elections or retries.
- Monitoring timeout causes and resource health.
- Avoiding secondary dependencies in liveness checks unless strictly needed.

Verify these controls under load and network jitter, not only in idle environments.

## 9. Example: Network Partition and Split-Brain Risk

Suppose a cluster has three voters: A, B, and C. A is leader. Majority quorum is two.

**Normal state**
- A sends heartbeats to B and C.
- A accepts writes and replicates logs to followers.
- B and C do not self-promote while seeing valid A.

**Network partition**
- A is isolated from B and C.
- B and C still communicate, forming a quorum group.
- B/C elects a new leader at a higher term.
- A lacks quorum and must stop committing writes.
- Storage or the write path rejects stale commands from A once the new term is accepted.

**When network heals**
- A receives the higher term.
- A relinquishes old leadership and syncs state.
- Clients route to the current leader.
- Data and logs are verified before A rejoins as follower or runs in future elections.

If A continued accepting independent writes while isolated, two data histories can emerge upon healing. Quorum in the consensus cluster is insufficient if applications or storage let A bypass the protocol.

~~~mermaid
flowchart TD
    A[Three nodes A, B, C; A is leader] --> B[Network partition: A split from B and C]
    B --> C[Group B/C retains quorum]
    C --> D[B/C elects new leader, term increases]
    B --> E[A loses quorum]
    E --> F[A must stop writing]
    D --> G[Storage accepts new write authority]
    F --> H[Network heals]
    G --> H
    H --> I[A receives new term and syncs]
    I --> J[Verify data and cluster state]
~~~

The diagram illustrates safe behavior. Actual state must be verified via protocol behavior, storage-side fencing, and audit logs.

## 10. Designing Leader Election Test Experiments

A test needs a clear hypothesis, failure scope, and write-authority evidence.

Example hypothesis:
> When the leader loses connectivity with the majority of members, the quorum group elects one new leader under an increased term; the non-quorum side stops committing; storage rejects all writes from the old leader; once network connectivity heals, the cluster converges with no lost transactions or duplicate writes outside the delivery contract.

Before running:
- Confirm voter count, quorum, and topology.
- Record current leader, term/epoch, and replication position.
- Confirm which node holds write authority at storage.
- Create test transactions with unique IDs and an audit trail.
- Record baseline SLI, latency, error rate, and replication lag.
- Verify election dashboards and event logs.
- Prepare stop conditions and fault-removal/network-restore procedures.

During execution:
- Record partition start time and affected targets.
- Observe heartbeats, election timeouts, votes, and terms.
- Verify the minority side commits no writes.
- Verify the new leader has valid quorum and required state.
- Attempt client writes to both sides if environment allows.
- Verify storage rejects the stale leader.
- Monitor SLI, error rate, latency, and data.

After execution:
- Remove the partition.
- Verify the old node receives the new term and drops old authority.
- Inspect log replication, transactions, and business invariants.
- Reconcile pre/post data.
- Verify failback if included in the scenario.
- Measure recovery time and compare against RTO/SLO.

## 11. Matrix of Scenarios to Test

| Scenario | Objective | Expected behavior | Evidence |
|---|---|---|---|
| Leader process crash | Detect true leader loss | New election occurs, write authority transfers safely | Exit event, election term, first successful write |
| Leader pause/GC stall | Distinguish slow from dead | Never accept two concurrent writers | Heartbeats, pause duration, fencing rejections |
| Network partition between leader and quorum | Verify split-brain prevention | Quorum group continues; minority does not commit | Membership, votes, term, storage audit |
| Follower disconnect | Verify quorum holds | Leader keeps authority if quorum remains | Quorum state, heartbeats, commits |
| Cluster-wide quorum loss | Verify fail-closed | No node writes exclusively on its own | Rejected writes, error responses, audit |
| Health-check flapping | Verify election stability | No election storm outside policy | State transitions, election count, alerts |
| Stale leader returns | Verify fencing | Old token/term rejected | Fencing tokens, storage rejections |
| High replication lag | Verify promotion eligibility | Node lacking sufficient state is not wrongly promoted | Log index/offset, lag, promotion decision |
| Failback | Verify returning to old node | Sync complete, old authority not reused | Term, token, routing, reconciliation |
| Restart after partition | Verify durable state | Node boots with accurate term and membership | Persistent state, election logs, membership |

Do not run all scenarios at once. Start with one failure mode, verify evidence and recovery capability, then combine with load or dependency faults.

## 12. Measuring Timing and SLI/SLO in Failover

A failover timeline should separate milestones:

- fault_requested_at: fault injection requested.
- fault_applied_at: partition or crash actually takes effect.
- leader_failure_suspected_at: follower begins suspecting leader.
- election_started_at: election begins.
- new_leader_elected_at: candidate achieves authority per protocol.
- write_authority_granted_at: resource accepts new authority.
- first_successful_write_at: first write transaction commits successfully.
- old_leader_fenced_at: old write authority rejected.
- service_restored_at: business journey recovers stably.
- data_reconciled_at: reconciliation completes.

Computable metrics:
- Detection delay = leader_failure_suspected_at − fault_applied_at.
- Election duration = new_leader_elected_at − election_started_at.
- Authority transfer delay = write_authority_granted_at − new_leader_elected_at.
- Write recovery time = first_successful_write_at − fault_applied_at.
- Service recovery time = service_restored_at − impact_started_at.

Metric names and start points must be defined consistently. Do not equate election completion with service restoration if write paths or user journeys are not yet working.

Also track:
- Election count and leader change rate.
- Heartbeat delay / missed heartbeats.
- Quorum availability.
- Replication lag and log commit index.
- Fencing rejection count.
- Stale leader write attempts.
- Error rate, p95/p99, and throughput.
- Duplicate/missing/conflicting transactions.
- Actual RTO/RPO.

## 13. Example Experiment Specification

The template below tests network partition and a stale leader. Values are illustrative and must be replaced with approved test-environment configurations.

~~~yaml
experiment_id: REL-FAILOVER-ELECTION-004
scenario: leader-partition-and-stale-writer
objective: Verify quorum election and prevent split-brain writes

topology:
  voters: [node-a, node-b, node-c]
  quorum: 2
  initial_leader: node-a
  storage_write_validation: term-and-fencing-token

preconditions:
  - All nodes are healthy and synchronized
  - Initial term and replication position are recorded
  - Test tenant and transaction IDs are isolated
  - Baseline SLI and business invariants are verified

injection:
  type: network-partition
  source: node-a
  isolated_from: [node-b, node-c]
  duration_minutes: 2

hypothesis:
  - Node-b and node-c retain quorum and elect one new leader
  - Node-a cannot commit writes without quorum
  - Storage rejects writes carrying the stale term or fencing token
  - No duplicate or conflicting business transaction is accepted
  - Cluster converges after network connectivity returns

observations:
  - heartbeat_delay
  - election_count
  - election_started_at
  - new_leader_elected_at
  - current_term
  - quorum_state
  - replication_lag
  - fencing_rejection_count
  - successful_write_rate
  - transaction_conflict_count

acceptance:
  - At most one leader has accepted write authority
  - Minority partition cannot commit protected writes
  - New leader has valid quorum and eligible state
  - Old leader is fenced before it can write after reconnect
  - Data invariants hold after reconciliation
  - Critical service journey recovers within approved objective

stop_conditions:
  - More than one node is accepted as writer
  - Data conflict or invariant violation is detected
  - Fault affects nodes or tenants outside the test scope
  - Monitoring or fault removal path becomes unavailable

recovery:
  - Remove network partition
  - Verify old leader observes the newer term
  - Reconcile logs and transactions
  - Confirm one current leader and stable follower state
  - Verify business journey and SLI stability window

evidence:
  - Election and membership logs
  - Heartbeat and network events
  - Term and fencing-token audit
  - Storage write audit
  - Metrics, traces and UTC timeline
  - Transaction reconciliation report
~~~

A test is valid only if the fault actually creates the intended partition and telemetry suffices to verify both sides. If the tool drops only client traffic while letting nodes exchange heartbeats normally, that is not a voter partition test.

## 14. Interpreting Outcomes and Classifying Failures

Certain outcomes must be classified clearly:

- **No election occurs:** heartbeat/timeout may not have triggered, candidate lacked votes, or membership config is wrong.
- **Repeated elections:** timeouts too short, high jitter, overloaded nodes, or unstable network.
- **No leader upon quorum loss:** may be intended fail-closed behavior; evaluate availability and error messages.
- **Two nodes both report leader:** investigate terms, quorum, and leadership source of truth; if storage accepts writes from both, it is severe split-brain.
- **New leader elected but cannot write:** may lack state, have replication lag, or lack storage permissions or dependencies.
- **Old leader writes after authority shift:** fencing/term validation does not cover all write paths.
- **Failover succeeds but data is wrong:** inspect commits, replication, idempotency, conflict resolution, and reconciliation.
- **Failback causes errors:** old node not synced, stale routing remains, or leadership authority not updated.

Conclusions must rely on audits at the point where write authority is enforced, not solely process logs. Two processes might both log "leader" due to bugs or local state; the decisive evidence is whether the shared resource accepted writes from both.

## 15. Common Mistakes

- **Using health checks as proof a node is dead:** timeouts can come from network issues or overload.
- **Electing a new leader without revoking old authority:** creates a window where two writers operate simultaneously.
- **Keeping leader flags only in memory:** restarts can lose terms or membership state.
- **Allowing the minority side to keep writing:** defeats quorum protection.
- **Using leases without fencing:** a paused old leader can write after lease expiration.
- **Fencing only at the gateway:** workers, admin tools, or other write paths can bypass it.
- **Promoting an overly lagging follower:** the new leader may lack committed data.
- **Election timeout too short:** causes election storms and hurts availability.
- **Election timeout too long:** slows failover and can breach RTO.
- **Testing only node processes:** neglects storage, client routing, and business journeys.
- **Assuming failover completion guarantees safe failback:** old nodes may still hold stale data or authority.
- **Not testing stale leader return:** split-brain may appear only after a partition heals.
- **Concluding from leader logs:** verify where side effects actually commit.

## 16. Leader Election and Split-Brain Testing Checklist

- [ ] Leader, followers, candidates, and protected resource scope are defined.
- [ ] Membership, quorum, and failure domains are documented.
- [ ] Heartbeat intervals and election timeouts match real latency.
- [ ] Health checks distinguish liveness, readiness, dependencies, replication, and leadership.
- [ ] Terms/epochs or generation mechanisms identify stale authority.
- [ ] Storage or all write points validate fencing tokens / current authority.
- [ ] Minority partitions cannot commit protected operations.
- [ ] Nodes lacking sufficient state are not wrongly promoted.
- [ ] Network partitions, leader crashes, pauses, and stale-leader resumes are tested.
- [ ] Health-check flapping and election storms are tested.
- [ ] Failback verifies data sync and leadership authority updates.
- [ ] Timelines separate detection, election, authority transfer, and service restoration.
- [ ] SLI/SLO, RTO/RPO, replication lag, and business invariants are measured.
- [ ] Audits prove only one writer is accepted by storage.
- [ ] Evidence includes membership, terms, tokens, logs, metrics, traces, and reconciliation.

## 17. Key Takeaways

Leader election chooses which node holds coordination authority; health checks provide status signals; quorum and consensus restrict which group can make decisions; terms/epochs and fencing stop old leaders from operating with expired authority. Split-brain occurs when multiple nodes are simultaneously accepted as leader or writer for the same resource scope.

Testing must cover leader crashes, network partitions, quorum loss, health-check flapping, stale-leader return, and failback. The most important evidence is not merely which node claims leadership, but whether the write destination actually rejects stale authority and accepts only one valid write stream. Conclude failover is safe only when data, business journeys, SLI/SLO, and recovery time are all verified.