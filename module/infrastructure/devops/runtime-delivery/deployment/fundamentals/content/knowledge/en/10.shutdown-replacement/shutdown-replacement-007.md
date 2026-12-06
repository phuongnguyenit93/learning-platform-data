# Releasing Resources and Saving Required State

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment may create, replace, or stop numerous components such as containers, processes, workers, connections, volumes, network addresses, and cloud resources. When an old version is replaced, the system must release resources no longer in use while preserving required state so the new version can continue work accurately.

Stopping a process does not mean its state has been saved. Data still in memory, in-flight requests, unacknowledged messages, queue read positions, temporary files, and held leases can vanish when an instance is terminated. Without clearly identifying which data must be retained and persisting it before releasing resources, instance replacement can cause lost work, duplicate processing, or lingering locked resources.

This lesson explains how to classify state, save checkpoints, stop workloads in a controlled manner, and release resources in the right order. The guidance applies to request-serving services, queue workers, batch jobs, and stateful storage workloads.

After this lesson, learners can:

- Distinguish ephemeral resources from state that must survive across replacements.
- Identify which data must be committed, checkpointed, flushed, or persisted to durable storage before stopping.
- Design graceful shutdown workflows for applications and workers.
- Release connections, locks, leases, volumes, and network resources in a safe order.
- Coordinate stopping old instances with readiness, traffic draining, and launching replacement instances.
- Avoid data loss, duplicate processing, split-brain, and orphaned resources during replacement.

## 1. Stopping, replacing, and releasing resources are three related actions

**Shutdown** is the process of instructing a process or workload to stop operating. **Replacement** is the process of bringing another instance or version into service to take the place of the current instance. **Resource release** is the act of returning or deleting resources held by the old workload.

These three activities must be coordinated, though they do not necessarily happen at the same instant. A system may create a new instance first, wait for it to become Ready, shift traffic, and only then stop the old instance. For batch workers, the system may stop assigning new jobs, wait for current jobs to finish, save checkpoints, and only then release compute.

| Activity | Goal | Completion condition |
|---|---|---|
| Shutdown | Stop accepting work and finish current operations | Process stops cleanly or is confirmed terminated |
| State preservation | Preserve data and progress needed to continue | State is committed or durably saved and readable |
| Replacement | Bring a new version or instance into service | New instance passes health checks and receives appropriate work |
| Resource release | Return resources no longer needed | Connections, leases, temp volumes, IPs, and related resources are freed or handed off |

Focusing solely on shutdown may stop the process while losing state. Focusing solely on replacement may start the new version while the old instance still holds locks or processes the same work. Focusing solely on deleting resources can leave uncommitted data or unrevoked access rights.

## 2. Classifying resources and state before stopping

Before designing shutdown, inventory the resources used by the workload and determine whether they must persist across replacement.

| Category | Examples | Handling during replacement |
|---|---|---|
| Ephemeral in-memory state | Local cache, temporary objects, unflushed buffers | Can be discarded if rebuildable; if holding work progress, must be saved first |
| Durable business state | Orders, payments, accounts, transactions | Commit to authoritative storage and verify outcome |
| Processing progress | Queue offsets, cursors, batch checkpoints, sequence numbers | Persist consistent checkpoints before releasing processing ownership |
| Connection resources | Database pools, HTTP clients, sockets, message broker sessions | Stop creating new connections; complete or close existing ones |
| Temporary ownership | Distributed locks, leases, leader tokens | Release or let lease expire safely; prevent old owner from continuing writes |
| Compute resources | Processes, containers, VMs, worker threads | Stop after completing state preservation steps |
| Temporary storage | Ephemeral volumes, scratch directories, temporary objects | Delete after confirming no data needs retention |
| Network resources | IPs, routes, load balancer targets, DNS records | Remove or reassign to new instances in traffic order |
| Shared resources | Databases, shared volumes, queues, cache clusters | Do not delete with a single instance; only release the old workload's connections or permissions |

A key principle is **never equate process lifetime with data lifetime**. Containers may be replaced multiple times a day, whereas business data must last for years. Data that must survive should live in databases, object storage, durable queues, or state stores with proper backup policies rather than solely in a container's ephemeral filesystem.

