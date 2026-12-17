# Message Marking Timing, Offset Commits, and At-Least-Once Delivery Guarantees

Kafka is commonly placed between the Jaeger Collector and storage to absorb traffic spikes, decouple ingestion rate from trace write speed, and allow independent scaling of ingester processes. However, using Kafka as a buffer only protects data if consumers advance offsets after spans have been durably written.

In Jaeger v2, collectors export spans to a Kafka topic; ingesters use a Kafka receiver to read records and pass spans through a pipeline to a storage backend. When the receiver marks a record as processed, when the broker saves the offset, and when storage confirms the write are three distinct points in time. If they are not ordered properly, Kafka can consider a record finished even though the trace was never saved.

## 1. Collector → Kafka → Ingester → Storage Flow

Jaeger v2 can run collector and ingester in separate processes or workloads:

~~~text
OpenTelemetry SDK
       |
       | OTLP
       v
Jaeger Collector
       |
       | Kafka exporter
       v
Kafka topic: jaeger-spans
       |
       | Kafka receiver / consumer group
       v
Jaeger Ingester
       |
       | jaeger_storage_exporter
       v
Storage backend
       |
       v
Jaeger Query / UI
~~~

The Collector receives spans and writes records to the topic. The Ingester reads records from partitions assigned to its consumer group, decodes the OTLP payload, and writes spans to storage. Kafka retains records in the log according to its retention policy, allowing the ingester to resume from the committed offset after a restart or after partitions are reassigned to another consumer.

Kafka provides a durable buffer between the two tiers, but it does not by itself guarantee data has reached Elasticsearch, OpenSearch, Cassandra, or ClickHouse. That depends on how the consumer marks offsets and how the storage exporter reports write results.

## 2. Offsets Are Per-Partition Read Positions

Each record in Kafka has an offset within its partition. Offsets only have meaning within that partition; offset 120 in partition 0 has no ordering relationship with offset 120 in partition 1.

Consumers maintain two positions that must be distinguished:

- **Consumer position:** the next position the consumer will read. It advances when the consumer receives records from the broker.
- **Committed offset:** the position stored for the consumer group in Kafka. When a consumer restarts or a partition is assigned to another consumer, reading resumes from the committed position.

The committed offset represents **the offset of the next record to read**, not the offset of the last processed record. If the last completed record had offset 41, the typical committed position is 42. Logs can have offset gaps, so do not assume offset numbers are always contiguous.

~~~text
Partition 0:

offset:       40       41       42       43       44
record:      spanA    spanB    spanC    spanD    spanE
                         |
                         +-- last durably written record

committed offset = 42
next record on restart = offset 42
~~~

Kafka stores committed offsets by consumer group and partition. Ingester replicas sharing a group ID split partitions among themselves; each partition is assigned to only one consumer in the group at a time. Changing the group ID gives the new consumer an independent commit position, which may re-read or skip data depending on initial offset.

## 3. Marking Offsets and Committing Offsets Are Two Separate Operations

In the OpenTelemetry Collector's Kafka receiver, record processing typically follows these steps:

1. Fetch records from the partition.
2. Decode payload into telemetry.
3. Invoke the downstream pipeline via Consume.
4. Mark the record as processed if the outcome matches the message marking policy.
5. Consumer commits marked offsets to the broker via the client's autocommit or offset commit mechanism.

**Marking** records internally that a record is eligible to advance the read position. **Commit** persists that position in Kafka so the next startup or assignment knows where to resume. The Kafka receiver uses periodic autocommit; therefore, a marked record may not yet be committed at the exact instant the pipeline returns. This gap generally causes replay on process termination rather than losing uncommitted records.

Thus, "commit after write" should be understood as: mark the offset only after the pipeline returns success from a durable write operation; the commit mechanism then persists the marked position. If the process stops between marking and committing, the record may be re-read. This creates a duplicate case, not loss of a written record.

## 4. At-Most-Once, At-Least-Once, and Exactly-Once

Commit timing determines which delivery model the system leans toward:

| Approach | Order | Consequence on Process Failure |
|---|---|---|
| Commit before storage write | Commit offset → write span | On failure after commit but before write, the record is not re-read and the span is lost |
| Commit after storage write | Write span → mark/commit offset | On failure after write but before commit, the record is re-read and may write duplicates |
| End-to-end exactly-once | Write storage and commit offset in one shared atomic transaction | Not guaranteed solely by Kafka consumer offsets and an external storage |

