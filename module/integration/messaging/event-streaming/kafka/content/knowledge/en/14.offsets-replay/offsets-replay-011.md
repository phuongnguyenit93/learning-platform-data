# Distinguishing Record-Count Consumer Lag from Business Latency

Consumer lag and business latency both help assess how well an application keeps up with an event stream, yet they measure two different things. **Offset-based consumer lag** indicates how many offsets a consumer's read position or committed position is behind the end of the log. **Business latency** measures how long an event takes from the time it occurred until the application finishes processing or produces a business outcome.

A consumer can have high lag while catching up after a traffic spike, yet still process fresh events within acceptable time limits. Conversely, lag can be near zero while business workflows remain slow due to asynchronous processing, waiting on external services, or committing offsets before work completes. Therefore, never substitute one metric for the other.

## 1. What Does Offset-Based Consumer Lag Measure?

Kafka assigns monotonically increasing offsets to records within each partition. An offset is a log position in that partition, not a topic-wide sequence number. When a consumer processes a partition, it tracks a current read position and the group can persist a committed offset to remember where to resume on the next run.

A committed offset in Kafka represents the **next offset to read**, not the last offset processed. For example, if a consumer processed record offset `41` and committed `42`, the next read resumes at offset `42`.

A common representation of lag is:

\[
\text{offset lag} = \text{end offset} - \text{committed offset}
\]

Suppose a partition's end offset is `1.000` and the group committed `920`. The offset distance is `80`. You can interpret this as the consumer being 80 offset positions behind the visible end. However, you should not automatically assume exactly 80 actual records are waiting to be processed.

While a consumer is running, distinguish two measurements:

- **Committed lag:** end offset minus the consumer group's committed offset. This metric reflects progress durably saved for the group.
- **Position lag:** end offset minus the consumer's current `position()`. `position()` is the next position the consumer will return on `poll()`; it can be ahead of the committed offset if the application has read records without committing yet.

Committed lag shows progress recoverable after a restart. Position lag is useful for diagnosing a running consumer. If an application processes asynchronously, neither metric accurately captures how much work currently sits in internal queues or is mid-flight.

## 2. Why Offset Distance Does Not Always Equal Pending Record Count

Offsets increase with log positions written to the partition, but a Kafka log can contain offset gaps that consumers do not receive as ordinary records. Common causes include:

- **Log compaction:** Kafka removes older versions of keys during compaction. Offsets are not renumbered after records are removed.
- **Aborted transactions:** records belonging to aborted transactions are not returned to `read_committed` consumers as committed records, even though their offset positions exist in the log.
- **Control records and internal structures:** the log can contain transaction or control records that applications do not see as normal events.
- **Retention and deletion:** older data can be deleted by time or size; offsets remain a log position space and do not reset to 0.

Thus, `end offset - committed offset` is a position distance. On non-compacted topics without such gaps, it closely approximates remaining records. On compacted or transactional topics, it can differ significantly. Tools showing a `LAG` column usually compute it from offsets; check the exact definition for your tool and version.

Additionally, total group lag can hide a stalled partition. For instance, three partitions have lags `0`, `0`, and `900`; the total is `900`, yet the bottleneck is concentrated in the third partition. Monitoring only averages or sums can mask a starved partition or a hot key.

## 3. Which End Offset Is Used to Compute Lag?

"End of log" must also be defined clearly. For a Kafka partition, common markers are:

- **Log End Offset (LEO):** the end of the log on a replica, i.e., the next offset after the current log on that replica.
- **High Watermark (HW):** the boundary of data replicated/marked committed by partition replication. `read_uncommitted` consumers read only up to the readable boundary corresponding to HW.
- **Last Stable Offset (LSO):** the stable read boundary for `read_committed` consumers; it does not advance past the earliest open transaction that could affect data stability.

