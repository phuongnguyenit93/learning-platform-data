# Evaluating Network Partitions and Consistency Requirements for Stateful Applications

## 1. Why Are Network Partitions Especially Risky for Stateful Applications?

Stateless applications can usually spin up replacement Pods when a Pod loses connectivity. If requests are retried against another replica, the application continues serving without restoring Pod-local state.

Stateful applications maintain or mutate data that must remain consistent across multiple processes—such as databases, queuing systems, writable caches, object metadata services, or file-storage applications. When nodes can no longer communicate, each side may see a different set of members and state. If both sides accept writes, data can diverge or overwrite prior updates.

In Kubernetes, controllers can create replacement Pods when an old Pod appears unresponsive. However, a network partition does not always mean the old process has stopped. An isolated node can still run containers and keep accessing volumes or backends it can still reach. If a new Pod starts on another node while the old process retains write access, the system risks **split-brain**: two processes simultaneously believing they are the valid owner of the same data.

Therefore, evaluating availability for stateful workloads requires determining:

- Which paths are partitioned: Pod-to-Pod, node-to-control-plane, client-to-database, replica-to-replica, or storage paths?
- What consistency guarantees does the application require when members cannot communicate?
- Which group of nodes retains quorum and authority to accept writes?
- Has the old process been stopped or fenced before the replacement process is allowed to write?
- Once connectivity heals, will divergent data be merged, discarded, or restored from an authoritative source?

True self-healing must preserve data correctness both during the partition and throughout recovery.

## 2. What Is a Network Partition?

A network partition occurs when one group of components cannot exchange messages with another group long enough to affect system decisions. Processes may still be running; only the communication path between them is broken or degraded.

Common forms include:

- **Node-to-control-plane partition:** worker nodes lose connectivity to the API server or control plane.
- **Pod-to-Pod partition:** replicas cannot exchange heartbeats, replication logs, or transactions.
- **Cross-zone partition:** networking between availability zones fails while nodes inside each zone still talk locally.
- **Client-to-service partition:** clients cannot reach some endpoints or only reach one side of the system.
- **Storage partition:** the application keeps running yet loses access to volumes, storage controllers, or database backends.
- **Partial partition:** some protocols/ports work while others are blocked; one side reaches the API yet cannot reach the replication port.

Distinguish network partitions from process crashes:

| Condition | What happens | Primary risk |
|---|---|---|
| Process crash | Process exits | Lost process; controller/runtime can restart or replace it |
| Node power-off | Host stops running | Pods on that node stop executing |
| Network partition | Processes/nodes keep running while communication paths break | Both sides may believe the other side is dead |
| High network latency | Messages arrive late or time out | False timeouts, retries, unnecessary leader elections |
| Packet loss/flapping | Messages drop intermittently | Replication lag, erratic heartbeats, repeated failovers |

A timeout does not prove a node or leader has died. It only shows the caller did not receive a reply within its deadline. Distributed systems must be designed for scenarios where a dead process cannot be distinguished with certainty from an isolated one.

## 3. Data Consistency Has Multiple Levels

The word "consistency" covers several distinct concepts. When designing stateful workloads, specify exactly what the application requires.

### Linearizability

Every read/write operation appears to take effect atomically at a single point between invocation and completion, and that order matches the real-time order of completed operations. A client reading after a successful write must observe the latest value in global order.

This strong guarantee is commonly needed for account balances, unique resource allocation, distributed locks, or critical metadata.

### Sequential Consistency

All clients observe the same order of operations, though that order need not match real-time ordering across different clients. This is weaker than linearizability.

### Causal Consistency

Causally related operations must be observed by all replicas in the same order. Unrelated operations may be observed in different orders across replicas.

### Eventual Consistency

If no new updates arrive and message propagation eventually succeeds, replicas converge to the same state. During convergence, clients may read stale data or see different values across replicas.

Eventual consistency can suit activity feeds, aggregate counters, or reconcilable records. It is not automatically safe for every domain; applications must define conflict-resolution rules and tolerate temporary staleness.

### Consistency in ACID vs. Consistency in Distributed Systems

