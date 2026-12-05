# Testing Upgrading Manager Before Workers in Spring Batch

## 1. The Problem and Required Outcomes

In a large-data **Spring Batch** system, the manager and workers can be independently deployed processes. The manager accepts requests, creates and coordinates work; workers execute partitions/chunks and return results. During upgrades, you sometimes must deploy a **new manager version first**, while old workers are still running multi-hour jobs. This creates a **version skew** window: processes on different versions must coordinate accurately.

This lesson belongs to the **Version Compatibility** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, where you learn to scale Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing while safeguarding thread safety, retry/restart, bottleneck measurement, and resource-aware operations. Upgrading the manager before workers is only acceptable when **communication contracts and metadata remain compatible** throughout the coexistence window.

Example: an ingestion job for 30 million transactions runs on 1 manager and 12 workers. The manager is on release `1.8`, and workers are also `1.8`. You are about to upgrade the manager to `1.9` while `1.8` workers still hold unfinished partitions. After rollout, can manager `1.9`:

- Receive replies sent by worker `1.8`, including late or redelivered replies?
- Look up the exact `StepExecution`, `ExecutionContext`, and partition ownership created by the old release?
- Continue coordinating running `1.8` partitions without spawning duplicate partitions?
- Send new tasks that worker `1.8` understands?
- Roll back to manager `1.8` if a defect appears while preserving progress and data?

**Definition of success:** the new manager still serves all old logical jobs; zero lost/duplicated chunks, partitions, or outputs; jobs remain restartable; final state reconciles against business data; and compatibility violations are detected and blocked before dispatching messages old workers cannot understand. Seeing pods `Ready` or messages accepted by the broker is **not enough** to prove safety.

## 2. Distinguish Which Model's Manager/Worker Is Involved

The word “manager” in Spring Batch can refer to different mechanisms:

| Architecture | What Does Manager Do? | What Do Workers Do? | Fragile Points When Manager Upgrades First |
| --- | --- | --- | --- |
| **Remote partitioning** | Creates partitions, `StepExecution`s, and sends execution requests to workers | Receives partition identity, loads context, runs worker step, reports result | Changing step names, partitions, request DTOs, serializers, or `ExecutionContext`; owner/reply mismatches |
| **Remote chunking** | Reads/splits items into chunks, sends requests, processes replies | Processes/writes chunks, returns results | Changing chunk payloads, reader/writer schemas, correlation IDs, ACK/reply protocols; replays can duplicate side effects |
| **Local partitioning + multi-threaded step** | Splits and dispatches work within one JVM | Threads inside the same process | No skew from independent manager/worker deploys; still risks checkpoint/schema changes when jobs restart on a new version |
| **Custom manager/worker over REST or queues** | Orchestrates via application-defined protocol | Executes independent tasks | Actual contract owned by application; Spring Batch does not auto-guarantee wire compatibility |

In remote partitioning, the real structure depends on Spring Batch, Spring Integration, message binder libraries, and custom code in use. Some designs share `JobRepository` metadata; remote chunking has a different payload and reply protocol. **Never assume two mechanisms can share the same rollout plan.**

```mermaid
flowchart LR
    A["Launcher / Scheduler"] --> M["Manager 1.9<br/>rolls out first"]
    M --> Q["Broker / Transport"]
    Q --> W1["Worker 1.8<br/>running job"]
    Q --> W2["Worker 1.8<br/>receives new messages"]
    M --> R["JobRepository<br/>A/B compatible schema"]
    W1 --> R
    W2 --> R
    W1 --> D["Business data"]
    W2 --> D
    M --> O["Reconciler<br/>status and ownership"]
    O --> R
```

The new manager and old workers can **concurrently access** JobRepository, the message broker, secret providers, and business data. Therefore compatibility is not merely an API between two services.

## 3. Compatibility Layers That Must Be Proven

