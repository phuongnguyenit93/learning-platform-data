# Network Partition Recovery and Conflict Resolution

## Objective

Network partitions occur when groups of nodes cannot communicate with each other or can communicate only partially. A database cluster may split into two replica groups; two regions may lose connectivity; a service may reach its gateway while failing to reach quorum; or a one-way link failure may let node A reach node B while B's responses never arrive at A. During that time, each group may observe a different system state.

When connectivity recovers, nodes must converge to a valid data state. If both sides accepted writes during the partition, the system may contain conflicting updates. If one side continued serving while the other was isolated, selecting winning data, merging changes, or compensating business actions must obey designed rules. Simply restoring network links does not mean data is consistent.

This lesson belongs to the **Distributed Consistency** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers understanding network partitions, choosing read/write behaviors during disconnection, using quorums and fencing to avoid split-brain, detecting and resolving conflicts, resyncing replicas, testing failover/failback, and verifying data against RPO/RTO. The goal is designing experiments proving the system recovers safely from partitions without silently losing updates or producing invalid business states.

## 1. What Is a Network Partition?

A network partition is a condition where a subset of nodes or failure domains cannot exchange required information with the rest of the system for some period. Nodes may stay healthy—CPU and disks continue running—yet messages between groups are dropped, delayed, or unacknowledged.

A partition can be:
- **Bidirectional:** neither group can communicate with the other.
- **Unidirectional:** A can send to B, but responses from B never reach A, or vice versa.
- **Pairwise:** certain links fail while other links remain healthy.
- **Regional/zonal:** a region or availability zone is isolated from the rest.
- **Control plane vs. data plane:** nodes miss coordination commands while application traffic still flows, or vice versa.

A network partition differs from a stopped node. An isolated node can continue handling received requests, keeping local data, and even accepting writes if design allows. This divergence in observation and decision-making across node groups creates the risk of split-brain and conflicts.

### Distinguishing Partitions from High Latency

High latency, packet loss, or connection resets may be symptoms leading to partitions, yet do not always form a clean, stable partition. A slow link can cause timeouts for some requests while others succeed. Systems must test all of:
- Complete communication loss.
- Percentage-based packet loss.
- Latency spikes exceeding timeouts.
- Repeated connection resets.
- Unidirectional traffic blocks.
- Flapping links and partial recovery.

Testing only hard network disconnects can miss bugs caused by asymmetric timeouts, retries, and unknown outcomes.

## 2. How Do Network Partitions Affect Distributed State?

In systems with multiple replicas, each node holds part of the state or a copy of the data. When communication breaks down:
- Nodes miss the latest updates from the other side.
- Leaders may lose the ability to confirm quorums.
- Followers stop receiving log entries or heartbeats.
- Two groups may simultaneously believe they have authority to serve.
- Different clients may be routed to different sides.
- Retries may deliver the same logical operation to multiple replicas.
- Clock or timeout differences may cause nodes to evaluate leader leases differently.

A network failure can therefore turn into a data consistency failure, even while individual nodes return seemingly valid responses.

### Three-Node Cluster Example

Suppose a cluster has nodes A, B, and C, with A as leader and B and C as followers. If A separates from B and C:
- A may lose quorum.
- B and C may elect a new leader per consensus protocol.
- If A keeps accepting writes without fencing, the two sides build divergent write histories.
- When networking heals, the system must decide which log is accepted and discard or reconcile invalid writes.

Under a proper consensus protocol, a side lacking quorum normally cannot commit new writes under the same semantics. Yet applications, caches, queues, or external side effects outside consensus may still run and generate conflicts. Therefore, inspect the entire business path, not just database leader status.

## 3. Consistency vs. Availability Trade-Offs During Partitions

When the network partitions, a distributed system must choose which group continues serving and which consistency level is guaranteed. The CAP theorem states that during a partition, a system trades off between answering requests (availability) and guaranteeing consistency as defined by the CAP model.

Understand the exact scope:
- **Consistency in CAP** generally refers to linearizability of read/write operations in the considered model, not every notion of consistency in a system.
- **Availability in CAP** formally means every request to a non-failing node receives a valid response within finite time.
- **Partition tolerance** is the ability to keep operating when messages between nodes may be arbitrarily dropped or delayed.

