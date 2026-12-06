# Optimizing Consumer Fetch, Poll, and Batch Size

## Increasing Throughput While Controlling Latency and Rebalances

Kafka consumers receive data through Fetch requests. Brokers return records in record batches, the client keeps fetched data in memory, and the `poll()` API delivers records to the application in batches. The application processes records, manages offsets, and calls `poll()` again.

Optimizing a consumer requires distinguishing three layers:

- **Fetch:** the number of bytes the broker returns in one request, subject to per-partition and total-request limits.
- **Poll batch:** the number of records the application receives in one `poll()` call.
- **Processing batch:** the number of records the application actually processes at once and how long processing takes before the next `poll()`.

These three layers are related but do not substitute for one another. Increasing `max.poll.records` does not make the broker fetch more bytes; increasing `fetch.max.bytes` does not guarantee faster application processing; increasing `max.poll.interval.ms` only extends the allowed interval between polls without reducing processing time.

## 1. How Consumers Receive Data

### 1.1 Fetch and Poll Are Two Distinct Steps

The consumer sends Fetch requests to the leader brokers of assigned partitions. One fetch request can cover multiple partitions. The broker returns record batches within byte limits; the consumer stores received batches in an internal buffer.

When the application calls `poll()`, the consumer returns a `ConsumerRecords` batch drawn from data already in its cache. If the cache still holds records, `poll()` can return immediately without waiting for a new fetch. If no data is cached, the consumer waits or performs a fetch via its internal mechanism.

```mermaid
flowchart TD
    A[Consumer assigned partitions] --> B[Fetch request to broker]
    B --> C[Broker returns record batches]
    C --> D[Consumer fetch cache]
    D --> E[Application calls poll]
    E --> F[Return up to max.poll.records]
    F --> G[Application processes batch]
    G --> H[Commit offset per policy]
    H --> E
    D -->|Cache still has records| E
```

Therefore, seeing `poll()` return 100 records does not imply the consumer fetched only 100 records. A fetch response may already have contained many more records; subsequent `poll()` calls drain them gradually from the cache.

### 1.2 Three Layers of Limits

| Layer | Primary Config | Unit |
|---|---|---|
| Total data in a fetch response | `fetch.max.bytes` | Bytes/request |
| Data per partition in a fetch | `max.partition.fetch.bytes` | Bytes/partition |
| Records received per poll | `max.poll.records` | Records/poll |

`fetch.min.bytes` and `fetch.max.wait.ms` control how long the broker waits and how much data it accumulates before returning a fetch response. `max.poll.interval.ms` controls the maximum time between `poll()` calls when the consumer uses group management.

## 2. Key Fetch Configurations

The default values below reflect Kafka 4.2. When using a different version, verify settings against your exact client version.

### 2.1 `fetch.min.bytes`: Minimum Desired Fetch Size

`fetch.min.bytes` is the minimum amount of data the broker attempts to accumulate before returning a Fetch response. The default is 1 byte, allowing the broker to respond as soon as data is available.

Raising this value packs more data into a single response, reducing request count and improving throughput. In return, the broker may wait for new data to arrive, increasing latency when traffic is low or sparse.

Examples:

- Consumer reading a high-throughput topic with continuous records: try `fetch.min.bytes` greater than 1.
- Consumer handling interactive events needing fast delivery: keep the value low.
- Low-traffic topic: setting it too high may cause every fetch to frequently wait up to `fetch.max.wait.ms`.

Do not assume `fetch.min.bytes` guarantees the response always reaches that exact byte count. Per-partition and response limits can still result in fewer bytes being returned.

### 2.2 `fetch.max.wait.ms`: Broker Wait Time

`fetch.max.wait.ms` is the maximum time the broker waits before answering a fetch request when `fetch.min.bytes` has not yet been met. The Kafka 4.2 default is 500 ms.

These two settings must be balanced:

| Config | Increasing It Will |
|---|---|
| `fetch.min.bytes` | Require accumulating more bytes before returning a response |
| `fetch.max.wait.ms` | Give the broker more time to wait for data accumulation |

Raising both can lower fetch request count and enlarge response sizes in high-throughput workloads. For latency-sensitive workloads, longer waits can delay newly arrived events.

Note: in Kafka 4.2, `fetch.max.wait.ms` applies to local log fetches. For remote fetches from tiered storage, maximum wait time also relates to the broker setting `remote.fetch.max.wait.ms`.