**At-most-once** prioritizes avoiding duplicate processing, at the cost of potentially losing spans if storage fails after the offset advances. **At-least-once** prioritizes not skipping unwritten records; in exchange, a record can be processed multiple times during errors or crashes.

At-least-once does not mean every span is guaranteed to appear exactly once in every storage backend. It means the system does not mark a record complete before the pipeline reports a successful write, allowing re-reads while uncommitted. If storage supports idempotent writes, re-reading may not create extra copies. Jaeger's Elasticsearch integration uses deterministic document IDs derived from spans so re-writing to the same index overwrites the earlier document; this reduces duplicates during retries but does not turn the whole pipeline into exactly-once.

Do not claim exactly-once simply because Kafka producer idempotence or consumer offset commits are enabled. Producer idempotence handles retries when writing records to Kafka; consumer commits and writing traces to storage are separate transactions. If deduplication in storage is needed, design idempotency keys or deduplication suited to your backend.

## 5. Why Default Settings Can Lose Spans?

The Kafka receiver defaults to:

- **message_marking.after: false**: the receiver marks records before the pipeline finishes.
- **message_marking.on_error: false**: records with processing errors are not marked on non-permanent failures.

When **after** is false, the receiver can mark a record before invoking the pipeline. If the storage exporter or storage backend fails afterward, the offset may already be committed and the record will never be re-read. Setting **on_error: false** does not prevent this bug because the record was marked before the pipeline outcome arrived.

Another failure point comes from the pipeline itself. Even when the receiver waits for results, the pipeline can return success prematurely:

- The **batch processor** hands batches off to a background goroutine and returns success immediately. Subsequent export errors never propagate back to the receiver.
- An exporter queue without **wait_for_result: true** can report success upon enqueueing, before storage finishes writing.
- Elasticsearch/OpenSearch default to **async** write mode, buffering spans client-side and returning success before bulk requests are acknowledged.

Merely changing the receiver to `marking after` is not enough. Storage must report real errors, and every component between the receiver and storage must wait for that result before returning success.

## 6. Configuring the Receiver to Mark Only After Successful Processing

In Jaeger v2, the Kafka receiver can be configured as:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
    group_id: jaeger-ingesters
    traces:
      topics:
        - jaeger-spans
      encoding: otlp_proto
    initial_offset: earliest
    message_marking:
      after: true
      on_error: false
~~~

Meaning:

- **after: true**: mark the record only after the pipeline returns.
- **on_error: false**: failing records are not marked as processed; the consumer holds the position for retry or re-read.
- **initial_offset: earliest**: when the group has no committed offset yet, start from the earliest record still in the topic.
- **group_id**: must stay stable across replicas belonging to the same ingester group.

`initial_offset` only takes effect when the group has no committed offset. It does not reset the consumer to the beginning of the topic on every restart. Once the group has committed offsets, the consumer resumes from that position. For intentional replay, operators must perform an offset reset under a controlled procedure.

In the Kafka receiver, processing errors can pause a partition until a consumer group rebalance occurs. The receiver also offers **error_backoff** to retry failing records in place and rewind to that record when needed. Do not enable marking failed records as successful if your goal is at-least-once, as poison records could be skipped.

## 7. Making Storage Return Real Write Results

The storage exporter must return success only after the backend confirms durable writes.

| Storage | Write Behavior | Requirement |
|---|---|---|
| Cassandra | Writes synchronously and returns errors on write failures | Ensure exporter propagates errors back to receiver |
| ClickHouse | Writes synchronously and returns errors on write failures | Ensure exporter propagates errors back to receiver |
| Elasticsearch | Async by default; can return success before bulk flush | Set **write_mode: sync** |
| OpenSearch | Must use the backend's corresponding synchronous write mode | Verify configuration and running version |

For Elasticsearch, setting **write_mode: sync** causes each batch to be sent as a synchronous bulk request. Storage returns success only after backend acknowledgment; if any span fails to save, the write operation returns an error to the pipeline.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
          bulk_processing:
            max_bytes: 10000000
~~~

The example above illustrates only the backend section. In production, add TLS, authentication, index settings, and actual endpoints. For OpenSearch, use the OpenSearch component and compatible config for your deployed Jaeger version.

