# Avoid Unbounded Queues: Backpressure When Scaling Spring Batch

A Spring Batch manager reads data faster than workers can write to the database. Initially, the job looks healthy: CPU is low, requests are dispatched steadily, and no exceptions appear. After a few minutes, waiting tasks/messages climb continuously, the JVM heap balloons, garbage collection pauses lengthen, and the broker holds thousands of unacknowledged messages. Eventually the manager or a worker hits `OutOfMemoryError` / `OOMKilled` and the job must restart. **The root cause is not necessarily a lack of RAM: the system allowed the producer to generate work faster than consumers could process it inside a virtually unbounded queue.**

The lesson **"Avoid Unbounded Queues"** belongs to the **Backpressure** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is to scale Spring Batch on large data workloads via **multi-threaded steps, parallel steps, partitioning, and distributed models** without sacrificing correctness on retry/restart. You will learn how to identify queue boundaries, size capacity by memory/SLA, apply **bounded blocking, controlled rejection, or producer throttling**, measure throughput and latency, design a durable work queue for process crashes, and overload-test before production.

Examples use **Java 17+, Spring Batch 5.2.x, Spring Framework 6.2.x, Spring Integration 6.2.x, RabbitMQ, and PostgreSQL**. Configurations and numbers are **practice examples**, not fixed recommended thresholds. Components like `lease`, `outbox`, `admission controller`, and `reconciler` are presented as supplementary application designs, not built-in Spring Batch features.

## 1. Why Are "Unbounded Queues" Not Truly Unbounded?

Java collections and queues are still bounded by **heap, object sizes, OS resources, and integer capacity**. In practice, however, a queue with capacity `Integer.MAX_VALUE` behaves as **effectively unbounded relative to the workload**: it can exhaust process memory long before reaching its maximum element count.

```mermaid
flowchart LR
    R["Fast reader / producer"] --> Q["Unbounded in-memory queue"]
    Q --> W["Slow worker / DB"]
    Q -. "Unbounded accumulation" .-> H["Heap + GC + OOM"]
    H --> F["Crash / replay / delay"]
```

In batch systems, a "queue" can be:

- The task queue of `ThreadPoolTaskExecutor` or a custom `ExecutorService`.
- A `QueueChannel` in Spring Integration; internal manager request/reply buffers.
- A custom `BlockingQueue<Chunk<?>>`, `List`, `CompletableFuture` collection, or pending-work map.
- Message broker queues, unacked deliveries, and consumer prefetch buffers.
- Retry queues, scheduled retries, DLQs, or pending outbox records.
- Connection pool waiting queues (JDBC/HTTP) and upstream in-flight requests.

**Avoiding unbounded queues** does not mean **zero backlog is allowed**. It means **every place holding work has a calculated bound, explicit full-queue behavior, and a durable source of work reliable enough not to lose data**.

## 2. Accumulation Condition: Arrival Rate Exceeds Processing Rate

Let:

- `λ` = producer work-generation rate (items/s or tasks/s).
- `μ` = consumer **completion and commit** rate (same unit per second).
- `Q(t)` = waiting work items at time `t`.

During sustained overload without backpressure:

```text
dQ/dt ≈ max(0, λ - μ)

If λ = 1,500 items/s and μ = 1,000 items/s:
Backlog growth rate ≈ 500 items/s

After 60 seconds: roughly 30,000 additional waiting items
```

If each decoded item retains at least 8 KiB:

```text
30,000 × 8 KiB = 240,000 KiB ≈ 234.4 MiB
```

This is **only** a payload estimate. Java object headers, queue nodes, copied buffers, metadata, retries, and serializers push actual memory higher. With large items, a producer can trigger OOM before dashboards show alarming queue lengths.

**Important:** `λ` and `μ` vary over time. A short spike can be absorbed by a finite queue; **prolonged overload** must be resolved by **throttling work intake, adding valid processing capacity, or rejecting/deferring work before consuming more memory**.

## 3. Little's Law: Long Queues Mean High Latency

In a relatively steady state, Little's Law gives:

```text
L = λ × W
```

Where `L` is the **average number of work items inside the measured boundary**, `λ` is average throughput, and `W` is average residence time in that boundary. When measuring **only the waiting queue**, `Lq = λ × Wq`; when including active execution, use total in-flight count and end-to-end duration.

For example, a queue holds an average of **2,000 chunk requests**, and the system steadily processes **200 chunks/s**:

```text
Wq ≈ Lq / λ = 2,000 / 200 = 10 seconds average queue wait
```

If `Lq` grows continuously, the system is not in steady state: using the steady-state formula as an exact forecast is invalid. Yet the core takeaway still holds: **allowing backlog to grow unboundedly means allowing latency to grow unboundedly**, triggering timeouts and retries even when workers could otherwise eventually finish.

## 4. Backpressure Differs from Rate Limiting, Concurrency Limits, and Retries

| Mechanism | What Is Bounded | When It Acts | If Misused |
| --- | --- | --- | --- |
| Bounded queue | **Waiting** tasks | Before enqueueing | Unhandled rejections can lose work |
| Concurrency limit | **Running** tasks | When acquiring/leasing a task | Waiting queue can still bloat |
| Rate limit | **Arrivals** per unit time | At producer/admission | Long bursts still queue up if μ drops |
| Backpressure | Producer pace matched to downstream capacity | When consumers slow/fill | Blocking the wrong thread can deadlock |
| Retry budget/backoff | Retry count/frequency | After failures | Immediate retries amplify load |
| Broker prefetch | **UnACKed** deliveries at consumer | Before delivering new messages | Does not cap broker-ready backlog |
| DLQ/quarantine | Routing unprocessable failed messages | After retry policy | Does not replace protecting the main queue |

A system typically needs a **combination**: finite concurrency, finite queues, producer backpressure, backoff retries, and durable work sources. **Merely raising pool size** or **merely adding RAM** rarely provides a sustainable fix when downstream throughput lags behind arrival rate.

## 5. Overload Policies Must Be Defined Before Incidents Happen

When a queue fills up, the system needs an **explicit policy**:

1. **Bounded blocking:** producer waits for capacity up to a timeout; on expiry, returns a retryable error backed by a durable source.
2. **Fail fast / reject:** do not enqueue; signal overload to orchestration to halt dispatch while preserving work intent.
3. **Caller-runs:** producer executes the task itself to slow submission; valid only when the calling thread may safely execute that logic, transaction, and error propagation without deadlocking.
4. **Pause/resume consumption:** pause readers/consumers at safe boundaries using manual ACKs and capacity guards where appropriate.
5. **Durable staging:** keep work in a DB/broker and pull only when workers have capacity.
6. **Shed non-critical work:** drop work only when **business contracts allow it**, e.g., metric sampling; **never arbitrarily drop invoice/payment batch items**.

**The goal when full is not "hiding errors"**—it is "keeping all valid work in a durable location, preventing the JVM from spiraling out of control, and preserving recoverability."

## 6. Task Queues and Business Work Queues Are Not the Same

A `Runnable` in `ThreadPoolTaskExecutor` can hold references to a `Chunk`, DTOs, or closures retaining an entire object graph on the heap. If the JVM crashes, unstarted tasks in RAM usually **vanish**. Durable input data can be re-read **if checkpoints/restarts are designed properly**, yet **simply using Batch does not automatically restore arbitrary in-memory task queues**.

Conversely, a durable broker queue or DB outbox preserves intent across process crashes, yet:

- Messages may be sent/received **multiple times** (at-least-once).
- Durable storage **does not automatically bound** backlog or broker memory.
- Consumer ACKs and business commits are not atomic by default.
- Dead-lettering/retries do not guarantee business idempotency.

Separate the **admission/dispatch queue** (tied to durability and ownership) from the **execution queue** (at most tens or hundreds of tasks to keep threads fed). Never turn an in-JVM task queue into the system of record.

## 7. Signs a Queue Has Become the Bottleneck

Typical symptoms:

| Observation | Likely Cause | What to Verify |
| --- | --- | --- |
| Queue depth climbs linearly | Producer faster than consumer | Delta between arrival and committed throughput |
| Heap grows alongside queue depth | Payloads/closures retained in RAM | Heap dumps, retained objects, queue entries |
| Fewer active threads than expected despite huge queue | Mismatched executor core/queue settings | Core/max/queue rules, step throttling |
| Near-full queue and rising p99 job latency | Heavy queue wait | Queue age, enqueue/dequeue timestamps |
| Many `TaskRejectedException`s | Bounded queue rejecting overload | Does a retry/durability source exist? |
| High RabbitMQ unacked/prefetch | Workers pulling too many deliveries | ACK delays, chunk size, consumer capacity |
| Rising broker ready backlog | Entire downstream falling behind | Consumers, CPU/DB/API quotas |
| GC pauses/OOM after burst | In-flight objects exceed memory budget | JVM/cgroup peak, bytes/item |
| Long HTTP/JDBC pending waits | Bottleneck in external resource pool | Pool active/wait, DB locks, HTTP 429s |

A near-full queue **is not automatically a bug if source throttling is active and backlog drains after a spike**. What warrants alerting is **sustained growth**, queue age breaching SLAs, and lacking a plan to drain waiting work.

## 8. Sizing Queue Capacity by Bytes and Wait Time

Do not just pick `queueCapacity=10000` because it looks "big." Compute at least **two bounds**:

```text
Q_memory  = floor(M_queue_budget_bytes / M_average_task_bytes)
Q_latency = floor(μ_committed_tasks_per_second × W_max_queue_wait_seconds)
Q_capacity <= min(Q_memory, Q_latency)
```

For example, a worker has a **64 MiB budget** for queued tasks, and each task retains an average of **128 KiB** including object overhead:

```text
Q_memory = 64 × 1024 KiB / 128 KiB = 512 tasks
```

If consumers process **40 tasks/s** and you want steady-state average queue wait **at most 3 seconds**:

```text
Q_latency ≈ 40 × 3 = 120 tasks
```

From those two targets, choose a capacity **no larger than 120**, then trim headroom for **p95/p99 payloads, bursts, GC, and retries**. This is a sizing guide, not a p99 SLA proof; tail latency must be measured under real load.

**A queue capped at 100 tasks can still OOM** if each task holds a 50 MiB file or a list of 1 million DTOs. Size by **bytes, active tasks, and all payload copies**, not entry counts alone.

## 9. Accounting for All In-Flight Work

In a pipeline:

```text
Total in-flight work =
    queued executor tasks
  + active executor tasks
  + items/chunks buffered by reader/processor
  + unacked network/broker deliveries
  + manager pending requests/replies
  + retry/backoff scheduled work
```

This sum is a **logical inventory**, not adding item counts to chunk counts as identical units. To compute memory, convert each group to bytes and avoid double-counting shared payload references.

Example: 8 workers, 2 active chunks per worker, chunk size 100, decoded items averaging 64 KiB, and a factor of 2 for input/output/intermediate objects:

```text
8 × 2 × 100 × 64 KiB × 2 = 204,800 KiB ≈ 200 MiB
```

This covers active payloads only, **excluding waiting queues, broker prefetch, JVM baseline, thread stacks, and native buffers**. Raising `chunk(100)` to `chunk(1000)` at the same concurrency multiplies theoretical working set tenfold given similar retention.

## 10. ThreadPoolTaskExecutor: Defaults That Mislead

Spring Framework's `ThreadPoolTaskExecutor` defaults to **corePoolSize = 1, maxPoolSize = Integer.MAX_VALUE, queueCapacity = Integer.MAX_VALUE**. Despite the huge `maxPoolSize`, the virtually unbounded queue causes the executor to **spawn only core threads** and enqueue everything else without ever scaling toward max. This is a classic performance misconfiguration: bumping `maxPoolSize` to 16 while leaving the default queue, then wondering why only one thread runs.

With a standard `ThreadPoolExecutor`, basic task acceptance order is:

1. If active threads are **below core**, create a new thread.
2. Once core is reached, try to **enqueue**.
3. Only when the queue **is full** does it spawn extra threads (up to max).
4. Once both thread capacity and queue capacity are exhausted, **reject** per policy.

```mermaid
flowchart TD
    S["submit task"] --> C{"Threads < core?"}
    C -- "Yes" --> T["Create worker thread"]
    C -- "No" --> Q{"Queue has space?"}
    Q -- "Yes" --> E["Enqueue task"]
    Q -- "No" --> M{"Threads < max?"}
    M -- "Yes" --> X["Create extra thread"]
    M -- "No" --> R["Rejected task policy"]
```

Note that `queueCapacity=0` uses `SynchronousQueue`: zero waiting buffer, allowing the executor to scale quickly up to `maxPoolSize`. That **does not automatically mean faster**; against slow DBs/APIs, too many threads burn connections, native stacks, and heap. Size settings around CPU/DB capacity and measured active chunks.

## 11. Configuring a Bounded ThreadPoolTaskExecutor

Java / Spring Framework 6.2 example:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BoundedBatchExecutorConfig {

    @Bean("batchTaskExecutor")
    ThreadPoolTaskExecutor batchTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("bounded-batch-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        return executor;
    }
}
```

With queue capacity 32, the executor can hold **at most 8 running threads + 32 waiting tasks** per config. That **does not guarantee** Spring Batch will always run 8 concurrent chunks, since repeat operations/step throttling, resource pools, and workload govern actual concurrency.

**Practical limits:** a single task may hold many items; running tasks may spawn additional HTTP calls, broker messages, or futures. `queueCapacity=32` only bounds **this executor's queue**, not all in-flight state in the application.

### 11.1. Never Ignore Rejections When the Queue Fills

With `AbortPolicy`, calling `execute` past capacity triggers rejection; Spring's `TaskExecutor` may throw `TaskRejectedException`. In a **custom task-submission layer**, if unaccepted:

```java
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class BoundedTaskSubmission {
    private final ThreadPoolTaskExecutor executor;

    public BoundedTaskSubmission(ThreadPoolTaskExecutor executor) {
        this.executor = executor;
    }

    public boolean trySubmit(Runnable task) {
        try {
            executor.execute(task);
            return true;
        } catch (TaskRejectedException rejected) {
            // Caller must keep work intent in a durable store and retry later.
            // Never ACK broker deliveries or mark items completed here.
            return false;
        }
    }
}
```

This is an **illustration**, not a full production dispatcher. If `task` exists only in RAM and the caller receives `false` and moves on, work **is lost**. You need a **durable outbox, unACKed broker delivery, or source checkpoint** paired with a retry policy. If `task` triggers side effects while running, track completion/errors and never mistake `execute()` returning for a business commit.

In Spring Batch, rejections from a step's executor must **surface and produce a valid outcome/restart**, never swallowed in a listener returning a fake `COMPLETED`.

## 12. Multi-Threaded Step: Executor Is Not the Only Guardrail

In Spring Batch 5.2, a multi-threaded step can be configured as:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step safeConcurrentStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputItem> threadSafeReader,
        ItemProcessor<InputItem, OutputItem> threadSafeProcessor,
        ItemWriter<OutputItem> threadSafeWriter,
        ThreadPoolTaskExecutor batchTaskExecutor) {

    return new StepBuilder("safeConcurrentStep", jobRepository)
            .<InputItem, OutputItem>chunk(100, transactionManager)
            .reader(threadSafeReader)
            .processor(threadSafeProcessor)
            .writer(threadSafeWriter)
            .taskExecutor(batchTaskExecutor)
            .build();
}
```

Types `InputItem`/`OutputItem` and beans are illustrative. This configuration is valid only when **reader, processor, and writer are verified thread-safe**. `@StepScope` creates instances per `StepExecution`, **not per chunk thread**, so it does not make a stateful `JdbcCursorItemReader` safe across concurrent threads.

Spring Batch 5.x documentation notes `throttleLimit` on multi-threaded steps is **deprecated** since 5.0. If you need to control concurrent tasklet/chunk executions **beyond the executor's bounds**, the framework provides `RepeatOperations` and `StepBuilder.stepOperations(...)` for custom strategies. **Never treat `setMaxPoolSize=32` as proof 32 chunks are actively running**; measure executor active counts and `StepExecution`/chunk metrics. Nor should you blindly inject custom producer rejection policies into internal framework paths without testing restart semantics.

