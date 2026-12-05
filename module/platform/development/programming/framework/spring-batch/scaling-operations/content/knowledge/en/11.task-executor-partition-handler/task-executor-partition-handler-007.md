# Proxy Step for Remote Invocation with TaskExecutorPartitionHandler

> **Chapter:** TaskExecutorPartitionHandler  
> **Scope:** Learn how to place a `Step` proxy on the manager side to forward partition execution calls to workers in another process; clearly distinguish this mechanism from default local partitioning, and choose the right remote partitioning solution when scaling Spring Batch for large-data workloads.

## 1. The Problem: Partitions Are Split, But Work Needs to Run on Another Machine

Suppose a job processes 20 million transaction records by `transaction_id`. The manager splits the key space into eight partitions. Each partition has an `ExecutionContext` containing its ID range, for example:

| Partition | `minId` | `maxId` | Intended Worker |
| --- | ---: | ---: | --- |
| `partition0` | 1 | 2,500,000 | Worker A |
| `partition1` | 2,500,001 | 5,000,000 | Worker B |
| `partition2` | 5,000,001 | 7,500,000 | Worker C |
| `partition3` | 7,500,001 | 10,000,000 | Worker A |
| ... | ... | ... | ... |

If you pass a normal business `Step` to `TaskExecutorPartitionHandler`, the partitions run on threads **inside the manager's JVM**. To leverage CPU, memory, or data source connections on other machines, you can supply the handler with a special `Step`: a **proxy step**.

The proxy step does not read or write business data. When the handler calls `proxyStep.execute(partitionStepExecution)`, the proxy sends a request to a remote worker, **waits for the outcome**, synchronizes execution state, and returns control to the handler.

This is an extensibility capability mentioned in the Spring Batch documentation: `TaskExecutorPartitionHandler` can accept a `Step` acting as a proxy for remote invocation. However, **remote transport, status-handling protocols, and failure correctness are not automatically implemented by this handler**.

## 2. Responsibilities of Each Component

In partitioning, three components have distinct responsibilities:

- **`Partitioner`:** Decides how to split input, producing `Map<String, ExecutionContext>` so each partition receives independent job slice parameters.
- **`PartitionStep` / `StepExecutionSplitter`:** Manages splitting `StepExecution` instances and coordinates with metadata for restarts.
- **`PartitionHandler`:** Decides **how and where** partitions execute and collects results so the manager can evaluate status.

`TaskExecutorPartitionHandler` is one implementation of `PartitionHandler`. It accepts a `TaskExecutor` and a `Step` via `setTaskExecutor(...)` and `setStep(...)`, then creates tasks that invoke `Step.execute(...)` for the assigned `StepExecution` instances.

When `Step` is a **real worker step**, work runs in the local process. When `Step` is a **remote proxy**, invoking the method still runs on a local thread, while business processing happens on a remote worker as defined by the proxy.

```mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        PS["PartitionStep"]
        P["Partitioner / splitter"]
        H["TaskExecutorPartitionHandler"]
        EX["TaskExecutor<br/>4 local threads"]
        PROXY["Step proxy<br/>execute(stepExecution)"]
        PS --> P --> H --> EX --> PROXY
    end
    PROXY -->|"RPC / message request"| NET["Network / broker"]
    NET --> WA["Remote Worker A<br/>business Step"]
    NET --> WB["Remote Worker B<br/>business Step"]
    WA -->|"Result / metadata"| PROXY
    WB -->|"Result / metadata"| PROXY
    PROXY --> H
    H --> PS
    PS <--> REPO[("Shared JobRepository")]
    WA <--> REPO
    WB <--> REPO
```

**Important:** The diagram illustrates a **custom design pattern**. `TaskExecutorPartitionHandler` does not create a broker, RPC endpoint, or remote worker by itself. If you want an out-of-the-box message-managed solution, Spring Batch Integration provides `MessageChannelPartitionHandler` and remote partitioning builders.

### Distinguishing Four Commonly Confused Objects

