# Failover, Node Recovery, and Split-Brain Handling

In a distributed system, a server may stop operating, lose network connectivity, or become isolated from the rest of the cluster. To keep the service available, the system can transfer the primary role to a standby node. That process is called **failover**. When the old node comes back online, it must be verified and synchronized before rejoining the cluster; this is **node recovery** or node rejoin.

A severe risk arises when two nodes both believe they are the primary node and both accept data writes. This state is called **split-brain**. If the two sides create diverging write histories, merging the data back together can be very difficult or impossible to automate. Therefore, safe failover requires coordinating failure detection, election, quorum, fencing, write-authority control, and a controlled procedure for bringing the old node back.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects fault tolerance with distributed systems, replication, synchronization, durable storage, and reliability. We will distinguish machine failures from network failures, understand active-passive and active-active, evaluate RPO/RTO, use quorum and fencing to prevent two primaries, handle split-brain, recover old nodes, and run controlled failover drills.

## 1. Failover, node recovery, and split-brain

These three concepts describe three distinct phases:

- **Failover:** shifting traffic or serving authority from a failing node to an operational node.
- **Node recovery / rejoin:** repairing, restarting, and synchronizing a failed node so it can safely rejoin the cluster.
- **Split-brain:** two or more partitions of a system simultaneously act as independent primaries, accepting writes without a mechanism to unify history.

For example, a database cluster has primary A and standby B. A loses power; the coordinator determines B is eligible and promotes B. Later A reboots. A must not automatically resume accepting writes simply because its database process started up. It must be kept off the write path, have its data history verified, and synchronize with the current primary.

If A had actually only lost connectivity to the coordinator while still receiving requests from some clients, both A and B could accept writes. In that case, the cluster has entered split-brain.

## 2. Why does failover require more than a single health check?

A failed health check does not prove a server is dead. A node may:

- Have lost power or hit a kernel panic.
- Have a crashed database process while the machine is still running.
- Be suffering CPU, I/O, or garbage collection stalls and responding slowly.
- Have lost network connectivity to one group of clients while remaining reachable to another.
- Be isolated from the control plane by a firewall, route, or switch.
- Still be running yet unable to write to storage.
- Be partially hung: heartbeats continue while request processing makes no progress.

This is the difference between **liveness** (whether the system makes progress) and **reachability** (whether it can be contacted). In distributed systems, a silent node may have crashed or may merely be partitioned by the network. A failure detector usually produces a suspicion level based on timeouts and heartbeats; it has no absolute proof that the process is dead.

Therefore, failover decisions must combine multiple signals and an authorization protocol. Simply promoting a standby after a few missed heartbeats risks leaving the old primary still writing.

## 3. Failure detection: heartbeats, timeouts, and suspicion

Nodes typically send periodic heartbeats to peer members or a coordination service. If a heartbeat fails to arrive within a window, the node is marked suspected/unreachable.

| Parameter | Meaning | Trade-off |
|---|---|---|
| Heartbeat interval | Time between consecutive heartbeats | Too short increases traffic and load; too long slows detection |
| Timeout | Wait duration before suspecting a node failure | Too short increases false positives; too long raises RTO |
| Retry / threshold | Number of failures before changing state | Dampens brief noise, but delays detection |
| Health probe | Checks process or serving capability | Shallow probes can miss faults; deep probes add load |

Checks should be separated by level:

- **Process / liveness check:** is the process alive and responsive?
- **Readiness check:** is the node ready to accept requests for its current role?
- **Replication health:** does the node have sufficiently fresh data and is log replication progressing?
- **Quorum / control-plane health:** is the node authorized to participate in role decisions?
- **Storage health:** can the node read/write durably to its device or volume?

A node answering ping or an HTTP health endpoint does not mean it is safe to promote. Readiness for a primary must verify replication state, write authority, and cluster role.

## 4. Deployment models: active-passive and active-active

### Active-passive

One node handles primary writes; one or more standby nodes stay up to date on data and wait to be promoted.

Advantages:

- Write authority is typically centralized on a single primary.
- Role-transition workflow is relatively clear.
- Easier to apply unidirectional replication and fencing.

Limitations:

