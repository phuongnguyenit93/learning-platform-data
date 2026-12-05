# Rolling Deployment Without Losing Jobs in Spring Batch

## 1. Problem and goals

**Rolling deployment** brings a new application version online in batches of instances while gradually draining out the old version. For stateless APIs, managing readiness, replica counts, and request timeouts is usually enough. With **Spring Batch**, a single execution can run for hours, write millions of records, hold multiple active chunks, or fan out work across remote workers. Shutting down a pod mid-flight without a strategy can duplicate parts of the dataset, drop an accepted job request, or leave metadata claiming a job is still running after its process died.

In the **SPRING_BATCH_SCALING_OPERATIONS** module (scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing), safe deployment must account for **job lifecycles, transactions, checkpoints, restarts, thread safety, and infrastructure resources**. A successful rolling deployment is not just all new pods reaching `Ready`; you must prove every accepted run reaches a final outcome or has an explicit recovery path.

Consider a nightly system reconciling 15 million transactions. The job runs `read -> transform -> write`, commits every 1,000 records, and splits into 16 partitions. When deploying a new release, 10 partitions have finished, 5 are running, and 1 is waiting for a worker. Before shutting down old workers, you must answer:

- Is the reconciliation request durably persisted so it can continue?
- Will already-committed chunks be re-written if the job/partition restarts?
- Who proves the old worker has stopped before a new worker claims the same partition?
- Can the new version read the old version's `ExecutionContext` and intermediate data?
- If an immediate restart isn't possible, how does the system detect and handle stuck executions?

**Success criteria**: no accepted *execution request* is lost; job status is observable and reconcilable; output data has no gaps and no unintended duplicate side effects outside business policy; and every interrupted run has a verified recovery path. Spring Batch does not automatically guarantee *exactly-once* across systems outside the database, so idempotency must be designed at write boundaries.

## 2. Distinguishing three state layers

| Layer | Components | Guaranteed | **Not** guaranteed |
| --- | --- | --- | --- |
| Kubernetes orchestration | `Deployment`, `Pod`, `Job`, `CronJob`, readiness, termination | Creates/deletes pods per spec and tracks container status | Does not know whether chunks committed or jobs can restart safely |
| Spring Batch orchestration | `JobRepository`, `JobExecution`, `StepExecution`, `ExecutionContext` | Persists metadata, status, and checkpoints when backed by durable storage | Does not automatically relaunch every execution when a pod is killed |
| Business & integration | Request ledger, queues, transactions, idempotency keys, target data | By design can prevent lost requests and duplicate writes | No guarantees if relying solely on pod status or in-memory ACKs |

For example, Kubernetes reporting a pod `Terminated` does not mean `JobExecution` transitioned to `STOPPED`. After an abrupt process crash, Spring Batch records may stay `STARTED` or `STOPPING`. Conversely, a `Ready` pod does not guarantee it stopped pulling new work while draining.

In Spring Batch:

- **`JobInstance`** is identified by job name and the set of **identifying `JobParameters`**. Submitting the same identity requests re-processing/restarting *the same logical run*, depending on status and restartability.
- **`JobExecution`** is one execution attempt of a `JobInstance`. One instance may have multiple executions across restarts.
- **`StepExecution`** records step progress and status; **`ExecutionContext`** holds checkpoints such as read positions or partition keys if the reader/writer supports and enables state persistence.
- **`COMPLETED`** normally cannot re-run with the same identifying parameters; **`FAILED`/`STOPPED`** can restart when job and steps permit. **`ABANDONED`** should not be treated as awaiting automatic rerun.

Therefore, "zero lost jobs" must be verified end-to-end across **request → `JobInstance` → `JobExecution` → output**, not merely at the Deployment level.

## 3. Choosing a deployment model by job lifetime