### 2.3 `max.partition.fetch.bytes`: Per-Partition Limit

`max.partition.fetch.bytes` limits how many bytes the broker returns for a single partition in a fetch response. The Kafka 4.2 default is 1 MiB.

If a consumer is assigned many partitions, total received data can exceed a single partition's limit. This config is especially important when:

- Record batches are large.
- A consumer reads many partitions.
- One partition has significantly higher throughput than others.
- The application must bound fetched data before processing.

There is an important exception to prevent consumer starvation: if the first record batch in the first non-empty partition of the fetch is larger than `max.partition.fetch.bytes`, the broker still returns that batch. Maximum batch size accepted by the broker is governed by `message.max.bytes` or topic config `max.message.bytes`.

Thus, this is not an absolute hard cap in all cases. Whenever changing record batch sizes at the producer or broker, check consumer fetch limits as well.

### 2.4 `fetch.max.bytes`: Per-Request Response Limit

`fetch.max.bytes` limits how much data a broker should return for a single fetch request across multiple partitions in that request. The Kafka 4.2 default is 50 MiB.

A consumer can issue multiple parallel fetches to different brokers, so do not treat `fetch.max.bytes` as a hard cap on total consumer memory. Furthermore, if the first record batch in the first non-empty partition exceeds this value, the batch is still returned so the consumer can make progress.

When increasing `fetch.max.bytes`, consider:

- Number of assigned partitions.
- Number of brokers fetched concurrently by the consumer.
- Record batch size.
- Heap memory and object size expansion after deserialization.
- Batch processing time and ability to call `poll()` on schedule.

Raising fetch limits without sufficient memory or processing capacity can shift the bottleneck from network to heap, GC, and application processing time.

## 3. `max.poll.records`: Batch Size Returned to the Application

### 3.1 Meaning

`max.poll.records` caps the maximum number of records returned in a single `poll()` call. The Kafka 4.2 default is 500.

This caps the number of records delivered to the application per poll—not a byte limit, and it does not govern underlying fetches. The consumer still fetches and caches records; subsequent polls draw gradually from the cache.

Example:

```properties
max.poll.records=200
```

The application receives at most 200 records in one poll. If the fetch cache holds 700 records, the consumer can serve them across multiple consecutive poll batches.

### 3.2 Why Tune It?

Batch too large:

- One processing iteration can drag on, delaying the next `poll()`.
- Increases live objects simultaneously in memory after deserialization.
- Increases heap and garbage collection pressure.
- If one record fails, managing retries/commits for the whole batch gets harder.

Batch too small:

- Increases processing loop iterations and `poll()` calls.
- Adds application-layer overhead.
- May reduce batching efficiency at databases or downstream services.
- Increases commit count if committing per poll.

Choose batch size based on processing time and memory, not record count alone. 100 tiny records can be lighter than 10 large records.

### 3.3 Estimating Processing Budget

For sequential processing, a rough estimate is:

\[
T_{batch} \approx N \times T_{record}
\]

Where:

- $N$ is the number of records returned per poll.
- $T_{record}$ is the average or p95/p99 processing time per record.
- $T_{batch}$ is the time required to process the batch.

For example, if one record takes 8 ms and a batch has 200 records, sequential processing takes roughly 1.6 seconds, excluding deserialization, commits, and auxiliary steps.

This is only an estimate. Actual time depends on record size, I/O, caches, downstream dependencies, GC, and latency distribution. When sizing batches, use p95/p99 processing time and leave safety margin below `max.poll.interval.ms`.

## 4. `max.poll.interval.ms` and Rebalance Risk

### 4.1 Consumers Must Call Poll on Time

`max.poll.interval.ms` is the maximum interval between two `poll()` calls when using consumer group management. The Kafka 4.2 default is 300,000 ms (5 minutes).

If the application spends too long processing a batch and does not invoke `poll()` before this interval expires, the consumer is considered stalled. The group may rebalance and reassign its partitions to other members.

This differs from `session.timeout.ms`:

- `max.poll.interval.ms` monitors how often the application calls `poll()`.
- `session.timeout.ms` monitors consumer heartbeats/sessions under the Classic group protocol.

With `group.protocol=consumer`, heartbeat intervals and session timeouts are managed via corresponding broker settings; do not mechanically apply Classic protocol heartbeat settings.

### 4.2 Why Can Large Batches Trigger Rebalances?

Suppose:

- `max.poll.interval.ms` = 300,000 ms.
- `max.poll.records` = 1,000.
- Each record takes 400 ms calling an external service.