- Standby capacity may go underutilized for writes.
- Failover may take time for promotion, verification, and rerouting.
- Replication lag can lose some acknowledged writes if asynchronous replication is used.

### Active-active

Multiple nodes serve requests simultaneously and can accept writes. Implementations may use partitioning, multi-leader replication, consensus, or conflict-resolution mechanisms.

Advantages:

- Can distribute load across multiple nodes.
- Some operations continue serving when a node fails.

Limitations:

- Data ownership, write ordering, and conflict resolution must be clearly defined.
- Network partitions can create two incompatible write histories.
- You cannot simply put a load balancer in front of multiple independent primaries to get a consistent system.

Safe active-active requires an explicit consistency model. If data is partitioned by key and each partition has only one leader, the system can still have multiple leaders overall without allowing two leaders to write to the same partition.

## 5. Planned switchover vs. unplanned failover

A **planned switchover** transitions roles while the system is healthy and can coordinate:

1. Select a sufficiently up-to-date standby.
2. Throttle or halt new writes on the old primary.
3. Wait for in-flight transactions to finish or handle per policy.
4. Synchronize logs to a consistent milestone.
5. Transfer primary authority and update routing.
6. Verify the new primary accepts writes properly.
7. Demote the old primary to standby.

An **unplanned failover** occurs when the primary unexpectedly loses serving capability. The system must determine state, ensure the old node loses write authority, select an eligible replica, and shift traffic. Because waiting for full synchronization is not always possible, unplanned failover can incur an RPO greater than 0.

Switchover is usually easier to control because synchronization happens before role transfer. Sudden failover requires stricter safety guards because the cause and state of the old primary may be unknown.

## 6. RPO, RTO, and replication lag

Two metrics commonly describe recovery objectives:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed in time.
- **RTO (Recovery Time Objective):** the maximum desired duration for the service to return to operational state.

Failover RTO can be decomposed as:

\[
RTO \approx T_{detect}+T_{decision}+T_{fence}+T_{promote}+T_{route}+T_{verify}
\]

This is a planning decomposition; steps may overlap in some implementations.

RPO depends on how replication confirms data:

| Replication type | Characteristics | Risk during failover |
|---|---|---|
| Asynchronous | Primary confirms before standby receives full logs | Standby may lack the most recent writes |
| Synchronous | Commit waits for one or more standbys to confirm per config | Can increase latency or block writes when standbys are unavailable |
| Quorum / consensus replication | Commit requires durable persistence across enough members per protocol | Can guarantee no loss of committed entries if promoted from a valid quorum |

Never assume synchronous replication always yields RPO=0. You must know whether standbys acknowledge upon log receipt or durable flush, how many replicas must ACK, how the primary behaves on disconnect, and whether leader election guarantees selecting a replica holding committed history.

With async replication, lag can be measured in time, bytes, or LSN/offset. Average lag alone is insufficient for promotion decisions: you must verify whether the replica contains all acknowledged transactions per the durability contract.

## 7. Quorum: requiring enough votes to decide

A **quorum** is the minimum number of votes needed for a decision to be accepted, typically a majority of voters. With \(N\) voters, a majority quorum is:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Examples:

| Voter count | Majority quorum | Voters that can be lost while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

With three voters A, B, and C, if A loses connectivity to B while B can still reach C, only one side can hold a majority. The other side lacks quorum to make new decisions.

Quorum prevents two groups from both being recognized as a majority under a fixed voter configuration, because any two majorities must intersect in at least one voter. Consensus protocols such as Raft or Paxos rely on this principle to protect decision ordering.

### Two nodes and a witness

A two-voter cluster struggles to tolerate disconnects: each side has only one vote, so neither holds a majority. An independent **witness** or third voter creates a three-vote configuration, provided the witness resides in an appropriate failure domain and genuinely participates in the decision protocol.

A witness stores votes/metadata per design; it does not necessarily hold a copy of the data. It assists quorum decisions and does not replace a data replica.

## 8. Quorum does not automatically fence the old primary

Quorum determines which group holds decision-making authority in the control plane. Yet an isolated old primary may continue running, accepting connections from other clients, or writing to volumes unless blocked.