Consistency in ACID means transactions move a database from one valid state to another honoring defined invariants and constraints. Consistency in CAP or replication models refers to the order in which multiple nodes/clients observe operations. The two ideas are related, not synonymous.

| Business requirement | Level typically considered |
|---|---|
| Balance cannot be double-spent | Linearizability or strict transactions/serialization |
| Only one leader may write metadata | Consensus, leases with fencing, or protected single-writer rules |
| Feed delayed by a few seconds is acceptable | Eventual or causal consistency |
| Cache rebuildable from primary database | Bounded staleness, invalidation, or rebuild |
| Queue must avoid duplicate side effects | Delivery semantics paired with idempotency and transactions |

Do not pick a consistency model solely by database brand or Kubernetes workload kind. Start from data invariants and the behaviors clients are allowed to observe.

## 4. CAP: What Happens When a Network Partitions?

CAP describes a fundamental constraint in distributed data systems: during a network partition, a system cannot simultaneously guarantee both:

- **Consistency (C):** every accepted read observes a single strongly consistent order, typically interpreted as linearizability.
- **Availability (A):** every request reaching a non-failing node receives a successful response in finite time.
- **Partition tolerance (P):** the system continues operating when messages between node groups are dropped or undeliverable over the network.

In any networked distributed system, partitions must be anticipated. When a partition occurs, the system must decide whether to accept requests on all sides or reject/block requests on sides unable to confirm the latest state.

- Systems prioritizing strong consistency may allow only the side holding quorum to keep writing; the minority side rejects or times out.
- Systems prioritizing availability may continue accepting writes on multiple sides, requiring conflict resolution afterward and sacrificing linearizability.

CAP does not mean a system statically picks two letters forever in every situation. The critical trade-off appears during a partition; under healthy networking, a system can achieve both its designed consistency and availability. CAP also does not replace analyzing latency, durability, replication lag, or specific consistency levels.

For example, consider a database with three voters across three zones. If one zone is isolated while the other two voters communicate, the two-node majority can keep committing. The isolated node lacks quorum and must stop accepting authoritative writes. If all three nodes keep accepting independent writes, the system creates two histories requiring conflict resolution.

## 5. Quorum: Deciding Which Group May Proceed

Quorum is the minimum number of votes a replica group needs to make an authoritative decision. In majority-based consensus systems, quorum is typically:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Where \(N\) is the total number of voters.

| Voters \(N\) | Majority quorum \(Q\) | Voters that can be lost while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

With three voters, one node can fail and the remaining two still achieve quorum. If three voters sit one per zone, losing one zone preserves quorum. If two voters sit in the same zone, losing that zone breaks majority even though nodes exist in another zone.

Quorum only holds meaning when voters belong to the same membership configuration and the consensus protocol preserves safety. Never infer quorum merely by counting Ready Pods or Deployment replicas.

Key notes:

- **Voters and read replicas are not necessarily the same.** A read replica may carry zero voting rights in consensus.
- **Never arbitrarily add voters outside membership.** Improperly altering member counts can break quorum or create invalid configurations.
- **Quorum alone does not mean the application fenced old nodes.** Mechanisms are still needed to block a disconnected side from writing to shared resources.
- **Place voters by failure domain.** Zone/rack spread prevents one infrastructure failure from removing a majority of voters.
- **Account for latency.** Cross-zone majorities can raise commit latency due to inter-zone round trips.

For example, a three-node etcd cluster uses a majority quorum of two. When one node disconnects, the other two sustain consensus. If only one node remains, it must never treat itself as a majority to accept arbitrary writes, as doing so violates consensus safety.

## 6. Replication Models and Behavior Under Partition

### Single Leader / Primary-Replica

One leader node receives writes and streams logs to followers. If the leader becomes unavailable, replicas fail over via an election protocol.

Its strength is a clear write path and straightforward ordering. Risk arises if two sides both believe they are leader. A new leader is only safe when election and fencing prevent the old leader from committing further writes.

### Multi-Leader

Multiple nodes can accept writes. This improves local write availability when inter-region links break, yet conflicts arise when two sides modify the same record or violate shared invariants.