In practice, many systems choose strong consistency for some operations and accept degraded/available behavior for others. Some allow local writes while disconnected and merge later. Every choice has data consequences and must be explicitly documented.

### Selectable Behaviors

| Policy | During Partition | Pros | Risks/Limitations |
|---|---|---|---|
| Quorum/consistency first | Only the quorum side commits | Avoids two accepted write histories | Minority side may reject writes or fresh reads |
| Leader-only | Only the valid leader writes | Clear write ownership | Requires proper election and fencing |
| Read-only degraded | Allows local reads, blocks writes | Preserves partial serving capacity | Read data may be stale |
| Multi-writer | Multiple sides continue accepting writes | Higher availability under partition | Requires conflict resolution and domain semantics |
| Fail closed | Rejects unguaranteeable operations | Protects invariants | Reduces availability |
| Bounded fail open | Allows low-risk or provisionally buffered operations | Keeps certain features running | May need merges, compensation, or reconciliation |

No single policy fits all data. Content feeds may accept eventual consistency; money transfers or inventory deductions may need to reject operations when unique write authority cannot be verified.

## 4. Defining Consistency Contracts per Operation

Before testing partitions, write down each operation's contract. A single service may handle multiple operation types with differing requirements.

Examples:
- Reading user profiles can tolerate seconds of staleness.
- Updating display names can permit offline writes and later sync.
- Deducting inventory must prevent overselling.
- Writing ledgers must prevent double debits/credits.
- Creating orders needs idempotent identity and clear terminal states.
- Updating workflow state needs version or transition checks.

### What the Contract Must Describe

- Is the operation allowed to read during a partition?
- Does it read from local replicas or require latest state?
- Are writes permitted on a non-quorum side?
- If local writes are accepted, are they provisional or committed?
- When is the caller notified of success?
- Which key can callers use to retry?
- How are conflicts detected and resolved?
- Which operations must be rejected to protect invariants?
- What is the target convergence time?
- What data loss is allowed under RPO?

Contracts must be tested at both API and storage layers. Never let HTTP 200 mask writes that are only buffered in memory or unreplicated relative to promised guarantees.

## 5. Quorum and Write Authority in Replica Clusters

Quorum is the minimum number of votes or nodes needed for a decision to be accepted. In consensus systems, quorums ensure overlapping membership across majorities, preventing two independent groups from committing conflicting histories under the same epoch/term.

For an \(N\)-node cluster with simple majority quorum:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

For example, a three-node cluster requires two votes; a five-node cluster requires three votes. This illustrates majority quorum; real setups may use weighted quorums, joint consensus, or other rules.

### Quorum Alone Does Not Solve Every Conflict

Quorum protects protocol decisions within replication/consensus boundaries. It does not automatically protect:
- Side effects calling external systems.
- Independently written caches.
- Two services updating a business entity without version checks.
- Multi-region stores using multi-writer semantics.
- Files or objects written outside transactions.
- Client retries after timeouts without idempotency.

Clearly identify the authoritative source for every data type.

### Testing Quorum

- Isolate one node from the rest.
- Isolate a minority group from quorum.
- Isolate the leader from the majority.
- Break connections between followers.
- Restore networking incrementally.
- Observe leader elections, terms/epochs, and commit indexes.
- Verify the non-quorum side does not commit writes violating the contract.
- Verify clients never get false success for uncommitted writes.

If the cluster still accepts writes on the minority side, confirm whether that reflects intentional multi-writer design or a fencing/quorum defect.

## 6. Preventing Split-Brain with Leader Leases and Fencing

Split-brain happens when two nodes or groups simultaneously believe they hold authority to coordinate or write to the same resource. This can create two divergent update histories.

### Common Causes

- Old leader misses heartbeats yet keeps executing.
- New leader is elected without revoking the old leader's authority.
- Leases expire on unsynchronized clocks.
- Clients cache the old leader's address.
- Proxies or service discovery propagate slowly.
- External systems still accept commands from the old leader.
- Failover scripts promote a replica without fencing the old primary.

### Fencing Tokens

A fencing token is a monotonically increasing value or generation granted to each new ownership term. Protected resources accept operations only from the latest valid token. When an old leader returns with a stale token, operations are rejected.

Example:
- Leader A holds token 41.
- A is isolated and leader B receives token 42.
- Storage accepts only token 42 or higher.
- A sends a write with token 41 after networking recovers.
- Storage rejects A's write.

