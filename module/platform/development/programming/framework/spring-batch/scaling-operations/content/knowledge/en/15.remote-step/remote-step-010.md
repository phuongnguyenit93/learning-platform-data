# Version Compatibility When Using RemoteStep in Spring Batch

## 1. Why Are Versions Part of a Distributed Architecture?

In a job running inside one JVM, dependency mismatches usually surface early at compile time or application startup. With **Remote Step**, at least two processes can be built, deployed, and upgraded at different times: the **manager** orchestrating the job and the **worker** executing the step. Between them lie the message broker, serializers, the shared `JobRepository`, and business data.

Suppose the manager upgraded from Spring Batch 5.x to 6.x while some workers stayed on the old version. The new manager sends a request carrying `stepExecutionId` while the old worker expects `jobExecutionId` too; or the worker upgraded while the repository uses an old serializer/schema. The system can exhibit very different symptoms: messages failing to deserialize, `StepExecution` not found, workers silently doing nothing, jobs hanging on polling, or jobs restarting with wrong checkpoints.

Therefore, the question is not merely "do the library versions match?" but:

> **Do the manager, worker, transport, and metadata share one execution and recovery contract?**

This lesson **"Version Compatibility When Using RemoteStep"** belongs to the **Remote Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed patterns while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs per actual resources. Precisely these restart, scaling, and independent deployment requirements make version compatibility a **data-correctness requirement**, not just a dependency bump.

After this lesson, you will be able to:

- Identify when `RemoteStep` was introduced and avoid misapplying 6.x APIs to Spring Batch 5.x.
- Cross-check changes in `StepExecutionRequest`, `StepExecutionRequestHandler`, and `JobRepository` between 5.x and 6.x.
- Lock down a version matrix for Spring Batch, Spring Integration, Spring Framework/Boot, Java, broker drivers, and serializers.
- Verify compatibility of the **metadata database**, `ExecutionContext`, and in-flight jobs before rollout.
- Design a **drain -> migrate -> deploy -> verify** upgrade strategy with a clear rollback path.
- Build contract tests, fault-injection tests, and runbooks for version skew failures in remote execution.

**Scope:** primarily compares **Spring Batch 5.2.x** and **6.0.x**, highlighting core changes moving to the 6.x line. Within 6.x itself, 6.1 and later releases also change dependencies/APIs; always read migration notes and Javadocs for the **exact version** your project deploys.

## 2. The Most Important Milestone: `RemoteStep` Starts in 6.0

**`RemoteStep` is a class introduced in Spring Batch 6.0**, in the `org.springframework.batch.integration.remote` package. It represents a step in the manager's job, sends an execution request to a worker via Spring Integration, and **polls `JobRepository`** to detect when the worker step finishes.

Spring Batch 5.x already had other scaling mechanisms—notably **remote partitioning** and **remote chunking**—but did not have the 6.x `RemoteStep` API.

| Topic | Spring Batch 5.2.x | Spring Batch 6.0.x |
|---|---|---|
| `RemoteStep` | **Does not exist** (this `RemoteStep` API) | Available since `6.0.0` |
| Remote partitioning | Has manager/worker, multiple `StepExecution`s | Still available; API/config changed |
| `StepExecutionRequest` | Request carries step name, job execution ID, step execution ID | Streamlined request with step name and step execution ID |
| Worker handler | `setJobExplorer(...)` | `setJobRepository(...)` |
| `JobRepository` and `JobExplorer` | Usually two separate interfaces/beans | `JobRepository` **extends** `JobExplorer` |
| Default repository infrastructure in Java config | Usually assumed JDBC in traditional Batch config | **Has resourceless option**; must explicitly configure JDBC repository when sharing metadata |
| Primary Spring Framework / Integration | 6.x generation compatible with Batch 5.x | Spring Framework **7.0**, Spring Integration **7.0** in Batch 6.0 |
| How manager detects `RemoteStep` completion | Not applicable | Polls worker execution metadata in repository |

Do not infer that a worker built for **5.x remote partitioning** can automatically serve **6.x `RemoteStep`** just because both accept `StepExecutionRequest`. They differ in **architecture** (one remote step vs. multiple partitions), APIs, and metadata.

### Distinguishing Version Compatibility from Feature Compatibility

There are two independent questions:

1. **Does the API exist/compile?** For instance, `RemoteStep` only exists starting in Batch 6.0.
2. **Are the execution semantics the same?** One `RemoteStep` does not split N data regions. If a 5.x job previously created 32 partitions, replacing it with one `RemoteStep` can lose 31 parallel units even if compilation succeeds.

A valid migration must preserve the **business contract**: dataset slices, slice ownership, checkpoints, idempotency, and the meaning of "COMPLETED".

## 3. Compatibility Is a Multi-Dimensional Matrix

~~~mermaid
flowchart TB
    M[Manager image + Batch version] --> C[Request/response contract]
    W[Worker image + Batch version] --> C
    C --> B[(Message broker + converter)]
    M --> R[(Shared JobRepository)]
    W --> R
    R --> S[Metadata schema + ExecutionContext serialization]
    W --> D[(Business data / output)]
    M --> O[Job flow + restart policy]
    S --> O
    D --> O
~~~