## 3. Identifying which state must be saved

Not all in-memory data needs checkpointing. Determine which state can be regenerated, which must be preserved, and which must finish processing before stopping.

Data can be grouped into four categories:

- **Committed data:** already written to durable storage and confirmed successful. Shutdown only needs to ensure no incomplete transactions remain.
- **In-flight data:** requests or jobs started but not yet finished. Must complete, roll back transactions, or return work to the queue.
- **Resumable progress:** cursors, offsets, checkpoints, or workflow state. Must be saved in a durable location so a new instance resumes from a safe point.
- **Rebuildable data:** caches, derived indexes, or temporary files. Can be deleted if the source of truth remains intact and rebuild cost is accounted for.

| Question | Shutdown implication |
|---|---|
| Has the data committed yet? | If not, commit or roll back the transaction before exiting |
| Can the work be rerun? | If yes, ensure idempotency or safe retry mechanisms |
| Where does current progress live? | If only in memory, checkpoint before termination |
| Can the data be regenerated? | If yes, verify the source of truth and regeneration cost |
| Does the new instance understand the old state format? | Versioning and compatibility are needed during replacement |
| Is another owner using this state? | Locks, leases, or fencing are needed to prevent concurrent writes |

A checkpoint is only useful when the new instance knows how to read and resume from it. Therefore, checkpoints must include job identifiers, progress positions, schema or format versions, creation timestamps, and integrity verification details.

## 4. Saving durable state and checkpoints

A checkpoint is a state record sufficient to resume work from a defined point. It is particularly valuable for long batch jobs, stream processors, queue workers, and tasks that can outlast an instance's lifetime.

A good checkpoint should:

- Be written to durable storage, not just memory or an ephemeral filesystem.
- Contain job, partition, or task identifiers to prevent misattributing progress.
- Include sequence numbers, offsets, or versions to establish order.
- Be written atomically or include mechanisms to detect incomplete writes.
- Be committed after corresponding outputs are safely persisted.
- Use a format compatible with the replacement workload version.
- Be verifiable when a new instance takes over the work.

For example, a worker reads messages by offset. It processes message 120, writes results to the database, and then updates the checkpoint. If the checkpoint is written before results commit, the new instance might start at message 121 even though 120 was never saved, causing lost work. If results commit before the checkpoint updates, message 120 may be reprocessed. The latter case can usually be handled safely using idempotency keys or combined transactions where supported by the platform.

~~~text
Safe:
1. Receive message 120.
2. Process and write result with an idempotency key.
3. Commit transaction or confirm result durability.
4. Update checkpoint/offset.
5. ACK message per broker semantics.

Risky:
1. Receive message 120.
2. Update offset to 120.
3. Process terminates before writing result.
4. New instance starts at 121.
5. Work for message 120 is skipped.
~~~

The exact ordering between commit, checkpoint, and ACK depends on the broker, database, and processing model. When possible, use transactions or transactional outbox/inbox patterns to bind result persistence with message marking. Otherwise, design for safe reprocessing and reconciliation.

## 5. Transactions, ACKs, and idempotency

When a workload is stopped mid-processing, the system must know whether the work completed or must be retried. This requires clearly defining transaction boundaries and message acknowledgement semantics.

**ACK after durable results:** the broker receives completion confirmation only after results are committed. If the process dies before ACK, the message may be redelivered; handlers must tolerate safe reprocessing.

**NACK or requeue:** if work is unfinished and cannot complete within shutdown time, the worker can return the message to the queue or let visibility timeout expire, depending on broker mechanisms.

**Idempotency:** executing the same work multiple times produces only one valid business outcome. Techniques include idempotency keys, unique constraints, deduplication records, or controlled upserts.

Do not ACK before results are durably saved. Nor should you assume the broker guarantees end-to-end exactly-once semantics across messages, databases, and external APIs. Semantics depend on the transaction scope supported by the platform.

For tasks calling a payment provider, a worker might send a request and terminate before receiving the response. On restart, the worker must not blindly submit a new transaction without checking the previous call's status. Idempotency keys or transaction status lookup APIs prevent duplicate charges.

