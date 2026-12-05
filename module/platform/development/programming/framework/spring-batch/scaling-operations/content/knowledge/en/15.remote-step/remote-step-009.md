# Handling Remote Worker Responses in Spring Batch

## 1. When a Worker Reports "Done", What Does the Manager Actually Know?

Suppose an end-of-day job has a `renderStatementWorker` step offloaded to a worker service. The manager sent the execution request over a message broker. The worker generated the report file and updated metadata. Immediately afterward, however, the broker connection dropped, so the manager saw no response on the reply queue.

This situation raises three very different questions:

1. **Did the worker finish the business work?**
2. **Did Spring Batch persist the corresponding `StepExecution` status?**
3. **Did a response/reply message reach the manager?**

The three answers do not necessarily match. A broker `ACK` only confirms delivery per the transport contract; a `StepExecution` Java object returned by the handler may not have been sent across the network; an existing output file does not prove batch metadata recorded `COMPLETED`.

This lesson **"Handling Remote Worker Responses"** belongs to the **Remote Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed patterns; therefore, handling remote results must pair with thread safety, retry/restart, bottleneck measurement, and resource-aware job operations.

After this lesson, you will be able to:

- Distinguish **handler return values**, **reply messages**, **`StepExecution` metadata**, and **broker acknowledgments**.
- Explain why **`RemoteStep` in Spring Batch 6.x** detects completion by **polling `JobRepository`**, whereas remote partitioning may use reply aggregation.
- Read `BatchStatus` and `ExitStatus` without confusing technical status with business outcomes.
- Design correlation, timeouts, duplicate handling, late replies, dead-lettering, and reconciliation before restarts.
- Determine the right actions when a worker dies, messages are lost, or the manager restarts.
- Define metrics/runbooks to scale workers while preserving result integrity.

**Version Scope:** `RemoteStep` was introduced in **Spring Batch 6.0**. `StepExecutionRequestHandler` is also used in remote partitioning in prior versions, though request/handler APIs differ between 5.x and 6.x. The integration snippets below state their intent clearly; real broker configurations must match the Spring Batch/Spring Integration versions locked in your project.

## 2. Four Layers of "Result" to Keep Separate

| Layer | Data Represented | Who Provides It? | Sufficient for Manager to Conclude Job Success? |
|---|---|---|---|
| **Business result** | Records written, files exported, events published | Worker logic and target systems | **Not yet**: metadata may remain uncommitted or side effects inconsistent |
| **`StepExecution` in repository** | `BatchStatus`, `ExitStatus`, read/write counts, checkpoints, start/end timestamps | Spring Batch worker lifecycle | **Source of truth for execution**, though business reconciliation is still needed for non-transactional side effects |
| **Handler return value** | `StepExecution` returned by `StepExecutionRequestHandler.handle(...)` | Worker message endpoint | **Not yet**: merely an in-process method return, not guaranteed delivered |
| **Transport reply/ACK** | Response event, AMQP/JMS ACK, correlation/message ID | Message broker and integration adapters | **Not yet**: ACK may only confirm delivery/receipt; replies can be delayed, duplicated, or lost |

This is the guiding principle: **never promote a job to succeeded simply because a "success" message arrived before inspecting execution metadata and required business side effects**. With `RemoteStep` 6.x, the framework does not require the manager to pull completion status from a separate reply queue; it uses the metadata repository to track workers.

### Concepts Often Lumped Together as "Response"

~~~text
Request:         StepExecutionRequest(stepName, stepExecutionId)
Handler return:  StepExecution
Repository:      BATCH_STEP_EXECUTION + ExecutionContext
Transport ACK:   Message handled by consumer/broker per transport contract
Optional reply:  Message republished by worker for manager/aggregator
Business result: File/DB/API changes
~~~

Depending on architecture, the **optional reply** may not exist at all. When debugging, ask operators which layer they mean rather than using an unqualified "response".

## 3. `RemoteStep` 6.x: Manager Monitors via `JobRepository`

In Spring Batch 6.x, the manager puts a `RemoteStep` in the `Job` flow. This step sends `StepExecutionRequest` to a worker via Spring Integration, then tracks execution status in `JobRepository` via **polling**. The worker uses `StepExecutionRequestHandler` to locate the `Step` bean, execute it, and persist status.

~~~mermaid
sequenceDiagram
    participant M as Manager RemoteStep
    participant R as Shared JobRepository
    participant Q as Request broker
    participant H as Worker Handler
    participant W as Worker Step
    M->>R: Create/save StepExecution
    M->>Q: StepExecutionRequest
    Q->>H: Deliver request
    H->>R: Look up StepExecution and ExecutionContext
    H->>W: Step.execute(stepExecution)
    W->>W: Reader/processor/writer, transactions
    W->>R: Commit status/checkpoint
    W-->>H: Post-execution StepExecution
    H-->>Q: Endpoint return (reply depends on flow)
    loop Poll until terminal status or timeout
        M->>R: Read StepExecution status
        R-->>M: STARTED/COMPLETED/FAILED/...
    end
    M->>M: Continue flow or handle failure