### 12.1. Aligning Concurrency with Downstream Resources

With 8 worker threads where the writer needs one JDBC connection/transaction per chunk:

- Too small a JDBC pool forces threads to wait, holding chunk objects and raising latency.
- Too large a JDBC pool relative to DB capacity causes lock contention, WAL/fsync bottlenecks, and CPU pressure.
- Raising chunk size from 100 to 1000 multiplies the working set across concurrent chunks.
- Shared stateful readers/writers can lose or duplicate data even without hitting OOM.

Benchmark **active chunks × chunk size × item size** alongside DB pool waits, commit throughput, and restart correctness rather than optimizing queue depth alone.

## 13. CallerRunsPolicy: Useful Backpressure, Not a Safe Default

`ThreadPoolExecutor.CallerRunsPolicy` forces the submitting thread to execute the task itself when pool and queue are full, **provided the executor has not shut down**. That slows the producer and can naturally cap backlog.

In Spring Batch/Integration, however, exercise extreme caution:

- If the caller is a **broker listener thread**, running the business task inline can keep deliveries unacked long enough to hit broker consumer ACK timeouts.
- If the caller holds a **transaction/lock**, running another task synchronously can cause self-deadlock or break expected isolation.
- If the caller is a **manager dispatch thread**, it can block receiving replies, metadata updates, or heartbeats.
- Once the executor has **shut down**, Java's `CallerRunsPolicy` **does not execute the task**; without explicit ack/handoff, work is lost.
- Task exceptions must be handled cleanly rather than letting an unhandled callback crash the orchestration thread or ACK wrongly.

Therefore, **prefer explicit rejection + durable work intent**, or **bounded-timeout blocking at a designed boundary**. Use caller-runs only after verifying thread ownership, transactions, broker ACKs, and shutdown behavior.

## 14. Blocking Queues and Timeouts: Never Hang Producers Forever

`BlockingQueue.put(item)` can wait forever when full. If consumers have stopped, the producer can **hang indefinitely**, preventing the manager from updating status or shutting down. A bounded `offer(item, timeout, unit)` lets callers detect overload:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public final class LocalWorkBuffer<T> {
    private final BlockingQueue<T> queue = new ArrayBlockingQueue<>(64);

    public boolean offerWithBoundedWait(T item) throws InterruptedException {
        return queue.offer(item, 2, TimeUnit.SECONDS);
    }

    public T pollWithBoundedWait() throws InterruptedException {
        return queue.poll(2, TimeUnit.SECONDS);
    }
}
```

`null` on poll timeout means **no item was available yet**, not that the source reached EOF or `JobExecution` completed. `false` on offer timeout means the queue could not accept the item, not that business work may be dropped.

If a Java thread is interrupted, **never swallow `InterruptedException` and keep submitting forever**; let cancellation/shutdown proceed per contract. At executor/transport boundaries, never hold a database transaction open while waiting on queues for minutes.

**Never treat `ArrayBlockingQueue` as a new `JobRepository`:** it is strictly an **in-JVM buffer**; crashes lose its entries. If upstream already ACKed/committed before queueing, the application needs its own recovery mechanism.

## 15. Spring Integration QueueChannel Must Declare Capacity

`QueueChannel` is a `PollableChannel` that typically stores messages **in memory**. Its no-arg constructor creates a virtually unbounded queue; Spring Integration docs recommend declaring a finite capacity.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
public class BoundedChannelConfig {

    @Bean("internalChunkBuffer")
    PollableChannel internalChunkBuffer() {
        return new QueueChannel(64);
    }
}
```

When full, `send(message, timeoutMillis)` waits up to the timeout; if space does not free, it returns `false`. Calling `send(message)` with no timeout can block forever if no consumer drains space.

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;

public final class SafeInternalPublisher {
    private final MessageChannel channel;

    public SafeInternalPublisher(MessageChannel channel) {
        this.channel = channel;
    }

    public void publishOrSignalOverload(Message<?> message) {
        boolean accepted = channel.send(message, 2_000L);
        if (!accepted) {
            // Caller must NOT ACK upstream or mark committed before
            // a durable handoff or valid retry mechanism exists.
            throw new IllegalStateException("Internal queue is full");
        }
    }
}
```

**Never interpret `send() == true` as "worker succeeded"**: it only means the channel accepted the message per contract; if the internal queue is memory-only, the message can still vanish on JVM crash. Even when backed by a persistent `MessageStore`, you must size capacity, retention, transactions, and reconciliation when stores or consumers fail.

### 15.1. DirectChannel Has No Internal Backlog—Yet Shifts Pressure Elsewhere

`DirectChannel` normally dispatches handlers on the **caller thread** without queueing messages like `QueueChannel`. That induces backpressure directly, though a long-blocking handler can stall upstream listeners or open transactions. `ExecutorChannel` delegates to an executor and inherits that executor's queue/rejection behavior. Know the exact **channel implementation** at every hop.

## 16. Remote Chunking: Bound Pending Requests at the Manager

In remote chunking, the manager reads items, groups chunks, and sends `ChunkRequest`s to workers over middleware. If the manager builds chunks faster than workers process them, **pending requests, reply correlations, and message payloads** can grow enough to strain memory/transport.

```mermaid
flowchart LR
    R["Manager ItemReader"] --> C["Chunk builder"]
    C --> G{"Pending requests < window?"}
    G -- "Yes" --> Q[("Durable broker queue")]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> A["ChunkResponse"]
    W2 --> A
    A --> G
    G -- "No" --> P["Throttle / pause dispatch"]
    P -. "Capacity / reply frees" .-> G
```

Spring Batch Integration 5.2 provides `RemoteChunkingManagerStepBuilder.throttleLimit(long)` to **bound pending chunk-processing requests and avoid overloading receivers**. This is **different** from the deprecated `throttleLimit(int)` on multi-threaded tasklet steps in Spring Batch 5.x; do not confuse the two APIs.

Illustrative builder sketch for remote chunking:

```java
// Placed inside Spring Batch 5.2 remote chunking manager config.
return new RemoteChunkingManagerStepBuilder<InputItem, InputItem>(
        "remoteChunkManagerStep", jobRepository)
        .chunk(100)
        .transactionManager(transactionManager)
        .reader(inputReader)
        .outputChannel(chunkRequests)
        .inputChannel(chunkReplies)
        .throttleLimit(8)
        .maxWaitTimeouts(40)
        .build();