| Model | Best suited for | Safe rolling deployment strategy |
| --- | --- | --- |
| **One Kubernetes `Job` per Spring Batch run** | Long-running, resource-heavy jobs with clear start/end boundaries | Launcher/controller rolls out the new version for **new runs**; pods of already-running Kubernetes Jobs retain their launch image until completion. Store `requestId`, image version/digest, and execution metadata. |
| **Queue-consuming worker `Deployment`** | Remote chunking, remote partitioning, continuous task workers | Old workers **stop taking new work**, drain in-flight tasks, and only then terminate. Un-ACKed tasks are safely re-dispatched with ownership locks and idempotency. |
| **App serving APIs and running jobs inline** | Short jobs, small instance counts | Needs dedicated batch admission/draining, ample termination grace periods, and crash recovery. For long jobs, decouple launcher/API and execution from API replica lifecycles. |

For multi-hour jobs, the easiest model to control is **separating the control plane from the execution plane**: a service/controller accepts and durably persists requests; each job runs inside an independent Kubernetes Job; rolling the service version never terminates existing Kubernetes Jobs.

```mermaid
flowchart LR
    A["Scheduler / API"] --> B["Request ledger<br/>unique requestId"]
    B --> C["Launcher / Reconciler"]
    C --> D["Kubernetes Job<br/>pinned image version"]
    D --> E["Spring Batch JobRepository<br/>durable DB"]
    D --> F["Data sources / sinks"]
    C --> E
    C --> G["Monitoring & recovery<br/>FAILED / STOPPED / stale"]
    G --> B
```

With this architecture, rolling updates only replace **launcher/reconciler** replicas; already-created Kubernetes Jobs keep running. Keep the job pods, `JobRepository` access, secrets, configs, and schema versions they rely on intact. Never let cleanup hooks in the new version delete active job pods.

## 4. Preserving job identity and launch requests

Requests arriving from APIs, schedulers, or message consumers need a **stable `requestId`**. Persist the request in a durable database/queue before acknowledging acceptance. A request ledger might track `ACCEPTED`, `CLAIMED`, `RUNNING`, `RETRY_REQUIRED`, `COMPLETED`, `FAILED_PERMANENTLY`; state transitions require concurrency control and auditing.

Never generate a new `run.id` each time the launcher retries the same request: doing so creates a new `JobInstance` and can reprocess the entire dataset. Example `JobParameters` construction for a request:

```java
JobParameters parameters = new JobParametersBuilder()
    .addString("requestId", requestId, true)      // identifying, kept constant across retries
    .addString("sourceUri", sourceUri, false)      // non-identifying
    .toJobParameters();

JobExecution execution = jobLauncher.run(reconciliationJob, parameters);
```

This snippet illustrates launching; `JobLauncher`, `JobRepository`, and job bean wiring belong in the real app. `sourceUri` and source data must be frozen per request or verified immutable across retries; marking a parameter non-identifying **does not** make source data immutable automatically.

`JobLauncher.run(...)` is not a complete business deduplication mechanism. Depending on state, reusing identifying parameters can throw instance-already-complete, execution-already-running, or launch a restart execution. Callers must handle those cases by inspecting `JobExplorer`/`JobRepository`, preventing competing launchers, and reconciling the request ledger. Never blindly convert every exception into a retry with a brand-new ID.

Minimum rules:

1. Enforce a **unique constraint** on `requestId` in the intake store; duplicate message consumption maps back to one logical run.
2. Persist `jobName`, identifying parameters, image version/digest, intake timestamp, execution ID, and final status for traceability.
3. Never ACK a message solely because it was read into RAM. ACK only after a well-defined durable handoff point; the reconciler must be able to recover if the launcher crashes immediately after creating a Kubernetes Job.
4. Use a **shared persistent `JobRepository`** (backed-up, protected database) across all processes coordinating a job; never use an in-memory repository when restarts are required.
5. For jobs writing outside Spring Batch's transaction, use unique business keys, UPSERTs, deduplication keys, or outboxes so retries cause no duplicate side effects.

Business example: each output transaction carries key `(reconciliation_date, transaction_id)`. The writer performs an UPSERT on this key or enforces duplicate detection rules. If a worker dies **after the target system accepted the write but before the checkpoint persisted**, the same item can reappear on restart. Tracking `readCount` or `writeCount` in Batch metadata does not solve this by itself.

## 5. Draining cleanly before replacing replicas

