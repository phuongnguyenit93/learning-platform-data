# Boundaries Between Coordinator, Executor, and State Store

A distributed dataflow system typically involves multiple components collaborating on a job: a coordinator chooses where work runs, executors process data, and a state store retains results durably enough to recover after failures. When these three roles are blurred, systems develop hard-to-diagnose bugs: the coordinator bottlenecks by holding large payloads, executors write state without valid ownership, or checkpoints report complete while output data remains uncommitted.

This lesson belongs to the **Distributed Execution** chapter of the `DATAFLOW_PROGRAMMING` module. We will separate responsibilities across the control plane, execution/data plane, and state plane; distinguish orchestration metadata from business state; trace task lifecycles; manage leases, ownership, and fencing tokens; coordinate checkpoints with input offsets; and handle retries, replays, backpressure, and node failures. A Java 17 example illustrates how an executor receives an assignment, restores state, runs logic, and commits with version validation.

## 1. Three Roles and Three Boundaries

A common architecture defines three primary roles:

- **Coordinator:** manages topology, scheduling, partition/task assignments, progress tracking, and recovery decisions.
- **Executor/Worker:** receives assignments, reads inputs, runs operators, exchanges data, and produces results.
- **State store:** persists business state, checkpoints, offsets, changelogs, or snapshots per durability contracts.

~~~mermaid
flowchart TB
    C["Coordinator<br/>Control plane"]
    M[("Metadata store<br/>Task, lease, assignment")]
    E1["Executor A<br/>Execution plane"]
    E2["Executor B<br/>Execution plane"]
    S[("State store<br/>State, checkpoint, changelog")]
    I[("Input log / source")]
    O[("Output sink")]

    C <--> M
    C -->|"Assignment / lease"| E1
    C -->|"Assignment / lease"| E2
    E1 -->|"Read input"| I
    E2 -->|"Read input"| I
    E1 <--> S
    E2 <--> S
    E1 --> O
    E2 --> O
    E1 -->|"Heartbeat / status"| C
    E2 -->|"Heartbeat / status"| C
~~~

The coordinator typically maintains a separate **metadata store** for orchestration state. This metadata store differs from the application's state store:

| Data | Logical Owner | Example |
| --- | --- | --- |
| Topology and job configuration | Coordinator/control plane | DAG, parallelism, resource requirements |
| Assignments and leases | Coordinator/control plane | Which worker owns partition 7 |
| Task lifecycle | Coordinator/control plane | Pending, running, failed, completed |
| Attempts and fencing epochs | Coordinator/control plane | Run attempt 3, lease epoch 18 |
| Business state | State plane | Balances, aggregates, workflow states |
| Checkpoints and input offsets | State plane or checkpoint service | State snapshot alongside committed offsets |
| Outputs/changelogs | Output plane or sink | Published results, revisions, tombstones |

The critical boundary lies in **decision authority**:
- The coordinator decides *who runs what and when*.
- The executor decides *how to execute its granted assignment* within contract bounds.
- The state store decides *which state is durably persisted and which version is accepted*.

No component should absorb the responsibilities of the other two.

## 2. Coordinator: Managing the Control Plane

The coordinator governs the lifecycle of jobs and tasks. Typical responsibilities include:

1. Loading and validating topologies.
2. Splitting jobs into stages, partitions, and tasks.
3. Scheduling by resources, locality, priority, and dependencies.
4. Issuing assignments to executors.
5. Monitoring heartbeats, progress, and health.
6. Detecting unhealthy workers or tasks.
7. Revoking leases, reassigning work, and deciding retries.
8. Managing graph versions, job versions, and deployment configurations.
9. Coordinating checkpoint barriers or synchronization points if the runtime requires them.

The coordinator must retain enough metadata to reconstruct orchestration decisions after a restart. For instance, if worker A owns partition P7 and stops sending heartbeats, the coordinator needs to know which lease was issued, the current epoch, where the last checkpoint lives, and which offset the task committed through.

### 2.1. The Coordinator Does Not Process Individual Records

If every record had to call the coordinator for permission or state writes, the coordinator would become a bottleneck and a centralized failure domain.