| Layer | What Must Stay Stable in the Mixed-Version Window | Representative Test |
| --- | --- | --- |
| **Business identity** | `jobName`, identifying `JobParameters`, request ID, snapshot/watermark | Replaying the same request never creates an unintended `JobInstance` |
| **Partition topology** | Worker step name, partition names, ranges, grid/manifest, and `StepExecution` mapping | Manager 1.9 accurately recovers partitions created by 1.8 |
| **Execution metadata** | `JobRepository` schema, `StepExecution` status, `ExecutionContext` keys/types, serialization | Worker 1.8 reads/writes metadata after manager 1.9; restarts without deserialization errors |
| **Request message** | Type/version, field names, correlation ID, step name, execution ID, partition definition, serializer | Worker 1.8 receives messages from manager 1.9 and processes them |
| **Reply message** | Result/status, headers, correlation, exception representation, consumer acknowledgment | Manager 1.9 handles 1.8 replies, including out-of-order, duplicate, delayed |
| **Data/business contract** | Source/target schemas, output version, writer idempotency, transaction boundaries | Output stays exact when chunks/partitions retry across two releases |
| **Runtime stack** | Java, Spring Boot/Batch/Integration, JDBC driver, broker client, and message converters | Actually boots alongside old binaries and communicates with compatible libraries |
| **Operations** | Health/admission, draining, metrics, ACL/secrets, leases/fencing, routing, and rollback | No old worker evicted wrongly or tasks orphaned |

**Core point:** tests must execute **manager 1.9 + worker 1.8**, not just manager 1.9 unit tests or a homogeneous 1.9 system. Full new-version tests can pass while the real transition window fails.

### Source, Binary, Wire, and Metadata Compatibility Are Not Identical

- **Source compatibility**: old code still compiles against new APIs; does not prove old serializable objects remain readable or old services still work.
- **Binary compatibility**: class/method bytecode matches; does not prove business rules, schemas, or messages are valid.
- **Wire compatibility**: old and new bytes/messages still exchange cleanly under a versioned contract.
- **Persistence compatibility**: old `BATCH_*` rows, `ExecutionContext`, manifests, target data, and state still interpret accurately after upgrade.
- **Semantic compatibility**: identical messages produce identical intended effects; not merely successful deserialization.

A change like turning `Long transactionId` into `String transactionId` may pass a JSON parser in some cases yet break partition range logic or idempotency keys. Tests must verify **behavior**, not just parsing.

## 4. Build a Compatibility Contract Before Rollout

Before releasing `1.9`, the manager and worker owners should publish a support matrix:

| Manager | Worker | Expected Outcome | Test Purpose |
| --- | --- | --- | --- |
| `1.8` | `1.8` | Baseline | Establish baseline outputs and resource metrics |
| `1.9` | `1.8` | **Must pass** if manager upgrades first | Primary upgrade path |
| `1.9` | `1.9` | Pass | Steady state post-rollout |
| `1.8` | `1.9` | Pass if manager rollback is supported | Prove rollback; otherwise define an explicit alternative |
| `1.9` | `1.7` | Not supported by default | Ensure overly old workers are detected and never receive incompatible tasks |

This is an **illustrative product matrix**, not Spring Batch's official support matrix. Declaring a pair as passing must come from test runs on real binaries, real configurations, matching DB schemas, and the actual broker. If `1.8 manager + 1.9 worker` fails, rolling back the manager after upgrading workers **cannot** be treated as a safe option.

In systems defining custom messages, you can publish `protocolVersion`, `minimumWorkerVersion`, `capabilities`, and `jobContractVersion`; avoid equating a service release version with the wire protocol version:

```json
{
  "messageType": "ExecutePartition",
  "protocolVersion": 2,
  "requestId": "import-20261126-42",
  "jobInstanceId": 241,
  "stepExecutionId": 8804,
  "partitionKey": "p-04",
  "sourceSnapshot": "snapshot-20261126",
  "correlationId": "import-20261126-42:p-04:attempt-1",
  "requiredCapabilities": ["partition-context-v1"]
}
```

The JSON above is an **illustrative application-designed envelope**, not Spring Batch remote partitioning's default format. `protocolVersion: 2` is only safe for an old worker if that worker explicitly supports version 2. If the old worker only supports version 1, the new manager must emit **version 1** to old workers or segregate routes; adding a `protocolVersion` field to a message does not automatically create backward compatibility.

A policy should clearly establish:

