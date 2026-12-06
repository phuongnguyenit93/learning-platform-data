# `max.poll.interval.ms` and Long-Running Processing

A Kafka consumer must continue calling `poll()` to receive data, maintain consumer group progress, and participate in rebalances. When an application spends too long processing a batch of records and fails to call `poll()` within the configured duration, Kafka can consider the consumer no longer making progress and reassign its partitions to another consumer.

The `max.poll.interval.ms` property sets the maximum time allowed between two consecutive `poll()` calls. This setting is crucial when each record invokes an external service, performs heavy business logic, writes to a database, or when a poll returns many records. Understanding this limit properly helps avoid repeated rebalances, duplicate processing, and incorrect offset commits.

## 1. The Poll Loop and Consumer Progress Cadence

A consumer group distributes partitions across its members. Each consumer must call `poll()` regularly to fetch records and participate in the group management protocol.

A typical synchronous processing loop looks like this:

~~~mermaid
flowchart TD
    A["Call poll()"] --> B["Receive a batch of records"]
    B --> C["Process each record"]
    C --> D["Commit offsets after processing succeeds"]
    D --> E{"Still running?"}
    E -->|Yes| A
    E -->|No| F["Close consumer"]
~~~

With sequential processing, the consumer only makes the next `poll()` call after finishing the current batch. The elapsed time from when `poll()` returns until the next `poll()` call includes:

- Processing time for all records in the batch.
- Time calling databases, HTTP APIs, or other services.
- Application internal retry time.
- Offset commit time.
- Callback execution, logging, serialization, and auxiliary work.
- Any pause or resource wait if the application does not keep polling.

If this total duration exceeds `max.poll.interval.ms`, the consumer has exceeded the progress limit even though the Java process is alive and network connectivity remains intact.

## 2. What Is `max.poll.interval.ms`?

`max.poll.interval.ms` is a consumer-side configuration specifying the maximum allowed delay between calls to `KafkaConsumer.poll()`.

The commonly used default for the Kafka Java consumer is **300,000 ms (5 minutes)**.

~~~properties
max.poll.interval.ms=300000
~~~

If the application does not call `poll()` before this interval expires, the consumer is considered stalled. The consumer group triggers a rebalance so partitions can be reassigned to another member.

Kafka measures **the interval between `poll()` calls**, not the isolated execution time of a business method. However, when an application processes synchronously right after `poll()`, record processing time makes up most of that interval.

Example:

- The consumer calls `poll()` at 10:00:00.
- `poll()` returns 100 records.
- The application sequentially processes the batch in 4 minutes 30 seconds.
- The application commits offsets and makes the next `poll()` call at 10:04:40.

The gap of nearly 280 seconds stays under 300 seconds. If processing stretches past 5 minutes, the consumer exceeds the limit and may be removed from the group.

`max.poll.interval.ms` is not a broker-side record timeout, not the wait timeout passed to `poll(Duration)`, and not an HTTP or database timeout. It is a limit on the consumer's polling cadence.

## 3. What Happens When Processing Takes Too Long?

Suppose group `billing-workers` has two consumers and topic `invoices` has four partitions:

- Consumer A owns partitions 0 and 1.
- Consumer B owns partitions 2 and 3.
- Consumer A receives a batch containing records that call a slow payment service.
- Application A does not call `poll()` for longer than `max.poll.interval.ms`.

The sequence can unfold as follows:

~~~mermaid
sequenceDiagram
    participant A as Consumer A
    participant K as Kafka Group Coordinator
    participant B as Consumer B
    A->>K: Poll / maintain membership
    K-->>A: Batch of records from partitions 0, 1
    Note over A: Prolonged business processing
    Note over A,K: No new poll within max.poll.interval.ms
    A->>K: Consumer considered stalled
    K->>B: Trigger rebalance and reassign partitions
    K-->>B: Assign partition 0 or 1 as well
    Note over A,B: A may have processed part of the batch
    B->>K: Poll with new assignment
~~~

Common consequences include:

1. **Unexpected rebalance:** the coordinator must redistribute partitions.
2. **Another consumer receives the partitions:** another member may begin processing records that the previous consumer had not finished.
3. **Duplicate processing:** if the old consumer already produced side effects without committing offsets, the new consumer may re-read those records.
4. **Commit failure:** the old consumer is no longer a valid member or has lost partition ownership, so its offset commit can fail.
5. **Increased latency:** while rebalancing and recovering assignments, records wait longer.
6. **Repeated rebalances:** if the new consumer also processes too slowly, the group keeps churning assignments.