Sequentially, theoretical processing time could reach 400 seconds, exceeding 5 minutes. The consumer can lose group membership while still processing the batch.

When a rebalance occurs:

- Partitions may be handed to other consumers.
- Uncommitted records can be re-read.
- Downstream systems may receive duplicate side effects if processing is not idempotent.
- Group-wide throughput drops due to pauses/reassignment/rejoining.

### 4.3 How to Handle It

- Lower `max.poll.records` to cap processing duration per batch.
- Optimize record processing and reduce downstream latency.
- Call `pause()` when internal processing queues fill, while continuing to call `poll()` periodically.
- Offload heavy work to a worker pool with a bounded queue; the consumer thread keeps polling and managing offsets.
- Increase `max.poll.interval.ms` only when processing times are legitimate and p99/p99.9 has been measured.

Do not raise `max.poll.interval.ms` arbitrarily to mask a hung consumer. Doing so delays detection of a genuinely dead consumer.

## 5. Tuning by Workload Type

### 5.1 High Throughput, Small Records

Goal: reduce request count and raise records processed per cycle.

- Gradually increase `fetch.min.bytes` so brokers accumulate more data.
- Test `fetch.max.wait.ms` within your latency budget.
- Increase `max.poll.records` if the application processes batches fast.
- Adjust `fetch.max.bytes` and `max.partition.fetch.bytes` if responses are hitting caps.
- Monitor heap, GC, and p99 processing time.

### 5.2 Low Latency, Sparse Events

Goal: fetch records early:

- Keep `fetch.min.bytes` low.
- Do not set `fetch.max.wait.ms` higher than needed.
- Use moderate `max.poll.records` so the application does not hold batches too long.
- Monitor `fetch-latency`, time between polls, and end-to-end event latency.

### 5.3 Large Records or Heavy Payloads

Goal: prevent overly restrictive fetch caps and memory pressure:

- Check `max.partition.fetch.bytes` against the largest record batch.
- Check `fetch.max.bytes` and assigned partition count.
- Cross-check consumer limits against broker `message.max.bytes` and topic `max.message.bytes`.
- Measure object size after deserialization, not just wire bytes.
- Lower `max.poll.records` if heavy payload processing takes longer.

### 5.4 Batch Database Processing

If downstream supports batch inserts/updates:

- Pick `max.poll.records` close to a batch size the database handles steadily.
- Ensure database processing time stays within the poll interval budget.
- Commit offsets after the database transaction succeeds.
- On partial batch failures, determine accurately which records succeeded before committing offsets.

Never commit the highest partition offset if any lower-offset record has not finished processing successfully. A committed offset marks the next position to read, so parallel processing must track completion order per partition.

## 6. Example Balanced-Throughput Configuration

Example for a consumer processing small-to-medium events capable of batch handling:

```properties
group.id=order-projection
client.id=order-projection-1
enable.auto.commit=false

fetch.min.bytes=65536
fetch.max.wait.ms=100
max.partition.fetch.bytes=1048576
fetch.max.bytes=52428800

max.poll.records=200
max.poll.interval.ms=300000
```

This is a starting point for benchmarking, not a default optimal config. For low-traffic topics or low-latency needs, `fetch.min.bytes=65536` can force the broker to wait longer; lower it to 1 or a small value if latency increases. If per-record processing is slow, 200 records may be too many; shrink the batch and re-measure.

### 6.1 Example Poll Loop with Manual Commit

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka-1:9092,kafka-2:9092,kafka-3:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.CLIENT_ID_CONFIG, "order-projection-1");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 200);
props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 300_000);
props.put(ConsumerConfig.FETCH_MIN_BYTES_CONFIG, 64 * 1024);
props.put(ConsumerConfig.FETCH_MAX_WAIT_MS_CONFIG, 100);
props.put(ConsumerConfig.MAX_PARTITION_FETCH_BYTES_CONFIG, 1024 * 1024);
props.put(ConsumerConfig.FETCH_MAX_BYTES_CONFIG, 50 * 1024 * 1024);