1. **Required fields never change meaning** within the same protocol version.
2. New fields are optional only when old workers truly ignore them; never use a new field to alter behavior unknown to old workers.
3. New enum values need explicit fallback handling to avoid parser crashes or false success.
4. Step names, `ExecutionContext` keys, and persisted data types remain stable for existing JobInstances.
5. Only messages matching worker capabilities route to old workers; missing capabilities fail fast or enter version-matched queues instead of silently mutating formats.
6. Correlation/deduplication must stay meaningful across upgrades; never purge dedup data while late old replies can still arrive.

## 5. Spring Batch Metadata: A Bigger Risk Than Message Changes

With partitioning, workers may retrieve `StepExecution` and `ExecutionContext` by ID from the shared metadata store. If the new manager alters schema, serializer, step names, or context keys while old workers are still active, valid messages can still cause runtime errors.

For example, worker `1.8` expects:

```text
stepExecutionContext:
  fromId: Long
  toIdExclusive: Long
  sourceSnapshot: String
```

Manager `1.9` wants to add a `region` field and rename `toIdExclusive` to `endId`. If the manager starts writing contexts containing only `endId`, worker `1.8` loses its upper bound even though the message carries an unchanged `stepExecutionId`.

A safe transition while old workers remain:

- Continue writing `fromId`, `toIdExclusive`, and `sourceSnapshot` in the old format for **old jobs/partitions**.
- New fields may be added under distinct keys if old workers ignore them and serialization stays compatible.
- If new logic strictly requires `region`, dispatch those partitions only to workers advertising the new capability; or defer the change until no old workers remain.
- Preserve partition names and source snapshots for the same `JobInstance`, even when replica counts or `gridSize` change.

### JobRepository and Framework Upgrades

An application upgrade may entail upgrading the Spring Batch major version, Spring Framework, Spring Boot, drivers, or database migrations. These changes can affect schemas, SQL, `ExecutionContext` serialization, builder APIs, and job parameter types. **Never assume** two major versions of Spring Batch can concurrently read/write one JobRepository merely because both connect to the same database.

Safe procedure:

1. Record exact versions of Spring Batch, Spring Integration, Spring Boot, Java, and database drivers on manager and workers. Compare migration guides for **the exact chosen versions**.
2. Inspect `BATCH_*` schemas before and after migration using a database copy and real executions. Determine which DDL changes can follow **expand → migrate → contract**.
3. Test both **reading and writing** metadata with the new manager and old workers, not just connecting or running read queries.
4. Test serialize/deserialize of realistic `ExecutionContext`s containing all production types, including checkpoints of incomplete jobs.
5. Test creating, updating, and restarting `JobExecution` and `StepExecution`; test rolling back to old binaries if rollback is a stated goal.
6. If major-version compatibility cannot be proven, maintain **version-isolated execution planes and repositories** or complete/drain old jobs before migrating data. State migration requires its own tested procedure.

Never manually edit statuses in `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` to mask version-skew failures. `STARTED` metadata after a crash requires checking ownership and official recovery; forcing `FAILED` via SQL can let two workers write the same partition.

## 6. Switching Managers While Workers Are Running

A manager typically both **generates new tasks** and **receives old replies**. Both responsibilities must be evaluated separately during upgrades.

```mermaid
sequenceDiagram
    participant M8 as Manager 1.8
    participant Q as Broker
    participant W8 as Worker 1.8
    participant M9 as Manager 1.9
    participant R as JobRepository
    M8->>R: Create partition + StepExecution
    M8->>Q: Task p-04, contract v1
    Q->>W8: Deliver task p-04
    W8->>R: Run / update checkpoint
    Note over M8,M9: Rolling upgrade manager
    M9->>R: Load open execution/partition
    W8->>Q: Reply p-04, contract v1
    Q->>M9: Deliver old reply
    M9->>R: Reconcile correlation + status
    M9->>Q: New task in contract understood by W8
    Q->>W8: Compatible task format
```

This diagram is a **target to test**. A Spring Batch/Spring Integration app does not automatically support hot-swapping managers mid-flight and inheriting all in-memory replies/aggregators. If the old manager holds correlation, aggregators, reply channels, or partition tracking in RAM, the new manager may **lack state** to accept prior replies.

