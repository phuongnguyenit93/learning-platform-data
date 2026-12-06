# Bounding Fan-Out, Backpressure, and Latency Budgets

A Kafka application may run smoothly under low traffic, yet suffer rising latency, memory exhaustion, or consumer lag once events fan out to too many processing branches. The root cause rarely lies in a single broker; it usually stems from how the application amplifies traffic, queues waiting work, and reacts when downstream dependencies run slower than upstream producers.

Good design answers three questions: how many destinations receive an event, what the system does when receivers fall behind, and how much time each stage may consume within the end-to-end SLA. Fan-out, backpressure, and latency budgets must be designed together because adding branches increases total load, queueing, and tail latency.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish fan-out across consumer groups from fan-out caused by publishing to multiple topics or calling multiple downstream services.
- Estimate read, write, network, and concurrency load as branch counts grow.
- Explain why a single slow branch can inflate the latency of an entire request.
- Use Little's Law and drain rates to estimate queue depth, wait time, and recovery time after bursts.
- Design backpressure using admission control, bounded queues, producer buffers, consumer pause/resume, and downstream concurrency limits.
- Avoid breaking ordering or committing offsets ahead of completed work during asynchronous processing.
- Allocate latency budgets across producers, Kafka, consumers, downstream dependencies, and acknowledgements.
- Tune timeouts, retries, batch sizes, and concurrency to meet SLAs instead of blindly raising limits everywhere.
- Monitor fan-out amplification, queue saturation, consumer lag, tail latency, and backlog drain capacity.

## 2. Fan-Out in Kafka Applications

Fan-out occurs when one event or processing result is delivered to multiple recipients. Kafka supports several fan-out patterns, each carrying distinct costs and semantics.

### 2.1. One Topic, Multiple Consumer Groups

For example, topic `orders` is read by three independent groups:

- `order-projection`: updates a read model.
- `fraud-detection`: evaluates risk.
- `notification`: sends notifications.

Each consumer group maintains its own offsets and read pace. Groups do not share a single read pass; each group receives all records across its subscribed partitions.

~~~mermaid
flowchart LR
    P["Order service"] --> T[("orders topic")]
    T --> G1["order-projection"]
    T --> G2["fraud-detection"]
    T --> G3["notification"]
    G1 --> R1["Read model"]
    G2 --> R2["Risk engine"]
    G3 --> R3["Email / push"]
~~~

When `G` consumer groups read an entire topic, the broker serves every record once per group. Stored log copies inside Kafka do not multiply with group count, yet network egress, fetch requests, broker CPU, and downstream work scale with `G`.

Rough estimate:

~~~text
Client fetch bytes/s ~= topic bytes/s * number_of_full_read_groups
~~~

This approximates total read traffic when every group reads the full stream at steady pace. Actual load depends on consumption rate, fetch batching, page cache, replica locality, compression, and partition count.

### 2.2. One Consumer Group with Multiple Consumer Instances

Consumers inside the same group split partition assignments. Given a topic with `P` partitions and `C` consumer instances in one group:

~~~text
Active consumers <= min(P, C)
~~~

Normally, each partition is assigned to at most one active member in a group at a time. With 24 partitions and 40 consumer instances, at most 24 instances receive partitions for that topic; the extra instances add zero parallelism for it.

Adding instances differs fundamentally from adding consumer groups:

- Adding members to a group scales parallel consumption up to the partition count.
- Adding groups creates additional full-topic read streams and increases broker fetch load.

### 2.3. Fan-Out by Publishing to Multiple Topics

A service may consume an event and emit records into several downstream topics:

~~~text
orders
  -> order-created
  -> billing-commands
  -> inventory-commands
  -> notification-commands
~~~

This adds write traffic and stored records in destination topics. If each branch requires separate retention, storage and replication capacity scale accordingly.

Use multiple topics when branches have distinct data contracts, access controls, retention windows, or lifecycles. When multiple systems simply read the same event, separate consumer groups on the source topic are usually simpler.

### 2.4. Synchronous Fan-Out on the Request Path

An API might invoke multiple services concurrently:

~~~text
HTTP request
  -> Kafka publish
  -> inventory API
  -> payment API
  -> notification API
  -> wait for all results
~~~

If the API awaits every branch, completion time is bounded by the slowest branch. Waiting on a best-effort branch inside the request path inflates tail latency without adding value to the user response.

Classify every branch:

- **Mandatory:** the request succeeds only after this branch completes or persists durably.
- **Deferrable:** asynchronous processing and later status tracking are acceptable.
- **Best-effort:** safe to shed or skip under overload, while emitting appropriate metrics or events.
- **Retryable:** requires bounded retries, idempotency, and a dead-letter policy.

Never treat all branches with equal priority and identical deadlines when business requirements differ.

