# Source Connectors and Sink Connectors

Kafka Connect is a runtime for integrating data between Kafka and external systems. A **source connector** reads data from a source system and writes records into Kafka; a **sink connector** reads records from Kafka and writes them to a destination system. The two connector types form the two directions of a data pipeline, yet they differ in how they manage offsets, errors, scalability, and delivery semantics.

Kafka Connect standardizes integration deployment through workers, connectors, tasks, converters, Single Message Transforms (SMTs), and a REST API. It does not automatically turn every database or API into an exactly-once system; actual guarantees depend on the connector plugin, source/destination systems, and deployment configuration.

## 1. Distinguishing source connectors and sink connectors

| Component | Source connector | Sink connector |
|---|---|---|
| Data direction | External system → Kafka | Kafka → External system |
| Input | Database, file, object storage, API, CDC log, or other system | Kafka topic |
| Output | Kafka topic | Database, data lake, search index, object storage, or other system |
| Task execution | Polls/reads source data and creates `SourceRecord` | Receives `SinkRecord` and writes batches to destination |
| Primary offset | Source offset stored by Connect to resume reading the source | Kafka consumer offset of the sink connector |
| Key concerns | Snapshots, incremental polling, CDC, source offsets, and duplicates on restart | Consumer lag, batch writes, upserts, retries, DLQ, and duplicates when writing to destination |

Examples:

- A source connector reads the `orders` table in PostgreSQL and emits records to the `db.shop.orders` topic.
- A sink connector reads the `orders` topic and writes data to a PostgreSQL reporting database or OpenSearch.
- A pipeline can use a source connector to capture CDC, process it with Kafka Streams, and then use a sink connector to write projections to a query-serving system.

~~~mermaid
flowchart LR
    DB[("Database / Source system")] --> SC["Source connector"]
    SC --> ST["Source tasks"]
    ST --> K[("Kafka topics")]
    K --> KC["Sink connector"]
    KC --> KT["Sink tasks"]
    KT --> DW[("Database / Data lake / Search")]
~~~

Do not confuse a source connector with a custom application-written Kafka producer: the connector uses the Kafka Connect Source API, and the runtime manages tasks, serialization, source offsets, and lifecycle. Similarly, a sink connector is not an ordinary Java consumer; the runtime manages the consumer group, delivers records to `SinkTask`, and coordinates offset commits.

## 2. Kafka Connect runtime architecture

The Kafka Connect runtime consists of:

- **Worker:** the process running Kafka Connect. Workers can run in standalone or distributed mode.
- **Connector:** the plugin defining how to connect to a system and creating tasks.
- **Task:** the unit of parallel execution. `SourceTask` reads part of the source; `SinkTask` writes part of the destination data.
- **Converter:** translates keys/values between Connect's internal format and byte representations in Kafka.
- **SMT:** performs simple per-record transformations before writing or after reading, such as renaming fields or filtering records.
- **REST API:** creates, configures, pauses/resumes, restarts, deletes connectors, and inspects status.
- **Internal topics:** stores connector configs, source offsets, and task status in distributed mode.

~~~mermaid
flowchart TD
    REST["Connect REST API"] --> W["Distributed Connect workers"]
    W --> C["Connector plugin"]
    C --> T1["Task 0"]
    C --> T2["Task 1"]
    T1 --> CONV["Converter / SMT"]
    T2 --> CONV
    CONV --> K[("Kafka data topics")]
    W <--> CFG[("connect-configs")]
    W <--> OFF[("connect-offsets")]
    W <--> STA[("connect-status")]
~~~

In distributed mode, workers sharing a `group.id` form a Connect cluster. Workers coordinate to distribute connector tasks; when a worker leaves the cluster, tasks can be reassigned to another worker. REST requests can be sent to any worker in the cluster, so endpoints must be reachable according to how the cluster's REST layer is deployed.

Standalone mode fits experimentation or small pipelines: connectors and offsets are typically managed via configuration files/local offset storage. Distributed mode fits production because it provides worker coordination, stores state in Kafka internal topics, and supports task rebalancing.

### Internal topics in distributed mode

Three important internal topics:

| Topic | Purpose | Configuration requirements |
|---|---|---|
| `config.storage.topic` | Stores connector and task configs | Must have one partition; uses compaction |
| `offset.storage.topic` | Stores source offsets | Uses compaction; partition count sized to cluster scale |
| `status.storage.topic` | Stores connector/task statuses | Uses compaction |

