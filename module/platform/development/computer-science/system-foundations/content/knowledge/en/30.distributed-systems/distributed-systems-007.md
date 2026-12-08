# Data Replication, Leader Replicas, and Follower Replicas

## 1. Data Replication in Distributed Systems

A critical data service often must keep operating when a server fails, undergoes maintenance, or a network zone experiences an outage. The service may also need to serve more read queries than a single server can handle. **Data replication** is the technique of maintaining multiple copies of the same dataset across different nodes to improve availability, resilience, and serving capacity.

In the **leader–follower** model (also called primary–replica or primary–standby):

- **Leader/primary:** the node that accepts and coordinates write operations according to the system's protocol.
- **Follower/replica:** a node that receives the stream of changes from the leader and stores or applies those changes to maintain a copy.
- **Replication log:** the stream of records describing changes to be transferred to followers.
- **Replication position:** the position in the log indicating how far a follower has received, durably stored, or applied changes.

The leader typically decides the commit order of write operations. Followers can serve read queries if the application tolerates replication lag, or be promoted to the new leader when the current leader fails and failover procedures permit.

Replication maintains multiple copies, yet having multiple copies does not automatically guarantee zero data loss, absence of split-brain, or that every read sees the latest data. Those guarantees depend on synchronization mode, write acknowledgment rules, leader election protocols, and recovery policies.

## 2. The Leader–Follower Model

### 2.1. Write Path

In the single-leader model, clients send write operations to the leader. The leader validates and executes the transaction, records change details in its log, and streams the log to followers.

    Client
       |
       | INSERT / UPDATE / DELETE
       v
    Leader / Primary
       |
       | append commit record to log
       v
    Replication stream
       |
       +----------------------+
       |                      |
       v                      v
    Follower A             Follower B
    receive/apply          receive/apply

The leader is the source coordinating writes in this model. Followers do not independently accept writes to the same primary data without a purpose-built multi-leader protocol.

### 2.2. Read Path

Applications can send read queries to the leader or to followers:

- Reading from the leader typically reflects the latest view committed by the leader.
- Reading from followers can offload the leader and utilize replica resources.
- Reading from followers can return stale data because the log has not yet been received or applied.

Choosing which node to read from is a consistency and latency decision. Read queries should not be routed indiscriminately to followers if business logic requires read-your-writes or the freshest data.

### 2.3. Roles Do Not Equate to Physical Servers

Leader and follower are logical roles in a topology. They may run on physical servers, VMs, containers, or distinct cloud nodes. A single host can run multiple database processes, yet replicas should be placed across separate failure domains if the goal is surviving host, rack, or zone failures.

If all replicas sit on the same machine or share the same storage failure domain, a single outage there can wipe out every copy simultaneously.

## 3. Replication Streams and Replication Logs

### 3.1. Why Are Logs Needed?

Rather than sending the entire database after every update, the leader typically records changes in an append-only sequential log stream. Followers read the log in order and reconstruct the corresponding state.

Common terms:

- **WAL (Write-Ahead Log):** a log written ahead of changes, describing modifications needed for durability or recovery.
- **Transaction log:** records of operations and transaction boundaries.
- **LSN / Log Sequence Number:** position or sequence identifier within the log.
- **Commit record:** a record confirming a transaction has committed according to engine rules.
- **Replay/apply:** the follower executing or applying changes from the log to its replica.

WAL is a widespread term across engines, though exact formats, write order, and acknowledgment semantics vary by engine. Not every system uses the same log structure.

### 3.2. Receiving Logs Differs from Applying Logs

A follower passes through multiple milestones:

1. Receive log data from the leader over the network.
2. Write the log into a local buffer or file.
3. Flush the log to durable storage.
4. Replay/apply changes into queryable data structures.

A system may send an acknowledgment at a specific milestone. Therefore, "the replica received the change" is insufficient to conclude the change is durably stored or visible to read queries.

When evaluating data guarantees, ask after which step an acknowledgment is sent: network receipt, local buffer write, log flush, or transaction apply.