Thus, one slow consumer can affect other partitions and members in the same group. This is not merely an isolated speed issue inside a single handler function.

## 4. Distinguishing Max Poll Interval from Heartbeat and Session Timeout

Kafka has multiple mechanisms for detecting inactive consumers. They address different types of problems.

| Configuration | Purpose | Condition detected |
|---|---|---|
| `max.poll.interval.ms` | Limits the gap between two poll calls | Consumer is not making progress at the application layer |
| `session.timeout.ms` | Limits how long the coordinator waits for a heartbeat | Consumer or network stopped sending heartbeats |
| `heartbeat.interval.ms` | Interval for sending heartbeats in the classic group protocol | Maintains membership between polls |
| `max.poll.records` | Limits the number of records returned in a single poll | Bounds the batch size the application receives each iteration |

In modern Java consumers, heartbeats can be sent by a background thread while the application thread is busy processing records. Therefore, a consumer can keep heartbeating while failing to call `poll()` quickly enough. `max.poll.interval.ms` catches this lack of application progress.

With the **classic group protocol**, a common configuration is:

~~~properties
session.timeout.ms=45000
heartbeat.interval.ms=3000
max.poll.interval.ms=300000
~~~

`heartbeat.interval.ms` is normally set much smaller than `session.timeout.ms` so the coordinator gets multiple opportunities to detect missed heartbeats.

Kafka also has a new consumer group protocol (`group.protocol=consumer`) in supported versions. Under this protocol, certain heartbeat and session timeout settings are controlled on the broker side instead of using the corresponding classic client properties. Check the documentation for your exact version and active protocol before changing settings.

Do not mistakenly assume that increasing `session.timeout.ms` will solve long batch processing. If the application fails to call `poll()` on time, `max.poll.interval.ms` can still be breached.

### 4.1 Dynamic Membership and Static Membership

With default dynamic membership, a consumer considered stalled can leave the group and trigger a rebalance so partitions are reassigned.

With static membership, the application configures a stable `group.instance.id` for each consumer instance. This mechanism reduces unnecessary rebalances when an instance temporarily restarts. However, static membership does not remove the poll limit.

When a static member exceeds `max.poll.interval.ms`, the consumer stops sending heartbeats; partitions are only reassigned after `session.timeout.ms` expires. Consequently, recovery time can be longer than with a dynamic member. `group.instance.id` must be unique within the group; never reuse the same ID across concurrent processes.

## 5. Relationship Between Max Poll Interval and Max Poll Records

`max.poll.records` caps the maximum number of records a single `poll()` call returns to the application. The common default is 500.

~~~properties
max.poll.records=500
max.poll.interval.ms=300000
~~~

When processing synchronously, the more records in a batch, the longer processing takes before the next poll.

For example, if each record takes an average of 700 ms to process sequentially:

- 20 records take about 14 seconds.
- 100 records take about 70 seconds.
- 500 records take about 350 seconds.

With a batch of 500 records, the example processing time already exceeds 5 minutes, even before accounting for commits, retries, garbage collection, and other tasks.

Remember that `max.poll.records` bounds the records returned per poll; it does not change broker-side fetch limits. The consumer can still fetch and buffer records internally, then hand them out according to the per-poll limit.

### 5.1 Estimating Duration for One Batch

For sequential processing, you can estimate:

\[
T_{batch} \approx N \times T_{record} + T_{overhead}
\]

Where:

- `N`: maximum number of records processed in a batch.
- `T_record`: processing time per record.
- `T_overhead`: commit, callback, retry, and auxiliary work time.

For example, the application processes at most 40 records, p99 processing time per record is 1.5 seconds, and overhead is 10 seconds:

\[
T_{batch} \approx 40 \times 1.5 + 10 = 70\text{ seconds}
\]

This number stays comfortably below the 300-second limit. Still, check durations under high load and edge cases, not just average durations.

A practical rule is to keep batch processing time well below `max.poll.interval.ms` to leave headroom for spikes, retries, GC pauses, and infrastructure latency.

### 5.2 Choosing an Appropriate Batch Size

| Processing characteristic | Tuning direction |
|---|---|
| Lightweight records, fast processing | Can increase `max.poll.records` to improve throughput |
| Records call multiple external services | Reduce `max.poll.records`, set timeouts on each call |
| Highly variable per-record processing time | Use p95/p99 or realistic worst-case time to size batches |
| Single record can take several minutes | Consider asynchronous processing or controlled interval increase |
| Database frequently overloaded | Reduce batch size and limit concurrency to avoid load spikes |