Instead:
- Assignments are issued per task, partition, or batch.
- Executors read/write data directly against sources, sinks, and state stores.
- Executors send periodic or checkpoint-aligned heartbeats/progress reports.
- The coordinator receives only necessary orchestration events, staying off the per-record data path.

The coordinator may collect aggregate metrics such as records processed, lag, throughput, and task health. Per-record details belong in executor logs, traces, or metrics.

### 2.2. The Coordinator Holds Orchestration State

A task may carry states such as:

~~~text
PENDING
  -> SCHEDULED
  -> ASSIGNED
  -> RUNNING
  -> COMMITTING
  -> COMPLETED
~~~

Error branches can transition to `RETRY_WAIT`, `FAILED`, or `CANCELLED`. These are orchestration states; they do not prove business outputs have committed. A task should transition to `COMPLETED` only after the coordinator receives valid commit proof from the state/checkpoint/output protocol.

## 3. Executor: Executing Assignments

An executor is a process or runtime accepting work from the coordinator. It typically handles:

- Initializing operators and local resources.
- Reading inputs from sources/brokers/files.
- Deserializing, validating, and processing records.
- Executing transforms, joins, aggregations, and user functions.
- Exchanging data with peer executors.
- Managing buffers, in-flight tasks, and local caches.
- Writing state/changelogs/checkpoints through the state backend.
- Writing outputs per the sink contract.
- Reporting heartbeats, progress, metrics, and errors.

Executors may keep working state in RAM or local disk for speed, yet must clearly classify whether that state is:
- A discardable, rebuildable cache.
- Uncommitted working state.
- Already-committed state cached locally.
- Authoritative state protected by a backend/checkpoint protocol.

Never treat data residing solely in executor RAM as durable state.

### 3.1. Executors Run Strictly Within Assignment Bounds

An assignment typically contains:
- Job/stage/task ID.
- Partition or key range.
- Starting input offset/range.
- Checkpoint/version to restore.
- Attempt number.
- Lease epoch/fencing token.
- Resource limits and execution configuration.
- Graph/schema/code version.

An executor must never expand its scope to another partition simply because that partition appears idle. Moving ownership requires the coordinator to issue a new lease and the state store to recognize the corresponding fencing token.

### 3.2. Executors Can Die at Any Time

A worker can:
- Be killed by OOM.
- Lose network connectivity to the coordinator.
- Lose connectivity to the state store.
- Run out of disk or file descriptors.
- Suffer node eviction.
- Hang due to deadlocks or GC pauses.
- Run slower than timeouts.
- Restart mid-task.

Consequently, executors must treat local memory as ephemeral unless the backend provides explicit recovery guarantees. Tasks must be able to resume from checkpoints or replay inputs.

## 4. State Store: Authoritative Persistence

The state store retains data that must survive runs or restarts. Depending on the runtime, it may be:
- An embedded state backend on local disk backed by changelogs/replication.
- A database or key-value store.
- A persistent distributed cache.
- Checkpoint files on object storage.
- An ordered log paired with snapshots.
- A dedicated storage service for stateful stream processing.

The state store typically manages:
- Per-key/partition state.
- Window state and timer metadata.
- Checkpoints/snapshots.
- Committed input offsets or sequences.
- Changelogs for replay.
- Version and schema metadata.
- Dedup markers or idempotency state when needed.

### 4.1. The State Store Is Not a Scheduler

The state store must not decide which worker runs a task, which job has priority, or how many partitions exist. It exposes read/write operations with explicit contracts:
- Load state at a checkpoint.
- Apply state updates.
- Commit state and offsets.
- Validate versions/fencing tokens.
- Snapshot or restore.
- Return conflicts when versions have changed.

The coordinator can query the state store/checkpoint service for the latest checkpoint. Still, scheduling authority and state-commit validation must stay cleanly separated.

### 4.2. The State Store Is Not Merely a Cache

A cache can evict entries anytime because source-of-truth data lives elsewhere. An authoritative state store must specify:
- Durability levels.
- Consistency models.
- Update atomicity.
- Replication/backups.
- Versioning and schema evolution.
- Recovery after corruption or node loss.
- Retention and cleanup.

