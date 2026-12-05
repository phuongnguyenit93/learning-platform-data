# Compatibility Between Manager and Worker in Spring Batch Deployments

## 1. Why compatibility determines scalability

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn to scale Spring Batch for large data workloads using **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed processing models; while measuring bottlenecks, preserving thread safety, ensuring retry/restart, and selecting architectures aligned with infrastructure limits.

When managers and workers run in different processes or machines, scaling is more than adding replicas. Processes must share **one processing contract**: coordination messages, step names, data formats, state persistence mechanisms, and transaction rules. Changing one side alone can leave a job hanging indefinitely for replies, reading the wrong data, failing deserialization, or duplicating work after restarts.

**Compatibility between manager and worker** is the ability of concurrently deployed versions to exchange valid data, execute the intended work, update state, and recover safely despite retries, duplicate deliveries, or partial deployments.

After this lesson, you will be able to:

- Distinguish manager–worker contracts in **remote partitioning** versus **remote chunking**.
- List the compatibility layers to verify: library versions, messages, data, `JobRepository`, messaging, and operations.
- Design a compatibility matrix and test suite prior to deployment.
- Select rollout, drain, and rollback strategies suited to in-flight messages/jobs.
- Identify version-mismatch symptoms and recovery runbooks without losing job progress.

> **Scope:** This lesson focuses on distributed Spring Batch deployments. Multi-threaded steps and parallel steps running inside one JVM share a classpath and rarely hit cross-process version mismatches, though they remain bound by data, thread safety, and resource constraints.

## 2. What do manager and worker exchange?

The contract depends on topology. Never treat "worker" as a single generic term and assume every data flow behaves the same.

### 2.1. Remote partitioning

The manager splits data into **partitions**, creates matching **`StepExecution`** records, and dispatches execution requests to workers. Each worker looks up its assigned `StepExecution`, executes the worker step, and updates status. In a typical Spring Batch remote partitioning setup, manager and workers share **one `JobRepository` metadata store** (same logical database, compatible metadata schema); messages coordinate execution while progress persists durably.

~~~mermaid
flowchart LR
    M[Manager: partitioner] -->|StepExecution request| Q[(Request channel / broker)]
    Q --> W1[Worker A: worker step]
    Q --> W2[Worker B: worker step]
    W1 --> R[(Reply channel)]
    W2 --> R
    R --> M
    M --- DB[(Shared JobRepository)]
    W1 --- DB
    W2 --- DB
~~~

Items that must agree:

- **Execution identifiers:** job/step execution IDs, step name, and how workers retrieve matching metadata.
- **Worker step:** step name registered in workers; matching reader, processor, writer, and transaction manager definitions.
- **Partition `ExecutionContext`:** keys, types, and semantics of parameters such as `minId`, `maxId`, `fileName`, or `tenant`; worker readers consume those exact keys.
- **`JobRepository`:** schema, `ExecutionContext` serializer, transactions, and metadata permissions.
- **Replies/correlation:** reply messages must reach the awaiting manager and reflect the right `StepExecution` and actual status.

For example, the manager puts `minId=1000` and `maxId=1999` into `ExecutionContext`, while a new worker expects `startInclusive` and `endExclusive`. Messages still deliver cleanly, yet readers misinterpret the partition. That is a **business contract failure** even while networking, the broker, and Java all look healthy.

### 2.2. Remote chunking

In remote chunking, the manager typically **reads data, builds chunks, and dispatches processing requests**; workers receive items, process/write them, and return replies. Because **item data travels over the wire**, payload compatibility and message converters are especially critical.

~~~mermaid
flowchart LR
    RD[Manager: reader + chunk orchestration] -->|Chunk request with items| MQ[(Message broker)]
    MQ --> WA[Worker A: processor / writer]
    MQ --> WB[Worker B: processor / writer]
    WA -->|Chunk response| RP[(Reply channel)]
    WB -->|Chunk response| RP
    RP --> RD
~~~

Both sides must agree on:

- Item types and structures, chunk item lists, and null/enum/date-time/decimal conventions.
- Serialization format, type headers, and deserialization of Spring Batch Integration message types.
- Sequence/correlation IDs and how the manager pairs replies with awaiting chunks.
- ACK, redelivery, timeout, retry, and idempotency policies, plus side-effect consistency when workers write data.

