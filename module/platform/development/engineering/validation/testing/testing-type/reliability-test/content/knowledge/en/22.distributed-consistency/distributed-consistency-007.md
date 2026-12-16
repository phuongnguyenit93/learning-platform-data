# Quorum or Replication According to the Active System Model

In distributed systems, data is commonly stored across multiple nodes or regions to increase fault tolerance and maintain service availability when a component stops operating. Replication creates and maintains copies of data; quorum defines how many members or replicas must participate for a decision to be accepted. The two mechanisms are related but not synonymous: replication describes how data is transmitted and stored across locations, whereas quorum describes the condition for reading, writing, electing a leader, or continuing an operation safely.

No single quorum or replication configuration suits every system. A leader-based database, a consensus system, a read/write-quorum datastore, and a multi-leader system offer different guarantees. Reliability testing must begin from the actual model in use, identifying which data is confirmed durable, which nodes have write authority, what happens when quorum is lost, and how replicas catch up after incidents.

This lesson guides you through reading quorum and replication models, defining consistency invariants, building node-loss and network-partition scenarios, measuring replication lag, and verifying failover, stale reads, split-brain, and recovery with RPO/RTO evidence.

## 1. Replication and Quorum Solve Two Different Parts

### 1.1. What Is Replication?

Replication is the process of maintaining multiple copies of data or state across different nodes, processes, or failure domains. Goals can include:

- Retaining data when a node or zone fails.
- Scaling read capacity by distributing read traffic.
- Reducing recovery time after a node failure.
- Serving users across multiple geographic regions.
- Supporting scalability or availability.

Replication does not automatically guarantee copies are always identical. Depending on the architecture, a replica may lag behind the source, receive events in a different order, or temporarily fail to update during network outages.

### 1.2. What Is Quorum?

Quorum is the minimum number of members or acknowledgements required for an operation to be accepted. Quorum can be used to:

- Elect a leader or confirm a change within a consensus group.
- Decide when a record is considered committed.
- Specify how many replicas must confirm a write.
- Specify how many replicas must participate in a read.
- Prevent two network partitions from simultaneously claiming coordination authority.

Quorum helps members reach decisions under a shared rule. It does not automatically guarantee data is durably persisted if the commit protocol, storage, or acknowledgement semantics lack that guarantee.

### 1.3. Relationship Between the Two Mechanisms

Replication creates multiple copies; quorum can determine when an operation has sufficient confirmations across replicas. In some systems, quorum also decides which partition is permitted to hold leadership or keep accepting writes.

For instance, a group has three replicas. The system may require two members to confirm a decision. If one node is lost, the remaining two nodes can still form a quorum. However, this holds only if both remaining nodes belong to the same valid configuration group, maintain necessary connectivity, and the system protocol allows proceeding.

Never draw conclusions solely from the count of online nodes. A node can be online while partitioned from quorum, holding stale data, or lacking authority to participate in current decisions.

## 2. Common Replication Models

### 2.1. Leader-Follower

One node acts as leader or primary accepting writes. Followers or replicas receive data from the leader synchronously or asynchronously. Reads can be served from the leader or followers depending on consistency levels.

General flow:

1. Client sends write to leader.
2. Leader writes to local log or storage.
3. Changes are sent to followers.
4. Per commit policy, leader acknowledges the client.
5. Followers apply changes and update their catch-up position.

Points to verify:

- Only a valid leader accepts writes.
- Followers do not accept unauthorized writes outside design.
- Client acknowledgements return only once committed durability conditions are met.
- Replica lag is measured via appropriate log positions, sequences, or timestamps.
- When the leader fails, a new leader is elected or promoted per rules.
- The old leader is prevented from continuing writes after losing authority.

### 2.2. Multi-Leader

Multiple nodes or regions can accept writes. Changes replicate across leaders, and conflicts can occur if two locations update the same data.

Testing must determine:

- How conflicts are detected and resolved under policy.
- Whether two concurrent operations can overwrite each other.
- How timestamps, versions, or logical clocks are used.
- Whether network partitions allow both sides to continue writing.
- Once connectivity recovers, whether data converges and preserves business invariants.

Multi-leader setups can boost multi-region write availability, yet demand explicit conflict policies. Do not assume last-write-wins is safe for all data. For balances, inventory, or payment states, an overwrite can erase business effects.

### 2.3. Leaderless or Quorum-Based Replication