If the state backend lives only in one executor's RAM, the coordinator cannot guarantee task recovery once that executor vanishes.

## 5. Orchestration Metadata Differs from Application State

Both are frequently referred to as "state," yet their lifecycles and write authorities differ.

| Property | Orchestration Metadata | Application State |
| --- | --- | --- |
| Contents | Tasks, assignments, leases, attempts, topology | Aggregates, keyed state, windows, user data |
| Primary writer | Coordinator | Executors via state API |
| Readers | Coordinator, control APIs, executors receiving assignments | Executors owning partitions, query/restore services |
| Update frequency | On orchestration events | Per batch or even per record |
| Size | Typically smaller and metadata-oriented | Can be massive |
| Consistency | Needs consistency for ownership and lifecycle | Follows operator/job semantics |
| Recovery | Restores scheduler and task state | Restores computation results |
| Retention | Per job/attempt history | Per business rules, windows, and checkpoints |

For example, the coordinator records "worker-4 holds partition A under epoch 12." The state store records "partition A processed through offset 900 with current aggregate 72,500."

A task can show `RUNNING` at the coordinator while the latest persisted checkpoint remains at offset 850. There is no contradiction: the task has progressed in RAM without yet committing a new checkpoint.

## 6. Lifecycle of a Distributed Task

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant M as Metadata store
    participant E as Executor
    participant S as State store
    participant I as Input source
    participant O as Output sink

    C->>M: Persist assignment + lease epoch
    C->>E: Task assignment
    E->>S: Load checkpoint/state
    S-->>E: State + committed offset
    E->>I: Read from committed offset
    I-->>E: Input batch
    E->>E: Execute operators
    E->>S: Commit state + next offset
    S-->>E: Commit accepted/version
    E->>O: Publish output (transaction/idempotent protocol)
    E->>C: Report progress/commit
    C->>M: Update task metadata
~~~

A lifecycle can be summarized as:

1. **Plan:** coordinator builds an execution plan from topology.
2. **Schedule:** select a suitable executor.
3. **Assign:** grant task, partition, and lease epoch.
4. **Restore:** executor loads checkpoint and state.
5. **Run:** read inputs and run operators.
6. **Commit:** state backend writes state/offsets per protocol.
7. **Publish:** output is written per sink contract.
8. **Report:** executor reports progress/commits so the coordinator updates metadata.
9. **Complete:** task finishes once required commit and output conditions hold.

The exact ordering between state commit and output commit depends on architecture. When they span two systems lacking a shared transaction, outboxes, idempotent sinks, or recovery protocols handle crashes between the two steps.

## 7. Assignments, Leases, and Ownership

The coordinator grants ownership over a task/partition for a bounded duration. Leases detect unresponsive owners; fencing tokens prevent old owners from writing after ownership transfers.

### 7.1. Leases

A lease typically includes:
- Owner ID.
- Resource/partition ID.
- Expiration time.
- Heartbeat/renewal policy.
- Lease epoch or token.

Executors renew leases periodically. If renewal fails before expiry, the coordinator treats the worker as lost and reassigns the partition.

Lease timeouts balance trade-offs:
- Short timeouts: fast recovery yet higher risk of false positives during GC pauses or network jitter.
- Long timeouts: fewer unnecessary reassignments yet longer recovery delays.

### 7.2. Fencing Tokens

Suppose worker A holds epoch 10. A loses connectivity yet stays alive. The coordinator reassigns the partition to worker B with epoch 11.

If A recovers and tries to keep writing state, relying solely on lease timeouts is insufficient. The state store must reject any write carrying an epoch lower than the latest activated epoch.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A
    participant B as Worker B
    participant S as State store

    C->>A: Lease epoch 10
    A->>S: Commit with epoch 10
    S-->>A: Accepted
    Note over A: Disconnected, still running
    C->>B: Reassign with epoch 11
    C->>S: Activate fencing epoch 11
    B->>S: Commit with epoch 11
    S-->>B: Accepted
    A->>S: Delayed commit with epoch 10
    S-->>A: Rejected as stale
