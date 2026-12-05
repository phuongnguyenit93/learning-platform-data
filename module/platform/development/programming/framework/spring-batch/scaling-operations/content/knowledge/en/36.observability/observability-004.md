# Tracing Manager-Worker Interaction

In large-data Spring Batch processing, a single job may coordinate dozens of worker threads, multiple JVMs, or multiple pods across middleware. When a dashboard shows the manager waiting for a long time while worker CPU sits idle, operators need answers: **did the manager send the request, how long did the broker hold the message, which worker received it, which chunk/partition is running, did the transaction commit, and did the reply return to the right manager execution?** Local per-process logs alone rarely suffice. **Tracing manager-worker interaction** means observing end-to-end across coordination, messaging, execution, and reply stages using **distributed tracing**, combined with metrics, structured logs, and Spring Batch metadata.

This lesson belongs to the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring bottlenecks, preserving thread safety, handling retry/restart, operating jobs, and choosing an architecture matched to real resources. Here, the focus is on **tracing manager ↔ worker interactions** in **remote partitioning** and **remote chunking**, and contrasting them with **local partitioning**, rather than merely adding a trace ID to logs.

**Core principle:** A trace is **observational evidence of an execution path**, not an exactly-once delivery mechanism, and not a replacement for `JobRepository`, `ExecutionContext`, correlation protocols, transaction ledgers, or business reconciliation. A span marked `SUCCESS` may only indicate that a message-sending method finished; it does **not** prove the worker committed data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **trace ID**, **span ID**, **parent/child**, **span link**, **correlation ID**, **request ID**, **JobExecution ID**, **StepExecution ID**, and **business idempotency key**.
2. Map the manager → outbound gateway/channel → broker → worker → business transaction → reply → manager flow in remote partitioning and remote chunking.
3. Choose **span start/end boundaries aligned with the operation type**: dispatch, broker publish, worker consume, processing, chunk commit, reply, and reply correlation.
4. Propagate trace context across Spring Integration and AMQP/JMS/Kafka using **W3C Trace Context** and verified header mappings.
5. Apply Micrometer Observation/Tracing or OpenTelemetry suited to Spring Boot 3/Spring Batch 5, distinguishing auto-instrumentation from manually added spans.
6. Keep traces continuous across **thread pools**, batch listeners, multi-worker processing, asynchronous callbacks, and broker redelivery.
7. Diagnose missing replies, delayed/duplicate messages, worker failures, job restarts, broker backlogs, and manager timeouts using traces + JobRepository + business DB.
8. Design span names/attributes within a cardinality budget; keep payloads, tokens, and customer data out of traces.
9. Test end-to-end with **two JVMs/processes and a real broker**, not just an in-JVM channel.
10. Build runbooks and dashboards to decide between scaling workers, tuning queues/pools, optimizing the DB, or fixing routing.

**Running scenario:** A manager runs the `nightlySettlement` job covering 10 million transactions, sending `ChunkRequest` messages over RabbitMQ to three worker pods. A chunk is sent at 01:00:00, but the manager only receives the response at 01:00:25. You must determine whether those 25 seconds were spent in **queue wait**, **deserialization**, **`ItemProcessor`**, **DB lock/commit**, **reply publish**, **reply routing**, or **manager correlation wait**. In another partitioning job, the manager sends `StepExecutionRequest` messages for workers to run partitions; you also need to know which node handled each step and which metadata confirms the outcome.

## 2. What Does Tracing Solve, and What Does It Not Solve?

| Question | Appropriate evidence | Is a trace alone enough? |
| --- | --- | --- |
| When did the manager send the request? | Producer/send span, message metadata | Yes, if instrumented |
| How long did the broker hold the message? | Publish/consume timestamps, broker metrics | Only with reliable timestamps |
| Which worker started processing? | Consumer/worker span + worker identity | Yes, when sampled/propagated properly |
| Did the worker commit the chunk? | DB transaction outcome, StepExecution, ledger | **No** if you only see a processor span |
| Did the reply match the right execution? | Correlation ID + protocol metadata + receive span | Requires a correlation protocol |
| Was the message redelivered? | Broker redelivery headers, attempts, logs | Uncertain from a single trace alone |
| Was a business effect applied twice? | Unique operation ID/ledger/reconciliation | **No** |
| How much should workers be scaled? | Executor/pod metrics, queue depth | Traces are only supplementary |
| Where can the job restart from? | JobRepository and ExecutionContext | **No** |

A solid observability setup combines **three correlated signals**: **traces** for path/latency, **metrics** for totals and alert thresholds, and **logs** for errors/detailed forensic evidence. Spring Batch **metadata** remains the independent source of truth for execution outcomes.

## 3. Differences Across Interaction Models

| Architecture | What does the manager do? | What does the worker do? | Unit of work across boundary |
| --- | --- | --- | --- |
| **Local partitioning** | Creates partitions and dispatches via TaskExecutor in one JVM | Runs worker StepExecution on a thread | `ExecutionContext`/worker StepExecution; **no broker** |
| **Remote partitioning** | Creates partitions, sends execution requests over middleware | Runs worker StepExecution, updates/returns result | `StepExecutionRequest` with worker step metadata |
| **Remote chunking** | Reads items, packages chunks, sends requests | Processes/writes chunk and returns response | `ChunkRequest` / `ChunkResponse` |
| **Parallel steps/flows** | Coordinates branches within a JobExecution | Steps/branches execute concurrently | Not necessarily message-based |

**Key facts to keep straight:**

- In **remote partitioning**, `ItemReader` usually lives on the **worker**; each partition has its own reader/checkpoint and StepExecution. Tracing must bind to the **worker StepExecution**, not assume the manager reads individual records.
- In **remote chunking**, `ItemReader` usually lives on the **manager**; each message carries a chunk of multiple items. A trace for one request **is not equivalent to a trace per item**.
- In **local partitioning**, context crosses executor threads; instrumenting thread boundaries accurately is the priority rather than fabricating broker spans.
- In both distributed models, **Spring Batch** completion and broker ACK/reply are distinct events.

## 4. Trace, Span, Parent, Link, and Correlation

~~~text
Trace ID:    identifies an observation tree/graph across services
Span ID:     identifies a measured operation
Parent ID:   direct causal relationship between two spans
Span link:   link to another context, useful for async/redelivery
Correlation: request/reply identifier in the application protocol
~~~

A trace contains multiple spans; each span has start/end timestamps, a name, attributes, events, and a status. **Trace ID is not a correlation ID**, because the two serve very different purposes:

| Identifier | Scope | Used for | Use as idempotency key? |
| --- | --- | --- | --- |
| `traceId` | One distributed trace | Navigating the execution path | **No** |
| `spanId` | One span | Expressing parent/child operations | **No** |
| `requestCorrelationId` | One logical request/reply | Matching a response to its pending request | **Not by default** |
| `requestId` | One dispatch attempt or logical request | Protocol-level dedup/correlation | Depends on design; do not equate blindly |
| `JobInstanceId` | Identifying JobParameters | Distinguishing a logical batch | Not a message identity |
| `JobExecutionId` | One run/restart of a JobInstance | Identifying a job run attempt | Not a record identity |
| `StepExecutionId` | One run of a step/partition | Linking worker metadata | Not a trace ID |
| `partitionName` | Logical partition | Stable partition mapping/restart | Not a request ID |
| `chunkSequence` | Ordering within a protocol/scope | Identifying a chunk/reply | Insufficient without execution context |
| `businessOperationId` | One business effect | Preventing duplicate application of an operation | **Yes, if enforced by the sink** |

**Never use trace ID to match replies**: exporters may drop spans due to sampling, trace context can change across attempts or get dropped by an adapter, while Spring Batch request/reply must still function reliably. The correlation protocol must remain independent of the telemetry system.

## 5. Complete Remote Chunking Flow