| Object | Meaning | Runs Business Logic Remotely? |
| --- | --- | --- |
| `StepExecution` | State of **one step execution attempt**: ID, status, counts, context | No; it is metadata |
| Worker `Step` | Business code: reader/processor/writer or tasklet | Yes, if the worker is deployed on another host |
| Proxy `Step` | Adapter receiving `execute(StepExecution)` and calling a remote endpoint | The proxy itself only coordinates |
| `TaskExecutorPartitionHandler` | Submits `Step.execute` calls to local threads and collects results | Does not perform RPC transport itself |

## 3. Contract of a Step Proxy

In Spring Batch **5.2.x**, the `org.springframework.batch.core.Step` interface has two core methods:

```java
String getName();
void execute(StepExecution stepExecution) throws JobInterruptedException;
```

`getName()` returns the step name; `execute(...)` receives the `StepExecution` created by the framework for the partition. A normal `Step` implementation is responsible for updating progress, status, and metadata for that execution.

A proxy must fulfill this contract **without performing business logic directly**, while:

1. Identifying the right worker step name and **`StepExecution` ID** created by the manager.
2. Sending the invocation to a remote worker over an agreed protocol with a stable correlation ID.
3. Not returning `COMPLETED` merely because the request was dispatched.
4. Waiting for the worker to finish or determining terminal status through `JobRepository`.
5. Ensuring the `StepExecution` returned for aggregation reflects the **final status and relevant counters**, not just the request-dispatch outcome. Data can be refreshed from the repository using `RemoteStepExecutionAggregator` before aggregation.
6. Handling timeouts, unreachable workers, duplicate requests, and deliberate interruptions.
7. Never storing an in-flight execution in a shared mutable field when the proxy is invoked concurrently.

### Why Returning Just HTTP 200 Is Wrong

`HTTP 200` proves the endpoint received the request or completed the HTTP handler—it **does not prove chunks committed or the partition reached COMPLETED**. If the proxy returns as soon as the worker queues the work, `TaskExecutorPartitionHandler` may aggregate an incomplete result; the next job step could start while target data is still missing.

If the proxy operates over asynchronous messaging, there must be a mechanism to **await replies**, **poll metadata**, or use a `PartitionHandler` implementation designed for that model.

## 4. Java Example: Manager Configuring TaskExecutorPartitionHandler with a Proxy Step

The example below uses **Spring Batch 5.2.x, Java 17**. It shows the exact spot where a worker `Step` is swapped for a proxy. The remote gateway is an **application-implemented SPI**; this is an integration skeleton, not a complete RPC application.

```java
package com.example.batch.partition;

import org.springframework.batch.core.JobInterruptedException;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.StepExecution;

// Proxy does not store StepExecution in a shared mutable field.
public final class RemoteInvoiceProxyStep implements Step {

    private final String stepName;
    private final RemotePartitionGateway gateway;

    public RemoteInvoiceProxyStep(
            String stepName, RemotePartitionGateway gateway) {
        this.stepName = stepName;
        this.gateway = gateway;
    }

    @Override
    public String getName() {
        return stepName;
    }

    @Override
    public void execute(StepExecution stepExecution)
            throws JobInterruptedException {
        // Must BLOCK until reaching a terminal state,
        // synchronizing results and errors back into the incoming StepExecution.
        gateway.executeAndSynchronize(stepExecution);
    }

    public interface RemotePartitionGateway {
        void executeAndSynchronize(StepExecution stepExecution)
                throws JobInterruptedException;
    }
}
```

**`executeAndSynchronize(...)` is only a custom interface contract.** Without an implementation, this call cannot perform a remote invocation. A production implementation must ensure:

- Extract `jobExecutionId`, `stepExecutionId`, worker step name, and partition key from `StepExecution`. Do not treat these as arbitrary caller-editable inputs.
- The worker loads execution details from the **shared `JobRepository`**, applies the `ExecutionContext` persisted by the manager, executes the matching business step, and updates metadata.
- The manager/proxy determines the final outcome; the `StepExecution` returned to the handler must remain consistent with the repository record, including `BatchStatus`, `ExitStatus`, and counters needed for aggregation.
- If the worker finished but the network timed out, the gateway must not blindly launch another execution for the same ID; it must first check the repository and idempotency/fencing rules.
- If the worker failed, the outcome must reflect a **failed status or propagated error**, never be treated as complete.

Synchronizing a mutable `StepExecution` received from the manager with the record updated by a remote worker is the hard part. Do not simply call `stepExecution.setStatus(COMPLETED)` to "let the handler move on"; that hides errors and drops counters. Therefore, for standard distributed needs, prefer the official remote partitioning components in Section 8.

### Manager Beans Using the Proxy

```java
package com.example.batch.partition;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.partition.PartitionHandler;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.RemoteStepExecutionAggregator;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class InvoicePartitionManagerConfig {

    @Bean
    public Partitioner invoiceRangePartitioner() {
        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be > 0");
            }

            // 1..1_000_000 is illustrative data only.
            final long maxId = 1_000_000L;
            long size = (maxId + gridSize - 1) / gridSize;
            Map<String, ExecutionContext> result = new LinkedHashMap<>();

            for (int i = 0; i < gridSize; i++) {
                long min = i * size + 1;
                if (min > maxId) {
                    break;
                }
                long max = Math.min(maxId, min + size - 1);
                ExecutionContext ctx = new ExecutionContext();
                ctx.putLong("minId", min);
                ctx.putLong("maxId", max);
                result.put("partition" + i, ctx);
            }
            return result;
        };
    }

    @Bean
    public ThreadPoolTaskExecutor proxyInvocationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("partition-proxy-");
        return executor;
    }

    @Bean
    public Step remoteInvoiceProxyStep(
            RemoteInvoiceProxyStep.RemotePartitionGateway gateway) {
        return new RemoteInvoiceProxyStep("invoiceWorkerStep", gateway);
    }

    @Bean
    public PartitionHandler invoicePartitionHandler(
            @Qualifier("remoteInvoiceProxyStep") Step proxy,
            @Qualifier("proxyInvocationExecutor")
                    ThreadPoolTaskExecutor executor) {
        TaskExecutorPartitionHandler handler =
                new TaskExecutorPartitionHandler();
        handler.setStep(proxy);
        handler.setTaskExecutor(executor);
        handler.setGridSize(8);
        return handler;
    }

    @Bean
    public Step invoiceManagerStep(
            JobRepository repository,
            JobExplorer jobExplorer,
            @Qualifier("invoiceRangePartitioner") Partitioner partitioner,
            @Qualifier("invoicePartitionHandler") PartitionHandler handler) {
        return new StepBuilder("invoiceManagerStep", repository)
                .partitioner("invoiceWorkerStep", partitioner)
                .partitionHandler(handler)
                // Re-read StepExecutions from the repository during aggregation:
                // the proxy may hold stale in-memory metadata.
                .aggregator(new RemoteStepExecutionAggregator(jobExplorer))
                .build();
    }
}
```

Reading the configuration in order:

1. `invoiceRangePartitioner` splits the ID space into **non-overlapping** ranges and puts `minId`/`maxId` into each partition's `ExecutionContext`.
2. `invoiceManagerStep` is a `PartitionStep`. The framework creates `StepExecution` instances named like `invoiceWorkerStep:partition0`, `invoiceWorkerStep:partition1`, etc.
3. `TaskExecutorPartitionHandler` invokes **the same proxy Step bean** across multiple threads in the manager; the proxy must be stateless or concurrency-safe.
4. Each proxy call performs a **blocking remote invocation**. With a blocking gateway, four manager threads can wait on at most roughly four concurrent requests per the executor settings.
5. `RemoteStepExecutionAggregator(jobExplorer)` refreshes statuses/counters from the repository during aggregation. It **does not replace waiting for workers to finish**, nor does it solve timeouts or duplicate requests on its own.
6. `gridSize=8` hints at eight partitions; the number of remote workers can be smaller or larger depending on load balancing and infrastructure capacity.
7. Actual workers must implement a step with the **matching logical name** `invoiceWorkerStep` and read the same `minId`, `maxId` keys; workers must never read the entire dataset.

