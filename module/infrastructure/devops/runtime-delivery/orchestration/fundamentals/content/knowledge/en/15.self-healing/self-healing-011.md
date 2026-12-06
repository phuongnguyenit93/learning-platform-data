# Assessing the Risk of Two Replicas Writing Data Simultaneously and Concurrency Prevention Mechanisms

## Why Can Two Replicas Writing Simultaneously Corrupt Data?

Kubernetes frequently runs multiple replicas of a workload to increase availability and self-heal when Pods or nodes fail. For stateless applications, multiple replicas can handle requests independently because critical state lives in shared services such as databases, caches, or object storage. For stateful applications, replicating processes is trickier: two copies may view the same dataset and perform concurrent write operations.

If two processes update the same record, file, or business state without proper synchronization, the system can suffer **lost updates**, data overwrites, dirty reads of incomplete state, duplicate transactions, or corrupted data structures. If each process believes it is the sole replica permitted to write, a connectivity loss or slow failover can also cause **split-brain**: two writers operating concurrently and making conflicting decisions.

Increasing replica counts does not automatically make data safer. Before scaling a stateful workload, clarify who owns write rights, where data is shared, which operations must be atomic, and how the system handles a replica that loses connectivity yet keeps running.

## Identifying Data Access Patterns

Not every multi-replica workload needs a shared locking mechanism. Classify how replicas access data:

| Pattern | Characteristics | Primary Risk |
|---|---|---|
| Each replica owns separate data | Each Pod has its own PVC or data namespace; no shared writes to the same dataset | Duplicate processing of the same business task if work partitioning is unclear |
| Multiple readers, single writer | Replicas read data; one leader or primary holds write rights | Two writers appear when the old leader has not stopped before a new leader is elected |
| Multiple replicas write through a database | Replicas write to the same database via transactions | Lost updates, deadlocks, duplicate operations, or business invariant violations without concurrency control |
| Multiple replicas write files | Pods mount a shared volume and modify the same files or directories | Overwrites, file corruption, inconsistent metadata updates, or locks unsupported by the backend |
| Multiple workers process the same queue | Multiple consumers receive messages from a broker | A message may be redelivered, processed twice, or completed out of order |

Design must reflect data and storage backend semantics. Looking only at Pod count or `Running` status does not reveal how many writers are active.

## Race Conditions and Split-Brain

### Race Condition: Unintended Operation Interleaving

A race condition occurs when the outcome depends on the interleaving order of concurrent operations. For example, two replicas both read a balance of 100, each subtracts 30, and each writes 70. If both writes succeed via unlocked read-modify-write without version checks, the final result is 70 instead of 40. One update was overwritten.

```text
Initial: balance = 100

Replica A reads balance = 100
Replica B reads balance = 100
Replica A computes 100 - 30 = 70
Replica B computes 100 - 30 = 70
Replica A writes balance = 70
Replica B writes balance = 70

Wrong result: balance = 70
Correct result if both transactions are serialized: balance = 40
```

### Split-Brain: Multiple Replicas Claiming Active Authority

Split-brain typically arises in active-passive or leader-based systems. Suppose replica A is leader and allowed to write. A loses connectivity to the control plane or coordination system, yet process A keeps running and can still reach the database. The system elects replica B as the new leader. If B begins writing before A is blocked, both A and B can mutate data simultaneously.

This is not merely "two Pods existing at once." Two Pods can safely coexist if each owns a separate shard or dataset. The danger appears when multiple processes believe they hold exclusive rights over the same resource or execute the same non-idempotent business action.

```mermaid
sequenceDiagram
    participant A as Replica A (old leader)
    participant C as Coordination store
    participant B as Replica B (new leader)
    participant D as Shared data store
    A->>C: Renew leader lease
    C--xA: Lost connection / no response
    B->>C: Acquire new leadership
    C-->>B: Grant new lease/term
    A->>D: Keeps writing unaware it lost authority
    B->>D: Starts writing with new leader authority
    Note over A,D: If data store does not block old writer, two replicas write concurrently
```

An expired lease or successful leader election does not guarantee the old process stopped. A process may experience a long pause, a one-way network partition, or slow scheduling/runtime execution, then resume running after authority moved to another replica. Therefore, write authorization must be enforced at the point where data is mutated, not only where leaders are elected.