~~~

Fencing tokens must be checked right at the authoritative write boundary. Checking leases only on the executor or coordinator beforehand cannot prevent ownership changing immediately after that pre-check.

Before dispatching an assignment to a new owner, the coordinator or lease service must publish the new epoch to the state store/fencing registry. Thereafter, every partition commit must carry that epoch. If an old worker submits a lower epoch, the backend rejects the write even if that worker is still running and unaware its lease expired.

### 7.3. Leases and Fencing Solve Different Problems

- Leases detect that an owner may be lost.
- Fencing tokens block old owners from writing after new ownership is granted.

Both must work together. If a state store lacks fencing or conditional writes, another mechanism is needed to prevent split-brain writers.

## 8. Checkpoints and Commit Boundaries

A checkpoint represents a point from which the runtime can recover and resume processing. In stateful dataflows, checkpoints normally bind state to input positions.

A checkpoint may contain:
- State snapshots or changelog offsets.
- Input offsets/sequences per partition.
- Watermarks and window/timer state.
- Operator state.
- Schema/code versions.
- Graph/job epoch.
- Source/sink transaction metadata if applicable.

### 8.1. State and Input Offsets Must Stay Consistent

Suppose a worker processes input through offset 120.

In this convention, the checkpoint stores `next offset`, the first unprocessed position. If the last processed record was offset 120, `next offset` must be 121.

If offset 120 is committed before state is written:
- Worker crashes.
- The new run resumes at 121.
- State holds data only through 119.
- Record 120 is permanently lost from results.

If state commits through 120 while the offset still records 119:
- Worker crashes.
- Record 120 replays.
- Non-idempotent updates can double-count state.

Therefore, state and offsets must commit atomically or follow an equivalent protocol ensuring replays never corrupt results.

### 8.2. Output Sinks Are a Separate Boundary

Even when state and offsets commit together, external outputs may remain unwritten. For example:
- State store commits aggregate 100.
- Worker crashes before sending the aggregate to the target database.

If checkpoints declare completion while outputs stay unpublished, downstream misses data.

Common patterns:
- Transactional sinks committing alongside checkpoints/barriers.
- Transactional outboxes storing output intent with state, followed by idempotent publishing.
- Sink upserts keyed by key/version.
- At-least-once delivery paired with idempotency keys.
- Multi-phase commit protocols where supported.

Never claim exactly-once solely because input offsets and state commit atomically; external output side effects must also be covered.

## 9. Retries, Replays, and Idempotency

The coordinator can retry tasks when workers fail. Retries may run on different workers starting from a checkpoint older than what the previous worker held in RAM.

Distinguish:
- **Retry task:** rerunning an assignment or attempt.
- **Replay input:** re-reading previously read yet uncommitted records.
- **Restore state:** loading state from a durable checkpoint.
- **Duplicate output:** sinks receiving the same result again due to retries or timeouts.
- **Stale writer:** an old executor writing after reassignment.

Tasks need stable identities and distinct attempt numbers. Outputs should carry idempotency keys such as `(jobId, partitionId, inputRange, operatorVersion)` or an appropriate logical result key/version.

### 9.1. At-Least-Once and Exactly-Once

| Semantics | Meaning | What Must Be Handled |
| --- | --- | --- |
| At-most-once | Records are never reprocessed, yet may be lost | Only fits when data loss is acceptable |
| At-least-once | Records reprocess until confirmed | Sinks/state updates must be idempotent |
| Exactly-once | Logical effects appear once within the contract scope | Requires transactions or coordinated state/offset/output |

Exactly-once does not mean code executes only once. Tasks may execute multiple times; what matters is that observable commits neither duplicate nor drop effects.

## 10. Backpressure and Resource Limits

The coordinator, executors, and state store can each become separate bottlenecks.

- Coordinator overloads from excessive tiny tasks or overly frequent heartbeats.
- Executors overload when CPU, RAM, network, or in-flight work exceed capacity.
- State store overloads when read/write latency spikes, compaction lags, or quotas fill.
- Sinks overload when unable to absorb outputs quickly enough.

### 10.1. Distinguishing Capacity Types

