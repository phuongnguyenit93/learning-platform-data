# buffer.memory, max.block.ms, and backpressure on the sender

## Lesson objectives

A Kafka producer can receive records from the application faster or slower than the broker can accept them. To absorb short load spikes, the producer holds records in a memory buffer and groups them into batches before sending. If incoming data continues to arrive faster than the send rate, the buffer gradually fills up. At that point, the producer must apply backpressure on the application by waiting for memory allocation or throwing an error when the wait timeout expires.

After this lesson, you will be able to:

- Explain the role of `buffer.memory` in the record accumulator and buffer pool.
- Distinguish `buffer.memory`, `batch.size`, `linger.ms`, and `max.request.size`.
- Describe when `KafkaProducer.send()` has to block and when it throws `TimeoutException`.
- Distinguish `max.block.ms` from `request.timeout.ms` and `delivery.timeout.ms`.
- Identify producer congestion when input rate exceeds send rate.
- Design limits on pending records, bounded queues, and overload responses.
- Monitor buffer pressure and tune the producer based on metrics rather than guessing memory sizes.

## 1. Why does the producer need a buffer?

An application may generate records per request, whereas the Kafka producer sends data in batches. Sending one network request per record incurs high network, protocol, and broker overhead. The producer therefore buffers records temporarily, groups them by partition, and sends multiple records in a single Produce request.

Simplified flow:

```text
Business threads
      |
      | send(record)
      v
Serialize key/value
      |
      v
Select partition
      |
      v
Record accumulator / buffer pool
      |
      | batch ready
      v
Sender thread
      |
      v
Broker
```

The buffer helps the producer absorb short bursts, group batches, and continue accepting records while the sender thread awaits responses or sends other batches. However, the buffer has finite capacity. If the producer receives data faster than it can send for a long enough period, pending data grows until no more buffer space can be allocated.

Backpressure is how a system responds to this condition by slowing down, bounding, or rejecting input so the data creation rate does not exceed processing capacity for an extended time. With the Kafka producer, waiting for buffer allocation can apply backpressure directly onto the thread calling `send()`. The application should also proactively control the input rate instead of relying solely on wait times inside the producer.

## 2. What memory does `buffer.memory` manage?

### 2.1. Memory dedicated to records waiting to be sent

`buffer.memory` sets the total amount of memory the producer uses to buffer records waiting to be sent to the broker. The producer manages this region through the buffer pool and record accumulator. Records are serialized, assigned to a partition, and stored in batches inside the accumulator.

Configuration example:

```java
props.put("buffer.memory", 64L * 1024 * 1024); // 64 MiB
```

The value above is a syntax example, not a recommendation for every workload. The appropriate size depends on the number of partitions the producer writes to concurrently, record size, batch size, throughput, broker response times, and heap/container limits.

### 2.2. `buffer.memory` is not a limit on the entire heap

Do not interpret `buffer.memory` as the maximum total RAM the producer process is allowed to use. The Kafka producer also needs memory for metadata, requests/responses, compression, serializers, interceptors, thread stacks, Java objects, and other internal structures. Some memory allocations lie outside the buffer region counted by this setting.

Therefore, setting `buffer.memory=64 MiB` does not cap total heap or resident memory of the application at 64 MiB. You must budget memory for the entire process and all libraries running alongside the application.

### 2.3. The buffer pool is shared across partitions

A producer writing to many partitions may need many open batches at the same time. The buffer pool is shared to allocate memory for these batches. As the number of active partitions increases, the number of batches that can exist concurrently also grows; thus, a producer writing to very many partitions consumes buffer memory differently from a producer writing to only a few partitions.

If the buffer pool does not have enough free memory to allocate a batch, the producer may have to wait until the sender sends batches and frees memory, or until `max.block.ms` expires.

## 3. Distinguishing memory and batching settings

The following settings are related but do not replace one another:

| Configuration | Scope | Role |
|---|---|---|
| `buffer.memory` | Producer | Total buffer memory dedicated to records waiting to be sent |
| `batch.size` | Per partition/batch | Target batch size when grouping records |
| `linger.ms` | Producer/batch | Extra wait time for more records so a batch has a chance to fill further |
| `max.request.size` | Produce request | Maximum request size the producer can send; also affects record batch limits |
| `max.block.ms` | Application call | Maximum time `send()`/`partitionsFor()` waits for metadata or buffer space |
| `delivery.timeout.ms` | Per sent record | Total maximum time the producer attempts to complete delivery after `send()` returns |
| `request.timeout.ms` | Single request | Wait time for a network request's response |

### 3.1. `batch.size`

`batch.size` sets the target batch size for a single partition. Records for the same partition can be grouped together to reduce request count and improve compression efficiency.

Example:

```java
props.put("batch.size", 32 * 1024); // 32 KiB
```

If a batch fills before `linger.ms` expires, the producer can send it early. If traffic is low, a batch may be smaller than `batch.size` and still be sent when the wait time expires or another send condition triggers.

Increasing `batch.size` can improve throughput when the workload has enough data, but it requires more buffer memory and can increase wait time for the batch to fill. It does not mean the producer will always allocate an exact full-sized batch for every partition immediately at startup.

### 3.2. `linger.ms`

`linger.ms` gives the producer extra time to accumulate records before sending an unfilled batch. Larger values can increase average batch size and compression efficiency, at the expense of higher wait latency under low traffic.

`linger.ms` is not the buffer wait time when the buffer is full. When memory is exhausted, the buffer allocation mechanism and `max.block.ms` determine how long `send()` waits.

### 3.3. `max.request.size`

`max.request.size` limits the size of a request the producer can send. It relates to maximum record batch size, but it is not a total buffer capacity setting. An oversized record can still be rejected even when `buffer.memory` has plenty of free space.

When tuning message sizes, check limits on the producer, broker, and topic together, such as `max.request.size`, `message.max.bytes`, and `max.message.bytes`. Exact names and behavior may depend on the Kafka version.

## 4. When does `send()` block?

### 4.1. Waiting for metadata

The producer needs metadata to know the partitions and broker leaders. If metadata for a topic is not yet available or needs refreshing, `send()` may block to fetch metadata. This wait falls under `max.block.ms`.

Common causes:

- The topic does not exist yet or has not finished being created.
- Bootstrap brokers are unreachable.
- Incorrect DNS, listener, or `advertised.listeners`.
- Metadata requests time out or the cluster is not ready.

In this situation, increasing `buffer.memory` does not fix the root cause because the producer is missing metadata, not necessarily lacking buffer space.

### 4.2. Waiting for buffer allocation

Once the producer has determined the partition, if the buffer pool does not have memory to allocate a batch, the thread calling `send()` can wait until the sender frees buffers or `max.block.ms` expires.

Example:

```text
Application sends records continuously
          |
          v
Buffer pool has free memory?
      /           \
    Yes            No
    |               |
    v               v
Enqueue record    Wait for buffer to be freed
into accumulator  or max.block.ms to expire
    |               |
    v               v
send() returns    Buffer available?
Future              /    \
                  Yes     No
                   |       |
                   v       v
               Continue   TimeoutException
```

### 4.3. What does `max.block.ms` bound?

`max.block.ms` sets the time limit that operations like `KafkaProducer.send()` and `partitionsFor()` can wait for metadata or buffer allocation. If not completed within the limit, the producer can throw `TimeoutException` directly from the call.

Notes:

- `max.block.ms` is not a timeout for the entire broker processing of the record after `send()` has returned.
- Execution time of application-supplied serializers or partitioners is not treated as an overall timeout for that custom logic.
- If `send()` throws an exception synchronously, that record's callback is not the mechanism to receive the error; the application must use `try/catch` around the call itself.
- Increasing `max.block.ms` only lets the producer wait longer. If input continues to exceed send capacity, the buffer pressure problem remains.