~~~mermaid
sequenceDiagram
    participant M as Batch Manager
    participant Out as Outbound Integration
    participant MQ as Middleware
    participant W as Worker
    participant DB as Business DB
    participant Reply as Reply Queue
    M->>M: Reader creates items/chunk
    M->>Out: ChunkRequest + trace context
    Out->>MQ: Publish request
    Note over MQ: Queue wait / redelivery may occur
    MQ->>W: Deliver request
    W->>W: Deserialize + process items
    W->>DB: Writer + transaction COMMIT/ROLLBACK
    W->>Reply: ChunkResponse + correlation
    Reply->>M: Deliver reply
    M->>M: Correlate reply + update chunk outcome
~~~

**Milestones to measure separately:** manager chunk build, outbound adapter publish, broker queue wait, inbound adapter receive, worker processing, DB writer/commit, reply publish, inbound reply receive, and manager wait/correlation. The sequence above is a logical model; **ACK**, **transaction commit**, **reply**, and **JobRepository update** may not share a single transaction.

~~~text
manager.job
 └─ manager.chunk.dispatch              (build + send intent)
     ├─ messaging.publish               (broker accept/send)
     └─ worker.messaging.receive        (extracted remote trace context)
          ├─ worker.chunk.process
          │   ├─ processor.batch
          │   └─ db.write / db.commit outcome
          └─ worker.reply.publish
              └─ manager.reply.receive / correlate
~~~

The span tree above is **illustrative**. In fully asynchronous models, consumer and reply spans may be **new spans connected via span links** rather than always forming a parent-child tree spanning hours. Never hold a span/scope open indefinitely just to get “one pretty straight line” in a tracing UI.

## 6. Complete Remote Partitioning Flow

~~~mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant MQ as Request Middleware
    participant W as Remote Worker JVM
    participant JR as JobRepository
    participant DB as Business DB
    participant R as Reply/Status
    M->>JR: Create/coordinate worker StepExecutions
    M->>MQ: StepExecutionRequest + traceparent
    MQ->>W: Deliver partition request
    W->>JR: Read/update StepExecution metadata
    W->>W: Reader/Processor/Writer per ExecutionContext
    W->>DB: Chunk transactions COMMIT
    W->>JR: Worker StepExecution final outcome
    W->>R: Reply / completion signal if used by protocol
    R->>M: Correlate worker status
    M->>JR: Aggregate partition results
~~~

Depending on the specific configuration, the manager may receive outcomes via a reply flow or poll `JobRepository` status according to the handler/integration model used. **Do not assume every remote partitioning deployment uses the exact same reply message pattern**. Trace instrumentation must match the **actual topology**.

**With remote partitioning, merely sending `StepExecutionRequest` does not mean the partition has run.** The manager must also observe request receipt, worker step start/end, JobRepository status, and aggregated outcomes.

## 7. What Is W3C Trace Context?

The standard format for propagating distributed traces across HTTP and message headers is **W3C Trace Context**, featuring:

- `traceparent`: trace ID, parent span ID, and sampled flags.
- `tracestate`: vendor-specific data per contract.
- `baggage`: additional key-values if W3C Baggage is enabled; **may expose sensitive data**, requiring strict policy.

Example `traceparent` format:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

**Do not hand-craft `traceparent` strings with `UUID.randomUUID()`.** Let the instrumentation SDK/tracing propagator create, inject, and extract headers to ensure valid ID formatting/flags, baggage sanitization, and interoperability.

Every message must preserve the **right context** from producer to consumer to stitch the trace together. An event may pass through HTTP → Spring Integration → RabbitMQ → worker JVM → JMS reply; **each adapter** has its own header mapping and transport semantics. Seeing context on an internal channel does not prove it made it onto the broker.

## 8. Propagating Context Across Messages Differs from Method Calls

Within the same thread, a tracing SDK can store the current span in a thread-local scope. When crossing a broker:

~~~text
Manager thread (active producer span)
    ↓ Inject trace context into message headers
AMQP/Kafka/JMS message
    ↓ Receive + extract context from headers
Worker thread (start consumer/processing span)
~~~

Without **inject/extract**, the worker may start a **new trace**: the job still runs correctly, but the observability UI displays two disconnected trees. If the worker only copies the `traceId` string into logs without creating a span linked to the extracted parent/link context, the tracing backend still cannot connect the spans into a meaningful tree.

**Do not try to pass `ThreadLocal` or `MDC` across the network**: they live only within a single process/thread. Propagation must use **message headers/carriers** or an instrumentation-supported context propagation mechanism.

## 9. Header Mapping Across Spring Integration and Brokers

| Transport | Typical header/carrier | What to verify |
| --- | --- | --- |
| **RabbitMQ/AMQP** | Message properties headers and adapter mappings | Are `traceparent/tracestate` actually in AMQP headers? Does the reply path preserve context? |
| **Kafka** | Record headers, values typically byte arrays | Does producer/consumer instrumentation inject/extract with matching encoding? |
| **JMS** | JMS properties/user properties per provider | Are property names, value types, restrictions, and adapter mappings compatible? |
| **Internal Spring Integration channel** | Spring Messaging `MessageHeaders` | Is context preserved across async channels/executors? |
| **HTTP gateway** | HTTP request headers | Do tracing filters/interceptors and upstream trust boundaries work? |

**Common places where headers get dropped:**

1. A custom `HeaderMapper` copies only an allowlist and omits `traceparent`.
2. A custom message converter constructs a new message and discards headers.
3. Request/reply workflows map headers outbound to the broker, while the reply path uses a separate mapper.
4. A Kafka/JMS bridge alters header names or encodings without re-extracting.
5. Manual `MessageBuilder.withPayload(...)` creates a new message without carrying context forward.
6. An async handler runs on an executor that does not carry the active context.

**Never assume every adapter automatically propagates trace context across every Spring Integration/Spring Boot version.** Test headers **on the real wire/broker**, not just by inspecting `MessageHeaders` prior to publishing.

## 10. From Trace Context to Worker Span

~~~mermaid
flowchart LR
    R["Producer with active Observation"] --> I["Propagator injects headers"]
    I --> Q[("Broker message")]
    Q --> X["Worker adapter extracts headers"]
    X --> C["Consumer span / Observation"]
    C --> B["Batch worker logic"]
    B --> D[("DB transaction")]
    B --> P["Reply span + headers"]
~~~

**When instrumenting with Micrometer Tracing**, the tracing bridge/exporter and Spring messaging instrumentation must be properly configured; `ObservationRegistry` alone only records observations/timings and **does not automatically guarantee cross-JVM traces**. Wherever Spring Integration lacks instrumentation for your version/topology, add observations/spans and propagators at the **exact boundary**.

A quick verification checklist:

~~~text
1. Manager injects traceparent into the request message.
2. Worker receives the message; logs carry a traceId matching the request.
3. Tracing backend shows a worker consumer span parented/linked to producer context.
4. Worker sends reply; manager receives reply with the right correlation ID.
5. Retry/redelivery creates traceable attempt spans,
   without losing the logical request identity.
~~~

If step 2 passes but step 3 fails, the code may only be copying a `traceId` string into logs, or parent context was lost. If step 3 passes but step 4 fails, tracing works while the **reply correlation protocol is broken**; never treat connected spans as proof of job success.

## 11. Micrometer Observation, Tracing, and OpenTelemetry

In the Spring Boot 3.x / Spring Batch 5.x ecosystem, three concepts often appear together:

- **Micrometer Observation**: an API modeling an operation, context, low/high-cardinality key-values, and observation lifecycle. It can drive both metrics and tracing via registered handlers.
- **Micrometer Tracing**: an abstraction API over spans/tracers/baggage that bridges to OpenTelemetry or another tracer backend.
- **OpenTelemetry SDK/Collector/backend**: creates/exports spans and receives telemetry over OTLP or another transport depending on your stack.

**Do not conflate the layers:** calling `Observation.createNotStarted(...)` does nothing for tracing if `ObservationRegistry` has no tracing handler/bridge and exporter configured. A span created inside a JVM without a connected exporter will never show up in the tracing backend.