## 3. Quantifying Fan-Out Amplification

### 3.1. Calculating Traffic by Branch Count

Suppose a topic ingests:

- 5,000 events/s.
- 2 KB average payload.
- 4 consumer groups reading the full topic.

Logical input data rate:

~~~text
5,000 * 2 KB = 10 MB/s
~~~

Total broker egress across groups when each keeps up:

~~~text
10 MB/s * 4 = 40 MB/s
~~~

40 MB/s estimates client fetch traffic, not disk usage. Replication traffic and client fetch traffic are separate resource budgets.

If an application writes copies to three destination topics with RF=3, logical write rates and replica bytes multiply per destination topic and its replication factor.

### 3.2. Proportional Fan-Out

Not every branch needs every event. If branch `i` processes a fraction `f_i` of incoming traffic:

~~~text
Output_rate_i = Input_rate * f_i

Total_output_rate = sum(Output_rate_i)
~~~

Example:

| Branch | Event Share | Rate at 5,000 events/s |
|---|---:|---:|
| Projection | 100% | 5,000/s |
| Fraud | 30% | 1,500/s |
| Notification | 70% | 3,500/s |
| Analytics | 100% | 5,000/s |

Combined branch processing hits 15,000 events/s—three times the 5,000 events/s ingress rate.

### 3.3. Retries Amplify Load Further

When a branch fails and retries, downstream call volume exceeds incoming event volume.

With independent per-attempt failure probability `p` and at most `A` total attempts (including the first), expected attempts can be estimated as:

~~~text
E[attempts] = 1 + p + p^2 + ... + p^(A-1)
            = (1 - p^A) / (1 - p), when p != 1
~~~

That formula is an idealized model. In real incidents, failures are correlated: when a downstream dependency slows down, many requests fail together, causing retries to pile load onto an already weakened system.

Therefore:

- Cap maximum retry attempts.
- Use exponential backoff with jitter.
- Set a total deadline covering all retries.
- Apply circuit breakers or admission control in front of downstream services.
- Route persistent failures to a retry topic or DLQ per policy.
- Ensure operations carry idempotency keys whenever they may repeat.

### 3.4. Tail Latency Grows with Branch Count

When a request waits on `N` parallel branches, overall latency equals the slowest branch:

~~~text
T_request = max(T_1, T_2, ..., T_N)
~~~

If each branch completes within 100 ms 99% of the time and latencies are independent:

~~~text
P(all branches <= 100 ms) = 0.99^N
~~~

With 20 branches:

~~~text
0.99^20 ~= 81.8%
~~~

Even though every single branch has a p99 under 100 ms, only about 81.8% of combined requests finish all 20 branches within 100 ms under independence. In practice, branches correlate further through shared networks, brokers, and databases.

Design consequences:

- Never wait on non-mandatory branches in the request path.
- Set per-branch deadlines tighter than the overall deadline.
- Use bulkheads so one failing branch cannot starve threads or connections of others.
- Track p95/p99 per branch alongside end-to-end latency.
- Eliminate unnecessary fan-out and avoid repeated downstream lookups for the same data.

## 4. Queueing, Little's Law, and Backlog Limits

Backpressure only works when an application knows where queues build up and bounds them explicitly.

### 4.1. Little's Law

In a stable system:

~~~text
L = lambda * W
~~~

Where:

- `L`: average number of items in the system or queue.
- `lambda`: average throughput (items/s).
- `W`: average time an item spends in the system (seconds).

For example, if a service processes 2,000 events/s and averages 10,000 events in flight:

~~~text
W = L / lambda
  = 10,000 / 2,000
  = 5 seconds
~~~

If the queue grows from 10,000 to 30,000 events while throughput stays flat, average wait time triples. Larger buffers delay failures without speeding up processing.

Little's Law applies to stable systems with matching scope measurements. Do not divide one topic's lag by another service's throughput if the two metrics measure different data flows.

### 4.2. Queue Growth Rate

Let:

- `lambda_in`: event arrival rate.
- `mu_out`: completion rate.
- `Q0`: initial backlog.

When `lambda_in > mu_out`, backlog grows approximately as:

~~~text
Q(t) = Q0 + (lambda_in - mu_out) * t
~~~

If producers send 4,000 events/s while consumers process 3,000 events/s:

~~~text
Backlog_growth = 4,000 - 3,000
               = 1,000 events/s
~~~

After 10 minutes at steady mismatch, backlog reaches roughly 600,000 events.

Long-term stability requires average capacity to exceed average arrival rate, plus headroom to absorb bursts and drain backlogs.

### 4.3. Backlog Drain Time

Once traffic returns to normal and consumers outpace new arrivals:

~~~text
Drain_time = Backlog / (mu_out - lambda_normal)
~~~

With a 600,000-event backlog, 4,000 events/s processing capacity, and 2,500 events/s normal ingress:

~~~text
Drain_time = 600,000 / (4,000 - 2,500)
           = 400 seconds
           = 6 minutes 40 seconds
~~~

If `mu_out <= lambda_normal`, the backlog never shrinks. Adding consumers helps only if the bottleneck truly is consumer parallelism and sufficient partitions, CPU, database, and network headroom exist.

### 4.4. Estimating Queue Memory

If a queue holds `Q` records averaging `S` serialized bytes each:

~~~text
Queue_bytes ~= Q * S * memory_overhead_factor
~~~

For 50,000 records of 4 KB each with an assumed 1.5x heap overhead factor:

~~~text
50,000 * 4 KB * 1.5 ~= 300 MB
~~~

Measure the overhead factor against your actual object model, headers, wrappers, and queue structures. In Java, deserialized object graphs consume significantly more heap than raw serialized bytes—never size heap queues from payload size alone.

Kafka topics provide a durable disk-backed backlog within retention, yet consumers also buffer records in fetch caches, poll results, executor queues, and object graphs. Count all client-side buffers too.

## 5. What Is Backpressure?

Backpressure slows down or rejects incoming work when downstream components cannot keep up. Its goal is keeping queues bounded, protecting resources, and maintaining predictable latency.

Three primary responses exist:

| Response | Behavior | When Appropriate |
|---|---|---|
| Slow down | Throttle send or poll rates | Producers can wait and upstream supports flow control |
| Bounded buffer | Hold a capped amount of work | Short bursts need smoothing |
| Reject / shed | Refuse or drop work per policy | System is overloaded and critical requests must survive |

An unbounded queue is not backpressure. It merely trades downstream failures for heap exhaustion, GC pauses, or disk-full outages.

### 5.1. End-to-End Backpressure

~~~mermaid
flowchart LR
    A["HTTP / upstream"] --> B["Admission control"]
    B --> C["Bounded producer queue"]
    C --> D[("Kafka topic")]
    D --> E["Consumer poll"]
    E --> F["Bounded worker queue"]
    F --> G["Downstream service"]
    G --> H["Database / API"]
    H -. "Queue full / slow response" .-> F
    F -. "Pause / limit poll" .-> E
    C -. "Reject / retry later" .-> B
~~~

Bottlenecks can arise at any layer:

- HTTP request queue.
- Application executor.
- Producer buffer.
- Kafka broker or network.
- Consumer poll cache.
- Worker queue.
- Database connection pool.
- External API rate limit.

Bounding one queue helps little if the next queue remains unbounded.

### 5.2. Classify Work Before Shedding Load

Not every event may be dropped:

- Mandatory business commands: reject upstream or retain for durable retry.
- Low-value telemetry events: sample or drop per agreed policy.
- Deferrable notifications: persist to a topic and process later.
- Audit events: never drop silently; require durable acceptance or explicit error.
- Duplicate events: deduplicate via `eventId` or idempotency keys.

Define overload policies per business domain rather than applying one drop rule across all topics.

## 6. Producer-Side Backpressure

Java producers send asynchronously via `send()`, yet `send()` still blocks waiting for metadata or buffer allocation. When the buffer fills, the producer blocks up to `max.block.ms` and throws if space remains unavailable.

Relevant settings:

| Setting | Role |
|---|---|
| `buffer.memory` | Total memory the producer uses to buffer records awaiting send |
| `max.block.ms` | Max duration calls like `send` or `partitionsFor` may block waiting on metadata or buffers |
| `batch.size` | Target batch size per partition |
| `linger.ms` | Wait window to accumulate additional records into a batch |
| `delivery.timeout.ms` | Total upper bound to report success or failure after `send` |
| `request.timeout.ms` | Wait duration for a single broker request response |
| `max.in.flight.requests.per.connection` | Unacknowledged requests permitted per connection |
| `compression.type` | Batch compression codec |

In Kafka 4.4, defaults are `buffer.memory` = 32 MiB, `batch.size` = 16 KiB, `linger.ms` = 5 ms, `max.block.ms` = 60 seconds, and `delivery.timeout.ms` = 120 seconds. Treat these as reference defaults, not SLA-tuned production settings.

### 6.1. Admission Limits Before the Producer

Never feed unlimited requests into an unbounded executor and let the producer block threads arbitrarily. Bound in-flight sends and define behavior when slots run out.

Example using a semaphore with Spring Kafka:

~~~java
@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;
    private final Semaphore permits = new Semaphore(500);

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Producer capacity is full"));
        }

        try {
            return kafkaTemplate
                .send("orders", event.orderId(), event)
                .whenComplete((result, error) -> permits.release());
        }
        catch (RuntimeException ex) {
            permits.release();
            throw ex;
        }
    }
}
~~~