Thus, the system must guarantee that **only one epoch/leader is accepted by data components for writes**. A consensus protocol can prevent an old leader from committing new logs if every write requires quorum; however, shared storage, external services, or systems that do not check terms can still be mutated by the old primary.

Quorum and fencing solve two complementary problems:

- Quorum determines who holds coordination or commit authority.
- Fencing prevents the old holder from continuing to perform writes after authority has moved.

This is a core principle for preventing split-brain.

## 9. Fencing: disabling the old node before promoting

**Fencing** is a mechanism that blocks a suspected or deposed node from continuing to access resources where it could cause conflicts. Common methods:

- **STONITH (Shoot The Other Node In The Head):** the cluster controller powers off or resets the old node via BMC/IPMI or infrastructure management APIs.
- **Storage fencing:** revoking volume access permissions, using reservations, or locking at the storage layer.
- **Network fencing:** blocking the old node's access paths to clients, storage, or write services.
- **Process fencing:** terminating the process or container via a reliable management mechanism.
- **Application-level fencing:** every write must carry the current token/epoch; the write target rejects stale tokens.

Network fencing alone may be insufficient if alternate network paths exist. Killing a process is also insufficient if the process restarts itself. Fencing must cover the exact resources the primary can write to.

### Fencing tokens

A fencing token is a monotonically increasing generation number, such as 41, 42, 43. When a new leader is elected, it receives a new token. Storage or the write service stores the highest accepted token and rejects any request carrying a lower token.

~~~text
Leader A holds token 41
Leader B is elected with token 42
Storage accepts token 42
Late request from A with token 41 -> rejected
~~~

Tokens only work if the write target checks them atomically and refuses stale tokens once a newer token has been accepted. Generating an epoch number in the control plane without the storage layer enforcing it is incomplete fencing.

## 10. Epochs, terms, and leases

Leader election protocols typically use **terms**, **epochs**, or **generation numbers** to distinguish leadership eras. Each time a new leader is elected, the term increments. Nodes or log records from older terms are not recognized as holding current write authority.

A **lease** is time-bounded leadership authority. A leader may serve during its lease window; if the lease expires without renewal, it must stop accepting writes per the protocol contract.

Leases can simplify leader identification, but clocks and delays must be handled:

- Machine clocks can drift.
- Long pauses from scheduling or stop-the-world GC can cause a node to wake up after its lease already expired.
- Network delays can cause renewal messages to arrive late.
- An old node must not keep writing merely because its local clock thinks its lease is still valid.

Safe leases require bounded intervals, explicitly stated clock assumptions, safety margins, and typically pairing with fencing tokens/epochs at the write target. Never build a distributed lock solely from client-computed timestamps or expiration times.

## 11. How does split-brain form?

A typical scenario:

1. Primary A and standby B are synchronized.
2. The network between A and B partitions.
3. B stops receiving heartbeats from A and assumes A died.
4. The coordinator promotes B.
5. A is still running and still connected to a subset of clients.
6. Both A and B accept writes onto two diverging data branches.

~~~mermaid
flowchart TD
    A["Before incident: A is primary, B is standby"] --> P["Network partition"]
    P --> L["Group 1 still sees A"]
    P --> R["Group 2 sees B, loses contact with A"]
    L --> WA["A keeps accepting writes"]
    R --> PB["B is promoted and accepts writes"]
    WA --> S["Two independent write histories"]
    PB --> S
    S --> X["SPLIT-BRAIN"]
~~~

The cause does not have to be two machines failing simultaneously. Two sides holding different views of leadership while both retain a write path is enough.

Common causes:

- Overly short timeouts or hypersensitive failure detectors.
- Missing quorum or missing proper witness.
- Old primary left unfenced.
- Load balancers or clients keeping routes to the old primary.
- Shared storage lacking reservations/fencing.
- Active-active regions lacking conflict resolution.
- Operator manually promoting while the old primary is still active.

## 12. Consequences of split-brain

When two primaries write concurrently, data can diverge:

- One record is updated to two different values.
- Both sides issue the same ID or sequence number.
- A transaction commits on branch A but does not exist on branch B.
- Uniqueness constraints or balances are violated upon merging.
- External side effects such as payouts, emails, or shipments happen twice.
- One branch overwrites newer state from the other branch during resynchronization.