| Acknowledgment Milestone | What Has Happened | What Remains Uncertain |
|---|---|---|
| Receive | Replica received bytes/log records | Data may still reside only in volatile memory |
| Write to local buffer/file | Replica moved log into local write area | May not yet be flushed past caches to durable storage |
| Flush/fsync | Log was requested written durably per storage/OS semantics | Changes may not yet be applied to be visible to read queries |
| Apply/replay | Replica applied changes to engine-readable state | Power-loss durability still depends on log/data flush policy |

These milestones form a conceptual model. A DBMS may combine or define some steps differently; always read the exact acknowledgment semantics documented for the product.

### 3.3. Physical vs. Logical Replication

Two common implementations:

- **Physical replication:** transfers changes at the page, block, or internal log level so followers reconstruct a compatible storage state. This is usually tightly coupled to engine version, storage format, and engine internals.
- **Logical replication:** transfers changes at the table, row, event, or logical operation level. Followers apply changes through an interpretation layer.

| Criterion | Physical Replication | Logical Replication |
|---|---|---|
| Unit of change | Engine-format logs/pages/blocks | Row changes, table changes, or events |
| Engine coupling | Usually high | Can be more flexible |
| Data filtering | Usually replicates broad storage scope | Can select specific tables or datasets |
| Common uses | Standby, HA, near-identical copies of source node | Integration, data distribution, upgrades, selective sync |
| Risks | Depends on format and version compatibility | Must handle schemas, ordering, keys, and logical conflicts |

Logical replication cannot be assumed to be a byte-for-byte copy. Elements such as sequences, DDL, large objects, or metadata may require special handling depending on the DBMS.

### 3.4. Initializing Replicas and Catching Up

A new replica typically starts from a consistent base snapshot/backup. After restoring the snapshot, the replica streams logs from the corresponding position to catch up to the leader.

Conceptual workflow:

    Base snapshot at position P
                |
                v
       Restore data on follower
                |
                v
       Stream log after position P
                |
                v
       Replay changes in order
                |
                v
       Follower catches up

If required logs are purged before the follower catches up, the replica may have to take a fresh snapshot and re-initialize. Therefore, log retention must cover expected outages and replica transfer/apply speeds.

## 4. Synchronous and Asynchronous Replication

### 4.1. Asynchronous Replication

With **asynchronous replication**, the leader can confirm commit to the client before followers receive or store the corresponding log.

Advantages:

- Lower write latency because the client does not wait for replicas.
- The leader can continue accepting writes when followers are slow or temporarily disconnected.
- Fits workloads prioritizing throughput and accepting a data-loss window on failover.

Trade-off: if the leader fails right after acknowledging a write but before followers receive and persist the log, a record the client saw as succeeded may be absent on the promoted replica.

### 4.2. Synchronous Replication

With **synchronous replication**, the leader waits for acknowledgment from one or more followers before confirming commit to the client, according to configured policy.

This can reduce or eliminate loss of acknowledged writes under certain failover models, though one must verify at which milestone acknowledgments are sent. Waiting for a follower merely to receive log bytes into RAM is very different from waiting for the follower to flush logs to durable storage; waiting for apply differs again from waiting for flush.

In return, writes can be slower and availability drops if a follower or network path is unresponsive. If the system requires enough replicas to commit, network issues can block or fail write transactions.

### 4.3. Semi-Synchronous Replication

Some systems offer a **semi-synchronous** mode: the leader waits for at least one replica to confirm a defined milestone, without necessarily waiting for all replicas or full apply.

The goal is narrowing the data-loss window compared to asynchronous mode without waiting on every follower. However, semantics vary by product: acknowledgment may represent log receipt, log write, or another state.

Do not infer exact RPO from the name semi-synchronous alone. Always read the engine's configuration and documentation.

### 4.4. Comparison Table

| Characteristic | Asynchronous | Synchronous | Semi-Synchronous |
|---|---|---|---|
| Leader waits for replica before client ACK | No | Yes, per configured quorum/replicas | Yes, typically a subset of replicas |
| Write latency | Usually low | Usually higher | In between depending on configuration |
| Write loss risk on failover | Has a data-loss window | Can be very low if ACK and failover both preserve durability | Depends on ACK milestone and promoted replica |
| Network impact | Little direct impact on write ACK | Direct impact | Impact depends on ACK policy |
| When a replica slows down | Lag grows | Writes may block | May wait or fall back depending on engine |

