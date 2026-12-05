# Middleware Connection Pools When Scaling Spring Batch

## 1. Why Care About Connection Pools?

A Spring Batch job processing millions of records may read data from a database, send events to RabbitMQ/Kafka, update Redis, call HTTP APIs, or receive work from a message broker. When scaling from one worker to multiple threads, partitions, or processing nodes, the number of operations targeting **middleware** also increases. Without managing connections, a job can waste time repeatedly creating connections, hit broker limits, or wait for resources longer than it spends processing data.

Within the **Resource pool** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, this lesson focuses on **middleware connection pools**: how to reuse connections or session resources, calculate concurrency limits, measure bottlenecks, and ensure safe retry/restart behavior when scaling Spring Batch. The scope covers multi-threaded steps, parallel steps, local partitioning, and distributed batch architectures.

After this lesson, you will be able to:

- Identify which middleware uses TCP connection pools, which primarily reuses channels/sessions, and which uses clients with internally managed connections.
- Estimate pool size from concurrent worker count, in-flight requests, and server-side limits.
- Configure an example channel pool with Spring AMQP and understand why `cache size` differs from a `hard limit`.
- Distinguish connection-acquisition wait timeouts from send/receive timeouts, and handle overload using backpressure.
- Analyze the impact of pooling on transactions, retries, restarts, idempotency, and operational metrics.

> **Concept:** A pool is a mechanism for retaining and lending out expensive resources such as connections, channels, sessions, or HTTP connections. Not every middleware library has a `borrow/return` model like JDBC's HikariCP. You must understand accurately which resource the client manages.

## 2. Distinguishing TCP Connections, Channels, Sessions, and Clients

When someone says "increase the pool to 32," you first need to answer: **32 of which resource?**

| Middleware/Client | Typically Managed Unit | Concurrency Notes |
|---|---|---|
| **RabbitMQ with Spring AMQP** | One or a few reused TCP connections; `CachingConnectionFactory` caches AMQP **channels** | `RabbitTemplate` is typically shared; a channel should not be used concurrently by multiple threads. Channel cache size is not always a hard maximum. |
| **JMS** | Physical connection, `Session`, producer/consumer depending on provider | `Session` is generally not thread-safe; Spring JMS has `CachingConnectionFactory` to cache sessions according to usage mode. |
| **Kafka Java client** | Producer/consumer manages broker connections internally | `KafkaProducer` supports calls from multiple threads; `KafkaConsumer` is not thread-safe. Do not build a "KafkaProducer/Consumer pool" out of JDBC habit. |
| **Redis (Lettuce/Jedis)** | Lettuce can share a native connection for standard commands; Jedis typically borrows connections from a pool | Blocking commands, transactions, or stateful operations may require a dedicated connection. |
| **HTTP client** | Keep-alive connection pool per host/route | Must consider `max total`, `max per route`, borrow wait time, and request timeout. |

For example, 12 AMQP channels over **one TCP connection** are not equivalent to 12 TCP connections. Metrics to monitor in RabbitMQ include both connection counts and channel counts; with HTTP, you may need to watch connection counts per hostname.

### Resource Flow When a Partition Sends Data to Middleware

~~~mermaid
flowchart LR
    J[Spring Batch job] --> M[Manager or parallel flow]
    M --> W1[Worker 1]
    M --> W2[Worker 2]
    M --> W3[Worker N]
    W1 --> C[Shared client: RabbitTemplate/HTTP]
    W2 --> C
    W3 --> C
    C --> P[Pool/cache: borrow and release]
    P --> B[Broker or API gateway]
    W1 --> D[Database and JobRepository]
    W2 --> D
    W3 --> D
~~~

Each worker can hold resources from multiple systems at the same time: a database connection, an AMQP channel, an HTTP connection, chunk memory, and an execution thread. When one component saturates, workers can block in a chain reaction. Therefore, increasing the thread count without checking the limits of all involved pools can make the job **slower**.

## 3. How Pools Work and When They Cause Bottlenecks

A pool typically has three logical states:

1. **Idle:** resource has been created and is free, available for reuse.
2. **In use/active:** resource is held by a worker or client to perform an operation.
3. **Pending/waiting:** a request needs a resource, but the pool has reached its limit; the caller waits until a resource becomes available or the wait times out.

A successful request flows through this sequence:

~~~text
worker acquires resource -> performs I/O -> returns resource
                           |
                           +-- timeout/network error -> handle error -> close/discard broken resource
~~~

Depending on the client, borrowing and returning may happen inside `RabbitTemplate` or the HTTP client rather than appearing directly in worker code. Conversely, when calling a resource-granting API such as `Session` or `Channel` directly, code must honor the close/return lifecycle specified by the library.

Different timeouts must be configured separately:

| Timeout | Interval Measured | On Expiration |
|---|---|---|
| **Pool acquisition/checkout timeout** | Waiting for a free resource in the pool | Fail fast or signal client-side overload; does not mean the broker rejected the message. |
| **Connect timeout** | Establishing a socket/connection to the server | Diagnoses network, DNS, firewall, or server unavailability. |
| **Read/response timeout** | Waiting for a response after the connection is established | The request may have been sent, and it is unknown whether the server processed it successfully. |
| **Shutdown/drain timeout** | Waiting for in-flight tasks to finish when stopping the job/app | Must coordinate step and application shutdown to avoid abandoning work mid-flight. |

**Do not use extremely long timeouts to mask capacity shortages.** When all workers queue up waiting on the pool, heap usage and held threads rise; the job loses responsiveness when it needs to stop/restart. Prefer finite deadlines, bounded queues, and clear error signals.

## 4. Sizing the Pool from Real Workload

There is no single right number for every system. A practical starting model is:

- `P`: number of workers actually running concurrently (may be smaller than partition count).
- `K`: maximum number of **concurrent** middleware operations inside a single worker.
- `R`: resources reserved for listeners, administrative tasks, health checks, and headroom, measured in the same unit.

For middleware that borrows a resource per operation, an initial peak estimate is:

\[
C_{\text{candidate}} \approx P \times K + R
\]

For example, a manager creates 24 partitions, but the executor runs at most 8 workers. If each worker calls `RabbitTemplate` **sequentially** in a loop, `K = 1`; adding 4 reserve channels, you can test a limit of **12–16 channels** and measure. `chunk(500)` does not mean 500 channels are needed: 500 items in a chunk can still be sent sequentially from one thread.

If a worker launches multiple asynchronous operations concurrently, `K` will be greater than 1; measure the actual *in-flight* operations rather than assuming one channel per worker in all cases.

### Using Little's Law for Cross-Checking

In a relatively steady system, average concurrency is approximately:

\[
L = \lambda \times W
\]

Where `λ` is completed requests per second and `W` is the average duration a request holds a resource (seconds). If throughput is 120 requests/second and average channel hold time is 0.05 seconds, then `L ≈ 6` in-flight requests. This is only an **average** and does not reflect bursts, p95/p99 tails, retries, or broker pauses. Do not choose a pool limit based solely on `L`.

### Limits Must Be Calculated Cluster-Wide

Suppose there are three application instances, each holding up to 16 channels; the entire cluster can use up to **48 channels** for that feature (excluding listeners and other apps). If by default each instance uses one shared AMQP TCP connection, that still does not equate to 48 TCP connections.

Budget according to **the exact resource type the server limits**: TCP connections, channels per connection, sessions/consumers, in-flight requests, throughput, or API quotas. From the server budget, subtract resources needed by other services and operational tasks before allocating shares to batch instances.

## 5. Spring AMQP Example: Channel Caching for Multiple Workers