```

This assumes `jobRepository`, `transactionManager`, `inputReader`, `chunkRequests`, `chunkReplies`, and broker adapters are wired. `throttleLimit(8)` bounds pending requests per the writer/builder contract; it **does not guarantee RabbitMQ holds at most 8 messages across queues** and does not replace queue/consumer prefetch bounds.

**`maxWaitTimeouts(40)` is not queue capacity**: it controls how many wait intervals the manager tolerates awaiting unfinished pending requests, working alongside the gateway's receive timeout. Increasing wait counts only makes the manager wait longer—it does not fix producer overload or dead workers. Design **reply correlation**, broker durability, and idempotent writers for redelivered messages/replies.

### 16.1. Distinguish Three Budgets

| Limit | Where Applied | Goal |
| --- | --- | --- |
| Manager pending `ChunkRequest` window | Before/during dispatch | Avoid unbounded reply-tracking state |
| Broker queue/disk/memory budget | Middleware | Keep backlog durable without blowing storage |
| Worker consumer prefetch/in-flight chunks | After broker delivery | Avoid pulling excessive payloads into worker RAM |

**Enforce all three**; never assume manager `throttleLimit(8)` protects a worker's heap if the broker still holds millions of requests from other jobs.

## 17. Remote Partitioning: Splitting Work ≠ Running Every Partition Simultaneously

In remote partitioning, `Partitioner` produces a `partitionName -> ExecutionContext` map and the manager creates/dispatches `StepExecutionRequest`s to workers. `gridSize` is a hint for partition count—**not a cap on threads, consumers, or memory across JVMs**.

Example:

```text
gridSize (partition plan)       = 100
Worker JVM replicas            = 4
Concurrent partitions/worker   = 2
Peak active partition budget   ≈ 4 × 2 = 8
Waiting/dispatched partitions  = up to 92 remaining
```

That is a **nominal per-worker bound**, assuming queues/handlers enforce it and no duplicate executions occur. Some workers may process larger partitions longer, creating tail latency; raising `gridSize` does not scale CPU/DB 1:1.

For partition request queues:

1. Keep `StepExecution` and `ExecutionContext` in the **shared `JobRepository`**.
2. Dispatch requests over durable/controlled broker routes, tracking publish outcomes where needed.
3. Let workers pull deliveries only when capacity exists; lower concurrency/prefetch to match resources.
4. If a worker dies, the broker may redeliver unacked deliveries, yet **does not automatically make metadata/restarts safe**.
5. Never re-dispatch solely because a manager reply timed out while the old worker may still be writing.

When a worker crashes unexpectedly, `BatchStatus.STARTED` can linger in the repository. Handle orphaned executions via a runbook verifying the old owner is gone; **never manually edit `BATCH_*` tables and re-dispatch immediately** just because the queue looks idle.

## 18. RabbitMQ Prefetch: Bounding UnACKed Deliveries

RabbitMQ supports `basic.qos`/prefetch to cap **unACKed** deliveries pushed to a consumer. In RabbitMQ AMQP 0-9-1:

- `prefetchCount=2`: each consumer holds roughly at most 2 unacked deliveries per RabbitMQ's policy.
- `prefetchCount=0`: in RabbitMQ, means **unlimited** prefetch count (never use `0` expecting zero messages).
- Once the unacked window fills, the broker stops delivering more until ACKs free slots.
- Prefetch **does not bound** **ready** messages already sitting in the broker queue.
- With auto-ACK or premature ACKs outside lifecycle boundaries, prefetch **fails to prevent** heap growth as expected.

Illustrative Spring AMQP listener factory:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory workerRabbitListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(2);
    factory.setMaxConcurrentConsumers(4);
    factory.setPrefetchCount(2);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    return factory;
}
```

This is only a **broker consumer config template**: with manual ACK, handlers must **execute ACK/NACK per protocol** after processing and per retry policy, rather than enabling manual mode and forgetting to ACK so every delivery stays stuck `unacked`. Test reply, ACK, and business transaction ordering on your actual Spring AMQP version and adapter.

### 18.1. Calculating Consumer Memory From Prefetch

Suppose 16 consumers run in a cluster, `prefetch=2`, and each remote chunk message holds 200 items of 16 KiB serialized each:

```text
Nominal max unacked deliveries = 16 × 2 = 32
Nominal serialized bytes       = 32 × 200 × 16 KiB
                               = 102,400 KiB = 100 MiB
```

**100 MiB** is only the serialized payload inside the unacked window, excluding headers, deserialized object graphs, copies, worker outputs, or broker memory. Actual message counts, payload layout, and ACK behavior depend on clients. Raising prefetch to 20 multiplies serialized payload volume **10×** at the same consumer count.

## 19. Durable Broker Queues Still Cannot Hold Infinite Backlog

A durable queue preserves intent across process crashes (depending on publisher confirms, message persistence, and broker guarantees), yet still consumes **disk, memory, network, CPU, replication, and drain time**. When a producer stays faster than consumers, disk or broker alarms eventually push back:

```mermaid
flowchart TD
    P["Manager producers"] --> B[("Broker durable queue")]
    B --> C["Consumers + prefetch"]
    C --> DB[("Business DB")]
    B --> A{"Disk/memory watermark?"}
    A -- "Yes" --> F["Publisher flow control / failure"]
    F --> P
```

In RabbitMQ, you can set **queue length/byte policies**, message TTL, dead-lettering, and overflow behaviors depending on queue type/version. However:

- **Drop-head** or TTL policies that expire messages automatically can **lose batch work**; use them only with a verified replayable source.
- **Reject-publish** requires producers to handle nacks/returns/confirms and retain intent in a durable store; never treat rejection as success.
- Broker disk-full/flow-control can block or fail publishers; enforce timeouts and retry budgets.
- DLQs hold failed messages for analysis; they **do not replace** business idempotency or metadata reassignment.
- A persistent backlog can still **breach SLAs** even if the JVM never hits OOM.

If an application only needs nightly batch throughput, **throttling the producer or waiting for idle consumers** is usually safer than dumping millions of early messages into a disk queue.

## 20. Unbounded Retry Queues Cause "Retry Storms"

With a failing downstream DB/API:

```text
1,000 requests/s timing out
Each request retries immediately 3 times
=> can generate several thousand requests/s into the failing service
```

If retries enqueue without bound, work volume climbs just as `μ` collapses, creating a **feedback loop**:

```mermaid
flowchart LR
    A["Slow DB/API"] --> B["Timeouts/errors"]
    B --> C["Immediate retries"]
    C --> D["More waiting work"]
    D --> E["Pool saturation"]
    E --> A
```

A safe policy:

- Classify **transient** (connection reset, retryable 503) vs. **permanent** (invalid schema, business rule violation) errors.
- Enforce finite total attempts, factoring in broker redeliveries in the budget.
- **Exponential backoff + jitter** so thousands of workers do not retry in lockstep.
- Cap **retry concurrency** and in-memory pending retries.
- Use a **durable delayed retry queue with retention policies**, or persist `nextAttemptAt` in the DB.
- Once budget is spent, **quarantine/DLQ** with alerts and a post-fix replay runbook.

Sample schedule (illustrative, not a universal recommendation):

```text
retry 1: ~0.5s
retry 2: ~1s
retry 3: ~2s
retry 4: ~4s
max backoff: 30s + jitter per policy
```

**Never `Thread.sleep(30_000)` on a thread holding a DB transaction or large chunk object graph** when work can move to durable delayed retries without breaking checkpoints. On errors outside transactions, verify idempotency before the next attempt.

## 21. "Hidden" Unbounded Queues in Code Are Easy to Miss

Classes named `*Queue` are not the only source of unbounded backlogs:

```java
// Anti-pattern: every future is retained until job end.
List<CompletableFuture<Result>> pending = new ArrayList<>();
for (InputItem item : millionsOfItems) {
    pending.add(
            CompletableFuture.supplyAsync(
                    () -> expensiveTransform(item), executor));
}
// pending can hold millions of futures + captured item references.
```

This pattern is **contraindicated for large workloads**; even if the executor has a bounded queue, `pending` retains huge numbers of futures/metadata and the producer submits too quickly. If the executor rejects and exceptions are swallowed, work vanishes; using the common pool makes capacity and concurrency even harder to observe.

Better design:

1. **Stream** inputs; never materialize millions of items.
2. **Bound in-flight futures** with a semaphore/window, launching new ones only as earlier ones finish.
3. **Harvest results and drop references** as early as possible.
4. **Give inputs/operations durable identities**, not just a `Future`.
5. **Bound every retry/delay queue** by bytes and age.

Maps like `Map<requestId, CompletableFuture<?>>` for correlating replies are also logical queues: if replies go missing without cleanup/reconciliation, memory grows with **total requests ever sent** rather than active requests.

## 22. Semaphore/Admission Window for In-Flight Operations