Condensed worker configuration example:

~~~properties
bootstrap.servers=broker-1:9092,broker-2:9092,broker-3:9092
group.id=connect-prod

config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
plugin.path=/opt/kafka-connect/plugins
~~~

Replication factor values must fit the broker count and cluster policy. For production, use a sufficiently high replication factor, dedicated ACLs for Connect, and protected internal topics. Never delete or recreate internal topics to reset a connector without understanding the consequences: losing source offsets can cause source connectors to re-read data, while losing config/status topics can prevent the cluster from recovering the expected state.

## 3. How does a source connector work?

A source connector implements `SourceConnector` and creates one or more `SourceTask` instances. The task reads data from the source system and returns `SourceRecord` instances containing:

- Source partition: identifies the portion of source data the task is reading, e.g., a database/table or file partition.
- Source offset: the position from which to resume reading, e.g., an incrementing ID, timestamp, binlog/LSN, or file position.
- Target topic and intended partition/key/value.
- Key/value schemas and payloads.

The Connect runtime uses the source partition and source offset as the progress key in offset storage. When a task restarts or moves to another worker, the connector can resume reading from the stored offset if the plugin supports the proper semantics.

~~~mermaid
sequenceDiagram
    participant S as Source system
    participant T as SourceTask
    participant W as Connect worker
    participant K as Kafka
    participant O as Connect offset storage

    T->>S: Poll/read changes
    S-->>T: Rows / change records
    T->>W: SourceRecord + source offset
    W->>K: Serialize and produce
    K-->>W: Produce acknowledgement
    W->>O: Persist source progress
~~~

This is a conceptual flow; the exact ordering and offset persistence mechanism depend on the source connector, worker version, and the connector's exactly-once source capability. When evaluating a plugin, read the documentation for the exact version to understand when offsets are committed and how it behaves on a crash between producing and persisting offsets.

### Polling source and CDC source

Two common approaches to reading changes:

**Polling** queries the source periodically. For example, JDBC Source Connector can use an incrementing column, a timestamp column, or a combination of both to find new/updated rows.

- `incrementing`: relies on an auto-incrementing ID column; suitable for append-only data by ID.
- `timestamp`: relies on an update timestamp column; requires handling duplicate timestamps, precision, and late-updated records.
- `timestamp+incrementing`: uses timestamp together with an incrementing column as a tie-breaker, generally better when multiple rows share the same timestamp.

Polling depends on the quality of the tracking columns. It may miss deletes if the source emits no delete marker; queries can skip changes if timestamps are written inaccurately or lack sufficient precision. Queries, indexes, and polling schedules must be designed appropriately.

**Change Data Capture (CDC)** reads the database transaction log or change log, such as PostgreSQL WAL or MySQL binlog. CDC typically captures inserts/updates/deletes at the data-change level and can preserve ordering per partition/log position. CDC connectors require replication privileges, slot/binlog retention, and proper snapshot/recovery configurations.

JDBC polling is not equivalent to CDC. If the business requires deletes, transaction boundaries, or a complete change history, choose a database-compatible CDC connector rather than assuming timestamp polling provides the same guarantees.

### JDBC Source Connector example

The example below uses Confluent JDBC Source Connector to poll the `orders` table. The JDBC connector is a separate plugin; do not assume every Apache Kafka distribution comes with this plugin pre-installed.

~~~json
{
  "name": "orders-jdbc-source",
  "config": {
    "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
    "tasks.max": "1",
    "connection.url": "jdbc:postgresql://db:5432/shop",
    "connection.user": "connect_reader",
    "connection.password": "<secret-from-secret-provider>",
    "mode": "timestamp+incrementing",
    "timestamp.column.name": "updated_at",
    "incrementing.column.name": "id",
    "table.whitelist": "orders",
    "topic.prefix": "db.shop.",
    "poll.interval.ms": "5000"
  }
}
~~~

The example uses the `table.whitelist` property of Confluent JDBC Source Connector; some other plugins (especially CDC connectors) use names like `table.include.list`. Do not swap property names between plugins. The example assumes the `orders` table has an incrementing `id` and `updated_at` is properly updated for every change that needs to be captured. Before deploying, check the documentation for the exact installed JDBC connector version, timestamp types, timezones, indexes, `SELECT` privileges, and how the connector handles nulls or duplicate timestamps.