For the new manager to take over, design one of the following approaches:

- **Drain old manager first**: stop dispatching new tasks, wait for all in-flight work and replies for active steps to finish, then switch managers. Suitable when wait times are acceptable.
- **Persist orchestration state**: store request ledgers, partition dispatches, correlation/replies, recovery claims, and ownership under a transactional protocol so the new manager can recover. Must explicitly handle replays/duplicates.
- **Pin each JobInstance to a manager version**: old jobs stay on manager `1.8` until completion while manager `1.9` accepts only new jobs. Fits long-running jobs and major protocol upgrades.
- **Isolate namespaces/queues by version**: same-version manager/worker pairs process each task group while business data reconciles globally. Never share one queue and rely on workers guessing versions.

For multi-hour jobs, **pinning owner/version per JobInstance** typically carries the lowest risk if the protocol lacks durable takeover support. The “upgrade manager before workers” goal can still be met at the **control plane** (the new manager accepts new jobs) while old managers remain up temporarily to finish old executions.

### Requirements for Replies

A reply from an old worker must be processed using:

- `requestId`, `JobInstance`/`StepExecution` identity, and matching partition key.
- Correlation ID and attempt/generation to distinguish current replies from late old replies.
- Chunk/partition status in `JobRepository` and current ownership.
- Tolerance for duplicates, out-of-order arrivals, and broker redeliveries.
- Defined handling when replies contain error fields, exceptions, or enums interpreted differently across manager/worker versions.

If the new manager only parses `1.9`-style replies, worker `1.8` finishes work yet results get dropped. If the new manager fails to check attempt numbers, a late reply from an old worker can overwrite results of a reassigned partition.

## 7. Preserving Identity and Partition Manifests Across Upgrades

Spring Batch identifies a `JobInstance` by job name and **identifying `JobParameters`**. If manager `1.9` injects a new identifying parameter onto `1.8` requests, the logical job splits into a different instance, and restarts will miss already-completed work.

Example of two JobParameters needing identical logical identity:

```java
// Identifying parameters must remain unchanged when restarting an old logical run.
JobParameters parameters = new JobParametersBuilder()
    .addString("requestId", originalRequestId, true)
    .addString("sourceSnapshot", originalSnapshot, true)
    .toJobParameters();
```

This snippet shows parameter creation; if old jobs used other identifying fields, the new version **must match the exact old field set** on restart. Never add `managerVersion` to identifying parameters of active jobs just for observability; store versions in a request ledger/audit record or designated non-identifying metadata.

Partition names and ranges should be locked into an **immutable manifest**:

| Attribute | Example | Why Preserve It |
| --- | --- | --- |
| `requestId` | `import-20261126-42` | Identifies the logical run |
| `partitionKey` | `p-04` | Matches the existing `StepExecution` |
| `fromId`, `toIdExclusive` | `500001`, `625001` | Guarantees no gaps/overlaps |
| `sourceSnapshot` | `snapshot-20261126` | Prevents silent source data drift |
| `contractVersion` | `partition-context-v1` | Old workers can keep reading it |
| `workerImage` or compatibility group | `worker:1.8` | Traces/restarts on the right runtime |

Never let the new manager recompute partitions from a new worker count or a new source `MAX(id)`. Once some partitions are marked `COMPLETED` in JobRepository, renaming partitions or shifting boundaries prevents matching metadata or causes duplicate processing.

## 8. Capability-Based Worker Routing

In mixed-version environments, do not randomly send tasks requiring new features to any worker consuming from a shared queue. Three common approaches exist:

1. **Lowest common protocol**: while `1.8` workers remain, manager `1.9` only emits messages and contexts `1.8` workers understand. Enable `1.9` features only after every worker upgrades.
2. **Versioned queues/routes**: `contract-v1` tasks go to `worker-v1`, `contract-v2` tasks go to `worker-v2`; only manager/gateway holds the routing map. Separate reply routes and retry/dead-letter queues too.
3. **Capability-aware scheduling**: workers register their capabilities; manager dispatches only compatible tasks. Capability registries need TTLs, heartbeats, generations, and fail-closed behavior on uncertain state.

Illustrative policy example:

```yaml
compatibility:
  managerRelease: "1.9"
  workerGroups:
    legacy:
      messageProtocol: "partition-v1"
      contextSchema: "context-v1"
      queue: "partition-requests-v1"
    current:
      messageProtocol: "partition-v2"
      contextSchema: "context-v2"
      queue: "partition-requests-v2"
  defaultWhenUnknown: "reject-and-alert"
```

This is a **hypothetical application policy**, not YAML properties automatically read by Spring Batch. You must implement the matching routing logic, capability verification, and rollback strategy. Specifically, never write `context-v2` into metadata tables accessed by old workers if they cannot deserialize it, even when the message itself stays `partition-v1`.

## 9. Test Matrix: Minimum Suite to Run

Test with *real binary pairs* and real job states, not merely serializer unit tests.

| Test Group | Setup | Action | Pass Criterion |
| --- | --- | --- | --- |
| **Baseline** | Manager 1.8, worker 1.8, old schema | Run full partitioned/chunked job | Accurate output; baseline throughput, error, and metadata recorded |
| **New request to old worker** | Manager 1.9, worker 1.8 | Create new task under supported contract | Worker receives, executes, replies; manager tracks status |
| **Old reply to new manager** | Worker 1.8 with in-flight tasks | Upgrade manager while workers run | Replies not lost; state reconciled or held by old owner |
| **Checkpoint restart** | A 1.8 partition partially committed | Crash worker, rerun on supported runtime | Reads exact checkpoint and finishes with zero duplicates |
| **Delayed/duplicate reply** | Broker delays a 1.8 reply | Redeliver after task was retried | Stale reply never overwrites new attempt |
| **Schema migration** | JobRepository copy with old executions | Run DDL then let both versions access | Both versions read/write cleanly during overlap |
| **ExecutionContext** | Context carrying full production fields | Old worker reads context created by new manager | Zero type/serializer errors; ranges/snapshots intact |
| **New field/enum** | Manager emits payload with new field | Test against old worker | Old worker safely ignores or fails cleanly; never misprocesses |
| **Unknown capability** | Worker omits version or reports too old | Manager dispatches | Task held/rerouted/failed fast; never silently dropped |
| **Manager rollback** | Manager 1.9 already sent/received tasks | Revert to 1.8 if declared supported | Old manager handles lingering state without duplicates |
| **Mixed workers** | Workers 1.8 + 1.9 running concurrently | Run under load with version routing enabled | Zero lost messages, zero incompatible contexts mixed |
| **Resource ceiling** | Canaries scale replicas and connections | Run peak workload | DB pool, queue lag, CPU/memory, and latency stay within bounds |
| **Security/config** | Rotated credentials/certs | Verify old/new calls to DB and broker | Zero auth failures or permission losses from config differences |

**Do not rely solely on short-lived jobs.** Keep at least one job running before starting the upgrade, one partition mid-commit, one delayed reply, and one crash/restart. Version-skew bugs usually surface on state created **before** the manager changed versions.

## 10. Reproducible Test Dataset

Create a staging dataset whose exact outcome is verifiable:

- 1,200,000 records with stable IDs, 12 disjoint partitions, and a fixed manifest.
- Valid records, policy-skipped/quarantined records, transient-retry records, and non-retryable failure records.
- Unique output key, e.g., `(request_id, business_id, output_version)`; reconciliation queries for counts and aggregate checksums.
- Mid-run checkpoints; create at least one `COMPLETED` partition, one `FAILED`, one `STARTED` with an active worker, and one unexpected worker crash.
- Snapshot baseline metadata and output before each test; reset staging to a clean snapshot between runs so data drift never confuses results.

Invariants to assert:

```text
1. Every accepted requestId maps to the exact intended logical JobInstance.
2. Every partitionKey in the manifest keeps its exact range and sourceSnapshot.
3. No two owners hold write authority for the same partition simultaneously.
4. No committed business output is missing or duplicated outside policy.
5. The new manager handles old replies or keeps the old owner responsible.
6. Only JobExecutions in terminal/eligible states are restarted.
7. Every dispatched task either completes cleanly or sits in an explicit retry state.
8. Rollback/restart never requires altering identifying parameters of old JobInstances.
```