The semaphore caps sends awaiting completion callbacks; it does not replace producer buffers or Kafka quotas. The number 500 is illustrative—size it from throughput, ack latency, heap, and SLAs.

At the HTTP layer, translate capacity rejections into `429 Too Many Requests` or `503 Service Unavailable` with appropriate retry guidance. Never return success before the broker acknowledges if the API promises durable acceptance.

### 6.2. Never Wait Forever on Futures

`KafkaTemplate.send()` returns a `CompletableFuture` in modern Spring Kafka releases. Enforce a request-layer timeout:

~~~java
publisher.publish(event)
    .orTimeout(250, TimeUnit.MILLISECONDS)
    .whenComplete((result, error) -> {
        if (error != null) {
            // Record metric and return error per API contract.
        }
    });
~~~

Timing out the application `Future` does not cancel a record already accepted by or in flight inside the producer. Even after a caller times out, the producer callback can still succeed later. Design idempotency and request state so client retries do not duplicate business events.

### 6.3. Batching Is Not Backpressure

Raising `linger.ms` or `batch.size` cuts request overhead and raises throughput, yet increases batch wait time and memory per active partition.

A full producer buffer is not fixed merely by enlarging `buffer.memory`. Diagnose first:

- Are brokers throttling or acknowledging slowly?
- Which partitions have deep batch queues?
- Are serialization or partitioners CPU-bound?
- Are downstream consumers lagging?
- Are too many producer instances creating excessive active partition buffers?

### 6.4. Producer Ordering and Retries

When partition ordering matters, keep idempotence enabled and do not change `max.in.flight.requests.per.connection` recklessly. With idempotence enabled, the producer enforces safe retry/order invariants. Disabling idempotence alongside multiple in-flight requests lets retried older batches reorder behind newer ones.

## 7. Consumer-Side Backpressure

Consumers fetch data and receive batches through `poll()`. When processing slows down, control both records returned per poll and the interval between polls.

### 7.1. max.poll.records

`max.poll.records` caps records returned by a single `poll()` call. The Kafka 4.4 default is 500.

If each record takes 20 ms on average sequentially across 500 records:

~~~text
500 * 20 ms = 10,000 ms = 10 seconds
~~~

That assumes average speed; p95/p99 spikes, downstream timeouts, and GC pauses push batch durations higher. Size batches with clear headroom beneath `max.poll.interval.ms`.

`max.poll.records` does not cap total bytes fetched from brokers. The consumer can buffer fetched batches in memory and hand them out across multiple `poll()` calls.

### 7.2. max.poll.interval.ms

`max.poll.interval.ms` caps time between `poll()` invocations under group management. Missing that deadline causes the group coordinator to consider the consumer dead and rebalance its partitions elsewhere.

Do not raise `max.poll.interval.ms` to mask a wedged handler. Shrink batch sizes, cap downstream work, or offload to bounded workers while keeping the poll loop responsive.

### 7.3. Pausing and Resuming Partitions

When worker queues near capacity, pause the consumer or partitions to stop pulling new records while keeping the poll loop alive. Once the queue drains below a low threshold, resume fetching.

Spring Kafka listener containers support `pause()` and `resume()`. Pausing takes effect before the next poll; the container continues polling heartbeats/protocol metadata without returning new records while paused, preventing spurious rebalances.

Container control example:

~~~java
@Component
public class ConsumerFlowController {

    private final KafkaListenerEndpointRegistry registry;