For `read_committed` consumers, the end offset returned by `endOffsets()` is the LSO. For `read_uncommitted`, end offset reflects the standard readable boundary based on HW. Admin tools and metrics exporters may query different end-offset sources such as LEO or HW. Consequently, lag reported by two dashboards can differ even when observing the same group.

When comparing lag, explicitly note:

1. Whether the starting offset is committed offset or current position.
2. Whether end offset comes from LEO, HW, or LSO.
3. Whether the consumer uses `read_committed` or `read_uncommitted`.
4. Whether the tool aggregates lag per partition, group sum, or max partition.

Do not compare two lag figures directly if their sources use different definitions.

## 4. What Does Business Latency Measure?

Business latency measures the elapsed time from when an event occurred in the business domain until the system completes the required action. For example, for an `OrderPlaced` event, the start time might be when the customer placed the order; the end time might be when payment is confirmed and order status is updated.

Break this down into time intervals to pinpoint bottlenecks:

| Time Metric | Calculation | Meaning |
|---|---|---|
| Event age at consume | Processing start time minus event occurrence time | How old the event is when it reaches the application |
| Kafka residence time | Consumer receive time minus broker append time | How long the record sat in Kafka, if timestamps reflect append time |
| Processing duration | Processing completion time minus processing start time | Time spent executing application processing logic |
| Downstream wait | Business step completion minus processing start time, minus local processing if measured separately | Wait time on databases, APIs, or dependent systems |
| End-to-end business latency | Business completion time minus event occurrence time | Actual time users or business workflows wait for the outcome |

For example, a customer places an order at `10:00:00`, the broker appends the record at `10:00:01`, the consumer receives it at `10:00:03`, local processing finishes at `10:00:04`, yet external payment settles only at `10:00:12`. Consumer local processing took 1 second, Kafka residence took about 2 seconds, while business latency is 12 seconds. Looking only at offset lag or processing duration would miss the payment wait time.

## 5. Timestamps Must Have Explicit Meaning

Kafka records carry timestamps, but that timestamp is not automatically the business occurrence time. Distinguish:

- `CreateTime`: timestamp set on the record by the producer. It may represent producer creation time or be explicitly set by the application to event occurrence time.
- `LogAppendTime`: broker assigns the timestamp when appending the record if the topic/broker is configured for this mode.
- `eventOccurredAt`: when the event occurred in the business domain, typically stored explicitly in the payload or contract metadata.
- `processingStartedAt` and `processingCompletedAt`: when the application starts and completes processing.

If using Kafka timestamps to compute event age, verify `TimestampType` and the topic/broker's `message.timestamp.type` setting. With `CreateTime`, producer clocks can drift relative to consumers. With `LogAppendTime`, the timestamp reflects when the broker recorded it and cannot replace the pre-publish occurrence time.

To measure business latency, include an explicit timestamp field such as `occurredAt` in the event contract. Use UTC and a consistent format (e.g., ISO-8601 or epoch milliseconds). Synchronize clocks across hosts via NTP or equivalent. Clock skew can yield negative differences or bogus latency numbers.

For durations measured within a single process, use `System.nanoTime()` because it is a monotonic clock unaffected by wall-clock adjustments. Use `Instant.now()` or synchronized wall clocks when comparing timestamps across distributed systems.

## 6. Scenarios Where Lag and Business Latency Diverge

| Scenario | Offset Lag | Business Latency | Interpretation |
|---|---|---|---|
| Traffic burst, consumer catching up | High and possibly rising quickly | May stay low if recent events complete on time | Watch lag drain rate and latency by event cohort |
| Low-traffic partition with one old event | May be very low | May be high | Measure actual age of pending events, not just offset counts |
| Consumer commits before finishing work | Low or 0 | May be high or events incomplete | Lag based on committed offsets misses in-flight work |
| Consumer reads fast while downstream is slow | May be low if offsets advance/commit | High | Measure downstream wait and business completion timestamps |
| Compacted topic or aborted transactions | Offset distance may exceed readable records | May be low | Offset gaps do not equate to real pending events |
| One partition stalled, others idle | Total lag gets averaged down | One business slice experiences high delay | Track lag and latency per partition/key/event type |
| Replay from an old offset | Lag spikes suddenly | Event age can be very high even as replay runs as planned | Tag replay runs and separate replay SLOs from real-time SLOs |