Conflict resolution rules are required: last-write-wins, version vectors, CRDTs, domain-specific merges, or rejecting conflicting operations. Last-write-wins can silently drop valid updates when timestamps fail to capture causality or when two updates cannot overwrite each other safely.

### Leaderless / Quorum Read-Write

Clients send operations to multiple replicas and apply read/write quorum thresholds per the system's model. This can keep reads/writes flowing when some replicas are down, though actual consistency depends on the protocol, quorum settings, read repair, hinted handoff, and concurrent write handling.

Do not assume \(R + W > N\) alone guarantees linearizability in every system; it is an intersection condition in certain quorum models, while real consistency depends on protocol details and concurrency/versioning rules.

### Event Logs and Consumers

A partitioned log maintains leaders/replicas and offsets. During partitions, producers or consumers may be restricted by leader/quorum state. Consumers must handle redeliveries, replays, and duplicate side effects. Idempotency keys or transaction/outbox patterns protect business invariants.

## 7. How Does Kubernetes Detect a Disconnected Node?

Kubernetes detects when a node stops updating heartbeats or Leases within expected intervals. The node controller updates Node conditions and may apply taints such as `node.kubernetes.io/unreachable` or `node.kubernetes.io/not-ready`. Pods with matching tolerations may remain for a period before eviction; exact timings and behavior depend on controller flags, tolerations, and cluster version.

The crucial point is that **the control plane cannot always tell whether processes on an isolated node have stopped**. A node can lose its path to the API server while continuing to run containers with intact CPU, RAM, disk, and reachability to some other systems.

Consequently:

- A `NotReady` node does not prove processes have died.
- A Pod marked terminating or deleted from the API does not prove the old process stopped executing immediately.
- Creating a replacement Pod on another node does not automatically revoke the old process's write access.
- Service endpoints/readiness can stop routing new requests to unready Pods, yet do not block an isolated process from writing to a database or volume.
- Force-deleting a Pod object only removes API state; it is not evidence that the old node or process has been fenced.

Kubernetes manages desired state and placement. Data safety must be enforced by database/consensus protocols, storage fencing, and application ownership mechanisms.

## 8. StatefulSets and PVCs Preserve Identity, Not Split-Brain Safety

StatefulSets provide stable ordinals, predictable Pod names, and per-ordinal claims via `volumeClaimTemplates`. When Pod `database-0` is recreated, the StatefulSet reattaches the PVC tied to that ordinal, helping restore replica identity and data.

However, a StatefulSet does not verify that the old process on a partitioned node has terminated. If the control plane deletes the old Pod object and creates a new one elsewhere, the old process may still be running while the new Pod attaches the same claim or connects to the same database.

Key behaviors to understand:

- `ReadWriteOnce` restricts read-write mounts to a single node, not to a single cluster-wide process lock.
- `ReadWriteOncePod` limits a claim to read-write mounting by a single Pod where supported by CSI and Kubernetes; it still does not replace physical fencing or prove the old process stopped under all failure modes.
- Volume attach/detach coordinates attachment across nodes, though safety still depends on the CSI driver, cloud provider, and ability to fence old nodes.
- PV node affinity can pin a volume to one zone; it does not replicate data to other zones.
- Per-replica PVCs isolate member storage; they do not automatically provide replication or consensus between replicas.

For databases, let the database engine manage replication, elections, and consistency; Kubernetes provides Pod lifecycle, placement, volumes, and networking. Never build a custom controller that picks a primary solely from Pod Ready status without write-protection protocols.

## 9. Readiness, Liveness, and PDBs Are Not Anti-Split-Brain Mechanisms

Kubernetes health mechanisms address different problems:

| Mechanism | Purpose | What it does not guarantee |
|---|---|---|
| Readiness probe | Indicates whether a Pod is eligible for new traffic | Does not stop a process or revoke write privileges |
| Liveness probe | Tells kubelet to restart a container on probe failure | Does not verify another replica holds safe write ownership |
| Startup probe | Grants startup time before liveness/readiness apply | Does not handle membership or quorum |
| PodDisruptionBudget | Limits certain voluntary evictions via Eviction API | Does not stop node crashes, network partitions, or involuntary disruptions |
| StatefulSet | Preserves ordinals and binds claims per Pod | Does not elect primaries or fence old nodes |
| Service/EndpointSlice | Selects healthy endpoints for traffic | Does not block direct connections or writes from isolated processes |

Never configure liveness probes to restart a database simply because a node cannot reach a peer. If both sides respond to timeouts by restarting or electing leaders, outages amplify. Health checks should distinguish internal process failure from external network or dependency issues.

## 10. How Does Split-Brain Occur?

Suppose a database has one primary and one standby exchanging heartbeats. A partition prevents them from communicating:

1. The primary stays alive and keeps accepting writes from clients on side A.
2. The standby stops receiving heartbeats and assumes the primary is dead.
3. The standby promotes itself to primary on side B.
4. Clients on both sides keep writing.
5. Two independent data histories diverge.

When networking heals, the two nodes cannot simply sync via "newest node wins" if both committed valid transactions. A mechanism is needed to establish authoritative history and reconcile or discard transactions on the other branch.

Diagram:

```mermaid
flowchart TB
    subgraph A["Partition A"]
      PA[Old Primary]
      CA[Client A]
      CA --> PA
      PA --> DA[(Data History A)]
    end
    subgraph B["Partition B"]
      PB[Promoted Standby]
      CB[Client B]
      CB --> PB
      PB --> DB[(Data History B)]
    end
    PA <-. "Heartbeats broken" .-> PB
    A -. "Network partition" .- B
    DA --> REC[Recovery and reconciliation]
    DB --> REC
    REC --> DEC{Determine authoritative history}
    DEC -->|By consensus / fencing| SAFE[Resume single valid writer]
    DEC -->|Cannot merge automatically| MANUAL[Controlled recovery]
```

Split-brain can cause:

- Lost updates: one branch gets overwritten during merge.
- Double spending: the same balance is spent on both sides.
- Duplicate identities: two processes issue the same ID or hold the same logical lease.
- Divergent schemas/metadata: both sides apply conflicting structural changes.
- Corrupt filesystems: multiple writers mutate a filesystem lacking multi-writer support.
- Duplicate side effects: charging payments, sending emails, or emitting messages twice.

Not every partition leads to split-brain. Proper consensus protocols, quorum, and fencing force the side without write authority into read-only mode or halt strongly consistent writes.

## 11. Leader Election Must Pair with Fencing

Leader election selects which process acts as leader under a protocol. Kubernetes Leases are often used to coordinate leader election for controllers or applications; a Lease holds holder identity and renewal timestamps updated via the API server.

Leases help choose a logical leader, yet leases alone cannot protect data during a network partition:

- An old node can be cut off from the API server while still reaching the database.
- Its Lease expires and a new leader is elected.
- The old process may not realize its Lease lapsed and continue issuing writes.
- Clock skew, long GC pauses, or network delays can skew observed lease windows.

**Fencing tokens** add an extra layer of protection: each new ownership grant increments a monotonic token. The data store accepts writes only from the latest token; writes carrying an older token from a stale leader are rejected.

Conceptual example:

```text
Leader A receives token 41
Leader A gets partitioned
Lease expires, Leader B receives token 42
Storage records current token = 42
Leader A sends write with token 41 -> rejected
Leader B sends write with token 42 -> accepted
```

Fencing only works when the component protecting the data atomically checks the token before or during the write. If tokens are only logged or checked client-side without storage enforcement, an old leader can still write.

In databases, fencing can be enforced via epochs/terms, generation numbers, conditional transactions, tokenized advisory locks, or native consensus/database mechanisms. The implementation must fit the storage engine and cover every write path.

## 12. Deciding Serving Modes by Quorum and Business Requirements

When part of a cluster is isolated, applications can adopt modes such as:

- **Read-write on the quorum side:** only the side holding a valid majority/leader accepts strongly consistent writes.
- **Read-only on the minority side:** serve known-safe reads while explicitly signaling potential staleness.
- **Reject/time out critical operations:** refuse transactions when commit authority cannot be verified.
- **Degraded mode:** allow features independent of authoritative state (such as reading a catalog cache) while pausing payments or ID issuance.
- **Local writes with reconciliation:** viable only when the business tolerates conflicts and defines clear merge rules.

Classify operations by invariant. Example:

| Operation | Allowed in minority partition? | Reason |
|---|---|---|
| Read catalog cache | Possibly, if stale data is acceptable | Does not alter authoritative state |
| View account balance | Return staleness-labeled data or reject | Stale reads could drive wrong decisions |
| Transfer funds | Usually reject if commit/quorum unconfirmed | Prevents double spending |
| Record local audit event | Possibly with unique IDs and reconciliation | Must prevent loss or duplicates during sync |
| Allocate globally unique IDs | Requires allocator/consensus or disjoint ID ranges | Two sides must never issue the same identifier |
| Update user profile | Possibly via versioning/merge if domain allows | Conflicts may be resolved field-by-field |

Availability must be measured by valid business operations, not simply HTTP 200 responses. Returning HTTP 200 while writing to an unmergeable branch is not genuine availability.

## 13. Designing Replica and Quorum Placement Across Failure Domains

To survive losing a zone, voters or replicas must be distributed so no single zone holds a decision-making majority. Node labels and topology spread can guide placement.

Example Pod template spreading replicas across zones:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: ledger
      containers:
        - name: database
          image: example/ledger-db:5.2
          resources:
            requests:
              cpu: "1"
              memory: "2Gi"
```

This is a placement example; it does not configure database replication, quorum, or leader election. The application/database itself must support three members and majority rules. If a cluster only spans two zones or one zone lacks capacity, `DoNotSchedule` can hold Pods Pending; weigh the trade-off between strict spread and recovery flexibility.

In addition to topology spread:

- Use `podAntiAffinity` or topology constraints to keep voters off the same node.
- Ensure node pools in every zone have enough CPU/RAM, Pod slots, and storage.
- Account for DaemonSets, Pod surge, and surviving capacity after losing a failure domain.
- Use storage whose replication/availability matches the database; never mistake zone-local volumes for replicated data.
- Size quorum membership by voter count and failure domains, not arbitrary Pod counts.
- Monitor inter-zone network latency so quorum commits stay within latency budgets.

Never place all replicas in one zone and add a PodDisruptionBudget while claiming HA. PDBs do not spread replicas or protect against zone loss.

## 14. Response Procedure When Suspecting a Network Partition

When a stateful workload loses communication between replicas, avoid immediately promoting or force-deleting. First establish which side holds authoritative state.

### Step 1: Scope the Partition

Check:

- Which nodes are Ready, NotReady, or Unknown.
- Whether Pod-to-Pod traffic is broken between specific zones/nodes.
- Which nodes can still reach the API server, database, storage, and clients.
- Whether only one port/protocol fails or all network paths fail.
- Whether DNS, CNI, routes, firewalls/security groups, MTU, or NetworkPolicies changed.

### Step 2: Check Membership and Quorum

Inspect state directly from the stateful system itself: active members, leader/term, commit index, replication lag, voter count, and quorum status. Never infer quorum from `kubectl get pods`.

### Step 3: Prevent Dual Writes

Verify the election protocol holds a majority and storage enforces fencing. If you cannot prove the old node is fenced, do not promote a second writer for the same data. You may need to pause writes, isolate networking, or trigger infrastructure fencing per runbook.

### Step 4: Enforce Serving Mode

Allow strongly consistent operations only on the side holding commit authority. Keep the other side read-only, degraded, or rejecting requests per business policy.

### Step 5: Restore Connectivity and Reconcile Data

Once networking recovers, inspect leader/term, log positions, replication lag, checksums, transactions, and divergent records. Follow database recovery procedures. Never delete PVCs or restart all replicas simultaneously.

### Step 6: Verify Before Reopening Writes

- Membership is stable with a single valid leader.
- Quorum is established.
- New fencing token/epoch is accepted by the data store.
- Replicas have caught up per policy.
- Read/write checks and business invariants pass.
- Metrics and logs show no remaining split-brain or replication divergence.

## 15. Kubernetes Commands Supporting Diagnostics

The commands below provide the Kubernetes view; pair them with database/consensus tools to evaluate data safety:

```bash
# View node conditions and overall status
kubectl get nodes -o wide