A finite `Semaphore` can cap concurrent operations before building payloads or calling external APIs:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInFlightGuard {
    private final Semaphore slots = new Semaphore(16, true);

    public void runWithinBudget(Runnable operation)
            throws InterruptedException {
        if (!slots.tryAcquire(2, TimeUnit.SECONDS)) {
            // Caller must keep work intent durable or fail chunk
            // so framework retries/restarts per policy.
            throw new IllegalStateException("Backpressure: no capacity");
        }
        try {
            operation.run();
        } finally {
            slots.release();
        }
    }
}
```

This runs **synchronously** and frees the slot after `operation.run()` finishes. With async `CompletableFuture`s, release the slot **when the future completes**, not right after submitting (otherwise the guard is defeated). Handle exceptions and interruptions cleanly to prevent permit leaks.

A concurrency semaphore **does not bound** millions of tasks already queued upstream of it; **place the guard at the admission boundary before creating large tasks/payloads**. Acquiring only inside `ItemProcessor` after all requests are already queued is too late.

### 22.1. Semaphores Do Not Replace Transactions or Idempotency

16 permits only cap operations holding permits inside one JVM. Across 10 replicas without shared coordination, total concurrency reaches **160 operations**, breaching API quotas. Enforce global rate/concurrency policies at a shared layer or size per-worker budgets from the global quota. Semaphores lose state on process crashes; `JobRepository`/brokers/outboxes handle recovery.

## 23. How Far Back Should Backpressure Push?

At each boundary, know **who can slow down** and **who holds work intent**:

```mermaid
flowchart LR
    A["Immutable input / DB work ledger"] --> B["Reader / manager"]
    B --> C["Bounded in-flight window"]
    C --> D[("Broker durable queue")]
    D --> E["Bounded consumer prefetch"]
    E --> F["Workers / JDBC / HTTP"]
    F --> G[("Business DB")]
    G -. "Committed throughput" .-> C
    C -. "Pause / reject with retry" .-> B
    B -. "Stop producing / checkpoint" .-> A
```

Safe coordination flow:

1. Input resides in an **immutable source** or stateful/leased DB work ledger.
2. Manager reads/dispatches only a **finite window** of work that broker/workers can accept.
3. When the window is full, manager **stops materializing thousands of extra chunks in RAM**; awaits capacity/replies or exits the step with a restartable failure.
4. Workers pull with bounded prefetch and commit/ACK only when contractual conditions pass.
5. When workers slow down, manager throttles dispatch while **unprocessed input remains safely at the source**.

This is a **control-flow model**, not a guarantee that any `ItemReader` automatically pauses cleanly inside a specific remote-chunking setup. Apply backpressure via supported builder options or a custom dispatcher integration-tested for transactions/checkpoints; never arbitrarily block threads inside open transactions.

### 23.1. Keeping "Stop Reading" Safe Against Lost Work

If a reader's checkpoint advances **before the broker/durable store confirms the request**, a manager crash can skip items on restart. If a request enters the broker before the checkpoint advances, restart can re-read **the same items**. There is no default distributed atomic transaction spanning input source, `JobRepository`, and broker; idempotency plus reconciliation bridge that uncertainty window.

**Backpressure must never break transaction boundaries:** verify reader advancement, chunk commits, broker publish confirms, worker business commits, and ACKs/replies on your real topology.

## 24. Deadlocks From Blocking the Wrong Thread When Queues Fill

Blocking backpressure works well **when placed correctly**, yet can create circular waits:

```mermaid
flowchart TD
    M["Manager thread blocks enqueueing into full request queue"] --> Q["Request queue waiting for workers"]
    Q --> W["Worker finished, sending reply"]
    W --> R["Manager reply queue is full"]
    R --> M
```

Here the manager acts as both **request producer** and **reply consumer** on the same thread/event loop; unbounded blocking sends starve reply draining. Workers block sending replies; the request queue drains too slowly; the system stalls even at low CPU.

Mitigations:

- Separate **dispatchers** and **reply consumers** onto independent executors/lifecycles with explicit capacities and shutdown hooks.
- Never hold DB transactions/locks across long queue waits.
- Use finite timeouts, controlled failures, and retries from a durable source.
- Never let all threads in one pool be occupied by **tasks waiting on replies** from tasks queued inside that very same pool.
- Inspect thread dumps, queue depths for **both requests and replies**, oldest pending age, and executor active/blocked threads.

**Never enlarge the request queue to unbounded to "fix" a deadlock**: that only trades deadlock for OOM while leaving ownership boundaries broken.

## 25. Reply Queues and Correlation Maps Must Also Be Bounded

Remote chunking and remote partitioning with reply aggregation are bidirectional. Bounding only the **request queue** is insufficient if:

- Manager keeps `Map<correlationId, PendingReply>` without cleanup.
- Reply consumer runs slower than workers emitting replies.
- In-memory reply queue has no capacity limit.
- Manager crashes after broker ACKed a reply but before aggregator state persisted.
- Late/stale replies from an older `JobExecution` arrive after restart.

Safe pending tracking requires:

1. A finite **in-flight window** for requests.
2. Timeouts and cleanup keyed by **execution/correlation identity**, not blindly deleting any entry older than 30 seconds.
3. Durable reply routing or repository-polling reconciliation depending on the architecture.
4. Distinguishing **duplicate, stale, unmatched, and failed** replies.
5. Never letting a late reply from an old attempt advance completion counts for a new attempt.

**Never delete a pending record and assume the business item finished just because a deadline expired.** Timeouts indicate an investigation state; business side effects may have already committed, especially across lost broker/DB connections.

## 26. Bounded Queues and JobRepository: Retries/Restarts Can Refill Queues

`JobRepository` persists `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`, but is not a message broker. When a worker or manager crashes:

- A `StepExecution` may remain `STARTED` even after its process died.
- The broker may redeliver unacked requests.
- Reader checkpoints may cause items to be re-read per transaction/restart semantics.
- Manager may lose in-memory pending request/reply state.
- `ThreadPoolTaskExecutor`'s internal task queue has **no persistence**.

Restarting all managers and workers simultaneously while a large broker backlog exists easily causes a **recovery storm**. Instead of inflating queue capacities:

1. Verify old workers stopped or lost write privileges; prevent split-brain.
2. Inspect `JobRepository` and broker ready/unacked/reply states.
3. Reconcile business outputs, isolating commit-before-ACK/reply cases.
4. Recover with **bounded** concurrency and prefetch, ramping up only while healthy.
5. Keep writers idempotent by a **business operation key** stable across attempts.
6. Mark `COMPLETED` only when framework/metadata and business correctness match.

Never run `UPDATE BATCH_STEP_EXECUTION SET STATUS='FAILED'` manually just to clear "queue congestion." Orphaned executions need a reconciliation runbook with proper authorization and verified restart preconditions; `JobOperator.restart` works only when `JobExecution` is in a framework-allowed state.

## 27. Trading Off Burst Buffering vs. SLA Protection

Not every spike requires instant rejection. A finite queue can absorb a short burst:

```text
Producer burst:  250 tasks/s for 10 seconds
Consumer:        200 tasks/s
Backlog growth:  50 × 10 = 500 tasks
```

With capacity=600 and sustained throughput ≥ 200 tasks/s after the burst, the backlog drains once the producer drops below 200 tasks/s. If the producer stays at 250 tasks/s, backlog **never drains on its own**; a 600-slot queue merely delays hitting the limit by roughly 12 seconds from empty under this simple model.

**Size capacity around realistic burst profiles:**

| Scenario | Recommended Response |
| --- | --- |
| Multi-second spike, idle downstream afterward | Finite buffer with headroom |
| 30-minute sustained overload | Throttle producer, scale justified capacity, or defer work |
| Tight job SLA | Priority/quota admission control; never unbounded backlogs |
| Idempotent work with durable source | Backoff/retry from source on rejection |
| Non-idempotent off-DB work | Never auto-replay before reconciling |
| Broker disk/replication under pressure | Throttle publishers; never expand queue lengths blindly |

In reports, compute **time-to-drain** = backlog / net processing capacity **only when future arrival is below processing rate**; never promise an empty queue while arrival ≥ service.

## 28. Measure End-to-End Instead of Watching Queue Capacity Alone

Key metrics per hop:

| Group | Metric / Observation | Question |
| --- | --- | --- |
| Producer | Arrival rate, accepted/rejected counts, dispatch duration | Does it slow down when downstream lags? |
| Executor | `activeCount`, `poolSize`, queue depth/capacity, rejections | Is the pool working or just hoarding tasks? |
| Queue | Oldest item age, enqueue/dequeue rates, high-water mark | Does queue wait meet SLA? |
| JVM | Heap used/committed, GC pauses, allocation, threads | Is queueing driving up memory? |
| Cgroup | CPU throttling, `memory.current/events` | Is the process breaching resource budgets? |
| Broker | ready, unacked, publish confirms/nacks, redeliveries, DLQ | Where are messages and how many are unACKed? |
| Business | committed items/s, distinct output IDs, duplicate suppressions | Is real throughput rising? |
| SQL/HTTP | Pool active/pending, DB locks, HTTP 429/503s, latency | Is the bottleneck downstream? |
| Failover | Step status, stale replies, time-to-recover | Does a full queue lose work across restarts? |

### 28.1. Reading Executor Metrics in Spring

`ThreadPoolTaskExecutor` exposes inspection helpers:

```java
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public record ExecutorSnapshot(int active, int poolSize,
                               int queued, int remainingCapacity) {
    public static ExecutorSnapshot of(ThreadPoolTaskExecutor executor) {
        // Call only after the bean is initialized.
        var queue = executor.getThreadPoolExecutor().getQueue();
        return new ExecutorSnapshot(
                executor.getActiveCount(),
                executor.getPoolSize(),
                queue.size(),
                queue.remainingCapacity());
    }
}
```

A finite queue's `remainingCapacity()` shows free slots at sampling time; this snapshot is not atomic with concurrent enqueue/dequeue threads. Never use it for **exact admission decisions** like "queue has 1 slot so send 100 items"; rely on `execute`/`offer`/`send` return values and admission gates. With `SynchronousQueue`, `remainingCapacity()` is always 0—**which does not mean the executor cannot accept tasks** while worker threads remain available.

### 28.2. Prefer Gauges + Counters + Timers

- Gauges: queue depth/capacity, active tasks, broker ready/unacked, heap.
- Counters: accepted/rejected tasks, redeliveries, retries, suppressed business duplicates.
- Timers/histograms: enqueue wait, time-in-queue, chunk duration, DB pool acquisition.

Dashboards should pair **queue depth** with **oldest item age**. A 100-entry queue is trivial at 10,000/s, yet a major incident at 1/s. Put `jobExecutionId`/`itemId` in logs/traces, avoiding high-cardinality metric labels.

## 29. Alerting: Warn Before Queues Hit the Ceiling

Example **starting thresholds for experimentation**, not universal production standards:

```text
WARN:
  queue utilization > 70% for 5 minutes
  or oldest item age > queue_wait_SLA × 0.7