For Elasticsearch, verify indexes retain the default **index.translog.durability: request** if relying on bulk responses to consider documents durable. If an index uses async durability, the backend can acknowledge before the translog syncs to disk.

## 8. The Pipeline Must Wait for Storage Results

To propagate storage write errors back to the Kafka receiver:

- Do not use the **batch processor** in the ingester's traces pipeline.
- If the exporter uses a queue, enable **wait_for_result: true**.
- Enable **block_on_overflow: true** so a full queue waits for space rather than immediately returning an enqueue error to the receiver.
- Enable **retry_on_failure** and set **max_elapsed_time: 0** so retries do not expire during temporary storage outages.
- Use batching inside the exporter queue to combine multiple records into a single bulk request.

Example exporter configuration:

~~~yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
~~~

In the full configuration, the ingester's traces pipeline uses **processors: []**:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]
~~~

Do not add a batch processor to this pipeline. Batching happens inside the exporter queue, where each request is acknowledged only after the batch containing it writes successfully. When the queue fills, **block_on_overflow** holds the call waiting rather than failing enqueue before retry logic can intervene.

## 9. Handling Poison Records and Dead-Lettering

A **poison record** is a record permanently rejected by storage, such as a span with an invalid attribute type causing a mapping conflict. Retrying such a record forever will not heal the backend; it can hold the partition offset and block all trailing records.

There are two main policies:

| Policy | Behavior | Trade-off |
|---|---|---|
| **poison_pill_handling: drop** | Drop spans permanently rejected by the backend, log/emit metrics, and let the batch proceed | Partition does not stall, though malformed spans are intentionally lost |
| **Dead-letter pipeline** | Route rejected spans to a separate topic or sink for inspection/remediation | Preserves failing data, but requires operating an extra pipeline and DLQ retention |

If retaining invalid spans is required, use a dead-letter pipeline instead of drop. With Elasticsearch/OpenSearch in sync mode, the Jaeger storage exporter can distinguish transient errors like HTTP 429 or node unavailable from permanent document failures. The pipeline retries transient failures; permanently rejected spans route to the DLQ per configuration.

Choosing **poison_pill_handling: fail** with infinite retries means an unwriteable span can stall the partition indefinitely. This preserves data but requires alerting, mapping-fix procedures, or DLQ handling; never leave a partition blocked without monitoring.

Note: when dropping poison spans, the at-least-once guarantee applies only to processable records and transient errors. Permanently rejected spans are dropped by operational policy. When using a DLQ, the DLQ sink must also acknowledge synchronously; a fire-and-forget queue at the end of a DLQ can recreate data loss.

## 10. Diagram of Correct Processing Order

~~~text
Kafka receiver fetches record
          |
          v
Decode OTLP record
          |
          v
Consume traces pipeline
          |
          v
Exporter queue accepts batch
          |
          +---- Queue full? ---- Yes ----> Wait for space
          |                                    |
          +------------------------------------+
          |
          v
Storage exporter sends sync bulk request
          |
          +---- Transient storage error? ---- Yes
          |                                    |
          |                             Retry indefinitely
          |                                    |
          +<-----------------------------------+
          |
          +---- Permanent storage rejection?
          |             |
          |             +--> Drop with log or write to DLQ
          |
          v
Pipeline returns success
          |
          v
Kafka receiver marks offset
          |
          v
Kafka commits marked position
~~~

If the process stops after storage writes successfully but before Kafka commits the offset, the record will be re-read. This is the intentional duplicate window of at-least-once. If the process stops before storage confirms the write, the offset remains unmarked and the record is re-read to try again.

## 11. Why Can Retries Create Duplicates?

Consider a record at offset 105:

1. Ingester reads record 105.
2. Storage writes the span successfully.
3. Ingester stops before offset 106 is committed.
4. Another consumer takes over the partition and starts at committed offset 105.
5. Record 105 is processed again.

Storage may receive the same span a second time. If the backend performs idempotent writes by span ID, the retry can overwrite the previous copy. If the backend or pipeline does not support idempotency, accept duplicates or implement deduplication at an appropriate layer.

With Jaeger's Elasticsearch integration, each span document has a deterministic ID derived from span content. Re-writing the same span within the same index overwrites the old document. When an index rolls over between two writes, the same span can appear in two different indexes; thus, this mechanism should not be called system-wide exactly-once.