| Capacity | Responsible Component | Signals |
| --- | --- | --- |
| Scheduling slots | Coordinator/executor pool | Free slot counts |
| CPU/memory | Executor | CPU utilization, heap, GC, queue depth |
| State I/O | State store | Read/write latency, pending compaction |
| Disk quota | State backend/storage | Bytes used, free space, write failures |
| Network | Executor/transport | Throughput, retransmissions, queue depth |
| Sink throughput | Output system | Commit latency, throttling, error rates |

### 10.2. Throttling Based on Real Capacity

Executors can report slot counts and load levels. State stores can return backpressure/throttling when write queues saturate. Sources can reduce demand or pause partitions.

Avoid blindly raising task parallelism when the bottleneck sits at the state store; doing so creates more write contention across workers. The coordinator should combine multiple signals before deciding to scale, pause, or reschedule.

### 10.3. Buffers Do Not Replace Backpressure

If producers consistently outpace consumers, queues grow until RAM/disk exhausts. The coordinator can rebalance partitions, yet if total cluster capacity stays constant, reassignments cannot cure sustained overload. Reduce admission, expand consumer capacity, or enforce contracted rejection/dropping policies.

## 11. High Availability of the Coordinator

The coordinator is a critical control-plane component. With a single coordinator that crashes, executors may keep processing running work, yet scheduling, recovery, and scaling stall.

Common patterns:
- Active/standby with leader election.
- Replicated metadata store with a relatively stateless coordinator.
- Consensus-backed leadership/leases.
- Coordinators sharded by job or resource domain.

### 11.1. Leader Epochs and Split Brain

If an old coordinator leader loses connectivity while still alive, a new leader may be elected. If both issue assignments, workers or state stores receive conflicting commands.

Requirements:
- Monotonically increasing leader epochs.
- Compare-and-set/consensus on metadata writes.
- Assignments carry the leader epoch.
- Executors ignore commands from older leader epochs.
- State stores or lease services reject stale fencing tokens.

### 11.2. Coordinator Restarts

After restarting, the coordinator recovers:
- Job topology/version.
- Task states and attempts.
- Active assignments/leases.
- Checkpoint references.
- Retry policies and pending recovery actions.

It must reconcile metadata against actual commits in the state store. A recent heartbeat only signals liveness; checkpoint/commit records prove durable data progress.

## 12. Failure Matrix: Who Detects and Who Recovers?

| Incident | Who Detects First? | Primary Action |
| --- | --- | --- |
| Executor process dies | Coordinator via heartbeat/runtime | Revoke lease, retry from checkpoint |
| Executor loses coordinator yet retains state access | Executor and coordinator | Stop renewing lease; fencing stops stale commits |
| Coordinator dies | HA/leader election | New leader restores metadata and reconciles leases |
| State store unavailable | Executor/backend health | Retry with backoff, pause input, never ACK failed commits |
| State store returns version conflict | State store | Reject stale commit; coordinator reschedules/reconciles |
| Output sink timeout | Executor/sink | Retry idempotently or recover transaction |
| Network partition between workers | Runtime/coordinator | Clarify ownership, prevent dual writers |
| Corrupted checkpoint file | Restore service/state backend | Fall back to replica/backup or fail explicitly |
| Disk quota full | State backend | Throttle/reject, safe cleanup, alert |
| Old worker returns | State store on commit | Reject stale fencing epoch |

General rule: the component detecting a failure is not necessarily the component authorized to decide commit outcomes. The coordinator can trigger retries; the state store must still independently enforce write correctness.

## 13. Java 17 Example: Boundaries Between Coordinator, Executor, and State Store

The following example focuses on the contract among the three components:
- The coordinator issues assignments and tracks leases.
- The executor restores state, executes task logic, and submits commits.
- The state store checks the fencing epoch and expected version before persisting state alongside the input offset.

This is an illustrative single-JVM skeleton. It does not implement network protocols, consensus, sink transactions, or a production storage engine.

`TaskLogic` in this example should be a deterministic transformation from assignment and snapshot to `StateUpdate`. Never perform external side effects directly inside this function; output intents must flow through a transactional sink, outbox, or separate idempotent mechanism.