## 6. Graceful shutdown procedure

Graceful shutdown for a workload is a sequence that stops accepting new work, completes or saves current progress, closes active resources, and exits within the allowed time.

A general sequence:

1. **Receive stop signal:** runtime or platform sends a termination request, usually via signal or lifecycle hook.
2. **Enter draining state:** mark the instance as no longer accepting new work; transition readiness to false.
3. **Stop admission:** close listeners or stop pulling new jobs; update subscription or consumer state.
4. **Wait for in-flight work:** let current requests/jobs finish within the granted deadline.
5. **Checkpoint or finish transactions:** save progress and resumable state; roll back uncommitted work if needed.
6. **Release ownership:** ACK/requeue messages at the right time, release leases or locks, and prevent the old instance from continuing writes.
7. **Flush and close dependencies:** flush buffers, logs, and traces; close database pools, HTTP clients, and broker sessions.
8. **Release temporary resources:** remove temp files, unmount temp volumes, or release independently managed compute/network resources.
9. **Exit process:** finish before the deadline; if overdue, the platform may force termination.

~~~mermaid
flowchart TD
    A["Receive shutdown request"] --> B["Readiness=false and enter draining"]
    B --> C["Stop accepting new requests/jobs"]
    C --> D["Wait for in-flight work"]
    D --> E{"Can complete before deadline?"}
    E -->|Yes| F["Commit results and checkpoint"]
    E -->|No| G["Save safe checkpoint or requeue"]
    F --> H["ACK/release lease/lock"]
    G --> H
    H --> I["Flush logs, traces, and buffers"]
    I --> J["Close connections and dependencies"]
    J --> K["Release temporary resources"]
    K --> L["Exit process"]
~~~

Not every workload needs all steps. A stateless API may not need checkpoints; a queue worker needs ACK/requeue handling; a stream processor needs offset and operator state checkpoints; a database needs dedicated shutdown handling to preserve transactions and storage consistency.

## 7. Shutdown time budgeting

Platforms usually grant a limited window for controlled shutdown. If the process fails to exit before the deadline, it may be forcefully terminated. Thus, total step duration must fit inside the shutdown budget.

A budget can be allocated as follows:

| Phase | Example duration | Goal |
|---|---|---|
| Stop accepting new work and update readiness | 2 seconds | Restrict new admission |
| Wait for in-flight requests or jobs | 20 seconds | Allow work to complete within limits |
| Commit and checkpoint | 8 seconds | Save durable state |
| Close dependencies and flush telemetry | 5 seconds | Avoid connection leaks and lost logs |
| Margin | 5 seconds | Absorb variance and scheduler delays |

Numbers are illustrative only. Measure actual durations under high load rather than relying solely on averages. For jobs longer than the shutdown budget, break jobs into smaller units, support checkpointing, or use safe requeuing.

Distinguish traffic drain time from process cleanup time. Removing an endpoint from a load balancer may take propagation time; active connections may still be running. The shutdown budget must account for this delay as well as in-flight work execution.

If forced termination occurs, the system needs crash recovery mechanisms: transaction rollbacks, lease expiry, message visibility timeouts, latest checkpoints, and idempotent retries. Graceful shutdown lowers risk, but does not replace crash recovery.

## 8. Releasing connections, locks, and leases

An instance may hold multiple resources allocated by external systems. Merely closing a process does not always free them immediately or in a business-safe manner.

### 8.1. Connections and sessions

After stopping new work, the workload must complete or cancel requests using connections, then close pools and sessions. Closing connections too early cuts off transactions; closing too late delays replacement or exhausts database connection limits.

For HTTP clients, stop issuing new requests, wait for running requests or cancel by timeout, and then close the connection pool. For WebSockets or long streams, send protocol close signals and instruct clients to reconnect if needed.

### 8.2. Distributed locks

Locks grant an instance exclusive access to a resource. Before stopping, the instance must exit critical sections and release locks. If the process dies before releasing, locks need TTLs or leases to expire automatically.

Do not rely on lock TTL alone if an old instance might keep executing after losing ownership. Fencing tokens or generation numbers allow target systems to reject writes from old owners after a new owner acquires authority.