**Limitations:** This example omits gateway, broker/RPC, worker-side listener, full job, and datasource beans. The config only demonstrates attaching a **Step proxy** to the handler. Never deploy this skeleton as-is to production without implementing the status protocol and testing network drops.

## 5. What Must a Remote Invocation Request Contain?

Sample message/DTO reference (illustrative format, **not** an automatic Spring Batch contract):

```json
{
  "requestId": "invoiceJob-410-step-917",
  "jobExecutionId": 410,
  "stepExecutionId": 917,
  "workerStepName": "invoiceWorkerStep",
  "correlationId": "invoiceJob-410-step-917",
  "schemaVersion": 1
}
```

**No need to send the full `StepExecution` or large business payloads** if workers read metadata from `JobRepository`. The request can carry only the required IDs so the worker looks up the pre-persisted partition context. With Spring Batch Integration's `StepExecutionRequest`, Spring Batch uses its own protocol; the DTO above simply illustrates what a custom gateway may need.

| Field | Purpose | Rule |
| --- | --- | --- |
| `requestId` | Request identifier for deduplication | Stable when resending the same execution |
| `jobExecutionId` | Identifies the job run | Must exist in repository |
| `stepExecutionId` | Identifies the partition execution | Must belong to the corresponding job |
| `workerStepName` | Resolves the right Spring Batch Step on the worker | Whitelist allowed names; never execute arbitrary names |
| `correlationId` | Correlates requests with results/logs | Do not treat as proof of commit |
| `schemaVersion` | Supports protocol compatibility | Validate before executing |

`minId` and `maxId` are created by the manager inside each partition's `ExecutionContext` and persisted by the batch infrastructure. The worker retrieves context from the repository-loaded `StepExecution`, avoiding trusting arbitrary ID ranges passed by callers.

The final response should carry enough information to determine status, for example:

```json
{
  "requestId": "invoiceJob-410-step-917",
  "stepExecutionId": 917,
  "status": "COMPLETED",
  "exitCode": "COMPLETED",
  "readCount": 125000,
  "writeCount": 124980,
  "skipCount": 20
}
```

Numbers are illustrative only. `BatchStatus` and `ExitStatus` have distinct meanings; do not rely solely on a simple string code during aggregation. **The repository is the primary source of truth for state**, while responses serve to notify and correlate outcomes.

## 6. Worker Receiving the Request and Executing the Business Step

The worker must run an actual data-processing `Step`, for example:

```java
@Bean
@StepScope
public ItemReader<Invoice> partitionReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId,
        DataSource dataSource) {
    // Create a JDBC paging reader with WHERE id BETWEEN minId AND maxId
    // and ORDER BY a unique, stable key. Implemented by the application.
    return createPagingReader(dataSource, minId, maxId);
}
```

**This snippet only illustrates context binding:** `Invoice` and `createPagingReader` must be implemented. `@StepScope` gives each partition a reader bound to its `StepExecution`. The worker still needs proper transaction management, writers, checkpoints, and a consistent job repository.

When a remote request arrives, the worker should:

1. Validate the request and confirm the step name is whitelisted.
2. Look up `StepExecution` by `jobExecutionId` + `stepExecutionId` from `JobRepository`.
3. Ensure the execution is not already running or completed contrary to the request; prevent two workers from processing the same partition upon redelivery.
4. Resolve the matching business `Step` (e.g., via `StepLocator`) and execute it with the proper `ExecutionContext`.
5. Persist accurate metadata and outcomes, returning the correlated response.
6. If the process crashes mid-flight, use metadata/restart protocols to distinguish running, failed, and unstarted executions.