## First Principle: Define Data Ownership Explicitly

Before picking locks or leader election, define ownership scope:

- **Single-writer for the entire dataset:** only one process writes to the dataset at a time.
- **Single-writer per shard/partition:** each process owns a subset of data; multiple writers operate concurrently on disjoint subsets.
- **Multi-writer with concurrency control:** multiple processes write the same data, while the database or storage enforces transactions, version checks, locks, or merge rules.
- **Append-only/event log:** multiple producers append events under clear contracts; duplicates and ordering are handled at the event/consumer layer.

Single-writer simplifies consistency at the cost of throughput ceilings. Sharding boosts parallelism, but requires partitioning, ownership tracking, and safe shard handoff between replicas. Multi-writer increases flexibility, yet demands storage with strong concurrency semantics.

Ownership must bind to concrete resources: a database primary, a partition, a file, an object key, or a task. Without clear boundaries, two processes may believe they operate on separate pieces while actually writing to the same target.

## Use Database Transactions and Concurrency Control

When data lives in a relational database or transactional store, prefer database-provided concurrency mechanisms over writing custom distributed locks in application code.

### Transactions and Row-Level Locks

Transactions group operations into an atomic unit under the database's isolation level. Row-level locks serialize updates to the same record.

PostgreSQL example illustrating locking a row before updating a balance:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 42
FOR UPDATE;

UPDATE accounts
SET balance = balance - 30
WHERE account_id = 42;

COMMIT;
```

`SELECT ... FOR UPDATE` holds a lock on the row until the transaction ends. Another transaction attempting to lock the same row must wait or handle timeout/deadlock policies. The application must still validate balances, errors, and rollbacks properly; this SQL snippet only illustrates locking, not a full transfer workflow.

### Optimistic Concurrency Control

When conflicts are rare, use a version column or compare-and-swap. An update succeeds only if the current version matches what the client read.

```sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE item_id = 1001
  AND version = 12;
```

If 1 row is updated, the client wrote cleanly from version 12. If 0 rows are updated, another transaction modified the data or the record is missing; the client must re-read and recompute per business rules. Never treat zero affected rows as success.

### Unique Constraints and Idempotency Keys

Two replicas can receive the same request or message. A unique constraint on a business ID or idempotency key makes the database reject duplicate creation.

```sql
CREATE TABLE payment_requests (
    idempotency_key TEXT PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    result JSONB NOT NULL
);
```

The application records the outcome by idempotency key in the same transaction as the business mutation. When the same request arrives again, the second replica looks up the saved result instead of executing the payment twice. This is especially valuable when a client times out without knowing whether the earlier transaction committed.

### Isolation Levels and Business Invariants

Transaction isolation determines how concurrent transactions observe each other's changes. `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` carry different semantics across databases. Anomalies such as write skew can occur if an application assumes reading multiple rows and updating one row is automatically serialized.

Define business invariants first—such as "only one reservation claims the last seat" or "total balance stays non-negative"—then pick transactions, locks, constraints, or isolation levels that uphold those invariants. Do not rely on a read-then-write sequence if the database does not guard the gap between them.

## Leases and Leader Election

For workloads needing one active process at a time, leader election can be used. Replicas run a protocol; one replica becomes leader while others stay standby. The leader periodically renews ownership. If it fails to renew within the deadline, another replica can take over.

Kubernetes provides the `Lease` API under the `coordination.k8s.io` API group. A Lease is a lightweight object recording the holder, renewal timestamp, and lease duration. Controllers or applications can use Leases to coordinate leader election.

Example Lease object:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: orders-writer
  namespace: production
spec:
  holderIdentity: orders-worker-0
  leaseDurationSeconds: 15
  acquireTime: "2026-12-02T03:00:00Z"
  renewTime: "2026-12-02T03:00:05Z"
  leaseTransitions: 2
```

Timestamps and holder values in this example only illustrate Lease state. In practice, a leader election library manages acquire/renew updates; never hardcode static timestamps in a manifest to create a locking mechanism.