CRITICAL:
  queue utilization > 90% and arrival rate > committed rate
  or rejected tasks climbing continuously
  or OOM/EMFILE/restarts rising
```

For queues lacking an explicit capacity, utilization **is undefined**; that is a **design defect to fix**, never alert on `current size / Integer.MAX_VALUE` pretending the system is safe.

Separate alerts for:

- **Business SLA alerts** when committed output lags deadlines.
- **Queue saturation alerts** when backlog climbs steadily.
- **Downstream health alerts** when DB/API/brokers slow down.
- **Correctness alerts** when retries, duplicate suppression, or reconciliation drift spike.

Never auto-scale to 100 replicas solely on queue depth when the DB is saturated: extra consumers **amplify** lock waits, memory usage, and retries.

## 30. Design Pattern: Durable Work Ledger Claimed Only When Capacity Exists

For workloads processing independent work units, an application can use a **DB work ledger table** to separate **unstarted work** from **in-RAM running tasks**. This is a **custom architecture**, not a replacement for `JobRepository`, and cannot be bolted onto partition restarts recklessly without respecting Spring Batch metadata.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE batch_work_unit (
    work_id        BIGINT PRIMARY KEY,
    snapshot_id    VARCHAR(100) NOT NULL,
    business_key   VARCHAR(150) NOT NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    owner_id       VARCHAR(100),
    generation     BIGINT NOT NULL DEFAULT 0,
    lease_until    TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (snapshot_id, business_key)
);

CREATE INDEX batch_work_unit_pending_idx
    ON batch_work_unit(status, next_attempt_at, work_id);
```

The application claims only **a small batch**, e.g., ≤16 work units, when semaphore/worker slots have room:

```sql
WITH candidates AS (
    SELECT work_id
      FROM batch_work_unit
     WHERE status = 'PENDING'
       AND next_attempt_at <= clock_timestamp()
     ORDER BY next_attempt_at, work_id
     LIMIT :claimLimit
     FOR UPDATE SKIP LOCKED
)
UPDATE batch_work_unit AS w
   SET status = 'CLAIMED',
       owner_id = :ownerId,
       generation = w.generation + 1,
       lease_until = clock_timestamp() + INTERVAL '2 minutes',
       attempt_count = w.attempt_count + 1
  FROM candidates AS c
 WHERE w.work_id = c.work_id
RETURNING w.work_id, w.business_key, w.generation, w.lease_until;
```

`SKIP LOCKED` lets competing claim transactions skip rows currently held by others, though it does not guarantee strict fairness; rows may be skipped on a pass. Measure `ORDER BY` and indexes under heavy volume. Keep claim transactions **short**; never hold DB transactions/row locks while multi-minute HTTP calls run.

**Mandatory pieces omitted from the SQL snippet:** lease renewal logic, expired-lease recovery, retry vs. permanent-failure classification, fencing at business write points, cleanup, auditing, and transactional outboxes if claims publish broker messages. If a consumer dies after claiming before committing, a detector must spot it and **allow controlled re-claiming**; when the old worker might still run, fencing/idempotency must block double writes.

### 30.1. Why Is This Better Than an In-RAM Queue?

- `PENDING` work units can be huge while living on capacity/retention-planned storage.
- Only roughly **K claims** become in-memory tasks per batch; the process never holds futures/items for every record.
- Work carries identity and status for debugging and reconciliation.
- New workers can resume unfinished work **if ledger, recovery, and idempotency are built properly**.

Trade-offs: added DB load, locks, metadata state machines, and operational overhead. If standard Spring Batch partitioning already satisfies correctness and restarts, **do not build a custom ledger just to get a finite queue**: use worker/consumer bounds, partition plans, and the built-in `JobRepository`.

## 31. Runbook When Detecting Uncontrolled Queue Growth

### Step 1 — Identify Which Queue Is Growing

Record exact queue type, instance/pod, `jobExecutionId`, step name, channel/consumer name, and start time of growth. Inspect JVM task queues, `QueueChannel`s, broker ready/unacked counts, retry queues, and pending reply maps. Separate **RAM buffers** from **durable backlogs**.

### Step 2 — Capture Current State Before Restarting

Record queue depth/capacity, oldest age, arrival/committed rates, executor active/pool size, heap/cgroup memory, CPU/GC, DB/HTTP pool waits, and broker connection/ACK status. If a pod is near OOM, prioritize throttling producers/traffic rather than keeping a failing process alive to collect a giant heap dump.

### Step 3 — Diagnose From Evidence

| Observation | Investigation Path |
| --- | --- |
| Queue grows, executor active is low | Core/queue settings, step internal throttle, unsubscribed consumer |
| Queue grows, executor active=max, DB pending high | DB pool/server/locks are the bottleneck |
| Queue grows, HTTP 429/503s rise | Upstream quotas and retry storms |
| Broker ready grows, consumer unacked low | Missing workers or too few consumers; routing/prefetch |
| Broker unacked high, reply delays | Slow workers or missing ACKs, oversized messages |
| Heap grows linearly with item count | Unbounded queues, futures, caches, or retry map leaks |
| Queue depth steady, oldest age climbs | Head-of-line blocking, poison work, or stalled drain |
| Everything waits on each other, low CPU | Deadlock from blocking request/reply channels |

### Step 4 — Throttle Work Generation Safely

Prefer **pausing producers/admission** where a durable source exists, leaving undispatched work in input tables/DB/brokers. If worker/partition concurrency must drop, act at **safe chunk/step boundaries** without blocking threads holding DB locks forever. For memory-only queues, determine before restarting whether upstream already ACKed those entries.

### Step 5 — Fix the Actual Bounds

Set finite `queueCapacity`, `QueueChannel(capacity)`, producer send timeouts, reply correlation cleanup, RabbitMQ prefetch, and bounded retries. Recalculate chunk sizes/concurrent partitions against heap and downstream limits. Never just bump heap or broker memory watermarks.