Do not build the entire machinery from scratch when Spring Batch Integration is available. `StepExecutionRequestHandler` is the component that receives `StepExecutionRequest` and executes the worker step in Spring Integration remote partitioning.

## 7. Transactions, Restart, and Network Failures: Three Things Never to Confuse

A proxy running on a manager thread **does not propagate the manager's transaction to the worker**. The worker opens its own transactions for its chunks/tasklets using the worker's `PlatformTransactionManager`.

```mermaid
sequenceDiagram
    participant M as Manager/proxy
    participant R as Shared JobRepository
    participant N as Network
    participant W as Remote worker
    M->>R: Create StepExecution ID 917
    M->>N: Request execute ID 917
    N->>W: Receive request
    W->>R: Load StepExecution + ExecutionContext
    W->>W: Run chunks in worker TX
    W->>R: Update COMPLETED / FAILED
    W-->>M: Reply or polled metadata
    M->>R: Reconcile results and aggregate
```

### Critical Failure Modes

| Incident | What **Can** Happen | How to Handle |
| --- | --- | --- |
| Manager times out before worker finishes | Worker keeps running and may commit after timeout | Check the repository; never assume timeout means the worker stopped |
| Request delivered twice | Two workers attempt to claim the same `StepExecution` | Deduplicate requests, use claim/lease/fencing, and make writers idempotent |
| Worker commits data then dies before replying | Data is written, manager never sees the result | Use the repository to separate commit state from status; controlled restart |
| Worker updates repository but network drops reply | Job may reach terminal status even though proxy never received the reply | Poll/read back metadata; never overwrite status to FAILED/COMPLETED blindly |
| Manager crashes mid-run | Some partitions finished, others unknown | Restart `JobInstance`, inspect per-partition `StepExecution` |
| RPC rejected because pool is full | A partition never gets executed | Apply backpressure, bounded dispatch retries, and clear error reporting |
| Two partitions have overlapping data ranges | Duplicate writes or record conflicts | Validate `Partitioner`, business keys, and slice boundaries |

**Restart is not exactly-once for all side effects.** Spring Batch uses `JobRepository` to track executions and skip already-completed steps per restart rules, yet if a remote worker triggers non-transactional side effects (HTTP, email, messaging), you still need idempotency, outbox patterns, deduplication, and reconciliation.

If a remote invocation is running and the manager **times out**, no Java `cancel()` call guarantees aborting a transaction on another host. Cancellation requires an explicit protocol supporting cancellation signals, heartbeats, and persisted state.

## 8. Recommended Solution for Standard Remote Partitioning

In systems using Spring Batch Integration, a built-in alternative that avoids hand-rolling a `Step` proxy is:

- **Manager:** `RemotePartitioningManagerStepBuilder` builds a manager step with `MessageChannelPartitionHandler`. Requests flow over Spring Integration channels; results arrive via reply aggregation or repository polling.
- **Worker:** `StepExecutionRequestHandler` pairs with `StepLocator` to resolve and run the worker step, sharing `JobRepository` for state management.
- **Transport:** JMS, AMQP, or suitable messaging middleware, with channel adapters, correlation, timeouts, and error handling.

Example manager skeleton using **Spring Batch Integration 5.2.x**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilder;
import org.springframework.messaging.MessageChannel;