For workers in a Kubernetes `Deployment`, the desired lifecycle is:

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant O as Old Worker
    participant Q as Queue / Manager
    participant R as JobRepository
    participant N as New Worker
    K->>N: Create new version pod
    N-->>K: Ready once truly able to accept work
    K->>O: Begin termination (preStop, grace period)
    O->>O: Mark draining, readiness = false
    O->>Q: Stop polling / claiming new partitions
    O->>R: Finish current chunk and checkpoint
    O->>Q: ACK or release unfinished task for retry
    O-->>K: Zero in-flight tasks left
    K->>O: SIGTERM / terminate pod
```

These steps must be **implemented in application code**; Kubernetes does not natively understand active `JobExecution`s. A readiness endpoint only controls whether the pod sits in service/traffic routing, whereas queue-consuming workers can keep pulling tasks even after readiness turns false.

A clean drain sequence executes in order:

1. **Close intake**: set an application `draining` flag; reject new launch requests, stop listeners/pollers/partition dispatchers from accepting new work, and flip readiness to `false`.
2. **Settle in-flight work**: prefer finishing the active chunk, committing, and updating checkpoints. For multi-hour jobs that cannot finish within grace limits, trigger a controlled stop and rely on recovery afterward.
3. **Hold ownership until safe**: tasks with leases/claims must renew while genuinely running, then ACK post-commit or release/requeue per protocol. Never allow an old worker and new worker to write the same partition concurrently due to overly short lease timeouts.
4. **Exit application**: terminate the process only once no in-flight work remains or safe recovery state is persisted. Once termination grace expires, kubelet can still force-kill; crash recovery is always mandatory.

Partial manifest example for a **worker with built-in drain support**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reconciliation-worker
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: reconciliation-worker
  template:
    metadata:
      labels:
        app: reconciliation-worker
    spec:
      terminationGracePeriodSeconds: 900
      containers:
        - name: worker
          image: registry.example.com/reconciliation-worker:1.8.0
          readinessProbe:
            httpGet:
              path: /internal/ready
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/app/drain-and-wait"]
```

`/internal/ready` and `/app/drain-and-wait` must be **implemented by your application**, not built-in Spring Batch endpoints/scripts. The script must instruct the app to halt new intake, wait until in-flight tasks reach a safe boundary, and exit; it is baked into the image. `preStop` executes **within** the `terminationGracePeriodSeconds` budget, so leave room for `SIGTERM` handling and resource cleanup. Choosing 900 seconds here does not fit every job; base it on actual chunk/task durations and operational targets.

`maxUnavailable: 0` keeps ready replica count intact during rollouts, but **does not guarantee** chunks or whole batch jobs won't be interrupted. Spring Boot's `server.shutdown=graceful` mainly manages the web server lifecycle; it does not replace batch intake pausing and checkpointing. Never treat a fixed `sleep` command as proof that a job drained.

## 6. For long jobs: pin versions per Kubernetes Job

Instead of letting a `Deployment` cycle pods mid-way through multi-hour computations, the launcher can spawn a dedicated Kubernetes `Job` per logical run:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reconcile-20261126-r42
  labels:
    app: reconciliation
    request-id: r42
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      terminationGracePeriodSeconds: 600
      containers:
        - name: runner
          image: registry.example.com/reconciliation-runner:1.8.0
          env:
            - name: BATCH_REQUEST_ID
              value: "r42"
            - name: BATCH_DATE
              value: "2026-11-26"