Reducing `max.poll.records` does not make a slow record faster. It only limits how many records can accumulate within a single gap between polls.

## 6. Java Example: Synchronous Processing and Committing After Success

For sequential processing, a basic safe pattern is to disable auto commit, cap the batch size, and commit after the entire batch has been processed successfully.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class InvoiceConsumer {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "billing-workers");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());

        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "40");
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");

        try (KafkaConsumer<String, String> consumer =
                     new KafkaConsumer<>(props)) {
            consumer.subscribe(List.of("invoices"));

            while (true) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                for (ConsumerRecord<String, String> record : records) {
                    processInvoice(record);
                }

                // Only commit when the entire batch has succeeded.
                if (!records.isEmpty()) {
                    consumer.commitSync();
                }
            }
        }
    }

    private static void processInvoice(
            ConsumerRecord<String, String> record) {
        // Call business service and return only after processing succeeds.
        System.out.println("Processing invoice: " + record.key());
    }
}
~~~

In this example:

- `enable.auto.commit=false` gives the application explicit control over when offsets are committed.
- `max.poll.records=40` caps the batch the application receives in one poll.
- `max.poll.interval.ms=300000` allows up to 5 minutes between two polls.
- `commitSync()` is called only after the entire batch finishes.

This is a simple sequential processing pattern. Real-world applications need appropriate retry policies, dead-letter topics (DLTs), logging, timeouts, and idempotency. If `processInvoice()` writes to the database successfully but the consumer crashes before committing, the record may be re-read. Business side effects should therefore be safe to repeat.

Never commit offsets before processing completes just to avoid rebalances. Doing so can cause unprocessed records to be skipped when another consumer resumes from the committed offset.

## 7. How to Handle Records That Truly Take a Long Time

There are three main approaches. Choose based on business characteristics and ordering requirements.

### 7.1 Reduce the Number of Records per Poll

This is the simplest approach when individual records are only moderately slow or processing time is fairly predictable.

~~~properties
max.poll.records=10
max.poll.interval.ms=300000
enable.auto.commit=false
~~~

If each record takes 10 seconds sequentially, a 10-record batch takes about 100 seconds plus overhead. The consumer can call poll again well before the 5-minute limit.

The downside is more poll calls and potentially lower throughput. If a single record can take more than 5 minutes, reducing the batch to 1 still will not solve it.

### 7.2 Increase `max.poll.interval.ms` in a Controlled Manner

If a valid batch genuinely needs more time, you can raise the limit:

~~~properties
max.poll.interval.ms=600000
max.poll.records=20
~~~

600,000 ms equals 10 minutes. Only increase this after measuring real processing times and verifying the consumer needs that window.

Trade-offs to weigh:

- The consumer gets more time to finish its batch.
- If the application truly hangs, the group waits longer before detecting it and reassigning partitions.
- Rebalances and failure recovery may be slower.
- An oversized batch can still exceed the new limit.

Do not raise the interval arbitrarily to hide slow processing. Set timeouts on HTTP/database calls and investigate why processing takes so long.

### 7.3 Use a Worker Pool While Maintaining Polling

When business logic can run asynchronously, you can decouple the record-fetching thread from processing threads:

~~~mermaid
flowchart TD
    P["Consumer poll thread"] --> Q["Bounded work queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker N"]
    W1 --> R["Completion / offset tracker"]
    W2 --> R
    W3 --> R
    R --> P
    P --> C["Safely commit offsets"]
    P --> S["Pause / resume partitions"]
~~~

The poll thread continues calling `poll()` to maintain group membership. Workers process records independently. This allows the consumer to keep making protocol progress even when a business task runs long.

However, offsets and partitions must be managed carefully:

1. Only one thread owns and invokes `KafkaConsumer` APIs; the consumer is not thread-safe.
2. Use a bounded queue so the consumer does not pull unbounded records when workers slow down.
3. When the queue nears capacity, call `pause()` on the relevant partitions while continuing to call `poll()` to keep group membership alive.
4. When workers finish and queue capacity frees up, call `resume()` on the poll thread.
5. Track completed offsets separately per partition.
6. Only commit offsets after contiguously completed records from the start; never commit past a record that is still processing.
7. When partitions are revoked, stop dispatching, wait for in-flight work that can complete within a reasonable window, and commit safe offsets while still holding ownership.
8. When partitions are lost, stop committing as if the consumer still owned them.