| Layer to Lock | Example Contents | Risk on Mismatch |
|---|---|---|
| **Runtime** | Java, Spring Framework, Spring Boot | `NoClassDefFoundError`, bytecode errors, different annotations/auto-configuration |
| **Batch core** | `spring-batch-core` on a compatible line | Domain model, lifecycle, transaction, and API changes |
| **Batch Integration** | `spring-batch-integration` from matching release train/version | Mismatched handlers/partition builders/requests |
| **Spring Integration** | JMS/AMQP adapters, channels/DSL, and converters | Unable to send/receive messages or changed ACK semantics |
| **Wire format** | `StepExecutionRequest` DTO, headers, serializers, correlation | Worker fails to deserialize or resolves wrong execution |
| **Metadata** | Schema and `ExecutionContext`/`JobParameters` serializers | Unable to read checkpoints/parameters, optimistic locking, or restart errors |
| **Worker code** | `Step` bean names, readers/writers, and bean scope config | `StepLocator` misses step, processes wrong dataset |
| **Business** | Snapshots, writers, idempotency keys, business schemas | Duplicate/missing data even when `BatchStatus` looks valid |
| **Operations** | Queues, DLQs, timeouts, shutdown, deployment images | Wrong redelivery, rolling updates stall jobs or cause duplicate runs |

Default operational rule: **pin a tested dependency set**, keeping manager and worker on the same contract/version; never trust two major versions to exchange Java objects directly. If cross-major communication is required during a transition, build a **dedicated schema-backed bridge/adapter** and test it as an independent distributed system rather than relying on default Java serialization.

## 4. Actual APIs: `StepExecutionRequest` 5.x vs. 6.x

### 4.1. Execution Identifiers in the Request

In **Spring Batch 5.2.x**, the request constructor typically takes three arguments:

~~~java
// Spring Batch 5.2.x (remote partitioning)
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request = new StepExecutionRequest(
        "ordersWorker",
        120L,  // jobExecutionId
        451L   // stepExecutionId
);
~~~

In **Spring Batch 6.x**, the constructor uses the step name and `stepExecutionId`:

~~~java
// Spring Batch 6.x
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request = new StepExecutionRequest(
        "ordersWorker",
        451L   // stepExecutionId
);
~~~

`stepExecutionId` identifies the `StepExecution` stored in the metadata repository. The request carries only a **reference**, not the entire `ExecutionContext` or millions of records. The worker loads corresponding metadata from the repository to run.

**Never serialize a 5.x request onto a queue for a 6.x worker to read as if it were the same Java object.** Even when the class name matches, constructor/field layouts and serialization contracts can differ. Conversely, a 5.x worker expecting `jobExecutionId` may fail to understand a 6.x request.

### 4.2. Worker Handler Dependencies Also Changed

**Spring Batch 5.2.x**:

~~~java
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;

// Inside a @Configuration class with @Bean and dependencies:
@Bean
StepExecutionRequestHandler handler5(
        JobExplorer jobExplorer, StepLocator stepLocator) {
    StepExecutionRequestHandler handler =
            new StepExecutionRequestHandler();
    handler.setJobExplorer(jobExplorer);
    handler.setStepLocator(stepLocator);
    return handler;
}
~~~

**Spring Batch 6.x**:

~~~java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;

// Inside a @Configuration class with @Bean and dependencies:
@Bean
StepExecutionRequestHandler handler6(
        JobRepository jobRepository, StepLocator stepLocator) {
    StepExecutionRequestHandler handler =
            new StepExecutionRequestHandler();
    handler.setJobRepository(jobRepository);
    handler.setStepLocator(stepLocator);
    return handler;
}
~~~

These two snippets are **version-specific alternatives**; do not declare both in the same application. `StepLocator` must know the `Step` bean to invoke. The worker still needs `JobRepository` to persist statuses/chunk transactions even when the 5.x handler receives `JobExplorer` for lookup.

### 4.3. `RemoteStep` Configuration in the 6.x Branch

Example with worker step named `ordersWorker`:

~~~java
// Spring Batch 6.x, inside manager @Configuration class:
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.integration.core.MessagingTemplate;

@Bean
Step remoteOrdersStep(
        JobRepository repository, MessagingTemplate messagingTemplate) {
    return new RemoteStep(
            "remoteOrdersStep", // logical step in manager job
            "ordersWorker",     // worker step resolved by StepLocator
            repository,
            messagingTemplate);
}
~~~

This is an **illustrative API snippet**. To actually run, `MessagingTemplate` must attach to a channel/outbound adapter sending requests to the broker, and the worker needs an inbound flow plus the shared metadata repository. Do not declare `RemoteStep` assuming it automatically connects to RabbitMQ/JMS.

### 4.4. Easy-to-Miss Import Changes During Upgrade

Spring Batch 6 reorganized some classes/packages; for example, `Step` in `org.springframework.batch.core.step.Step` and `RepeatStatus` used in tasklets in `org.springframework.batch.infrastructure.repeat.RepeatStatus`. Do not bulk-rewrite imports by guesswork: configure the exact dependency version, recompile manager and worker individually, and verify APIs against matching Javadocs.

Especially, never declare a project "6.x compatible" solely because the handler and `RemoteStep` compile. Readers/writers, step builders, transaction managers, batch metadata serializers, and listeners must also behave properly when jobs **fail and restart**.

## 5. Configuring `JobRepository` in 6.x: Avoiding a Major Pitfall

Starting in Spring Batch 6.0, default infrastructure can use **`ResourcelessJobRepository`** rather than assuming a JDBC repository by default. That works nicely for simple jobs needing no persisted metadata, but **cannot support manager and worker across two JVMs looking up shared `StepExecution`s and checkpoints**.