```

The runner app reads environment variables, builds stable identifying `JobParameters`, and executes the right Spring Batch job. `backoffLimit: 0` is an **illustrative choice when retries are managed by a reconciler**; without a reconciler, this leaves failed Kubernetes Jobs terminated with no automatic recovery. Kubernetes pod retries can be used once stale-execution handling, concurrency exclusion, and idempotency are proven; never equate Kubernetes retries with Spring Batch restarts.

When rolling out launcher version 1.9.0, the running job `reconcile-20261126-r42` on image 1.8.0 **is untouched by the launcher's rolling update**. The new launcher only spawns image 1.9.0 for new requests. In production, store and prefer **image digests** to pin exact binaries, since version tags can be overwritten in registries.

Never confuse the two `Job` types: a **Kubernetes Job** manages pods completing a compute task; a **Spring Batch Job** manages business logic, steps, executions, and checkpoints. A Kubernetes Job marked `Failed` still must be reconciled against the Spring Batch `JobRepository`, and vice versa.

With Kubernetes `CronJob`, `concurrencyPolicy: Forbid` only prevents overlaps within **that same CronJob**. If a prior run hasn't finished, the next scheduled run may be skipped; it is neither a durable queue for missed ticks nor a lock against external launchers. Critical schedules should record each expected run in the request ledger so the reconciler detects and backfills missed schedules.

## 7. Stopping, restarting, and handling stuck executions

Spring Batch distinguishes a **controlled stop** from killing a process:

| Scenario | Typical progression | Appropriate response |
| --- | --- | --- |
| Operator requests stop via `JobOperator.stop(executionId)` | Stop signal recorded; execution may move `STOPPING` then `STOPPED` as job/step checks and hits a stop point | Wait/observe terminal state; restart **same `JobInstance`** if compatible |
| Pod receives `SIGKILL`, node dies, or process crashes | No lifecycle cleanup; metadata may remain `STARTED`/`STOPPING` | Confirm no live process/partition owner remains, reconcile outputs, resolve stale execution, then restart |
| Job ends `FAILED` after transaction rollback | Uncommitted chunk can usually retry from last checkpoint, depending on reader/writer | Verify restartability and idempotency before triggering retry |
| Job ends `COMPLETED` but caller lost response | Caller may resubmit the same `requestId` | Return saved outcome; never invent a new `run.id` to rerun |
| Execution is `UNKNOWN` or status mismatches actual data | Metadata insufficient to determine safety | Quarantine for investigation and reconciliation; never overlap a new execution on top |

`JobOperator.stop(...)` is a **stop request**, not instant interruption of blocking I/O. Checking the stop flag depends on step implementation, and blocking calls or non-cooperative task executors can delay stopping. `JobOperator.restart(executionId)` only works when restart preconditions hold; never invoke it blindly on an execution still marked `STARTED`. For jobs running on another pod, ensure control signals actually reach the running execution; mutating metadata alone does not kill remote processes.

A recovery reconciler should follow this logical order:

```text
for each accepted request not yet terminal:
    read request ledger, Kubernetes Job/Pod state and Spring Batch executions
    if an owner is alive:
        observe; do not launch an overlapping execution
    else if execution is COMPLETED:
        verify/publish outcome; mark request completed
    else if execution is FAILED or STOPPED and restart is safe:
        acquire a durable recovery claim; restart same JobInstance
    else if metadata looks STARTED/STOPPING but no owner is alive:
        quarantine; verify lease expiry, process death and committed output
        perform audited, version-appropriate stale-execution recovery
        restart only after the previous owner is conclusively fenced out
    else:
        alert an operator for manual reconciliation