Fencing works only if every write path to the resource validates the token or an equivalent guard. Checking leases solely inside the application without downstream verification is insufficient to block stale leaders from creating side effects.

### Testing Stale Leaders

1. Record the current leader and token/epoch.
2. Isolate the leader from quorum while keeping its process alive.
3. Verify the remaining group elects a new leader.
4. Attempt writes from the old leader.
5. Verify storage or target services reject the stale token.
6. Restore networking.
7. Verify the old node syncs state and does not reclaim write authority unilaterally.
8. Inspect logs and audit trails for every promotion and fence event.

## 7. Detecting Conflicts When Multiple Sides Update Concurrently

A conflict occurs when two or more updates cannot be applied simultaneously under data or business rules. Not all concurrent updates are conflicts; if they modify independent fields or commute (e.g., additive deltas), they can merge automatically.

Examples:
- Two regions simultaneously update an order's shipping address.
- Two replicas both deduct inventory from the same starting balance.
- One node transitions an order to `CANCELLED` while another transitions it to `SHIPPED`.
- Two clients edit the same document.
- An older event arrives late and overwrites a newer value.

### Classifying Conflicts

- **Write-write conflict:** two writes compete on the same data.
- **Lost update:** one update is silently overwritten undetected.
- **Concurrent version conflict:** two versions diverge from a common ancestor with different changes.
- **Semantic conflict:** individually valid changes that cannot jointly be true in business logic.
- **Duplicate effect:** one logical command produces multiple side effects.
- **Ordering conflict:** updates arrive out of order and regress state.

Classification guides resolution strategies. Last-write-wins may suffice for certain preference fields, yet is unsafe for balances, stock, or workflow state without explicit contracts.

## 8. Using Versions, Revisions, and Vector Clocks to Detect Update Relationships

A standalone data value cannot tell whether two updates are causally related or concurrent. Versions and causal metadata distinguish them.

### Monotonic Versions

Increment the version on every aggregate update. Clients send the version they read; the server accepts the update only if the current version still matches.

Example:

~~~text
Client A reads version 7
Client B reads version 7
Client A writes version 8 -> accepted
Client B writes based on version 7 -> conflict
~~~

Optimistic concurrency control stops B from silently overwriting A. The application can ask B to re-read and merge changes.

Simple versioning works when a single authoritative issuer manages versions. In multi-writer setups, each side may generate local versions that cannot be compared directly without extra metadata.

### Vector Clocks

Vector clocks maintain per-node/replica counters to capture causal relationships. Two vectors reveal whether:
- One version happened before another.
- Two versions are causally ordered.
- Two versions are concurrent and cannot be causally ordered.

Illustrative example:

| Replica | Version A | Version B | Interpretation |
|---|---|---|---|
| East | (3, 1) | (4, 1) | B can be a descendant of A |
| West | (2, 2) | (3, 2) | B can be a descendant of A |
| East/West | (4, 1) | (3, 2) | Neither vector dominates; concurrent |

Vector clocks detect concurrent versions but do not decide which business value is right. A merge policy is still needed.

### Limitations and Overhead

- Metadata grows with the number of replicas or writers.
- Replica membership changes require handling.
- Pruning vectors can sacrifice causal precision.
- Clients or services must carry metadata across reads and writes.
- Cannot replace business invariants.

Use vector clocks when causal detection in multi-writer setups is needed; use simple revisions when a single reliable version source exists and contracts only need optimistic concurrency.

## 9. Conflict Resolution Strategies

Pick strategies based on data semantics. Do not force one algorithm onto every record type.

### Last-Write-Wins (LWW)

LWW picks the update with the newest timestamp or version. Simple for overwritable values like certain preferences or display states.

Risks:
- Node clock skew.
- Two writes carrying identical timestamps.
- A genuinely newer write carrying a smaller timestamp.
- Valid updates discarded without audit trails.
- Semantic conflicts unsolvable by time alone.

If using LWW, specify clock sources, tie-breakers, timestamp semantics, and clock-skew detection. Never rely on wall-clock timestamps as absolute ordering for critical transactions without guarantees.

### Application-Level Merge

The application understands data meaning and merges by business rules. Examples:
- Union tag lists.
- Preserve both edits for user selection.
- Sum deltas instead of overwriting absolute totals.
- Reject illegal state transitions.
- Trigger compensating workflows when two actions cannot coexist.