Not every split-brain immediately destroys data. However, once two histories have been observed by clients or caused external side effects, picking one branch can discard valid operations from the other.

Therefore, split-brain is a consistency and write-authority problem, not merely two processes running at once.

## 13. CAP and behavior during network partitions

In distributed systems, a network partition can prevent groups of nodes from exchanging information. A system must choose how to behave:

- Allow only the side with quorum to continue writing, while the minority side rejects or waits. This prioritizes a single consistent history per protocol.
- Allow both sides to continue writing to increase availability, accepting eventual consistency and resolving conflicts using application rules.

CAP does not mean a system simply picks any two of three properties in a naive sense. The key insight is that during a partition, a system cannot simultaneously guarantee that every request is served and every replica returns a single linearizable history for the same data.

For primary/standby databases requiring strong consistency, a side lacking quorum normally must halt writes. This is intentional behavior to prevent split-brain.

## 14. Active-active and conflict handling

In some systems, multiple regions or nodes are allowed to accept writes independently. There, having multiple leaders is not necessarily a bug; the question is whether the system clearly defines how to merge updates.

Strategies include:

- **Single-writer per key/partition:** each key or partition has only one write owner at a time.
- **Consensus per shard:** each shard's replicas use quorum to agree on order.
- **Conflict-free data types / CRDTs:** data structures with well-defined merge operations that converge.
- **Application-level conflict resolution:** using versions, disciplined timestamps, or business rules to decide outcomes.
- **Reject on conflict:** rejecting unmergeable updates and requiring manual resolution.

Last-write-wins is safe only when business semantics tolerate losing one of the concurrent updates and timestamps are handled properly. Unsynchronized physical clocks can pick the wrong version. For balances, inventory, or financial transactions, naive timestamp merging usually fails to preserve invariants.

## 15. Safe failover workflow

A failover workflow can be organized into these steps:

1. **Detect:** spot that the primary fails probes and gather signals from multiple sources.
2. **Assess:** determine whether this is a process crash, node failure, storage failure, or network partition; check quorum and replication state.
3. **Fence:** ensure the old primary cannot continue writing to relevant resources.
4. **Elect:** select the new leader/primary according to quorum, term, or cluster policy.
5. **Promote:** elevate an eligible replica to write authority, recover logs, and verify consistency.
6. **Route:** update service discovery, load balancers, proxies, or endpoints.
7. **Verify:** confirm only one valid writer exists, read/write requests succeed, and new replication starts.
8. **Communicate:** document the incident, RPO/RTO status, and details needed by operations.

~~~mermaid
flowchart TD
    A["Detect unhealthy primary"] --> B["Assess failure domain, quorum, and replication lag"]
    B --> C{"Valid decision authority?"}
    C -->|No| D["Keep writes in safe state, continue investigating"]
    C -->|Yes| E["Fence old primary"]
    E --> F["Elect and promote replica"]
    F --> G["Update routing"]
    G --> H["Verify single writer, data, and replication"]
    H --> I["Service running on new primary"]
~~~

Exact step ordering depends on the protocol. Some consensus systems ensure new leaders only commit via quorum and use terms to reject old leaders; shared-storage systems may require fencing the device before mounting the volume on the new node. Never skip safety preconditions merely to shorten RTO.

## 16. Which replica should be promoted?

The replica closest in wall-clock time is not necessarily the replica with the most valid history. Check:

- Does the replica belong to the quorum or contain all committed log entries?
- How far has its LSN/offset been received and flushed?
- Are there gaps in the WAL/binlog/replication stream?
- Is the replica still running recovery or replaying logs?
- Were any transactions acknowledged that have not yet reached this replica?
- Does the replica have checksum/page corruption or storage errors?
- Is there a newer epoch/term from an earlier failover?

In consensus systems, the protocol determines eligible candidates using terms and log completeness. With async database replication, operators may have to balance data freshness against integrity and decide acceptable RPO.

Do not pick a replica solely because its replication lag happens to be smallest at a moment if it fails the system's history/term requirements.

## 17. Node recovery: bringing the old node back to the cluster

When the old node restarts, a safe procedure typically includes:

1. Keep the node fenced or blocked from accepting writes.
2. Collect logs, crash dumps, and failure causes if investigation is needed.
3. Inspect storage, filesystem, checksums, and database state.
4. Identify the current epoch/term and active primary.
5. Compare the old node's log position against the authoritative history.
6. Choose synchronization method: replay missing logs, incremental resync, or full rebuild.
7. Place the node into follower/standby role.
8. Monitor replication until it catches up and passes readiness checks.
9. Allow the node to participate in voting or role eligibility only per cluster policy.

A node booting up successfully proves only that its process can run. It does not prove its data is valid, replication has caught up, or the node is allowed to accept writes.

## 18. Rejoin via log replay or rebuild?

### Incremental catch-up

If the old node's history is a valid prefix of the current primary's history and enough logs remain to catch up, it can pull and replay the missing logs.

Conditions:

- Compatible checkpoint/base state exists.
- Required logs are still retained.
- No divergence exists that replay cannot resolve.
- Node respects term/epoch and generates no writes while catching up.

### Full resynchronization

If the node diverged, lacks logs, has corrupted data pages, or cannot prove its state is a valid prefix, the safe path is taking a fresh copy from a snapshot/base backup of the current primary and replaying subsequent logs.

Full rebuild consumes bandwidth and time, yet is usually much easier to verify than attempting to splice two incompatible histories.

Never automatically replay an old branch's logs onto the new branch if both sides accepted independent writes. Log replay only resolves histories with a valid ancestor relationship; it does not automatically resolve business conflicts between two diverging branches.

## 19. Failback: returning the service to the original node

**Failback** means transferring the primary role back to the original node or site after it has recovered. Failback should be executed as a planned switchover:

1. Confirm the old node rejoined as standby and caught up.
2. Assess load, storage, network, and failure domains.
3. Notify or prepare clients for the switchover window.
4. Throttle/stop new writes during the role-transfer window per protocol.
5. Synchronize to a consistent checkpoint.
6. Fence the current primary if the procedure requires it.
7. Promote the target node and update routing.
8. Verify there is only one writer.
9. Re-establish replication in the new direction.

Do not fail back merely because the original node came back online. If the new primary is stable, bouncing back and forth creates extra risk and downtime with no operational benefit.

## 20. What to do if split-brain has already occurred?

When you discover two primaries have both accepted writes, the top priority is stopping histories from diverging further:

1. **Stop or restrict writes:** prevent both sides from making further changes; switch the application to read-only if necessary.
2. **Isolate and fence:** identify nodes/volumes/endpoints holding write access and block the unselected branch.
3. **Preserve evidence:** retain logs, snapshots, WAL/binlogs, audit records, and event timestamps from each branch.
4. **Determine authoritative history:** use quorum, term/epoch, commit index, transaction logs, and business rules to choose the canonical history.
5. **Classify diverging changes:** changes only in branch A, only in branch B, conflicts on the same object, and external side effects.
6. **Decide merge or discard:** apply business rules; never auto-merge if invariants could be violated.
7. **Rebuild replicas:** rebuild or resync the losing branch from the authoritative history.
8. **Verify:** check invariants, checksums, row counts, sequences, and side effects before reopening writes.
9. **Root-cause analysis:** fix the failure detector, quorum, fencing, or routing flaw that allowed split-brain.

Do not wipe logs or initiate bidirectional synchronization hastily. Doing so can destroy evidence needed for recovery and make conflicts harder to untangle.

## 21. Data conflicts are not just picking the newer record

Suppose two sides both update an inventory count:

- Branch A subtracts 2 items after confirming an order.
- Branch B subtracts 3 items after confirming another order.
- Both sides started from inventory 5.

Picking the latest value by timestamp keeps one branch and loses the order on the other. Adding the two deltas to yield inventory 0 works in this specific case, yet not every operation has a valid additive merge. For money transfers, ID allocation, bookings, or payments, merging requires checking business rules and side effects.

Maintain an audit/event log with idempotent identifiers to determine which operations ran. If an external side effect cannot be undone, the system may need a compensation workflow rather than a simple data rollback.

## 22. Client retries and ambiguous outcomes

During failover, a connection can drop after the server commits but before the client receives the response. The client does not know whether the operation succeeded.

If the client retries a non-idempotent request, the operation can occur twice: charging twice, creating two orders, or issuing the same shipment twice.