// requests and replies are Spring Integration channels wired to a
// message broker via adapters, not bare channel beans alone.
@Bean
Step remoteInvoiceManager(
        JobRepository repository,
        Partitioner invoiceRangePartitioner,
        @Qualifier("outgoingRequests") MessageChannel requests,
        @Qualifier("incomingReplies") MessageChannel replies) {

    return new RemotePartitioningManagerStepBuilder(
                    "remoteInvoiceManager", repository)
            .partitioner("invoiceWorkerStep", invoiceRangePartitioner)
            .gridSize(8)
            .outputChannel(requests)
            .inputChannel(replies)
            .build();
}
```

This snippet **cannot run standalone**: it requires `spring-batch-integration`, Spring Integration transport, channels, worker processes, a shared database, reply correlation, and timeouts. On the worker side, route requests to `StepExecutionRequestHandler`, declare the `invoiceWorkerStep` bean with the matching name, and send replies back to the manager.

In the reply aggregation model, correlation headers must survive broker adapters. In the repository polling model, the manager needs access to worker metadata, sensible `pollInterval`/`timeout` settings, and terminal-state awareness. Never design infinite message retries when a worker already finished and only the reply was lost.

### When Does a Custom Proxy Still Make Sense?

A proxy Step remains valuable when:

- Infrastructure already relies on **internal RPC** (gRPC, custom HTTP services) with a reliable contract to wait for terminal outcomes.
- The platform has a proprietary worker scheduler that Spring Integration adapters do not cover.
- You need to invoke a non-Spring-Batch execution engine while keeping the manager on the partitioning model; in that case, build an equivalent status/counter bridge contract.

In return, the application owns timeouts, deduplication, leasing/fencing, `StepExecution` synchronization, and error observability. If you only want to distribute Spring Batch worker steps over a queue, `MessageChannelPartitionHandler` usually cuts implementation and maintenance effort substantially.

### Spring Batch 6 Also Introduces RemoteStep

Starting in Spring Batch 6.0, the framework adds `RemoteStep` for **remote step execution** via Spring Integration. That allows running **a single step** remotely like an ordinary job step; it is distinct from splitting **one step into multiple partitions**. When designing on Spring Batch 6, review both `RemoteStep` and remote partitioning to pick the right fit, checking APIs for your exact 6.x version.

## 9. Tuning: Grid Size, Thread Count, and Remote Worker Count

`gridSize` does not always equal remote worker count. For instance, with `gridSize=16`, four proxy threads on the manager, and eight remote workers in the cluster: the manager can dispatch/await at most roughly four concurrent calls if the gateway is **blocking**. The sixteen partitions are scheduled according to handler and infrastructure capacity.

Three capacity tiers must be evaluated together:

1. **Manager executor:** proxy threads waiting on remote responses, queue depth, and task rejections.
2. **Remote workers:** concurrent tasks/partitions, CPU, RAM, connection pools, and API limits.
3. **Data:** range splitting, skew in record counts or processing cost, row lock contention, I/O, and partition size.

```text
Total job duration ≈ slowest partition duration under dispatch schedule
                   + coordination / network / aggregation overhead
                   + resource wait time