Two common patterns to watch for:

**High lag but latency within SLO:** a topic receives a burst of 100,000 events over a few seconds. The consumer processes faster than the post-burst arrival rate and lag is draining. If critical events still complete within business bounds, alerting strictly on absolute lag generates noise. Observe drain rate and p95/p99 event age.

**Low lag yet slow business completion:** a consumer polls records, submits tasks to an executor, and commits offsets immediately. The executor backs up or the payment API slows down. Group lag stays near zero because Kafka recorded offset progress, yet unfinished work piles up inside the application queue. Measure in-flight task counts, executor wait time, downstream latency, and business completion.

## 7. Measuring Consumer Group Lag with Kafka Tools

The `kafka-consumer-groups.sh --describe` command prints committed offsets, log end offsets, and lag per partition:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --command-config admin.properties \
  --group order-service \
  --describe
```

Typical output columns:

| Column | Meaning |
|---|---|
| `TOPIC` | Topic consumed by the group |
| `PARTITION` | Corresponding partition |
| `CURRENT-OFFSET` | Group's committed offset, i.e., next position to read |
| `LOG-END-OFFSET` | End offset used by the tool as the comparison baseline |
| `LAG` | Offset distance between end offset and committed offset |
| `CONSUMER-ID`, `HOST`, `CLIENT-ID` | Information about the consumer assigned to the partition, if any |

Run the command repeatedly to observe trends. One snapshot shows state at a single instant; a series of snapshots shows whether lag is growing, shrinking, or stable. If the group has no committed offset or a partition has no consumer assignment, output may show special values or omit lag; check group state before drawing conclusions.

### Metrics on Kafka Consumer Clients

Kafka consumer clients also expose metrics via JMX. Common metrics include:

| Metric | Meaning and Usage |
|---|---|
| `records-lag-max` | Maximum lag across partitions the consumer is tracking |
| `records-lag-avg` | Average lag across partitions the consumer is tracking |
| `records-consumed-rate` | Rate of records received by the consumer |
| `records-consumed-total` | Total records received since metric initialization |
| `fetch-rate` and `fetch-latency-avg/max` | Rate and response time of fetch requests |
| `commit-latency-avg/max` | Time taken to commit offsets |
| `rebalance-latency-avg/max` | Time to complete rebalances, if available in client version |
| `heartbeat-rate` and `heartbeat-response-time-max` | Heartbeat frequency and response time from the group coordinator |

Client lag metrics are typically offset-based and scoped to partitions observed by that consumer; they do not measure business duration. Metric names, JMX groups, and exporter normalizations can vary by version. Check what metrics your running client actually emits and verify against your version's definitions.

When an application needs both committed lag and position lag, it can use the Java Consumer API. The snippet below only illustrates measuring partitions currently assigned to this consumer:

```java
import java.util.Map;
import java.util.Set;

import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

