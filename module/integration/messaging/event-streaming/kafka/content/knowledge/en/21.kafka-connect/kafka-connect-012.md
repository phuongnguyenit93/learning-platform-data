# Offsets, Recovery, and Connector-Dependent Processing Guarantees

Kafka Connect moves data between Kafka and external systems via connectors and tasks. When a worker or task stops, Connect needs to know where to resume reading from the source or consuming from Kafka. That position information is called an **offset**. How offsets are stored, committed, and recovered determines whether data can be re-read, skipped, or processed once within a defined scope.

There is no single offset mechanism that works identically for every connector. Source connectors pull data from external systems and write into Kafka; sink connectors read data from Kafka and write to destination systems. These two directions use two different kinds of offsets, and processing guarantees also depend on how each connector interacts with sources/destinations, transaction support, and system idempotency.

## 1. Connector, task, and positions to remember

Kafka Connect's core components are:

- **Worker** is the process running the Kafka Connect runtime, managing connectors, tasks, data conversion, and communication with Kafka.
- **Connector** is a plugin defining how to connect to a system, split work into tasks, and provide configuration.
- **Task** performs the work of reading from a source (source task) or writing to a destination (sink task).
- **Offset** is the position information used by the connector/runtime to resume after a task stops or moves to another worker.

A connector can create multiple tasks to process in parallel. `tasks.max` caps the maximum number of tasks a connector may use; the actual task count depends on the connector and source/destination splittability. Increasing tasks does not automatically increase parallelism if the source system cannot be partitioned or the destination system cannot handle the load.

```mermaid
flowchart LR
    S[Source system] --> ST[Source task]
    ST --> K[Kafka topic]
    K --> KT[Sink task]
    KT --> D[Destination system]
    ST -. source offset .-> O[Offset storage]
    K -. consumer group offset .-> G[Kafka __consumer_offsets]
```

The diagram emphasizes two independent paths: source tasks write source read positions to Connect's offset storage; sink tasks use consumer group offsets to track their consumption position in Kafka.

## 2. Distinguishing source offsets and sink offsets

This is the single most important distinction when operating Kafka Connect.

| Property | Source connector | Sink connector |
| --- | --- | --- |
| Data direction | External system → Kafka | Kafka → external system |
| Offset represents | Position read in external source | Position processed by consumer in Kafka topic-partition |
| Who defines its meaning? | Connector defines source partition and source offset | Kafka consumer manages offsets per topic-partition and consumer group |
| Storage in distributed mode | Kafka Connect `offset.storage.topic` | Kafka internal topic `__consumer_offsets` via consumer group |
| On recovery | Source task resumes from saved source offset | Sink task resumes from committed consumer offset |
| Common risk | Re-reading data if records were written to Kafka before source offset was saved | Rewriting data to destination if destination write succeeded before Kafka offset committed |

A **source partition** is not a Kafka partition. It is an identifier created by the connector to subdivide the source data space. For example, a CDC connector may use database/server and log partition; a file reader connector may use the file path; a table reader connector may use table name or partition key.

A **source offset** is not a Kafka offset either. It is a position in the source such as an LSN/binlog position, sequence ID, timestamp paired with an incrementing key, or byte offset in a file. The connector must know how to interpret and reuse this value to resume reading at the right point.

A sink offset, by contrast, is a Kafka offset for a topic-partition. For example, `orders-2 @ 105` means the sink consumer group has committed the next position corresponding to offset 105 of partition 2 per Kafka's commit convention.

## 3. How does a source connector store offsets?

A source connector reads data from another system. When creating a `SourceRecord`, the connector provides two maps:

- `sourcePartition`: identifies the portion of the source the record belongs to.
- `sourceOffset`: position of the record within that source portion.

Kafka Connect uses this pair to store progress. Connectors should not arbitrarily use Kafka offsets as source offsets, because the two systems can have completely different numbering and ordering.

Illustrative example of a connector reading database changes:

```java
Map<String, Object> sourcePartition = Map.of(
    "server", "orders-db",
    "table", "orders"
);

Map<String, Object> sourceOffset = Map.of(
    "lsn", "0/16B6C50"
);

SourceRecord record = new SourceRecord(
    sourcePartition,
    sourceOffset,
    "orders.events",
    Schema.STRING_SCHEMA,
    "ORD-1001",
    Schema.STRING_SCHEMA,
    "{\"eventType\":\"OrderPaid\",\"orderId\":\"ORD-1001\"}"
);
```

This is a simplified snippet illustrating the API contract; real CDC connectors must use schemas and types matching the plugin and accurately record the log position the record represents.