Measures:

- Use a unique idempotency key per business intent.
- Persist the request ID alongside its outcome in the same transaction.
- On retry, query status by key before re-executing.
- Distinguish pre-commit failures, post-commit failures, and ambiguous timeouts.
- Use a transactional outbox or equivalent for post-commit side effects.

Safe failover requires cooperation between server and client. Switching endpoints alone does not resolve in-flight requests or ambiguous commit outcomes.

## 23. Routing, DNS, and connection pools

After the primary changes, clients must locate the new endpoint. Common mechanisms:

- Moving a Virtual IP or floating IP to the new node.
- Load balancer updating healthy backends.
- Proxy / database router identifying the current leader.
- Service discovery updating endpoints.
- Updating DNS records, though clients and resolvers may cache them per TTL.

Some clients keep long-lived connection pools and continue using stale connections. There must be a way to close or invalidate connections to the old primary, while clients reconnect and re-verify role.

Readiness checks for write endpoints should verify primary role and current epoch. If a load balancer only checks whether a TCP port is open, it may keep sending writes to the old node.

## 24. Witnesses, control plane, and failure domains

Quorum is reliable only when voters and witnesses do not share a single failure domain prone to simultaneous loss.

For example, if all three voters sit in the same rack and switch, a rack failure takes out all three. If a witness runs on the same host as the primary, losing the primary loses two votes at once.

When designing:

- Spread voters across independent racks/zones whenever possible.
- Evaluate latency and reachability across zones.
- Protect the control plane from sharing the exact same partition path as the data plane.
- Ensure the witness does not become a single point of failure.
- Test single-zone loss and cross-region link loss scenarios.

Never place quorum members in locations that differ only by hostname while sharing power, switches, or storage.

## 25. Monitoring and alerting

| Group | Metrics |
|---|---|
| Failure detection | Heartbeat delay, timeouts, false suspicions, node flapping |
| Quorum | Reachable voters, quorum availability, election count, term/epoch |
| Replication | LSN/offset lag, pending bytes, replay delay, apply errors |
| Fencing | Fence duration, fence outcome, rejected tokens/epochs |
| Failover | Detect/promote/route times, failover count, promotion errors |
| Client | Connection resets, retries, timeouts, ambiguous commits, and duplicate requests |
| Data integrity | Checksum errors, divergence, conflict counts, invariant violations |
| Capacity | WAL/archive growth, storage latency, free disk space |

Alerts should distinguish node down, node suspected, lost quorum, high replication lag, fencing failure, and more than one endpoint claiming primary. These alerts carry different severities and responses.

A cluster with two nodes both reporting primary is a critical signal; halt writes and investigate before letting automation continue.

## 26. Sample failover runbook

Runbooks must be tailored to the specific database/cluster, but can follow this framework:

### Before promotion

- Identify the current primary and the endpoint clients are using.
- Verify quorum, witness, and term/epoch.
- Check replication position and commit status.
- Determine whether the old primary still accesses storage or clients.
- Execute fencing using the tested mechanism.
- Record expected RPO and who is authorized to approve if data loss is possible.

### During promotion

- Promote exactly one eligible replica.
- Verify the database completed recovery/replay.
- Verify the new node holds write authority for the current epoch.
- Update routing and drain/refresh connection pools.
- Run small, controlled, idempotent read/write checks.

### After promotion

- Confirm no old primary is still accepting writes.
- Establish replication from the new primary.
- Monitor lag, error rate, latency, and log disk usage.
- Record timeline, actual RPO, actual RTO, and operational decisions.
- Plan node recovery and failback separately.

If quorum or fencing cannot be verified, halt automatic promotion and escalate to a controlled incident procedure. A service temporarily pausing writes can recover; two diverging write histories can cause hard-to-reverse data loss.

## 27. Practice: simulating a network partition

Consider a cluster with three voters A, B, and C:

- A is leader; B and C are followers.
- A and B lose connectivity to each other.
- B can still reach C.
- A still has connections from some existing clients.

Analyze:

1. Which group holds majority quorum?
2. Can B and C elect a new leader under a majority protocol?
3. What prevents A from continuing to write to storage?
4. If A still has client connections but lacks quorum, how must writes be handled?
5. When the network recovers, what must A do before rejoining?