void reportLag(Consumer<String, OrderEvent> consumer) {
    Set<TopicPartition> assigned = consumer.assignment();
    if (assigned.isEmpty()) {
        return;
    }

    Map<TopicPartition, OffsetAndMetadata> committed =
        consumer.committed(assigned);
    Map<TopicPartition, Long> ends = consumer.endOffsets(assigned);
    Map<TopicPartition, Long> beginnings =
        consumer.beginningOffsets(assigned);

    for (TopicPartition partition : assigned) {
        OffsetAndMetadata saved = committed.get(partition);
        if (saved == null) {
            // Group has no committed offset yet; reset policy applies.
            continue;
        }

        long committedNextOffset = saved.offset();
        long endOffset = ends.get(partition);
        long beginningOffset = beginnings.get(partition);

        if (committedNextOffset < beginningOffset
                || committedNextOffset > endOffset) {
            // Committed offset falls outside the current log range.
            continue;
        }

        long committedLag = endOffset - committedNextOffset;
        long currentPosition = consumer.position(partition);
        long positionLag = Math.max(0L, endOffset - currentPosition);

        System.out.printf(
            "%s committedLag=%d positionLag=%d%n",
            partition, committedLag, positionLag
        );
    }
}
```

This snippet must run on the thread owning `KafkaConsumer`; `KafkaConsumer` is not safe for concurrent access from multiple threads. To observe the entire group from an external monitoring service, use the Admin API to fetch group offsets and end offsets rather than creating a consumer that competes for assignments with the real group.

Note: `endOffsets()` depends on the consumer's `isolation.level`. With `read_committed`, the end boundary is LSO; with `read_uncommitted`, it is HW. Comparing this output with an exporter using LEO or HW can produce valid differences.

## 8. Measuring Event Age and Business Latency in Java

A practical approach is storing the event occurrence time in the payload and measuring at processing milestones:

```java
import java.time.Duration;
import java.time.Instant;