# Inspect node details, taints, and events
kubectl describe node <node-name>

# View Pods by node, IP, and status
kubectl get pods -n production -o wide

# View Pod events and why a Pod is unready
kubectl describe pod <pod-name> -n production

# View Service EndpointSlices
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=ledger -o wide

# View StatefulSet, PVCs, and PVs
kubectl get statefulset -n production
kubectl get pvc -n production
kubectl get pv

# View events in the namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

These commands do not prove which replica holds the latest data or which leader may write. Use database-native tools to inspect term/epoch, quorum, replication state, and commit index.

When debugging network paths, test specific source/destination pairs: Pod IP, node IP, port, protocol, and zone. Never conclude the entire cluster lost networking from a single DNS test or one Service request.

## 16. Metrics to Monitor

| Group | Metrics or states | Meaning |
|---|---|---|
| Network | Packet loss, RTT, retransmissions, connection resets per zone/node pair | Detects partitions or link degradation |
| Membership | Reachable voters, quorum status, leader changes | Identifies which group holds decision authority |
| Replication | Lag, log/commit index, unapplied entries | Measures data synchronization |
| Consistency | Conflict count, stale reads, rejected writes, divergent checksums | Measures impact on data correctness |
| Fencing | Current epoch/token, stale-token rejections | Verifies stale writers are blocked |
| Kubernetes | Node Ready, Pod readiness, endpoint counts, restarts, evictions | Tracks infrastructure and workload status |
| Recovery | Failover duration, catch-up duration, RPO/RTO | Tracks recovery against objectives |

Alert on quorum loss, frequent leader changes, replication lag exceeding thresholds, abnormal spikes in stale-token write rejections, or two nodes reporting primary simultaneously. Distinguish infrastructure alerts from data-correctness alerts.

## 17. RPO, RTO, and Data-Loss Decisions

RPO (Recovery Point Objective) is the maximum data loss an organization accepts during recovery. RTO (Recovery Time Objective) is the target time to restore service.

- Synchronous replication reduces the risk of losing acknowledged transactions, yet increases latency and can halt writes when links or quorum break.
- Asynchronous replication improves latency and availability, yet can lose unpropagated writes during failover.
- Snapshots and backups aid data recovery, yet do not replace replication or fencing.
- One application may choose read-only during a partition to preserve strong consistency and accept higher RTO.
- Another may accept local writes and reconciliation to preserve availability, requiring explicit RPO and conflict policies.

No single RPO/RTO fits every stateful workload. Data owners must set business-driven objectives, then rehearse failover and restores under production-like conditions.

## 18. Practice Scenario: Three-Replica Database Split into Two Sides

A database has three voters: `db-0` in Zone A, `db-1` in Zone B, and `db-2` in Zone C. A routing fault cuts Zone C off from A and B, while `db-2` keeps running and stays reachable by some clients.

The system uses a majority quorum of two:

1. `db-0` and `db-1` still communicate, retaining quorum to maintain leadership and commits per protocol.
2. `db-2` on the minority side cannot commit authoritative writes.
3. Clients reaching `db-2` must be redirected, given errors, or restricted to read-only per policy; `db-2` must never promote itself as an independent writer.
4. Kubernetes may mark `db-2`'s node NotReady if it loses API server connectivity. However, that status does not prove the database process stopped.
5. If the control plane creates a replacement Pod, storage/consensus protocols must fence or eliminate the old writer before the new replica acts under the same identity.
6. When networking heals, `db-2` must catch up logs from the valid leader. If local state diverged, follow database recovery procedures, potentially rebuilding the replica.
7. Reopen write traffic only after confirming membership, quorum, replication, and fencing.