~~~

Key takeaways from the diagram:

- The arrow from `H` to `Q` does **not** mean a reply queue is created automatically. The return value from `handle` can be used by the flow, intentionally discarded, or routed to a configured channel.
- A manager `RemoteStep` can observe `COMPLETED` **even without a dedicated reply message**, as long as metadata is saved and the manager can reach the repository.
- If a worker writes a file successfully while metadata remains `STARTED` due to a crash, the manager **has no technical basis to treat the step as complete**.
- Do not use `RemoteStep` as another name for remote partitioning: one remote step does not create N executions to split data.

### Minimal Conditions for Meaningful Polling

1. Manager and worker use the same compatible Spring Batch **metadata database/schema**.
2. `StepExecutionRequest` points to a valid persisted `stepExecutionId`.
3. The worker registers the exact `stepName` discoverable by `StepLocator`.
4. The worker executes through the Spring Batch lifecycle so statuses and checkpoints update.
5. Manager polling interval, timeout, and error handling fit the SLA.
6. Two managers cannot independently dispatch the same execution without duplicate protection.

If messages flow through a broker while each app points to its own separate `JobRepository`, the manager can wait forever even as the worker processes business data; this is a **metadata split** error, not a reply-queue bug.

## 4. Remote Partitioning: Responses Can Be Aggregated Across Workers

Remote partitioning has a **different contract**. The manager `Partitioner` creates multiple child `StepExecution`s, dispatches separate requests, and must aggregate results across **all participating partitions** before the manager step completes.

~~~mermaid
flowchart LR
    M[Manager partition step] --> P[Partitioner]
    P --> Q[(N request messages)]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    W1 -->|StepExecution result| RE[(Reply channel if configured)]
    W2 -->|StepExecution result| RE
    W3 -->|StepExecution result| RE
    RE --> A[Aggregation / correlation]
    A --> M
    W1 --> JR[(JobRepository)]
    W2 --> JR
    W3 --> JR
    M <-->|Reconcile status| JR
~~~

Some Spring Batch Integration setups use **request/reply channels** to return `StepExecution`s to the manager; others track results via `JobRepository`. Know the exact **mechanism chosen by your manager step**—do not mix polling remote-step code with an unconsumed reply aggregator.

| Criterion | `RemoteStep` (Spring Batch 6.x) | Remote partitioning |
|---|---|---|
| Work items per logical step | One remotely delegated worker execution | Multiple worker `StepExecution`s, one per partition |
| How manager learns outcome | **Polls `JobRepository`** | Reply aggregation or configured metadata tracking |
| Worker handler may return | `StepExecution` | `StepExecution` |
| Dedicated reply queue needed? | **Not required** | Yes if using reply aggregation |
| Critical correlation | Exact `stepExecutionId` and job/execution identity | Exact execution/partition and expected partition set |
| Late/duplicate response issues | Handled via metadata and dispatch/recovery policies | Aggregator must handle duplicates, missing items, and prior-run replies |

**Never treat three "COMPLETED" replies as enough if the manager created four partitions.** Valid replies must be reconciled against **the set of `StepExecution`s created for that run**, not merely counted.

## 5. What Does the Worker Handler Return?

On the worker, `StepExecutionRequestHandler` bridges the message adapter and the Spring Batch lifecycle. In 6.x, it can be configured with `JobRepository` and `StepLocator`, then invoked via:

~~~java
StepExecution handle(StepExecutionRequest request);
~~~

Logical semantics:

1. **Receive** a request containing step name and execution identifier.
2. **Look up** the existing `StepExecution` metadata in the repository.
3. **Locate** the `Step` bean by name, without creating a new `JobInstance`.
4. **Execute** the step with proper context, transactions, and checkpoints.
5. **Return** the `StepExecution` to the messaging flow once execution completes per handler contract.

A returned object exists **inside the worker process**. To publish it to a broker, you must configure an **output channel/outbound adapter**, message converter, destination, and error handling. Nothing automatically sends a Java return value back to an external manager merely because a method returned it.

### Worker Handler Example — Spring Batch 6.x

~~~java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkerHandlerConfiguration {

    @Bean
    public StepLocator workerStepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    public StepExecutionRequestHandler workerRequestHandler(
            JobRepository jobRepository, StepLocator workerStepLocator) {

        StepExecutionRequestHandler handler =
                new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository); // Spring Batch 6.x
        handler.setStepLocator(workerStepLocator);
        return handler;
    }
}
~~~