Suppose a Spring Batch job partitions orders and each worker emits events to RabbitMQ. With Spring Boot 3.x and Spring AMQP, you can configure via `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: batch-publisher
    password: ${RABBIT_PASSWORD}
    cache:
      channel:
        size: 16
        checkout-timeout: 2s
~~~

These properties configure the `CachingConnectionFactory` created by Spring Boot when using the corresponding AMQP starter. Under the default `CacheMode.CHANNEL`:

- The client typically uses a single shared physical connection and manages a cache of AMQP channels.
- `size: 16` specifies the channel cache size. **Without a positive checkout timeout**, this primarily governs how many idle channels are retained; the client can still create additional channels beyond the cache size when needed.
- `checkout-timeout: 2s` makes the cache size act as a **limit on concurrently checked-out channels per connection** in this mode; callers can wait and then receive an error if the timeout expires.
- Channel limit configuration must be reconciled against broker quotas, publisher/consumer settings, cache mode, and application instance count.

> If the application uses multiple connections, dedicated publisher connections, or another cache mode, limits must be calculated for each respective resource group. Do not assume every Spring AMQP application has only one TCP connection.

In Spring Batch 5, an `ItemWriter` can send messages using a Spring-managed `RabbitTemplate`:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.stereotype.Component;

@Component
public class OrderEventWriter implements ItemWriter<Long> {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventWriter(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void write(Chunk<? extends Long> chunk) {
        for (Long orderId : chunk.getItems()) {
            rabbitTemplate.convertAndSend(
                "batch.events",      // declared exchange
                "order.processed",   // routing key
                "orderId=" + orderId
            );
        }
    }
}
~~~

In this example, `OrderEventWriter` can be used by multiple `StepExecution` instances if the component and client are used according to Spring's thread-safety contracts. `RabbitTemplate` manages borrowing/returning channels via the connection factory; **never store a manually obtained `Channel` object in a singleton field and share it across threads**.

For the example to publish successfully, the broker must have the `batch.events` exchange and corresponding binding/queue, along with publish permissions for the application account. Exchange definitions, listeners, and serialization depend on the system; the code above uses a `String` payload to avoid depending on JSON converter configuration.

**Data safety point:** `convertAndSend` only illustrates a pool-using operation. It does not make the Spring Batch transaction and RabbitMQ publishing into a single atomic transaction. If a chunk rolls back after a message has been sent, the worker may send duplicates on retry/restart. For critical business events, use a **transactional outbox**, stable message IDs, idempotent consumers, and appropriate publisher confirms.

### With Remote Chunking or Workers Consuming from a Queue

When RabbitMQ is also used to **receive** work, consumer concurrency and prefetch become part of the middleware budget, not just publish channels. For example:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 20
~~~

This is an illustrative configuration for `SimpleRabbitListenerContainerFactory` when the application uses the corresponding listener mechanism. With 8 active consumers and prefetch 20, up to roughly **160 unacknowledged messages** can be dispatched to that consumer group, depending on queue state and broker delivery behavior. This affects memory, fairness, and recovery time when a worker fails. Prefetch does not equal thread count or connection count.

In remote partitioning/remote chunking, you must also budget for consumers in other worker processes, retry queues, reply channels, and acknowledgment traffic. Do not apply one pool size to both publishing and consuming simply because both use RabbitMQ.

## 6. Different Approaches in JMS, Kafka, Redis, and HTTP

### JMS: Cache Sessions, Do Not Share Sessions Arbitrarily

A JMS `Connection` is typically more expensive than creating and reusing a `Session`. Spring JMS provides `CachingConnectionFactory` to reuse sessions and producers/consumers according to its cache policy. `JmsTemplate` is a convenient API for callers; a raw `Session` is generally unsafe if multiple threads operate on it directly.

Illustrative configuration example when a `vendorJmsConnectionFactory` bean **already exists** from the provider:

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.connection.CachingConnectionFactory;

@Bean
CachingConnectionFactory batchJmsConnectionFactory(
        @Qualifier("vendorJmsConnectionFactory") ConnectionFactory target) {
    CachingConnectionFactory cached = new CachingConnectionFactory(target);
    cached.setSessionCacheSize(8);
    return cached;
}
~~~

`sessionCacheSize` is the number of sessions **cached per acknowledge/transaction mode** in Spring JMS and should not be oversimplified as the maximum number of sessions existing system-wide. Actual behavior also depends on the provider and listener container type. Sharing a fixed session across multiple threads or caching consumers indiscriminately with dynamic selectors/destinations can cause issues; inspect the application's message consumption model.

### Kafka: Tune Producer/Consumer, Do Not Build a Pool by Default

- `KafkaProducer` is designed for multi-threaded use, maintaining internal buffers and network connections. Multiple producer instances do not automatically raise throughput; they can multiply buffers and connection counts.
- `KafkaConsumer` is not thread-safe, so listener concurrency typically creates a separate consumer per processing thread. The number of consumers actively receiving data within the same consumer group is also bounded by the topic's partition count.
- Parameters such as `buffer.memory`, `batch.size`, `linger.ms`, `max.in.flight.requests.per.connection`, and `max.poll.records` serve different purposes; **`max.in.flight.requests.per.connection` is not a connection pool size**.
- Monitor producer buffer exhaustion, request latency, consumer lag, rebalances, offset commit latency, and broker connection count. Increase concurrency when topic/data partitioning, CPU, and network have capacity.

### Redis: Understand Driver Characteristics Before Enabling a Pool

- With **Lettuce**, a native connection can multiplex many standard commands, and Spring Data Redis often leverages connection sharing where appropriate. Enabling a pool for all operations may increase connections without improving speed.
- With **Jedis**, connection pooling is typically an essential part of concurrency management: cap max active, max wait, and return connections properly per lifecycle.
- Blocking commands, transactions, pub/sub, or APIs requiring dedicated connection state must be evaluated separately from standard Redis commands. Monitor saturation, latency, and Redis server configuration.

### HTTP: Pool Per Route/Host and Control Deadlines

For jobs calling REST APIs per chunk or partition, an HTTP client with a keep-alive pool typically saves TCP/TLS connection establishment overhead. However:

| Setting | Meaning |
|---|---|
| Max connections total | Limits total connections managed by the HTTP client. |
| Max connections per route/host | Limits concurrent connections to the same target; a single API may hit this cap before the total cap. |
| Connection-request timeout | Time spent waiting to borrow a connection from the pool. |
| Connect/response timeout | Limits network connection establishment and waiting for an API response. |
| Max idle/lifetime/eviction | Reduces use of dead or stale connections when load balancers/NAT close connections. |

If an API enforces a quota of 100 requests/second, a 100-connection pool does not allow exceeding that quota. You also need a **rate limiter**, jittered backoff, in-flight request limits, and handling for `429 Too Many Requests`/`Retry-After` if the server provides it.

## 7. Pools, Transactions, and Spring Batch Restartability

### One Chunk Can Hold Multiple Resources Simultaneously

Imagine a worker executing:

1. Opening a database transaction to read and write chunk state.
2. Sending several messages or making HTTP calls while the DB transaction remains open.
3. Encountering an exhausted middleware pool and waiting 2 seconds to borrow a channel.
4. While waiting, the DB transaction and connection may still be held, increasing lock waits and pressure on the DB pool.

This is a form of **cross-resource holding**. Increasing the JDBC pool does not always fix it when the root cause is middleware congestion. Remedies include shortening transaction duration, bounding concurrency to match middleware, writing to an outbox inside the transaction and publishing messages afterward, and separating stages where appropriate.

### Retries Can Multiply Load Right When the System Is Overloaded

When a pool runs out of resources, all workers retrying immediately can trigger a **retry storm**: adding requests to the exact resource already bottlenecked. Combine:

- Finite borrow timeouts and bounded queues/executors.
- Retries for transient failures with capped attempts; exponential backoff with jitter if workers are likely to fail together.
- Distinguishing timeouts **before sending** from timeouts **after sending**: in the latter case, it may be unknown whether the broker/API received the work.
- Fixed message IDs/business keys on retry; deduplication or outbox/inbox patterns for operations that must not be delivered twice.
- Circuit breakers, rate limiters, or throttling concurrency when middleware signals sustained overload.

**Spring Batch restart** restores progress based on `JobRepository` and the `ExecutionContext` of steps/partitions. It does not automatically verify whether a message reached the broker or an HTTP request was processed. If strict business guarantees are required, you must design explicit transaction boundaries and reconciliation mechanisms.

### Avoid Creating a Pool Per Partition

Clients, connection factories, or HTTP pools should normally be created as **Spring-managed singletons**. Partition-stateful readers/processors are the components that warrant considering `@StepScope`. If each of 100 partitions creates its own connection factory and a pool of 16 resources, the application risks creating up to 1,600 resources instead of sharing a process-wide budget.

Rules to follow:

- Share **clients/factories** when the library permits and manage their lifecycle through Spring.
- Create **non-thread-safe or session-stateful objects**, such as a JMS `Session` or Kafka `Consumer`, per thread/scope in the manner supported by the framework.
- Do not hold a borrowed connection/channel for the entire job when it is only needed for brief operations.
- When shutting down the application, close clients/pools gracefully after stopping or draining new work.

## 8. Measuring Performance and Identifying Bottlenecks

With identical data and test conditions, run a single-worker baseline, then increase concurrency to 2, 4, 8 and compare. Measure **job completion time and output correctness**, rather than just looking at thread count.

| Scope | Metrics to Collect | Interpretation |
|---|---|---|
| Spring Batch | Job/step duration, active workers, throughput, `readCount`, `writeCount`, skip/retry/rollback | Throughput failing to scale with added workers signals a bottleneck to locate. |
| Middleware pool | Active/idle resources, pending requests, p95/p99 acquisition wait, timeout/exhaustion count | Rising wait while the broker remains healthy may indicate an undersized client pool. |
| RabbitMQ/JMS/Kafka | Connections/channels/sessions, publish latency, confirms/nacks, queue depth, unacked count/consumer lag | Separates broker overload from client resource starvation. |
| HTTP/Redis | Client in-flight, pool per route, response p95/p99, 429/5xx, server latency | If the API is rate-limiting, enlarging the pool usually increases errors. |
| JVM and executor | CPU, heap, GC pauses, active/queued/rejected tasks | Threads waiting on I/O do not mean CPU starvation. |
| Database | HikariCP active/pending, lock waits, slow SQL, connection timeouts | Middleware bottlenecks can prolong DB connection hold times. |
| Business | Expected vs. processed item counts, duplicate message IDs, missing events | A pool working "properly" is not enough to prove batch outputs are correct. |

Sample diagnostic matrix:

| Observation | Likely Cause | Next Experiment |
|---|---|---|
| High pool pending, ample broker capacity, low retries | Client pool may be the bottleneck | Incrementally raise pool limit or shorten resource hold time. |
| Low pool pending, steep rise in broker CPU/queue/latency | Broker or downstream saturated | Lower concurrency, optimize broker/topology, distribute load. |
| High active workers, rising HikariCP pending, long transactions | Holding DB connection while waiting on middleware | Measure transaction duration, test outbox/separating I/O stages. |
| Pool enlarged but throughput flat, timeouts rising | Exceeded server capacity/quota or network errors | Keep a smaller pool, measure p99 and actual limits. |
| Uneven partition completion, idle middleware pool | Skewed partitioning or skewed data source | Balance partitions and per-item cost. |

Some systems do not directly expose "active vs. idle" metrics for the exact resource type. You can use client/driver-provided metrics, broker metrics, `CachingConnectionFactory.getCacheProperties()` (verify for your Spring AMQP version), and custom timers/counters around send operations to pinpoint where time is spent waiting. **Do not conflate "message send duration" with "channel acquisition wait time"** unless instrumentation separates them.

## 9. Common Issues and Remediation

| Symptom | Common Cause | Remediation |
|---|---|---|
| Timeout waiting to borrow channel/session/connection | Pool hit limit, callers hold resources too long | Inspect active/pending, leaks, timeouts, and worker count; increase pool cautiously if broker has capacity. |
| Broker reports connection/channel limit reached | Too many app instances, per-partition pools, leaks, or constant reconnects | Count cluster-wide resources; use singleton factories and cap against server quotas. |
| RabbitMQ channel closed or unstable publishing | Using one raw `Channel` from multiple threads or broker closing channel | Let `RabbitTemplate` manage channels; inspect protocol exceptions and channel lifecycle. |
| Restart produces duplicate messages | Broker received event before DB chunk rolled back; non-idempotent retry | Outbox, fixed message keys, consumer deduplication, and reconciliation. |
| Kafka lag grows despite adding consumers | Too few topic partitions, long processing/poll times, or broker congestion | Check partition count, lag per partition, poll settings, and downstream capacity. |
| HTTP pool has idle connections yet requests wait | Exhausted `per route` limit or rate limiter | Monitor pending per route and API quotas; do not look only at max total. |
| Latency spikes after scaling out multiple nodes | Sudden surge in total connections and in-flight requests | Apply cluster-wide budgets, worker caps, and backpressure. |
| Job shutdown takes very long, many workers stuck | Overly long I/O and shutdown timeouts; requests waiting on pool | Set finite deadlines, stop accepting new work, then drain tasks cleanly. |

### Production Readiness Checklist

- [ ] Exactly identified the pooled/cached unit: TCP connection, AMQP channel, JMS session, HTTP connection, or internal client resource.
- [ ] Reconciled **per-application and cluster-wide** limits against broker/API quotas and other workloads.
- [ ] Worker count, in-flight requests, channels/sessions/consumers, and connection pools are accounted for in a single resource diagram.
- [ ] Bounded acquisition waits, connect/response timeouts, and retry counts are set; no unbounded resource holds.
- [ ] Clients are shared per thread-safety contracts; stateful resources are never used concurrently in violation of those contracts.
- [ ] Tested retry/restart and idempotency mechanisms, especially when publishing succeeds before chunk rollback.
- [ ] Pending/timeout/latency metrics are collected alongside broker, JVM, database, and business outcome metrics.
- [ ] Tested behavior during middleware restarts, throttled throughput, closed active connections, or broker-enforced quotas.

## 10. Practice Exercises

**Exercise 1 — Resource budgeting.** A job creates 40 partitions with an executor of up to 8 workers; each worker sequentially sends one message at a time. There are 3 batch applications running concurrently, needing 4 reserve channels per application. Calculate the candidate channel limit per application and the total channels usable cluster-wide. Explain why the number of TCP connections can be much smaller than the total channel count.

**Exercise 2 — Saturation experiment.** Use RabbitMQ and configure `channel.cache.size = 2`, `channel.cache.checkout-timeout = 500ms` with a workload publishing more than two operations concurrently. Measure checkout timeout counts and job duration. Raise the limit to 4, then 8, and check whether throughput genuinely increases or merely shifts pressure to the broker. Separate channel wait metrics from publish confirmation metrics if your libraries/observability tools support it.

**Exercise 3 — Recovery and duplicates.** Create a scenario where a message is sent and then intentionally fail the chunk before commit. Restart the job and observe duplicate messages. Design an outbox or idempotent consumer and verify the results again.

**Exercise 4 — Pool diagnosis.** When scaling from 4 to 12 workers, job speed does not improve, HTTP pool pending rises, yet CPU remains low. Distinguish three possibilities: `per route` connection exhaustion, API rate limiting, or overly long database locks; specify the measurements needed for each hypothesis.

### Self-Check Questions

1. Why does `channelCacheSize = 16` not always cap open channels at 16?
2. Why can `KafkaConsumer` not be shared among workers the same way `KafkaProducer` is?
3. Does increasing partitions increase TCP connections to RabbitMQ in a 1:1 ratio? Under what conditions would the answer change?
4. Why can retrying a timed-out request create duplicate data even when the connection pool is working normally?
5. When throughput stops increasing, why must you inspect middleware, executor, database, and transaction metrics together?

**Conclusion:** Middleware connection pools are part of the **job-wide resource budget**, not an independent speed-up knob. In Spring Batch, sound configuration starts from understanding each client's exact resource type, bounding concurrency, observing wait times, and ensuring idempotency across retries and restarts. Increase a pool only when measurements prove the pool is limiting throughput and the middleware still has capacity to absorb the load.