### 4.5. No Guarantee If Fallbacks Are Ignored

Some systems fall back from synchronous to asynchronous when replicas stop responding, or allow commits after a timeout. Such configurations improve availability but change data-loss guarantees.

If the goal is zero loss of acknowledged writes, ensure:

- Writes are acknowledged only after enough copies reach required durability.
- The replica chosen on failover contains all acknowledged commits per policy.
- That replica recovers cleanly without skipping logs.
- No silent timeout/fallback mechanism weakens the guarantee.

Synchronous replication does not automatically imply RPO equals zero in every scenario. The guarantee must encompass commit policy, storage durability, failover selection, and fencing.

## 5. Consistency When Reading from Followers

### 5.1. Replication Lag Produces Stale Reads

Suppose a client updates a delivery address on the leader. Immediately afterward, the application reads the address from a follower that has not yet applied the new log. The application may read the old address even though the `UPDATE` succeeded.

This is a **stale read**. It commonly arises in asynchronous replication or when a follower lags behind the leader.

### 5.2. Read-Your-Writes

**Read-your-writes consistency** requires a client to see its own updates on subsequent reads.

Implementation approaches:

- After writing, route related reads to the leader for a time window.
- Return a replication position/commit token from the write and read only from followers that have applied up to that position.
- Maintain session affinity to a node with sufficiently fresh state.
- Use a consistency token supported by the database system.

Sticky sessions alone are insufficient if the follower lags or the session shifts to another replica. Apply position must be verified before serving queries that require read-your-writes.

### 5.3. Monotonic Reads and Causal Consistency

- **Monotonic reads:** a client does not move backward to an older snapshot than data it has already observed.
- **Causal consistency:** if one operation depends on a prior operation, relevant clients observe that causal ordering.

An application might write to the leader, read from follower A, and then switch to a slower follower B and observe older data. This violates monotonic read expectations even though each individual follower applies logs in order.

Session-based routing, position tokens, or selecting replicas within acceptable lag bounds can mitigate this behavior.

### 5.4. Latest Reads vs. Near-Latest Reads

Not every query requires the absolute latest data. Analytics dashboards or statistics may tolerate a few seconds of lag; permission checks, balances, or payment status may require reading from the leader or a stronger consistency mechanism.

Classify queries by requirement:

| Query Type | Suitable Read Policy |
|---|---|
| Historical display tolerating brief delay | Follower if lag is within threshold |
| Reading immediately after user update | Leader or follower with apply-position confirmation token |
| Checking inventory before purchase | Transaction/locking logic on the leader |
| Aggregate reports | Follower or analytics store with freshness SLA |
| Checking status of a recently committed transaction | Leader or read-after-write mechanism |

## 6. Replication Lag

### 6.1. What Is Replication Lag?

**Replication lag** is the gap between the leader's log or data state and a follower's state. It can be measured in time, log bytes, sequence/LSN offset, or apply backlog.

A follower may:

- Have not yet received all logs.
- Have received but not yet flushed logs.
- Have flushed but not yet applied logs.
- Be applying with a growing backlog.

Thus, a single lag figure may be misleading. Clarify whether measurements reflect receive lag, durable/flush lag, or apply/replay lag.

### 6.2. Common Causes

- Insufficient network bandwidth between leader and follower.
- Packet loss, retransmissions, or high cross-region latency.
- Leader generating logs faster than followers can receive/apply them.
- Follower short on CPU, RAM, or I/O.
- Heavy read queries competing for resources with log replay.
- Large transactions producing huge logs or holding long snapshots.
- DDL, index builds, or schema changes creating backlogs.
- Paused replicas, full storage, or replication process errors.

### 6.3. Consequences

Lag can cause stale reads, longer failover times, replicas insufficiently up to date for promotion, and higher data-loss risk if the leader fails. If log retention is insufficient, a follower may be unable to catch up from its old position and require re-seeding.