```

**Never directly update `BATCH_JOB_EXECUTION` from `STARTED` to `FAILED` as a universal "trick."** Wrong metadata edits can cause the same logical run to execute concurrently or misalign checkpoints with committed data. Stale-execution recovery must follow your Spring Batch version, supported APIs/ops tooling, verified worker status, and an audit trail.

A `JobInstance` restarts cleanly only when steps are built restartable: accurate reader state persistence, stable inputs, idempotent writers, clear transaction boundaries; never rely solely on in-memory caches as checkpoints.

## 8. Compatibility while two versions run side by side

During a rolling deployment window, old and new versions may simultaneously read/write `JobRepository`, source data, queues, and outputs. Therefore maintain:

- **Expand → migrate → contract schemas**: add backward-compatible structures first, deploy code able to read both formats, migrate data carefully, and drop legacy fields/columns only after zero dependent executions remain.
- **Stable `ExecutionContext`**: keep keys, data types, and serialization formats readable by any running or restartable execution. Renaming checkpoint keys or breaking serialized DTOs while old jobs remain breaks restarts.
- **Versioned messages**: remote workers must parse messages from old managers, or separate queues/routers by protocol version. Never deploy a manager that only emits new messages while old tasks remain queued.
- **Controlled step and partition configs**: changing `gridSize`, key-splitting logic, paging SQL, or partition mappings mid-run can overlap or skip records. Keep partition/restart strategies compatible for older `JobInstance`s.
- **Retain old images long enough**: if restarting under the new binary isn't proven compatible, restart with the old image/digest or drain old jobs before switching.
- **Rollback compatibility**: the older binary must still read schemas and queued messages left after rollout; never roll back application code while expecting destructive DB rollbacks to be safe.

In particular, **`JobRepository` schema migrations** must stay compatible with active Spring Batch processes. Never run breaking DDL or incompatible framework metadata upgrades while older jobs are running.

## 9. Scaling-specific considerations

### Multi-threaded steps and parallel steps

Shared `ItemReader`/`ItemWriter` beans may not be thread-safe. While draining, halt new task submissions and wait for active tasks to finish or checkpoint cleanly. Never assume stopping executor intake means all transactions have committed. Audit isolation levels, transaction scopes, and callbacks writing outside transactions.

### Local/remote partitioning

Manager and workers must agree on **partition identity**, `StepExecution` state, and ownership. A partition dying mid-run can be retried; writers must handle checkpoint replays. Never reassign a partition after one missed heartbeat: the old worker may still be writing. Enforce leases/fencing tokens or durable locks; reassign only once the prior owner is conclusively fenced out.

### Remote chunking

For broker-sent chunk requests, define exact message ACK timing, result persistence, and duplicate/late-reply protocols. Durable queues preserve messages across consumer deaths without automatically creating target exactly-once semantics. When cycling workers, ensure the manager never marks a chunk complete merely because sending the request succeeded; require explicit processing confirmation and metadata reconciliation per protocol. Older serializer/routing versions may be required until legacy queues drain.

### Shared resources and load caps

`maxSurge: 1` temporarily raises total worker count. When old and new workers run together, aggregate connection pools, thread pools, and active partitions can overwhelm the DB or broker. Calculate **peak rollout connections** and bound concurrency at the manager/queue level rather than looking only at desired replicas.

## 10. Real-world rollout scenario

Suppose 4 reconciliation jobs are running, each with 16 partitions and a 2-hour runtime. To roll out version 1.9.0, follow this sequence:

1. **Pre-rollout**: snapshot active `requestId`s, `JobInstance`s, running executions, partition owners, image versions, and checkpoints; verify `JobRepository`, DB pool, and queue headroom. Confirm 1.8.0 and 1.9.0 schemas/messages coexist safely.
2. **Introduce the new version for new runs**: roll the launcher/reconciler via rolling update while keeping existing 1.8.0 Kubernetes Jobs intact. If workers run in a Deployment, drain old replicas in waves.
3. **Monitor the overlap window**: never reassign partitions with live owners; track in-flight tasks, `STARTED`/`STOPPING` executions, queue lag, writer errors, and timeouts. Throttle new launches if needed to protect the DB pool.
4. **Post-rollout**: reconcile every request to a terminal outcome or owned retry state; verify all 16 partitions, business record counts, and uniqueness keys. The reconciler picks up any non-terminal requests lacking live processes for controlled recovery.
5. **Clean up once safe**: retire old images/protocols/schemas only after no jobs need restarting on them and legacy queues are empty.

If 1 partition is still running under 1.8.0 and an operator tries to purge all old job pods to "tidy up the rollout," the runbook must **stop them**: that pod belongs to an active execution, not the launcher Deployment's lifecycle.

## 11. Verification via fault injection and acceptance criteria

Test every rolling deployment strategy in staging under production-like volume and latency. High-value tests:

| Experiment | Action | Must verify |
| --- | --- | --- |
| Drain at chunk boundary | Roll out while writer commits | No new tasks after drain starts; chunk finishes or rolls back; restart adds zero duplicates |
| Sudden pod death | Kill a running pod without letting `preStop` finish | Request persists; stale execution detected; never two simultaneous owners |
| Partition owner disconnects | Sever worker from manager/broker mid-write | Lease/fencing blocks overlap; partition recovers with zero missing items |
| Lost ACK / late reply | Delay messages or replies across rollout | No premature ACK losing chunks; duplicate messages/replies do not double outputs |
| Duplicate launch | Send same `requestId` repeatedly to two launcher replicas | Exactly one logical `JobInstance` and one authorized execution owner |
| Mid-job version change | Start old job, then roll out code/schema/serializer updates | Existing executions complete or restart under compatible versions |
| Resource contention | Roll out with old + new workers consuming simultaneously | DB connections, heap, threads, queue lag, and timeouts remain within bounds |

Automated **invariants** checked against business data and metadata:

- Every `requestId` ACKed as `ACCEPTED` maps to a durable record that ultimately reaches a terminal state or triggers an alert/retry plan.
- No two active owners concurrently process a partition that forbids parallel execution.
- Unique output item count matches business expectations with zero gaps or unapproved duplicate side effects.
- Zero `STARTED`/`STOPPING` executions linger past threshold without a matching pod/worker **and** without alerting/reconciliation.
- Once rollout completes, zero requests remain trapped purely in launcher memory.

Track useful metrics: accepted-but-unlaunched requests, executions by `BatchStatus`, `STOPPING` duration, stale execution counts, restart attempts, queue lag, in-flight partitions, chunk retries/rollbacks, duplicate-key rejections, processing rate, and DB connections. Set thresholds from real baselines instead of one fixed timeout for every job.

## 12. Common design pitfalls

| Practice | Why it is dangerous | Fix |
| --- | --- | --- |
| Setting only `maxUnavailable: 0` | Preserves Ready pod count while Kubernetes still terminates old job pods | Add draining, checkpoints, and crash recovery, or isolate each run as a Kubernetes Job |
| Enabling only web-server graceful shutdown | Does not pause consumers, partition executors, or batch tasks | Close batch intake and wait on in-flight work separately |
| Incrementing `run.id` on request retry | Creates a new `JobInstance`, risking full data reprocessing | Pass stable identifying parameters per logical request |
| ACKing queue messages immediately on receipt | Worker crash after ACK leaves no trace of the work | ACK only after durable handoff/commit per protocol, backed by a reconciler |
| Manually flipping `STARTED` to `FAILED` and rerunning | Old process may still be live or checkpoints may lag behind writes | Fence old owner, reconcile outputs, and perform audited recovery |
| Deploying abrupt `ExecutionContext` breaking changes | Existing executions fail to restart on new code | Version and preserve backward compatibility, or pin binaries |
| Testing rollouts only on an empty queue | Misses core risks around chunks, partitions, and retries | Inject faults in staging under real active data load |

## 13. Pre-rollout checklist for rolling deployments

- [ ] Every job request has a stable `requestId`, durable persistence, and deduplication.
- [ ] `JobRepository` sits on durable, backed-up storage with full execution visibility.
- [ ] Readers/writers, partitioning, and external side effects have been tested for restartability and idempotency.
- [ ] Clear model chosen: per-run pinned job pods or worker Deployment with admission/draining.
- [ ] `terminationGracePeriodSeconds` sized from real chunk/task timings, plus a plan for `SIGKILL`/node crashes.
- [ ] Mechanism prevents two executions/owners from concurrently running the same logical work during recovery.
- [ ] Schemas, `ExecutionContext`, serializers, message protocols, and image rollbacks are cross-version compatible.
- [ ] Tested duplicate launches, pod kills, lost ACKs, worker timeouts, and rolling updates under load.
- [ ] Dashboards/alerts cover unfinished requests, stale executions, duplicates, queue lag, and DB load.
- [ ] Runbook specifies which person or controller verifies, stops, restarts, and reconciles data after incidents.

**Practical takeaway:** safe rolling deployments for Spring Batch are about preserving *requests*, *work ownership*, and *checkpoint recoverability*. Kubernetes manages pod lifecycles; Spring Batch manages executions; data completeness and uniqueness must be enforced by business constraints. When those three layers align, new releases can roll out while long jobs run without dropping logical runs or causing uncontrolled side effects.