For remote chunking, a particularly valuable test case is **worker commits successfully yet reply/ACK is lost**; message redelivery can cause the writer to repeat side effects. For remote partitioning, test **manager misses heartbeats while the old worker is still writing to the DB** to verify fencing/ownership.

## 11. Java Contract Test Example

When the application defines a JSON envelope, write contract tests ensuring the new manager emits payloads old workers can parse. The example below uses Jackson and a *hypothetical* application DTO:

```java
@Test
void manager19MessageCanBeHandledByWorker18Contract() throws Exception {
    // Fixture serialized from the real manager 1.9 binary in CI.
    String payload = fixtureStore.load("manager-1.9/partition-request-v1.json");

    // LegacyPartitionRequest compiled from worker 1.8's contract artifact.
    LegacyPartitionRequest request =
            legacyWorker18Mapper.readValue(payload, LegacyPartitionRequest.class);

    assertThat(request.getStepExecutionId()).isPositive();
    assertThat(request.getPartitionKey()).isEqualTo("p-04");
    assertThat(request.getSourceSnapshot()).isEqualTo("snapshot-20261126");

    // End-to-end test must also execute the request on worker 1.8 and reconcile output.
}
```

`fixtureStore`, `legacyWorker18Mapper`, and the DTO belong to the test harness, not built-in Spring Batch APIs. Parse testing alone is **insufficient**: run integration tests with the **real 1.8 worker binary**, converters, broker, JobRepository, and error-handling policies. Never configure Jackson to ignore all unknown properties just to hide missing required fields or semantic changes.

A complementary practice is storing **golden messages** from production (scrubbed of sensitive data) covering `request`, `reply`, `retry`, `failure`, and `late reply`. Run them through the new release's decoding code, then compare both decoded objects and resulting state transitions. Key fixtures by `protocolVersion`, not solely by release name.

## 12. Runbook for Upgrading Manager Before Workers

### Step 1 — Lock Compatibility and Scope

Record exact versions of manager/workers, Spring Batch, Spring Integration, Spring Boot, JDK, broker clients, serializers, database drivers, JobRepository schema, and all custom message handlers. Gate new features requiring worker 1.9 behind a **feature flag** or routing rule. Only permit the upgrade after the **manager 1.9 + worker 1.8** pair passes on target binaries and schema.

### Step 2 — Snapshot Running State

Before rollout, record:

- List of `JobInstance`, `JobExecution`, `StepExecution`, and partitions in `STARTED`/`STOPPING`/`FAILED`.
- In-flight/unacknowledged message counts, correlation/attempts, queue lag, and dead-letter queues.
- Worker owners/capabilities, manifests, and source snapshots.
- Image digests, contract/schema versions, and baseline output checksums.
- Available capacity headroom to run old and new managers/workers side by side.

If the new manager cannot inherit in-memory replies, **never replace the old owner** of those executions. Drain/finish them or pin the old manager per JobInstance.

### Step 3 — Deploy Canary Manager

Place one manager 1.9 replica into a small traffic slice or dedicated namespace/job route and verify:

1. It dispatches new tasks and worker 1.8 handles them under the supported protocol.
2. It processes replies cleanly without double-accepting replies for executions in its scope.
3. Metadata store shows zero SQL/serialization errors or status anomalies.
4. No worker 1.8 receives tasks requiring new capabilities.
5. RPS/throughput, timeouts, connection pools, and write errors remain within guardrails.

A canary must not seize ownership of old-manager jobs without **durable ownership transfer**. If using a controller/reconciler with leader election, test leases/fencing and recovery on the new instance.

### Step 4 — Roll Out New Manager in Waves

Scale replicas only after the canary passes; use readiness probes reflecting **actual orchestration readiness**, not just HTTP server startup. Stop accepting new tasks on old managers and drain per architecture; never kill old managers merely because new pods report Ready. Ensure old executions never lose their owner during rollout.

In Kubernetes Deployments, `maxUnavailable: 0`, `maxSurge`, and `terminationGracePeriodSeconds` are **replica-count controls**—they do not preserve correlation state or checkpoints automatically. `preStop` hooks, SIGTERM handling, queue consumer shutdown, and handover workflows must be implemented by the application.