### Step 6 — Handle Job Recovery

Inspect `JobRepository`, broker requests/replies, real business outputs, and consumer owners. Restart the right `JobInstance` only when status and checkpoints allow; orphaned `STARTED` executions need a runbook confirming old writers stopped. Idempotency is mandatory whenever commit-before-ACK/reply can occur.

### Step 7 — Verify After Changes

Measure queue high-water marks, time-to-drain, committed throughput, p95/p99 queue wait, peak memory, rejection behavior, and output correctness across at least one load cycle longer than the prior spike. If the queue stopped OOMing only because the producer silently dropped rejected items, the fix **failed**.

## 32. Failure Injection and Load Testing for Bounded Queues

A thorough test suite checks more than "queue stayed below capacity." It verifies **the full path: overload → reject/block → retry/restart → accurate business output**. Run in an **isolated lab**, never intentionally triggering broker disk-full or OOM in production.

1. **Baseline:** single worker, fixed chunk size, queue capacity 16; measure throughput/heap/queue age when `λ < μ`.
2. **Short burst:** spike producer to `λ > μ` for 10 seconds then ease off; verify queue hits high-water mark and drains.
3. **Sustained overload:** hold `λ > μ` for minutes; verify producer receives overload signals or waits boundedly with zero continuous heap growth.
4. **Lab control with unbounded executor queue:** observe queue/heap climbing over time; **do not** push to OOM on shared hosts.
5. **ThreadPool max behavior:** huge queue vs. queue 32; inspect actual active threads/pool size and rejections.
6. **`QueueChannel` timeout:** fill `QueueChannel(2)`, verify `send(..., 100ms)` returns `false`/failure contract and caller keeps work intent.
7. **Caller-runs:** measure producer slowdown and confirm zero deadlocks or early ACKs; test shutdown behavior.
8. **Consumer prefetch 2 vs. 20:** measure unacked messages, worker memory, and throughput.
9. **Large remote chunk payloads:** raise chunk size 100→500→1000; measure serialized bytes, pending replies, and cgroup peaks.
10. **Manager loses reply channel:** pending window blocks without materializing unlimited chunk requests.
11. **Broker restart mid-dispatch:** verify publisher confirms/nacks, request redelivery, and zero lost/duplicated business work.
12. **Worker crash after business commit before ACK:** idempotent writer prevents duplicates on redelivery.
13. **JDBC pool exhaustion:** queue grows from slow downstream, admission blocks producer, zero retry storms.
14. **HTTP 429/503 for 5 minutes:** bounded retries with backoff/jitter and DLQ for permanent failures.
15. **Poison messages:** malformed payloads neither stall queue head forever nor loop endlessly.
16. **Graceful shutdown:** producer stops, drains accepted tasks, prevents pre-commit ACKs; hard kills still recover.
17. **Scale 2→4→8 workers:** verify throughput, DB locks, worker memory, and broker prefetch stay within bounds; never treat adding pods as a blind fix.
18. **Long soak:** run consecutive `JobInstance`s; queue depth and heap must plateau or drain rather than growing with total jobs run.

### 32.1. Sample Results Template

| Case | Queue Capacity | Arrival tasks/s | Committed tasks/s | Peak Depth | Oldest Age | Rejected/Paused | Business Correctness |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| A: baseline | 16 | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| B: short burst | 16 | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| C: overload | 16 | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| D: broker restart | 16 | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| E: worker crash | 16 | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |

This table is an **experiment template**, not observed run data. Store raw run IDs, seeds, input snapshots, job statuses, broker configs, JVM/resource limits, and final errors for reproducibility.

### 32.2. Overload Acceptance Criteria

```text
JVM queued tasks <= configured queue capacity
Peak memory <= approved container budget with headroom
Producer admission waits/rejections are observable
Retry attempts <= retry budget per logical operation
No unbounded pending replies/futures
Output unique business IDs == expected input IDs
Missing business operations == 0
Duplicate committed external effects == 0
Job restart/recovery == valid under JobRepository state
```

All of these are **conditions to measure**, not guaranteed outcomes. Business correctness after failures matters far more than a pretty queue-depth chart.

## 33. Quick Decision Matrix: Block, Reject, Pause, or Scale?

| Source and Work Type | Right Action When Full | What Never to Do |
| --- | --- | --- |
| Reader on immutable DB snapshot | Pause/stop dispatch at safe checkpoint | Load entire dataset into RAM and wait |
| Custom executor reading from durable ledger | Controlled rejection; leave `PENDING` to claim later | Swallow `TaskRejectedException` |
| Temporary in-RAM `QueueChannel` | Bounded send timeout; handle failed handoff | ACK upstream before durable handoff |
| RabbitMQ consumer | Manual ACK lifecycle + bounded prefetch | Auto-ACK and queue indefinitely in JVM |
| Remote chunk manager | Pending request throttle + reply reconciliation | Send unlimited chunks and crank up timeouts |
| Rate-limited HTTP API | Rate limit, bounded in-flight, backoff/jitter | Retry immediately forever |
| Database lock contention | Lower concurrent writers / chunk hold time | Add workers until lock storms occur |
| Poison message | Finite retries, quarantine/DLQ | Requeue malformed payloads forever |
| Noncritical telemetry | Intentional drop/sampling | Apply telemetry drop rules to business records |

If the system **can neither throttle its source nor persist work durably**, adding a bounded queue turns OOM into **silent data loss**. In that case, fix **the protocol and data source** before considering the task complete.

## 34. Common Mistakes

| Mistake | Why Is It Wrong? | Right Fix |
| --- | --- | --- |
| "Queue `Integer.MAX_VALUE` means plenty of room" | Heap/GC/OOM breaks first | Size capacity by bytes and latency |
| "Raising `maxPoolSize` is enough, ignore `queueCapacity`" | Huge default queue stalls pool at core threads | Configure core/max/capacity together |
| "`queueCapacity=0` is always safe" | No buffer, yet can spawn too many threads | Cap max threads and protect downstream |
| "Rejections inevitably lose work" | Intent can stay in broker/DB/checkpoints | Handle failed admissions responsibly |
| "`execute` accepted means business committed" | Only accepted task; may not have run yet | Track completion + transactions |
| "`QueueChannel.send()==true` means durable" | In-memory queues vanish on JVM crash | Use durable handoffs or recovery protocols |
| "`QueueChannel` only needs bounds on requests, not replies" | Pending replies and correlation maps also grow | Bound both directions and clean up |
| "`CallerRunsPolicy` always prevents lost work" | Can run on wrong thread; shutdown may discard | Test lifecycle; prefer explicit failures |
| "Blocking `put` forever is perfect backpressure" | Can deadlock and block shutdowns | Use finite timeouts and fail/retry |
| "One `Semaphore` per JVM is a global limit" | N replicas multiply total capacity | Budget globally or use a shared governor |
| "Putting a permit inside processor is enough" | Items/tasks already queued before acquiring | Guard at the admission boundary |
| "Durable brokers need no backlog ceiling" | Disk, memory, replication, and SLAs are finite | Bound capacity, retention, flow control, alerts |
| "RabbitMQ `prefetch=0` means deliver zero messages" | RabbitMQ treats 0 as unlimited prefetch | Use positive prefetch; verify ACKs |
| "RabbitMQ prefetch caps the ready queue" | Prefetch caps only unacked deliveries | Bound producer/broker backlog separately |
| "Auto-ACK boosts throughput without needing retries" | Crashes after ACK lose work | Manual ACK per contract + idempotency |
| "DLQ means work is done" | DLQs hold failures for later resolution | Quarantine, replay, and audit |
| "Retry every error right away" | Retry storms crush overloaded downstreams | Retry budgets, backoff, and jitter |
| "Each future takes negligible RAM" | Millions of futures/captured payloads leak heap | Bound in-flight and drop references |
| "Timeout means worker died, resend immediately" | Worker may still commit | Liveness, ownership, fencing, reconciliation |
| "Bumping heap fixes everything" | Only delays accumulation | Throttle producers; fix queue lifecycles |
| "Scaling replicas scales throughput linearly" | DB/API/CPU/FDs/locks cap scaling | Measure committed throughput and headroom |
| "Queue depth hit 0 so the job succeeded" | Messages may be lost, early-ACKed, or DLQed | Reconcile business IDs and `JobRepository` |