~~~java
import java.util.Map;
import java.util.Objects;

public final class DistributedTaskRunner {
    public record TaskAssignment(
        String taskId,
        String partitionId,
        int attempt,
        long leaseEpoch,
        long expectedStateVersion,
        long fromOffset
    ) {}

    public record StateSnapshot(
        long version,
        long nextOffset,
        Map<String, Long> counters
    ) {
        public StateSnapshot {
            counters = Map.copyOf(counters);
        }
    }

    public record StateUpdate(
        long nextOffset,
        Map<String, Long> counters
    ) {
        public StateUpdate {
            counters = Map.copyOf(counters);
        }
    }

    public record CommitResult(
        boolean accepted,
        StateSnapshot snapshot,
        String reason
    ) {}

    public interface Coordinator {
        boolean isLeaseCurrent(String taskId, long leaseEpoch);

        void reportStarted(String taskId, int attempt);

        void reportStateCommitted(
            String taskId,
            long stateVersion,
            long nextOffset
        );

        void requestReschedule(String taskId, String reason);

        void reportFailed(
            String taskId,
            int attempt,
            String errorType
        );
    }

    public interface StateStore {
        StateSnapshot load(String partitionId);

        // Backend must validate fencing token and expected version,
        // while guaranteeing nextOffset advances monotonically on commit.
        CommitResult commit(
            String partitionId,
            long leaseEpoch,
            long expectedVersion,
            StateUpdate update
        );
    }

    @FunctionalInterface
    public interface TaskLogic {
        StateUpdate process(
            TaskAssignment assignment,
            StateSnapshot restoredState
        ) throws Exception;
    }

    public static final class WorkerExecutor {
        private final Coordinator coordinator;
        private final StateStore stateStore;
        private final TaskLogic taskLogic;

        public WorkerExecutor(
                Coordinator coordinator,
                StateStore stateStore,
                TaskLogic taskLogic) {
            this.coordinator = Objects.requireNonNull(coordinator);
            this.stateStore = Objects.requireNonNull(stateStore);
            this.taskLogic = Objects.requireNonNull(taskLogic);
        }

        public void execute(TaskAssignment assignment) {
            if (!coordinator.isLeaseCurrent(
                    assignment.taskId(), assignment.leaseEpoch())) {
                return;
            }

            coordinator.reportStarted(
                assignment.taskId(), assignment.attempt()
            );

            try {
                StateSnapshot restored =
                    stateStore.load(assignment.partitionId());

                if (restored.version()
                        != assignment.expectedStateVersion()
                    || restored.nextOffset() != assignment.fromOffset()) {
                    coordinator.requestReschedule(
                        assignment.taskId(),
                        "Checkpoint version or input offset changed"
                    );
                    return;
                }

                StateUpdate update =
                    taskLogic.process(assignment, restored);

                if (update.nextOffset() < restored.nextOffset()) {
                    throw new IllegalStateException(
                        "Input offset must be monotonic"
                    );
                }

                // This is only a pre-check. Ownership can change immediately afterward.
                if (!coordinator.isLeaseCurrent(
                        assignment.taskId(), assignment.leaseEpoch())) {
                    return;
                }

                // Fencing token and version must be validated at the store.
                CommitResult result = stateStore.commit(
                    assignment.partitionId(),
                    assignment.leaseEpoch(),
                    restored.version(),
                    update
                );

                if (!result.accepted()) {
                    coordinator.requestReschedule(
                        assignment.taskId(), result.reason()
                    );
                    return;
                }

                coordinator.reportStateCommitted(
                    assignment.taskId(),
                    result.snapshot().version(),
                    result.snapshot().nextOffset()
                );
            } catch (Exception failure) {
                coordinator.reportFailed(
                    assignment.taskId(),
                    assignment.attempt(),
                    failure.getClass().getSimpleName()
                );
            }
        }
    }
}
~~~

### 13.1. Meaning of Fields in TaskAssignment