### 8.3. Leases and leader ownership

For leader election or lease-based workers, an instance must stop taking work when its lease expires or is revoked. It must verify ownership before critical writes. A new instance should take over only after proof the lease transferred or a new fencing token was issued.

A safe procedure prevents two instances from both believing they are leader. Simply waiting for the old process to exit without verifying lease state can cause split-brain if a network partition disconnects the old instance from the control plane while leaving storage reachable.

## 9. Resource release ordering by dependency

Resources have dependency relationships. For instance, workers need the database to commit checkpoints; services need network routes to drain; containers need volumes to flush data. Deleting dependencies too early prevents shutdown from finishing.

A general ordering:

1. Stop admission and transition workload to draining.
2. Complete or checkpoint in-flight work.
3. Commit data and save required state.
4. Release locks, leases, consumer ownership, and subscriptions.
5. Flush logs, traces, metric buffers, and files to retain.
6. Close connections to databases, brokers, caches, and external APIs.
7. Stop worker threads, child processes, and internal schedulers.
8. Unmount or delete temporary storage after verifying data.
9. Remove network attachments, routes, or load balancer targets per platform lifecycle.
10. Release compute and record termination state.

Exact ordering depends on workload type. For example, routes may be removed before stopping the process to block new traffic; persistent volumes may detach after filesystem flush and workload unmount; IPs may be preserved to attach to new instances instead of deleted.

Do not delete shared resources simply because one instance exits. Databases, shared queues, shared volumes, or network gateways may still serve other instances. Cleanup must follow resource ownership and inventory.

## 10. Saving state by workload type

Different workloads require different state preservation strategies.

| Workload | State of concern | Handling before stopping |
|---|---|---|
| Stateless HTTP API | In-flight requests, transactions, sessions if any | Stop admission, drain requests, commit transactions, offload sessions to shared store |
| Queue consumer | In-flight messages, ACK state, offsets | Stop polling, complete or requeue, ACK after commit, save offsets per semantics |
| Batch job | Cursors, partitions, progress, output files | Write atomic checkpoints, flush outputs, mark tasks complete |
| Stream processor | Offsets, window state, watermarks, state stores | Create consistent checkpoints across input offsets and operator state |
| Stateful service | Database state, local volumes, replication position | Flush, snapshot/checkpoint per storage system, verify replication and fencing |
| Scheduled worker | Run schedules, owned tasks, leases | Stop claiming new tasks, release leases or transfer ownership safely |
| Cache node | Cache data and membership | Can warm up again if rebuildable; retain data if cache acts as a designed state store |

Some systems keep state on persistent volumes. During replacement, ensure volumes detach from old instances before attaching to new ones if the storage does not safely support multi-attach. Even with multi-writer storage, applications still require synchronization and fencing.

## 11. Coordinating shutdown with replacement rollouts

Replacement is more than stopping old instances and starting new ones. The system must decide when to create new instances, shift traffic, hand off state, and release resources.

| Strategy | Replacement approach | What must be preserved |
|---|---|---|
| Rolling replacement | Create new instances in groups, then stop old ones | Sufficient capacity during overlap, schema compatibility, no duplicate processing |
| Blue-green | Launch new environment, shift traffic, then release old environment | Shared state, sessions, routes, and failback capability |
| Canary | Route a fraction of traffic or tasks to the new version | Version-isolated state/metrics and write controls |
| Recreate | Stop old version, then create new version | Acceptable downtime and state persisted prior to stopping |
| Worker handoff | New worker claims partitions/tasks after old worker checkpoints and releases leases | Offsets, lease generations, idempotency, and write authority |

In rolling replacement, capacity must allow new instances to start while old instances serve or drain. If resources are insufficient, the platform may need to stop old instances first; factor that into availability and shutdown budgets.

For queue workers, avoid letting new workers claim the same partitions before old ownership is released or new fencing tokens take effect. If two workers execute the same task, idempotency limits impact but does not replace ownership controls.

## 12. Kubernetes example: stopping a Pod with state persistence