### 6.4. Handling Lag

- Track receive, flush, and apply positions separately.
- Inspect CPU, disk I/O, network throughput, and backlog.
- Avoid heavy analytical queries on HA-designated replicas if they hurt apply speed.
- Scale capacity or tune replica configuration.
- Bound overly large transactions where business logic allows.
- Ensure sufficient log retention duration.
- Set lag thresholds for read routing and promotion eligibility.
- Alert on steadily growing lag rather than only instantaneous threshold breaches.

Do not simply raise timeouts or silence alerts. Locate whether the bottleneck is in the network, log writing, storage, or replay.

## 7. Failover: Switching Roles When the Leader Fails

### 7.1. What Is Failover?

**Failover** is the procedure of transferring write service from the current leader to an eligible follower when the leader fails or is no longer considered safe.

General steps:

1. Detect that the leader is no longer responsive.
2. Determine which node has authority to decide the leader role.
3. Block or fence the old leader so it cannot keep writing.
4. Select an appropriate follower based on log position and durability policy.
5. Promote the follower to leader.
6. Update routing/service discovery so clients write to the new leader.
7. When the old node returns, resynchronize it as a follower or re-initialize from a snapshot.

Detecting a timeout does not prove the node is dead. A node may still be alive yet network-isolated or overloaded.

### 7.2. Choosing a Follower to Promote

With asynchronous replication, followers may be at different log positions. Pick the replica with the newest data among trustworthy nodes, while accounting for log durability and acknowledged commits.

Promoting a slower follower can lose transactions acknowledged on the old leader that never reached that follower. After failover, clients may have seen success responses for data that is no longer present.

### 7.3. Recovery Time and Data Loss

Two common metrics:

- **RTO (Recovery Time Objective):** target time to restore service.
- **RPO (Recovery Point Objective):** amount or time span of data loss tolerated by the business.

Fast failover does not mean zero data loss. A replica can be promoted very quickly while missing logs. Conversely, waiting for replicas to sync fully may lower RPO while increasing RTO.

### 7.4. Manual vs. Automatic Failover

- **Manual failover:** operators verify status, pick a replica, and execute promotion. Slower, but can suit systems with high split-brain risk or requiring business judgment.
- **Automatic failover:** an orchestration system detects failure and promotes automatically. Lower RTO, but demands robustly designed health checks, quorum/leases, fencing, and routing.

Automation does not remove the need for safeguards. A flawed failure detector can create two active leaders simultaneously.

## 8. Split-Brain and Fencing

### 8.1. What Is Split-Brain?

Split-brain occurs when two nodes simultaneously believe they are the leader and both accept writes for the same logical dataset. For instance, the network splits: the old leader loses contact with the control plane yet continues serving some clients, while a follower on the other side is promoted.

The two branches can produce diverging write histories. When the network recovers, the system cannot always merge changes automatically without conflicts or data loss.

### 8.2. Why Are Timeouts Insufficient?

A timeout only evidences that a node did not respond during the observation window. It does not prove the node shut down or stopped writing.

A slow node, a node paused by a hypervisor, or a network-isolated node can resume running after another node was promoted. If the old leader retains write access to storage or answers clients, split-brain can happen.

### 8.3. Fencing

**Fencing** prevents an old leader from performing further writes after leadership has transferred. Mechanisms include:

- Shutting down or isolating the old node via infrastructure control (STONITH/power fencing).
- Revoking storage or network access from the old node.
- Using time-bounded leases and validating ownership before writing.
- Using monotonically increasing epoch/term/fencing tokens; storage or services accept writes only from the active token.

Logical example:

    Leader A holds term 12
             |
       A becomes unreachable
             |
    Coordinator grants term 13 to B
             |
    Storage accepts writes from term 13
             |
    A returns with stale term 12
             |
    Storage rejects A's writes

Fencing tokens work only if the component actually protecting the data checks the token. Incrementing a term number in the coordinator's memory without storage validation will not stop an old leader from writing.

### 8.4. Quorum and Leader Election