Often better suited for semantically rich data, though it demands thorough testing and possibly user intervention.

### CRDTs

Conflict-free Replicated Data Types (CRDTs) are data structures designed so updates merge via mathematical operations guaranteeing replica convergence, typically without requiring global ordering for every update.

Examples:
- G-counters for grow-only counters.
- PN-counters for increment/decrement with appropriate component structures.
- OR-sets or add-wins/remove-wins sets for collections.
- Certain maps/registers with deterministic value-selection rules.

CRDTs are not automatic cures for all data. An inventory counter allowing negative values may converge while violating business rules. A set may converge without enforcing "only one user may reserve a seat." Choose CRDTs based on invariants and operation semantics.

### Manual Resolution / Quarantine

For high-impact conflicts or unsafe automatic merges, retain versions, mark records as conflicted, and require controlled handling. Define owners, handling SLAs, audit trails, and safeguards preventing conflicted records from corrupting ongoing business logic.

### Strategy Comparison

| Strategy | Best Fit | Risks to Test |
|---|---|---|
| LWW | Overwritable values are acceptable | Clock skew, lost updates |
| Optimistic concurrency | Single authoritative version source | Callers must handle conflicts/retries |
| Application merge | Clear business rules | Merges violating invariants |
| CRDT | Operations designed to commute/merge | Wrong data type choice, metadata growth |
| Manual/quarantine | Sensitive or unresolvable conflicts | Conflict backlogs and resolution times |

## 10. Conflict Resolution Must Preserve Business Invariants

A merge algorithm can make replicas converge yet still leave invalid data. For instance, two regions both read inventory 1 and each sells one unit during a partition. After merging, quantity might become -1 or both orders remain confirmed despite only one unit existing.

Check invariants before and after merging:
- Non-negative balances if business rules require it.
- No dual owners for exclusive resources.
- State transitions follow legal graphs only.
- Total debits and credits balance.
- Reservations never exceed capacity.
- Every logical command produces at most one effect.
- Versions never decrease.
- References never become orphaned.
- Parent-child relationships remain intact.

### Distinguishing Convergence and Correctness

- **Convergence:** replicas eventually hold identical state per the algorithm.
- **Correctness:** that state satisfies contracts and business invariants.

A system can converge rapidly onto wrong state. Reports must verify both.

## 11. Reconciliation After Network Recovery

Reconciliation compares and harmonizes state across replicas or data sources after a partition. The goal is spotting missing, duplicate, conflicting, or unmergeable data.

### Basic Steps

1. Identify affected replicas, regions, and partition timeframe.
2. Capture watermarks, log positions, epochs, and versions on each side.
3. Collect events/updates generated during the partition window.
4. Compare IDs, versions, and causal metadata.
5. Classify updates as duplicates, ancestor/descendant, concurrent, or invalid.
6. Apply the defined merge policy.
7. Quarantine conflicts that cannot resolve automatically.
8. Verify invariants and business state.
9. Measure lag and convergence duration.
10. Save the reconciliation report along with before/after evidence.

### Do Not Compare Row Counts Alone

Two replicas can share identical record counts while holding different values. Reconciliation should combine:
- Primary keys/record IDs.
- Versions or sequences.
- Partition hashes/checksums.
- Event IDs and transaction IDs.
- Business invariants.
- Aggregate totals.
- Tombstones and delete markers.
- Conflict/quarantine states.

Hashes locate differences; they do not explain how to merge properly.

### Tombstones and Delete Conflicts

If one replica deletes a record while another updates it, the system needs delete/update conflict rules. Immediate physical deletion erases evidence that the record was deleted. Tombstones keep deletion markers for a retention period or per datastore semantics.

Test:
- Deletes replicate to all sides.
- Stale updates arriving after deletes.
- Tombstones expiring while a replica remains offline.
- Whether rejoining old replicas resurrect deleted records.
- Whether tombstone cleanup is safe alongside replication lag and backup restores.

## 12. Failover, Failback, and Cluster Rejoin

Failover transfers serving authority from a failed node/region to another. Failback returns the system to its intended topology or primary after incident resolution. Both require checking fencing, replication state, and consistency.

### Failover