In Spring Batch **5.x**, a handler variant uses `setJobExplorer(...)` and requests usually include `jobExecutionId`. Never pair wire-serialized `StepExecutionRequest` payloads from a 5.x manager with a 6.x handler without a tested compatibility strategy.

### Inbound Flow: Publishing Results to the Broker Is Optional

Suppose the manager uses `RemoteStep` 6.x with metadata polling. The worker only needs an inbound adapter feeding requests to the handler:

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

// In the worker's Spring Integration configuration:
@Bean
public IntegrationFlow remoteStepInbound(
        ConnectionFactory jmsConnectionFactory,
        StepExecutionRequestHandler workerRequestHandler) {

    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(jmsConnectionFactory)
                    .destination("batch.remote.step.requests"))
            .handle(workerRequestHandler, "handle")
            .get();
}
~~~

This snippet shows only **the inbound path** and needs full adapter/converter/credentials/broker setup. How the framework handles the return value of `handle` depends on channel topology; if no reply is needed, do not create a "reply queue" expecting `RemoteStep` to read it without corresponding code. Test against your exact Spring Integration version and inbound adapter type to confirm behavior when the handler returns a value with no downstream consumer.

### When a Reply Channel Is Genuinely Needed

If an application uses request/reply remote partitioning, the flow configuration should trace a clear path:

~~~text
request queue
  -> inbound adapter / converter
  -> StepExecutionRequestHandler.handle(request)
  -> StepExecution response
  -> outboundReplies message channel
  -> outbound adapter
  -> reply queue
  -> manager inbound reply adapter
  -> partition manager aggregator
~~~

This is a **wiring diagram**, not advice to serialize `StepExecution` into ad-hoc JSON and ship it to the manager. Spring Batch Integration provides versioned builders and messaging contracts; if writing custom serializers, preserve all info required by the aggregator, ensure reliable correlation, and test compatibility.

## 6. `BatchStatus` and `ExitStatus`: Two Outcome Axes

`StepExecution` holds both **`BatchStatus`** and **`ExitStatus`**.

- **`BatchStatus`** reflects the **operational lifecycle** of the execution: starting, started, completed, failed, stopped, etc.
- **`ExitStatus`** is the outcome used for **flow decisions** and semantic interpretation. It can carry custom exit codes/descriptions rather than merely mirroring `BatchStatus`.

| `BatchStatus` | Basic Meaning | Manager/Operator Action |
|---|---|---|
| `STARTING` / `STARTED` | Execution is initializing or running | Keep monitoring; inspect progress if taking too long |
| `STOPPING` | Stop requested, not yet terminated | Wait for terminal status or inspect worker |
| `COMPLETED` | Step finished per Spring Batch lifecycle | Inspect `ExitStatus` and business checks before announcing external success |
| `FAILED` | Step failed | Record root cause, classify transient/permanent, restart per policy |
| `STOPPED` | Step ended in stopped state | Resume only after verifying old worker stopped and checkpoints are valid |
| `ABANDONED` | Execution must not restart under batch conventions | Investigate before launching a new job or performing recovery |
| `UNKNOWN` | Indeterminate status | Never treat as success; manually reconcile metadata and side effects |

**Never equate `ExitStatus=COMPLETED` with all business conditions met**, nor inspect only `BatchStatus` while ignoring custom exit codes used for flow routing. For instance, a step might technically finish with `BatchStatus.COMPLETED` while `ExitStatus` has code `COMPLETED_WITH_WARNINGS`: the manager must decide whether that counts as acceptable success or triggers a review step.

### Scenario Where Output Exists Despite `FAILED` Execution

A worker might upload a report to object storage, then fail during a post-processing record write. `BatchStatus` can still end up `FAILED` even though the output exists. If the manager resends the request without checking `reportKey` and checksum/version, the system can create **duplicate reports** or emit events twice.

Therefore, response handling has two decision layers:

1. **Spring Batch layer:** status/exit status, metadata, checkpoints, and valid lifecycle transitions.
2. **Business layer:** immutable keys, unique constraints, checksums, outboxes, and downstream reconciliation.

## 7. Handling State Transitions Without Concluding Too Early

