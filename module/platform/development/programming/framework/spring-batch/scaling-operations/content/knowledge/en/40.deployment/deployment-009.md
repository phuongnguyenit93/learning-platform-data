# Blue-Green Deployment for Batch Workers

> **Chapter:** Deployment  
> **Scope:** Spring Batch Scaling Operations — scaling large data processing via multi-threaded steps, parallel steps, partitioning, remote chunking, and distributed models; emphasizing thread safety, retry/restart capability, bottleneck measurement, and safe operations.

## Learning objectives

After this lesson, you will be able to:

1. Explain what **blue-green deployment** solves when deploying *batch workers*, and why switching workers is harder than switching HTTP servers.
2. Distinguish cutover strategies for single-process jobs, multi-threaded steps, remote chunking, and remote partitioning.
3. Design the workflow: **bring green up → stop blue from accepting new work → drain in-flight work → switch work routing → observe → retire blue**.
4. Identify conditions preserving `JobRepository`, `ExecutionContext`, transactions, message acknowledgments, retry/restart, and idempotency.
5. Establish data-driven go/no-go and rollback criteria rather than relying solely on pod `Ready` status.

## 1. What does blue-green mean for batch workers?

Blue-green means running **two deployments** of a component side by side:

- **Blue:** the version currently serving production workloads.
- **Green:** the newly deployed version, verified and ready to take over.

Once green qualifies, the system shifts new work to green. Blue stays alive temporarily to finish in-flight tasks or serve as a rollback target. The goal is minimizing disruption, clarifying version boundaries, and cutting recovery time if defects emerge.

For web servers, the unit boundary is usually an HTTP request. For batch, a unit of work can span seconds to hours and traverse **chunk transactions, checkpoints, partitions, messages, and job executions**. A healthy pod never guarantees old work finished, nor that every record was written exactly once.

Example: a job imports 20 million transactions split across 80 partitions. Blue is running 15 partitions, and one partition just committed business data without sending its completion notification yet. Deploying green and immediately deleting blue can cause that partition to rerun. Without an idempotent writer, duplicates appear even though green itself works fine.

**Core rule:** switching which version receives **new work** and handling **in-flight work** are two separate decisions.

### Components to distinguish

| Component | Responsibility | What must be preserved during deployment |
|---|---|---|
| **Job launcher / scheduler** | Launches `Job` with `JobParameters` | Avoid accidental duplicate launches or missed schedules |
| **Manager** (when distributed) | Assigns partitions or dispatches chunk requests | Routing, correlation, assignment state, and replies |
| **Worker** | Receives and executes a unit of work | In-flight work, acknowledgments, transactions, and retryability |
| **`JobRepository`** | Persists `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext` | Consistency, schema compatibility, and restartability |
| **Broker / queue** (if present) | Transfers requests and replies | Message durability, consumer ownership, redelivery, and required ordering |
| **Business data store** | Holds reader/processor/writer output | Unique constraints, idempotency, and integrity |

Never conflate deployment colors with Spring Batch statuses: blue/green are **application versions**; `STARTED`, `COMPLETED`, `FAILED`, and `STOPPED` are **execution statuses** in metadata.

## 2. Classify the workload before choosing a cutover strategy

The term "batch worker" spans very different processes. Safe rollout depends on **who holds state** and **who dispatches work**.

| Spring Batch model | Where execution runs | Preferred safe cutover boundary | Typical risk |
|---|---|---|---|
| Single-process job | Reader/processor/writer in one process | Between **two `JobExecution`s**; let blue finish, then run the next execution on green | Killing process mid-chunk; unsaved checkpoint |
| Multi-threaded step | Multiple threads in one process | After blue step/job finishes or stops cleanly | Non-thread-safe reader/writer; cross-thread transactions |
| Parallel steps | Concurrent steps in one job | After active steps reach valid terminal states | One branch finishes while another still runs |
| **Remote chunking** | Manager reads data and sends chunks to workers | Stop manager from sending new chunks to blue; drain all pending chunks and replies, then route to green | Message redelivery, lost replies, duplicate writes |
| **Remote partitioning** | Manager splits partitions; workers run each partition step | Pin worker version per **partition cohort / `JobExecution`**; finish old partitions before routing new ones | Re-running partitions; version-skewed metadata/correlation |