Before promoting a new node:
- Determine whether the old primary still holds write authority.
- Fence or revoke the old primary's authority.
- Verify the new replica has sufficiently recent data per policy.
- Check log positions/commit indexes.
- Publish new endpoints and update routing.
- Measure interruption durations and failed requests.
- Test client retries/idempotency.

Never promote a replica merely because health checks pass. Know which log position it reached and what data might be lost under RPO.

### Failback

When the old primary returns:
- Never let the old node reclaim primary authority automatically.
- Resync from the authoritative source.
- Handle local data generated during the partition.
- Verify epochs/fencing tokens.
- Wait for replica catch-up.
- Perform planned primary transfer if required.
- Monitor routing, replication lag, and error rates post-switch.

Failback is not simply turning the old node back on. If it contains unacceptable write histories, isolate or discard them through controlled procedures after preserving evidence.

## 13. Measuring RPO, RTO, and Convergence Time

Post-partition recovery requires multiple timing and data metrics. Do not lump every objective into a single generic "recovery time."

- **RTO (Recovery Time Objective):** target duration to restore defined functionality.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a time window or data point.
- **Failover time:** duration to switch to the serving node/region.
- **Replication lag:** update delay between primary and replicas.
- **Convergence time:** duration for replicas to converge per consistency contract after connectivity returns.
- **Conflict resolution time:** duration to detect and resolve conflicts.
- **Backlog drain time:** duration to process events/tasks queued during the partition.

### Timeline to Record

- `T0`: partition starts.
- `T1`: system detects partition.
- `T2`: quorum/leader or degraded policy activates.
- `T3`: failover completes or operations become restricted.
- `T4`: network begins recovering.
- `T5`: nodes permitted to rejoin.
- `T6`: replication catch-up reaches target watermark.
- `T7`: conflict resolution completes.
- `T8`: invariants and reconciliation verified.
- `T9`: service returns to normal state.

RTO may stop once critical functions resume, while convergence time continues running. RPO must be verified using actual lost vs. retained events/transactions, never inferred from replication lag metrics alone.

### Verifying Data Against RPO

- Generate transactions with IDs and timestamps/sequences.
- Record transactions acknowledged to callers.
- Induce partition and failover.
- Post-recovery, reconcile acknowledged transactions against durable data.
- Identify missing, duplicate, or unresolved transactions.
- Calculate actual recovery data point.
- Compare against defined RPO.

If a caller received success for a write yet that data vanished after failover, examine durability/ack semantics; do not merely report that failover time met RTO.

## 14. Designing a Fault Injection Matrix for Network Partitions

Do not test only one disconnect type. Partitions take varied shapes with topology-dependent impacts.

| Scenario | How to Induce | What to Verify |
|---|---|---|
| Leader isolated | Block leader from quorum while keeping process alive | New leader elected; stale leader fenced |
| Minority isolated | Isolate one node from majority | No commits violating consistency contract |
| Split cluster into two groups | Block communication between two failure domains | No split-brain outside policy |
| Unidirectional | Block responses or requests in one direction | Timeouts and write authority handled properly |
| Packet loss | Drop a percentage of packets | Retries cause no duplicates or overload |
| High latency | Add delay exceeding timeouts | Unknown operation outcomes handled safely |
| Connection flap | Repeatedly drop/reopen links | No runaway leader elections or failovers |
| Region isolation | Sever inter-region connectivity | Multi-region policies and write ownership hold |
| Control plane loss | Block control plane while keeping data plane | Nodes never claim invalid authority |
| Data replication delay | Throttle replication links | Read/write consistency and RPO hold |
| Partial recovery | Restore certain links first | Rejoin and catch-up do not taint data |
| Stale replica rejoin | Return old node after extended outage | Snapshot/log catch-up and fencing work |
| Concurrent writes | Allow multi-side writes per design | Conflict detection and merges keep invariants |
| Delete/update race | Delete on one side, update on the other | Tombstones and conflict policies work |

### Sample Scenario: Cross-Region Partition

**ID:** `DIST-PARTITION-REGION-01`

**Objective:** Verify two regions do not produce invalid business state when disconnected and converge after recovery.

**Preconditions:**
- Two regions with clear replicas and routing.
- Documented consistency contract per operation.
- Unique ID for every logical operation.
- Observable replication lag, versions, conflicts, and failovers.
- Kill switches and stop conditions in place.
- Test dataset with a manifest for reconciliation.