Applications using client-go can use `LeaseLock` and the leader election library. Each replica needs a distinct holder identity and appropriate permissions to get/create/update Leases in the namespace. Typical parameters include `LeaseDuration`, `RenewDeadline`, and `RetryPeriod`; ensure `LeaseDuration` exceeds `RenewDeadline`, and `RenewDeadline` exceeds `RetryPeriod`. Tunings must account for API server latency, network jitter, process pauses, and failover targets.

Leases help coordinate leadership, yet have clear limits:

- A Lease is coordination metadata stored in the Kubernetes API; it does not itself lock the database or files written by the application.
- When an old leader loses connectivity to the API server, it may not realize the lease moved to a new leader.
- If the old process continues running and still reaches the data store, it can keep writing unless the data store validates authority.
- An expired `leaseDurationSeconds` does not forcefully terminate the old process.
- Account for API server unavailability, clock skew, long pauses, and delayed Lease updates.

Therefore, leader election should be paired with **fencing** or data-store protections whenever concurrent writes could corrupt data.

## Fencing Tokens: Blocking Old Leaders from Continuing to Write

A fencing token is a value that increases monotonically with each ownership grant. When a replica gains writer authority, it receives a token higher than all prior leaders. The data store tracks the highest accepted token and rejects any operation carrying a lower token.

Example:

```text
Replica A receives fencing token = 41
Replica A writes data with token 41

A's lease expires; Replica B receives token = 42
Data store records highest token = 42

Replica A wakes up after a long pause and tries writing with token 41
Data store rejects it because 41 < 42
Replica B's write with token 42 is accepted
```

Crucially, the data store must verify the token inside the same atomic boundary as the write. If the token is only checked by the application before calling the database, an old process can pass the check, pause while the new leader writes, wake up, and execute the already-checked write.

One implementation pattern lets the database issue a monotonically increasing epoch on writer handoff, then requires every write to carry the current epoch. Conceptual example on the same row:

```sql
-- Coordinator grants new writer authority by incrementing epoch atomically
UPDATE protected_state
SET fencing_epoch = fencing_epoch + 1
WHERE resource_id = :resource_id
RETURNING fencing_epoch;

-- Writer can update only if its token is still the current epoch
UPDATE protected_state
SET value = :new_value,
    version = version + 1
WHERE resource_id = :resource_id
  AND fencing_epoch = :current_epoch;
```

These two statements form two steps of one protocol: authority to increment epochs must be restricted to a trusted coordinator, while every write checks the epoch inside the update statement itself. The database locks the row during updates so epoch increments and writes are ordered on the same resource. Token issuance must guarantee monotonic growth without reverting after restarts or state restores. Never use client wall-clock timestamps as fencing tokens without mechanisms guaranteeing strict ordering and uniqueness.

Fencing tokens are not an automatic feature of Kubernetes Leases. `leaseTransitions` helps observe holder changes, yet should not blindly serve as a durable fencing token: Leases can be deleted/recreated and data stores do not inspect this field automatically. Applications and data stores must coordinate to implement monotonic tokens checked at the write boundary. If a database or storage engine cannot verify tokens, pick an equivalent single-writer safeguard or design operations to be safe under concurrency.

## Distributed Locks and Their Known Limits

Distributed locks are commonly built on database rows, Redis, coordination services, or consensus systems. Clients acquire a lock, hold it for a duration, renew while active, and release upon completion.

A distributed lock must account for many edge cases:

- A client dies before releasing the lock.
- A network partition prevents renewal while the client still reaches the data store.
- A client pauses longer than the lease duration, then wakes up and keeps running.
- Two clients both believe they acquired the lock due to implementation bugs or lock-store semantics.
- Lock-store failover or data loss rolls back lock state.
- Clock skew between clients and servers if algorithms rely on clocks.

TTLs prevent locks from being held forever if a client dies, but do not stop an old client from acting after its TTL expires. Hence, distributed locks protecting critical data should combine with fencing tokens or atomic operations at the resource. If you only need to guard a database update, database transaction locks or unique constraints are usually simpler and more reliable than adding a separate lock service.