Some datastores distribute data across replicas without requiring a single leader per key. A client or coordinator sends operations to a replica set; read/write confirmations are governed by quorum parameters.

In some systems, parameters are commonly described as:

- `N`: number of replicas configured for a data item or partition.
- `W`: number of replicas required to confirm for a write to be accepted.
- `R`: number of replicas queried or required to respond for a read.

A commonly cited overlap rule is `R + W > N`. When properly applied to the same replica set, this ensures the read set intersects the write-confirmed set. However, this formula alone does not guarantee strong consistency in every system. It also depends on version reconciliation, read repair, hinted handoff, concurrent writes, actual quorum enforcement, membership changes, and conflict handling.

Read your specific datastore's documentation to understand what `R`, `W`, and `N` precisely mean. Never apply this formula to a leader-based or consensus protocol as though they shared identical semantics.

## 3. Replication Modes and Acknowledgement Semantics

### 3.1. Synchronous Replication

With synchronous replication, writes typically wait for one or more replicas to confirm before returning success. The goal is reducing the risk of losing acknowledged data on node failure.

Advantages:

- Better protection for acknowledged writes against certain types of failover.
- Easier to identify durability boundaries when the commit protocol is explicit.
- Can support strongly consistent reads by design.

Costs and risks:

- Write latency increases with the latency of required replicas.
- Losing connectivity to replicas can slow writes or block progress.
- If policy demands full replica confirmations, the system may reject writes when quorum is unmet.
- One slow replica can become a bottleneck.

Testing must verify clients receive acknowledgements only after defined commit conditions; when required replicas stop responding, the system follows policy rather than returning premature success.

### 3.2. Asynchronous Replication

With asynchronous replication, the leader or write-receiving node can return success before all replicas receive and apply changes. This reduces latency and keeps writes flowing when replicas lag, yet creates a window where some copies lack the newest data.

Risks:

- Promoting a lagging replica can lose acknowledged writes per system semantics.
- Reading from lagging replicas can return stale data.
- Returning nodes require catch-up or snapshot/rebuild.
- Prolonged network partitions can accumulate heavy lag or conflicts.

Testing must record log positions and acknowledged transactions right before faults, then verify which data exists on the promoted replica. Never use average replication lag to infer RPO; reconcile actual business transactions.

### 3.3. Semi-Synchronous or Hybrid Policies

Some systems wait for at least one replica to confirm rather than all replicas. Some switch policies dynamically based on cluster state. Document the exact conditions applied when all nodes are present, when a node is lost, and when replicas lag.

Do not loosely describe a system as synchronous or asynchronous if it actually operates across multiple modes. Testing must verify behavior at each topology state.

### 3.4. Acknowledgement Does Not Always Mean Durability

Ask what an acknowledgement actually means:

- Request received in memory?
- Log written to page cache?
- Log `fsync`ed to storage?
- One replica acknowledged?
- Quorum acknowledged?
- Data applied to the state machine?
- Event committed and replayable?

The exact meaning depends on the system. RPO testing must rely on specific acknowledgement contracts, never inferred from generic HTTP 200s or `"write success"` logs.

## 4. Read Quorum, Write Quorum, and Consensus Quorum

### 4.1. Read/Write Quorum

In `R`/`W` models, read quorum and write quorum specify how many replicas participate in reads/writes. Within a fixed replica set of `N` copies, if read sets intersect write sets, readers can receive at least one replica that observed the written version.

Illustrative example: `N = 3`, `W = 2`, and `R = 2`. A write requires two replicas to confirm; a read queries two replicas. The two sets share at least one common member if they belong to the same replica set and membership did not shift in a way that breaks the assumption.

This alone does not guarantee the reader returns the newest version. The system still needs to compare versions, timestamps, or causal metadata and pick/merge results per rules. If replicas return differing versions, read repair or reconciliation may be needed.

### 4.2. Consensus Quorum

In a consensus group, quorum is typically a majority of members in the current configuration or a specific membership rule. Quorum allows nodes to agree on leaders, logs, or commit decisions. With an odd member count, a majority typically tolerates losing some nodes without allowing two disjoint majorities.

For example, a three-member group typically needs two votes; a five-member group needs three votes. This illustrates majority quorum. Systems with joint consensus, dynamic membership, or weighted voting have distinct transition rules.