Never infer `STEP_FINISHED` just from receiving an unverified "response". An observer might classify statuses like this (**pseudocode**, not Spring Batch's polling API):

~~~java
// Pseudocode for an external observer/dashboard outside the batch framework.
// exactExecution is the StepExecution just read from JobRepository.
switch (exactExecution.getStatus()) {
    case COMPLETED -> {
        // Check ExitStatus and business conditions before publishing.
    }
    case FAILED, STOPPED, ABANDONED, UNKNOWN -> {
        // Record root cause; apply appropriate runbook/restart policy.
    }
    case STARTING, STARTED, STOPPING -> {
        // Keep monitoring with timeout; do not immediately assume failure.
    }
    default -> {
        // Do not guess; verify any new/unexpected status.
    }
}
~~~

This is only a classification model to illustrate the thinking. **Never write your own polling loop and directly mutate `StepExecution` statuses in the DB** when using Spring Batch's `RemoteStep`: the framework owns flow/lifecycle, while custom observers only monitor, alert, and assist operations.

### Verify Both Timing and Execution Identity

In restart environments, a `JobInstance` can have multiple `JobExecution`s, and corresponding `StepExecution`s must not be assumed to keep the same ID across attempts. If a late reply arrives from an old execution, **never attach it to a new execution just because the step name matches**.

Minimum correlation fields to consider:

~~~text
jobName
jobInstanceId
jobExecutionId
stepExecutionId
stepName
partitionName (if remote partitioning)
attempt/restart identity (if using a custom envelope)
requestMessageId or transport-provided correlationId
workerInstanceId (for logging, not as a substitute for execution ID)
~~~

With `RemoteStep` 6.x, `stepExecutionId` is the primary identifier inside `StepExecutionRequest`. Other fields can be fetched from the repository and added to logs. **Never use worker pod name as the primary key to map responses**: pods can restart, be replaced, or process many different executions.

## 8. Late, Duplicate, Lost, or Miscorrelated Replies

| Symptom | Typical Cause | Correct Handling |
|---|---|---|
| No reply received | Manager did not configure reply queue, adapter failed, broker lost message | For `RemoteStep`: check `JobRepository` polling; for request/reply: inspect full reply flow |
| Reply arrives after timeout | Slow worker, queue lag, manager disconnected | Match against **exact `StepExecution`** and job attempt; never apply old attempt status to a new attempt |
| Two replies for one execution | Broker redelivery, publish retry, consumer requeue | Deduplicate by execution identity; never count two replies as two completed partitions |
| Reply from another step | Misconfigured correlation routing or unisolated shared queue | Reject/quarantine; verify `stepName`, job execution, and authorization |
| Reply says success while DB says `STARTED` | Message emitted prematurely, repository lag, uncommitted transaction | Never mark success from the message; re-read repository per policy and investigate |
| DB says `COMPLETED` but no reply arrived | Reply publish failed after step commit | With polling: may complete cleanly; with aggregator: requires reconciliation and recovery policy |
| Reply deserialization error | Version/schema drift, incompatible object serialization | Send to alerted DLQ; fix converter/contract rather than retrying infinitely |
| Old worker still running when request redelivered | Lost ACK/connection; broker delivered message to new consumer | Prevent duplicate side effects via idempotency, lease/fencing if needed, and state reconciliation |

**Message deduplication does not completely prevent duplicate execution.** If two workers are actively processing the same execution or business key, dropping a duplicate reply on the manager only treats **the delivery symptom**, not double writes in target data.

### Custom Reply Envelope Example — For Observability Only

Applications can emit operational events for dashboards or incident tooling:

~~~json
{
  "eventType": "worker-step-finished",
  "jobExecutionId": 452,
  "stepExecutionId": 901,
  "stepName": "renderStatementWorker",
  "batchStatus": "COMPLETED",
  "exitCode": "COMPLETED",
  "workerInstanceId": "worker-b7",
  "resultKey": "reports/2026-11-26/v1",
  "eventVersion": 1
}
~~~

This is an **illustrative application format**, **not Spring Batch's default JSON wire protocol**, and does not replace the `StepExecution` payload required by a remote partitioning aggregator. Messages must be authenticated, use stable schemas/versions, and omit secrets or sensitive customer data.

If consuming such events:

1. Verify schema/version and sender identity.
2. Resolve `jobExecutionId`/`stepExecutionId` in the repository.
3. Discard events from the wrong environment, job, step, or stale attempt.
4. Compare with repository status; events are **observability hints**, never grounds to arbitrarily overwrite metadata.
5. Record duplicates by stable key with appropriate TTL/retention.
6. Only publish business results once all consistency checks pass.

## 9. Timeouts: Expiring Wait Time Does Not Mean the Worker Failed

In a distributed system, there are at least **four types of timeouts**:

| Timeout | Where Configured | What Does It Indicate? |
|---|---|---|
| **Send timeout** | Manager messaging template/outbound adapter | Sending the request did not finish within the wait window; does not prove the worker missed it |
| **Broker/consumer timeout or lease** | Middleware/container/adapter | Transport delivery/ACK window expired; redelivery may occur |
| **Remote step polling/overall timeout** | Manager `RemoteStep` | Manager did not observe completion in time; worker **may still be running** |
| **Transaction/API/DB timeout** | Worker step and dependencies | A business operation timed out; may roll back or leave partial side effects |

Never set every timeout to the exact same number. A report-building tasklet taking 20 minutes might have a send timeout in seconds, a worker deadline in tens of minutes, a polling interval of a few seconds, and shorter API call timeouts. These numbers illustrate **tiers**, not mandatory defaults.

### Choosing a Polling Interval

Polling too frequently increases queries against the metadata DB; polling too rarely delays completion detection. With `K` active remote steps and interval `I` seconds, the theoretical query rate of polling alone is roughly:

\[
R_{\mathrm{poll}} \approx \frac{K}{I}
\]

With `K=600` executions polled every `I=5` seconds, roughly **120 status checks/second** can be generated, excluding extra queries, transactions, and other applications. This is a rough estimate, not an exact framework query-count measurement.

When the metadata DB is already bottlenecked, check `active/pending JDBC connections`, query latency, lock wait, and running job counts before shrinking the interval or adding workers. Adding worker replicas does not fix manager polling bottlenecks.

### Safe Timeout Escalation

Instead of immediately sending a new request, prioritize:

1. Obtain the **exact `stepExecutionId`** and `jobExecutionId` the manager was waiting on.
2. Read status, checkpoints, and metadata update timestamps.
3. Cross-check pending/unacked/redelivered queues with worker logs and business outputs.
4. If the worker is still active, do not re-dispatch the same execution.
5. If the worker is no longer active, determine committed side effects and restart conditions.
6. Apply an explicit restart/stop policy with backoff and idempotency.

## 10. ACKs and Replies Do Not Share One Transaction with Business Output

Suppose a worker processes a request, writes a file, and returns a result:

~~~text
T1: Broker delivers request to worker A
T2: Worker A writes file to object storage
T3: Worker A updates StepExecution = COMPLETED
T4: Worker A loses connection before ACK
T5: Broker redelivers request to worker B
~~~

At `T5`, broker redelivery does **not** mean the file is absent. If `worker B` skips metadata/business checks and re-runs, it can overwrite the file or emit events twice. Even when the handler checks `StepExecution`, races still occur if worker A is actually still running while the broker assumed it died.

Another case:

~~~text
T1: Worker A writes to business DB
T2: Worker A loses power before metadata checkpoint
T3: StepExecution does not yet reflect all side effects
T4: Job restarts and re-reads items
~~~

Exactly-once cannot be inferred from `StepExecution` or ACKs alone. Use:

- **Business/idempotency keys:** the same `reportKey` or transaction key leads to one final result.
- **Unique constraints/upserts/compare-and-set:** the database rejects or safely handles duplicate records.
- **Transactional outbox** if events must be published after DB commits.
- **Fencing tokens/leases** when two workers could perform the same long-running operation on one resource.
- **Reconciliation** across metadata, target data, and downstream state during incidents.

This is part of retry/restart design, not an "optional add-on" after scaling to multiple workers.

## 11. Recovery by Actual Observed State

| Metadata and Evidence | What to Do First | What Not to Do |
|---|---|---|
| `COMPLETED`, valid output, no reply | Let manager/polling reconcile; with reply aggregator, trace reply path and run recovery | Resend to worker just to get another reply |
| `STARTED`, worker still active | Monitor progress, check timeouts/DB wait | Manually mark `FAILED` and dispatch in parallel |
| `STARTED`, pod died | Inspect transactions, checkpoints, outputs, and valid restart procedures | Assume all side effects rolled back |
| `FAILED`, clear transient error | Classify retry/skip; restart same job instance when safe | Mint a new `run.id` to bypass failed state |
| `STOPPING` or `STOPPED` | Confirm drain/stop completed, consider lifecycle-compliant resume | Launch a duplicate run while the old one might still write |
| `UNKNOWN` or conflicting metadata | Incident/reconciliation; inspect DB/broker/business results | Overwrite status via SQL or assume success |
| `COMPLETED` reply from old attempt | Discard/quarantine stale reply; rely on current attempt metadata | Attach it to a new execution with the same `stepName` |

### Why Not Edit Metadata Directly?

`JobRepository` manages state and optimistic concurrency per the Spring Batch lifecycle. Directly altering `STATUS` or `EXIT_CODE` in metadata tables to "unstick" a job can make the framework believe an execution finished while a worker is still running. If emergency intervention is unavoidable, use a runbook, backups, active-process verification, and controlled operational procedures. **Never use SQL `UPDATE` on metadata as a default recovery step.**

### Restarts and Identifying Parameters

A `JobInstance` is identified by **job name + identifying `JobParameters`**. Restarts after failures should use the same identifying values via Spring Batch's official operational API; generating a new `run.id` can create a different `JobInstance` and reprocess from the start.

Never assume a prior attempt's `stepExecutionId` equals the next attempt's ID. Old replies must bind strictly to the execution that produced them. If business output already exists from a prior attempt, the new worker must check idempotency before writing again.

## 12. Difference Between "Response Success" and Whole-Job Completion

A job might have the flow:

~~~mermaid
flowchart TD
    A[validateInput] --> B[renderRemoteStep]
    B --> C{BatchStatus / ExitStatus}
    C -->|Matches| D[publishReport]
    C -->|Failed| E[Handle failure / incident]
    D --> F{Is publish idempotent?}
    F -->|Yes| G[Job complete]
    F -->|No| H[Risk of publishing twice on restart]
~~~

`renderRemoteStep` reporting `COMPLETED` is only one step's outcome. `publishReport` can still fail afterward, leaving the **`JobExecution`** non-`COMPLETED`. On job restart, Spring Batch can skip completed steps per step policy while executing the failed publish step. Never equate **worker step success** with **job success**, nor **job success** with downstream receipt of side effects without business evidence.

### Custom `ExitStatus` and Flow Transitions

A worker can finish with custom exit codes like `COMPLETED_WITH_WARNINGS` or `NO_DATA` per application conventions. The manager flow needs matching transitions for branching. When using `RemoteStep`, **do not invent a custom reply event mechanism and ignore the exit status stored in the repository**.

Logical design example, not full configuration syntax:

~~~text
Remote worker executes:
  BatchStatus = COMPLETED
  ExitStatus  = NO_DATA

Manager job policy:
  NO_DATA   -> skip publish, record audit
  COMPLETED -> publish report
  FAILED    -> stop and investigate/restart
~~~

Never rely on a custom-named `ExitStatus` if the job flow/mapper does not know how to handle it.

## 13. Thread Safety, Concurrency, and Response Counts

Suppose the manager has 1 running `RemoteStep`, and the broker has 8 worker pods. Even though 8 pods can listen on one queue, a single step execution **does not split itself into 8 parts**. One request is handled by one consumer per broker delivery semantics; you should not expect 8 valid replies for that execution.

Conversely, with remote partitioning where `P=32` partitions and 4 worker pods safely handle 2 concurrent executions each, the scheduling ceiling is:

\[
C_{\mathrm{active}} \le \min(P, N\times L)
=\min(32,4\times 2)=8
\]

The manager needs **32 valid partition outcomes** (or equivalent reconciliation), not just 8 concurrently active responses.

### Notes on `Step` and Bean Scopes

- A `Step` instance has lifecycle state and is not inherently safe when invoked concurrently by multiple `StepExecution`s. To let one worker process run multiple concurrent executions, isolate instances/audit version contracts and verify with real tests.
- Cursor-based readers use `@StepScope` to bind targets per `StepExecution` in partitioning; scope alone does not make a reader thread-safe if multiple threads share one execution.
- Stateless processors/writers can be singletons if their dependencies are also thread-safe.
- `JobRepository` and connection pools are shared across executions; measure lock/connection wait rather than raising concurrency just because queue depth grows.

### Backpressure and Queue Lag

More workers can increase response rates, yet the metadata DB can become the bottleneck as every worker writes `StepExecution`/checkpoints while the manager polls. Monitor queue depth, unacked counts, active workers, DB pool pending counts, transaction latency, and aggregation delay.

If workers finish fast while the reply queue backs up, the bottleneck may be **the aggregator/manager consumer**, not worker logic. If `RemoteStep` polls the repository, an unused reply queue may simply be leftover configuration causing confusion. Know your exact architecture so you measure the right place.

## 14. Observability: Which Response Belongs to Which Execution?

You cannot operate remote workers with logs that merely say "done successfully". At minimum, every related log/span/metric should carry:

~~~text
jobName
jobExecutionId
stepExecutionId
stepName
partitionName (if applicable)
workerInstanceId
requestMessageId / correlationId (if provided by broker)
attempt / restart identity
batchStatus, exitCode
elapsedMs
businessResultKey with sensitive info masked
~~~

| Observability Layer | Key Metrics/Logs | Diagnostic Hint |
|---|---|---|
| Manager `RemoteStep` | Poll count, poll latency, timeouts, elapsed time | Is metadata DB slow or worker still running? |
| Worker handler | Requests received, step lookup errors, handle duration | Wrong `stepName` or execution ID? |
| Worker step | `readCount`, `writeCount`, commits/rollbacks, exit code, checkpoints | Did the worker process accurately? |
| Request broker | Pending/unacked, redeliveries, DLQ, oldest age | Request stuck in queue or redelivered? |
| Reply broker (if used) | Pending, duplicates, reply age, consumer count | Is manager/aggregator receiving and reconciling all replies? |
| Metadata DB | JDBC pool pending, query/commit latency, lock wait | Polling/metadata contention? |
| Business | Expected file/row counts, duplicate/missing keys, checksums, publish status | Does job success match accurate data? |
| Container/JVM | CPU/GC, heap, pod restarts, readiness, graceful shutdown | Worker killed or resource-constrained? |

### Read-Only Diagnostic Query

With standard JDBC metadata schemas (table/column names depend on version/table prefix), look up executions with:

~~~sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE STEP_EXECUTION_ID = :stepExecutionId;
~~~

This is strictly a **read-only operational query**, never a primary lifecycle management API. Applications should use `JobRepository`/`JobExplorer`/`JobOperator` for their version to manipulate batch state. Never run SQL `UPDATE BATCH_STEP_EXECUTION` inside a reply-handling flow.

## 15. Incident Handling Model: One Unified Runbook

### Scenario A — Worker Finishes, Manager Sees No Reply

1. Determine whether the system uses **`RemoteStep` polling** or **remote partitioning reply aggregation**.
2. Look up `stepExecutionId` in the metadata DB. If `COMPLETED`, check exit status and business outputs.
3. If using `RemoteStep` polling, check whether the manager is alive, pointing to the right DB, and polling the right execution; **a reply is not required**.
4. If using reply aggregation, inspect the worker outbound adapter, reply queue, manager inbound adapter, and correlation.
5. Never re-send the same work just to obtain a fresh reply before ensuring no duplicate side effects can occur.

### Scenario B — Manager Times Out While Worker Still Runs

1. Confirm the worker instance is alive and actively processing that `stepExecutionId`.
2. Inspect long-running SQL, APIs, file I/O, and checkpoint latency.
3. If a hard deadline applies, stop/drain per policy; never start a new manager coordinating the same execution while the old worker is still running.
4. Once final state is known, decide on retry/restart and reconcile already-written outputs.

### Scenario C — Two Replies for the Same `stepExecutionId`

1. Check broker redeliveries/retries and compare request/reply message IDs.
2. Deduplicate responses by **execution identity**, not worker pod or timestamp.
3. If metadata and outputs are valid, duplicate replies can be ignored at the appropriate observation/aggregation layer.
4. If two workers actually ran the same execution, treat it as a **concurrent duplicate processing** incident: reconcile business data and add fencing/idempotency.

### Scenario D — Reply from an Old Run Arrives After Restart

1. Compare the reply's `jobExecutionId`/`stepExecutionId` against the active execution.
2. Drop or quarantine the stale reply; never add it to the new run's results.
3. Reconcile outputs from the old attempt before the new worker writes, especially for non-transactional side effects.
4. Check queue message retention, correlation, and aggregator group cleanup.

### Scenario E — Worker Reports `FAILED` After Writing Partial Data

1. Identify which chunks committed and which external side effects occurred.
2. Cross-check `ExecutionContext`, checkpoints, and target data.
3. Fix the root cause (input, DB, quota, network).
4. Restart the exact `JobInstance` with immutable input/cutoff and idempotent writer.
5. Reconcile business key sets after recovery, not just total read/write counts.

## 16. Testing Response Handling with Fault Injection

| Test | Fault Injected | Pass Criteria |
|---|---|---|
| **Happy path** | Send valid request, worker completes | Metadata has right status/exit, manager continues flow |
| **No reply queue** | Run `RemoteStep` with polling and worker inbound only | Manager completes cleanly when metadata updates properly |
| **Worker crash before commit** | Kill process mid-chunk | Proper transaction rollback/checkpoint, safe restart |
| **Worker crash after commit before ACK** | Kill right before ACK | Broker redelivery causes no duplicate business side effects |
| **Lost reply** | Block outbound reply in request/reply model | Manager detects missing outcome and triggers reconciliation |
| **Late reply** | Delay reply past restart/timeout | Old reply never attached to new execution |
| **Duplicate reply** | Publish two responses for same execution | Aggregator does not double-count; data stays accurate |
| **Wrong correlation** | Mutate `stepExecutionId`/`jobExecutionId` | Reply rejected/quarantined |
| **Transient metadata DB failure** | Disconnect manager/worker briefly | Clear timeout/recovery; never falsely assumes success |
| **Very slow worker** | Intentionally sleep or call slow API | Progress metrics, timeouts, and runbook behave properly |
| **Custom `ExitStatus`** | Worker returns `NO_DATA` or warning | Job flow branches accurately per mapping |
| **Multiple partitions** | Create N partitions, fail one | Manager aggregates all N executions accurately, not just message count |
| **Manager loss** | Kill manager while worker continues | Two managers never dispatch same execution simultaneously; clean recovery/reconciliation |

Run integration tests with **two real processes/containers**, a real broker, and a metadata DB separated from business data. Unit tests calling `handler.handle(request)` directly cannot simulate lost ACKs, redeliveries, or manager polling timeouts.

## 17. Pre-Production Checklist

- [ ] Confirmed whether using `RemoteStep` 6.x **polling** or remote partitioning **reply aggregation**.
- [ ] `StepExecutionRequestHandler` and message converters match Spring Batch/Spring Integration versions.
- [ ] Manager/workers point to **the same metadata DB/schema**.
- [ ] Worker `StepLocator` resolves the exact `stepName` from requests.
- [ ] `StepExecution` status and exit status are evaluated independently with clear business-outcome mappings.
- [ ] ACK or reply messages are never used as sole proof to mark a job successful.
- [ ] Replies (if used) correlate by **exact execution identity**, never by pod name.
- [ ] Duplicate/late/stale replies are never miscounted or misassigned after restarts.
- [ ] Per-layer timeouts are configured with a reconciliation runbook before re-dispatching.
- [ ] Writers/side effects are idempotent; outbox, deduplication, or leases/fencing exist where needed.
- [ ] Readers are restartable, with stable checkpoints and inputs/snapshots for the same job instance.
- [ ] No unsafe mutable singleton state when raising concurrency.
- [ ] Measured queue lag, DB pool pending, polling latency, rollbacks, and partition skew.
- [ ] Logs/metrics/alerts include `jobExecutionId`/`stepExecutionId` without leaking secrets.
- [ ] Tested worker crashes, manager crashes, DB outages, and duplicate responses.

## 18. Hands-On Exercises

### Exercise 1 — Diagramming a No-Reply Flow

Draw a `RemoteStep` manager and worker diagram with `StepExecutionRequestHandler`. Trace the request path through the broker, the worker status update into `JobRepository`, and manager polling. Explain why returning from `handle(...)` is not a reply delivered across the network.

### Exercise 2 — Classifying Three Distinct Outcomes

Suppose a worker generates a PDF successfully, metadata still says `STARTED`, and the broker ACKed the message. What conclusion can the manager draw immediately? Propose the next investigation steps and an idempotency mechanism for when metadata was not updated.

### Exercise 3 — Working with Reply Aggregation

The manager creates 12 partitions; after one run it receives 11 `COMPLETED` replies—one reply is delayed and one of the 11 arrived twice. Design how to reconcile replies against **the 12 expected `StepExecution`s** without confusing message count with partition count. Add the case where a stale reply arrives after restart.

### Exercise 4 — Calculating Polling Load

A manager monitors 240 active `RemoteStep`s, polling every 3 seconds. Estimate polls/second, then examine what happens when shrinking the interval to 1 second. Describe which DB metrics to measure before changing it.

### Exercise 5 — Fault Injection After Commit

Have a worker write a business record with a fixed business key, update metadata, and drop its ACK. The broker redelivers the request; design DB idempotency and a policy distinguishing duplicate delivery from a new execution. Test the case where the old worker has not fully stopped.

### Exercise 6 — Status-Driven Runbook

Write handling procedures for four cases: `COMPLETED` with no reply; `STARTED` with worker still alive; `FAILED` after committing several chunks; `UNKNOWN` due to metadata DB disconnect. Specify exact data to inspect and dangerous actions to avoid in each case.

**Self-check questions:** Why does `RemoteStep` not mandate a reply queue? What does `StepExecutionRequestHandler.handle` return, and is that automatically a broker message? How does `BatchStatus` differ from `ExitStatus`? Why can't a `COMPLETED` reply from a previous attempt be applied to a new execution? Why can output still be inconsistent even after an ACK? When must you move from checking status to business reconciliation?

## 19. Summary

Handling **remote worker responses** in Spring Batch is not merely receiving a message containing the word "success". Distinguish **`StepExecutionRequestHandler` return values, middleware replies/ACKs, `StepExecution` metadata, and business side effects**. In **`RemoteStep` in Spring Batch 6.x**, the manager can determine results by **polling `JobRepository`** without a dedicated reply queue; remote partitioning can use **reply aggregation** to combine multiple partition executions.

Resilient operations must tie together **accurate correlation, handling late/duplicate/lost replies, bounded timeouts, same-instance restarts, idempotency, and real resource observability**. Only when metadata, workflow, and business data align does the system have solid grounds to declare a remote step successful.