The Connect runtime writes records to Kafka and manages source offsets via the worker mechanism. The connector must ensure the source offset describes a recoverable position: when the task restarts with the saved offset, it must continue after previously processed data per the connector's documented semantics.

### Source offsets must be stable

A sound source offset should:

1. Uniquely or clearly identify a position within a source partition.
2. Be serializable and readable across time.
3. Let the connector resume from that position after a restart.
4. Have clear rules when the source purges/rotates logs or alters schemas.
5. Never advance ahead of data the connector has not ensured was successfully written to Kafka.

For instance, a CDC connector may store an LSN/binlog position. If the database purges the log segment the connector needs to resume, the task may fail to continue from the old offset; the connector may require a snapshot/rebootstrap or recovery procedure per plugin docs. For file-reading connectors, if a file is replaced or truncated, old byte offsets may no longer point to the original data.

## 4. Kafka Connect offset storage

### Distributed mode

In distributed mode, multiple workers join a Connect cluster. Workers use internal topics to store state:

| Topic | Role |
| --- | --- |
| `config.storage.topic` | Stores connector and task configurations. |
| `offset.storage.topic` | Stores connector source offsets. |
| `status.storage.topic` | Stores connector and task statuses. |

`offset.storage.topic` is typically configured with log compaction to retain the latest offset value per source partition/connector key. This topic must remain stable and protected like critical operational data: losing source offsets can cause source connectors to re-read from default positions or require manual recovery.

Example distributed worker configuration:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=connect-prod

config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

offset.flush.interval.ms=10000
offset.flush.timeout.ms=5000
```

Workers in the same Connect cluster must share `group.id` and the same set of internal topics. Connector plugins and dependency versions must also be uniform across workers eligible to run tasks. For production clusters, pre-create internal topics with appropriate replication factor, partition count, and cleanup policy per your Kafka Connect version's requirements. All three internal topics require log compaction; the config topic must have exactly one partition, while offset and status topics have multiple partitions. Keep the offset topic's partition count unchanged once Connect begins using it, because changing partition count can break lookups for older offset keys.

Never delete or rename internal topics while the Connect cluster is running. Losing the config topic, offset topic, or status topic can prevent the cluster from recovering connector state as expected.

### Standalone mode

Standalone mode runs connectors in a single worker. Source offsets can be stored in a local file via `offset.storage.file.filename`:

```properties
bootstrap.servers=localhost:9092
plugin.path=/opt/kafka/plugins
offset.storage.file.filename=/var/lib/kafka-connect/offsets.dat
offset.flush.interval.ms=10000
```

If the offset file resides on local disk and the machine is lost, the source connector loses its resume position. Include the file in an appropriate backup/restore strategy and remember that standalone lacks distributed mode's automatic task failover to another worker.

## 5. When are source offsets flushed?

Source tasks create records and the runtime sends them to Kafka. Connect periodically flushes source offsets per `offset.flush.interval.ms`; the wait timeout for each flush is controlled by `offset.flush.timeout.ms`. These settings affect the replay window after a failure. This is the source offset flushing mechanism; sink connectors use consumer group offsets and the sink task commit workflow.

For example, `offset.flush.interval.ms=10000` means the worker attempts to flush source offsets every 10 seconds. If a worker or task stops after records have been written to Kafka but before the corresponding offsets are durably persisted, the connector may re-read part of the already-sent data upon restart.

This is a common reason source connectors have **at-least-once** semantics: data is not skipped by advancing offsets prematurely, though some records may appear more than once.

Do not lower the flush interval mechanically. More frequent flushes shrink the replay window, yet increase metadata writes and load on Kafka. Tune based on duplicate tolerance, source throughput, internal topic load, and recovery time.

## 6. Where do sink connectors store progress?

Sink connectors use a Kafka consumer to read topics. Each task receives records for a set of topic-partitions, transforms them, and writes to the destination system. Consumption progress is managed using consumer group offsets in Kafka, not source offsets in `offset.storage.topic`.

During commits, Connect coordinates flushing sink data and committing consumer offsets. A sink task can report safely processed offsets via `preCommit`; the framework uses this together with the consumer mechanism to manage commits.

A typical processing sequence:

1. Sink task polls records from Kafka.
2. Connector converts records and writes to database, object store, or destination system.
3. Task flushes destination data to ensure writes are accepted per connector semantics.
4. Connect commits corresponding consumer offsets.
5. On task restart, the consumer group resumes from committed offsets.

If the destination write succeeds but the worker stops before Kafka offsets are committed, records may be redelivered. If the sink performs non-idempotent append writes, redelivery creates duplicate rows. If the connector uses upserts by stable key or the destination API supports idempotency keys, reprocessing may leave the final result unchanged.

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Sink task
    participant D as Destination system
    C->>K: poll records
    C->>D: write data
    D-->>C: ack/flush
    C->>K: commit consumer offsets
    Note over C,D: If failure occurs after destination write<br/>but before commit, records may be replayed
```