### Illustrative Configuration

~~~yaml
# Spring Boot 3.x example; verify properties/dependencies
# for the exact minor version and tracing/exporter in use.
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

**This is no guarantee that every Boot version shares the exact same dependencies/properties**. Choose the bridge (`micrometer-tracing-bridge-otel` or equivalent), OTLP exporter, and Spring Integration/messaging instrumentation matching your exact version; inspect effective configuration via diagnostics/tests rather than guessing from YAML alone.

**A 10% sampling rate does not mean 90% of requests disappear from JobRepository**: tracing sampling only affects telemetry. Error counters, commit outcomes, and job data must remain completely independent for operations.

## 12. Adding Business Spans with Micrometer Observation

This Java snippet illustrates **measuring a synchronous processing block**. It is not a complete manager/worker integration configuration, and **does not automatically propagate trace context across a broker**.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

final class BatchWorkerObservation {
    private final ObservationRegistry registry;

    BatchWorkerObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    void traceChunkProcessing(
            String mode,
            String logicalStepName,
            long stepExecutionId,
            Runnable process) {

        Observation observation = Observation.createNotStarted(
                        "batch.worker.chunk.process", registry)
                .lowCardinalityKeyValue("batch.mode", mode)
                .lowCardinalityKeyValue("batch.role", "worker")
                .lowCardinalityKeyValue(
                        "batch.step.name", logicalStepName)
                .highCardinalityKeyValue(
                        "batch.step.execution.id",
                        Long.toString(stepExecutionId));

        observation.observe(process);
    }
}
~~~

**Explanation:**

1. `batch.worker.chunk.process` is a **stable** name; never embed chunk sequence numbers or UUIDs into the observation name.
2. `batch.mode` uses a small closed set of values (`remote-chunking`, `remote-partitioning`, `local-partitioning`), suitable for low cardinality.
3. `stepExecutionId` grows continuously, so it is marked **high-cardinality** and only included when your tracing/retention policy allows; **never** attach it to every time-series metric tag.
4. `observe(process)` measures execution time of `Runnable`. If the callback finishes before the DB transaction commits, this span does **not** prove the commit succeeded.
5. If the operation is actually an **async future** or sends a message and returns, the scope closes when the callback returns; to measure completion, instrument the callback and remote boundary separately.

**Avoid duplicate spans:** if Spring/Micrometer/OpenTelemetry auto-instrumentation already creates consumer/producer spans, custom spans here should measure the **business processor/Batch chunk** underneath rather than creating a redundant consumer span.

## 13. When Should You Use Micrometer Tracer Directly?

When you need explicit control over span lifecycle in a synchronous operation, you can use `io.micrometer.tracing.Tracer`:

~~~java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

final class WorkerSpanRunner {
    private final Tracer tracer;

    WorkerSpanRunner(Tracer tracer) {
        this.tracer = tracer;
    }

    void runWorkerLogic(Runnable logic) {
        Span span = tracer.nextSpan()
                .name("batch.worker.business")
                .start();
        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            logic.run();
        } catch (RuntimeException error) {
            span.error(error);
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

`nextSpan()` typically picks up the active trace context from the current tracer scope. If **no remote context was extracted beforehand**, a new span may start a brand-new trace. That is why you must instrument the **inbound message carrier** and ensure context extraction before invoking worker logic.

**Never keep `SpanInScope` across async scheduling expecting another worker thread to share that scope**. Span scopes are usually thread-local; if `logic.run()` only calls `executor.submit(...)` and returns, the span closes before the task finishes. Use a context-aware executor/wrapper or start the span inside the executing task with proper parent/link attachment.

## 14. Choosing Span Boundaries Along the Spring Batch Lifecycle

A system can add instrumentation at several layers:

| Measurement point | Signal actually captured | What it must not be called |
| --- | --- | --- |
| Manager `beforeStep` | Manager step started | Worker partitions received work |
| `Partitioner.partition(...)` | Partition context map created | Workers executed |
| Outbound adapter send | Publish invoked or broker accepted per API | Business commit |
| Broker consumer receive | Message delivered to worker | Message processed successfully |
| Worker `beforeStep` | Worker StepExecution started | All chunks committed |
| `ItemProcessor.process` | One item processed | Exactly-once effect |
| `ItemWriter.write` | Writer method executed | DB transaction committed |
| Chunk commit hook/outcome | Chunk transaction committed in relevant source | Broker reply arrived |
| Worker `afterStep` | Worker step logic ended and status is being finalized | JobRepository persisted all state and manager knows |
| Worker reply publish | Worker sent response | Manager correlated/aggregated |
| Manager reply receive | Reply received | Reply matches right execution if unvalidated |
| Manager `afterStep` | Manager step ended per flow | Entire business output valid without reconciliation |

**A common mistake** is adding a `batch.chunk.committed` span inside `ItemWriteListener.afterWrite`. This listener can run **before the transaction commits**, after which an exception causes a rollback; naming that span as committed is misleading. Name it `batch.writer.invoke`, and obtain the **actual commit outcome** from verified transaction synchronization/connection/StepExecution events.

### Keep Span Granularity Reasonable

10 million items × one span/item creates far too much telemetry. Start with **one span per request/chunk/partition** and child spans for I/O sources, processor batches, and writer commits. Enable per-item debug traces **conditionally**, sampled for test source files or records, not by default in production.

## 15. Commit, Rollback, ACK, and Reply Are Distinct Events

~~~text
T1  worker receives ChunkRequest
T2  processor processes item
T3  writer executes SQL
T4  transaction COMMIT succeeds
T5  worker publishes ChunkResponse
T6  broker ACKs inbound request
T7  manager receives reply and verifies correlation
~~~

The exact order of T5/T6 may differ depending on container, middleware, and transaction configuration; on error paths, some steps may not occur or outcomes may remain uncertain.

If a worker **commits the DB at T4** and crashes before reply/ACK confirmation, the broker may **redeliver the request** or the manager may retry. The trace will show **multiple attempts**, while business side effects must be deduplicated/reconciled. Never treat a `worker.chunk.process` span count of 1 as proof that the chunk was applied exactly once.

**Distinguish telemetry event names:**

- `messaging.publish.attempt`: application attempted to send the message.
- `messaging.publish.acknowledged`: broker acknowledged publish per active publisher confirms/producer callbacks.
- `worker.chunk.processed`: chunk processing code returned.
- `db.transaction.committed`: verified transaction commit outcome.
- `worker.reply.published`: response accepted by broker per contract.
- `manager.reply.correlated`: manager verified the reply matches an active request.
- `step.execution.completed`: corresponding framework state after persist/confirm per metric definition.

**Do not count all of these under one “success counter”.** Each event reports a different milestone.

## 16. Binding Transaction Outcome to Telemetry

In a Spring-managed JDBC transaction, to record commits/rollbacks accurately you can register a `TransactionSynchronization` inside the active transaction:

~~~java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

final class ChunkTransactionAudit {
    void registerOutcomeCallback(
            Runnable onCommit,
            Runnable onRollbackOrUnknown) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            throw new IllegalStateException(
                    "No active transaction synchronization");
        }
        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        onCommit.run();
                    }

                    @Override
                    public void afterCompletion(int status) {
                        if (status != STATUS_COMMITTED) {
                            onRollbackOrUnknown.run();
                        }
                    }
                });
    }
}
~~~

**Constraints of this example:**

- `afterCommit` runs **after the transaction manager signals commit**, not broker ACK or producer reply; external resources may still be out of sync.
- The callback may execute after transaction/tracing scope changes; to emit a `commit outcome` span linked to the right trace, **capture/restore valid tracing context** rather than keeping a `ThreadLocal` alive indefinitely.
- Never perform blocking network I/O or critical side effects inside the callback purely for telemetry; an exporter error **must not alter the business commit decision**.
- `STATUS_UNKNOWN`/rollback must be recorded with distinct statuses, **never** explaining both away as bad input records.
- For non-Spring-managed transactions or other databases, instrumentation differs; test against your actual transaction manager.