Hints:

- Group B+C has two of three votes, so it can form a majority if protocol and logs permit.
- A holds only one vote and must not commit new decisions under quorum.
- Fencing tokens/terms or storage fencing must stop A from writing under stale authority.
- A must step down, adopt the new term, and catch up from authoritative history before becoming ready.

## 28. Practice: testing node recovery

A safe drill can be run in a lab environment:

1. Build a primary/standby cluster with test data and replication.
2. Record initial LSN/offset, transaction ID, and quorum state.
3. Abruptly stop the primary or sever a selected network path.
4. Observe failure detector, election, and fencing.
5. Verify the standby promotes per design conditions.
6. Send requests with idempotency keys and check post-failover results.
7. Restart the old node in a non-writing state.
8. Observe the old node rejoin, replay logs, or full resync.
9. Verify only one primary exists and data converges.
10. Practice planned failback and record measured RPO/RTO.

Never attempt to induce split-brain on production systems holding real user data. Fault injection requires bounded scope, an abort plan, snapshots/backups, and explicit rollback criteria.

## 29. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Missing a heartbeat means the node is dead | It may just be a network partition or a slow node |
| Promoting a standby is enough for safe failover | Quorum, replication state, fencing, and routing must all be checked |
| Quorum automatically shuts down the old primary | Quorum decides authority in the control plane; protocols/tokens/fencing are needed to block stale writes |
| Synchronous replication always guarantees RPO=0 | Also depends on ACK conditions, durable flush, and replica selection during failover |
| An old node booting up can immediately take writes | It must rejoin the right epoch and synchronize with authoritative history |
| Checkpoints or restarts will auto-resolve split-brain | Diverged histories require choosing an authoritative source and resolving conflicts |
| Last-write-wins can always merge data | It can drop transactions or violate business invariants |
| Failback should happen as soon as the old primary is online | Catch-up and a planned switchover are needed |
| Load balancer checking TCP port is enough | Write endpoints must verify role/readiness and drop connections to the old primary |
| Retrying requests after failover is always safe | Commit outcomes may be ambiguous; idempotency and status queries are needed |

## 30. Fault-tolerant system design checklist

- [ ] Does the failure detector distinguish process health, readiness, replication, and quorum?
- [ ] Are timeouts tested against real latency, pauses, and network jitter?
- [ ] Is quorum/witness sized appropriately for voter count and failure domains?
- [ ] Does the protocol have monotonic terms/epochs or fencing tokens?
- [ ] Do storage and write services actually enforce the current authority/epoch?
- [ ] Is there a way to fence the old primary during a network partition?
- [ ] Are promotion eligibility rules based on committed history and replication state?
- [ ] Are RPO/RTO defined and measured in drills?
- [ ] Do old nodes rejoin by default in follower role?
- [ ] Are incremental catch-up and full-rebuild procedures defined for divergence?
- [ ] Is failback executed as a planned switchover?
- [ ] Do clients use idempotent retries and handle ambiguous commit outcomes?
- [ ] Do routing/readiness checks drop the old primary and stale connection pools?
- [ ] Is there a split-brain runbook covering log preservation and reconciliation?
- [ ] Are backups, audit logs, and post-incident data integrity checks in place?
- [ ] Has fault injection tested node loss, asymmetric partitions, witness loss, and fencing failure?

## 31. Connecting to distributed systems and reliability

Failover is a decision about serving authority and write authority made under imperfect information. Heartbeats surface suspicion; quorum and consensus unify decisions; terms/epochs separate leader generations; fencing stops old nodes from continuing to mutate state; replication preserves copies of data; recovery brings failed nodes back to current history.

Split-brain occurs when multiple sides act as primary without a single mechanism deciding write order. Once two histories exist, recovery must preserve evidence, choose an authoritative history, and reconcile diverging changes per business rules. Simply restarting processes or reconnecting networks cannot automatically merge those histories.

A well-engineered fault-tolerant system specifies **who holds write authority, how that authority is proven, how old nodes are disabled, which replicas qualify for promotion, and how data is verified upon rejoin**. When these rules are implemented and rehearsed, failover restores service without creating two sources of truth.