`pause()` stops the consumer from returning more data from paused partitions on subsequent polls; it does not replace `poll()` and is not a standalone membership keepalive mechanism.

### 7.4 Preserving Ordering with Asynchronous Processing

If records from the same partition are handed to multiple workers in parallel, later records may finish before earlier ones.

Example:

| Offset | Processing duration | Completion order |
|---:|---:|---:|
| 100 | 8 seconds | 3 |
| 101 | 2 seconds | 1 |
| 102 | 4 seconds | 2 |

If offset 103 is committed as soon as record 102 finishes while record 100 is still in flight, the consumer may skip record 100 after a restart or rebalance. To prevent this:

- Process sequentially per partition if business logic requires ordering.
- Or shard work to workers by key/partition to preserve required ordering.
- Maintain a completion tracker and only commit up to the highest contiguous completed offset.
- Make side effects idempotent to handle redelivery safely.

Parallelizing can increase throughput, but it increases complexity around offset commits, rebalances, and ordering. Do not simply offload `process()` to an executor and keep calling `commitSync()` for the whole batch as in the synchronous example.

## 8. Handling Rebalances and Partition Ownership

When a consumer exceeds `max.poll.interval.ms`, the group may rebalance. The application must be ready for partitions to be revoked even when business code has not finished.

With `ConsumerRebalanceListener`, key callbacks include:

- `onPartitionsRevoked`: partitions are about to be revoked during a rebalance. The application can stop dispatching, wait for work that can finish within a reasonable budget, and commit safe offsets while still holding ownership.
- `onPartitionsAssigned`: new partitions are assigned. The application initializes processing state for the new assignment.
- `onPartitionsLost`: partition ownership is already lost. Do not commit offsets for lost partitions.

In the revoke callback, do not wait indefinitely for all workers. If work cannot complete within the allowed rebalance time, cancel or let tasks finish under a defined policy. The new consumer can re-read uncommitted records.

Distinguish clearly:

- **Rebalance:** changes group membership or partition assignments.
- **Offset commit:** persists the group's processed progress.
- **Business processing:** side effects the application performs for a record.

These three steps are not automatically atomic with one another. If database processing succeeds but offset commit fails, records may be reprocessed. If offsets are committed before processing, records may be missed from application processing.

## 9. Configuring with Spring Kafka