**If the worker writes to one business DB and JobRepository lives in a separate store**, a commit audit on one transaction cannot guarantee both stores are consistent. Traces expose where divergence occurs, while recovery still requires idempotency and reconciliation.

## 17. Linking Spans with JobRepository Metadata

A `JobExecution` contains `StepExecution`s, and a partitioned step has both **manager** and **worker `StepExecution`s**. Instrumentation should always identify **which role/step type** is being observed:

~~~text
jobName = nightlySettlement
jobInstanceId = 819
jobExecutionId = 845

manager:
  stepName = settlementManager
  stepExecutionId = 880

worker:
  stepName = settlementWorker:partition3
  stepExecutionId = 884
  partitionName = partition3
  executionContext = {rangeStart:..., rangeEnd:...}
~~~

Numbers are examples. `StepExecutionId` **is an execution metadata ID**, not derived from a trace ID. Across restarts of the same JobInstance, `JobExecutionId` and worker `StepExecutionId` can change, while the **logical partition name/snapshot** should remain stable.

**Tag placement practices:**

| Metadata | Where to place? | Rationale |
| --- | --- | --- |
| `batch.role=manager/worker` | Span attribute/low-cardinality | Distinguish topology roles |
| `batch.mode=remote-chunking` | Low-cardinality | Compare architectures |
| `batch.job.name` | Low-cardinality if job names are bounded | Dashboards |
| `batch.step.logical.name` | Low-cardinality if normalized | Analyze latency by step |
| `batch.job.execution.id` | Span attribute/log, **not** metric tag | High-cardinality |
| `batch.step.execution.id` | Span attribute/log, **not** metric tag | Join with JobRepository |
| `batch.partition.name` | Span attribute/log per policy | May be high-cardinality if per-file |
| `batch.chunk.sequence` | Span attribute/log | Very high number of values |
| `messaging.destination.name` | Low-cardinality if queue names are bounded | Locate queue bottlenecks |
| `worker.instance.id` | Resource attribute/span/log with budget | Track nodes/pods |
| `source.record.id` | Protected debug/audit only | Cardinality/PII risk |

**Never dump the entire `ExecutionContext` onto a span**: it can contain file paths, tenants, tokens, SQL params, or oversized values. Use an allowlist of metadata and normalize before recording.

## 18. Span Names and Attributes Must Respect a Cardinality Budget

**Do:**

~~~text
batch.manager.partition.dispatch
messaging.publish
messaging.receive
batch.worker.partition.process
batch.manager.reply.correlate
batch.worker.chunk.process
batch.worker.chunk.transaction
~~~

**Do not:**

~~~text
batch.worker.chunk.90442
process-order-customer@example.com
stepExecutionId=884
worker-account-123456789
~~~

Operation names must be **stable**, while execution identifiers belong in attributes/logs under sampling and retention policies. With a million chunks, putting `chunkSequence` into a metric tag explodes time-series counts and overwhelms exporters/backends.

### Selective Sampling

One practical strategy:

- Aggregate **metrics for every request/chunk** using low cardinality.
- Sample traces for a fraction of traffic; increase sampling on errors/timeouts as supported by your sampler/backend.
- Use **tail sampling** at the collector if you need to keep error/high-latency traces, while evaluating memory cost and potential data loss if a collector fails.
- Persist JobRepository/business audits durably regardless of whether a trace was sampled.

**A request missing a trace in the UI is not proof it was never sent.** It could have been dropped by sampling, an exporter failure, or broken propagation.

## 19. Log Correlation via MDC

Structured logs fill in gaps when trace samples are not retained. A useful log record:

~~~json
{
  "event": "worker_chunk_committed",
  "service": "settlement-worker",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "jobExecutionId": 845,
  "stepExecutionId": 884,
  "chunkSequence": 42,
  "requestCorrelationId": "manager-845/chunk-42",
  "durationMs": 126,
  "outcome": "COMMITTED"
}
~~~

`traceId` and `spanId` should come from the **real tracing context**, not be derived from `requestCorrelationId`. Spring/Micrometer can populate them into MDC automatically when instrumentation is active. If a custom thread pool fails to propagate scope, worker logs may lack them or inherit the previous task's context.

**Never put item payloads/raw SQL/PII into MDC**. Thread pools reuse threads, so every added context must be properly restored/cleared. Calling `MDC.put()` without `remove()` in `finally` can cause **context leaks between two `JobExecution`s**.

## 20. Request/Reply Correlation ID Must Be Independent of Traces

Remote chunking/partitioning typically uses a request/reply protocol. The manager must answer:

~~~text
This reply belongs to:
  which jobExecutionId?
  which worker StepExecution or chunk sequence?
  which request attempt/logical request?
  which manager instance/route?

Is that state still valid or has it already restarted/timed out?
~~~

Never rely on trace ID as the sole key for matching replies. One trace can span **multiple chunk requests**, and a single chunk may be **redelivered** and create extra spans. Never rely on reply arrival order: varying worker processing times cause replies to arrive **out of order**.

~~~text
Manager sends C17, C18, C19
Worker processes:
  C18: 100 ms
  C19: 400 ms
  C17: 3.2 s

Replies arrive: C18, C19, C17
=> Match by protocol ID, not by FIFO or traceId.
~~~

Traces explain **why C17 was slow**; the correlation protocol lets the manager **identify response C17 and update the right outcome**. The two complement each other, rather than replacing one another.

## 21. Asynchronous Processing: Parent-Child or Span Link?

In synchronous request/response, a child span fits neatly inside the parent's duration. Over a broker, however:

~~~text
01:00:00 Manager sends message; producer span ends.
01:00:10 Message is received by worker after 10 seconds in queue.
01:00:25 Worker processes and publishes reply.
01:00:30 Manager receives reply.
~~~

Two tracing strategies apply depending on instrumentation semantics:

1. **Propagate remote parent**: the consumer span builds on the extracted context, keeping a causal link to the producer. Simple when each message corresponds to a single work request.
2. **Span link**: the consumer or background worker span belongs to a new trace/lifecycle while carrying a link to the producer/message context. Useful for heavily delayed processing, batching multiple messages together, redeliveries, and fan-in/fan-out.

**Never force everything into parent-child by keeping a manager span open for hours**. A multi-hour batch job can exceed retention/timeouts or create massive traces. Prefer **linked traces**, `jobExecutionId/partition` attributes, and logs/correlation for lookup.

### When a Worker Receives a Message Aggregating Multiple Sources

If a batch operation combines multiple input messages, no single parent represents every source. **Span links to each input context** represent many-to-one relationships far better. When broadcasting one message to multiple workers, each worker can start a consumer span linked to the producer context.

## 22. Thread Pools and In-JVM Context Propagation

Even in **local partitioning**, traces can break when the manager creates tasks and hands them to a `TaskExecutor`:

~~~text
Manager thread: active trace T
    executor.submit(workerTask)

Thread pool worker-3:
    No current trace context if executor is unwrapped.
    Starts root span T2 instead of a span related to T.
~~~

Using **Micrometer Context Propagation** or a context-aware executor, you can capture/restore tracing context at submission time and re-scope it while the task runs. Configuration details depend on the Spring Framework/Boot/Integration version; verify against the exact executor actually used by `TaskExecutorPartitionHandler`.

**Mandatory test:** inside worker `beforeStep` or the handler, read the active trace context and verify it matches the expected manager context or carries a proper span link. Never simply log a thread name and assume trace IDs stitch themselves together.

### Why Is Raw MDC Alone Insufficient?

~~~java
MDC.put("jobExecutionId", Long.toString(jobExecutionId));
executor.execute(workerTask);
~~~

`MDC.put` on the manager thread does not automatically carry over to the worker thread. If a task decorator captures MDC and forgets to restore/clear old values at the end of the task, the thread pool may print **the `JobExecution ID` of an earlier request**.