**Transaction note:** sending messages, writing to the worker DB, and ACKing messages do not automatically form one end-to-end transaction. Failures between those boundaries can redeliver the same chunk. Design writers for duplicate execution rather than assuming exactly-once from Spring Batch alone.

### 2.3. Similarities and differences to document in design

| Aspect | Remote partitioning | Remote chunking |
|---|---|---|
| Unit of transfer | Request to run a **`StepExecution`/partition** | Request to process a **chunk/items** |
| Business data on broker | Usually coordination metadata, not every item | Can include every item in the chunk |
| Importance of shared `JobRepository` | Critical in standard setups since workers read/update `StepExecution` | Manager drives `JobRepository`; workers must match request/response protocol and state rules |
| Common failure points | Worker cannot find step/execution, `ExecutionContext` skew, stale status | Item deserialization errors, mismatched response correlation, replayed chunks |
| Upgrade concerns | Metadata schema, step naming, `ExecutionContext` serializer, wire messages | Item DTO/schema, serializer/converter, message versioning, and idempotent writers |

Exact details depend on Spring Batch/Spring Integration versions and how channels, binders, and handlers are wired. Test against **the real topology** rather than merely verifying services boot.

## 3. Seven compatibility layers to verify

| Layer | What must be compatible | Example failure on mismatch |
|---|---|---|
| **1. Runtime & dependencies** | JDK, Spring Boot, Spring Batch, Spring Integration, messaging adapters, serializers | `NoSuchMethodError`, `ClassNotFoundException`, mismatched payload/framework types |
| **2. Wire protocol** | Channel/queue/topic names, routing keys, reply destinations, headers, correlation, encoding | Manager sends requests yet never receives replies |
| **3. Message schema** | Class/type IDs, required fields, enums, dates/times, numbers, nulls, serializers | Deserialization errors, misparsed or dropped values |
| **4. Execution metadata** | `JobRepository` schema, `ExecutionContext` serializer, `stepName`, job/step execution IDs | Worker cannot locate execution, fails reading context, fails updating status |
| **5. Business semantics** | Partition range rules, filter logic, processor math, writer rules | Zero technical errors yet missing/duplicate records or wrong totals |
| **6. Failure semantics** | ACKs, retries, timeouts, backoff, redeliveries, restarts, idempotency | Retry storms, replays causing double writes, or jobs hanging forever |
| **7. Operations & security** | Replica routing, DB/broker permissions, TLS, log/trace formats, readiness health | False readiness, consumers bound to wrong queues, missing DB grants |

A system is truly compatible only when **both communication and data correctness** are verified. Passing `/actuator/health` proves only partial runtime readiness—not that workers consume and process partitions/chunks correctly.

## 4. Dependencies and runtime: align what must align

In standard setups, manager and workers declare dependencies independently because they ship as separate artifacts. Allowing each service to pick its own `spring-batch-core`, `spring-batch-integration`, `spring-integration-*`, Jackson, and messaging drivers invites API or wire-format drift.

Safe deployment rules:

1. Use **one verified version set** across manager and workers per release, ideally enforced via BOM/dependency management and build locks/manifests.
2. Synchronize components directly involved in the message contract—especially **Spring Batch Integration**, Spring Integration, and serializers/converters.
3. Ensure each artifact runs a JDK compatible with its bytecode and framework versions. Two JVMs need not share the exact JDK patch level to exchange messages, provided interoperability is tested across supported runtimes.
4. Version shared **domain DTOs** and libraries carefully so one side never sends a new class to a receiver expecting an old one.
5. Never assume "a minor version bump keeps every wire format backward-compatible." Cross-version compatibility exists only when explicitly guaranteed or tested for that exact pair.

Produce a **compatibility manifest** per release, ship it alongside artifacts, and log it at startup:

| Component | Manager release | Worker release | Acceptance condition |
|---|---|---|---|
| JDK | Supported version | Supported version | Both run cleanly; wire types remain compatible |
| Spring Batch/Integration | Version A | Version B | Pair A/B is in the tested matrix |
| Message protocol | `rp-v2` | `rp-v2` | Matches application-defined contract |
| Serialization | JSON profile S2 | JSON profile S2 | Types/headers/schemas read and write consistently |
| Worker step | `importWorkerStep` | `importWorkerStep` | Matching identifier and expected semantics |
| `JobRepository` | schema M | schema M | Both versions tested against this schema |
| Business rules | release R | release R | No conflicting outputs for the same job |

Names like `rp-v2`, `S2`, `M`, and `R` in the table are **illustrative internal tracking labels**, not built-in Spring Batch protocol versions or properties.

## 5. Message contracts: more than valid JSON

Messages flowing over a broker carry a **payload** and **headers**. The contract must specify:

- Message kind: request vs. reply, partition/chunk kind, job/step identifiers.
- Destination names: request queue, reply queue, topic, routing key, and consumer group if applicable.
- Serialization mechanics: JSON, AMQP/JMS message converters, or configured codecs; charset, content type, and type mapping.
- Required/optional fields, default values, and schema evolution rules.
- Correlation: request ID, chunk sequence or execution ID, and reply matching rules.
- Policy for unrecognized messages: controlled rejection, DLQ/quarantine, alerting, and reprocessing.

**Never arbitrarily replace Spring Batch's built-in message types with ad-hoc JSON.** If you need a versioned envelope, build and test an explicit adapter, or version at the external routing/manifest layer. Note that Spring Integration and messaging frameworks may rely on type headers, serializers, or specific object mappers: producers and consumers must agree on both **Java wire types** and representations.