Do not treat a standalone Redis `SET key value NX PX ...` as a complete solution for every distributed locking problem. Evaluate acquire/release algorithms, lock-owner tokens, renewals, failover, replication semantics, and fencing at the target resource. A release command must verify only the current owner can delete the lock; otherwise, an old client can delete a new client's lock.

## Kubernetes Storage Access Modes Are Not Distributed Locks

Kubernetes PersistentVolumes have access modes such as `ReadWriteOnce` (RWO), `ReadOnlyMany` (ROX), `ReadWriteMany` (RWX), and `ReadWriteOncePod` (RWOP). These modes describe how volumes can be mounted per storage plugin capabilities; they do not replace application-layer concurrency control.

| Access Mode | General Meaning | What Does It Not Guarantee? |
|---|---|---|
| `ReadWriteOnce` | Volume can be mounted read-write by one node | Does not mean only one Pod or one process writes; multiple Pods on the same node can share access depending on driver |
| `ReadOnlyMany` | Can be mounted read-only from multiple nodes if backend supports | Does not ensure source data is not modified by another writer |
| `ReadWriteMany` | Can be mounted read-write from multiple nodes if backend supports | Does not serialize file operations or prevent two apps from writing the same data |
| `ReadWriteOncePod` | Restricts volume mount to one Pod at a time, when supported by CSI driver and cluster | Does not limit processes/containers inside that Pod; does not lock databases or resources outside the volume |

RWO is a node-level constraint, not a Pod-level exclusive lock. If two replicas are scheduled onto the same node and the volume permits it, both can access it together. RWOP is stricter at the Pod scope, yet does not replace transactions or file locking inside the Pod.

With shared filesystems via RWX, locking and cache coherence depend on the underlying filesystem. Some network filesystems support distributed locking; some workloads or mount options may not deliver the semantics the application expects. Test actual behavior on your specific CSI driver and backend. Never assume an access mode prevents lost updates or split-brain.

## StatefulSet Gives Replicas Identity but Does Not Create a Single-Writer

StatefulSet gives each Pod a stable identity, ordinal, network identity, and typically a dedicated PVC via `volumeClaimTemplates`. This is a strong foundation for database clusters or distributed systems that need to track running members.

Example of a headless Service and StatefulSet creating dedicated PVCs per replica:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger
  namespace: production
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
---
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
      containers:
        - name: ledger
          image: registry.example.com/ledger:1.0.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-zonal
        resources:
          requests:
            storage: 20Gi
```

Each Pod gets its own PVC, such as `data-ledger-0`, `data-ledger-1`, `data-ledger-2`. This isolates data per replica and avoids multiple Pods writing to the same filesystem. However, StatefulSet does not synchronize data across PVCs, elect primaries via consensus, or enforce a single writer. Those responsibilities belong to the database, Operator, or distributed application.

If all replicas write to the same external database, running inside a StatefulSet does not make their transactions automatically safe. If each replica owns a distinct shard, the application must still prevent two Pods from claiming the same shard during failovers.

## Active-Passive and Active-Active Designs

### Active-Passive: One Writer, Standby Replicas

In an active-passive model, one replica holds write rights while others stand by or serve reads only. When the leader fails, a new leader is elected. To avoid split-brain, you need:

1. A consensus or leader election protocol with clear rules.
2. Leases/heartbeats to detect when a leader stops renewing.
3. Fencing tokens or epoch validation in the data store to reject old leaders.
4. Mechanisms to transfer write authority and update primary endpoints/connections.
5. Procedures to sync or recover data before the new leader accepts writes.

Active-passive suits systems requiring a single writer that can tolerate failover latency. Overly aggressive failure detection causes false failovers; overly slow detection increases downtime. Tune based on latency, network jitter, and RTO targets.

### Active-Active: Controlled Multiple Writers

Active-active permits multiple replicas to accept writes simultaneously. This does not mean every replica writes arbitrarily. You need one of these approaches:

- A database supporting transactions and concurrency control over shared data.
- Partitioned/sharded data so each writer owns non-overlapping scope.
- Consensus or replication protocols supporting multi-writer conflict resolution.
- Deterministic merge semantics, such as CRDTs or event-based merges, where domain rules allow.

Active-active can improve throughput and multi-region availability, while complicating conflict resolution, event ordering, consistency, and failover. Never build multi-master by having multiple Pods write to the same file or record and hoping timestamps resolve conflicts.

## Queue Consumers and Duplicate Message Handling

Multiple workers often consume from a message broker concurrently to boost throughput. A broker may redeliver a message if a consumer disconnects before acknowledging (ack), or if processing finishes yet the ack fails to reach the broker. Thus, a message can be processed more than once even with only a single active consumer.

Consumer design should:

- Use message IDs or business keys to identify already-processed work.
- Save idempotency records in the same transaction as data changes.
- Ack only after processing commits per required semantics.
- Match visibility timeout/lease to processing duration and renew if the broker supports it.
- Ensure two consumers do not process the same partition when the broker expects a single consumer per partition, or use fenced claims/locks.
- Handle poison messages with bounded retries and dead-letter queues.

Consumer groups or partition assignments coordinate who receives messages, yet during rebalances or consumer pauses, a new consumer can receive a partition while the old consumer has not fully stopped. If sinks do not verify generation/fencing or idempotency, an old consumer can write late results after the new consumer.

## Verifying Writer Authority at the Write Boundary

A single-writer system should perform one final check right where data is mutated. For instance, a database can store `owner_id` and `epoch`; every write transaction must pass the current epoch. A stored procedure or `WHERE epoch = :expected_epoch` condition checks authority and updates data within the same transaction.

```sql
-- Illustrates database-level fencing concept; must execute atomically
UPDATE protected_state
SET value = :new_value,
    version = version + 1