**Prefer synchronized propagation of both tracing context and MDC** via framework/instrumentation rather than building two separate manual copy mechanisms that can drift out of sync. If a custom `TaskDecorator` is required, thoroughly test **exception paths**, thread reuse, and nested tasks.

## 23. Retry/Redelivery Must Observe Every Attempt

A request may be delivered twice by a broker due to a lost ACK:

~~~text
attempt 1:
  requestId=R42
  worker=A, consumer trace/span A
  business DB COMMIT
  worker dies before ACK/reply

attempt 2:
  requestId=R42
  worker=B, consumer trace/span B
  business effect already exists -> idempotent no-op/verified
  reply is re-sent per protocol
~~~

An accurate trace UI may display two consumer attempts, which **does not mean two business commits both applied effects**. You should:

- Preserve the **logical request identity** across both attempts.
- Record `deliveryAttempt` or a redelivered flag when reliably provided by the broker; never guess from traces alone.
- Separate metrics: `messages_received_total`, `business_operations_applied_total`, and `idempotency_duplicates_total`.
- If worker B receives a request already committed by A, return a valid outcome after checking idempotency/protocol without generating duplicate output.
- Do not depend on attempt 1's span still existing, since sampling or exporters may have dropped it.

**Key observation:** redelivery is a transport behavior; **Spring Batch retry** on processor/writer is a job behavior; **JobInstance restart** is a framework behavior. All three can coexist and must never be conflated into a single attempt type.

## 24. Late and Out-of-Order Replies After Restart

Suppose manager JobExecution 845 waits for partition 3's reply. Worker A pauses; the manager times out, the job restarts as JobExecution 846, and worker B is dispatched for the logical partition per protocol. Afterward, worker A's reply finally arrives.

~~~text
Request A:
  jobExecutionId=845
  workerStepExecutionId=884
  partition=partition3

Request B (restart):
  jobExecutionId=846
  workerStepExecutionId=901
  partition=partition3

Reply A arrives after Reply B.
~~~

**Never let tracing correlation “stitching the trace” trick the manager into accepting Reply A into 846.** The protocol must verify execution identity/partition/chunk and current state; stale replies must be logged/metered and handled per contract.

Milestones to trace:

1. `manager.request.dispatched`: execution/partition IDs.
2. `manager.request.timed_out`: timeout and pending request state.
3. `manager.job.restarted`: same JobInstance ID, new JobExecution ID.
4. `worker.reply.published`: which worker execution sent the response.
5. `manager.reply.rejected_stale` or `manager.reply.correlated`: final decision.

**A reply marked stale does not prove worker A's DB rolled back.** Business effects may already have committed before the reply was rejected. Reconciliation and idempotency/fencing remain essential.

## 25. Multiple Managers Sharing a Broker and Reply Routing

When two manager instances consume from the same reply queue, **manager M2 may receive a reply belonging to M1's pending request**. Without proper routing/correlation design, M1 continues timing out even though the worker responded.

~~~mermaid
flowchart LR
    M1["Manager M1: request R1"] --> MQ[("Work broker")]
    M2["Manager M2: request R2"] --> MQ
    MQ --> W["Worker"]
    W --> RQ[("Reply broker")]
    RQ --> M1
    RQ --> M2
~~~

**A trace reveals that the reply was sent and which process received it**; it **does not fix routing by itself**. You need a request/reply protocol with `replyTo`, partition/channel routing, a correlation registry, or consumer topology ensuring replies reach their true owner, depending on your broker and Spring Batch Integration configuration.

### Questions to Ask on Failure

- Does the reply queue have multiple competing consumers?
- Did the message carry complete `replyTo` and correlation metadata onto the broker?
- Did consumer M2 log `unknown correlation` while M1 timed out?
- Did a restarted manager lose its in-memory pending registry?
- Which `ChunkResponse/StepExecution` already committed state while its reply remained in-flight?

**Never broadcast the same reply to every manager expecting trace IDs to sort them out** unless the protocol defines deduplication/fencing. Tracing only observes; it does not replace routing or durable pending state.

## 26. Spring Integration Gateways and Middleware Error Flows

A request can fail to reach a worker along any step:

~~~text
Manager integration gateway
  -> output channel
  -> header mapper/converter
  -> broker publish
  -> queue/routing key
  -> inbound adapter
  -> worker handler
~~~

**At each segment, distinguish “API called” from “received”:**

| Milestone | Evidence to retain | When worker span is missing |
| --- | --- | --- |
| Channel send | Observation/event from manager | Check adapter/subscriber |
| Broker publisher confirm | Broker confirms publish per API | Check routing/queue/mandatory return |
| Queue depth/age | Broker metrics | Check backlog/consumer availability |
| Consumer delivery | Inbound adapter/span/log | Check filters/deserialization errors |
| Worker handler invocation | Worker process span | Check channel thread/`errorChannel` |
| Worker business commit | DB transaction/ledger | If missing, never infer success from delivery |
| Reply producer confirm | Reply broker metrics/producer instrumentation | If missing, check worker error flow |
| Manager reply consume | Inbound reply adapter/correlation log | If present, check wrong registry/stale reply |

Spring Integration's `errorChannel` and error handlers can receive exceptions from asynchronous flows; errors handled there should carry **valid trace context or links**, not bare stack traces lacking request IDs. However, never catch/log an exception and return a fake `COMPLETED`; the error path must still update Spring Batch outcomes per protocol.

## 27. When Does a Trace “Break” Between Manager and Worker?

| Symptom | Common cause | Verification |
| --- | --- | --- |
| Manager trace has producer span; worker starts a new root trace | Missing trace context injection/extraction | Inspect raw message headers and worker extractor |
| `traceparent` exists on Spring `MessageHeaders` but not on broker | `HeaderMapper`/converter stripped headers | Test AMQP/Kafka/JMS at wire level |
| Worker logs show right trace ID but backend fails to join spans | Copied string/MDC only without activating parent/link | Check SDK/propagator/consumer span |
| Worker has trace, but reply starts a new root trace | Context not injected on reply publish | Check reply adapter/callback |
| Local worker thread misses trace ID | Executor fails to propagate thread-local scope | Test `TaskExecutor` context |
| Trace never appears in backend | Sampling/exporter/collector issue | Check telemetry pipeline metrics/logs |
| Spans look right, yet manager still times out | Broken reply routing/correlation | Compare request IDs, `replyTo`, pending registry |
| Duplicate traces for the same request ID | Broker redelivery/retry or duplicate send | Check delivery attempts + business ledger |
| Span says “SUCCESS” despite DB rollback | Marked success at writer invocation | Instrument actual transaction outcome |
| Single trace contains millions of spans and gets truncated | Over-granular or trace lived too long | Span per chunk/partition, sampling/links |

**Ordered troubleshooting checklist:** (1) does the producer span exist? (2) did the request actually reach the broker? (3) wire headers? (4) worker extraction? (5) worker business outcome? (6) reply publication? (7) manager correlation? (8) exporter/sampler? Stepping through in order prevents false conclusions like “trace missing so message never arrived.”

## 28. Metrics Telling the Same Story

Traces may be sampled; aggregated metrics should cover every operation across the architecture:

| Metric | What does it distinguish? | Example threshold/alert |
| --- | --- | --- |
| `batch_manager_requests_dispatched_total` | Requests created/sent by manager | Sudden spike/drop vs expected throughput |
| `batch_manager_requests_pending` | Requests awaiting outcome | Sustained growth, approaching deadline |
| `messaging_publish_failures_total` | Broker send failures | Any sustained non-zero |
| `messaging_queue_age_seconds` | Wait time inside queue | P95/P99 exceeds SLA |
| `worker_requests_received_total` | Messages received by consumer | Mismatch with dispatch over sufficient window |
| `worker_processing_duration_seconds` | Worker compute/DB | Rising P95/P99 |
| `worker_db_commit_duration_seconds` | Commit/lock contention | Rising even while queue age is low |
| `worker_transaction_rollbacks_total` | DB rollbacks/retries | Spike after deploy/load increase |
| `worker_replies_published_total` | Replies published by worker | Lower than committed operations warrants investigation |
| `manager_replies_correlated_total` | Replies matched to valid requests | Lower than replies received |
| `manager_replies_stale_total` | Late/wrong-execution replies | Spikes during restarts/timeouts |
| `broker_redelivery_total` | Transport retries/ACK uncertainty | Spikes when workers crash |
| `job_step_execution_failed_total` | Failed step metadata | Break down by role/logical step |
| `worker_outcome_unknown_total` | Uncertain commit/ACK | Requires reconciliation |
| `telemetry_export_failures_total` | Trace exporter/collector errors | Traces may drop while job continues running |