With remote chunking or remote partitioning, horizontal scalability does not automatically provide **version-aware routing rules**. You must design routing and draining at the manager, listener, or messaging layer.

### When to prefer cutting over between job runs

If jobs are short, follow a clear schedule, and do not require mid-run cutover, this is simplest: blue completes its active `JobExecution`, and the scheduler switches to green for **the next launch**. No mixed-version workers ever coexist within one job.

If jobs run for hours and SLAs force mid-batch deployments, add draining, job/partition affinity, retries, and handling of orphaned messages. Blue-green then becomes an **operational protocol**, not just swapping an `image tag`.

## 3. Invariants that must hold

A viable design must prove the following invariants.

**Invariant 1 — A work unit may be redelivered, yet must never corrupt data.** Brokers routinely redeliver when workers crash or fail to ACK. Correctness must rest on idempotent writers, unique constraints, upserts, or transactional deduplication tables—never on assuming "messages deliver only once."

**Invariant 2 — Checkpoints and business outputs must have an explicit relationship.** Spring Batch persists state to `JobRepository`, while outputs may live in another database or service. If they do not share a transaction, define what happens when one commits and the other fails. Use outbox/inbox patterns, unique business keys, and reconciliation procedures.

**Invariant 3 — Never accidentally run two independent dispatchers for the same logical job.** A `JobInstance` is identified by `jobName` plus *identifying* `JobParameters`. Never arbitrarily append `run.id` or tweak parameters just to bypass duplicate-job errors; doing so creates a new instance and reprocesses the entire dataset.

**Invariant 4 — Every request/reply must bind to the right execution.** Preserve `jobExecutionId`, `stepExecutionId`, partition name, correlation ID, and protocol version. In remote partitioning, workers must update the exact `StepExecution` dispatched by the manager.

**Invariant 5 — Green must understand data and messages left behind by blue.** Changes to schemas, serializers, `ExecutionContext` types, `Step` names, partition data structures, or queue names can break restarts. Both versions must stay compatible during overlap, or workloads must be strictly isolated by version.

**Invariant 6 — Confirm blue has finished all work before retiring it.** `Ready=false` or `replicas=0` alone is insufficient. Verify listeners stopped pulling new messages, in-flight counts hit 0, transactions settled, partition/reply states persisted, and zero unclassified messages remain.

### Transaction boundary with a broker

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker blue
    participant D as Business DB
    M->>Q: Send chunk/partition (correlationId)
    Q->>W: Deliver work
    W->>D: Write result in transaction
    D-->>W: Commit succeeds
    Note over W,Q: Worker may fail before ack/reply
    W--xQ: Ack or reply lost
    Q->>W: Redeliver per broker policy
    W->>D: Retry with same business key
    D-->>W: Safe upsert/dedup
```

The diagram shows that *committed results* do not imply *the broker received the ACK/reply*. Exactly-once cannot be inferred from Spring Batch or a blue-green rollout. Enforce idempotency at write targets and run real reconciliations.

## 4. Two common traffic-switching architectures

### Option A — Dedicated queues or routes per color

```mermaid
flowchart LR
    SCH[Scheduler / Job launcher] --> M[Batch manager]
    M --> R{Route for new work}
    R -->|Before cutover| QB[(work.blue)]
    R -->|After cutover| QG[(work.green)]
    QB --> WB[Blue workers\nDRAINING after cutover]
    QG --> WG[Green workers\nACTIVE after cutover]
    WB --> DB[(Business DB)]
    WG --> DB
    WB --> JR[(JobRepository)]
    WG --> JR
    WB -. reply/correlation .-> M
    WG -. reply/correlation .-> M