- `taskId`: logical task identifier.
- `partitionId`: state/input scope owned by the task.
- `attempt`: current execution attempt; retries increment the attempt.
- `leaseEpoch`: fencing token issued by the control plane.
- `expectedStateVersion`: state version the executor expects to restore.
- `fromOffset`: input position where processing must start after the checkpoint.

The assignment is a contract between coordinator and executor. If the checkpoint changed before the executor starts, the executor requests rescheduling/reconciliation rather than guessing a new starting position.

### 13.2. Why Check the Lease Twice?

The first check avoids starting an already-stale task. The pre-commit check saves wasted work if the lease was lost mid-processing.

However, both checks are subject to races: lease ownership can shift immediately after a pre-check. Therefore `StateStore.commit` must validate the fencing token at write time. That is the final line of defense.

### 13.3. Committing State and Offsets Together

In the example, the state store commits `StateUpdate` together with `nextOffset` in one atomic operation. When they cannot commit together, the backend requires a write-ahead log, transactions, or an equivalent replay/idempotency protocol.

The example does not yet commit an output sink. In real systems, outputs require checkpoint-aligned transactions, outboxes, or idempotent upserts. Only once the output protocol reaches a safe state should the coordinator mark the task/job complete.

### 13.4. What Happens When a Worker Dies?

- Dies before state commit: the next run loads the old checkpoint and replays inputs.
- Dies after state commit yet before notifying the coordinator: the coordinator checks state version/offset and reconciles rather than blindly rerunning from the old offset.
- Old worker returns after reassignment: the state store rejects commits carrying the stale fencing epoch.
- Commit hits a version conflict: the coordinator reschedules or reconciles against the newer checkpoint.

## 14. Architectural Decisions That Must Become Contracts

Boundaries only help when codified in APIs and protocols, not just diagrams.

| Contract | Question to Answer |
| --- | --- |
| Assignment | Which partition/key range does the task own? |
| Ownership | Who holds write authority for a partition at a given time? |
| Lease | When do leases expire and how are they renewed? |
| Fencing | How does the backend reject stale writers? |
| Checkpoint | Which state, offsets, timers, and watermarks are included? |
| Commit | Are state and input offsets persisted atomically? |
| Output | Sink transactions, outboxes, or idempotency keys? |
| Retry | Which checkpoint does a new attempt start from? |
| Cancellation | How do old tasks stop and release resources? |
| Schema | How is old state migrated or read compatibly? |
| Backpressure | How do executors/stores report capacity and throttle? |
| Recovery | Which source is used if checkpoints or replicas are lost? |

These contracts must be versioned. Changing state serialization or offset interpretation can render old checkpoints unreadable; rollouts need migration paths or compatibility windows.

## 15. Observing and Diagnosing Across Boundaries

Never lump every error into "task failed." Metrics and logs should reveal whether a fault lies in the control plane, execution plane, or state plane.

| Component | Useful Metrics/Logs |
| --- | --- |
| Coordinator | Scheduling latency, pending tasks, assignment churn, lease expiry, leader epoch |
| Executor | Active tasks, CPU/heap, GC pauses, input lag, queue depth, task duration |
| State store | Read/write latency, commit conflicts, checkpoint age, restore duration, bytes used |
| Network | RPC latency, reconnects, retries, partition errors |
| Output sink | Commit latency, duplicate/stale writes, transaction aborts, pending outbox |

Attach useful correlation IDs to structured logs/traces:
- `jobId`, `stageId`, `taskId`.
- `partitionId`, `attempt`.
- `leaseEpoch`, `graphVersion`.
- `checkpointId`, `stateVersion`.
- `inputOffset` or offset range.

Avoid turning high-cardinality IDs into metric labels. Use traces/logs to look up individual tasks and partitions.

### 15.1. Diagnostic Patterns