**Calculation caveat:** never expect `requests dispatched == replies correlated` at every instant due to in-flight requests, timeouts, skips, failed messages, and retries; account for **time windows, logical IDs, and transport semantics**. Likewise, never treat retry-attempt counts as logical business operation counts.

### Useful Latency Breakdowns

~~~text
manager send latency
  + broker queue/transport wait
  + worker receive/deserialize
  + worker business processing
  + DB transaction/commit
  + reply publish/transport
  + manager receive/correlation delay

  ~= end-to-end observed request duration
~~~

The `~=` highlights that clocks, overlap, and measurements may **not add up exactly**. In particular, timestamps across different hosts suffer from clock skew; use span durations/monotonic clocks for intra-process timings and synchronized clocks when comparing timestamps across hosts.

## 29. Separating Performance Problems from Correctness Problems

A slow worker can stem from very different causes requiring different responses:

| Trace/metric pattern | Likely explanation | Verification action |
| --- | --- | --- |
| High queue wait, low worker processing | Too few consumers, broker backlog | Check worker count, prefetch/consumer concurrency |
| High worker processing, high CPU | CPU-bound processor | Profile/scale workers, inspect GC |
| High worker processing, high DB wait | DB bottleneck/indexes/locking | Inspect query plans, pool/lock metrics |
| Slow manager chunk building, idle workers | Manager reader/serialization bottleneck | Profile manager reader, chunk size/prefetch |
| Fast request publish, slow reply | Worker/reply routing or timeout | Inspect worker spans + reply queue |
| Rising duplicates/redeliveries | ACK uncertainty, worker crashes | Inspect broker/config and idempotency |
| StepExecution COMPLETED yet missing output | Data correctness/skip/filter/commit config | Reconcile before scaling workers |
| Exporter errors, traces missing | Broken observability pipeline | Check collector/exporter; do not assume job failed |

**Adding more workers does not always improve throughput**: if the DB is the bottleneck, adding workers can worsen lock contention/pool waits and lengthen P99. Use traces to identify the **largest latency segment**, then benchmark while reconciling business outputs.

## 30. Security and Protecting Trace Context

Headers like `traceparent`/`tracestate`/`baggage` cross service boundaries, so:

- **Never let arbitrary upstream callers inject unchecked baggage** containing PII/credentials into internal systems. Baggage can propagate across multiple services and exporters.
- Enforce an allowlist and size limits for custom baggage; never copy full `JobParameters` or `ExecutionContext` into headers.
- Never attach raw item payloads, account numbers, emails, full file paths with sensitive data, SQL bind values, or tokens as span attributes.
- At untrusted boundaries, decide whether to **distrust/start a fresh trace context** and link via span links/log references per threat model; never let trace data influence authorization.
- Never treat trace IDs, correlation IDs, or `replyTo` headers as proof that the sender is authenticated or authorized to act on a tenant.
- Restrict access to tracing backends/logs, enforce retention policies, and audit who views traces containing operational metadata.
- Never echo/broadcast unauthorized headers through middleware replies; audit outbound mappers.
- Avoid **span names/tags with unbounded cardinality** that an external sender could exploit to inflate telemetry costs.
- Monitor exporter buffers/sampling and rate limits so telemetry never applies direct backpressure onto business processing.

**Telemetry must support production, not fail jobs just because a collector is temporarily unavailable**, unless your organization has an explicit compliance contract specifically designed and tested for that requirement.

## 31. Testing Local Partitioning: Context Must Not Break Across Threads

Before testing a broker, build a simple test for **manager → TaskExecutor → worker StepExecution** within the same JVM:

~~~text
Manager starts Observation/Span with traceId=T.
Partitioner creates 4 ExecutionContexts.
TaskExecutorPartitionHandler dispatches the workers.
Worker:partition0 and worker:partition1 log traceId.
Assert:
  at least two workers actually run concurrently,
  worker trace context is propagated or linked properly,
  each worker has its own StepExecutionId/partitionName,
  business output matches the expected set.
~~~

**Do not use `InheritableThreadLocal` as a general solution**: pool threads are created/reused outside task submission time, so a new request's context may fail to propagate and old context may leak into the next task.

### Choosing an Appropriate Test-Only Probe

Attach a `StepExecutionListener` to the **worker step** to record metadata:

~~~java
final class WorkerTraceProbe implements StepExecutionListener {
    private final ConcurrentMap<Long, String> observedTraceIds =
            new ConcurrentHashMap<>();
    private final Tracer tracer;

    WorkerTraceProbe(Tracer tracer) {
        this.tracer = tracer;
    }

    @Override
    public void beforeStep(StepExecution execution) {
        Span active = tracer.currentSpan();
        observedTraceIds.put(
                execution.getId(),
                active == null ? "MISSING" : active.context().traceId());
    }

    Map<Long, String> snapshot() {
        return Map.copyOf(observedTraceIds);
    }
}
~~~

**Limitation:** this listener only captures the active span at `beforeStep` time; if tracing instrumentation intentionally starts a span **after** this callback, `MISSING` alone does not prove the entire worker lacks a trace. Place probes at the **exact point** after extraction/wrapping guaranteed by your architecture. The `Tracer` bean must be configured; `Span` in this example is `io.micrometer.tracing.Span`.

**Assertions must match your propagation policy:** if the local `TaskExecutor` preserves the same trace, trace IDs should match the manager's trace; if the design uses a new trace + span links, verify the links rather than forcing equality. Never merge all worker steps into one span and hide concurrency.

## 32. Wire-Level Testing: `traceparent` Must Cross a Real Broker

A minimal integration test for remote chunking:

1. Start a real broker via Testcontainers or a controlled integration environment, with separate manager and worker JVMs.
2. Configure a test tracing bridge/exporter and an **SDK-compatible** collector/in-memory exporter.
3. Manager creates a request with a stable `requestCorrelationId`, and instrumentation injects W3C `traceparent`.
4. Have the test intercept/inspect **message headers on the broker or consumer adapter**, not just Spring `MessageHeaders` at the sender.
5. Worker extracts context and records consumer and worker processing spans.
6. Worker writes idempotent business output, commits, and publishes a reply with matching correlation.
7. Manager receives the reply and updates request outcome; query JobRepository/DB to verify logic.
8. Retrieve exported spans and verify producer/consumer **parent or link relationships per policy**.

### Contract Assertions

~~~text
assert request.messageHeaders contains valid W3C traceparent
assert worker extracted trace context (not randomly generated context)
assert producer/consumer spans are related by parent/link
assert requestCorrelationId is identical across logical request/reply
assert manager's reply correlation accepts correct execution/chunk
assert business ledger has exactly one logical effect
assert JobRepository outcome matches committed worker result
~~~

**Do not assume span export is synchronous**: the SDK may buffer spans before flushing; integration tests must flush/await the exporter with a timeout and clean up to avoid flaky tests. Use isolated test broker instances/queues and clean up after tests; never use production topics/queues.

### An Intentional Pseudo-Test Separating Helpers