**Execution:**
1. Run baseline workload and record watermarks in both regions.
2. Sever inter-region links per defined fault rule.
3. Send read/write operations to each region.
4. Check which operations are accepted, rejected, or marked provisional.
5. Issue concurrent potentially conflicting updates within test scope.
6. Monitor leaders/quorums, retries, event logs, and client responses.
7. Restore connectivity incrementally.
8. Allow replication to catch up and detect conflicts.
9. Run reconciliation and merge per policy.
10. Verify invariants, unique operations, and final state.
11. Execute failback if in scope, then verify routing and write authority.

**Pass Criteria:**
- No two primaries accept writes against policy.
- Rejected/provisional operations respond per contract.
- No acknowledged writes lost beyond RPO.
- Conflicts detected and resolved or quarantined.
- No duplicate side effects outside policy.
- Replicas converge within target duration.
- Business invariants hold after merge.
- Stale nodes do not write after losing authority.
- RTO, RPO, and convergence time backed by evidence.

## 15. Observability and Evidence During Experiments

Observe networking, consensus, replication, applications, and business data simultaneously.

### Network Signals

- Packet loss, RTT, and retransmissions.
- Connection resets/timeouts.
- Link states and route changes.
- Network policies/firewall rules.
- Pairwise node connectivity ratios.
- When faults took effect and were removed.

### Consensus/Replication Signals

- Leaders/terms/epochs.
- Votes and quorum availability.
- Commit indexes/log positions.
- Replication lag.
- Snapshot/install progress.
- Writes rejected due to stale epochs/tokens.
- Rejoin and catch-up status.

### Application/Data Signals

- Request successes/rejections and timeouts.
- Idempotency/dedup hits.
- Conflict counts/types.
- Version regressions.
- Duplicate/missing logical operations.
- Reconciliation mismatches.
- Tombstones and delete resurrections.
- Queue backlogs and oldest ages.
- Business invariant violations.

### Correlation

Attach Experiment ID, Run ID, Fault ID, Region, Node ID, transaction/event IDs, and trace contexts to evidence. Avoid using unique IDs as metric labels if they inflate cardinality; use logs, traces, and manifests for granular queries.

Ensure clocks are synchronized or record clock offsets. For causal ordering analysis, wall-clock timestamps are insufficient; prefer system sequences, terms, versions, or causal metadata.

## 16. Distinguishing Acceptable Failures from Unacceptable Failures

During a partition, some requests may be intentionally rejected to protect consistency. That can be correct behavior. Conversely, a success response does not mean an operation committed durably per contract.

Outcome classifications:
- **Rejected:** system explicitly refused before accepting processing responsibility.
- **Accepted/Provisional:** accepted, but final state cannot yet be confirmed per contract.
- **Committed:** data committed within published durability scope.
- **Replicated:** data confirmed on required replicas/quorum.
- **Conflict:** multiple concurrent updates requiring resolution.
- **Compensated:** operation offset per workflow.
- **Unresolved:** final outcome not yet determined.
- **Lost:** operation confirmed per contract yet missing after recovery.
- **Duplicated:** one logical operation produced multiple business effects outside policy.

Reports must clarify how each category counts toward SLIs and RPO. Do not lump `rejected` and `lost` into one generic error count; they mean completely different things.

## 17. Stop Conditions and Environment Safety

Partition tests can impact shared dependent services. Before running:
- Precisely scope target nodes, subnets, regions, and rules.
- Confirm test environment and test data.
- Set stop conditions for error ratios, queue ages, data invariants, and capacity.
- Prepare a kill switch to lift faults.
- Confirm owners and testing windows.
- Have a plan to restore routes, policies, and write authority.
- Keep telemetry independent of the network paths under test.

Stop the experiment if:
- Faults spill outside defined targets.
- Safe leadership or write authority cannot be determined.
- Acknowledged data loss exceeds thresholds.
- Critical invariants are violated.
- Queues or resources hit hard limits.
- Telemetry drops, making state indeterminable.
- Kill switches or cleanup fail to work.

Do not widen faults once signs of lost control appear. Preserve evidence before manual recovery.

## 18. Combined Pass/Fail Criteria