Example:

```java
props.put("max.block.ms", 10_000); // 10 seconds

try {
    producer.send(record, callback);
} catch (org.apache.kafka.common.errors.TimeoutException ex) {
    // Could be waiting too long for metadata or buffer.
    // Classify the error and apply backpressure at the application layer.
    handleSendCouldNotBeEnqueued(record, ex);
}
```

Do not automatically retry the record indefinitely right inside `catch`. If the error is due to a slow broker or a full buffer, immediate retrying increases pressure and prolongs the overload.

## 5. Distinguishing three important timeouts

`max.block.ms`, `request.timeout.ms`, and `delivery.timeout.ms` govern different stages:

| Configuration | When it applies | Meaning |
|---|---|---|
| `max.block.ms` | Before `send()` returns | Bounds waiting for metadata or buffer allocation |
| `request.timeout.ms` | Once a request has been sent | Bounds waiting for that request's response |
| `delivery.timeout.ms` | After `send()` returns | Bounds total time the producer tries to deliver the record, including batching, requests, and retries |

Example timeline:

```text
T0                  T1                    T2                  T3
|-------------------|---------------------|-------------------|
send() is called    send() returns Future Produce request     Final outcome
                    ^                     ^                   ^
                    |                     |                   |
              max.block.ms          request.timeout.ms   delivery.timeout.ms
              wait for metadata/    wait for response    overall deadline
              buffer
```

Conceptual diagram: the producer can send multiple requests and retries within the delivery deadline. `request.timeout.ms` can occur multiple times during a single record delivery; `delivery.timeout.ms` is the overall budget for the producer to report the final outcome.

If `send()` returns successfully but the broker fails to respond in time, the Future/callback will complete according to retry and delivery timeout outcomes. If `send()` cannot enqueue the record into the accumulator due to metadata or buffer issues, the error can appear synchronously via `max.block.ms`.

## 6. How does backpressure build up?

### 6.1. Input rate vs. output rate

Let:

- `R_in`: rate at which the application creates and passes records to the producer.
- `R_out`: rate at which the producer successfully sends records and frees buffers.
- `B`: amount of available buffer remaining.

If for a sustained period `R_in > R_out`, pending data increases. Once the buffer pool fills, the producer starts waiting for buffer allocation. If the condition persists, `send()` may hit `max.block.ms` and throw an error.

Example:

```text
Application record generation rate: 80 MB/s
Producer send rate:                 50 MB/s
Accumulation delta:                 30 MB/s

Initial free buffer:                300 MB
Approximate time to fill:           300 / 30 = 10 seconds
```

This is an illustrative calculation assuming steady rates and ignoring batching, compression, overhead, and broker speed variations. It shows that increasing buffer size can extend burst absorption time, but does not fix a sustained imbalance.

### 6.2. A full buffer is a symptom, not the sole root cause

The producer buffer can fill up due to:

- The broker processing produce requests slowly.
- Network congestion or packet loss between producer and broker.
- Brokers rebalancing, unavailable, or partition leaders changing.
- Incoming traffic spiking suddenly.
- `linger.ms` or batching keeping records in the accumulator longer.
- The producer sending to too many partitions and creating many simultaneous batches.
- Slow callbacks or application result-handling threads preventing upstream work from clearing.

Only increase `buffer.memory` when you need to absorb short bursts and the process has enough memory. If the broker can only handle 50 MB/s while the application continuously generates 80 MB/s, any finite buffer will eventually fill up.

### 6.3. Backpressure must propagate back to the event source

If the producer only blocks one thread while the application keeps accepting requests and placing them into an unbounded queue, pressure merely shifts from Kafka's buffer to the application heap. The result can be `OutOfMemoryError` or uncontrolled latency growth.

A system with proper backpressure bounds queues across layers:

```text
Incoming requests
       |
       v
Bounded application queue
       |
       v
Producer in-flight limit
       |
       v
Kafka producer buffer
       |
       v
Broker capacity
```