~~~java
@Test
void remoteChunkingCarriesTraceAndCorrelatesReply() throws Exception {
    String batchKey = "it-trace-remote-chunk-001";
    long chunkSequence = 17L;

    var send = testManager.dispatchChunk(batchKey, chunkSequence);
    var requestOnWire =
            testBrokerProbe.awaitRequest(send.requestId());

    assertNotNull(requestOnWire.header("traceparent"));
    assertEquals(send.requestId(),
            requestOnWire.header("requestCorrelationId"));

    var reply = testManager.awaitCorrelatedReply(send.requestId());
    assertEquals(send.requestId(), reply.correlationId());
    assertTrue(reply.matchedExpectedExecution());

    testTraceExporter.awaitRelatedProducerConsumerSpans(
            send.requestId());
    testBusinessRepository.assertLogicalChunkEffectsCorrect(
            batchKey, chunkSequence);
}
~~~

**The `testManager`, `testBrokerProbe`, `testTraceExporter`, and `testBusinessRepository` fixtures must be implemented by your test suite**; this code illustrates the **assertion contract**, not a built-in Spring Batch API. Tests must enforce explicit deadlines and configure sampling (typically an always-on sampler in tests).

## 33. Testing Dropped Headers, Converters, and Reply Paths

Create the following negative test cases:

| Case | Intentional fault | What the test must catch |
| --- | --- | --- |
| N01 | Outbound mapper strips `traceparent` | Broker request lacks header; worker starts a new root trace |
| N02 | `tracestate`/baggage dropped | Propagation keeps trace, while vendor/baggage policy changes in a controlled way |
| N03 | Wrong Kafka header encoding | Worker fails to extract context |
| N04 | JMS property mapper rejects header name | Missing context, clear error |
| N05 | Worker custom converter builds a new message without copying headers | Worker span disconnects from producer |
| N06 | Reply mapper drops correlation header | Manager times out/sees unknown reply even though trace remains |
| N07 | Reply mapper drops trace context | Reply trace splits; correlation must still succeed |
| N08 | `TaskExecutor` fails to propagate context | Local worker span becomes a root span |
| N09 | Exporter disabled | Job still succeeds; tracing backend receives no spans |
| N10 | Low probability sampling | Metrics and JobRepository still reflect full counts |

**N06 is especially critical:** losing correlation can **break the workflow**, not merely drop telemetry. N01/N07 primarily sever traces unless custom logic is wrongly coupled to tracing. Tests must demonstrate that difference.

### Checking Header Size

If baggage grows to hundreds of fields, brokers or downstream adapters may reject oversized headers. Test boundaries against broker limits and allowlists; never stuff raw `JobParameters`/payloads into baggage just for debugging.

## 34. Testing Worker Failures, Rollbacks, and Redeliveries

A failure-injection matrix:

| Scenario | Injection point | Evidence to verify |
| --- | --- | --- |
| F01. Worker crashes before read | After broker delivery | Consumer started, no business effect, message requeued per policy |
| F02. Crash before DB commit | Writer ran but transaction has not committed | Processing span may exist, business DB shows no effect |
| F03. Crash after commit before reply | Business DB durable, reply absent | New redelivery attempt; idempotent writer, manager does not fake success |
| F04. Reply broker unreachable | Worker finished processing | Reply publish failure, pending manager requests rise |
| F05. Late reply after restart | Execution ID changed | Manager rejects stale reply; trace links/references old attempt |
| F06. Duplicate reply | Same request replied twice | One logical completion, duplicate metric incremented |
| F07. Out-of-order replies | C17 slower than C18 | Matches by chunk sequence/execution, not FIFO |
| F08. Consumer deserialization failure | Malformed schema message | Routed to error flow/DLQ separately from business skip, no worker commit |
| F09. Broker redelivery | Inbound ACK unconfirmed | Multiple attempt spans, single logical business effect |
| F10. DB lock timeout | Worker processing hits slow DB | DB wait span/metrics, bounded retry/fail |
| F11. Quarantine insert failure | Skipped record audit cannot persist | No fake `COMPLETED`; follows worker failure policy |
| F12. Telemetry collector down | Cannot export traces | Business job follows policy; export failure metric increments |

**Simulating a “crash” by throwing `RuntimeException` inside a worker is not equivalent to killing the process**. When a process is killed after DB commit but before reply, transactions, ACKs, and `StepExecution` metadata may end up in different states. Include at least **one end-to-end test that kills the worker JVM** at that exact window and verifies recovery via the database/broker.

## 35. Testing Span Timing: Never Assume Identical Clocks Across Machines

In multi-JVM setups, each host/pod has its own clock. Subtracting a manager send timestamp from a worker receive timestamp in application code can yield **negative or wildly skewed values** when clocks drift.

**Do:**

- Use `Duration` measured by a monotonic clock within **one process** for local segments.
- Use broker queue age/lag metrics when the broker provides reliable timestamps.
- Synchronize NTP/clocks and account for tolerance when comparing wall-clock timestamps across hosts.
- When reading distributed traces, keep in mind that backends can render skewed spans due to clock drift.
- Never blindly subtract span start timestamps from two hosts to conclude a 20-second queue wait without verifying clock alignment.

A segmented trace:

~~~text
manager.publish attempt:       5 ms (local)
broker queue age:             19 s  (broker metric)
worker process:               70 ms (worker local)
worker DB commit:            300 ms (worker local)
reply publish:                10 ms (worker/broker instrumentation)
manager reply handling:        4 ms (manager local)
~~~

If end-to-end latency is 20 seconds, broker wait is likely the primary bottleneck. Always compare within the same request ID and timeframe rather than adding P99s from unrelated requests as exact arithmetic.

## 36. Role-Based Dashboards for Manager and Worker

Useful dashboards place these panes side by side:

**Manager pane**

- Current JobExecution/StepExecution status and dispatched partitions/chunks count.
- Pending request count, oldest pending age, and request timeout rate.
- Reply received/correlated/stale/unknown counts.
- Manager reader/serialization/publish durations and outbound errors.
- Trace links for the slowest requests using correlation IDs **in logs** (never as metric labels).

**Broker pane**

- Request/reply queues: backlog, oldest message age, consumers, deliveries/redeliveries.
- Publisher confirms, connection/channel errors, dead-letter queue depth.
- Kafka lag/rebalance/partition metrics or corresponding JMS provider metrics.
- Transport capacity and permissions verification.

**Worker pane**

- Active workers, executor/consumer concurrency, and request handling latency.
- Processor/writer/DB commit duration, transaction rollbacks/retries.
- Business effects applied/deduplicated/unknown.
- Worker StepExecution states and failures.
- Trace exemplars/samples for slow/error outcomes.

**Quality pane**

- Input/output record counts **and** key/value reconciliation status.
- Policy-driven skips/retries/quarantine; output idempotency conflicts.
- Job restart age, unknown outcomes, publication gate.

**Never let a pretty dashboard replace `JobRepository` or business validation**. Metrics/traces can be dropped or sampled; metadata/ledgers hold the final evidence.

## 37. Runbook: Manager Waiting on Worker with No Reply

1. **Scope the incident:** `JobInstanceId`, `JobExecutionId`, manager `StepExecutionId`, `partitionName/chunkSequence`, request correlation ID, and dispatch timestamp.
2. **Inspect manager trace/logs:** did the request build/send span execute? Did the publish API throw an error, or did the broker confirm it?
3. **Inspect the broker:** queue depth, oldest message age, consumer count, DLQ/deserialization failures, routing key, and `replyTo`.
4. **Check wire trace headers:** did `traceparent` pass through the outbound adapter/mapper? If not, it is an observability defect, though the message may still be processing.
5. **Inspect workers:** which worker JVM/pod received it, did the consumer span start, which step/chunk is active, and are there exceptions on `errorChannel`?
6. **Check the transaction:** did the DB effect commit, roll back, or remain uncertain? Query the business ledger and `StepExecution` rather than guessing from a `writer.write` span.
7. **Inspect replies:** did the worker publish a reply, does the broker hold a reply message, and did the manager's inbound reply adapter consume it?
8. **Check correlation:** verify request/reply IDs, job/step/chunk execution identity, and the pending registry; check whether another manager logged unknown/stale replies.
9. **Check retries/restarts:** are there broker redeliveries, manager timeouts, a new JobExecution, or a stale worker still running?
10. **Choose safe remediation:** retry using an idempotent protocol, reconcile metadata, quiesce/fence stale workers before re-dispatching, or fail/alert when outcomes are unknown.
11. **Verify completion:** JobRepository and business output show accurate states; replies reached the right logical request; zero duplicate effects.
12. **Close the incident:** document root cause, latency breakdown, idempotency conflicts, exporter/header mapping gaps, and tests to add.