```

This is a qualitative estimate. If one partition holds IDs with massive data while another is nearly empty, adding workers barely reduces the **critical path**. For skewed sources, consider partitioning by volume/estimated cost, hash keys, or dynamic ranges with explicit checkpoints.

### Hypothetical Measurement Example

| Grid Size | Manager Proxy Threads | Remote Workers | Hypothetical Time | What to Verify |
| ---: | ---: | ---: | ---: | --- |
| 4 | 4 | 4 | 18 min | Partitioning baseline |
| 8 | 4 | 4 | 16 min | Smaller partitions, yet concurrency unchanged |
| 8 | 8 | 8 | 10 min | Added workers and matching resources |
| 32 | 8 | 8 | 13 min | Dispatch, repository/DB, and network overhead grew |

These numbers are not benchmarks. Never increase `gridSize`, pool size, and worker count simultaneously and guess why performance changed. Vary one parameter at a time, test on the same dataset, and compare **successfully committed** throughput.

## 10. Thread Safety and Resource Protection

With `TaskExecutorPartitionHandler` + proxy, the manager can invoke `execute(...)` concurrently on **the same proxy Step instance**. Therefore:

- The proxy must never store `currentStepExecution`, `lastRequest`, or `currentPartition` in shared mutable fields.
- The gateway/RPC client must be thread-safe; otherwise, use per-invocation clients or a bounded client pool.
- Each request uses its own correlation ID; never pull the current request from a `ThreadLocal` if thread pools hand off tasks.
- Worker steps must not share reader cursor state across partitions. `@StepScope` isolates state per partition `StepExecution`, though it does not replace thread-safety controls inside a multi-threaded step.
- The worker's transaction manager handles transactions in the worker process/thread. JDBC connections and `EntityManager` instances cannot be "shipped" from the manager over RPC.
- Never log full payloads, secrets, or PII in messages; authenticate workers and restrict callable step names.
- When both worker and manager update metadata, establish clear ownership per update so stale statuses/counters are never overwritten.

**`Step` contract note:** Javadoc warns against assuming every `Step` instance is safe for concurrent `execute` reuse. The proxy shown is **stateless**, yet every gateway and lifecycle hook involved must also be concurrency-safe. Actual worker steps running on remote processes/hosts should maintain independent instances and contexts.

## 11. Observing Remote Invocations by StepExecution ID

Each partition should correlate three kinds of signals:

| Signal | Fields to Record | Purpose |
| --- | --- | --- |
| Manager logs | `jobExecutionId`, `stepExecutionId`, partition name, `requestId`, destination | Trace dispatch, timeouts, and dispatch queues |
| Worker logs | Same `stepExecutionId`, worker node, exception class, chunk duration | Investigate business processing |
| Batch metadata | `BatchStatus`, `ExitStatus`, read/write/skip/rollback counters, start/end | Verify results and restarts |
| Metrics | queue depth, active threads, p95 RPC, partition duration, retries/timeouts, throughput | Locate system bottlenecks |
| Traces (if enabled) | trace/span IDs linking processes | Separate network wait from DB processing |

Example logs:

```text
2026-11-26T02:00:00Z INFO  manager stepExecutionId=917 partition=partition0
                           requestId=invoiceJob-410-step-917 event=dispatch
2026-11-26T02:00:01Z INFO  worker-A stepExecutionId=917 event=step_start
2026-11-26T02:00:16Z INFO  worker-A stepExecutionId=917 read=125000 write=124980
                           skip=20 status=COMPLETED