void handle(OrderEvent event) {
    Instant processingStartedAt = Instant.now();

    Duration eventAgeAtStart = Duration.between(
        event.occurredAt(), processingStartedAt
    );

    long startNanos = System.nanoTime();
    paymentService.authorize(event);
    orderService.markPaid(event.orderId());
    long processingNanos = System.nanoTime() - startNanos;

    Instant processingCompletedAt = Instant.now();
    Duration businessLatency = Duration.between(
        event.occurredAt(), processingCompletedAt
    );

    metrics.recordEventAge(eventAgeAtStart);
    metrics.recordProcessingDuration(Duration.ofNanos(processingNanos));
    metrics.recordBusinessLatency(businessLatency);
}
```

`event.occurredAt()` is the business timestamp defined in the event contract, not a timestamp generated by the consumer upon receiving the record. `eventAgeAtStart` measures event age when processing begins; `processingDuration` measures in-process execution time; `businessLatency` measures up to the completion of the two illustrated operations. If business logic awaits callbacks or asynchronous steps, record completion only after the final step actually succeeds.

In practice, avoid logging every timestamp. Export histograms for event age, processing duration, and end-to-end latency, tagged with low-cardinality labels such as topic, event type, consumer group, and outcome. Never use order ID, correlation ID, or user ID as metric labels, as that creates excessive cardinality. Include IDs in traces or controlled logs to investigate individual cases.

## 9. Evaluating Backlog and Processing Capacity

Lag is a gauge; the rate of lag growth or drain is often more informative than an isolated number. Let:

- `λ` be the record arrival rate (records/second) per partition or group.
- `μ` be the consumer processing rate (records/second).
- `B` be the estimated backlog in offset distance.

When `μ` exceeds `λ`, the consumer can drain the backlog. Assuming steady rates and constant conditions, approximate drain time can be estimated as:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

For example, backlog is 60,000 offsets, processing rate is 5,000 records/second, and arrival rate is 2,000 records/second. Approximate drain time is `60,000 / (5,000 - 2,000) = 20` seconds. This is only a rough estimate: offset distance can differ from actual record count, processing speed varies by payload, partition, and downstream, and the consumer may be constrained by assigned partition count.

If `μ` stays less than or equal to `λ` over a sustained period, waiting will not clear the backlog. Identify the bottleneck: too few consumer instances, too few partitions for parallelism, hot keys, sequential processing, suboptimal batch/poll sizes, slow downstream systems, retry loops, or constant rebalances.

Do not blindly add consumer instances. In traditional consumer groups, a partition is assigned to at most one consumer in the group at a time. Once the group has as many or more consumers than partitions, adding instances will not increase throughput.

## 10. Replay and How to Interpret Lag

When resetting offsets or replaying historical data, offset lag can spike sharply because the group moved back to an earlier position. This is not necessarily an incident. Separate real-time flows from replay flows:

- Record the time and reason for the offset reset, affected partitions, old offsets, and new offsets.
- Monitor replay throughput, remaining backlog, and estimated time to completion.
- Measure event age of replayed records; event age will naturally be large because records were created hours or days earlier.
- Separate real-time processing SLOs from replay progress when the two flows have different targets.
- Ensure replay operations do not push real-time consumers or downstream systems past capacity.

If replay reuses the same group, the group's committed offsets reflect the replay position and lag dashboards reflect that movement. If using a separate group, dashboards must filter by exact group ID so replay lag is not confused with real-time lag. For workflows mutating business state, enforce idempotency or deduplication since replay can re-deliver previously processed events.

## 11. Building Meaningful Alerts

Do not alert uniformly on `LAG > 1000` across all topics. One thousand offsets may represent a few seconds on a high-throughput topic, yet hours on a low-traffic topic; on compacted topics, offset distance does not even match actual record counts.

A balanced alert set includes:

| Category | Metrics to Monitor | Operational Question |
|---|---|---|
| Group progress | Committed lag per partition, total lag, max lag | Which partition is the group falling behind on? |
| Backlog trend | Lag growth/drain rate, arrival rate, processing rate | Is the consumer catching up? |
| Data freshness | Oldest pending record age, event age at consume | How long have events been waiting? |
| Business outcome | End-to-end latency p95/p99, on-time completion ratio | Are users receiving results within SLA? |
| Consumer health | Poll interval, rebalances, commit failures, retries, in-flight work | Why is progress slow or misreported? |
| Downstream | Database/API latency, timeouts, queue depth, errors | Is the consumer waiting on dependent systems? |

Example alert policies:

- Alert when p99 business latency breaches SLO across consecutive windows.
- Alert when pending record event age exceeds the maximum allowed threshold, even if offset lag is small.
- Alert when lag increases continuously and processing rate stays below arrival rate for a sustained period.
- Alert when committed lag is low yet in-flight work, executor queue depth, or downstream wait spikes abnormally.
- Alert on max partition lag to catch a hot partition or an unassigned partition.

Tune thresholds to each topic's SLO, baseline, and workload characteristics. Real-time transactional topics, audit topics, and replay topics normally have different latency requirements.

## 12. Investigation Playbook When Lag or Latency Spikes

1. Identify the affected group, topic, and partitions; inspect lag per partition rather than totals alone.
2. Collect committed offsets, current positions, and end offsets; verify whether the end offset source is LEO, HW, or LSO.
3. Measure record arrival rate and processing rate. If lag is growing, check whether `μ` is below `λ`.
4. Check event age of newly processed records and business completion timestamps. Compare event age against processing duration to separate queue wait from execution time.
5. Inspect consumer assignments, partition count, rebalances, poll loop health, commit failures, retries, and async queues.
6. Check downstream latency, timeouts, connection pools, database locks, and resource limits.
7. Review `isolation.level`, compaction, transactions, and retention to explain unusual offset gaps.
8. If a replay is running, verify the offset reset and group ID; evaluate replay progress against separate SLOs rather than real-time SLOs.

When remediating, change one factor at a time and observe both lag and business latency. Polling faster can lower position lag without completing business operations any sooner if the bottleneck sits in the database. Scaling consumers also fails to help when partition count is saturated or downstream is already overloaded.

## 13. Principles for Choosing Metrics

Use offset lag to track committed read positions or current consumer positions relative to the log end. Use event age to measure how stale records are when processing starts. Use processing duration to measure code efficiency and end-to-end business latency to verify the outcomes the business depends on.

A healthy Kafka system does not necessarily maintain zero lag at all times. What matters is that backlogs stay within drain capacity, events complete within SLOs, individual partitions do not stall indefinitely, and offsets are committed only in accordance with the completion semantics the application guarantees. Measuring and cross-referencing these metrics separately lets operations distinguish normal traffic bursts from genuine business latency.