    public ConsumerFlowController(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseOrdersListener() {
        MessageListenerContainer container =
            registry.getListenerContainer("ordersListener");

        if (container != null) {
            container.pause();
        }
    }

    public void resumeOrdersListener() {
        MessageListenerContainer container =
            registry.getListenerContainer("ordersListener");

        if (container != null) {
            container.resume();
        }
    }
}
~~~

The listener must declare an ID:

~~~java
@KafkaListener(
    id = "ordersListener",
    topics = "orders",
    groupId = "order-projection"
)
public void consume(OrderCreated event) {
    projectionService.apply(event);
}
~~~

In production, drive `pause()` and `resume()` using queue depth with hysteresis: pause above a high watermark, and resume only below a low watermark to prevent flapping around a single threshold.

### 7.4. Bounded Worker Queues

When offloading listener tasks to an executor, always bound its queue:

~~~java
@Bean
public ThreadPoolTaskExecutor orderExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("order-worker-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.AbortPolicy());
    return executor;
}
~~~

When the queue fills, never drop records silently or commit offsets before work finishes. Choose one of these patterns:

- Pause partitions before the queue runs out of slots.
- Process synchronously inside the listener with smaller batches.
- Write records to a durable handoff topic and commit only after the handoff succeeds.
- Apply explicit retry and DLQ policies.

### 7.5. Offset Commits and Asynchronous Processing

With concurrent workers, offset 102 can finish before offset 101. Never commit offset 103 just because 102 completed while 101 is still running.

A committed offset tells Kafka where to resume after a restart; committing past unfinished records drops work on crash.

Safe async offset tracking requires:

- Disabling auto-commit when the app manages completion explicitly.
- Tracking contiguous completed offsets per partition.
- Committing only the highest offset where every preceding offset has finished.
- Pausing partitions when in-flight work reaches capacity.
- Preserving ordering when keys/partitions require it.
- Verifying behavior during rebalances while workers are mid-flight.

If async intra-partition parallelism is unnecessary, sequential processing inside the listener makes ordering and offset semantics far simpler.

## 8. Downstream Backpressure

Consumers can pull from Kafka faster than downstream databases or APIs can absorb. Raising consumer concurrency under those conditions makes overload worse.

Enforce explicit limits:

- Database connection pools.
- Max concurrent HTTP calls.
- Per-host rate limits.
- Request timeouts.
- Bounded retry queues.
- Circuit breakers.
- Dedicated bulkheads per downstream dependency.
- Payload and batch size caps.

If a database sustains 800 transactions/s, running 2,000 concurrent consumer tasks will not make the database 2.5x faster—it causes connection wait queues, lock contention, and timeouts.

Use semaphores or bulkheads sized to downstream capacity. When downstream saturates, pause the consumer and let Kafka retain the backlog instead of stuffing it into heap and connection pools.

### 8.1. Retries and Dead-Letter Topics

Retries can run in the listener thread, via retry topics, or via a scheduler. Each affects ordering and latency differently:

- Short bounded in-place retries suit brief transient hiccups.
- Retry topics unblock the main partition, though newer events can pass older failing events.
- DLQs hold records unprocessable after max attempts.
- Use increasing backoff with jitter so consumers do not retry in lockstep.
- Keep retries inside business deadlines; expired events should not retry forever.

Never retry permanent failures like invalid schemas or validation errors the same way as transient database timeouts.

## 9. Building an End-to-End Latency Budget

A latency budget allocates maximum allowed time across processing stages to meet an SLA.

### 9.1. Decomposing the Path

An event flow typically includes:

~~~mermaid
flowchart LR
    A["API ingress"] --> B["Admission + serialize"]
    B --> C["Producer buffer / batch"]
    C --> D["Broker append + ack"]
    D --> E["Consumer lag / fetch"]
    E --> F["Business processing"]
    F --> G["Downstream API / DB"]
    G --> H["Offset commit / response"]
~~~

Total budget:

~~~text
T_end_to_end =
  T_ingress
  + T_admission
  + T_producer
  + T_broker
  + T_queue
  + T_processing
  + T_downstream
  + T_commit
~~~

Define every stage with non-overlapping start/end points. If `T_producer` includes buffer wait, do not double-count `T_batch`.

### 9.2. Example 500 ms Latency Budget

Suppose an API promises events update projections within 500 ms at target load:

| Stage | Example Budget |
|---|---:|
| API ingress and validation | 25 ms |
| Admission, serialization, and producer queue | 35 ms |
| Broker append and acknowledgement | 40 ms |
| Consumer queue/fetch lag | 80 ms |
| Business processing | 90 ms |
| Database/downstream | 170 ms |
| Commit and response completion | 30 ms |
| Headroom | 30 ms |
| **Total** | **500 ms** |

These numbers are an illustrative budget, not Kafka defaults; calibrate against measured p95/p99 distributions and real SLAs.

Never sum individual stage p99s and claim the sum equals the end-to-end p99. The percentile of a sum depends on stage distributions and correlations. Treat stage budgets as operational guardrails and measure true end-to-end histograms via correlation IDs or traces.

### 9.3. Deadlines and Timeouts

Each downstream call needs a timeout smaller than the request's remaining budget. With a 500 ms total deadline and 250 ms already spent, never issue a downstream call with a 2-second timeout.

Model:

~~~text
Remaining_budget = Deadline - Current_time

Call_timeout = min(Service_timeout, Remaining_budget)
~~~

Distinguish timeout types:

- Connect timeout: establishing the network connection.
- Request/response timeout: waiting for a reply.
- Producer delivery timeout: total bound to report send outcome.
- Consumer processing deadline: time budget to process an event.
- Retry deadline: total window allowed for retries.
- API deadline: total wait budget for the caller.

Avoid setting all timeouts equal. Inner timeouts should be shorter than outer deadlines so layers have room to handle errors or return clean responses.

### 9.4. Kafka Producer Latency

`linger.ms` adds wait time to assemble batches when batches are not yet full (default 5 ms in Kafka 4.4). `delivery.timeout.ms` covers queuing, broker acknowledgement, and retries, and must be at least `request.timeout.ms + linger.ms`.

If an API must respond within 200 ms, never block the request thread waiting on the default 120-second `delivery.timeout.ms`. Decide whether the API returns right after Kafka acknowledges or uses asynchronous status tracking.

### 9.5. Consumer Lag as Latency

Consumer lag measured in unread record count does not translate directly into time delay. As throughput varies or partitions progress at different rates, the same lag count represents different wait times.

Rough estimate at steady consume rate:

~~~text
Lag_time_estimate ~= Lag_records / Consume_rate_records_per_second
~~~

Track both lag counts and time elapsed from event creation/append until consumption begins. Measure per partition to spot the slowest partition.

## 10. Selecting Timeouts, Retries, and Concurrency

### 10.1. Deadline-Driven Timeouts

For a 1-second request deadline:

- Validation and admission: max 50 ms.
- Producer ack: max 150 ms.
- Consumer wait: max 300 ms.
- Downstream: max 350 ms.
- Commit/response: 50 ms.
- Headroom: 100 ms.

If the producer already consumed the budget, do not invoke downstream services as if a full second remained. Propagate deadlines or remaining budgets across layers.

### 10.2. Retries with Backoff and Jitter

Example retry schedule:

~~~text
attempt 1: immediate
attempt 2: 100 ms + jitter
attempt 3: 200 ms + jitter
attempt 4: 400 ms + jitter
then: dead-letter / fail
~~~

These values are illustrative, not universal constants. Total retry time must fit within remaining deadlines or hand off asynchronously.

Jitter prevents retry storms when many consumers experience an outage simultaneously.

### 10.3. Sizing Concurrency to Actual Capacity

Estimate baseline concurrency from target throughput and average service time:

~~~text
Concurrency_required ~= Throughput_target * Service_time
~~~

For 1,000 events/s at 20 ms service time per event:

~~~text
Concurrency_required ~= 1,000 * 0.020 = 20
~~~

This Little's Law estimate is only a starting point; also factor in CPU cores, I/O wait, partition counts, downstream caps, and tail latency. Excessive concurrency increases lock contention, context switching, and queueing.

### 10.4. Consumer Concurrency Cannot Exceed Partition Count

With 16 partitions and 40 consumer instances in a group, at most 16 instances actively consume partitions of that topic. Scaling parallelism further requires reviewing partition count, key distribution, and broker capacity.

Never add partitions solely to fix a slow downstream dependency. If the database is the bottleneck, adding partitions and consumers simply drives more concurrent requests into the database.

## 11. Tuning Producers and Consumers by Goal

### 11.1. Producer: Throughput vs. Latency

| Goal | Tuning Direction | Trade-off |
|---|---|---|
| Lower request overhead | Raise `batch.size`/`linger.ms` reasonably | Increases batch assembly wait |
| Reduce network bytes | Enable compression codec | Uses more CPU |
| Cap producer heap | Bounded buffers and admission control | Callers may block or get rejected |
| Bound send duration | Align `delivery.timeout.ms` with SLA | Sends may fail sooner |
| Preserve ordering | Enable idempotence and appropriate in-flight settings | May limit single-connection throughput |

Starting benchmark configuration:

~~~properties
acks=all
enable.idempotence=true
compression.type=lz4
batch.size=32768
linger.ms=5
buffer.memory=67108864
max.block.ms=500
request.timeout.ms=1000
delivery.timeout.ms=3000
~~~

These figures are lab starting points, not blanket production recommendations. Validate against durability targets, broker timeouts, replication latency, and SLAs. Ensure `delivery.timeout.ms >= request.timeout.ms + linger.ms`.

### 11.2. Consumer: Controlling Work per Poll

Example configuration:

~~~properties
enable.auto.commit=false
max.poll.records=100
max.poll.interval.ms=300000
fetch.max.bytes=52428800
max.partition.fetch.bytes=1048576
~~~

`max.poll.records=100` shrinks records returned per `poll()` from the default 500, without directly capping all fetched/cached bytes. Size fetch limits to match record sizes and memory budgets.

If batch processing takes too long, lower `max.poll.records` or optimize downstream calls before raising `max.poll.interval.ms`.

### 11.3. Spring Kafka Listener Concurrency

Example:

~~~java
@KafkaListener(
    id = "orderProjection",
    topics = "orders",
    groupId = "order-projection",
    concurrency = "8"
)
public void onOrder(OrderCreated event) {
    projectionService.apply(event);
}
~~~

`concurrency` spawns consumer threads inside the listener container. Match it to partition count and downstream capacity. On a 6-partition topic, concurrency 8 does not activate 2 extra partitions for the group.

## 12. Measuring Fan-Out and Backpressure

Do not monitor CPU and memory alone. Instrument every queue, branch, and end-to-end latency.

### 12.1. Producer Metrics

Track:

- `record-send-rate`.
- `record-error-rate`.
- `record-retry-rate`.
- `request-latency-avg/max`.
- `buffer-available-bytes`.
- Buffer pool wait time.
- `record-queue-time-avg`.
- `batch-size-avg`.
- `compression-rate-avg`.

Steadily falling available buffer bytes or rising buffer wait indicates slow brokers/networks or producers sending faster than they drain.

### 12.2. Consumer Metrics

Track:

- `records-consumed-rate`.
- `records-lag-max` or per-partition lag.
- `fetch-latency-avg/max`.
- `records-lag` over time.
- `commit-latency-avg/max`.
- `last-poll-seconds-ago`.
- Rebalance count/rate.
- Pause duration and paused partition count.
- Worker queue depth and rejected task count.

Exact metric names vary by client version and exporter; verify JMX metric names for your version.

### 12.3. Application and Downstream Metrics

Track:

- Queue depth and queue wait time.
- Active worker count and rejected tasks.
- Remaining semaphore permits.
- HTTP connection pool pending/acquired counts.
- Database pool active/idle/wait counts.
- Downstream timeout and error rates.
- Retry attempt counts and DLQ rate.
- End-to-end p50/p95/p99 latency.
- Per-branch latency and branch completion rate.

Carry `eventId`/`correlationId` and timestamps to measure ingress-to-completion duration. Avoid computing fine-grained latencies from timestamps across unsynchronized hosts; use monotonic clocks within processes alongside clock synchronization across nodes.

### 12.4. Detecting Fan-Out Amplification

Measure these ratios:

~~~text
Consumer_work_amplification =
  total_branch_events_processed / source_events_ingested

Retry_amplification =
  total_attempts / unique_events

Fetch_amplification =
  total_consumer_fetch_bytes / source_topic_bytes
~~~

If one source event triggers 6 processing branches averaging 1.4 attempts each (including the initial attempt), processing invocations approach 8.4x source events in that window. Instrument `eventId` and attempt numbers to separate legitimate fan-out from retries and duplicates.

## 13. Load Testing and Validating Budgets

### 13.1. Define Representative Workloads

Include:

- Average and peak events/s.
- Payload size distributions, not just averages.
- Partition counts.
- Consumer group counts.
- Per-branch fan-out ratios.
- Retry and downstream error rates.
- p50/p95/p99 processing times.
- Producer/consumer instance counts.

### 13.2. Step Load Testing

Run steps at 25%, 50%, 75%, 100%, and 125% of target load. At each step record:

- Ingress and egress throughput.
- p50/p95/p99 latency.
- Consumer lag.
- Producer buffer wait.
- Worker queue depth.
- CPU, heap, and GC behavior.
- Broker request, network, and disk metrics.
- Downstream pool saturation.
- Error, retry, and DLQ rates.

Stop ramping if queues grow unboundedly, p99 breaches budget, or downstream pools saturate.

### 13.3. Burst and Recovery Testing

Example profile:

1. Run steady state at 2,000 events/s for 10 minutes.
2. Spike to 5,000 events/s for 2 minutes.
3. Return to 2,000 events/s.
4. Measure peak backlog and drain time.
5. Repeat while one downstream is slow or returning errors.
6. Confirm queues stay bounded and heap does not grow unboundedly.

A system recovers cleanly only if backlogs drain after bursts, latency returns within budget, and retries do not storm.

### 13.4. Testing a Slow Branch

Deliberately degrade one downstream dependency:

- Increase latency 5x.
- Inject a 10% error rate.
- Trigger timeouts or connection resets.
- Constrain connection pools.

Verify that the degraded branch does not exhaust executors or connection pools of healthy branches, and that requests not requiring that branch still meet their SLAs.

## 14. Lab: Designing Fan-Out and Backpressure for Orders

### Objective

Build an order event pipeline with three independent consumer branches, producer admission limits, and consumer pausing when downstream queues near capacity.

### Step 1: Create Topic and Consumer Groups

Create topic `orders` with 12 partitions in a lab cluster. Create three applications/groups:

- `order-projection`.
- `fraud-detection`.
- `notification`.

Each group reads the full topic. Record consumer lag and fetch throughput per group.

### Step 2: Generate Source Load

Produce 1,000 events/s with 2 KB average payload. Record producer and broker throughput.

### Step 3: Add More Branches

Add two more consumer groups. Compare broker egress and CPU. Confirm stored log copies do not multiply with group count while fetch traffic rises.

### Step 4: Slow Down One Branch

Inject a 100 ms delay into `notification`. Observe queue depth, consumer lag, and latency of the other two branches.

If a request awaits all three branches, verify overall completion tracks the slowest branch. If `notification` is optional, decouple it asynchronously.

### Step 5: Bound Producer Admission

Add a semaphore or bounded queue to the producer service. When full, return retryable errors per the API contract. Monitor rejected requests and producer buffer wait.

### Step 6: Bound Consumer Work

Size `max.poll.records` to match processing duration. Use a bounded worker queue and pause/resume the listener around high/low watermarks.

### Step 7: Test Retries and Downstream Failures

Configure downstream transient errors. Use backoff with jitter and capped attempts. Confirm retries do not push total load past recovery capacity.

### Step 8: Measure the Latency Budget

Attach correlation IDs and record timestamps at:

- Event accepted.
- Producer acknowledged.
- Consumer started.
- Processing completed.
- Downstream completed.
- Offset committed.

Compute end-to-end p50/p95/p99 and compare against the allocated budget.

### Step 9: Test Burst and Drain

Double ingress rate for two minutes, then return to baseline. Measure peak backlog, drain rate, and time to stabilize.

### Step 10: Document Findings

Record:

- Before/after fan-out amplification.
- Consumer fetch traffic.
- Producer queue/buffer saturation.
- Consumer lag and worker queue depth.
- Backlog drain time.
- Per-branch and end-to-end p95/p99.
- Selected high/low watermarks.
- Retry and load-shedding policies.
- Remaining bottlenecks.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Confusing consumer instances with consumer groups | Underestimates fetch traffic | Distinguish in-group parallelism from cross-group fan-out |
| Awaiting all branches on the request path | Tail latency tied to slowest branch | Await only mandatory branches |
| Using unbounded queues | Heap growth, GC pauses, or OOM | Use bounded queues and admission control |
| Only enlarging producer buffers | Delays failure without raising throughput | Fix bottlenecks and throttle ingress |
| Increasing consumer concurrency when DB is saturated | Higher connection waits and timeouts | Cap concurrency to downstream capacity |
| Watching lag count alone | Hides true time delay | Measure event age and per-partition lag |
| Pausing consumers by stopping `poll()` completely | Triggers group eviction and rebalances | Use container pause/resume to keep poll loops active |
| Committing offsets before async work completes | Loses processing after restarts | Commit only contiguous completed offsets |
| Retrying immediately without limits | Retry storms | Use exponential backoff, jitter, and attempt caps |
| Using retry topics without checking ordering | Newer events overtake older ones | Define ordering contracts and keys |
| Raising `max.poll.interval.ms` to hide hung handlers | Delays failure detection and rebalances | Shrink batches, bound work, and monitor poll intervals |
| Summing stage p99s as end-to-end p99 | Misjudges true SLA compliance | Measure end-to-end histograms; use stage budgets as controls |
| Counting topic fan-out while forgetting groups | Misses fetch load | Inventory both output topics and consumer groups |
| Skipping burst/recovery tests | System fails to drain backlogs | Load test bursts and measure drain time |

## 16. Production Checklist

- [ ] Inventory topics, partitions, consumer groups, and fan-out branches.
- [ ] Classify branches as mandatory, deferrable, best-effort, or retryable.
- [ ] Calculate output event rates and per-group fetch traffic.
- [ ] Assess tail latency when requests await multiple branches.
- [ ] Define SLAs and end-to-end latency budgets.
- [ ] Measure per-stage and end-to-end p50/p95/p99.
- [ ] Propagate deadlines/remaining timeouts across layers.
- [ ] Bound producer admission and application queues.
- [ ] Verify producer `buffer.memory`, `max.block.ms`, and `delivery.timeout.ms`.
- [ ] Tune `batch.size`, `linger.ms`, and compression via benchmarks.
- [ ] Preserve idempotence and ordering per business requirements.
- [ ] Size `max.poll.records` to batch processing duration.
- [ ] Keep poll loops active and implement pause/resume properly.
- [ ] Enforce bounded worker queues and downstream concurrency limits.
- [ ] Commit offsets only after corresponding processing completes.
- [ ] Configure retry limits, exponential backoff, and jitter.
- [ ] Define DLQs and idempotency for retried operations.
- [ ] Monitor consumer lag, event age, queue depth, and drain rate.
- [ ] Monitor producer buffer wait and rejected admissions.
- [ ] Monitor downstream pool saturation and timeouts.
- [ ] Load test peak traffic and bursts.
- [ ] Verify backlog drains after downstream recovery.
- [ ] Define explicit load-shedding policies per event type.
- [ ] Update capacity models whenever fan-out or traffic changes.

## 17. References

- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – KafkaProducer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Apache Kafka 4.4 – KafkaConsumer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Spring Kafka – Pausing and Resuming Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/pause-resume.html)

Fan-out governs how many branches process each event; backpressure keeps ingress rates within processing capacity; latency budgets allocate time across every stage. When all three are measured and bounded together, Kafka absorbs bursts without turning backlogs into heap growth, retry storms, or runaway tail latency.