Consensus quorum differs from read/write quorum in leaderless datastores. Do not use `R + W > N` to explain leader election if the system runs a consensus protocol.

### 4.3. When Quorum Cannot Be Reached

Without sufficient quorum, safe behaviors include:

- Halting writes so two sides cannot both claim authority.
- Still permitting certain reads per supported consistency levels.
- Rejecting new requests or returning retryable errors.
- Waiting for member recovery or performing controlled membership changes.

Some systems allow stale reads or degraded operation when quorum is lost. Clearly distinguish degraded mode from continuing consistent commits.

Testing must verify the cluster never unilaterally lowers quorum requirements to preserve availability if doing so violates safety invariants. If degraded modes exist, their limits and semantics must be documented and measured.

## 5. Safety, Liveness, and Consistency

### 5.1. Safety

Safety defines what must never happen:

- Two leaders simultaneously holding write authority for the same scope when architecture mandates single-leader.
- Acknowledged writes lost beyond RPO.
- Older versions overwriting newer versions.
- Transactions or events applied repeatedly outside policy.
- Two replicas converging to states violating business invariants.
- A node stripped of authority still writing to shared storage.

### 5.2. Liveness

Liveness defines how the system continues making progress:

- Reaching quorum after nodes or network links recover.
- Electing a new leader within time bounds.
- Replicas catching up on logs or data.
- Reads/writes resuming per policy.
- Queues and backlogs draining.
- Failed nodes rejoining without corrupting current state.

A system may protect safety by rejecting writes during quorum loss. That may drop availability during partitions while remaining completely true to design. Tests must evaluate against consistency contracts and SLOs rather than treating every rejection as a logic bug.

### 5.3. Consistency Levels

Common levels include:

- **Strong/linearizable reads:** read operations observe a real-time consistent order per contract.
- **Sequential consistency:** operations can be arranged in a global order consistent with each process's order, though not necessarily matching real-time wall clocks.
- **Causal consistency:** causally related operations are observed in matching order.
- **Eventual consistency:** if no new updates occur and propagation continues, replicas eventually converge.
- **Read-your-writes:** clients observe their own recent writes within the guaranteed scope.

Exact names and semantics vary across products. Document the actual consistency guarantees of each operation, not just configuration mode names.

## 6. Replication Lag and Convergence Capability

### 6.1. Measuring Lag

Replication lag can be measured by:

- Time elapsed from source commit to replica apply.
- Log sequence number or offset difference.
- Number of transactions/events not yet sent, received, or applied.
- Bytes or records remaining in replication backlogs.
- Catch-up time after a node returns.

Some systems report lag by time, others by log position. Know whether metrics measure received data or applied data. A replica can receive logs without applying them yet, so the two milestones are not equivalent.

### 6.2. Lag and RPO

Replication lag is a vital signal, yet does not automatically equal RPO. RPO must answer whether data acknowledged before an incident survives recovery.

To verify:

1. Generate transactions with unique IDs and reconcilable timestamps/sequences.
2. Record which transactions clients received confirmation for.
3. Log log positions and replica lag prior to fault.
4. Induce fault or partition at the chosen time.
5. Promote or recover per runbook.
6. Reconcile acknowledged transactions against post-recovery data.
7. Classify transactions as missing, unknown, duplicate, or replayed.

Never use an average lag dashboard as sole proof. An acknowledged transaction can sit at the tail of the log and get lost even when average lag looks tiny.

### 6.3. Catch-Up and Convergence

When a replica returns, it may need to:

- Replay missing logs.
- Fetch a fresh snapshot.
- Rebuild indexes or derived state.
- Resolve conflicts.
- Run read repair or anti-entropy.
- Update membership and health status.

Nodes must not receive traffic or write authority before meeting rejoin criteria. A node holding stale data yet marked healthy can serve stale reads or overwrite newer updates.

## 7. Network Partitions and Split-Brain

### 7.1. Partition Does Not Mean Node Death

A network partition occurs when members cannot communicate across one or more network paths. Each node may stay alive, retain RAM and storage, and keep receiving requests from isolated clients. One side may not realize the other remains active.

Distinguish scenarios:

- One node isolated from the rest.
- Two groups of nodes unable to communicate with each other.
- Requests travel one way while responses fail to return.
- Nodes reach quorum yet lose connectivity to clients.
- Clients reach an old replica while unable to reach the leader.
- A zone loses paths to identity or storage while keeping internal networking.