```

The manager routes only **new work items** onto the active route; blue stays alive to finish its legacy queue. Account for the **reply route** too: the running manager must accept replies from both versions while draining. Queue names in the diagram are examples, not built-in Spring Batch defaults.

Benefits include clean boundaries, easy queue-depth tracking, and straightforward rollback for unstarted items. Trade-offs include implementing routing rules, ownership policies, and monitoring two queues.

### Option B — Shared queue, toggling intake at the consumer

All workers listen to `work.requests`, yet blue must **stop polling/listening** and drain in-flight tasks before green starts consuming. Handover order must be orchestrated; running both versions simultaneously on one queue lets the broker distribute messages arbitrarily across both versions.

This option works only when protocols and data are **cross-version compatible** or consumer ownership is tightly controlled. Some brokers/listener containers offer `pause`/stop controls, though shutdown and prefetched message behavior vary by adapter. Test your actual broker's behavior.

**Kubernetes note:** changing a `Service` selector only shifts Service-routed traffic. It **does not stop a RabbitMQ/Kafka consumer** holding an outbound connection to the broker. For pull-based workers, stop listeners or switch subscriptions/queues via application or broker mechanisms.

## 5. Compatibility checks before creating green

Never let green touch production work before answering these questions:

| Check area | Question to prove | Typical safeguard |
|---|---|---|
| **`JobRepository`** | Can both blue and green read/write the current metadata schema? | Expand → run in parallel → contract migrations |
| **Job/step identity** | Did job names, step names, or identifying parameters change? | Keep identifiers fixed across restart lifecycles |
| **`ExecutionContext`** | Can green read blue-serialized checkpoints on restart? | Stable format, migration, or keep restarts on blue |
| **Message contract** | Did messages/replies change fields, serializers, or content types? | Version payloads, preserve backward compatibility, or isolate routes |
| **Business schema** | Will green writes break blue rollbacks or retries? | Dual-compatible DB schema; avoid dropping columns early |
| **Writer semantics** | On redelivery, will writers double-update records? | Business keys, unique constraints, upserts, dedup |
| **Infrastructure** | Enough CPU, memory, connection pools, and broker consumers for both colors? | Capacity planning across real worker/partition counts |
| **Security** | Does green have valid secrets, network policies, and DB/broker grants? | Startup, connectivity, and permission smoke tests |
| **Observability** | Can logs/metrics filter by `release`, `job`, and `step`? | `release=blue/green` labels and correlation IDs |

If green alters `ItemReader` or `ItemProcessor` in a way that changes business meaning, **never mix both versions inside the same `JobExecution`**. Let blue finish its execution and start green on an independent data cohort.

### Minimum contract for a work item

Illustrative payload for **remote partitioning**; actual fields depend on your message converter and integration wiring:

```json
{
  "protocolVersion": 2,
  "releaseRoute": "green",
  "jobExecutionId": 8204,
  "stepExecutionId": 10591,
  "partitionName": "partition-17",
  "correlationId": "job-8204-partition-17-attempt-1",
  "attempt": 1,
  "businessIdempotencyKey": "settlement:2026-11-26:segment-17"
}
```

Never use `releaseRoute` alone as a deduplication key: rerunning the same partition on another release is still **the same business unit**. Idempotency keys must bind to the data or logical operation permitted to execute once.

## 6. Safe blue-green runbook

### Phase 0 — Choose the cutover boundary

Define upfront where the system **stops assigning new work** to blue:

- By **`JobExecution`** (safest and easiest to reason about for scheduled jobs).
- By **partition cohort** with version affinity (when the manager controls routing).
- By **chunk dispatch boundary**, only when the manager and both worker pools share the protocol and track replies cleanly.

Define concrete completion criteria: dispatched, ACKed, replied, committed, and in-flight counts must all reconcile—never look only at queue depth.

### Phase 1 — Preflight and deploy green idle (no production intake)

1. Snapshot release IDs, running jobs, active `JobExecution`/`StepExecution`s, queue depths, consumer counts, and baseline throughput.
2. Confirm schema/database/message compatibility, retry/skip settings, resource limits, thread pools, `gridSize`, JDBC pools, and broker prefetch.
3. Deploy green on an isolated queue/route or with listeners **disabled**. For non-HTTP workers, health probes confirm process health—not permission to consume messages.
4. Smoke-test on a small **production-isolated workload**: one synthetic execution, correlated messages, write/rollback/retry paths, and business output verification.
5. Confirm green does not auto-run `Job` on startup when acting solely as a remote worker. If Spring Boot auto-launches jobs, explicitly set `spring.batch.job.enabled=false` on workers so only the scheduler/manager owns launches.

### Phase 2 — Quiesce blue

"Quiesce" means halting new intake **without abruptly killing in-flight work**.

With dedicated routes, the manager flips `activeRoute=blue` to `green` **at the chosen boundary**, keeping blue consumers draining the blue queue until empty. With a shared queue, pause blue intake via a pre-tested listener stop/pause hook; never share one queue across versions with incompatible payloads.

For single-process or multi-threaded jobs, disable new schedules on blue and let the active `JobExecution` finish. If forced to halt mid-run, use Spring Batch's controlled stop/restart only when readers/writers/checkpoints support exact restarts. Never treat `SIGTERM` as a data rollback operation.

### Phase 3 — Drain in-flight work

Wait for blue's already-accepted work to settle:

- Zero chunks/partitions left in `STARTED` without valid explanation.
- All data-write transactions committed or rolled back; matching ACKs/replies processed.
- Unacked messages, pending replies, and dead-letter items classified.
- `JobRepository` reflects accurate `StepExecution`/`JobExecution` statuses.

In **remote partitioning**, inspect every partition's status, including failed ones awaiting retry. In **remote chunking**, check both requests and replies, as workers can commit before the manager receives replies.

If the drain deadline expires, **never assume "timeout = success."** Record unfinished executions/messages and decide whether to extend blue's drain, fail the deployment, or trigger tested retry/reconciliation procedures.

### Phase 4 — Activate green safely

Switch manager/scheduler or queue routing to green and let green accept a new cohort. Ramp up from a few workers to target replicas if work distribution allows; verify throughput, error rates, and data consistency before scaling load.

In remote partitioning, **manager and workers must agree** on step names, partition payloads, repository, and reply channels. Never swap only the worker container image assuming an older manager stays compatible.

### Phase 5 — Verify data and retire blue

Observe at least one representative workload cycle. Reconcile input counts, output counts, skip/retry counts, business outcomes, completed/failed partitions, and broker backlogs. Only then scale blue to 0 or decommission it once no execution needs that version for restarts.

Retain release → `JobExecution` → partition/chunk route history for incident triage. If a long rollback window is needed, keep blue's image/config and backward-compatible schemas intact.

## 7. Illustrative Kubernetes deployment config

The example uses **two Deployments and two logical queues** for remote workers. `BATCH_WORK_QUEUE` is **an application-defined env var mapped to a listener**; Spring Batch does not provide this property natively.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: settlement-worker-blue
spec:
  replicas: 3
  selector:
    matchLabels: {app: settlement-worker, release: blue}
  template:
    metadata:
      labels: {app: settlement-worker, release: blue}
    spec:
      terminationGracePeriodSeconds: 300
      containers:
        - name: worker
          image: registry.example/settlement-worker:1.4.2
          env:
            - name: SPRING_BATCH_JOB_ENABLED
              value: "false"
            - name: BATCH_WORK_QUEUE
              value: settlement.work.blue
            - name: RELEASE_ID
              value: blue
          resources:
            requests: {cpu: "500m", memory: "768Mi"}
            limits: {memory: "1536Mi"}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: settlement-worker-green
spec:
  replicas: 3
  selector:
    matchLabels: {app: settlement-worker, release: green}
  template:
    metadata:
      labels: {app: settlement-worker, release: green}
    spec:
      terminationGracePeriodSeconds: 300
      containers:
        - name: worker
          image: registry.example/settlement-worker:1.5.0
          env:
            - name: SPRING_BATCH_JOB_ENABLED
              value: "false"
            - name: BATCH_WORK_QUEUE
              value: settlement.work.green
            - name: RELEASE_ID
              value: green
          resources:
            requests: {cpu: "500m", memory: "768Mi"}
            limits: {memory: "1536Mi"}
```