Never fix duplicates by committing offsets earlier than storage confirmation. Doing so converts duplicate risk into span loss risk.

## 12. Partitions, Consumer Groups, and Scalability

Kafka distributes partitions across members of the same consumer group. Each partition is processed by only one consumer in the group at a time; different partitions can be processed in parallel.

This has three consequences:

- Partition count is the maximum useful parallelism limit for a consumer group.
- Scaling ingester replicas increases capacity only up to one active consumer per partition.
- If a failing record holds a partition's offset, trailing records in that partition are blocked; other partitions can still proceed.

For example, with a 6-partition topic and 2 ingester replicas in the same group: each replica typically receives around 3 partitions. Scaling to 6 replicas can assign one partition per replica. Scaling to 10 replicas yields no extra useful processing threads for a 6-partition topic.

In an at-least-once configuration with `wait_for_result`, the receiver processes each partition sequentially and processes partitions concurrently. Consequently, storage write batches are formed from the partitions currently consumed by the ingester; increasing `batch.max_size` alone will not produce larger batches if the topic has too few partitions.

Select partition counts based on throughput, record size, required ordering, and expected consumers. Do not arbitrarily raise partition counts if applications rely on key ordering or require stable group scaling plans.

## 13. Initial Offset, Retention, and Replay

The Kafka receiver can start from:

- **earliest**: read from the earliest record still in the topic if the consumer group has no committed offset yet.
- **latest**: start from newly written records after consumer group initialization, skipping older data already in the topic.

Once a group has a committed offset, `initial_offset` does not override that position. To replay a data range, operators must reset offsets for the exact topic, partition, and group ID.

Topic retention must outlast expected outages plus the time needed for consumers to drain the backlog. If storage goes down for hours, Kafka accumulates records; if retention expires before ingesters recover, old records are deleted even if offsets have not reached them. At that point, at-least-once cannot rescue expired data.

Before resetting offsets:

1. Identify the exact consumer group of the ingester.
2. Stop or coordinate all ingesters in the group to prevent concurrent commits.
3. Record current offsets and the target replay range.
4. Check retention to ensure records still exist.
5. Select target partitions and offsets carefully.
6. Restart ingesters and monitor consumer lag alongside storage write results.

Resetting offsets backward can create duplicates; resetting forward can skip spans. Do not use offset resets to work around storage or mapping errors before understanding why records are blocked.

## 14. Monitoring Lag and Paused Partitions

When at-least-once is enabled, a partition can stall during storage failures. Monitor:

- Consumer group lag by topic and partition at the Kafka broker.
- Records read, records processed successfully, and retry counts.
- Queue occupancy, queue overflows, and wait times in the exporter.
- Bulk write failures, HTTP 429s, mapping errors, and storage authentication errors.
- Ingester logs showing failing topic, partition, and offset.
- Spans dropped or routed to dead-letter.

The Jaeger Kafka receiver exposes an offset lag metric such as **otelcol_kafka_receiver_offset_lag**. When a partition is paused, the receiver may stop reporting that metric for the paused partition; therefore, never interpret a disappearing series as lag dropping to 0. Always cross-check consumer-group lag directly on Kafka and ingester logs.

A partition paused due to errors may not self-heal simply by restarting the ingester, because the consumer resumes from the committed offset and hits the exact failing record again. Fix the storage issue, configure retry/backoff, or handle poison records via DLQ/drop policy. Jaeger logs record topic, partition, and offset so operators can pinpoint the failing record.

## 15. Producer and Kafka Topic Durability

At-least-once on the ingester side only matters if records were stored durably in Kafka before the ingester read them. Producer and broker settings form a separate protection layer:

- Use an appropriate replication factor, typically 3 for production topics.
- Combine producer acknowledgment **acks=all** with an appropriate **min.insync.replicas**, e.g., 2 when replication factor is 3.
- Enable idempotent producer if supported by the exporter/client to limit duplicates from Kafka-write retries.
- Set retention for expected outages and absorbable backlogs.
- Monitor ISR, under-replicated partitions, and broker disks.

With `acks=all`, the leader waits for in-sync replicas to acknowledge. If ISR falls below `min.insync.replicas`, the broker rejects writes rather than acknowledging a record below policy replication. Idempotent producers prevent producer-side retry duplicates; they do not replace commit-after-storage on the ingester side.