try (KafkaConsumer<String, OrderEvent> consumer =
             new KafkaConsumer<>(props, keyDeserializer, valueDeserializer)) {
    consumer.subscribe(List.of("orders"));

    while (running) {
        ConsumerRecords<String, OrderEvent> records =
                consumer.poll(Duration.ofMillis(250));

        for (ConsumerRecord<String, OrderEvent> record : records) {
            processOrderEvent(record);
        }

        // Commit only after every record in this batch completed successfully.
        consumer.commitSync();
    }
}
```

The example assumes sequential processing and commits only after the entire batch succeeds. Production code must handle exceptions, shutdown, rebalance callbacks, and per-partition offset commits on partial failures. Do not commit the whole batch if some records failed while later ones succeeded.

### 6.2 Maintaining Regular Polls with a Worker Pool

When processing records via a worker pool:

1. The consumer thread calls `poll()` and pushes records into a bounded queue.
2. When the queue hits its threshold, call `pause()` on assigned partitions.
3. Continue calling `poll()` to maintain group management.
4. Once the queue drains, call `resume()` to continue fetching.
5. Commit offsets only for contiguously completed records in order within each partition.

`KafkaConsumer` is not thread-safe. Keep all consumer operations such as `poll`, `pause`, `resume`, `commit`, and `close` on one control thread; worker threads only process records and report completion back to the consumer thread.

## 7. Consumer Metrics for Evaluating Tuning

The Kafka Java consumer exposes metrics via JMX and `consumer.metrics()`. Common metrics in Kafka 4.2:

| Metric | Meaning |
|---|---|
| `fetch-size-avg`/`max` | Average/maximum bytes received per fetch request |
| `fetch-latency-avg`/`max` | Time for fetch requests to complete |
| `fetch-rate` | Fetch requests per second |
| `fetch-throttle-time-avg`/`max` | Time broker throttled fetches |
| `records-per-request-avg` | Average records per fetch request |
| `bytes-consumed-rate` | Consumer byte consumption rate |
| `records-consumed-rate` | Consumer record consumption rate |
| `records-lag-max` | Maximum record lag between consumer position and log end per metric |
| `time-between-poll-avg`/`max` | Average/maximum interval between polls |
| `last-poll-seconds-ago` | Seconds since the most recent poll |
| `poll-idle-ratio-avg` | Fraction of time poll is idle vs. application processing records |
| `assigned-partitions` | Number of partitions currently assigned to consumer |
| `commit-latency-avg`/`max` | Offset commit latency |

`records-lag-max` is based on the current consumer position, not the committed offset. When comparing against lag reported by group admin tools, note that the two measurements can differ.

### 7.1 Interpreting Metric Combinations

- Low `fetch-size-avg`, high `fetch-rate`, low `records-per-request-avg`: requests may be too small; inspect `fetch.min.bytes`, `fetch.max.wait.ms`, and per-partition throughput.
- High `fetch-size-avg`, low `records-consumed-rate`, rising lag: consumer fetches faster than it processes; check `max.poll.records`, processing time, GC, and downstream.
- High `fetch-latency` with high `fetch-throttle-time`: check quotas or broker throttling.
- `time-between-poll-max` approaching `max.poll.interval.ms`: shrink batch or processing time, consider worker pool/pause-resume.
- Sustained low `poll-idle-ratio-avg`: application spends most time processing between polls; likely CPU-bound or downstream-bound.
- High `poll-idle-ratio-avg` yet lag still grows: consumer cannot fetch fast enough, is throttled, has few assigned partitions, or lacks consumer capacity.

Do not conclude from a single metric. Always compare with input throughput, per-partition lag, broker Fetch request metrics, CPU, GC, and downstream durations.

## 8. Dashboards and Alerts

Consumer dashboards should include these groups:

**Fetch**

- Fetch size avg/max.
- Fetch latency avg/max.
- Fetch rate and fetch throttle time.
- Bytes consumed rate and records consumed rate.
- Records per request.

**Poll and processing**

- Time between poll avg/max.
- Last poll seconds ago.
- Poll idle ratio.
- Application processing time p50/p95/p99.
- Records processed per poll and failed record count.

**Group and progress**

- Assigned partitions.
- `records-lag-max` and per-partition lag.
- Commit latency avg/max.
- Rebalance rate/count.

Suggested alerts:

- `time-between-poll-max` stays near `max.poll.interval.ms`.
- `last-poll-seconds-ago` spikes abnormally.
- Lag grows continuously while input rate exceeds consume rate.
- Fetch throttling rises over a sustained period.
- Processing p99 exceeds the budget before the next poll.
- Commit latency or rebalance rate spikes suddenly.

Set thresholds based on each workload's baseline and SLA. An idle consumer on an empty topic is not an incident; combine lag and input rate to avoid false alarms.

## 9. Diagnosing Common Issues

| Symptom | Possible Cause | Action to Take |
|---|---|---|
| Many fetch requests with small fetch sizes | Sparse traffic, low `fetch.min.bytes`, or short wait | Try raising min bytes/wait if latency budget permits |
| Consumer latency increases after raising min bytes | Broker waits to accumulate data | Lower `fetch.min.bytes` or `fetch.max.wait.ms` |
| Large record batch fails to read | `max.partition.fetch.bytes` lower than typical batch or incompatible broker/topic limits | Check record batch sizes and broker/topic/client limits |
| Heap/GC spikes after raising fetch limits | More cached data or large deserialized objects | Lower fetch limits; inspect partition count and payloads |
| Poll processing takes too long, group rebalances | Oversized batch or slow downstream | Lower `max.poll.records`, optimize processing, bounded worker pool |
| Lag grows despite high fetch rate | Consumer pulls data but processing/commit lags | Check processing p99, CPU, downstream, GC, and commits |
| Lag grows, low fetch rate | Consumer cannot fetch fast enough or is throttled | Check brokers, network, assigned partitions, and fetch wait |
| Commit latency rises | Overloaded coordinator/network or overly frequent commits | Check coordinator, commit strategy, and rebalances |
| One partition lags far behind others | Hot partition or key skew | Inspect key distribution, partition handling, and partition count |
| Duplicates after rebalance | Uncommitted offsets while side effects ran | Use idempotent processing and commit after side effects |

## 10. Controlled Tuning Workflow

1. Record baseline: input rate, consume rate, lag, fetch size, fetch latency, processing p99, heap, and GC.
2. Define the goal: throughput, latency, memory, or poll/rebalance stability.
3. Verify partition assignments and lag distribution before modifying fetch configs.
4. Tune `fetch.min.bytes`/`fetch.max.wait.ms` to balance request rate against latency.
5. Check `max.partition.fetch.bytes` and `fetch.max.bytes` against record batch size, partition count, and memory.
6. Tune `max.poll.records` based on p95/p99 processing duration and record size.
7. Ensure poll-to-poll duration keeps a safe margin below `max.poll.interval.ms`.
8. Test one change at a time under the same traffic profile.
9. Compare throughput, p99, lag, heap, GC, fetch size, and rebalances.
10. Keep the configuration if it meets SLOs without raising errors or resource pressure.

## 11. Production Checklist

- Clearly distinguish fetch byte limits from poll record limits.
- Understand how `fetch.min.bytes` and `fetch.max.wait.ms` impact latency/throughput.
- Ensure `max.partition.fetch.bytes` suffices for valid record batches.
- Match `fetch.max.bytes` to partition count, parallel broker fetches, and memory.
- Do not treat fetch byte limits as hard caps when the first batch must be returned for progress.
- Align `max.poll.records` with processing p99 and payload sizes.
- Ensure processing batches finish before `max.poll.interval.ms` with safety margin.
- Keep polling when using `pause()` and a worker pool.
- Commit offsets only after corresponding side effects succeed.
- Handle partial batch failures and commit per partition in offset order.
- Monitor fetch size/rate/latency, records per request, lag, and poll intervals.
- Correlate consumer metrics with broker Fetch requests, throttling, CPU, GC, and downstream systems.
- Benchmark with record sizes and traffic close to production.

## Conclusion

Optimizing consumers requires tuning fetch, poll, and processing batches together. `fetch.min.bytes` and `fetch.max.wait.ms` govern how much data the broker accumulates before responding; `max.partition.fetch.bytes` and `fetch.max.bytes` bound bytes per partition and per request; `max.poll.records` caps how many records the application receives per poll. `max.poll.interval.ms` sets the time budget between two polls and directly affects rebalance avoidance.

Start with a baseline and identify the true bottleneck. If requests are too small, tune fetch batching; if the application processes too slowly, shrink poll batches or optimize processing; if heap grows, examine total fetched/cached data and deserialized object sizes. Combine fetch metrics, poll metrics, lag, and processing latency to choose configs suited to your Kafka workload rather than raising every limit at once.

## References

- Apache Kafka 4.2 Consumer Configs: https://kafka.apache.org/42/configuration/consumer-configs/
- Apache Kafka 4.2 Monitoring: https://kafka.apache.org/42/operations/monitoring/
- KafkaConsumer Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html
- ConsumerRecords Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/ConsumerRecords.html