In Kubernetes, when a Pod terminates, kubelet executes the container termination sequence. Lifecycle hooks such as `preStop` can instruct the application to enter draining; afterward, the container receives the termination signal per runtime configuration. The Pod gets a termination grace period to exit before being force-terminated.

Condensed manifest example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: worker
          image: registry.example/report-worker:2.1.0
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          env:
            - name: CHECKPOINT_STORE
              value: "postgres"
~~~

The application can handle `/internal/drain` by stopping new task claims, waiting for current tasks within limits, committing outputs and checkpoints, and closing connections. Upon receiving the termination signal, the handler finishes remaining cleanup and exits.

Key points to remember:

- Readiness and endpoint removal are coordinated across multiple components; propagation is not always instantaneous.
- `preStop` hooks consume time out of the termination grace period.
- The application must handle signals properly; if the main process fails to receive or forward signals to child processes, cleanup may not run.
- If a worker cannot finish a task before the deadline, checkpoint or let the task retry per queue semantics.
- Persistent volumes should not be deleted alongside Pods if data must survive replacement.
- Verify the actual behavior of storage classes, controllers, and runtimes in your cluster.

The example only illustrates lifecycle coordination. The drain endpoint, checkpointing logic, and queue handling must be implemented in the application.

## 13. Example: replacing a report-processing worker

A system has three workers reading tasks from a queue to generate daily reports. Each task processes multiple data segments and can take several minutes.

When deploying version 2.1.0:

1. The orchestrator creates a new worker and verifies configuration, storage connectivity, and queue connectivity.
2. The old worker enters draining and stops claiming new tasks.
3. The old worker finishes the current segment if enough time remains; otherwise, it writes a checkpoint containing task ID, partition, and committed cursor.
4. Output results are written to object storage using a versioned or idempotency key.
5. The worker updates the checkpoint after output is durable, then ACKs the task or releases the lease per queue semantics.
6. The new worker claims unfinished tasks or resumes from verified checkpoints.
7. The system checks that no tasks were skipped, outputs duplicated, or partitions held by two workers simultaneously.
8. Once confirmed the old worker no longer holds leases, connections, or temp files, the platform releases the old compute.

If the old worker dies before checkpointing, the queue can redeliver the task. Handlers must be idempotent so reprocessing does not produce duplicate reports or overwrite completed results. If checkpoints are written before outputs, tasks may be skipped; hence outputs and checkpoints need strict commit ordering.

## 14. Handling incomplete shutdowns

Graceful shutdown can fail due to overly long tasks, disconnected dependencies, slow storage, unreleased locks, or the process getting killed before cleanup finishes.

Prepare recovery mechanisms:

- **Deadlines:** every wait step is bounded so shutdown never hangs indefinitely.
- **Latest checkpoint:** workloads can resume from saved points after forced termination.
- **Lease expiry:** temporary locks/ownership have TTLs so they are not held forever.
- **Fencing tokens:** prevent old instances from writing after new instances take over.
- **Idempotency:** enable safe retries for repeatable work.
- **Reconciliation:** controllers reconcile actual resources against desired state and finish cleanup.
- **Orphan detection:** find connections, volumes, IPs, routes, or resources lacking valid owners.
- **Audit:** record the last successful step and why cleanup failed.

If shutdown times out, do not assume all resources were freed. Inspect actual state and perform additional cleanup by ownership. For data with uncertain commit status, reconcile before replaying or marking tasks complete.

## 15. Observing state saving and resource release

Metrics indicating whether shutdown finished safely:

| Signal | What to observe | Potential alert indicator |
|---|---|---|
| Shutdown duration | Time from signal to process exit | Shutdown exceeding grace period |
| In-flight work | Requests or tasks still running | Admission not stopped or tasks too long |
| Checkpoint age | Timestamp of latest checkpoint | Risk of losing substantial progress on crash |
| Queue unacked/in-flight | Unacknowledged or active messages | Slow requeue or workers not releasing tasks |
| Lease/lock age | Duration ownership remains held | Stuck locks or old owners failing to release |
| Open connections | Connections still open at process exit | Pools or sessions not closing properly |
| Forced termination count | Kills occurring after deadline | Grace period too short or broken cleanup |
| Orphaned resources | Resources no longer attached to workloads | Missing cleanup steps or controller failure |
| Replacement readiness | Time for new instance to become Ready | Slow state restoration or startup |