### Example A — Worker Committed, Reply Lost

~~~text
manager request R42: DISPATCHED, pending 120 s
broker request: delivered, ACK status uncertain
worker trace: process done, db.commit verified
reply queue: publish failed
business ledger: operation R42 already applied

=> Do not blindly replay to "re-push the data."
   Retry/reconcile per request protocol, idempotent writer,
   manager completes only with a valid outcome.
~~~

### Example B — No Worker Trace Visible

~~~text
manager producer span: OK
broker request: sitting in queue 30 s
consumer count: 0
worker traces: none

=> Worker likely never received the message; check consumer
   availability/routing/permissions. Do not conclude
   "worker processing is slow" solely from a manager timeout.
~~~

**Never purge queues, force `JobRepository` to `COMPLETED`, or raise timeouts indefinitely** before reconciling commit state and the authoritative source of truth.

## 38. Anti-Patterns When Tracing Manager-Worker Interaction

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `traceId` as request correlation ID | Multiple requests share a trace; replies match wrongly | Independent correlation protocol |
| Only logging `traceId` | No producer/consumer links in tracing backend | Instrument/inject/extract real context |
| Marking span `SUCCESS` inside `ItemWriter.write` | Rollback after writer still shows success | Measure actual commit outcome separately |
| Holding a manager span open for hours across all chunks | Giant traces, timeouts/retention issues | Span per request/partition, links for async |
| One span per item in a 10M-record job | Telemetry overload/high cost | Span per chunk/partition plus sampling |
| Putting all `JobParameters` into baggage | PII/secret leaks, oversized headers | Allowlist, bounded baggage |
| Checking message headers only before the adapter | Broker mapper may have stripped context | Wire-level tests |
| Assuming all Spring Integration adapters auto-trace | Parent context lost when changing transports | Verify instrumentation per version/topology |
| Equating `reply ACK == DB COMMIT` | False success or duplicate retries | Distinguish milestones and check business ledger |
| Dropping JobExecution/StepExecution metadata | Hard to distinguish restarts/late replies | Attach IDs to logs/span attributes |
| Using per-chunk IDs as metric tags | Cardinality explosion | Low-cardinality labels |
| Skipping propagation across executors | Worker root traces / missing MDC | Context-aware executor/tests |
| Failing to clear MDC after task | Logs mix across JobExecutions | Scoped restore/cleanup |
| Testing only in-JVM `DirectChannel` | Misses broker header/ACK/reply failures | Multi-process broker integration tests |
| Concluding request wasn't sent because sampled trace is missing | Wrong diagnosis | Broker metrics + JobRepository/ledger |
| Retrying non-idempotent requests | Double business effects | Stable logical operation key + sink dedup |

## 39. Capstone Lab Exercise

Design two Spring Batch jobs on **Java 17+/Spring Batch 5.x**, using **separate manager/worker JVMs** and RabbitMQ (or equivalently configured Kafka/JMS), each with an immutable dataset and replay-safe business output.

**Part A — remote chunking**

1. Manager reads 10,000 items, chunks them by 200, and dispatches requests with `requestCorrelationId` and W3C context.
2. Worker extracts context, creates consumer/process spans, commits the DB, and publishes replies.
3. Instrument manager dispatch, worker receive, worker processing/commit, reply publish, and manager correlate.
4. Verify producer and worker spans carry valid parent/link relationships; keep correlation ID independent of trace ID.
5. Give three chunks varying processing times so replies arrive out of order; verify the manager still correlates properly.
6. Kill a worker after DB commit but before ACK/reply and let the broker redeliver; verify business effects are not duplicated.

**Part B — remote partitioning**

7. Manager creates four stable partitions; each worker receives a `StepExecutionRequest` with appropriate context metadata.
8. Trace worker `StepExecution` begin/end and chunk commits; cross-check `JobRepository`.
9. Inject a failure in `partition3`; verify the manager aggregates the failure properly while other workers may have committed.
10. Restart the `JobInstance`, distinguish old vs. new `JobExecution` IDs/`StepExecution` IDs, and reject stale replies.

**Part C — observability**

11. Intentionally strip `traceparent` in an adapter; detect the missing context with a wire-level test.
12. Intentionally strip the reply correlation header; prove an intact trace **cannot** rescue a broken protocol.
13. Simulate exporter/collector unavailability; verify the business job preserves accurate results while export failure metrics report errors.
14. Repeat with 10% sampling vs. always-on in tests; observe cost differences and `JobRepository` completeness.
15. Measure queue wait, worker CPU/DB commit, and reply latency to identify the bottleneck with evidence.

**Passing criteria:** end-to-end evidence across the **process/broker boundary**, accurate request/reply correlation, spans faithfully reflecting milestones, worker retries/restarts producing zero duplicate side effects, dashboards providing metrics for unsampled requests, and logs leaking no sensitive data.

## 40. Production Readiness Checklist

- [ ] Topology clearly identified: local partitioning, remote partitioning, or remote chunking.
- [ ] Traces/observations cover manager dispatch, broker publish/receive, worker processing, reply, and manager correlation.
- [ ] Trace/span IDs clearly separated from correlation ID, JobExecution/StepExecution, partition/chunk, and business idempotency keys.
- [ ] Spring Boot/Batch/Integration/Micrometer instrumentation and exporter verified **for the exact running version**.
- [ ] W3C `traceparent/tracestate` injected/extracted over **wire headers**; baggage governed by policy.
- [ ] Context propagated when `TaskExecutor` switches threads; MDC never leaks across tasks.
- [ ] Span operations named stably with low cardinality, using span links appropriately for async/redelivery.
- [ ] Business `COMMITTED` status never emitted from reader/processor/writer invocation before transaction commit.
- [ ] ACK, reply publish, reply receive, manager correlate, and `StepExecution` final outcome emit distinct signals.
- [ ] Late/duplicate/out-of-order replies recognized by protocol ID; restarts never match the wrong execution.
- [ ] Multi-manager reply routing tested; unknown correlations reported.
- [ ] Idempotent sink and business reconciliation in place for retry/redelivery/commit-unknown.
- [ ] Metrics independent of trace sampling, separating request attempts from logical business effects.
- [ ] Tracing exporter failures never compromise business correctness.
- [ ] No raw payloads, secrets, PII, or unbounded IDs in span names, metric labels, or baggage.
- [ ] Integration tests cover two JVMs/processes with a real broker, wire-level header mapping, reply paths, and worker process kill.
- [ ] Negative tests cover lost context, stale replies, redeliveries, rollbacks after writer, and exporter outages.
- [ ] Dashboards cover manager/broker/worker/quality; `JobRepository`/ledgers remain the source of truth for outcomes.
- [ ] Runbook follows dispatch → broker → worker → transaction → reply → correlation.
- [ ] Latency, queue backlog, DB wait, and throughput measured before deciding to add workers.

**Key takeaway:** **Tracing manager-worker interaction** is more than printing a `traceId` in logs. In Spring Batch scaling, you must trace the **path of requests/chunks/partitions from the manager through middleware to workers and back**, distinguish every milestone (**send–receive–process–commit–reply–correlate**), and propagate trace context cleanly across network and thread boundaries. Correlation IDs, `JobRepository`, business idempotency, and reconciliation still govern correctness; tracing, metrics, and logs tell you **where things slow down, where they fail, and where evidence is missing** so you can operate parallel and distributed batch jobs safely.