WHERE resource_id = :resource_id
  AND fencing_epoch = :current_epoch;
```

If zero rows are updated, the writer no longer holds the accepted epoch or the resource does not exist. The application must abort the operation and refresh authority rather than ignoring the outcome.

In filesystems, file locks can be used if the filesystem and runtime provide the needed semantics. However, file locks vary widely in scope and durability; process crashes, node partitions, stale file descriptors, or network filesystems can break assumptions. For critical data, database transactions or storage services with explicit write-coordination APIs are easier to verify.

## Graceful Shutdown Is Not Enough to Block Old Writers

Kubernetes sends a termination signal to containers when a Pod is deleted or replaced, then waits for the grace period before forcibly killing processes. `preStop` hooks and `SIGTERM` handling help applications stop accepting new work, finish or cancel in-flight tasks, and release resources.

This is a necessary practice, not a standalone single-writer guarantee. Nodes can lose power, processes can pause, networks can partition, or the kubelet may be unable to deliver signals in time. An old leader can keep writing to a data store after the control plane grants authority to a new leader. Graceful shutdown must therefore pair with leases/fencing and concurrency control at the data store.

With a StatefulSet, deleting a Pod and recreating the same ordinal also does not automatically prove the old process stopped on a partitioned node before the replacement Pod starts on another node. Storage attach/detach and CSI can block some concurrent volume attachments, yet do not replace data-protection mechanisms when backends allow multiple writers or when applications write to external services.

## Common Design Mistakes

- **Assuming two replicas cannot write concurrently because RWO is used:** RWO restricts nodes, not a single Pod.
- **Assuming StatefulSet guarantees single-writer:** StatefulSet manages identity and PVCs; writer authority belongs to application/database logic.
- **Using Leases without fencing:** Old leaders can keep writing if the data store does not reject stale tokens.
- **Treating TTL as proof the old process is dead:** TTL only expires ownership in the lock store; it does not stop processes.
- **Using `replicas: 1` as a locking mechanism:** Rollouts, node partitions, or controller replacements can create windows where two processes live simultaneously.
- **Relying solely on `preStop` to hand off leadership:** Hooks may never run on node loss or forced kills.
- **Assuming messages are delivered only once:** Many brokers provide at-least-once semantics; consumers must be idempotent or deduplicate.
- **Retrying write operations without idempotency:** Timeouts can happen after transactions commit, causing duplicate writes or charges.
- **Using client clocks to arbitrate writers:** Clock skew and pauses make timestamp ordering unreliable without fencing.
- **Using file locks on unverified backends:** Locking semantics differ between local and network filesystems.

## Workflow for Assessing Two-Writer Risk

Before scaling or enabling failover for a stateful workload, walk through these steps:

1. **Identify shared resources:** Databases, PVCs, RWX filesystems, object keys, queue partitions, or external devices.
2. **List all possible writers:** Current Pods, terminating old Pods, replicas on partitioned nodes, retry workers, cron jobs, and admin tools.
3. **Define data invariants:** Conditions that must always hold, such as non-negative balances or single partition ownership.
4. **Select an ownership model:** Single-writer, shard ownership, or multi-writer with clear transactions/merges.
5. **Select synchronization mechanisms:** Database locks, optimistic versions, unique constraints, leases/leader election, consensus, or partition assignments.
6. **Verify fencing:** Confirm the data store rejects operations from an old leader after a new leader is granted authority.
7. **Test realistic faults:** Kill Pods, sever API server connectivity, partition networks, pause processes, induce NotReady nodes, and fail over storage.
8. **Reconcile data:** Confirm zero lost updates, duplicate operations, stale writes, or inconsistent data.
9. **Monitor operations:** Track leader identity, lease renewal failures, fencing rejections, lock contention, transaction retries, and duplicate messages.

## Inspecting on Kubernetes

The following commands help inspect replica counts, Pods, PVCs, access modes, and Leases. They do not by themselves prove data is safe from concurrent writes; combine them with metrics and data-store checks.

```bash
# View workloads and current Pods
kubectl get deployment,statefulset,pods -n production -o wide