What matters is voter count and commit authority, not just `READY 2/3` on the StatefulSet. Pod Ready is a probe signal; it does not prove a replica holds write authority or is synchronized.

## 19. Design and Operational Principles

- Define data invariants and per-operation consistency levels before choosing a replication model.
- Distinguish process crashes, node disconnects, and network partitions; timeouts do not prove a process stopped.
- Use consensus/quorum for metadata and operations requiring a single authoritative history.
- Never allow a minority partition to assume write authority if linearizability is required.
- Pair leader election with fencing tokens enforced by the data store.
- Spread voters across zones/racks and size capacity for losing a failure domain.
- Use StatefulSets/PVCs for identity and storage lifecycle, without mistaking them for database HA protocols.
- Use readiness to steer traffic; never use readiness/liveness as a writer-locking mechanism.
- Never force-delete Pods or attach volumes on a new node before verifying the old process is fenced.
- Maintain runbooks for partitions, failovers, rejoins, replica rebuilds, and data reconciliation.
- Run controlled partition tests measuring RPO/RTO, quorum recovery, and duplicate side effects.
- Monitor networking, membership, replication, fencing, and business invariants together.

## 20. Self-Check

1. Distinguish a process crash from a network partition. Why does a timeout not prove a leader is dead?
2. Why can a Pod marked NotReady keep running on an isolated node?
3. What trade-off does CAP describe during a partition? Which concept does Consistency in CAP resemble?
4. With three voters using majority quorum, how many votes are required to commit, and how many voters can be lost?
5. Why does placing three voters one per zone survive a zone loss better than placing two voters in the same zone?
6. Why do StatefulSets and PVCs not prevent split-brain on their own?
7. How does ReadWriteOnce differ from ReadWriteOncePod, and why does neither replace fencing?
8. Do readiness probes and PodDisruptionBudgets prevent an old process from writing data?
9. In which partition scenario can Lease-based leader election fail without fencing?
10. Where must fencing tokens be checked to protect data?
11. When one side lacks quorum, what serving modes can an application choose?
12. Why should you avoid force-deleting a Pod and starting a new writer immediately when a node turns NotReady?
13. How do synchronous and asynchronous replication affect latency, availability, and RPO?
14. Once networking recovers, what must be verified before reopening write traffic?

**Suggested answers:**

1. A process crash means the process exited; a network partition means communication paths broke while processes may still be running. A timeout only proves the caller received no reply within the deadline, not that the process died.
2. A node can lose connectivity to the API server while containers and processes keep executing; the control plane cannot immediately observe real process state on the node.
3. During a partition, a system trades off strong consistency against availability on every side. Consistency in CAP is usually interpreted close to linearizability.
4. Majority of three voters is two votes; one voter can be lost while retaining quorum.
5. Losing one zone removes only one voter, so the other two still form a majority. If two voters share a zone, losing that zone breaks majority.
6. StatefulSets keep ordinals and PVCs keep volumes; they do not elect leaders, run consensus, or prove an old process stopped.
7. RWO limits read-write mounts to one node; RWOP limits them to one Pod where supported by CSI/Kubernetes. Neither guarantees the old node/process is fenced in every partition scenario.
8. No. Readiness governs new traffic via endpoints; PDBs limit certain voluntary evictions. Neither revokes write capability from a running process.
9. An old leader isolated from the API server may not realize its Lease expired and continue sending writes to storage if storage does not check updated ownership.
10. The data store or authoritative write layer must atomically validate the token before/during each write and reject stale tokens.
11. Options include read-only mode, rejecting/timing out critical operations, degraded mode, or local writes with reconciliation if conflicts are acceptable.
12. Deleting a Pod object does not prove the old process stopped. A new writer could run concurrently and cause split-brain or overwrite data.
13. Synchronous replication lowers the risk of losing acknowledged writes, yet raises latency and can refuse writes if quorum is lost; asynchronous replication reduces latency, yet can lose unpropagated writes during failover.
14. Verify stable networking, membership/quorum, leader/term, fencing epoch, replication catch-up, conflicts/checksums, and business invariants before reopening write traffic.