Logs should include workload ID, deployment ID, task ID, checkpoint version, and shutdown phase for traceability. Do not log sensitive payloads or secrets in checkpoint logs.

A dashboard can display counts of active, draining, and terminated instances; completed, requeued, or checkpointed tasks; held leases; and unreleased resources. This separates shutdown failures from replacement or dependency failures.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Only sending SIGTERM and assuming state is saved | In-memory data and uncommitted progress may be lost | Implement explicit shutdown handlers and checkpoints |
| ACKing messages before saving results | Work can vanish if the process dies | Commit outputs before ACK |
| Saving checkpoints before durable outputs | New instance skips incomplete work | Synchronize commit order or use transactions |
| Using ephemeral filesystems for persistent data | Data disappears when containers or VMs are deleted | Use durable storage |
| Not releasing leases/locks | New instances cannot take over or two instances write concurrently | Lease TTLs, explicit release, and fencing tokens |
| Deleting volumes before flush/unmount | Data loss or corruption | Stop application, flush, unmount, then detach/delete |
| Stopping old instances before new instances are Ready | Capacity drop or service disruption | Coordinate readiness, surge, and replacement |
| Closing DB connections while transactions run | Failed transactions or ambiguous state | Wait for commit/rollback before closing pools |
| Unbounded shutdown time | Hung workloads and delayed replacements | Enforce deadlines and checkpoint/requeue |
| Not checking for orphaned resources | Increased cost and access risks | Inventory tracking and reconciliation |
| Letting new workers claim tasks too early | Duplicate processing or split-brain | Hand off leases and fence before claiming |
| Assuming all workloads are stateless | Lost state or difficult recovery | Classify state per workload type |

## 17. Checklist before replacing workloads

### State and data

- [ ] Ephemeral state, durable state, and checkpointable progress are classified.
- [ ] Business results commit before ACKing or marking tasks complete.
- [ ] Checkpoints include version, sequence, and job identifiers.
- [ ] New instances can read current checkpoint formats.
- [ ] Idempotency or deduplication exists for retryable work.
- [ ] Backups or snapshots are available when changes affect durable data.

### Shutdown and handoff

- [ ] Workloads handle shutdown signals or lifecycle hooks.
- [ ] Readiness flips to false and new admission stops.
- [ ] In-flight requests/jobs have completion, cancellation, or requeue policies.
- [ ] Leases, locks, leader ownership, and consumer subscriptions are handled.
- [ ] Shutdown budget suffices for draining, checkpointing, and closing dependencies.
- [ ] Safe behavior exists if the process is forcefully terminated.

### Resource release

- [ ] Transactions and buffers are flushed or rolled back.
- [ ] Connection pools, broker sessions, and clients are closed.
- [ ] Temporary files and volumes follow retention rules.
- [ ] Network routes, load balancer targets, and IPs transition or detach cleanly.
- [ ] Shared resources are not accidentally deleted.
- [ ] Inventory is reconciled to detect orphaned resources.

### Replacement and verification

- [ ] New instances pass readiness before old capacity is released when required by strategy.
- [ ] Ownership or fencing tokens transfer safely.
- [ ] No tasks are dropped or double-processed unexpectedly.
- [ ] Checkpoints are readable and progress resumes accurately.
- [ ] Shutdown duration, forced terminations, and orphan metrics stay within thresholds.
- [ ] Cleanup and replacement outcomes are recorded in the deployment record.

## 18. Conclusion

Safe resource release requires workloads to stop accepting new work, complete or checkpoint running work, commit data, release ownership, and close dependencies before temporary compute or storage is reclaimed. State that must survive replacement needs durable storage, versioned formats, clear commit ordering, and retry handling.

When shutdown is coordinated with readiness, traffic draining, queue semantics, leases, checkpoints, and replacement strategies, new instances can resume work without losing data or causing duplicate processing. Verifying that resources are freed and state is preserved makes deployment workflows significantly more reliable.