2026-11-26T02:00:16Z INFO  manager stepExecutionId=917 event=aggregate status=COMPLETED
```

Values are illustrative. Never put `stepExecutionId` or `requestId` as a **Prometheus metric label** due to unbounded cardinality; keep IDs in structured logs or trace attributes and use low-cardinality metric tags like `jobName`, `stepName`, `status`, and `workerRole`.

Track **dispatch wait** separately from **remote processing**. If many manager threads sit blocked waiting while workers show idle CPU, the bottleneck likely sits in the broker, RPC client, connection pool, or blocking wait mechanism rather than chunk processing.

## 12. Choosing TaskExecutorPartitionHandler + Proxy vs. Alternatives?

| Architecture | Best Used When | Cost / Trade-off |
| --- | --- | --- |
| `TaskExecutorPartitionHandler` + local worker `Step` | One JVM has sufficient resources; step splits into independent partitions | Bounded to one process; still requires thread-safety discipline |
| `TaskExecutorPartitionHandler` + custom proxy `Step` | Existing remote invocation fabric needs a `Step.execute` adapter | You own the entire status, timeout, and recovery contract |
| Spring Batch Integration remote partitioning | Need to distribute Spring Batch workers over message channels | Requires broker setup, correlation, shared repository, and worker ops |
| `RemoteStep` (Spring Batch 6+) | Need to run **a single step** remotely without splitting into partitions | Version-dependent API and messaging orchestration |
| Remote chunking | Want reader on manager, shipping chunks to remote processor/writer workers | Manager can become read bottleneck and must manage delivery |
| Multi-threaded step | Workload has independent chunks within the same JVM | Reader/writer thread safety and restart behavior need testing |

**Practical rule:** If data splits by ID ranges and each worker can read source and write target independently, remote partitioning is the natural model. If workers only receive chunks already read by the manager without running their own readers, that aligns with remote chunking. If there are just a few independent business branches, parallel steps may be simpler.

## 13. Verification Workflow and Practice Labs

**Lab 1 — Local baseline.** Build a `Partitioner` splitting IDs into four fixed ranges. Use `TaskExecutorPartitionHandler` with a local worker `Step` and a four-thread pool. Verify four distinct `StepExecution` instances, accurate range reads/writes, and independent commits.

**Lab 2 — Swap Step for a proxy.** Replace `handler.setStep(workerStep)` with `handler.setStep(proxyStep)`. Build a simulated gateway: each request reaches an isolated test worker with artificial latency and returns a terminal status. Verify the manager **does not aggregate early** before all invocations complete; returned `StepExecution` objects must carry matching statuses and counters.

**Lab 3 — Lost reply.** Let the worker commit, then deliberately drop the reply. Manager times out; query the shared `JobRepository` before deciding to retry—never re-run a partition solely due to a network drop.

**Lab 4 — Duplicate request.** Send two messages with the same `jobExecutionId`/`stepExecutionId`. Use unique business keys, claim/fencing, or proper idempotency mechanisms to ensure side effects never run twice.

**Lab 5 — Worker crash/restart.** Kill one worker mid-chunk while other partitions finish. Restart the same `JobInstance`, reconcile all source/target IDs, verify incomplete `StepExecution` instances resume properly, and confirm `COMPLETED` partitions are not double-written.

**Lab 6 — Load test.** With 1 million items, benchmark combinations of `gridSize=4/8/16`, manager pool `2/4/8`, and remote workers `2/4/8`; measure duration, DB connection pool, CPU, RPC latency, queue depth, and partition retries. Pick the configuration from measured data.

### Acceptance Checklist

- [ ] Proxy acts purely as a `Step.execute(...)` adapter without directly running read/write logic when targeting remote execution.
- [ ] Manager and workers agree on `JobRepository`, step names, partition names, and `ExecutionContext`.
- [ ] Gateway returns only when remote execution reaches terminal state or failure is explicitly surfaced.
- [ ] Timeouts are never assumed to mean "the worker definitely stopped."
- [ ] Requests carry correlation IDs and deduplication guards; writers are idempotent.
- [ ] Proxy and RPC clients are safe under concurrent multi-threaded invocation.
- [ ] Logs include `stepExecutionId` on both manager and workers, alongside pool/broker/DB metrics and hung-partition alerts.
- [ ] Tested failure/restart, lost replies, duplicate deliveries, and repository state drift.
- [ ] Evaluated `MessageChannelPartitionHandler` before writing a full custom proxy.

## 14. Official Documentation

- [Spring Batch 5.2 — Scaling and Parallel Processing: Partitioning / TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — TaskExecutorPartitionHandler Javadoc](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html)
- [Spring Batch 5.2 — Step interface Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/Step.html)
- [Spring Batch 5.2 — RemoteStepExecutionAggregator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/RemoteStepExecutionAggregator.html)
- [Spring Batch 5.2 — Spring Batch Integration, remote partitioning package](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/package-summary.html)
- [Spring Batch 5.2 — RemotePartitioningManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html)
- [Spring Batch 6 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html)
- [Spring Batch 6 — Remote Step execution](https://docs.spring.io/spring-batch/reference/scalability.html)

> **Version note:** This lesson uses Spring Batch **5.2.x** to illustrate `Step`, `TaskExecutorPartitionHandler`, and `RemotePartitioningManagerStepBuilder`. Spring Batch 6 introduces `RemoteStep` and includes package/API changes. The gateway/DTO examples are explicitly **design patterns**, not runnable end-to-end implementations; consult the exact dependencies and Javadoc for your deployment version.

**Key takeaway:** `TaskExecutorPartitionHandler` orchestrates **`Step` calls on local threads**. Supplying a `Step` proxy turns those calls into remote invocations, but the application must ensure worker completion, accurate `StepExecution` synchronization, and safe recovery across network failures. For standard remote partitioning, Spring Batch Integration provides built-in message orchestration worth evaluating before building a custom proxy.