Example *custom application contract* for a versioned adapter (not Spring Batch's default payload):

~~~json
{
  "contractVersion": 2,
  "messageId": "partition-request-4821",
  "jobExecutionId": 150,
  "stepExecutionId": 4821,
  "stepName": "importWorkerStep",
  "partition": {
    "minIdInclusive": 1000,
    "maxIdInclusive": 1999
  }
}
~~~

If a project uses this adapter, explicitly define `maxIdInclusive` as **inclusive**, not `endExclusive`, so reader authors stay consistent. In default Spring Batch remote partitioning, partition context is typically stored in `StepExecution`/`ExecutionContext` and loaded by execution ID rather than transmitting every key in custom JSON.

### 5.1. Evolving schemas safely

| Change | Risk level | Mitigation |
|---|---|---|
| Adding optional field with safe default | Often low if consumers ignore unknown fields | Test both **new producer → old consumer** and reverse |
| Renaming field or changing type | High | Keep alias/adapter or bump contract version and queues |
| Adding new enum value | Medium to high | Verify defaults/fallbacks; never assume old workers accept it |
| Changing Java package/type header | High | Sync converters/type mappings or version the protocol |
| Renaming `ExecutionContext` keys | High for running/restarting jobs | Support reading legacy keys during transition; test restarts |
| Changing range/ID semantics | Very high | Require contract tests and record reconciliation; usually isolate versions |
| Reordering JSON fields | Usually low for JSON objects | Safe only when serializers match by field name, not position |

Distinguish **backward compatibility** (new code reads old data) from **forward compatibility** (old code reads new data). During rolling deploys, both directions occur because old and new workers consume messages concurrently; supporting only one direction is insufficient.

## 6. `JobRepository`, `ExecutionContext`, and restarts

In remote partitioning, Spring Batch metadata coordinates across processes. Tables holding **`JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`** must be governed as a shared contract.

### 6.1. Common fracture points

- **Metadata schema:** framework upgrades may require SQL migrations; never assume old/new schemas are automatically two-way compatible.
- **`ExecutionContext` serializer:** identical keys with unreadable serialized objects prevent workers from starting or restarting. Changes to custom classes/packages/types must be tested against existing persisted contexts.
- **Step identity:** manager dispatches a step name not registered in workers; workers fail step lookup or run mismatched logic.
- **Transactions/updates:** workers must update `StepExecution` and metadata with proper mechanisms, DB grants, and isolation levels.
- **Same `JobInstance`:** on retry/restart, `JobParameters` identify the `JobInstance`; accidentally minting new `JobParameters` creates an independent run and duplicates side effects.

For partially completed jobs, **compatibility of persisted metadata matters just as much as queued broker messages**. Test having a new worker read an `ExecutionContext` written by an older worker right before failure.

### 6.2. Cross-version restart test

1. Launch a job on the current release, let several chunks/partitions commit, and inject a controlled failure.
2. Record `JobInstance`/`JobExecution`, `StepExecution`, `ExecutionContext`, and actual committed record counts.
3. Upgrade to the candidate manager/worker release while keeping the existing metadata store intact.
4. Restart via Spring Batch for the same `JobInstance`, confirming legacy state deserializes cleanly.
5. Reconcile outputs against baseline, checking for duplicates/gaps and external side effects (APIs, files, events).

Run the reverse test for rollbacks too: the old release may **fail to read** metadata written by the new release. Thus "rolling back the image" alone does not guarantee safe rollback if schemas or `ExecutionContext` formats changed.

## 7. Brokers, channels, correlation, and delivery semantics

Even when code and data are compatible, the manager can hang indefinitely if messages misroute or replies go unseen.

| Target | Must remain consistent | Potential failure |
|---|---|---|
| Request destination | Queue/topic/exchange, routing key, tenant, or namespace | Workers never receive work |
| Reply destination | Reply queue, target headers, correlation | Worker finishes yet manager stays unaware |
| Consumer group / competing consumers | Only workers of matching release and job consume | Wrong worker version receives new payload |
| Serialization & content type | Message converters, type headers, object mappers, charsets | Deserialization fails before reaching handler |
| ACK/requeue/DLQ | Rules for transient vs. incompatible errors | Infinite redelivery loops or silent DLQ drops |
| Retention, TTL, retry delay | Message lifetime vs. manager wait budget | Replies arrive past deadline or expire |
| Security | Credentials, TLS, destination and metadata DB ACLs | Consumers boot yet lack subscribe/ACK rights |

**At-least-once delivery** must be expected in most broker setups: messages can redeliver after crashes, lost ACKs, or timeouts. Guarantees vary across brokers and transaction configs; always test "DB committed, reply/ACK lost."

To guard against duplicates:

- Assign unique business keys to records and use UPSERTs/deduplication.
- Keep writers and non-DB side effects idempotent.
- Never infinitely retry deserialization/class-mismatch errors—those signal config or version drift, not transient glitches.
- Include `jobExecutionId`, `stepExecutionId`, `partitionId` or `chunkSequence`, and `messageId/correlationId` in logs to trace request/reply pairs.

**Never directly edit `BATCH_STEP_EXECUTION` or `BATCH_JOB_EXECUTION` statuses to "unstick" a job** before finding the root cause. Verify actual job state, transactions, live workers, and valid restart procedures first.

## 8. Designing a deployment compatibility contract

Beyond a dependency manifest, pipelines can enforce a unified release contract. The example below is a **custom project manifest** used to block mismatched releases before loading workloads; Spring Batch **does not read** these fields or check contract versions automatically.

~~~yaml
deploymentContract:
  release: "2026.11-r3"
  topology: "remote-partitioning"
  messageRevision: "partition-v2"
  executionContextRevision: "import-context-v2"
  workerStepName: "importWorkerStep"
  repositorySchemaRevision: "approved-schema-17"
  routingRevision: "import-r2"

destinations:
  request: "batch.import.v2.request"
  reply: "batch.import.v2.reply"
~~~

In CI/CD, pipelines can compare manifests across artifacts about to connect, verify destination existence, and confirm routing targets the right release. Integration tests remain the decisive proof; matching manifests alone do not prove processing logic works.

Simple illustration of a **fail-fast deployment gate**—not a built-in Spring Batch bean or feature:

~~~java
public final class CompatibilityGate {
    private CompatibilityGate() {}

    public record DeploymentContract(
        String topology,
        String messageRevision,
        String executionContextRevision,
        String workerStepName,
        String repositorySchemaRevision,
        String routingRevision
    ) {}

    public static void requireCompatible(
            DeploymentContract manager,
            DeploymentContract worker) {
        if (!manager.topology().equals(worker.topology())
                || !manager.messageRevision().equals(worker.messageRevision())
                || !manager.executionContextRevision().equals(
                        worker.executionContextRevision())
                || !manager.workerStepName().equals(worker.workerStepName())
                || !manager.repositorySchemaRevision().equals(
                        worker.repositorySchemaRevision())
                || !manager.routingRevision().equals(worker.routingRevision())) {
            throw new IllegalStateException(
                "Manager/worker deployment contract mismatch"
            );
        }
    }
}
~~~

Wire this check into a pipeline, registry, or custom handshake comparing **the actual manager and worker manifests**. Comparing two hardcoded strings inside a single process catches zero cross-release drift. Strict equality is also **conservative**: if your project maintains a proven multi-version matrix, the gate can check an allowed-version relation instead of equality.

## 9. Deployment strategies and rolling upgrade limits

### 9.1. When is a rolling upgrade safe?

A rolling upgrade implies **old and new managers/workers coexist briefly**. Only do this when testing proves:

1. Old manager ↔ new worker and new manager ↔ old worker both parse messages during overlap, or broker routing isolates the cohorts.
2. Both versions safely read/write the shared `JobRepository` and `ExecutionContext`.
3. Existing queued messages are handled cleanly by the matching consumer version.
4. Partitions/chunks are never double-processed by competing version cohorts or premature traffic shifts.
5. Schema/DB migrations or business side effects do not block binary rollbacks.

If any condition is unproven, prefer a **drain/quiesce rollout** rather than letting mixed versions share one queue.

### 9.2. Drain-based deployment workflow

Reference sequence when mixed-version compatibility is not guaranteed:

1. **Halt new work:** pause manager schedulers/triggers and stop producers from submitting new jobs to the old release.
2. **Drain:** monitor active `StepExecution`/chunks, in-flight requests/replies, unacked messages, and consumer lag; wait for quiescence within timeout policy. Never manually purge unprocessed messages.
3. **Snapshot state:** record artifact versions, configs, schemas, `JobRepository` states, and backlogs; prepare restart plans for any `FAILED`/`STOPPED` jobs.
4. **Stop old worker intake:** cleanly stop consumers after finishing/ACKing eligible in-flight tasks.
5. **Roll out verified changes:** apply planned schema migrations (if any), deploy compatible workers and manager, and verify DB/broker connectivity.
6. **Canary:** run one reconcilable test job/partition/chunk and verify requests/replies, `JobRepository` state, outputs, and traces.
7. **Re-enable load:** ramp schedulers/producers gradually while watching retries, DLQ, backlog, timeouts, and throughput.

If jobs cannot pause or drain immediately, use an explicit policy: let the old release finish, route the new release onto versioned queues, or validate cross-version restarts before cutting over. Avoid scheduling deployments solely around "low user traffic" hours when batch jobs run overnight.

### 9.3. Blue/green and versioned queues

When contracts change incompatibly, separate destinations provide isolation:

~~~text
Manager/Worker release A -> request.v1 / reply.v1
Manager/Worker release B -> request.v2 / reply.v2
~~~

Only one cohort should own each stream. Cut over schedulers/producers carefully, ensuring legacy requests finish on old workers or migrate cleanly. A new queue **does not automatically migrate** job metadata, item payloads, checkpoints, or side effects. Both cohorts must also avoid conflicting updates to shared business keys.

### 9.4. Rollback is more than swapping a Docker image

Rollbacks can fail when:

- Metadata or business DB schemas changed in ways the old binary cannot read.
- New messages remain in the broker that old workers cannot deserialize.
- New `ExecutionContext` entries contain types/keys unknown to the old release.
- Side effects (files/APIs/DBs) were already written under new semantics.

Rollback plans must identify the **point of no return**, any reverse migrations/conversions needed, how new messages are drained/quarantined, and a real restart test from live state.

## 10. Pre-release contract test matrix

Test two real artifacts (or production-like containers) against the same test broker and `JobRepository`. Never test unit DTOs in isolation alone.

| Scenario | Setup | Pass criteria |
|---|---|---|
| Same-version smoke | Manager A + Worker A | Dispatches work, receives replies, Step/Job finishes and reconciles |
| Mixed-version direction 1 | Manager A + Worker B | Accurate outcome or cleanly blocked by deployment gate with clear error |
| Mixed-version direction 2 | Manager B + Worker A | Accurate outcome or blocked by gate without misconsuming messages |
| Queued backlog | Queue old requests before rollout, then upgrade workers | Processed safely or isolated/quarantined per procedure |
| Legacy context | Create `StepExecution`/`ExecutionContext` on A, restart on B | Zero deserialization failures, gaps, or duplicates |
| DTO evolution | Payloads with optional fields, new enums, nulls, large numbers | Consumer handles properly or rejects cleanly without silent corruption |
| Duplicate/redelivery | Replay request after worker committed while reply/ACK was lost | Zero duplicate side effects |
| Worker crash | Kill test worker mid-transaction or before ACK/reply | Job detects failure and recovers/restarts cleanly |
| Manager crash | Stop manager while workers run or replies await | Consistent status; version-safe recovery |
| Reply misroute | Intentionally misconfigure reply destination/correlation in test | Times out/alerts clearly; never falsely marks `COMPLETED` |
| DB/broker outage | Sever test dependency, then restore | Bounded retries, alerts, and clean restart |
| Scale & resources | Scale workers within CPU/JDBC and queue budgets | Throughput/latency meet targets without bottlenecking metadata DB |

For every test case, record **producer version, consumer version, message type, schema revision, `JobRepository` revision, test input, output count, errors/rollbacks, and verdict**. Claiming "supports rolling upgrade A → B" requires testing every coexisting version pair plus queued backlog recovery.

### Output reconciliation matters more than `COMPLETED`

For a 1-million-transaction import batch:

- Reconcile transaction counts by business ID and unique key counts.
- Reconcile monetary totals by currency and expected filtered/skipped record counts.
- Confirm zero duplicate keys even when requests are replayed.
- Confirm `StepExecution`s finished and no orphaned executions sit in invalid `JobRepository` states.
- Verify external side effects (APIs, events, files) via idempotency keys or audit logs.

A job can still report `COMPLETED` even if a new worker altered filter logic and dropped records. Compatibility must be proven at **business semantics**.

## 11. Monitoring compatibility in production

To separate version-mismatch errors from resource bottlenecks, tag logs and metrics with **manager/worker release**, topology, job/step execution ID, partition/chunk identifier, and message correlation.

| Symptom | Hypothesis to check | Verification path |
|---|---|---|
| `ClassNotFoundException`, `InvalidTypeIdException`, deserialization errors | Class/type mapping/serializer mismatch | Compare dependencies and raw message metadata in test environment |
| Worker reports step not found | Mismatched worker step name or bean registry | Compare `stepName`, step bean names, and component scanning |
| Worker cannot find `StepExecution` | Wrong `JobRepository` or execution ID mismatch | Check datasource/schema/`JobExplorer` and execution IDs |
| Unreadable `ExecutionContext` | Changed serializer, object class, or key/type | Inspect legacy metadata and run cross-release restart tests |
| Manager hangs for replies after worker committed | Reply queue/routing/correlation, timeout, or lost ACK | Trace request → worker → reply, plus backlog/DLQ |
| Repeating messages in DLQ | Poison pill, version mismatch, or retry policy | Inspect root exception; halt infinite retries |
| Same item appears multiple times | Redelivery with non-idempotent writer | Reconcile business IDs and commit/ACK/reply timeline |
| Errors appear only when scaling workers | New replica on wrong release, or connection/CPU/DB overload | Inspect pod labels, queues, active JDBC/CPU/threads |

Distinguish **compatibility errors** from **saturation errors**:

- Deserialization failures or missing steps appearing immediately on a specific release pair point to config/schema mismatch.
- Timeouts scaling with worker count alongside rising JDBC pending/DB lock waits, CPU, or queue depth point to resource saturation.
- Both can co-occur: a poison pill looping endlessly also burns CPU and clogs queues.

High-signal alerts include deadline reply-miss rate, DLQ message count, long-running executions, per-version deserialization errors, retry/redelivery rate, stray-release workers, plus heap/GC, CPU, JDBC pool, broker lag, and queue depth.

## 12. Runbook when manager and worker become incompatible

When a mismatch surfaces mid-job:

1. **Throttle new intake** for the affected release; avoid pushing new partitions/chunks onto broken queues.
2. **Scope the blast radius:** which manager/worker releases, destinations, job/step execution IDs, and ACKed vs. DLQ messages are involved.
3. **Preserve evidence:** error logs, sanitized headers/payloads, broker metrics, metadata states, and release configs; never wipe queues or manually edit DB rows directly.
4. **Classify the fault:** serializer/DTO, worker step name, `ExecutionContext`, `JobRepository` schema, routing/reply, or resource exhaustion.
5. **Restore a compatible pair:** route messages to the right worker version, deploy a tested adapter, or drain and deploy a matching release pair together.
6. **Clear backlog safely:** replay messages only after verifying commit state and deduplication; quarantine poison messages and fix root causes.
7. **Restart properly:** use Spring Batch restart mechanisms, reconciling data and side effects before restoring full load.

Never "quick-fix" by purging request/reply queues, manually flipping jobs to `COMPLETED`, or forcing new consumers to ingest payloads they don't understand. Those shortcuts drop manager-tracked work or duplicate records after restarts.

## 13. Deployment practice scenario

**Context:** An app uses remote partitioning to import 8 million records. Manager release A and 6 release A workers share `JobRepository`. The team plans to roll out worker release B with a refactored reader that renames context keys from `minId/maxId` to `startInclusive/endExclusive`. Several `StepExecution`s are mid-run with requests still queued on the broker. The team wants to roll out worker B first, then manager B.

Build a plan around these questions:

1. How do renaming keys and changing upper-bound semantics impact old partitions, new partitions, and restarts?
2. If manager A keeps sending requests to worker B on the same queue, under what conditions are records skipped or duplicated?
3. Should worker B support **both old and new context keys** with explicit semantics, or should queues/releases be separated? When is a mixed rollout allowed versus requiring a drain?
4. Which tests must PASS before re-enabling the scheduler? Hints: A/A, A/B, B/A, B/B, restart A → B, duplicate delivery, broker backlog.
5. If B writes the new `ExecutionContext` and must later roll back to A, what must be proven before rerunning?
6. Which metrics and operational signals detect failures: unknown step, deserialization failure, request timeout, reply correlation, DB lock wait, duplicate business keys.

One viable solution is keeping a **backward-compatibility adapter for old context keys** inside worker B, explicitly versioning inclusive/exclusive bounds, and testing against legacy `JobRepository` entries and backlogs. If two-way compatibility cannot be guaranteed, pause new partitions, drain release A, and roll out release B in a controlled cutover before resuming new work. Base the final call on contract test results and recoverability of committed data.

## 14. Pre-production checklist

- [ ] Version matrix covers JDK, Spring Batch, Spring Integration, messaging adapters, converters, and DTO libraries on both sides.
- [ ] Topology (remote partitioning vs. remote chunking), message types, request/reply channels, headers, and correlation are documented.
- [ ] Workers register exact step names; partition `ExecutionContext` preserves keys, types, and semantics.
- [ ] `JobRepository` schema/serializers, permissions, and migrations are verified across coexisting releases.
- [ ] Tested A/A, B/B, and all permitted mixed-version pairs, including queued backlogs and cross-version restarts.
- [ ] Tested redeliveries, ACK/reply loss, poison messages, timeouts, bounded retries, and writer idempotency.
- [ ] Rollout/drain or blue/green/versioned-queue plan exists with a safe rollback boundary.
- [ ] Canary reconciles data and side effects, logs release/correlation metadata, and alerts on DLQ/reply timeouts.
- [ ] Benchmarked throughput, CPU/heap, JDBC connections, queue depth, and `JobRepository` load at target concurrency.
- [ ] Operations owners are assigned to open schedulers, pause intake, and trigger recovery runbooks.

## 15. Takeaways

**Manager and worker are compatible** when they parse each other's messages, locate the right executions, interpret data identically, update status, and recover cleanly from failures. In **remote partitioning**, pay special attention to `StepExecution`, `ExecutionContext`, and the shared `JobRepository`; in **remote chunking**, focus on item schemas, serialization, correlation, and idempotent writers. Matching dependency versions is a good start, yet real proof comes from **contract tests with two real artifacts, mid-run job states, and queued messages**. Only run rolling upgrades once every coexisting version pair is verified; otherwise, drain or isolate routing to protect batch correctness.