When a lower layer cannot keep up, the upper layer must take explicit action: slow down intake, block with a timeout, return an overload error, or persist to durable storage for later processing. Do not use unbounded queues to hide insufficient processing capacity.

## 7. Designing limits on pending work

### 7.1. Bounding in-flight records with a semaphore

A straightforward approach is to bound the number of records awaiting completion. When a record succeeds or fails, the callback releases a permit. If no permit is available within the allowed wait time, the application applies backpressure right at the business layer.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

private final Semaphore inFlight = new Semaphore(500);

public void publish(ProducerRecord<String, String> record) throws InterruptedException {
    if (!inFlight.tryAcquire(1, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Publisher is overloaded");
    }

    AtomicBoolean released = new AtomicBoolean(false);
    Runnable releasePermit = () -> {
        if (released.compareAndSet(false, true)) {
            inFlight.release();
        }
    };

    try {
        producer.send(record, (metadata, exception) -> {
            try {
                if (exception != null) {
                    handleFailure(record, exception);
                } else {
                    handleSuccess(metadata);
                }
            } finally {
                releasePermit.run();
            }
        });
    } catch (RuntimeException ex) {
        releasePermit.run();
        throw ex;
    }
}
```

This example limits pending records to at most 500 and waits at most one second to acquire a permit. `AtomicBoolean` ensures the permit is released only once across error-handling branches. In a real application, `handleFailure` and `handleSuccess` must be fast; if processing takes long, offload them to an executor with a bounded queue.

This limit is an application-level control. It does not replace `buffer.memory`, because records differ in size. 500 small records can occupy far less memory than 500 large records. For workloads with wide variance in record size, you may need a byte-based limit or a combination of semaphore and bounded queue.

### 7.2. Using a bounded queue

If business threads should not call the producer directly, events can be placed into an `ArrayBlockingQueue` and sent by one or more workers. The queue must have a fixed capacity and a policy when full.

```java
BlockingQueue<OrderEvent> queue = new ArrayBlockingQueue<>(1_000);

public boolean submit(OrderEvent event) {
    return queue.offer(event); // false if the queue is full
}
```

When `offer()` returns `false`, the application must decide to return an error to the caller, retry with limits, save the event to an outbox, or apply another business policy. Do not ignore the return value and assume the event was accepted.

If using `put()` instead of `offer()`, the calling thread blocks until space becomes available. This is also backpressure, but requires timeouts or lifecycle controls to avoid stalling upstream thread pools.

### 7.3. Bounding by bytes

Record-count limits work well when payload sizes are fairly uniform. If one record can be hundreds of times larger than another, estimate serialized size and manage a byte budget.

A byte-based limiter can:

1. Estimate or measure serialized key/value size.
2. Maintain a maximum byte budget for pending records.
3. Reject or wait when budget is exhausted.
4. Return the budget when the callback completes.

Pre-serialization size can differ from post-serialization or post-compression size. Thus, an application byte limit is an approximate control; you still need to monitor Kafka producer buffer metrics.

## 8. Tuning the producer when buffer pressure rises

There is no single set of values right for every application. Tune based on measured signals:

| Observation | Investigation/tuning direction |
|---|---|
| `buffer-available-bytes` stays near 0 | Check producer throughput, broker/network, and pending records; consider increasing buffer if only short bursts |
| `waiting-threads` increases | `send()` is waiting for buffers; check input rate and batch drain rate |
| `record-queue-time-avg/max` increases | Records sit long in the accumulator; check `linger.ms`, batching, broker responses, and partition load |
| Small average batch size | Check per-partition record count, `linger.ms`, flush frequency, and input rate |
| Produce request latency increases | Investigate broker, network, request queue, and disk; merely increasing buffer only delays filling up |
| Retry/error rate increases | Check broker availability, timeouts, leader changes, and network |
| Heap/container memory near limit | Do not increase `buffer.memory` before budgeting total process memory |

### 8.1. When to increase `buffer.memory`?

Increasing `buffer.memory` can be appropriate when:

- Traffic increases in short bursts and then returns to levels the broker can handle.
- The sender drains buffers steadily, but the current buffer is too small to absorb the burst.
- The process has sufficient heap/RAM and the number of producers/partitions has been accounted for.
- Metrics show waiting on buffers rather than waiting on metadata or prolonged broker/network failures.

Do not increase the buffer when:

- Input rate continuously exceeds broker capacity.
- The producer is stalled due to unavailable brokers or network partitions.
- The application has an unbounded queue in front of the producer.
- Heap/container is already near its limit.
- Multiple producer instances increasing buffers together would push total memory over budget.

### 8.2. When to adjust `batch.size` and `linger.ms`?

If batches are small due to low per-partition traffic, increasing `linger.ms` can give the producer more time to group records. If the workload has many records per partition, increasing `batch.size` can improve batching and compression.

If batches are already large but the broker cannot process them fast enough, increasing batch size or linger may just keep records in the buffer longer. Measure throughput, latency, batch size, and queue time before making changes.

### 8.3. When to increase `max.block.ms`?

Increasing `max.block.ms` only makes sense when the application accepts waiting longer for metadata or buffers to free and that wait is temporary. If a low response SLA is required, waiting longer can tie up request threads and build queues in upper layers.

When `max.block.ms` expires frequently, investigate why the producer cannot obtain metadata or buffers. Do not use a huge value to mask a broker that cannot keep up.

## 9. Monitoring producer buffers and backpressure

### 9.1. Useful metrics

The Kafka producer exposes metrics via `producer.metrics()` and JMX. Exact metric names can vary by client version and exporter; commonly useful metrics include:

| Metric | Operational meaning |
|---|---|
| `buffer-available-bytes` | Available buffer bytes remaining |
| `buffer-total-bytes` | Total capacity of the buffer pool |
| `waiting-threads` | Number of threads waiting for buffer allocation |
| `bufferpool-wait-time-total` | Total time spent waiting on the buffer pool |
| `record-queue-time-avg` / `record-queue-time-max` | Time records spend in the queue/accumulator before sending |
| `batch-size-avg` / `batch-size-max` | Size of batches sent |
| `records-per-request-avg` | Average number of records per request |
| `request-latency-avg` / `request-latency-max` | Request latency to the broker |
| `record-retry-rate` / `record-error-rate` | Record retry and error rates |

Not every metric appears under the exact same name in every version. Check `producer.metrics()` or the actual MBean list before configuring dashboards and alerts.

### 9.2. Correlate with application and broker metrics

Producer metrics only show part of the picture. Correlate:

- Application event intake rate and `send()` call rate.
- Number of in-flight records and application queue length.
- Producer buffer availability and buffer wait time.
- Produce request latency, retries, and errors.
- Broker request queue, CPU, disk latency, and network throughput.
- Consumer lag if slow consumers are backing up downstream pipelines.

If buffer availability drops while broker request latency rises, the broker/network may be slowing buffer release. If buffer availability drops briefly during a burst and recovers quickly, the buffer may simply be absorbing normal bursts.

### 9.3. Trend-based alerting

Do not alert only when available buffer hits 0. Combine:

- Sustained low buffer availability over a time window.
- `waiting-threads` greater than 0 or rising rapidly.
- Increasing buffer pool wait time.
- Record queue time and produce latency exceeding SLA thresholds.
- Application starting to reject events due to queue/in-flight limits.

Early alerts allow throttling input rates or scaling broker capacity before the producer continuously throws timeouts.

## 10. Configuration and diagnostics example

### 10.1. Illustrative configuration

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("key.serializer", "org.apache.kafka.common.serialization.StringSerializer");
props.put("value.serializer", "org.apache.kafka.common.serialization.StringSerializer");

props.put("buffer.memory", 64L * 1024 * 1024); // 64 MiB
props.put("batch.size", 32 * 1024);             // 32 KiB
props.put("linger.ms", 5);
props.put("max.block.ms", 5_000);
props.put("request.timeout.ms", 30_000);
props.put("delivery.timeout.ms", 120_000);

KafkaProducer<String, String> producer = new KafkaProducer<>(props);
```

These values only illustrate relationships between settings. In modern Kafka clients, `delivery.timeout.ms` must satisfy constraints involving `request.timeout.ms` and `linger.ms`; check validation rules and documentation for your version. Do not copy this exact set of values into production without load testing.

### 10.2. Distinguishing three scenarios

**Scenario A: missing metadata**

- `send()` blocks before returning a Future.
- Logs may report metadata request timeouts or unreachable brokers.
- Increasing `buffer.memory` does not solve the issue.
- Check bootstrap servers, DNS, listeners, topics, and permissions.

**Scenario B: buffer pool exhausted**

- `buffer-available-bytes` is near 0.
- `waiting-threads` or buffer pool wait time increases.
- `send()` may throw `TimeoutException` when `max.block.ms` expires.
- Check input rate, batch drain, broker latency, partition count, and application backpressure.

**Scenario C: record sent, broker responds slowly**

- `send()` has already returned a Future.
- Request latency increases or the producer retries.
- Final outcome is reported via Future/callback upon completion or delivery timeout expiration.
- Check broker, network, `request.timeout.ms`, and `delivery.timeout.ms`.

All three scenarios can occur together when a cluster is overloaded, so identify the primary bottleneck before changing configurations.

## 11. Backpressure design checklist

Before deploying a producer, verify:

- `buffer.memory` fits within overall process and container memory budgets.
- `batch.size` and `linger.ms` match throughput, latency, and partition count.
- `max.block.ms` fits the metadata/buffer wait time the application can tolerate.
- `request.timeout.ms` and `delivery.timeout.ms` are designed around SLA and retry capacity.
- The application catches synchronous errors from `send()` and asynchronous errors via callback/Future.
- Application queues and in-flight record counts are bounded.
- When queues fill, the application has a clear policy: bounded wait, return error, throttle, or persist durably.
- Callbacks are short and do not stall the sender thread.
- Metrics for buffer availability, waiting threads, queue time, and request latency are monitored.
- Alerts detect buffer pressure before `max.block.ms` repeatedly expires.
- Buffer increases are used only to absorb bounded bursts, not to hide sustained throughput deficits.

## 12. Self-check questions

1. Which part of the Kafka producer uses `buffer.memory`?
2. Why is `buffer.memory` not the total heap limit of the process?
3. How does `batch.size` differ from `buffer.memory` in scope?
4. How does `linger.ms` help increase batch size, and what is the trade-off?
5. What situations cause `send()` to wait before returning?
6. What waiting does `max.block.ms` bound, and what does it not bound?
7. How does `max.block.ms` differ from `request.timeout.ms` and `delivery.timeout.ms`?
8. Why does increasing `buffer.memory` not fix a situation where `R_in` stays higher than `R_out` continuously?
9. How can a semaphore or bounded queue be used to limit pending records?
10. Which metrics help distinguish buffer exhaustion from slow broker/network responses?
11. Why does an unbounded queue in front of the producer merely relocate where overload occurs?
12. When `send()` throws `TimeoutException` synchronously, does the callback receive that error? What must the application do?

## Conclusion

`buffer.memory` provides a finite buffer for records waiting to be sent; `batch.size` and `linger.ms` determine how batches are grouped; `max.block.ms` bounds how long `send()` waits for metadata or buffer space. If the application generates records faster than the producer can send them over an extended period, the buffer fills up and backpressure must propagate upstream to the event source. Combining in-flight limits, bounded queues, explicit timeout handling, and producer/broker metrics keeps latency and memory usage within operable bounds.