- Rising pending tasks while executors still have free slots: check scheduler constraints, locality, or unmet dependencies.
- Tasks constantly reassigned: inspect heartbeat timeouts, GC pauses, network jitter, and lease durations.
- Executors run fast while checkpoints lag: inspect state store write latency, compaction, or checkpoint sizes.
- State commits succeed while output lag climbs: inspect sink transactions/outbox publishers.
- Rising commit conflicts: inspect ownership churn, concurrent writers, or stale checkpoints.
- High coordinator CPU: check overly tiny tasks, overly frequent heartbeats, and metadata write amplification.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Coordinator processes every record | Control plane bottlenecks | Assign tasks/partitions; process data on executors |
| Using metadata store as application state store | Metadata swells and recovers poorly | Separate orchestration metadata from keyed state |
| Treating executor RAM as durable | State lost on worker death | Persist checkpoints/changelogs in state backend |
| Coordinator infers committed state from heartbeats | Falsely reports completion | Verify commit records/versions |
| Checking leases only on workers | Stale writers can still write | Enforce fencing at the state store |
| Decoupling offsets from state | Replays drop or double-count updates | Commit state and offsets under one protocol |
| Exactly-once only at the source | Output side effects still duplicate/drop | Transactions, outboxes, or idempotent sinks |
| Retrying the same stale assignment infinitely | Repeated conflicts and rising load | Mint new attempt/lease and reconcile checkpoints |
| Reassigning on brief heartbeat delays | Ownership churn | Timeout tuned for pauses/jitter plus fencing |
| Uncontrolled multi-writer state partitions | Lost updates | Single-writer ownership or atomic concurrency control |
| Pruning checkpoints too early | Loss of recovery points | Retain per recovery/backup contracts |
| Raising parallelism while state store bottlenecks | Contention worsens | Scale the real bottleneck and apply backpressure |

## 17. Self-Practice Exercises

**Exercise 1 — Classifying data.**

A system stores task status, lease owner, account balances, and committed input offsets. Determine which belong to orchestration metadata and which belong to the state plane.

*Hint:* Task status/lease owner belong to the control plane; balances and offsets/checkpoints belong to the state plane or checkpoint service.

**Exercise 2 — Returning stale worker.**

Worker A holds epoch 7. The coordinator grants Worker B epoch 8. Why must the state store reject A's writes even if A still believes its lease is valid?

*Hint:* A network partition or pause can prevent A from knowing ownership changed. Fencing tokens are validated at the write target to stop stale writers.

**Exercise 3 — Out-of-order commit.**

Inputs are processed through offset 50. If the offset commits before state, what happens if the worker crashes right afterward?

*Hint:* The next run can skip offset 50 while state still lacks that record's effects.

**Exercise 4 — State commits before output.**

State and offsets committed, yet the worker dies before publishing outputs. What mechanism ensures downstream never misses results?

*Hint:* Transactional sinks, outboxes, or idempotent publishing protocols tied to checkpoints.

**Exercise 5 — Lost coordinator connectivity.**

An executor can still read inputs yet cannot renew its lease. Should it continue writing state indefinitely?

*Hint:* No. Once the lease expires, it must stop committing; fencing tokens protect state when the coordinator assigns a new owner.

**Exercise 6 — Slow state store.**

Executors have spare CPU, yet commit latency spikes and state update queues grow. Should you add executors immediately?

*Hint:* Not before pinpointing the bottleneck. Adding workers can worsen write contention; apply throttling/backpressure or scale the state backend.

**Exercise 7 — Coordinator restart.**

The coordinator restarts and finds task metadata in `RUNNING`, while the executor no longer sends heartbeats. Which pieces of data must be reconciled before retrying?

*Hint:* Lease/epoch, checkpoint ID, state version, committed input offsets, and output commit status.

## Conclusion

**The coordinator** manages topologies, assignments, leases, task lifecycles, and recovery decisions. **The executor** runs tasks within granted ownership bounds, processes inputs, and coordinates state/output commits. **The state store** retains application state, checkpoints, and input positions under durability/consistency contracts. Orchestration metadata must stay separate from business state so each layer scales and recovers within its distinct responsibilities.

The most critical boundary lies at commit time: the coordinator can grant authority and schedule retries, yet the state store must validate versions/fencing tokens right at the write boundary; executors signal completion only after state and outputs satisfy the defined commit protocol. Combining leases, fencing, checkpoints, idempotency, and backpressure lets systems recover tasks without stale workers overwriting state or retries causing lost data and duplicate side effects.