### 7.2. Split-Brain

Split-brain happens when two sides simultaneously act as though they hold coordination or write authority for the same data scope. Consequences include incompatible write histories, diverged data, or duplicated business side effects.

Mitigations:

- Quorum/consensus so only one side holds decision power.
- Increasing leader terms, epochs, or fencing tokens.
- Time-bounded leases paired with authority checks at the write destination.
- Storage rejecting operations from de-authorized leaders.
- Clear membership and reconfiguration procedures.

Fencing must be enforced where real effects can be prevented. Simply marking an old node unhealthy in the control plane is insufficient if that node can still write to storage.

### 7.3. Testing Fencing

For example, node A holds epoch 12. After failover, node B receives epoch 13. Storage accepts operations only with the current epoch. When A reconnects and tries writing with epoch 12, the write must be rejected.

Tests must prove:

- New epochs or tokens are issued properly.
- Old nodes cannot reclaim authority merely by reconnecting.
- Storage or write layers reject old tokens.
- Old nodes sync and rejoin per membership rules before participating.
- Old data never overwrites data committed by the new leader.

## 8. Quorum and Replication Test Scenarios

### 8.1. Baseline

Before fault injection, record:

- Node count, replica factor, and active membership.
- Leader/follower roles or multi-leader topology.
- Sync/async policies and acknowledgement criteria.
- Read/write quorum or consensus quorum matching the exact implementation.
- Replication lag, log positions, throughput, and error rates.
- Required read/write consistency.
- Relevant SLIs/SLOs and RTO/RPO.

Create data with unique IDs, read/write from varying clients or regions, and log results. Ensure the baseline has no abnormal lag or errors before testing.

### 8.2. Losing One Replica

Stop a node or isolate it from the cluster in the test environment. Check:

- Is quorum still satisfied?
- Do reads/writes continue per design?
- Do acknowledgements obey durability policies?
- How do replica lag and load on remaining nodes shift?
- Does any node illegitimately claim leadership?
- Do SLIs stay within bounds or recover within targets?

After the node returns, verify catch-up, rejoin, and data convergence.

### 8.3. Losing Quorum

Induce a partition leaving one side with too few members for quorum. Expected outcomes depend on architecture:

- The side with quorum can continue permitted operations.
- The side without quorum must reject or restrict operations per consistency policy.
- No two valid leaders exist for the same scope.
- Clients receive clear errors and do not retry infinitely.
- When the network recovers, membership and logs reconcile per protocol.

Record both accepted and rejected operations. A system properly rejecting writes during quorum loss may be protecting safety.

### 8.4. High Replica Lag

Throttle replication or reduce bandwidth between replicas. Observe:

- Lag growing over time.
- Whether replica reads return stale data.
- Whether writes wait on replicas or confirm per policy.
- Whether lagging replicas are removed from read pools past thresholds.
- Whether catch-up spikes load or latency once networking recovers.

Test scenarios where replicas receive logs yet apply them slowly if both stages are observable separately.

### 8.5. Failover During Active Writes

Continuously send transactions with unique IDs, then stop the leader or create a partition. After failover:

- Identify which transactions clients received confirmation for.
- Reconcile transactions present on the new leader.
- Check whether unacknowledged transactions committed.
- Retry requests with the same idempotency keys if supported by contract.
- Check versions and ordering.
- Verify the old leader is fenced.

### 8.6. Rejoin, Rebuild, and Rebalance

Restore the isolated node. Check:

- Does the node fetch the missing snapshot/logs properly?
- Is the node marked ready before finishing catch-up?
- Does rebalancing overload remaining nodes?
- Are replicas added to read/write pools prematurely?
- Are there conflicts or duplicate events during replay?
- Does replica recovery duration stay within operational targets?

## 9. Fault Matrix and Expected Outcomes

| Fault | Primary Observations | Invariants to Preserve |
|---|---|---|
| One replica stops | Quorum, leader, lag, and throughput | No acknowledged write loss beyond RPO |
| Majority loss | Commit capability and leader election | No two sides committing illegitimately |
| Asymmetric partition | Requests/responses and membership | Write authority never double-granted |
| Replication delay | Lag, stale reads, and read routing | Read consistency per contract |
| Replication packet loss | Retransmissions, backlog, and timeouts | Data eventually converges without omissions |
| Leader crash after commit | Log durability and election | Acknowledged writes persist per commitment |
| Leader crash before commit | Unknown-outcome transactions | Never report success when criteria unmet |
| Replica rejoin | Catch-up, snapshot, and reconfiguration | Old data never overwrites new data |
| Membership change | Quorum transition | No config window creating two disjoint quorums |
| Concurrent writes | Conflicts and versions | Business invariants hold |