Here green can boot and pass connectivity checks without consuming production work **as long as the manager dispatches only to `settlement.work.blue`**. At cutover, the manager stops sending new items to blue and routes new ones to green, leaving blue up to drain. To make this work, implement matching consumer bindings and consistent route switching.

**Never copy numbers blindly** (`replicas=3`, `terminationGracePeriodSeconds=300`, CPU/memory) into production without measuring. Partitions taking over 300 seconds can cause Kubernetes to force-kill containers, forcing retries/restarts to recover unfinished work.

### Example routing logic in the manager

This is **pseudocode**, not a built-in Spring Batch API:

```java
void dispatch(WorkItem item) {
    // Lock route when assigning the work item.
    // For JobExecutions requiring version affinity, look up the execution's pinned route.
    String route = executionRouteStore.routeOf(item.jobExecutionId());
    String destination = switch (route) {
        case "blue" -> "settlement.work.blue";
        case "green" -> "settlement.work.green";
        default -> throw new IllegalStateException("Unknown route: " + route);
    };
    brokerPublisher.send(destination, item);
}
```

`executionRouteStore` must be durable with explicit transition rules. If a single `JobExecution` is allowed to switch routes across chunks, prove both workers agree on business logic, checkpoints, and replies. Otherwise, **pinning the route per `JobExecution`** is far easier to control.