Many systems use quorums or consensus protocols like Raft/Paxos to decide leadership and log order. In majority-based configurations, a group of nodes can commit only when achieving quorum per protocol rules.

Quorums prevent two sides of a partition from both having decision authority, though not every leader–follower system uses the same algorithm. Some rely on control planes, leases, or custom orchestrators. Understand whether a system's quorum applies to leader election, log commit, or both.

## 9. Replication Topologies

### 9.1. Single Leader, Multiple Followers

A common layout has one leader and multiple followers:

    Clients
       |
       v
    Leader
      |  \
      |   \
      v    v
    Follower A   Follower B
      |
      v
    Follower C (optional downstream)

Advantages are a single primary write order and easier conflict reasoning. Disadvantages are that the leader can become a write bottleneck and a failover dependency. Followers can be placed across regions to serve reads closer to clients or increase resilience.

### 9.2. Cascading Replication

A follower can forward logs to another follower instead of all followers connecting directly to the leader. This reduces leader connection count and outbound bandwidth, but adds another layer of lag and dependency. If the intermediate node fails, downstream replicas lose their log source until reconfigured.

### 9.3. Cross-Region Replication

Replicating across geographic regions enables recovery during regional outages and local read serving. In return, cross-region network latency is usually higher. Requiring synchronous commits across distant regions can increase write latency substantially.

A common design uses synchronous writes within the primary region and asynchronous replication to a disaster-recovery region. This improves latency while accepting a non-zero RPO if the entire primary region is lost. That trade-off must be approved against business requirements.

### 9.4. Single-Leader vs. Multi-Leader

In single-leader, one leader coordinates writes for replicated data. In multi-leader, multiple nodes accept writes independently and the system must resolve conflicts between branches.

Multi-leader can help when multiple regions need local writes, but adds complexity in conflict resolution, ordering, and consistency. Do not adopt multi-leader solely to reduce latency unless business rules clearly define conflict merging.

## 10. Replication, Availability, and Backups

Replication and backups solve different problems.

| Mechanism | Goal | Protects Against Accidental Deletes That Replicate? |
|---|---|---|
| Replication | Maintain live copies for serving/node recovery | Usually no; delete commands replicate too |
| Backup | Store recoverable snapshots | Yes, if a backup predating the incident exists |
| Point-in-time recovery | Restore to a moment before an error | Yes, given required backups and logs |
| Archive/immutable backup | Keep tamper/delete-resistant copies | Can help protect against ransomware or sabotage |

If a user runs a command deleting an entire table on the leader, followers usually apply the delete as well. Replication can propagate errors rapidly across copies.

A data protection strategy requires independent backups, regular restore testing, proper retention, and separated deletion permissions. Never treat followers as the sole backup.

## 11. Transactions and Change Ordering

### 11.1. Preserving Transaction Boundaries

Replication logs usually preserve change order and commit boundaries according to engine semantics. Followers should not expose partial transactions if the engine requires transaction-level atomicity.

A follower may receive records before a transaction commits, but should make changes visible only after the commit record and visibility conditions are satisfied.

### 11.2. DDL and Schema Changes

Schema changes must be coordinated with replication. In logical replication, publishers and subscribers may require compatible schemas; DDL is not always replicated automatically. In physical replication, storage/metadata changes follow internal logs, yet version compatibility rules still apply.

When rolling out migrations:

1. Determine whether DDL replicates automatically.
2. Check compatibility between leader and follower versions.
3. Use expand-and-contract strategies for rolling upgrades.
4. Monitor lag during migration.
5. Avoid breaking old readers before applications finish upgrading.

### 11.3. External Side Effects

Database replication does not replicate sent emails, external gateway payments, or messages published to a broker. If database transactions and external side effects are not coordinated, retries or failovers can cause duplicate or missing actions.

Transactional outbox can help: record events to emit inside the same database transaction, then have a worker publish events with idempotency keys. Replication preserves the outbox records with data; the event-dispatch system handles retries and deduplication.

## 12. Query Routing and Load Balancing

### 12.1. Read/Write Splitting

Applications or proxies can route:

- `INSERT`/`UPDATE`/`DELETE` to the leader.
- Queries requiring freshest data to the leader.
- Read queries tolerating lag to healthy followers.
- Heavy analytical queries to dedicated replicas or warehouses.

Do not classify solely by SQL keyword. A stored procedure or function with side effects can look like a `SELECT`; the application must understand actual semantics and permissions.

### 12.2. Replicas Do Not Always Scale Throughput Linearly

Adding followers can raise read capacity for suitable workloads. However, followers also consume network, storage, and CPU to receive/apply logs. Heavy read queries can slow replica replay and raise lag.

Separate replica pools by role if needed: HA-focused replicas, interactive-read replicas, and reporting replicas. Not every system needs complex topologies; measure bottlenecks before scaling out.

### 12.3. Health Checks and Routing

A follower should receive queries only if:

- It is in a healthy state.
- Its replication stream has no errors.
- Lag is within the threshold for that query class.
- It is not currently being promoted or re-seeded.
- It has compatible schema/permissions.

If a follower exceeds the lag threshold, the router can stop sending freshness-sensitive queries there and shift to the leader or another replica.

## 13. Securing the Replication Channel

Replication streams carry sensitive data and transaction metadata. Protect them by:

- Encrypting connections with TLS across untrusted networks.
- Authenticating nodes and restricting replication account privileges.
- Allowing only authorized followers to connect to the leader.
- Managing certificates/secrets and rotation.
- Restricting network paths/firewalls by topology.
- Protecting follower logs, snapshots, and storage equivalently to primary data.
- Auditing replication configuration changes and promotion permissions.
- Avoiding public failover admin endpoints or uncontrolled shared credentials.

A replica typically holds nearly all data from the leader. Replica access must be protected just as strictly as primary data access, even when replicas are read-only.

## 14. Observing and Operating Replication

### 14.1. Metrics to Monitor

| Category | Metrics | Meaning |
|---|---|---|
| Log generation | Log bytes/second, commit rate | How fast the leader produces logs |
| Transport | Send/receive position, network throughput | Whether logs reach followers in time |
| Durability | Flush position, durable lag | How far logs are durably saved |
| Apply | Replay/apply position, apply lag | How far data is query-ready |
| Freshness | Lag by time and position | Whether followers are fresh enough for workloads |
| Availability | Replica health, reconnect count | Whether replication channels are stable |
| Failover | Promotion time, election/lease state | How long role transitions take |
| Storage | Log retention, disk free, version/segment growth | Risk of running out of disk or losing needed logs |

Time-based lag measurements can be skewed by clock skew across machines. Log position or sequence offsets are usually more reliable for measuring exact distance; timestamps remain useful when synchronized and interpreted properly.

### 14.2. Useful Alerts

- Follower lag growing continuously.
- Replica failing to receive logs or losing connection.
- Log retention about to become insufficient for a lagging follower.
- Disk nearly full on leader or follower.
- Replica unable to apply due to schema or data errors.
- Synchronous replica failing to satisfy ACK policy.
- Transactions committed on leader without meeting target replica durability.
- Multiple nodes simultaneously reporting leader status.
- Failover duration exceeding RTO.

Alerts should tie to concrete actions, such as stopping read routing to an overly lagging follower or expanding log storage before a replica requires re-seeding.

### 14.3. Rehearsing Failover and Restore

HA cannot be validated solely by green dashboard indicators. Periodically test:

1. Disconnecting a follower and measuring reconnect/catch-up.
2. Stopping the leader under a controlled scenario.
3. Verifying fencing before promotion.
4. Verifying the new node contains acknowledged commits per policy.
5. Testing client reconnection and retries.
6. Reintroducing the old node as a follower.
7. Testing independent backup restores.

Record observed RTO, RPO, and required manual steps. Drills must include rollback plans and blast-radius limits.

## 15. Practical Scenario: Serving Reads from Replicas

Suppose an e-commerce application has one leader and two followers. A user updates their delivery address and then opens the order detail page.

If the second read hits a follower that has not applied the change, the user sees the old address. This can be handled by one of these policies:

- After updating, read the detail page from the leader.
- Obtain the commit position from the write and wait for a follower to reach that position.
- Use a session consistency token so the router picks a sufficiently fresh replica.
- Accept stale reads if the page is informational and display appropriate freshness.

A well-designed system does not force every query onto the leader. It knows which queries demand freshness and which can trade freshness for latency or throughput.

Example illustrating how an application separates write and read paths:

~~~sql
-- Send write transaction to the leader.
BEGIN;

UPDATE customer_order
SET delivery_address = '12 Example Street'
WHERE order_id = 501;

COMMIT;

-- Subsequent query may be routed to the leader,
-- or to a follower once the follower reaches the required commit position.
SELECT delivery_address
FROM customer_order
WHERE order_id = 501;
~~~

The SQL snippet alone does not guarantee read-your-writes. The router or application must know which node runs the `SELECT` and check freshness/replication position when using followers.

## 16. Leader–Follower Design Checklist

Before deploying, answer:

1. Which node coordinates writes?
2. Are logs replicated physically or logically?
3. Are acknowledgments sent after receive, flush, or apply?
4. How many replicas must ACK a commit?
5. What happens if a replica stops responding or times out?
6. What is the maximum read lag tolerated per query class?
7. How are read-your-writes and monotonic reads guaranteed?
8. Which replicas are eligible for promotion?
9. Which fencing mechanism stops an old leader from writing?
10. Who or which protocol holds authority to elect a leader?
11. What are the target RPO and RTO?
12. Is log retention long enough for expected replica outages?
13. How are backups and point-in-time recovery tested?
14. How are DDL, schema migrations, and external side effects coordinated?
15. Which metrics, alerts, and failover drills prove the system behaves correctly?

Answers must be consistent. For instance, one cannot demand RPO = 0 for all commits while letting the leader ACK before any durable replica receives the log and then promoting an arbitrary follower on failover.

## 17. Common Misconceptions

**"Having three replicas means data is definitely safe."** No. Replicas might share a failure domain, receive the same accidental delete, or not yet durably persist the latest commit.

**"Followers always have the latest data."** No. Followers may be receiving or applying logs and lag behind.

**"Synchronous replication always yields RPO = 0."** Only if ACKs, durability, replica selection, and failover policy jointly guarantee no acknowledged commit is dropped.

**"Asynchronous replication affects only read queries."** No. Lag also impacts failover, recovery, and potential data loss when promoting a follower.

**"A timeout proves the leader is dead."** No. The node may be partitioned or paused yet still running. Fencing/quorum/leases are required to prevent split-brain.

**"Failover is just changing DNS."** No. It requires identifying a valid replica, fencing the old leader, promoting, updating routing, and handling the old node upon return.

**"Replicas are backups."** No. Deletes or logical corruption replicate too. Independent backups and restore tests are required.

**"Adding followers increases write throughput."** No. In single-leader replication, the leader still coordinates writes; followers mainly scale reads and resilience.

**"Every replica can serve every read query."** No. Lag, health, schema, consistency, and apply load must be evaluated.

**"Replication automatically syncs emails or external payments outside the database."** No. External side effects require dedicated mechanisms like transactional outbox, idempotency, and retries.

## 18. Connecting to Computer System Foundations

Data replication connects multiple system layers:

- **Storage:** WAL, transaction logs, flushing, and durability determine when a change is protected.
- **Networking:** bandwidth, latency, packet loss, and partitions affect log transfer speed and synchronization capability.
- **Operating systems:** process health, scheduling, disk I/O, and filesystems impact log receiving and apply.
- **Concurrency:** transaction ordering, commit records, snapshots, and locking determine what data is observed.
- **Distributed systems:** leader election, quorums, leases, fencing, and failure detectors coordinate roles under failure.
- **Reliability:** RPO, RTO, backups, restores, and failover drills measure actual recoverability.
- **Security:** TLS, authentication, authorization, and secret management protect inter-node data streams.

When evaluating a leader–follower system, trace a change from leader commit through follower receive/flush/apply milestones to client read visibility and replica promotion eligibility. That chain of milestones reveals how the system trades off latency, consistency, availability, and durability.