### Why do sink offsets not guarantee a single write to the destination system?

A Kafka consumer offset only describes reading progress inside Kafka. It does not automatically participate in a database transaction, REST API call, or object storage write. Without a shared transaction protocol between the two systems, you cannot assume a destination write and a Kafka commit happen atomically.

Therefore, sink connectors need an explicit strategy:

- Upsert by primary key or business key.
- Use an idempotency key to detect already-processed operations.
- Use destination-system transactions if supported by the connector.
- Store a processing marker alongside destination data in a local transaction.
- Design downstream consumers to tolerate reprocessing.

## 7. Recovery when a worker or task fails

### A worker stops in distributed mode

Workers in a Connect cluster join the same group. When a worker leaves the group, connectors/tasks are redistributed to surviving workers according to Connect's assignment algorithm.

The process typically involves:

1. A worker fails or loses heartbeats.
2. The Connect group detects the member leaving the cluster.
3. The cluster rebalances and recomputes assignments.
4. Tasks stop on the old worker and start on new workers.
5. Source tasks read saved source offsets; sink tasks read committed consumer group offsets.
6. Tasks resume processing, potentially replaying a slice of data depending on flush/commit timing.

New workers must have compatible plugins, access permissions to source/destination systems, networking, credentials, and matching worker configs. If only one worker had the connector plugin, tasks reassigned elsewhere will fail to start.

### A single task fails

A connector can have multiple tasks. When one task fails, Connect can restart it per worker/connector retry policies and limits. Other tasks can continue running if independent of the failed task.

For source connectors, the task restarts from saved source offsets. For sink connectors, the task restarts and the consumer group resumes from committed offsets. Data buffered in task memory or uncommitted may be reprocessed.

### Rebalances and changing worker counts

Adding or removing workers can trigger rebalances. During handoff, tasks may be paused, stopped, and restarted on different workers. Some connectors need time to close connections, flush buffers, or release leases on external systems. Connector implementations must handle `start()`, `stop()`, and safe state recovery.

Avoid constantly adding/removing workers while the system is unstable. Repeated rebalances cause frequent task restarts and increase replay or pressure on sources/destinations.

## 8. Delivery semantics: at-least-once, at-most-once, and exactly-once

Delivery semantics must be evaluated separately for sources and sinks.

| Semantics | Meaning | Risk |
| --- | --- | --- |
| At-most-once | Each record is delivered at most once; data may be lost on failure. | May skip data not yet durably written. |
| At-least-once | Data is not skipped under the commit protocol, though it may be redelivered. | Duplicates on failure recovery. |
| Exactly-once | A record takes effect once within a defined guarantee boundary. | Requires support from framework, connector, Kafka, and/or destination. |

### Source: at-least-once is the common behavior

In standard configurations, Connect writes source records to Kafka and flushes source offsets separately via the worker mechanism. If a crash happens between those two steps, records can be rewritten when the source task re-reads from the older offset. That is at-least-once.

For source exactly-once, Kafka Connect supports transactions for source connectors in versions implementing KIP-618. Distributed workers in the cluster must enable `exactly.once.source.support=enabled`, and the connector must declare/support exactly-once per that version's requirements. When supported, source records and source offsets can be written inside a Kafka transaction; consumers configured with `isolation.level=read_committed` read only committed data.

Source exactly-once guarantees only the boundary where Kafka Connect writes data and offsets into Kafka. It does not turn reading the source into a distributed transaction with a database or external system. Connectors still require proper source reading semantics and reliable recovery from source offsets.

### Sink: exactly-once depends on the connector and destination system

Kafka Connect cannot guarantee a single write for every destination system on its own. A sink connector can achieve idempotent outcomes using upserts, unique keys, database transactions, or deduplication. Some connectors offer custom transaction/exactly-once features, which must be verified against specific docs and versions.

For example, a sink writing orders with plain `INSERT` can create duplicates on replay. Using `UPSERT` on `order_id` lets replays update the same row for an idempotent final state. However, if the operation also triggers emails or payment API calls, those side effects require separate idempotency.

## 9. Retries, record errors, and Dead Letter Queue

Not every error should immediately halt a task. Distinguish:

- Transient errors: network timeouts, rate limits, database failovers, broker unavailability.
- Data errors: bad schemas, missing required fields, invalid data types.
- Configuration/deployment errors: bad credentials, missing connector plugins, missing topics, or insufficient ACLs.

Retries help transient errors. Infinite retries on permanent data errors keep tasks failing and block subsequent records. Kafka Connect supports error-handling settings for certain errors during record processing. In sink pipelines, eligible record errors can be skipped or routed to a Dead Letter Queue (DLQ). Example:

```properties
errors.retry.timeout=60000
errors.retry.delay.max.ms=10000
errors.tolerance=all
errors.deadletterqueue.topic.name=connect-errors
errors.deadletterqueue.context.headers.enable=true
```

These settings are examples to adjust per worker/connector and version. A DLQ does not automatically capture every external system failure and is primarily used for record errors in sink pipelines. Database write errors may be handled by the connector's own retry policy; source connector errors, task/fatal errors, or failures not tied to a single sink record will still fail the task or follow plugin-specific behavior.

When using `errors.tolerance=all`, eligible record errors may be skipped or sent to the DLQ. This keeps the pipeline moving at the risk of data not reaching the destination. Monitor the DLQ, set alerts, assign ownership, and maintain a replay procedure after fixing data.

## 10. Changing or resetting offsets under control

Resetting offsets can help when replaying data, fixing a source position, or moving a connector to a new starting point. Yet improper resets can cause massive duplicates or skipped data.

Before resetting:

1. Stop the connector in a supported way so tasks do not keep writing offsets during changes.
2. Back up relevant source offsets or consumer group offsets.
3. Determine precisely where to replay from and which data range will be re-read.
4. Check whether the connector supports altering offsets and what the new offset means.
5. Confirm the destination system tolerates replay or has deduplication.
6. Afterward, monitor task state, record rates, lag, and outputs.

For sink connectors, Kafka offsets belong to a consumer group. You can inspect status with the consumer group tool:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group connect-orders-sink
```

This command applies only when you know the exact group ID used by the sink connector. Never use consumer group tools to reset source offsets of a source connector, because source offsets are stored in Connect offset storage in a connector-defined format.

Kafka Connect versions supporting the connector offsets REST API provide operations to read, alter, or delete connector offsets. Endpoints and preconditions depend on version; typically the connector must be stopped before modifying offsets. Check API docs for your exact version and connector docs before proceeding. Never edit records directly inside the internal offset topic via raw bytes or ad-hoc producers.

## 11. Configuration and operational examples

An illustrative distributed worker cluster config:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=connect-prod

config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

offset.flush.interval.ms=10000
offset.flush.timeout.ms=5000

plugin.path=/opt/kafka/plugins
```

Workers must share cluster configuration and compatible plugins. Internal topics need proper replication and compaction. For production, never set internal topic replication factors below cluster fault-tolerance requirements.

Source connector config is plugin-specific, for example:

```json
{
  "name": "orders-source",
  "config": {
    "connector.class": "com.example.connect.OrdersSourceConnector",
    "tasks.max": "4",
    "topic.prefix": "orders",
    "database.hostname": "orders-db",
    "database.port": "5432",
    "database.user": "connect_reader",
    "database.password": "${file:/opt/kafka/secrets.properties:orders.password}"
  }
}
```

This JSON illustrates a hypothetical connector, not a runnable configuration out of the box. Connection properties, credential storage, task creation, and source offsets depend on the real plugin. Never put real passwords in config files or Git; use a secret provider or environment-appropriate secret management.

Sink connector configs are also plugin-specific. Hypothetical database sink example:

```json
{
  "name": "orders-sink",
  "config": {
    "connector.class": "com.example.connect.OrdersSinkConnector",
    "tasks.max": "4",
    "topics": "orders.events",
    "connection.url": "jdbc:postgresql://orders-db:5432/warehouse",
    "insert.mode": "upsert",
    "pk.mode": "record_key",
    "pk.fields": "order_id"
  }
}
```

`insert.mode`, `pk.mode`, and `pk.fields` are common examples in several JDBC sink plugins; other connectors use different names and semantics. Verify the plugin supports upserts and that primary keys align with your actual schema.

## 12. Monitoring offsets and recovery

To tell whether Connect is progressing or stuck, monitor task states, throughput, lag, and errors.