Never put real passwords in JSON files or source control. Use a `ConfigProvider`/secret provider supported by the worker or the platform's secret management mechanism. Every worker needs access to the plugin, JDBC driver, and corresponding secrets.

## 4. How does a sink connector work?

A sink connector creates one or more `SinkTask` instances. The Kafka Connect worker uses a consumer group to read configured topics, deserializes records into `SinkRecord` instances, applies any SMTs, and passes batches to `SinkTask`.

`SinkTask` typically implements these operations:

- `start()`: receives configuration and initializes connections to the destination system.
- `put(Collection<SinkRecord>)`: writes a batch of records to the destination.
- `flush(...)` or `preCommit(...)`: coordinates progress and flushing depending on the connector API/version.
- `stop()`: closes connections and releases resources.

The Connect framework manages consumer offsets and task lifecycles. If a sink writes data successfully but the worker dies before the Kafka offset is committed, the batch may be redelivered. Therefore, sink connectors need idempotency/upsert strategies or suitable transaction mechanisms to prevent duplicates.

~~~mermaid
sequenceDiagram
    participant K as Kafka topic
    participant W as Connect worker
    participant T as SinkTask
    participant D as Destination

    W->>K: Consume records
    K-->>W: SinkRecord batch
    W->>T: put(batch)
    T->>D: Write/upsert batch
    D-->>T: Write result
    T-->>W: Batch handled
    W->>K: Commit consumer offsets
~~~

This is a simplified flow. Connectors may use custom `flush`/`preCommit` and offset handling depending on the Connect API version. Verify whether the connector confirms a batch only after the destination is durable.

### JDBC Sink Connector example

Example using Confluent JDBC Sink Connector to upsert records into the `orders` table. Assumes the Kafka key is a structured key containing an `order_id` field, the value has fields matching destination columns, and the database has an appropriate primary key.

~~~json
{
  "name": "orders-jdbc-sink",
  "config": {
    "connector.class": "io.confluent.connect.jdbc.JdbcSinkConnector",
    "tasks.max": "3",
    "connection.url": "jdbc:postgresql://reporting-db:5432/warehouse",
    "connection.user": "connect_writer",
    "connection.password": "<secret-from-secret-provider>",
    "topics": "orders",
    "insert.mode": "upsert",
    "pk.mode": "record_key",
    "pk.fields": "order_id",
    "auto.create": "false",
    "auto.evolve": "false"
  }
}
~~~

`insert.mode=upsert` can make repeated writes idempotent by primary key if supported by the connector/dialect and schema. It does not automatically prevent side effects such as email-sending triggers or audit log appends from repeating. With JDBC Sink Connector, check dialect upsert support and key/value types for your plugin version. The key must have a schema/field `order_id` matching `pk.fields`; for instance, using schemaless JSON from the earlier converter example is not enough to infer that the key has a Connect schema for JDBC sink. Configure a schema-aware converter or choose a key format supported by the plugin.

If enabling `delete.enabled=true`, JDBC Sink Connector requires an appropriate key mode (typically `pk.mode=record_key`) and tombstone records to represent deletes. Test tombstone mapping, primary keys, and destination database transactions before enabling it.

## 5. Converters and Single Message Transforms

Converters determine how bytes in Kafka are transformed into Connect data. Keys and values can use separate converters.

| Converter | Purpose |
|---|---|
| `StringConverter` | Converts strings directly to bytes/strings |
| `ByteArrayConverter` | Keeps payloads as byte arrays |
| `JsonConverter` | Serializes/deserializes JSON; can toggle Connect schema envelope |
| Avro converter | Serializes/deserializes Avro via Schema Registry |
| Protobuf converter | Serializes/deserializes Protobuf via Schema Registry |

Example JSON converter configuration:

~~~properties
key.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=false
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
~~~

When `schemas.enable=false`, the JSON payload does not carry a Connect schema envelope. If using a schema registry or requiring controlled schema evolution, configure the corresponding converter and align formats across producers/consumers/connectors.

SMTs perform simple per-record transformations, for example:

- Rename fields with `ReplaceField`.
- Add or modify headers with `InsertHeader`.
- Change topics with `RegexRouter`.
- Filter or route records conditionally with suitable SMTs/plugins.

SMTs do not replace Kafka Streams or a complex ETL pipeline. When joins, aggregations, stateful processing, multi-source enrichment, or long domain logic are needed, use Kafka Streams, Flink, or an application processor.

Converters handle the serialization boundary; SMTs process records after the converter has produced Connect data. Confusing these two layers can lead to deserialization failures before an SMT even gets a chance to run.

## 6. Installing and managing connector plugins

Connector plugins are usually not included in the Apache Kafka distribution. Plugins and dependencies/drivers must be installed on every worker that can receive tasks:

1. Choose a plugin and version compatible with the Kafka Connect runtime.
2. Download the package from a trusted source and verify checksums/signatures if provided by the vendor.
3. Install the plugin in its own directory; do not overwrite Kafka runtime libraries arbitrarily.
4. Add the directory to `plugin.path`.
5. Deploy the exact same plugin version to all workers.
6. Perform a rolling restart of workers if required by the runtime.
7. Use the plugin listing endpoint to confirm the connector class has been discovered.

Example:

~~~properties
plugin.path=/opt/kafka-connect/plugins,/opt/company/connectors
~~~

If only one worker has the plugin, the connector might run on that worker and fail when tasks rebalance to another worker. Ensure plugin versions, JDBC drivers, and dependencies are identical across the cluster. Avoid placing multiple versions of the same class in the plugin path because classloading behavior can become unpredictable.

## 7. Creating and managing connectors via the REST API

Distributed Connect exposes a REST API to create connectors. Example creating a JDBC source:

~~~http
PUT /connectors/orders-jdbc-source/config
Content-Type: application/json

{
  "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
  "tasks.max": "1",
  "connection.url": "jdbc:postgresql://db:5432/shop",
  "connection.user": "connect_reader",
  "connection.password": "<secret-reference>",
  "mode": "timestamp+incrementing",
  "timestamp.column.name": "updated_at",
  "incrementing.column.name": "id",
  "table.whitelist": "orders",
  "topic.prefix": "db.shop.",
  "poll.interval.ms": "5000"
}
~~~

Actual REST endpoints may be protected by TLS, authentication, authorization, or a reverse proxy. Do not expose the Connect REST API publicly without appropriate access controls.

Common administrative endpoints:

~~~text
GET    /connectors
GET    /connectors/{name}
GET    /connectors/{name}/config
GET    /connectors/{name}/status
PUT    /connectors/{name}/config
PUT    /connectors/{name}/pause
PUT    /connectors/{name}/resume
POST   /connectors/{name}/restart
DELETE /connectors/{name}
GET    /connector-plugins
~~~

`PUT /connectors/{name}/config` creates the connector if it does not exist or updates its configuration if it does. `GET .../status` returns the status of the connector and each task, usually including state, worker ID, and error trace when a task fails. The restart endpoint may accept query options depending on the Connect version; verify the REST API version in use.

After changing a config, do not look only at the HTTP response. Check connector/task status, worker logs, actual records in the topic or destination system, and lag/throughput metrics.

## 8. Task distribution and scaling throughput

`tasks.max` is the maximum number of tasks a connector is allowed to create, not a promise that the connector will always run that many tasks. The actual number of tasks depends on how the plugin splits the source, the number of partitions/topics, tables or shards, and the destination system's concurrency capacity.

Examples:

- A source connector reading a single simple table might create only one task even if `tasks.max=8`.
- A source connector supporting splitting across multiple tables or partitions can create multiple tasks.
- A sink connector's useful parallelism is typically bounded by the number of Kafka partitions it reads.
- Increasing tasks can increase concurrent connections, query load, locks, or pressure on the destination database.

When scaling, check:

- Topic partition count and actual task count.
- Throughput/latency of the source and destination systems.
- Batch size, poll interval, queues, and memory.
- Concurrent connection pools/transactions.
- Key partitioning and ordering requirements.
- Rebalances and task startup times.

Do not increase `tasks.max` just to speed things up if the connector cannot divide the work or if the destination system is already the bottleneck.

## 9. Delivery semantics and duplicates

Source and sink connectors have two separate progress boundaries.

### Source connector