Jaeger's Kafka exporter uses the OpenTelemetry Collector Contrib Kafka exporter. Verify producer options supported by your component version; do not copy Java Kafka producer parameter names into Collector configs if the exporter schema uses different names.

## 16. Lab: Simulating Crashes and Storage Failures

Set up a test environment with Jaeger v2 collector, Kafka, Jaeger v2 ingester, and a storage backend. Send traces with recognizable trace IDs, then observe offsets, consumer lag, and data in Jaeger.

Steps:

1. Create topic `jaeger-spans` with at least 3 partitions and lab-appropriate replication/retention.
2. Configure the collector to use the Kafka exporter writing OTLP protobuf to the topic.
3. Configure the ingester with a fixed group ID and initial offset `earliest`.
4. Enable `message_marking.after: true` and `on_error: false`.
5. Remove the batch processor from the traces pipeline; configure the exporter queue with `wait_for_result` and `block_on_overflow`.
6. For Elasticsearch, enable `write_mode: sync` and non-expiring retries; choose drop or DLQ for poison spans.
7. Send 100 traces, wait for storage writes to finish, and confirm consumer lag drops.
8. Pause storage while continuing to send traces. Confirm exporter retries, rising partition lag, and offsets not advancing past unwritten records.
9. Restore storage. Confirm ingester resumes processing and lag returns to normal.
10. Stop the ingester after storage writes a record but before the next offset commit. Restart and observe the record being re-read.
11. Inject a span with a mapping-incompatible attribute in the lab. Test drop and DLQ policies; confirm the partition is not blocked indefinitely.
12. Compare outcomes against a config without `message_marking.after` or using async storage to observe the data-loss window.

Success means explaining how consumer position differs from committed offset, distinguishing mark from commit, demonstrating why committing before storage can lose spans, configuring at-least-once for Jaeger Kafka ingesters, and recognizing post-crash duplicates.

## 17. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Traces lost during brief storage outage | Offset was marked/committed before storage write | Enable `message_marking.after` and wait for pipeline results |
| Offsets advance despite bulk write errors | Elasticsearch/OpenSearch is using async writes | Use `write_mode: sync` |
| Pipeline returns success prematurely | Batch processor present or exporter queue lacks `wait_for_result` | Remove batch processor, enable `wait_for_result` |
| Partition pauses after write errors | Exporter exhausted retries or receiver lacks `error_backoff` | Enable infinite retries on exporter or configure `error_backoff` |
| Queue fills and partition stalls | Queue returns overflow error before retry | Enable `block_on_overflow` |
| Partition stalled on one bad span | Poison pill set to fail with infinite retries | Fix mapping, drop intentionally, or route to DLQ |
| Restarting ingester leaves partition stalled | Failing record still sits at current committed offset | Fix record/storage issue, not just restart |
| Traces appear multiple times after restart | Storage write succeeded before offset commit | Accept at-least-once; use idempotent writes or dedup |
| Lag disappears for paused partition | Receiver stops reporting lag metric when partition is paused | Check consumer-group lag directly on Kafka broker |
| Old records vanish after long outage | Kafka retention deleted records before ingester recovered | Increase retention and monitor backlog/outage budget |

## 18. References

- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): collector, Kafka topics, ingester, message marking, retries, queues, and sizing.
- [Jaeger v2.23 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): conditions for storage and pipeline to propagate write results back to receivers.
- [Jaeger v2.23 – Elasticsearch Write Modes](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): differences between async and sync, idempotent writes, and poison pills.
- [Jaeger v2.23 – Kafka Ingester Sync Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-sync.yaml): reference configuration for at-least-once with Elasticsearch sync writes.
- [Apache Kafka – Consumer Offsets](https://kafka.apache.org/documentation/#consumerconfigs): consumer position, committed position, manual commits, and consumer groups.
- [Apache Kafka 3.8 – Producer Configs](https://kafka.apache.org/38/configuration/producer-configs/): acks, retries, and idempotent producers.
- [Apache Kafka 3.8 – Topic-Level Configs](https://kafka.apache.org/38/configuration/topic-level-configs/): replication factor and `min.insync.replicas`.
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver): message marking, autocommit, error backoff, and partition processing.