| Monitoring group | Example metrics/info | Meaning |
| --- | --- | --- |
| Connector/task state | `RUNNING`, `PAUSED`, `FAILED`, task assignment | Detect stopped or repeatedly restarting tasks. |
| Source throughput | Records polled and written over time | Whether source reads fine but fails to write, or source itself is slow. |
| Source offset | Source partition/offset and flush timestamp | Determine whether connector progresses and replay exposure. |
| Sink throughput | Records read, sent, and write errors | Distinguish fast Kafka reads from slow destination writes. |
| Sink consumer lag | Per topic-partition lag for sink group | Determine whether backlog is growing or shrinking. |
| Worker health | JVM, CPU, heap, GC, network, threads | Detect overloaded workers. |
| Internal topics | ISR, under-replicated partitions, produce/fetch errors | Ensure Connect can durably store configs and offsets. |
| DLQ | Records routed to DLQ and record age | Spot data errors separated from the main flow. |

Connector status can be viewed via the REST API:

```bash
curl http://connect-worker:8083/connectors/orders-source/status
curl http://connect-worker:8083/connectors/orders-sink/status
```

In distributed mode, REST requests to a worker can be forwarded to whichever worker hosts that connector/task. Status output confirms whether the connector and tasks are `RUNNING` or `FAILED`; it does not replace checking offsets and actual outputs.

When investigating a stalled connector:

1. Identify which connector or task is failing.
2. Read worker logs filtered by connector name and task ID.
3. Inspect source offsets or sink consumer group offsets accordingly.
4. Check throughput at source, Kafka, and destination.
5. Verify network, credentials, ACLs, and quotas.
6. Check internal topics and ISR health.
7. Recover the task, then verify no data was skipped and duplicates stay within tolerable bounds.

## 13. Lab: testing replay after worker restart

Run in a lab environment with a distributed Connect cluster, a test source connector, and a sink connector writing to a queryable destination system.

### Part A: observing source offsets

1. Create a source connector reading a dataset with an incrementing ID or observable source position.
2. Push new data and confirm records appear in the Kafka topic.
3. Inspect connector source offsets via the REST API if supported by your version; otherwise use an appropriate tool/connector API.
4. Record the saved offset position and flush timestamp.
5. Stop the worker running the source task in the lab so Connect redistributes the task.
6. Observe the task restarting and check whether any records were replayed.

### Part B: observing sink consumer offsets

1. Create a sink connector reading a test topic and writing records into a destination table.
2. Record the consumer group offset and row count in the table.
3. Stop the worker after some records are written but before the next commit if safely reproducible.
4. Restart the worker and observe the sink task resuming from the committed offset.
5. Check whether duplicate rows exist; test upsert/deduplication configuration if supported by the connector.
6. Compare outcomes against non-idempotent append writes.

### Part C: recording results

| Scenario | Source connector | Sink connector |
| --- | --- | --- |
| Restart after data written but before offset saved/committed | May replay source records | May rewrite records to destination |
| Restart after offset saved/committed | Resumes from saved source offset | Resumes from Kafka committed offset |
| Source/destination system unreachable | Source task may retry or fail per connector | Sink task may retry or fail per connector |
| Source offset no longer valid | May require snapshot/rebootstrap per plugin | Not directly applicable; check Kafka retention and group offsets |
| Destination supports upsert/deduplication | Not directly applicable to sources | Can prevent replays from creating duplicate results |

Fill in actual numbers and logs from the lab. Never conclude exactly-once merely because final row counts lack duplicates; verify transaction/idempotence mechanisms and the connector's guarantee scope.

## 14. Key takeaways

- Source offsets describe positions in external systems and are defined by connectors; sink offsets are Kafka consumer group offsets per topic-partition.
- Distributed Connect stores source offsets in `offset.storage.topic`; sink consumer offsets reside in Kafka `__consumer_offsets`.
- Source offset flushing can create a replay window if a worker stops after records are written but before offsets are persisted.
- Sinks can rewrite records if the destination accepted data before the consumer offset committed.
- Distributed mode can move tasks to another worker; the new worker needs compatible plugins, configs, permissions, and connectivity.
- At-least-once is the common semantics; source exactly-once requires Connect and connector transaction support, while sink exactly-once depends on the connector and destination system.
- Idempotent upserts, transactions, and deduplication make replays safer to handle.
- Retries and DLQs must be configured by error type; a DLQ does not automatically handle every connector or destination system error.
- Offset resets can cause replays or skipped data; back up, stop the connector, and verify semantics before making changes.

Kafka Connect can recover cleanly only when offsets accurately reflect processed progress and source/destination systems support resuming appropriately. Operators need to know which offset is in use, where it lives, and what happens if a task fails between writing data and committing. Only then can you pick retries, idempotency, transactions, or replays to meet each connector's required guarantees.