### Graceful shutdown requires application coordination

On shutdown signal, listeners must halt new message intake, finish and acknowledge in-flight messages per broker policy, and then exit. If a message cannot finish within the grace period, it may be redelivered; writers must tolerate redelivery.

`preStop`, readiness probes, `terminationGracePeriodSeconds`, and Spring context shutdown keep operations orderly, yet **do not replace** draining and reconciliation. For Kafka, understand consumer groups, rebalances, and offset commits; for RabbitMQ, understand manual ACKs, prefetch, and requeuing. Never assume both brokers share identical semantics.

## 8. Retry, restart, and rollback in Spring Batch

### Worker retries differ from whole-Job restarts

- **Retry:** re-attempting a failed operation per policy, such as a transient network error in a chunk/partition. Never retry unrecoverable data errors infinitely.
- **Restart:** resuming a failed/stopped `JobInstance` from a valid checkpoint under a new `JobExecution`. Jobs/steps must be restartable with intact metadata.
- **Redelivery:** broker resending an unACKed message; this is not automatically a Spring Batch restart and can occur after a business transaction committed.
- **Deployment rollback:** halting new intake on green and switching routing back to blue. This **does not undo** rows green already wrote, nor restore in-memory state from terminated pods.

Spring Batch operations like `JobOperator.stop(...)` and `JobOperator.restart(...)` must match real state and job settings; stop requests can be asynchronous, so issuing stop does not prove the job is already `STOPPED`.

### Four scenarios to design upfront

| Scenario | Risk | Mitigation |
|---|---|---|
| Blue dies **before** business transaction commits | Work item unfinished | Transaction rollback, redelivery, or checkpoint restart |
| Blue commits DB yet dies **before** ACK/reply | Double write | Idempotent writer and message reconciliation |
| Green writes under new schema, then rolls back to blue | Blue cannot read/write new schema | Expand/contract migrations; two-way compatibility testing |
| Green job fails partway through | Mix of completed and failed partitions | Inspect `StepExecution`s; restart only eligible parts without changing job parameters |

Some rollbacks require **rolling forward** or hotfixing green if green mutated data into shapes blue cannot parse. Thus "one-click rollback" holds true only when compatibility across code, database, and metadata is proven.

### Idempotent writer example

Suppose partitions process transactions carrying unique `transaction_id` values. One PostgreSQL write pattern:

```sql
CREATE TABLE settlement_result (
    transaction_id VARCHAR(64) PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
);

INSERT INTO settlement_result (transaction_id, amount, processed_at)
VALUES (:transaction_id, :amount, CURRENT_TIMESTAMP)
ON CONFLICT (transaction_id)
DO UPDATE SET amount = EXCLUDED.amount;
```

Where business rules allow updating the same transaction ID, redeliveries create no extra rows. However, `DO UPDATE` **does not prevent** repeating emails, API calls, or money transfers; external side effects need separate idempotency keys, outboxes, or receiver-side deduplication. Also verify whether overwriting `amount` is valid; if not, enforce immutability checks or raise conflict errors.

## 9. Measuring and making data-driven go/no-go decisions

Blue-green needs a **pre-cutover baseline** and **post-cutover comparison** on comparable workloads. Job duration varies with record count, partition skew, I/O, contention, and DB resources; comparing "yesterday's job vs. today's job" naively can mislead.

| Indicator | Data source | Signal to watch |
|---|---|---|
| `JobExecution` / `StepExecution` by status | Spring Batch metadata | Unexpected `STARTED` executions lingering post-drain; rising `FAILED` |
| Read/write/filter/skip/retry counts | Batch metrics/metadata | Record discrepancies; rising retries/skips vs. baseline |
| In-flight requests, pending replies | Manager/worker instrumentation | Blue failing to reach 0; unmatched reply correlation |
| Queue lag, unacked, DLQ | Broker metrics | Backlog climbing even with green consumers active |
| Throughput (records/s) and p95 chunk/partition latency | App metrics/tracing | Green lagging or partition skew |
| CPU, heap, GC, thread pool, JDBC pool | Runtime/Kubernetes/DB | Saturation, rising wait times, connections hitting cap |
| Duplicate keys, reconciliation mismatches | Business DB/reconciliation | Duplicate/missing outputs or wrong monetary/record totals |
| Execution release/version | Logs/metrics tagged with release | Inability to distinguish blue vs. green runs |

**Illustrative** thresholds (replace with your measured SLOs): zero increase in `FAILED` and DLQ counts, output totals match input totals, blue in-flight drops to 0, green throughput reaches at least 90% of baseline on the same dataset class, and p95 partition latency stays under 1.5× baseline within the observation window.

### Basic reconciliation formulas

Depending on business rules, verify:

```text
Eligible input items
  = successfully written items
  + validly filtered items
  + approved skipped items

Source monetary total per period
  = output monetary total by same key/period
```

Formulas hold only when fan-out/fan-in ratios, filtering rules, and one-to-many relations are explicitly modeled. For remote partitioning, also check **full partition coverage** with zero unintended overlaps or gaps.

## 10. Real-world example: cutting over settlement workers

A nightly settlement pipeline processes ~12 million transactions via remote partitioning across 64 partitions. Blue `v1.4` is processing day D; green `v1.5` adds validation rules and new metrics.

### Architectural decisions

1. **Keep all 64 partitions of day D's execution on blue.** Already-started partitions may require restarts under identical semantics and `ExecutionContext`.
2. **Deploy green alongside** for smoke tests on isolated data only; green receives zero day-D partitions.
3. The manager switches the default version for **day D+1's `JobExecution`** after confirming blue finished—or only if independent data pipelines and business rules allow parallel runs.
4. Tag executions with `release` for traceability. If day D fails and must restart, keep routing to blue or use a tested migration path.
5. Once day D+1 outputs on green reconcile (counts, totals, skips/retries, latency), retain or retire blue per restart/rollback needs.

This example favors **`JobExecution`-level affinity**, which is safer than splitting 32 partitions to blue and 32 to green inside one execution. Mix two versions within one execution only when truly needed and protocol plus data semantics are proven compatible.

### Handling errors during cutover

Suppose green suddenly throws `DuplicateKeyException` on 5 partitions. Do not wipe metadata, invent a new `run.id`, or rerun all 12 million rows. First halt dispatching new partitions to green, inspect uniqueness/retries and the 5 `StepExecution` states, then restart the same `JobInstance` or fix and resume per design. If rolling back the app, verify blue can read any schemas and checkpoints left by green.