| Category | Pass Condition | Fail Condition |
|---|---|---|
| Write ownership | Single valid write authority per consistency contract | Split-brain or stale writer accepted |
| Consistency | Reads/writes follow published semantics | Success responses violate contract |
| Durability | Acknowledged writes preserved within RPO | Acknowledged writes lost beyond RPO |
| Conflict detection | Concurrent updates detected | Lost updates or ignored conflicts |
| Conflict resolution | Merges keep invariants or conflicts quarantined | Convergence onto invalid business state |
| Deduplication | Retries/replays produce no duplicate effects | Duplicate business effects |
| Recovery | Replica catch-up and routing finish within deadline | Uncontrolled node rejoin with stale data |
| Failback | Write authority and topology transition safely | Old primary writes concurrently or overwrites data |
| Observability | Complete timelines and data lineage | Operations or conflicts untraceable |
| RTO/RPO | Measured and within targets | Exceeds targets or lacks evidence |

Lock acceptance criteria before running. If policies or merge rules change mid-testing, record a new version and do not mix before/after results as the same configuration.

## 19. Common Mistakes

**Assuming network recovery means data converged.** Replicas may still lag or hold conflicts. Wait for watermarks and reconciliation to complete.

**Checking only ping.** ICMP succeeding does not prove applications, quorums, or replication work. Test real operations.

**Letting both sides write without conflict policies.** Can cause lost updates or duplicate side effects. Define ownership, versions, and merge semantics.

**Believing quorum protects all side effects.** External APIs, caches, or other services may sit outside consensus. Check every boundary.

**Not fencing old leaders.** Stale nodes may keep writing upon network recovery. Enforce epochs/fencing tokens at target resources.

**Using timestamps as absolute ordering.** Clock skew causes LWW to pick wrongly. Use versions/causal metadata or defined tie-breakers.

**Using LWW for non-overwritable data.** Balances or stock require business invariants. Use transactions, reservations, or domain merges.

**Confusing convergence with correctness.** Identical replicas can still contain wrong data. Check invariants independently.

**Deleting tombstones too early.** Stale replicas can resurrect deleted records. Retention must span offline and replay windows.

**Failing back immediately when the old node comes online.** It may carry stale logs and stale authority. Rebuild/catch up and fence before accepting traffic.

**Not reconciling acknowledged writes.** Replication lag metrics do not prove each transaction survived recovery. Reconcile at ID level.

**Not measuring convergence time.** RTO may pass while conflict backlogs linger. Report serving recovery, catch-up, and reconciliation times separately.

## 20. Partition Recovery Testing Checklist

### Before the Experiment

- [ ] Consistency contracts defined per operation.
- [ ] Failure domains, topology, and replication modes documented.
- [ ] Quorum, leader election, and write ownership specified.
- [ ] Fencing/epochs enforced at every critical write path.
- [ ] Event IDs, transaction IDs, and versions traceable.
- [ ] Conflict policies match business invariants.
- [ ] RPO, RTO, and convergence targets defined.
- [ ] Datasets and baselines have independent reconciliation sources.
- [ ] Fault targets, stop conditions, and kill switches verified.

### During the Partition

- [ ] Test bidirectional, unidirectional, latency, packet loss, and connection flaps.
- [ ] Observe quorums, leaders, epochs, and replication logs.
- [ ] Verify minority side never writes against contract.
- [ ] Test concurrent writes and stale clients.
- [ ] Check timeouts, retries, and idempotency.
- [ ] Log accepted, rejected, provisional, and unresolved operations.
- [ ] Monitor conflicts, versions, and business invariants.

### After Network Recovery

- [ ] Stale leaders fenced before accepting writes again.
- [ ] Replicas catch up to required watermarks.
- [ ] Conflicts classified and resolved per policy.
- [ ] Tombstones/deletes never resurrected against rules.
- [ ] Reconciliation by ID, version, checksum, and invariants completed.
- [ ] No acknowledged writes lost beyond RPO.
- [ ] No duplicate business effects.
- [ ] Failback and routing verified if in scope.
- [ ] RTO, RPO, failover, convergence, and drain times reported separately.
- [ ] Evidence carries Experiment ID, Run ID, Fault ID, and timeline.

Recovering from a network partition requires more than reopening links between nodes. Systems must establish proper write authority, block stale leaders, detect concurrent updates, resolve conflicts per business semantics, and reconcile data once replicas converge. When consistency contracts, fencing, versioning, merge policies, and RPO/RTO are tested with controlled fault injection, teams can prove failover and failback do not silently lose or corrupt data.