# View PVCs and access modes
kubectl get pvc -n production

# View PVs and volume node affinity
kubectl get pv
kubectl describe pv <pv-name>

# View Leases used for leader election
kubectl get lease -n production
kubectl describe lease orders-writer -n production

# View events when Pods are replaced or volume attach fails
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Check whether ServiceAccount has permissions to operate on Leases
kubectl auth can-i get leases.coordination.k8s.io -n production
kubectl auth can-i create leases.coordination.k8s.io -n production
kubectl auth can-i update leases.coordination.k8s.io -n production
```

Applications using leader election need an appropriate Role/RoleBinding to get, create, and update Leases in the namespace. Grant only the necessary Lease permissions; never grant `cluster-admin` just for leader election. If multiple workloads use separate Leases, name and namespace them clearly to avoid accidental collisions.

## Synthesis Scenario: Two Replicas Writing to a Shared File

A reporting application runs two replicas. Both Pods mount the same RWX-capable PVC and write to `/reports/current.csv`. When one Pod slows down, the other starts generating a new report. If both overwrite the same file without locking or atomic writes, contents can interleave, the file can be truncated, or one report overwrites the other.

Design options include:

- **Split files by job/partition:** each replica writes to a uniquely named file, followed by an aggregation step producing the final output.
- **Use a queue with consumer ownership:** each job is claimed cleanly; processing is idempotent and outputs are stored by job ID.
- **Use fenced locking:** one writer holds authority to create the current report; storage or metadata store rejects writers carrying stale tokens.
- **Write temporary files and publish atomically:** the writer creates a dedicated file, flushes and completes it, then renames or updates a manifest per filesystem-supported semantics. This lowers partial-file risk, though ownership is still needed if multiple writers publish the same target name.
- **Use a database/object store with conditional writes:** store version/ETag and accept updates only if the current version matches.

Do not simply reduce `replicas` to 1 and consider the issue solved. A Pod can be replaced before the old process genuinely exits; a CronJob or manual process might also write the same data. Write authority must be protected where data is stored.

## Principles for Choosing a Mechanism

When multiple replicas write to the same database, favor database transactions, constraints, version checks, and idempotency. When a workload requires a single writer, use leader election or leases for coordination paired with fencing at the data store to block old writers. When data is partitionable, tie ownership to partitions and ensure ownership transfers carry epochs or equivalent synchronization. When sharing volumes, verify access modes and filesystem semantics while still enforcing locking or atomic writes at the application layer.

Self-healing can create replacement Pods very quickly, yet restoring a process does not mean write authority was transferred safely. A resilient design must handle cases where the new Pod is already running before the old Pod realizes it lost authority. When ownership, concurrency control, and fencing are properly in place, Kubernetes can replace replicas without letting self-healing produce two writers that corrupt data state.