### Step 5 — Keep Old Workers Inside the Compatibility Window

While worker 1.8 is still running:

- Do not change message protocols/context schemas into forms it cannot read.
- Do not run migrations that break JobRepository compatibility.
- Do not change worker step names, manifests, or identifying JobParameters of old jobs.
- Do not let manager 1.9 alter partitioning algorithms for old runs.
- Track the last old replica and any non-terminal tasks/replies before closing the compatibility window.

### Step 6 — Upgrade Workers and Enable New Features

Only after the new manager stabilizes and old jobs/workers drain safely, upgrade workers in canary/wave stages. When protocol changes are needed, use versioned queues/routing; never switch the whole fleet while old-protocol messages remain in flight. Only once all workers support new features and the rollback window closes should you enable new capabilities and retire compatibility layers as planned.

### Step 7 — Reconcile and Conclude

Reconcile every request against terminal statuses or retry plans, confirm zero stuck ownerless executions, zero duplicate business keys, and exact snapshot output totals. Archive metrics, canary/rollback outcomes, incidents, schemas, and official versions as evidence for future upgrades.

## 13. When You Cannot Upgrade Manager Before Workers

Some situations require **reversing rollout order** or running two generations side by side:

- Manager 1.9 must emit a new message format that worker 1.8 lacks parsers/capabilities to read.
- Framework or JobRepository crosses a major version without proven concurrent read/write safety on shared metadata.
- Old manager holds all correlation state in RAM, cannot drain, and the new manager cannot inherit replies for old jobs.
- New partitioning logic, checksums, snapshots, or execution contexts are incompatible with old restartable steps.
- Rolling back to the old manager cannot read data written by the new manager, yet operations requires fast rollback.

Safer alternatives:

1. **Release an intermediate worker first** that only adds dual-read support for old and new protocols without enabling new behavior. Once all workers carry the compatibility layer, upgrade the manager.
2. **Blue/green by job generation**: keep manager 1.8 + worker 1.8 handling old jobs; manager 1.9 + worker 1.9 handling new jobs, with clear routing and job ownership.
3. **Drain and freeze window**: stop admitting new jobs, let old jobs complete or stop cleanly at checkpoints, then upgrade the entire stack.
4. **Verified migration**: if repository/context changes are mandatory, export/import or transform state via a dedicated procedure tested on snapshots rather than manual production DB edits.

Never call a rollout “zero downtime” if pods are Ready yet some `JobExecution`s reprocess without idempotency. The real goal is **zero lost work, intact data correctness, and a clear recovery path**.

## 14. Rollback and Handling Version Skew Incidents

When manager 1.9 exhibits failures while worker 1.8 is running, classify the incident:

| Symptom | Risk | Action |
| --- | --- | --- |
| Worker 1.8 fails to deserialize requests | Tasks retry/dead-letter or stall | Halt new-protocol dispatch, route to matching old queue/manager; preserve messages durably |
| Manager 1.9 cannot parse 1.8 replies | Worker committed yet manager thinks work is unfinished | Reconcile `StepExecution`/output before resending; fix reply/correlation handling |
| DB migration breaks metadata on worker 1.8 | Checkpoints fail to update, unsafe restarts | Halt changes/dispatch, preserve data, revert to proven compatible stack/schema |
| Manager 1.9 generates new partition keys | Overlapping or missing data | Block dispatch and audit manifest; rerun only via fenced/idempotent recovery |
| Worker 1.8 loses heartbeat while still writing DB | Manager may reassign partition to another worker | Reassign only once old owner is fenced out or proven stopped |
| Rolling back to manager 1.8 after sending protocol v2 | Old manager may fail to read queued v2 tasks/replies | Run old+new managers side by side by namespace; drain/convert with tested tooling |

**Rolling back binaries does not roll back state.** Metadata and messages written by the new version may be unreadable by the old version; plan rollback inside the compatibility matrix beforehand rather than experimenting during an outage.

For severe incidents, the usual response sequence is **stop dispatching incompatible tasks → preserve messages and metadata → verify ownership and committed side effects → shift to compatible route/manager → restart/recover from real state**. Never flip `BATCH_STEP_EXECUTION.STATUS` to `FAILED` and re-trigger before confirming old workers have stopped.