Each fault should specify hypothesis, scope, duration, test data, stop criteria, and evidence to collect. Avoid combining multiple faults on initial runs until individual behaviors are understood.

## 10. Reading and Checking Data After Failover

### 10.1. Distinguishing Stale Reads from Lost Writes

A stale read happens when a replica returns older data than what was written elsewhere. A lost write happens when a change acknowledged per contract is absent from the recovered state.

A single stale read does not prove data was lost; the replica may simply not have caught up yet. Conversely, reading from the new leader successfully does not prove every pre-incident write survived.

To distinguish:

- Record IDs and versions for every transaction.
- Record acknowledgements and commit points.
- Read from each observable replica or read path.
- Log replica log positions and apply positions.
- Wait for convergence within defined deadlines.
- Reconcile against authoritative sources.

### 10.2. Verifying Read-Your-Writes

After a client writes successfully, issue reads along the actual path clients use. If the system promises read-your-writes, new data must be visible per contract.

If reads route to asynchronous replicas, session consistency, version tokens, or temporary primary reads may be required. Testing must verify documented behavior rather than assuming every read replica immediately holds fresh writes.

### 10.3. Reconciling Business Invariants

Select appropriate invariants:

- No duplicate business keys created outside rules.
- Balances or debit/credit totals conserved.
- Non-negative inventory if business rules forbid it.
- Versions never regress.
- Applied events never applied twice.
- Referential relationships remain valid.
- Acknowledged transactions present after failover.
- Conflicts resolved per policy with audit trails.

Never just compare total record counts. Use IDs, versions, sequences, and per-partition/range checksums to locate missing, duplicate, or differing records.

## 11. Measurements and Evidence

### 11.1. Cluster and Quorum Metrics

Monitor:

- Member node count and healthy node count.
- Leader identity, term/epoch, or generation.
- Quorum availability and valid vote count.
- Election count and election duration.
- Commit latency and write rejections.
- Requests rejected due to insufficient quorum.
- Membership changes and reconfiguration events.

### 11.2. Replication Metrics

Monitor:

- Replication lag by time and log position.
- Log sent/received/applied positions.
- Pending transaction/event count.
- Snapshot/rebuild duration.
- Catch-up throughput.
- Conflict and read-repair counts.
- Replicas ejected from read pools or write quorums.

### 11.3. Service Metrics

Simultaneously collect:

- Request success rate and error rate.
- p50/p95/p99 latency.
- Throughput and in-flight requests.
- Timeouts, retries, and circuit breaker states.
- Queue depth and backlog age.
- SLIs/SLOs during partitions and post-recovery.
- Time from fault to service recovery.

Attach experiment IDs, node IDs, regions, transaction IDs, and timestamps to correlate faults with metrics. Avoid putting high-cardinality transaction IDs or request IDs in metric labels; use logs or traces instead.

### 11.4. RTO and RPO

Measure RTO until the service meets defined operational criteria, not just until a new leader is elected. Measure RPO by reconciling transactions acknowledged pre-incident against post-recovery data.

Record separately:

- Fault start time.
- Detection time.
- Quorum loss/recovery times.
- New leader ready time.
- Routing/read-write path operational time.
- Time SLIs meet thresholds.
- Last surviving acknowledged transaction.
- Acknowledged transactions missing after recovery.
- Replica catch-up and reconciliation durations.

## 12. Example: Three-Replica Cluster

Suppose a datastore has three replicas A, B, and C. Design requires two members to confirm write decisions. A is currently leader; B and C are followers.

Under normal conditions:

- Clients send writes to A.
- A replicates logs to B and C.
- Per commit policy, writes are acknowledged once quorum criteria are met.
- Clients read from primary or replicas per consistency policy.

When C stops:

- A and B can still form a majority in a three-member group if membership and consensus state are valid.
- Writes can proceed per commit policy.
- Measure lag and verify C is not treated as ready upon returning.

When networking splits A from B and C:

- A has only one member on its side and lacks a majority of two.
- B and C can reach a majority and elect a new leader if the protocol permits.
- A must be prevented from committing new writes.
- When A reconnects, A must follow the current leader and sync logs before participating.

Suppose a transaction was acknowledged to a client prior to the partition. Post-recovery, that transaction must survive per the durability contract. A transaction timing out right as the partition hit may have an unknown outcome; query by transaction ID rather than assuming it failed.

This example illustrates majority consensus in a three-member group. A datastore using read/write quorums or multi-leader replication may react differently; adapt the scenario to the exact rules of the system under test.

## 13. Common Testing Mistakes

- **Equating online replicas with consistent replicas:** nodes can run while holding stale data.
- **Applying one quorum formula to every architecture:** read/write quorums and consensus quorums have different semantics.
- **Measuring only average replication lag:** acknowledged transactions at the log tail can still be lost.
- **Treating acknowledgements as durability:** without knowing the commit point or confirming replica count.
- **Not testing quorum loss:** failing to uncover split-brain or fail-open behavior.
- **Not testing old nodes:** returning nodes might write using stale authority or epochs.
- **Adding replicas to read pools too early:** clients receive stale data outside contract bounds.
- **Not testing membership changes:** quorum reconfiguration can introduce unsafe transition windows.
- **Testing only node crashes:** overlooking asymmetric network partitions.
- **Not testing concurrent writes:** conflicts can drop business updates.
- **Not reconciling transactions:** green dashboards hide missing acknowledged writes.
- **Not testing catch-up:** replicas may fall permanently behind or overload the cluster on rejoin.

## 14. Test Report Checklist

| Category | Verification Questions |
|---|---|
| Topology | Leader-follower, multi-leader, or leaderless; what are replica factor and failure domains? |
| Quorum | Is quorum used for consensus, commits, or read/write; what are exact criteria? |
| Replication | Sync, async, or semi-sync; what does acknowledgement mean? |
| Consistency | How are read/write consistency and read-your-writes committed? |
| Baseline | Have membership, leader, lag, log positions, SLIs, and latencies been recorded? |
| Faults | Were node loss, partitions, delays, packet loss, quorum loss, and failovers tested? |
| Safety | Were there any split-brain, lost acknowledged writes, duplicates, or stale overwrites? |
| Liveness | Did quorum, leadership, reads/writes, and catch-up recover within bounds? |
| Data | Were transaction IDs, versions, sequences, and invariants reconciled? |
| RTO/RPO | Measured against service recovery and acknowledged transactions? |
| Observability | Can elections, quorums, lag, commits, retries, and fault experiments be correlated? |
| Rejoin | Do replicas catch up before receiving traffic or write authority? |

## 15. Conclusion Template

**Model:** [leader-follower, multi-leader, leaderless, or consensus; replica factor and failure domains].

**Quorum:** [quorum meaning, required members, read/write/commit rules, and behavior on quorum loss].

**Replication:** [sync/async/semi-sync, acknowledgement semantics, lag, and catch-up].

**Faults:** [node loss, partitions, latency, packet loss, replica delay, or membership changes].

**Safety:** [leader uniqueness, fencing, acknowledged writes, conflicts, duplicates, and stale reads].

**Liveness:** [quorum recovery, elections, read/write availability, replica rejoins, and backlogs].

**RTO/RPO:** [measurement milestones, observed values, acknowledged transactions, and missing data].

**Evidence:** [metrics, logs, traces, node/region IDs, transaction IDs, log positions, and reconciliation].

**Limitations and conclusion:** [what was proven, untested cases, assumptions, and next actions].

## 16. Key Takeaways

Replication creates and maintains copies; quorum defines criteria for accepting decisions or operations. Understand whether a system uses leader-follower, multi-leader, leaderless, or consensus models before choosing formulas or test criteria. Synchronous and asynchronous replication have different acknowledgement, latency, and RPO semantics.

Testing must inject node failures and network partitions while verifying quorums, leadership, fencing, replication lag, stale reads, failovers, and rejoins. Evidence must combine cluster metrics, log positions, acknowledged requests/transactions, and business data reconciliation. Online replicas or green dashboards do not prove data converged; reaching quorum does not guarantee every write is durable unless commit policies are verified. Only when safety, liveness, consistency, and RTO/RPO are verified against the real system model do results reflect distributed system reliability.