## 11. Common deployment mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Changing Kubernetes Service selector assuming consumers switched | Pull-based consumers connect directly to the broker, bypassing HTTP Services | Coordinate listeners, queues, and routing |
| Scaling blue to 0 right when green becomes Ready | Blue may still hold active transactions and in-flight messages | Quiesce, drain, verify, then scale down |
| Running two schedulers on the same cron | Risks duplicate launches or resource contention even if metadata blocks some cases | Assign one schedule owner with leader/fencing controls |
| Renaming steps/partitions in green without testing restarts | Legacy metadata no longer matches new execution definitions | Keep identities stable or build migrations |
| Passing new job parameters to rerun failed runs | Creates a new `JobInstance`, risking duplicate processing | Restart the same instance via Batch mechanisms |
| Treating queue depth = 0 as work finished | Messages may sit unacked, processing, or awaiting replies | Monitor in-flight tasks, pending replies, and statuses |
| Ignoring DB schemas after deploying green | Breaks blue compatibility on rollback | Use expand/contract migrations and test backward compatibility |
| Scaling replicas without measuring DB/broker | Exhausts connections, spikes lock contention and retries | Tune from throughput, pools, and partition skew |
| Checking only technical/system success | Data may still have missing or duplicate records | Run business reconciliation, unique keys, and discrepancy reports |

## 12. Execution checklist

Before granting green production data, verify:

- [ ] Workload type, cutover boundary, and scheduler/manager ownership are defined.
- [ ] Baseline measured: throughput, latency, retries/skips, in-flight counts, queue depth, and resource usage.
- [ ] Green stays compatible with `JobRepository`, `ExecutionContext`, message contracts, and business DB during overlap.
- [ ] Blue can stop **accepting new work** while finishing **in-flight work**.
- [ ] Idempotency, redelivery handling, and reconciliation are in place.
- [ ] Version affinity prevents mixing logic across two releases inside one `JobExecution` when unsafe.
- [ ] Tested job/partition restarts and worker crashes between DB commit and broker ACK.
- [ ] Logs/metrics include `release`, `jobExecutionId`, `stepExecutionId`, and correlation IDs.
- [ ] Drain deadlines, go/no-go thresholds, and drain-timeout procedures are defined.
- [ ] Tested rollback against the new schema, including after green has processed partial data.
- [ ] Blue is retired only after in-flight items, replies, and execution statuses reconcile.

## 13. Self-check questions

**Q1.** Green is `Ready` and blue's queue depth is 0. Can blue be deleted immediately?

**Hint:** Not enough proof. Unacked/prefetched messages, active chunks, in-flight replies, or unfinished `StepExecution`s may remain. Cross-check broker, workers, manager, and `JobRepository`.

**Q2.** Can two versions consume from the same queue concurrently?

**Hint:** Technically yes, but safely only when protocols, serializers, business semantics, and checkpoints are cross-compatible; otherwise isolate routes and enforce ownership.

**Q3.** After committing to the business DB, a worker loses its broker connection before ACKing. What must green do upon receiving the redelivered message?

**Hint:** Use the same business idempotency key to detect/handle safely, send the appropriate ACK/reply, and reconcile transactions and metadata—never equate "unACKed" with "uncommitted."

**Q4.** Does rolling back to blue revert rows already written by green?

**Hint:** No. Deployment rollback only switches which version executes subsequent work. Reverting committed data is a separate business and transactional problem.

## Summary

Blue-green for Spring Batch workers is reliable only when **new dispatches, in-flight work, checkpoints, retries/redeliveries, and data compatibility** are all controlled. For stateful jobs, the easiest verifiable default is keeping workers pinned per `JobExecution`, switching the next execution to green, and retiring blue only after reconciling both Batch state and business outputs. When mid-execution cutover is unavoidable, engineer explicit routing, draining, idempotency, and rollback paths tailored to remote chunking or remote partitioning.