## 15. Monitoring and Acceptance Criteria

Mixed-version dashboards should break down by manager release, worker release, **and protocol version**:

| Metric or Log | What You Need to See |
| --- | --- |
| Tasks/requests by `protocolVersion` and worker capability | Zero messages exceeding worker capabilities |
| In-flight tasks, unacked messages, reply lag, and DLQ | No abnormal spikes during manager switchover |
| Parse/deserialize failures, unknown fields/enums | Zero, or only expected rejections triggering alerts |
| `JobExecution` / `StepExecution` by `BatchStatus` | No rising rate of stale `STARTED`/`STOPPING` |
| Partition owners, leases, fencing conflicts | Never two active valid owners for the same partition |
| Chunk commits/rollbacks, retries, duplicate replies | No duplicate side effects or retry storms |
| Output counts, checksums, unique-key conflicts | Post-upgrade data matches snapshot and business rules |
| DB pool, CPU, heap, broker lag, task executor queues | Resources stay within measured thresholds, even under surges |

Configure guardrails from real baselines—for example, halt rollout if `unknownMessageVersion > 0`, `deadLetterQueueGrowth` crosses limits, executions stall past job-type timeouts, or output checksums diverge. Avoid putting high-cardinality request IDs into metric labels; use structured logs and distributed tracing for exact tracebacks.

### Mandatory Promotion Gate Checklist

- [ ] Manager 1.9 emits messages processed successfully by real worker 1.8 binaries.
- [ ] Manager 1.9 inherits or preserves accurate ownership of pre-rollout replies/chunks.
- [ ] Old `ExecutionContext`, partition manifests, and `StepExecution`s still read/write/restart cleanly.
- [ ] JobRepository schema serves both versions under the compatibility contract; tested on realistic metadata.
- [ ] Old workers never receive tasks requiring new capabilities; negative tests exist for unknown versions.
- [ ] Lost ACKs/replies, delayed/duplicate replies, and worker crashes produce zero duplicate outputs.
- [ ] Fencing/leases prevent two workers from writing the same partition on manager failover.
- [ ] Manager rollback is actually executed in staging if rollback support is claimed.
- [ ] Rerunning failed partitions does not unexpectedly re-execute already `COMPLETED` partitions.
- [ ] Throughput, latency, DB connections, and queue lag meet limits under mixed-version load.
- [ ] Runbooks exist to halt dispatch, pin old managers, reconcile metadata, and recover on contract mismatch.

## 16. Self-Check Questions

1. Worker 1.8 is writing data and its reply will arrive in 30 minutes. Why does setting `maxUnavailable: 0` on the manager 1.9 Deployment alone not guarantee the reply is received?
2. Manager 1.9 only adds one optional field to a JSON request. Which conditions must be verified before claiming worker 1.8 is unaffected?
3. Why can a manager 1.9 + worker 1.9 test never substitute for a manager 1.9 + worker 1.8 test?
4. Why can adding `managerVersion` as an identifying JobParameter break restarts of an old logical job?
5. When worker 1.8 is still alive yet misses heartbeats, what evidence or fencing is needed before a new worker takes over the partition?
6. If a new Spring Batch major version changes `ExecutionContext` serialization, why is a fully compatible broker message still insufficient?
7. When should you pin old managers per JobInstance, and when can ownership of a running execution transfer to the new manager?
8. If binary rollback to the old manager is impossible due to schema changes, what blue/green strategy allows old jobs to finish?

## 17. Conclusion

**Upgrading the manager before workers** is a valid strategy when backed by a **tested compatibility contract** across both versions, covering request/reply messages, JobRepository, `ExecutionContext`, partition identities, retry/restart, ownership, and output data. The mixed-version window is an intentional operational state requiring deliberate canarying, routing, observability, and rollback planning.

For long-running, distributed Spring Batch workloads, the primary criterion is that **every logical job retains a single accurate execution and recovery path**, even while new managers and old workers coexist. If that contract cannot be proven, keeping old managers/workers for active jobs or upgrading compatible workers first is far safer than forcing a rollout based on pod Ready status alone.