With Spring Boot, batch limits and poll intervals can be configured in `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: billing-workers
      enable-auto-commit: false
      max-poll-records: 40
      properties:
        max.poll.interval.ms: 300000
~~~

Spring Kafka manages the poll loop inside the listener container. When a listener processes synchronously, processing time for records from the current poll still counts toward the interval between two container polls.

With a record listener:

- The container invokes the listener once per record.
- If one record is slow or several consecutive records take a long time, the container may fail to call the next poll on time.
- You can reduce `max.poll.records`, raise the poll interval carefully, or improve listener processing time.

With a batch listener:

- The listener receives a batch of records from a single poll.
- Total batch processing time must stay within the poll interval budget.
- Size batches according to actual whole-batch processing duration.

Batch listener example:

~~~java
@KafkaListener(
    topics = "invoices",
    groupId = "billing-workers",
    containerFactory = "batchKafkaListenerContainerFactory"
)
public void consumeBatch(List<InvoiceEvent> events) {
    for (InvoiceEvent event : events) {
        invoiceService.process(event);
    }
}
~~~

If `invoiceService.process()` can be slow, measure batch processing duration and pick a suitable `max.poll.records`. When using manual acknowledgment, only acknowledge after the corresponding work has succeeded. Ack mode and error handling settings must align with the listener container's offset commit strategy.

Never spawn a background thread inside a listener and return immediately unless you have properly built completion tracking, acknowledgments, partition revocation handling, and ordering. Once the listener returns, the container may continue polling and committing according to its current ack mode while background work is still unfinished.

## 10. Monitoring and Diagnosing Poll Intervals

When a group rebalances abnormally, compare poll intervals against actual processing durations.

Signals to monitor:

| Metric / Signal | What to observe |
|---|---|
| Processing duration | Time to process a single record and an entire batch |
| Poll interval | Actual gap between two poll calls |
| Consumer lag | Distance between read position and log end offset |
| Rebalance rate | Number of group rebalances over a period |
| Commit latency/failure | Commit duration and commit failures |
| Worker queue depth | Number of records queued for asynchronous processing |
| Partition assignment | Partitions frequently revoked/reassigned |
| Error/retry rate | External call failures or retries |

Kafka clients expose consumer metrics for time between polls, time since last poll, commit latency, and lag. Exact metric names depend on the client version and exporter setup.

### 10.1 Investigation Workflow When a Consumer Rebalances Due to Slow Processing

1. Identify the affected group and partitions.
2. Read consumer logs for poll timeout, rebalance, commit failure, and partition revoke messages.
3. Measure the time between two `poll()` calls on each consumer instance.
4. Measure p95/p99 record and batch processing times, including retries and external calls.
5. Check `max.poll.records`, `max.poll.interval.ms`, and the active group protocol.
6. Check whether consumers are blocked waiting on database connections, HTTP responses, thread pools, or queues.
7. Compare offset commit timing against side-effect completion timing.
8. After tuning, monitor rebalance rate, consumer lag, and poll durations to confirm group stability.

If all consumers slow down together, inspect shared dependencies or infrastructure. If only one consumer has trouble, inspect its partitions for skewed data, a poison/anomalous record, or that instance's local worker pool.

## 11. Common Misconceptions

**"If the consumer keeps sending heartbeats, it cannot be rebalanced for slow processing."**  
False. Heartbeats can keep running on a background thread, yet the application must still call `poll()` before `max.poll.interval.ms` expires.

**"Increasing `session.timeout.ms` will fix max poll interval errors."**  
False. These two configurations detect different conditions. `max.poll.interval.ms` tracks application progress; session timeout tracks heartbeats.

**"Lowering `max.poll.records` always increases throughput."**  
False. Smaller batches reduce processing time before the next poll, but increase poll frequency and overhead.

**"A record slower than max poll interval will definitely finish if we add more consumers."**  
False. A single record can still be slow on one consumer. Increasing concurrency only helps when partitions and processing design allow load sharing.

**"We can commit offsets right after poll and process later."**  
Doing so can drop records from application processing if the consumer crashes before side effects complete.

**"Just set max poll interval to a huge value."**  
This delays detecting a hung consumer and postpones partition reassignment. Bound processing durations and design retries/async handling properly.

## 12. Checklist for Designing Slow-Processing Consumers

- [ ] Measure record and batch processing durations under high load, including p95/p99 and retry cases.
- [ ] Choose `max.poll.records` based on the time budget between two polls.
- [ ] Set `max.poll.interval.ms` large enough for legitimate workloads with a safety margin.
- [ ] Distinguish poll interval from heartbeat/session timeout according to the group protocol.
- [ ] Disable auto commit when the application needs offset commits tied to business outcomes.
- [ ] Commit offsets only for successfully processed records.
- [ ] Configure bounded timeouts and retry/backoff for databases, HTTP calls, and dependencies.
- [ ] If using a worker pool, keep `KafkaConsumer` on a single poll thread and use a bounded queue.
- [ ] Use pause/resume to enforce backpressure while continuing to poll.
- [ ] Track contiguous completed offsets per partition during asynchronous processing.
- [ ] Handle partition revocation/loss and do not commit after losing ownership.
- [ ] Ensure side effects are idempotent to tolerate record redelivery.
- [ ] Monitor rebalance rate, poll interval, consumer lag, and commit failures.

`max.poll.interval.ms` protects a consumer group from a member that stops making progress at the application layer. To process long-running records reliably, coordinate batch limits, processing time, heartbeats, offset commits, backpressure, and rebalances. When these limits are designed together, consumers can handle heavy workloads while keeping membership stable and preserving event stream progress.

## References

- [Apache Kafka Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs) — descriptions of `max.poll.interval.ms`, `max.poll.records`, heartbeats, and session timeouts.
- [KafkaConsumer Java API](https://kafka.apache.org/40/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html) — poll loop, pause/resume, commits, and consumer thread safety.
- [Kafka Consumer Design](https://kafka.apache.org/documentation/#design_consumer) — consumer groups, assignment, and data consumption mechanics.
- [Spring for Apache Kafka Reference](https://docs.spring.io/spring-kafka/reference/) — listener containers, acknowledgments, batch listeners, and rebalance handling.

Configuration names and group protocol behavior may vary across Kafka versions. Check the documentation for the exact client and broker versions deployed before changing timeouts in production.