If the manager believes it is using a JDBC repository while the worker actually uses a non-persistent repository, sending requests may succeed while the worker fails to load the execution or the manager polls forever without seeing completion.

### 5.1. Intentional JDBC Configuration Example in 6.x

When configuring batch infrastructure manually, Spring Batch 6 provides a dedicated annotation for JDBC stores:

~~~java
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.configuration.annotation.EnableJdbcJobRepository;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableBatchProcessing
@EnableJdbcJobRepository(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTransactionManager")
public class JdbcMetadataConfiguration {
    // Must provide a DataSource bean named batchDataSource
    // and a transaction manager bean named batchTransactionManager.
    // This is not a standalone runnable configuration.
}
~~~

**Spring Boot note:** an app using auto-configuration may already provide a proper JDBC `JobRepository`; **do not mechanically add the annotations above** if they create duplicate beans or disable Boot auto-configuration. Before deployment, **verify the actual `JobRepository` implementation**, datasource, schema/table prefix, and permissions on both manager and worker.

### 5.2. Never Configure Two Different Metadata Repositories

~~~text
RIGHT:
Manager pool ─┐
              ├─> shared metadata DB/schema (JDBC JobRepository)
Worker pool ──┘

WRONG:
Manager ──> metadata DB A
Worker  ──> metadata DB B / ResourcelessJobRepository
~~~

Each process can maintain **its own connection pool**, yet both must point to the exact same metadata store. Across environments/tenants, enforce isolation via explicit DB/schema/prefixes and controlled routing; never deliver an environment-A request to a worker seeing only environment-B metadata.

### 5.3. Checking Schemas and Serializers

JDBC tables typically include `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and context/parameter tables. Migrating across versions may require **DDL and data conversions**. Never invent column names or guess SQL scripts; grab official migration scripts for your exact database/version from Spring Batch and test on a **copy of production-like data**.

Beyond DDL, verify:

- Can old `JobParameters` be read post-upgrade, especially custom types/converters?
- Can old `ExecutionContext`s deserialize, especially if holding custom Java classes?
- Do `ItemStream` names and checkpoint keys remain unchanged?
- Did job/step names or identifying parameters change?
- Do optimistic locking/version columns and transaction isolation still behave properly?
- Does restarting a `JobInstance` that failed **before the upgrade** produce accurate results?

**Never run `UPDATE STATUS='COMPLETED'` directly on metadata to "unstick" a job** after migration. If an old worker is still running or side effects are inconsistent, manual status edits compromise correctness and break restarts.

## 6. Dependency Alignment: Never Mix Release Trains

A Spring Boot app typically manages versions via a **BOM/parent or dependency management**. With separate manager and worker apps, both should share a CI-tested **version catalog/lockfile** rather than letting each pick different Spring Integration/Batch versions independently.

| Dependency Set | Typical Compatibility Direction | What to Verify |
|---|---|---|
| Spring Batch **5.2.x** | Spring Framework 6.x, Spring Integration 6.x, compatible Spring Boot 3.x ecosystem | Check the exact Boot version's BOM; never force Framework 7 onto Batch 5 |
| Spring Batch **6.0.x** | Spring Framework 7.0, Spring Integration 7.0, compatible Spring Boot 4.x ecosystem | Check BOM, patch releases, JDK, and integration adapters |
| Spring Batch **6.1.x** | Dependencies updated further in the 6.1 line | Check 6.1 release notes/migration guide; never assume 6.0 and 6.1 BOMs are interchangeable |

Many apps also use Spring AMQP/JMS/Kafka, Jackson, JDBC drivers, and monitoring libraries. A major change can allow an app to **boot cleanly** while converters or serializers fail to read queued backlog messages. Inspect the **full dependency tree and runtime image**, not just `spring-batch-core`.

### Java and Jakarta

Spring Framework 6 and 7 both target the **Java 17+** ecosystem, though certain modules may require newer JDKs or specific build settings. Pin the target JDK via BOM/documentation and run the same JDK across CI, manager, and workers.

For JMS in the modern Spring ecosystem, APIs use the `jakarta.jms` package instead of `javax.jms`. Meanwhile, `javax.sql.DataSource` remains the JDBC interface in Java SE. Those are two different namespaces:

~~~java
import jakarta.jms.ConnectionFactory; // JMS in modern Spring Integration
import javax.sql.DataSource;          // Java SE JDBC DataSource
~~~

Never run a blind `javax.` -> `jakarta.` find-and-replace across all source files. Verify actual classes, JDK, and client adapter versions; wrong imports can let the manager compile while the worker fails to start.

### Serializer Impact

Spring Batch 6.0 supports Jackson 3 and updates related JSON components. That does not guarantee **legacy `ExecutionContext`s, custom JSON objects, or broker Java serialization** remain automatically compatible. If your project customizes mappers/serializers, test reading back data **written by the old version**, not just round-tripping within the new version.

## 7. Wire Protocol: Govern the Contract Before Upgrading Services One by One

In distributed systems, messages on a broker can outlive a pod or a deployment. A request written by version A can land on a version-B consumer mid-rollout.

### 7.1. Distinguishing Framework Internal Messages from Application Envelopes

`StepExecutionRequest` is a DTO defined by the Spring Batch Integration API, not a **long-term cross-major-version JSON protocol**. `StepExecutionRequestHandler.handle(...)` expects a valid object matching its version.

If your application needs a stable contract across upgrades, wrap it in an **application-defined versioned envelope**:

~~~json
{
  "contractVersion": 2,
  "requestId": "remote-step-901-1",
  "jobExecutionId": 120,
  "stepExecutionId": 901,
  "workerStepName": "ordersWorker",
  "businessKey": "orders/2026-11-26/v1"
}
~~~

This is an **illustrative application-owned format**, **not Spring Batch's default JSON payload**. If choosing this approach, write adapters:

~~~text
Manager:
  StepExecution persisted
  -> map to versioned envelope
  -> publish to matching queue

Worker:
  receive envelope + validate version/schema/ACL
  -> look up metadata in JobRepository
  -> construct StepExecutionRequest for the worker's own version
  -> StepExecutionRequestHandler.handle(...)
  -> update metadata per lifecycle
~~~

Never let `businessKey` or `workerStepName` from untrusted messages open arbitrary files or invoke arbitrary beans. Workers should enforce an allowlist of step names, validated input data, and least-privilege broker permissions.

### 7.2. What Does the Protocol Need?

| Field | Role | Note |
|---|---|---|
| `contractVersion` | Check message comprehension | Reject/quarantine unsupported versions |
| `requestId` | Track and handle duplicate deliveries | Does not replace `stepExecutionId` as execution ID |
| `jobExecutionId` | Correlation when used by app | Can be fetched from metadata; differs from 6.x request constructor |
| `stepExecutionId` | Reference key to actual execution | Must exist in shared repository |
| `workerStepName` | Select target worker step | Accept registered names only |
| `businessKey` | Idempotency / source snapshot | Does not replace `ExecutionContext` and job parameters |

Even if an envelope includes an extra `jobExecutionId` field, the 6.x handler **does not take a three-argument constructor because of it**. The adapter validates the extra field and constructs the version-appropriate 6.x request.

### 7.3. Deployment Choices

**One queue per major contract:** for example, separate v5 and v6 queues with isolated consumer groups. This is simple and usually safest when backward compatibility is unnecessary.

**Adapter/bridge:** a dedicated service reads old messages, validates schemas, looks up metadata, and emits new requests. Test idempotency, delivery semantics, failure/restart, and support scope; no bridge is "free".

**Drain then switch:** pause new job launches, let the old queue empty, inspect unacked/DLQ messages, finish/reconcile active executions, then upgrade both manager and workers. For batch workloads with maintenance windows, this is usually easiest to prove correct.

Never share one queue holding both 5.x and 6.x serialized Java objects expecting `MessageConverter` to distinguish them safely by Java class name.

## 8. Response Handling and Version Compatibility

The worker handler can return `StepExecution`. Yet **`RemoteStep` 6.x uses `JobRepository` polling** to detect completion, without necessarily needing a reply queue.

Remote partitioning can use **reply aggregation**: the manager must receive outcomes for N partitions and reconcile them against expected `StepExecution`s. If pre-upgrade jobs used N partition replies while a redesigned flow uses one polling `RemoteStep`, that is no longer the same response contract.

| Aspect | 5.x Manager/Worker Remote Partitioning | 6.x `RemoteStep` |
|---|---|---|
| Work unit | One `StepExecution` per partition | One remote worker step execution per logical step |
| Request | Usually one request per partition | Request for the remote step |
| Result | Reply aggregation or configured metadata tracking | Polls metadata repository |
| Correlation | Job/step execution ID + partition identity | Exact step execution ID; references job via repository |
| When a reply is lost | Manager may miss one result even if worker finished | Reply is not required; checks repository |
| On manager restart | Keep created partition set; never count old replies as new partitions | Track exact execution; never dispatch blindly while old worker runs |

**Commonly misunderstood scenario:** a `COMPLETED` message from an old worker cannot mark a new `StepExecution` complete simply because `stepName` matches. Correlation must bind to **exact job/step execution identity**, especially after restarts.

## 9. Migration 5.x -> 6.x: Bumping APIs Is Not Enough

### 9.1. Define Architectural Goals First

| Current System | Desired State | Approach |
|---|---|---|
| Local step on 5.x | Run **one step** on a 6.x worker | Redesign using 6.x `RemoteStep` and request transport |
| 5.x remote partitioning (32 partitions) | Keep 32 parallel work units | Upgrade **remote partitioning** compatibly; do not replace with one `RemoteStep` |
| 5.x remote chunking | Manager keeps reading, workers process chunks | Upgrade remote chunking with chunk contracts; do not convert to step requests |
| Legacy failed job needing post-upgrade restart | Preserve checkpoints and accurate side effects | Test schema, serialization, and restarts from legacy metadata |
| Manager/worker running mismatched major versions for hours | No lost or duplicate work | Drain, separate queues, or build a tested bridge; never mix directly |

Some teams "upgrade both apps to 6" while forgetting that `JobRepository` or business schemas remain on an older DB; that is a **metadata compatibility** failure, not a classpath error.

### 9.2. Safe Upgrade Sequence

~~~mermaid
flowchart TD
    A[Inventory: images, dependencies, jobs, queues] --> B[Snapshot DB + metadata + manifests]
    B --> C[Contract + migration rehearsal on staging]
    C --> D{Restart of legacy data passes?}
    D -->|No| E[Fix serializer/DDL/step config]
    E --> C
    D -->|Yes| F[Stop accepting new jobs]
    F --> G[Drain old queues and workers]
    G --> H[Reconcile executions still STARTED]
    H --> I[Migrate metadata per docs]
    I --> J[Deploy compatible workers + manager]
    J --> K[End-to-end smoke test, failure/restart]
    K --> L{Meets criteria?}
    L -->|Yes| M[Re-enable scheduler and monitor]
    L -->|No| N[Contain, roll back per plan]
~~~

Walkthrough:

1. **Inventory:** record exact Batch, Integration, Boot, Framework, Java, driver, broker adapter, serializer versions, queue names, and active job states.
2. **Backup:** back up metadata DB and manifests/inputs; DB snapshot timing must align with write quiescence.
3. **Rehearsal:** clone DB/queue inputs into staging; run both happy paths and restarts of jobs that failed on the old version.
4. **Quiesce:** pause schedulers/APIs creating new jobs, wait for manager and workers to finish, and stop consumers from taking new requests.
5. **Drain:** inspect pending, unacked, and DLQ counts; do not rely solely on queue depth being 0.
6. **Migrate:** execute DDL and serializer/context conversions per official migration guides, with before/after checks.
7. **Deploy:** start workers sharing the contract, verify readiness, then activate compatible managers/schedulers.
8. **Verify:** launch a test job with immutable input; reconcile metadata and outputs, inject a mid-chunk failure, and restart.
9. **Observe:** monitor queue age, handler errors, `JobRepository` latency, duplicate processing, and business reconciliation.

**Never upgrade multiple components simultaneously if you cannot isolate rollback causes.** You can roll out in phases, provided each phase keeps manager/worker/metadata contracts synchronized and verified; never "rolling-update" across two incompatible major versions as if merely swapping pods.

## 10. Rollouts, Rollbacks, and In-Flight Jobs

### 10.1. Why Can a Simple Rolling Deployment Be Unsafe?

Suppose a queue holds 1,000 version-5.x requests while worker deployment rolls gradually to 6.x:

~~~text
T0: 5.x manager publishes v5 requests
T1: queue holds 1,000 v5 requests
T2: 30% of worker pods are now 6.x
T3: broker delivers a v5 request to a 6.x pod
T4: converter/handler fails to understand payload or metadata mismatches
T5: message is retried / routed to DLQ / redelivered
~~~

Failures appear "random" depending on which consumer the broker picks. Trying to patch around it with infinite retries drives up queue age and hangs jobs while old workers still process other executions.

### 10.2. Does Blue/Green Need Two Metadata DBs?

Blue/green can use **two separate queues/consumer groups** and version-specific routing. However, if managers and workers across both lanes read/write **one metadata DB with incompatible schemas**, risk remains. If splitting the metadata DB into two instances, manage `JobInstance`/`JobExecution` boundaries completely separately and never cross-send requests to the wrong store.

A safe approach for major migrations:

- **Blue**: 5.x manager + workers, v5 queue, metadata on current schema; stop accepting new jobs when ready.
- **Green**: 6.x manager + workers, v6 queue, migrated metadata or isolated environment, running only explicitly routed jobs.
- Cut over only after reconciling legacy jobs, confirming zero unknown-status requests remain, and verifying restart strategy.

Never treat a lagging database replica as an equivalent metadata repository: a worker writing status elsewhere prevents the manager from polling the right execution.

### 10.3. Rollbacks May Require DB Recovery

Rolling back a 6.x image to 5.x **does not necessarily** revert the whole system if metadata schemas or serializers were upgraded and new workers already wrote to them. A real rollback plan must answer:

- Is the DDL migration reversible? If not, how will backups restore?
- Did any new jobs run against 6.x metadata? How will their outputs reconcile before restoring?
- Are new `StepExecutionRequest`s sitting in queues? How will they be drained/quarantined?
- Are 6.x workers still running and writing side effects?
- Do new `ExecutionContext` rows contain classes/formats unreadable by 5.x?

**Never restore the metadata DB in isolation while the business DB/outputs changed without a reconciliation plan.** Metadata and business results must reconcile by idempotency key/snapshot.

## 11. Retry/Restart Across Version Changes

Never assume an in-flight job can restart across major versions without testing. Spring Batch identifies a `JobInstance` by **job name + identifying `JobParameters`**, while reader progress can reside in `StepExecutionContext`.

A safe restart requires:

1. **Job/step/partition names** unchanged unless intentional; renaming can cause the framework to treat it as a different execution.
2. **Identifying `JobParameters`** preserved to reference the exact legacy instance.
3. Legacy `ExecutionContext` deserializable and understood accurately by the new reader.
4. `ItemStream` names, checkpoint keys, and sort order carrying identical semantics.
5. Dataset/snapshot unchanged or explicitly versioned.
6. Writers/side effects idempotent, even if old chunks committed before metadata updated.
7. No old worker still holding the execution when the new manager begins dispatching.

### Example: Renaming an `ItemStream` Breaks Checkpoints

~~~java
// Old version:
new JdbcCursorItemReaderBuilder<Long>()
        .name("ordersReaderV1")
        // ...
        .build();

// New version arbitrarily changes name:
new JdbcCursorItemReaderBuilder<Long>()
        .name("ordersReaderV2")
        // ...
        .build();
~~~

Even when requests/handlers are compatible, the new reader will miss checkpoint keys stored under the old prefix. If the step already committed 200,000 records, restarting from scratch risks reprocessing or duplicate side effects. Thus **migration tests must include mid-run failures and restarts**, not just clean happy-path runs.

### Duplicate Dispatch During Version Transitions

A message delivered by the broker to worker A may be redelivered to worker B after an ACK timeout. If worker A has not fully stopped, both can trigger business side effects concurrently. Upgrading versions does not eliminate this problem.

At minimum, enforce one active execution per worker unless thread safety is proven, use business idempotency keys, database transactions/unique constraints, and leases/fencing when managing exclusive long-lived resources. `JobRepository` tracks lifecycle but does not replace an end-to-end exactly-once strategy across broker, database, and external APIs.

## 12. Security and Message Converter Compatibility

A common migration failure is not a wrong constructor, but **deserializing the wrong object type** or enabling overly broad deserialization allowlists. On shared brokers, that is also a security vulnerability.

### Practical Rules

- Pin **content type/schema/version** in message headers and payloads, rather than trusting arbitrary Java class names declared by senders.
- Avoid Java native serialization from untrusted sources whenever alternatives exist.
- If using JSON, adopt an application DTO envelope with an explicit field allowlist rather than unrestricted polymorphic deserialization.
- Validate `stepName` against an **allowlist** of worker steps authorized for that deployment.
- Authenticate broker publishers; only authorized managers may publish requests.
- Use TLS, secret rotation, dedicated service accounts, and strict environment/tenant routing.
- Never dump raw `ExecutionContext`, tokens, or sensitive data into DLQs/error logs.
- Enforce payload size caps, schema validation, retry limits, and DLQs for poison messages.

**Never treat a DLQ as an indefinite holding bin without controlled replay procedures.** When replaying legacy messages post-deployment, know their contract/version, job/step execution identity, and which side effects already occurred.

## 13. Common Incompatibility Error Matrix

| Symptom | Likely Cause / Version Skew | Investigation and Remediation |
|---|---|---|
| `NoClassDefFoundError` / `NoSuchMethodError` | Mixed Batch/Integration/Framework libraries | Print dependency tree and image SBOM; align BOM |
| `RemoteStep` class missing | Project still on Batch 5.x | Upgrade full stack or keep remote partitioning |
| `setJobExplorer` fails to compile | Using 6.x handler | Switch to `setJobRepository` and matching repository |
| `setJobRepository` fails to compile | Using 5.x handler | Configure `JobExplorer` per 5.x API |
| Wrong argument count on `StepExecutionRequest` | Mixing 5.x and 6.x code | Align with Javadocs for exact major version |
| Worker fails to deserialize request | Divergent Java serializer/schema | Quarantine message, align wire contract, test reading old payloads |
| Worker cannot find `StepExecution` | Wrong ID, different DB/schema, resourceless repo | Verify actual repository, schema/table prefix, and request identity |
| Manager polls `STARTED` forever | Worker not running, writing different DB, converter error, metadata commit failure | Check queues, handler, `JobRepository`, worker logs |
| `OptimisticLockingFailureException` | Multiple updaters mutating execution or race | Identify duplicate dispatch/old worker; never edit version column manually |
| `ExecutionContext` deserialization error | Custom object/serializer version drift | Migrate/test legacy context data; stabilize classes/schemas |
| Restart reprocesses many items | Renamed reader, changed input, sorting/checkpoint drift | Preserve `ItemStream` keys and snapshots; reconcile data |
| 6.x job created but absent from DB | Using resourceless repository or wrong DB | Enable JDBC repository; verify schema permissions |
| Late reply counted as new execution | Correlated by `stepName` instead of ID | Match exact job/step execution IDs and attempts |
| More workers lower throughput | Overloaded DB pool/metadata/broker | Measure active/pending connections, queue age, lock wait, partition skew |

Never treat every error by raising retry counts. **Schema/version incompatibility** errors are usually **permanent** for a given message; infinite retries only cause loops and delay recovery.

## 14. Two-Way Compatibility Testing

A solid CI pipeline for a manager/worker system can include:

~~~text
1. Static/API checks
   -> Compile manager/worker against locked BOM.
   -> Diff dependency graphs and JDK base images.

2. Contract tests
   -> Producer emits a valid request.
   -> Consumer deserializes and validates exact stepExecutionId.
   -> Verify rejection when contractVersion is unsupported.

3. Metadata compatibility tests
   -> Create job/step executions on legacy DB version.
   -> Attempt reads with new code post-migration.
   -> Verify StepExecutionContext and JobParameters.

4. End-to-end
   -> Manager runs Job, publishes request to broker.
   -> Worker looks up StepExecution, processes, updates repository.
   -> Manager detects COMPLETED via polling.

5. Fault injection
   -> Kill worker mid-chunk / before ACK.
   -> Kill manager while worker continues.
   -> Drop broker connection, drop metadata DB connection.
   -> Verify retries, restarts, and idempotency.

6. Upgrade rehearsal
   -> Emit requests on old version then drain.
   -> Upgrade manager + worker + metadata on staging.
   -> Restart legacy failed jobs and reconcile outputs.
~~~

### 14.1. Contract Test for an Application-Owned Envelope

If defining a versioned envelope, workers should **reject unknown versions before dispatching**. Java 17 example:

~~~java
public record RemoteWorkEnvelope(
        int contractVersion,
        String workerStepName,
        long stepExecutionId,
        String requestId) {
}

public final class RequestContractValidator {
    private static final int SUPPORTED_VERSION = 2;

    public void validate(RemoteWorkEnvelope request) {
        if (request.contractVersion() != SUPPORTED_VERSION) {
            throw new IllegalArgumentException("Unsupported contractVersion");
        }
        if (!"ordersWorker".equals(request.workerStepName())) {
            throw new IllegalArgumentException("Unknown worker step");
        }
        if (request.stepExecutionId() <= 0 ||
                request.requestId() == null ||
                request.requestId().isBlank()) {
            throw new IllegalArgumentException("Invalid request identity");
        }
    }
}
~~~

**This is illustrative application code, not a Spring Batch request class.** Only after validation does a 6.x worker adapter construct `new StepExecutionRequest(workerStepName, stepExecutionId)` and call `StepExecutionRequestHandler`. In production, also authenticate publishers, confirm the execution belongs to the expected job/tenant, and never treat an unreconciled duplicate as a brand-new execution.

### 14.2. Testing Message Send/Receive Through a Real Broker

Unit tests calling `handler.handle(...)` directly **do not prove** message converters work, ACK/redelivery is safe, or workers share the right repository. Run two real processes/containers against a test broker and test DB; verify requests stay unacked on worker kill, invalid-contract messages hit the DLQ, and logs trace the exact execution.

### 14.3. Testing Restarts from Legacy Data

An essential test to include:

1. Have **5.x** create a `JobInstance` with fixed identifying `JobParameters`.
2. Let a worker process several chunks, commit checkpoints, and fail intentionally.
3. Copy metadata and business data to staging, apply 6.x migrations.
4. Have **6.x** attempt restarting that exact job instance if the migration path supports it; do not mint a new `run.id`.
5. Compare **business key sets** rather than just `readCount`, checking for zero duplicates or gaps.
6. Verify already-`COMPLETED` jobs/steps do not re-execute unexpectedly.

If cross-major restarts cannot be guaranteed with existing readers/serializers, one rollout option is **finishing legacy jobs on the legacy stack** and routing only new jobs to the new stack. Document that decision in the migration plan rather than leaving it to luck.

## 15. Observability During Multi-Version Deployments

When failures appear on certain pods but not others, attach versions and contracts to logs/metrics:

| Field | Reason |
|---|---|
| `managerImageDigest`, `workerImageDigest` | Know exact build sending/receiving |
| `springBatchVersion` / `springIntegrationVersion` | Detect version skew |
| `contractVersion` / `serializerName` | Debug deserialization and routing |
| `jobExecutionId`, `stepExecutionId` | Correlate actual executions |
| `workerStepName` | Verify `StepLocator` |
| `requestId`, `messageId`, `redelivered` | Distinguish retries and duplicate deliveries |
| `BatchStatus` / `ExitStatus` | Lifecycle outcome, not just broker ACK |
| `queueAge`, `DLQCount`, `handlerErrors` | Measure poison message impact |
| `repositoryLatency`, `dbPoolPending` | Detect metadata bottlenecks |

### Alerts to Enable

- One queue consumed simultaneously by **two major versions not declared compatible**.
- Spike in deserialization errors or DLQ counts right after deployment.
- New `StepExecution` stuck `STARTED` past SLA while requests remain unprocessed in queue.
- Failure to read pre-upgrade metadata/contexts.
- Duplicate `stepExecutionId` processed concurrently by two worker instances.
- Written business key count diverging from expected input set.

**Never log raw serializer payloads containing secrets.** For version errors, log schema/contract version, hashed request ID, step execution ID, and failure class sufficient for diagnosis.

## 16. Runbook When Suspecting Version Skew

### Step 1 — Stop Expanding the Blast Radius

Pause schedulers/producers emitting new requests if failure rates spike; keep queues, DLQs, and logs intact for forensics. Never bulk-purge messages or crank retries to infinity.

### Step 2 — Snapshot Component Inventory

Capture image digests, Batch/Integration/Boot versions, JDK, broker adapters, and converters across manager and all workers. Check whether old pods linger from a rolling update.

### Step 3 — Reconcile the Contract

For a failing message, determine its contract version and `stepExecutionId`. Compare the request schema against the worker's constructors/handlers. Isolate whether failure occurred in the converter, `StepLocator`, metadata lookup, or business step.

### Step 4 — Verify the Metadata Store

Verify manager and worker share the exact same real JDBC `JobRepository`—matching DB/schema/prefix and datasource credentials. If 6.x accidentally fell back to `ResourcelessJobRepository`, fix configuration before replaying.

### Step 5 — Reconcile Executions and Side Effects

From `jobExecutionId`/`stepExecutionId`, check `STARTED`, `COMPLETED`, `FAILED`, checkpoints, living workers, and business outputs. **Never replay** if an old worker might still be executing.

### Step 6 — Choose a Recovery Path

- Message version mismatch with unstarted execution: deploy compatible consumer or transform via tested bridge, then replay under control.
- Unreadable metadata/context: use migration/restore rehearsals rather than manually editing raw serialized columns.
- Execution committed output but lost ACK: apply idempotency and reconciliation before allowing reprocessing.
- In-flight job cannot restart on new stack: consider finishing on legacy stack or a reviewed data-reconciliation/compensation plan.

### Step 7 — Resume Traffic Under Supervision

Run a smoke-test job, inspect queues, metadata, business outputs, and version logs. Gradually reopen scheduler/worker traffic. Document migration/rollback lessons to avoid repeating the incident on the next deployment.

## 17. Pre-Production Compatibility Checklist

- [ ] Explicitly identified Spring Batch major/minor/patch versions for manager and workers.
- [ ] `RemoteStep` used only on Spring Batch **6.0+**; never mixed with 5.x remote partitioning.
- [ ] `StepExecutionRequest` constructors and `StepExecutionRequestHandler` setters match the version.
- [ ] Spring Batch, Integration, Framework, Boot, Java, JMS/AMQP, and Jackson align on one tested BOM.
- [ ] No old worker consumes incompatible new requests during rolling updates.
- [ ] A **shared, persistent JDBC `JobRepository`** is configured for remote execution; not accidentally resourceless.
- [ ] Metadata schemas, table prefixes, serializers, and custom `ExecutionContext`s tested against legacy data.
- [ ] Wire contract is versioned or queues are clearly separated; no reliance on cross-major Java serialization.
- [ ] Workers only run registered/authorized step names.
- [ ] Schema-invalid messages route to an alerted DLQ without infinite retries.
- [ ] Plans exist for queue draining, manager/worker quiescence, metadata backup, and restore.
- [ ] Tested restarting legacy failed jobs post-migration or agreed to finish them on the old stack.
- [ ] Job, step, `ItemStream`, and partition names are not changed arbitrarily.
- [ ] Outputs/side effects are idempotent with stable input snapshots/cutoffs.
- [ ] Runbooks exist for lost ACKs, duplicate requests, manager/worker crashes, and metadata outages.
- [ ] Measured CPU, queue age, DB pool pending, metadata polling/commits, and business correctness.

## 18. Hands-On Exercises

### Exercise 1 — Classifying 5.x and 6.x APIs

Given snippets using `new StepExecutionRequest("worker", 10L, 20L)`, `setJobExplorer(...)`, `setJobRepository(...)`, and `new RemoteStep(...)`: classify which belong to Spring Batch 5.x vs. 6.x. Rewrite the handler configuration accurately for both major versions and explain why a bean config cannot simply be copy-pasted from 5.x to 6.x.

### Exercise 2 — Designing a Compatibility Matrix

A system has a Batch 6.0 manager, two Batch 6.0 workers, and one Batch 5.2 worker on the same request queue. Identify failing pairs and propose at least two rollout strategies preventing the 5.2 worker from consuming 6.0 requests. Specify when draining, queue separation, or bridging is required.

### Exercise 3 — Detecting the Wrong Repository

Simulate a manager pointing to metadata DB A while the worker points to DB B or a non-persistent repository. Observe why manager polling never sees completion. Add a startup check/health check verifying repository type and DB routing info **without leaking secrets**.

### Exercise 4 — Reading Legacy Checkpoints

Use a reader with `.name("ordersReaderV1")`, fail a job after a few chunks, then rename it to `ordersReaderV2` in a new build. Test restart and design a way to preserve/migrate checkpoint keys. Explain why a passing fresh-job test does not prove compatibility.

### Exercise 5 — Upgrading Without Losing Partitions

A 5.x remote partitioning job has 24 partitions. Design an upgrade to 6.x keeping 24 child `StepExecution`s and unchanged input boundaries. Compare with replacing it with one `RemoteStep` and explain throughput/restart differences.

### Exercise 6 — Post-Deployment Fault Injection

Have a 6.x worker complete business work and lose its ACK; the broker redelivers the request while the old pod may still live. Test detecting duplicate execution of the same execution, idempotent outputs, leases/fencing where needed, and logging `managerVersion`/`workerVersion`/`stepExecutionId` for reconciliation.

### Self-Check Questions

1. Which Spring Batch version introduced `RemoteStep`?
2. Why can Spring Batch 6's non-persistent default `JobRepository` become a trap in remote execution?
3. What is the main difference between `StepExecutionRequest` in 5.2.x and 6.x?
4. Why must Spring Batch and Spring Integration be managed on the same release train?
5. How can a queued request outlive a worker deployment?
6. Why is rolling back an image insufficient if metadata schemas/serializers were upgraded?
7. How do you prove a failed 5.x job can restart on a 6.x stack without misprocessing data?
8. Why do adding worker pods and upgrading library versions not automatically create extra partitions?

## 19. Official Versioned References

- [Spring Batch 6.0 — What's New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html): remote step, default repository, `JobRepository`/`JobExplorer`, and dependency upgrades.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): `RemoteStep` and remote partitioning.
- [Spring Batch API — RemoteStep](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html): constructors and polling.
- [Spring Batch 5.2 API — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): constructor with `jobExecutionId`.
- [Spring Batch 6.0 API — StepExecutionRequest](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): constructor needing only `stepExecutionId`.
- [Spring Batch 5.2 API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): `setJobExplorer`.
- [Spring Batch 6.0 API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): `setJobRepository`.
- [Spring Batch — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html): schemas, optimistic locking, and migrations.

Versioned docs verify the **exact APIs of the version you run**. When using Spring Batch 6.1 or newer, consult that branch's release notes rather than treating 6.0 examples as the full list of changes.

## 20. Summary

**Version compatibility when using `RemoteStep`** is not merely matching version numbers of two libraries. It is alignment across **manager/worker APIs, request schemas, serializers, Spring Integration infrastructure, metadata repositories, checkpoints, and restart rules**. `RemoteStep` arrived in Spring Batch 6.0 and uses repository polling; Spring Batch 5.x uses other distributed patterns like remote partitioning, with different request and handler APIs.

In production, the safe strategy is **pinning dependencies, sharing a persistent JDBC `JobRepository`, versioning or isolating queues, draining before major switches, rehearsing migrations, and testing restarts on legacy data**. Only reopen traffic once manager, worker, broker, metadata, and business results are verified in sync. That is how you upgrade Spring Batch without sacrificing recoverability or data correctness.