Source connectors store source offsets in Connect offset storage. When a source task reads data and produces Kafka records, a failure can occur between producing and persisting the source offset. Upon restart, the connector may re-read that source region and produce duplicates.

Exactly-once source support exists in Kafka Connect in versions supporting KIP-618. With a compatible runtime, distributed workers need `exactly.once.source.support=enabled`, and the connector must declare/implement support. Not every source plugin supports this; confirm runtime version, connector, and deployment mode. Without that guarantee, design consumers to be idempotent using source keys or event IDs.

### Sink connector

Sink connectors read Kafka records and write to an external system. If the external write succeeds but the offset is not yet committed, records can be redelivered. By default, assume at-least-once unless the connector and destination have documented, configured, and tested exactly-once mechanisms.

Ways to reduce duplicate impact:

- Upsert by primary key instead of inserting a new row every time.
- Use an event ID with a unique constraint or inbox table.
- Write batches inside a destination database transaction if supported by the connector.
- Use destination APIs with an idempotency key.
- Reconcile after restarts/rebalances and retain event ID logs.

Do not equate producer idempotence with connector end-to-end exactly-once. An idempotent producer protects protocol retries when writing to Kafka; it does not prevent duplicates when a sink writes to a database or HTTP API.

## 10. Retries, errors, and Dead Letter Queue

Kafka Connect has error-handling mechanisms for converters/SMTs and certain record errors in the worker. Common configurations include:

~~~properties
errors.tolerance=all
errors.retry.timeout=60000
errors.retry.delay.max.ms=10000
errors.deadletterqueue.topic.name=connect-errors
errors.deadletterqueue.context.headers.enable=true
errors.log.enable=true
errors.log.include.messages=false
~~~

Configuration scope can be at the worker or connector level depending on the property and version. `errors.tolerance=all` allows the worker to continue on record errors that the framework can skip/route to the DLQ; it does not mean every destination system error is safely ignored. Database connection errors, authentication failures, or task lifecycle errors can still fail the task.

When using a DLQ:

- Choose a DLQ topic with appropriate replication, retention, and ACLs.
- Retain source metadata such as topic, partition, offset, and connector/task context.
- Do not put sensitive payloads into logs or headers without controls.
- Monitor the DLQ rate and maintain a data-fix/replay procedure.
- Do not commit or skip failed records if business rules require processing them; `errors.tolerance=all` must be an intentional choice.

For transient destination system errors, check the retry/backoff supported by the connector. Long retries can increase sink consumer lag. If a task stops and restarts, uncommitted records may be redelivered; the sink must still be idempotent.

## 11. Security and access permissions

Connect workers hold multiple identities and connections:

- Workers need permissions to read/write internal topics and join the Connect worker group.
- Source connectors need access to the source system and permission to produce to target topics.
- Sink connectors need permission to consume source topics and write to the destination system.
- The REST API requires authentication/authorization; only operators should be allowed to modify connector configs.
- Database/API secrets must be managed through a secret provider, never stored in plain text in Git or logs.

Apply Kafka permissions following least privilege: sources may only write to required topics; sinks may only read required topics and groups; worker internal access is separated from other application permissions. If connectors use SASL/TLS, configure truststores/keystores and secrets on all workers that can receive tasks.

## 12. Monitoring and troubleshooting

Monitor both Connect status and actual data:

| Metric | Meaning |
|---|---|
| Connector/task state | Whether the connector or task is `RUNNING`, `PAUSED`, or `FAILED` |
| Source record poll/write rate | Rate of reading from source and producing into Kafka |
| Sink record read/write rate | Rate of consuming from Kafka and writing to destination |
| Sink consumer lag | Distance between Kafka end offset and sink progress |
| Source offset age/lag | How far behind source capture is, if provided by the connector |
| Batch size and request latency | Batch size and write duration to the destination system |
| Retry/DLQ rate | Transient errors and unprocessable records |
| Worker rebalance/task restart | Whether tasks frequently move workers or crash |
| External connection errors | Whether the database/API has timeouts, exhausted connections, or permission denials |

Common scenarios:

| Symptom | Causes to check |
|---|---|
| Connector cannot be created | Plugin not installed, wrong class, config validation error |
| Task `FAILED` | Credentials, schema, network, query, or destination write failure |
| Source emits no new records | Source offset, polling mode, timestamp column, CDC slot/binlog, or read permissions |
| Sink lag rising | Slow destination, small batches, too few tasks/partitions, retries, or insufficient connection pool |
| Duplicate records/rows | Crash between write and offset commit, unsaved source offset, retries, or lack of idempotency |
| Only one worker can run tasks | Inconsistent plugins/drivers/secrets across workers |
| DLQ growing | Schema mismatch, SMT error, bad data, or sink record failure |

When investigating, record the connector name, task ID, worker ID, topic/partition/offset, source offset, and event ID. Inspect state before restarting; restarting does not fix bad configuration and can cause records to be redelivered.

## 13. Safe connector deployment workflow

1. Identify data direction, system of record ownership, and latency goals.
2. Choose the right source/sink plugin type and verify version, license, driver, and compatibility.
3. Design keys, topic naming, partitioning, schemas, converters, and retention.
4. Configure distributed workers, internal topics, security, and plugin path.
5. Configure the connector using secret references; validate config before running if supported by API/plugin.
6. Create the connector and inspect the status of both the connector and each task.
7. Inspect actual records: key/value/schema/headers, partition, timestamp, and offset.
8. Verify the destination system receives the correct data, upserts/deletes, and ordering.
9. Test worker/task restarts, source/destination outages, and failures between writes and offset persistence.
10. Enable monitoring, alerts, DLQ, and replay/reconciliation runbooks.

Do not test a new connector directly on production topics or production databases without controlled data scope and write permissions. For sinks that can modify/delete destination data, test on a dedicated schema/table first.

## 14. Common misconceptions

- **"Source connectors and sink connectors only differ in name."** Sources read external systems and produce to Kafka; sinks consume from Kafka and write to external systems.
- **"`tasks.max` is the guaranteed number of running tasks."** It is only a cap; the plugin determines the actual task count.
- **"Increasing tasks always increases throughput."** Source/destination systems or partition counts may limit parallelism.
- **"JDBC polling is equivalent to CDC."** Column-based polling does not inherently provide full delete and transaction-log semantics.
- **"Connect stores all offsets in consumer groups."** Source offsets live in Connect offset storage; sinks use Kafka consumer group offsets.
- **"REST API returning 201/200 means data is already synchronized."** You must inspect task state and actual records/rows.
- **"`errors.tolerance=all` fixes all errors."** It does not handle every system error or task lifecycle error.
- **"DLQ is a place where records can be dumped forever."** A DLQ requires an owner, alerts, remediation, and replay.
- **"Kafka Connect is exactly-once by default for every connector."** Guarantees depend on source/sink plugins, runtime version, and the destination system.
- **"Installing the plugin on one worker is enough."** Tasks can be rebalanced to other workers; plugins and dependencies must be uniform.

## 15. Production checklist

- [ ] Clearly distinguish source and sink; identify the owner of source/destination data.
- [ ] Select compatible plugin and version; install uniformly on all workers.
- [ ] Distributed workers have `group.id` and internal topics with appropriate compaction/replication.
- [ ] Internal topics are protected and not arbitrarily deleted/reset.
- [ ] Key/value converters match producers, schema formats, and consumers.
- [ ] SMTs handle only simple transformations; complex logic goes to a stream processor.
- [ ] Source offsets, snapshot/polling/CDC semantics, and delete behavior are verified.
- [ ] Sink uses upsert/idempotency or suitable transactions to tolerate replay.
- [ ] `tasks.max` is chosen based on task-splitting capability, partitions, and source/destination capacity.
- [ ] Secrets are not stored in plain text in source control or logs.
- [ ] ACLs are separated for workers, source connectors, sink connectors, and REST operators.
- [ ] Retries, DLQ, retention, and replay procedures have clear owners.
- [ ] Metrics exist for connector/task state, throughput, lag, errors, retries, and DLQ.
- [ ] Worker restarts, task rebalances, source outages, sink outages, and duplicates have been tested.

Source connectors bring data from external systems into Kafka and store source reading progress in Connect; sink connectors consume from Kafka, write data to destination systems, and manage consumer progress. When you understand both directions—along with workers/tasks, converters, SMTs, offsets, retries, and idempotency—Kafka Connect becomes a scalable and operable integration platform. Always verify guarantees for the specific plugin and destination, because the runtime cannot manufacture exactly-once semantics for an external system that lacks supporting mechanisms.