## 35. Self-Check Questions

**Question 1.** An executor has `core=2`, `max=16`, and a huge default `queueCapacity`. When 10,000 tasks are submitted, will it definitely use 16 threads?

**Answer:** No. With a virtually unbounded queue, once core threads are busy, tasks get enqueued; max threads spawn only when the queue fills. Measure actual pool size.

**Question 2.** Does `ThreadPoolTaskExecutor.setQueueCapacity(0)` mean zero tasks are accepted?

**Answer:** No. It uses `SynchronousQueue` with no waiting buffer, handing off directly to threads or spawning up to `max`. Rejections occur only when capacity is exhausted.

**Question 3.** Producer emits 1,200 items/s while consumers commit 800 items/s. Without backpressure, roughly how much does backlog grow after 100 seconds?

**Answer:** Around `(1,200-800)×100 = 40,000 items` in a constant-rate model excluding retries and bursts.

**Question 4.** Average queue depth is 500 chunks and steady-state committed throughput is 100 chunks/s. Roughly what is the average queue wait time?

**Answer:** Around `500/100 = 5 seconds`, assuming the same measurement boundary and steady-state Little's Law conditions.

**Question 5.** Why can a bounded executor still hit OOM?

**Answer:** Individual tasks can be huge; the JVM also holds active chunks, broker prefetch, pending futures/replies, and native buffers. **Entry-count** bounds do not replace byte bounds.

**Question 6.** `QueueChannel(64).send(message, 2000)` returns `false`. May you ACK upstream and drop the item?

**Answer:** No, unless business rules permit dropping. Keep work intent durable and retry/restart cleanly, or fail the step with intact checkpoints.

**Question 7.** Is `ThreadPoolExecutor.CallerRunsPolicy` always safe with a remote chunking manager?

**Answer:** No. Manager threads may need to drain replies or hold transactions; running tasks inline can deadlock, extend timeouts, or corrupt ACKs. Shutdown also carries discard semantics to check.

**Question 8.** With 16 RabbitMQ consumers, `prefetch=2`, and each delivery holding 200 items × 16 KiB serialized, what is the nominal unacked data window?

**Answer:** `16×2×200×16KiB = 100MiB`, before copies and deserialized object graphs.

**Question 9.** Why doesn't `prefetch=2` guarantee the RabbitMQ queue stays short?

**Answer:** Prefetch bounds unacked deliveries to consumers—it does not bound ready messages sitting in the broker or producer publish rates.

**Question 10.** Does `RemoteChunkingManagerStepBuilder.throttleLimit(8)` mean the broker holds at most 8 messages?

**Answer:** No. It bounds pending chunk-processing requests in that manager/builder; the broker can hold other messages and other jobs/managers.

**Question 11.** A worker commits to the DB and disconnects before ACKing. The broker redelivers. Why does the business writer need idempotency?

**Answer:** Redelivery is normal in at-least-once messaging. Without business-level deduplication, the same operation can commit twice even with finite queues.

**Question 12.** Why not add an infinite retry queue when the DB returns 503/connection timeouts?

**Answer:** Retries boost arrival rate just as service rate drops, creating a positive feedback loop that bloats queues/memory and prolongs outages. Use backoff, jitter, budgets, and DLQs.

**Question 13.** A full RAM queue fails `JobExecution`. If the pod restarts, do unACKed tasks from that in-memory queue automatically come back?

**Answer:** Not automatically. You must rely on upstream ACKs, checkpoints, durable stores, and restart semantics; RAM queues lose contents on crash.

**Question 14.** When queue depth stays low while oldest message age climbs very high, what should you inspect?

**Answer:** Head-of-line blocking, poison messages, stalled workers, reply routing, or fairness—not merely raising capacity.

**Question 15.** Why keep `JobInstance` and `ExecutionContext` stable during post-overload recovery?

**Answer:** Creating fresh identifying parameters or altering partition ranges can reprocess or skip inputs. Restarting with accurate metadata pairs with idempotency and owner reconciliation.

**Question 16.** What proves a bounded-queue policy succeeded?

**Answer:** Queues, memory, and latency stay within budget, overload signals are observable, retries remain bounded, jobs restart cleanly, and **business outputs are complete and accurate with zero duplicate committed effects**.

## 36. Pre-Production Checklist for Bounded Queues

- [ ] Listed every queue/buffer across readers, executors, Integration channels, brokers, retries, and replies.
- [ ] Identified a durable **source of truth** for each work type without relying on a RAM queue.
- [ ] Measured arrival rate `λ` and committed throughput `μ` under both steady load and degraded downstream.
- [ ] Explicitly configured `ThreadPoolTaskExecutor` core/max/`queueCapacity` instead of ambiguous defaults.
- [ ] Configured `QueueChannel(capacity)` and timed send/receive with tested failure semantics.
- [ ] Defined rejection/block/`CallerRuns` policies handling unaccepted tasks without silent drops.
- [ ] Sized memory capacity using p95/p99 payload sizes and all copies, not just entry counts.
- [ ] Bounded active chunks/partitions, broker prefetch, and pending request/reply windows.
- [ ] Aligned JDBC/HTTP pools and global upstream quotas with JVM/worker replica counts.
- [ ] Bounded retries with exponential backoff/jitter and quarantined poison messages.
- [ ] Prevented deadlocks where producer blocking stalls reply consumers or holds DB transactions.
- [ ] Exported metrics for queue depth/age, active tasks, rejections, committed rates, and heap/cgroup usage.
- [ ] Tested worker crashes, manager crashes, and commit-before-ACK/reply with zero missing or duplicate side effects.
- [ ] Preserved valid partition names, snapshots, `JobParameters`, and restart metadata.
- [ ] Ran sustained overload tests long enough to surface queue growth, deadlocks, and retry storms.
- [ ] Prepared runbooks for draining, replaying, failover, and reconciling business outputs before raising load.

## 37. References

- [Spring Framework 6.2 — ThreadPoolTaskExecutor Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): `corePoolSize`, `maxPoolSize`, `queueCapacity`, underlying queue, and runtime metrics.
- [Spring Framework 6.2 — ExecutorConfigurationSupport Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ExecutorConfigurationSupport.html): `setRejectedExecutionHandler` and shutdown lifecycle.
- [Spring Integration 6.2 — Message Channel Implementations](https://docs.spring.io/spring-integration/reference/6.2/channel/implementations.html): bounded/unbounded `QueueChannel`, send timeouts, and `DirectChannel`.
- [Spring Integration — Configuring Message Channels](https://docs.spring.io/spring-integration/reference/channel/configuration.html): configuring `QueueChannel` capacity and persistent channel stores.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, `RepeatOperations`, partitioning, and remote chunking.
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): pending `throttleLimit` and `maxWaitTimeouts`.
- [Spring Batch 5.2 — ItemStream and Restart](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): checkpoints and chunk/restart lifecycle.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, and operational recovery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged deliveries, `basic.qos`, and prefetch count.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACKs, redeliveries, publisher confirms, and failure windows.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ready/unacked counts, durability, overload, and queue length.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for controlled work-unit claiming.
- [Java 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): `AbortPolicy`, `CallerRunsPolicy`, and queueing rules.

**Key takeaway:** **An unbounded queue creates zero new processing capacity—it merely converts unprocessed work into unbounded memory, disk, and latency over time.** Safe Spring Batch scaling requires **bounding every queue and in-flight window**, keeping work intent durable, pushing backpressure from downstream to producers, handling overload with **bounded blocking or controlled rejection**, measuring arrival vs. committed throughput, and preserving checkpoints and idempotency across crashes. A configuration succeeds only when it achieves **zero OOMs, zero deadlocks, zero silent data loss, zero duplicate side effects, and clean restarts of the same `JobInstance`**.
