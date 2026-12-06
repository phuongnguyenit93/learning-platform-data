# Connect Solves the Source and Destination Data Integration Problem

In an event streaming system, data often resides in many places: transactional databases, object storage, search systems, data warehouses, business applications, and analytics platforms. If every application writes its own producer to read from a source and consumer to write to a destination, development teams have to repeat a lot of work such as connectivity, retries, offset management, format conversion, load scaling, and monitoring.

**Apache Kafka Connect** is a framework for integrating data between Kafka and external systems. Connect provides a common runtime to run plugins called connectors. A source connector brings data from an external system into Kafka; a sink connector takes data from Kafka and writes it to a destination system. Operators configure connectors via a REST API, while Connect manages workers, tasks, offsets, and running state.

Kafka Connect fits data ingestion and export flows with repeatable structures. It reduces the amount of integration code that must be maintained manually, but it does not replace complex business logic or guarantee exactly-once delivery for every destination system.

## 1. The source and destination data integration problem

Suppose an enterprise has:

- PostgreSQL storing orders and payments.
- Kafka serving as the central event streaming platform.
- Elasticsearch serving search.
- Object storage storing historical data.
- A data warehouse serving reporting.

If each system builds its own synchronization process, operations teams have to maintain many separate connections and retry mechanisms. When adding a new data source, they may have to rewrite reading, serialization, checkpointing, and error handling.

Kafka Connect standardizes integration:

~~~mermaid
flowchart LR
    DB["Database"] --> SC["Source Connector"]
    FILE["File / Object Storage"] --> SC2["Source Connector"]
    SC --> K["Kafka Topics"]
    SC2 --> K
    K --> S1["Sink Connector"]
    K --> S2["Sink Connector"]
    S1 --> SEARCH["Search Engine"]
    S2 --> DW["Data Warehouse"]
~~~

Source connectors collect data from one or more sources and write them as records into Kafka. Sink connectors read records from topics and deliver them to destination systems. Having Kafka in the middle decouples when data is produced from when the destination system receives it.

For example, the database can continue writing orders while the search engine is temporarily under maintenance. Kafka retains records according to the retention policy; the sink connector resumes consuming when the search engine comes back up, as long as the data has not expired beyond retention and the connector can recover its progress.

## 2. What work does Kafka Connect handle?

Kafka Connect provides a common runtime for recurring integration tasks:

| Need | How Connect helps |
|---|---|
| Connecting to external systems | Connector plugins implement the specific protocol of a database, file system, search engine, or cloud service |
| Moving data into/out of Kafka | `SourceRecord` and `SinkRecord` with a standard API |
| Splitting work | Connectors create tasks that can run in parallel |
| Tracking progress | Stores source offsets and manages sink consumer progress |
| Data conversion | Converters transform between the Connect data model and Kafka byte formats |
| Per-record transformation | Single Message Transform (SMT) |
| Lifecycle management | REST API to create, update, pause, resume, restart, and inspect connector status |
| Runtime scaling | Distributed workers distribute tasks and recover when a worker leaves the cluster |
| Error observability | Status, logs, metrics, and error handling / DLQ options |

Connect does not inherently understand the business meaning of a record. A connector can read database columns, objects, or messages according to configuration, but deciding whether an order is valid from a business standpoint still belongs to applications or specialized processing systems.

## 3. Core concepts: worker, connector, and task

Kafka Connect has three common components:

| Component | Role |
|---|---|
| Worker | The process/runtime running Kafka Connect, maintaining Kafka connections and executing connectors/tasks |
| Connector | A plugin describing how to connect to an external system and defining the work to perform |
| Task | The actual unit of work created by a connector; can be distributed across multiple workers |

A connector is responsible for determining configuration and the appropriate number of tasks. Tasks perform the work of reading source data or writing destination data. The worker provides the execution environment for tasks, manages configurations, offsets, and the REST API, and communicates with Kafka.

~~~mermaid
flowchart TD
    W["Kafka Connect Worker"] --> C1["Connector instance"]
    C1 --> T1["Task 0"]
    C1 --> T2["Task 1"]
    C1 --> T3["Task 2"]
    T1 --> K["Kafka"]
    T2 --> K
    T3 --> K
~~~

A connector can create one or more tasks. The actual number of tasks depends on the plugin's ability to split work, the source data, configuration, and the number of partitions/topics. `tasks.max` is the maximum limit requested by the operator; it does not guarantee the connector will always create that exact number of tasks.

For example, a source connector reading multiple database tables can assign individual tables or groups of tables to tasks. A sink connector can distribute writing across Kafka partitions among multiple tasks. The exact split is decided by the connector plugin.

## 4. Source connector and sink connector

### Source connector: bringing data into Kafka

A source connector reads from an external system and creates `SourceRecord` instances. A record typically carries:

- Source partition: identifies the portion of source data the record belongs to, such as a database/table or file.
- Source offset: the position read in the source, such as a log sequence number, binlog position, or file offset.
- Target Kafka topic.
- Key, value, schema, and timestamp (depending on the connector).
- Headers if provided by the connector.

Connect writes the record to Kafka and stores the source offset so the connector can resume from the appropriate position after a restart. How offsets are created and the level of protection against data loss or duplicates depend on the specific connector and the checkpointing capabilities of the source system.

Source examples:

- CDC connectors reading database change logs.
- File sources reading new lines from files.
- Connectors reading data from object storage or cloud services.
- Connectors ingesting data from search systems or other message brokers.

### Sink connector: sending data out of Kafka

A sink connector receives `SinkRecord` instances from a Kafka consumer and writes them to a destination system. It typically configures:

- The list of topics or topic regex to read from.
- The destination system and authentication credentials.
- How to map topic/partition/key to the destination object.
- Insert, update, upsert, or batch write mode.
- Retry and error-handling policies.

Sink examples:

- Writing an orders topic to Elasticsearch.
- Pushing events to object storage in Parquet/Avro/JSON format.
- Writing Kafka data into a data warehouse.
- Synchronizing data to a database or external service.

~~~mermaid
flowchart LR
    subgraph Source["Source path"]
        EXT1["External System"] --> ST["Source Task"]
        ST --> TOPIC["Kafka Topic"]
    end
    subgraph Sink["Sink path"]
        TOPIC --> KT["Sink Task"]
        KT --> EXT2["External System"]
    end
~~~

Source offsets and sink consumer offsets are two different kinds of progress. Source offset indicates the position the connector has read in the source system. Sink offset is the consumer group's reading progress in Kafka. Do not confuse source offset with Kafka record offset.

## 5. Standalone mode and distributed mode

Kafka Connect has two main deployment modes.

| Criterion | Standalone | Distributed |
|---|---|---|
| Runtime | A single worker process | Multiple worker processes in the same Connect cluster |
| Task distribution | Within a single process | Framework distributes tasks across workers |
| Config/offset storage | Local config; source offsets usually saved to a specified file | Stored in internal Kafka topics |
| Fault tolerance | If the process stops, connectors stop | Remaining workers can take over tasks when a worker fails or leaves the cluster |
| Scaling | Limited | Add workers to increase task execution resources |
| Best suited for | Learning, testing, small flows | Staging and production requiring scaling and recovery |

Standalone mode is often used to learn connectors or test plugins on a single machine. For example:

~~~bash
bin/connect-standalone.sh config/connect-standalone.properties config/source.properties
~~~

On Windows, use the corresponding `.bat` script in `bin/windows`.

Distributed mode runs multiple workers with the same cluster configuration and the same internal topics. Workers join the same group; Connect coordinates connector configurations and task assignments.

~~~bash
bin/connect-distributed.sh config/connect-distributed.properties
~~~

When a worker leaves the cluster, tasks can be redistributed to remaining workers. Redistribution can cause a brief interruption; the connector and destination system must handle retries or record replay.

## 6. Internal topics in distributed mode

Distributed mode requires internal Kafka topics to store Connect's state:

| Config topic | Contents |
|---|---|
| `config.storage.topic` | Connector and task configurations stored with compaction |
| `offset.storage.topic` | Source offsets recorded by connectors |
| `status.storage.topic` | Connector and task statuses |

Example worker configuration:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=connect-prod

config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
~~~

The internal topics must be created and configured according to the guide for the running Kafka Connect version. `config.storage.topic` must have exactly one partition because Connect uses this topic to store and synchronize cluster configuration. The offset and status topics typically use log compaction to retain the latest state per key.

The replication factor must fit the number of brokers and durability requirements. For example, a replication factor of 3 requires the cluster to have enough suitable brokers to create replicas. In production, avoid using replication factor 1 for internal topics if broker fault tolerance is needed.

`group.id` identifies the worker group of a Connect cluster. Workers must use the same `group.id` and the same internal topic names to coordinate. Do not share internal topics between two independent Connect clusters.

## 7. Converters and data formats

Kafka stores records as byte keys/values. Kafka Connect has its own data model to represent schemed or schemaless values. A converter translates between the Connect data model and the byte format written to or read from Kafka.

Common converters:

| Converter | Use case |
|---|---|
| `JsonConverter` | JSON; can enable/disable schema in the payload |
| `AvroConverter` | Avro, usually combined with Schema Registry |
| `ProtobufConverter` | Protocol Buffers, usually combined with Schema Registry |
| `JsonSchemaConverter` | JSON Schema, usually combined with Schema Registry |
| `StringConverter` | Simple string values |
| `ByteArrayConverter` | Byte payloads without structural interpretation |

Workers can set default converters for keys/values; connectors can override them with their own configuration if allowed by the plugin/framework. Sources and sinks must agree on how formats are interpreted. For example, if a source writes JSON with a schema but a sink reads JSON without a schema, data may not convert as expected.

JSON converter example:

~~~properties
key.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=false

value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=true
~~~

For Avro/Protobuf/JSON Schema, configure the corresponding converter plugin and Schema Registry address. The converter and Schema Registry client must be present on all workers that can run the connector.

## 8. Single Message Transform (SMT)

SMTs are lightweight per-record transformations in the Connect pipeline. They can be used to:

- Rename topics.
- Add, remove, or rename fields.
- Insert metadata into headers or payloads.
- Filter records based on supported conditions.
- Convert timestamp types or formats within the capabilities of built-in transforms.

Example configuration to rename a topic:

~~~properties
transforms=renameTopic
transforms.renameTopic.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.renameTopic.regex=raw-(.*)
transforms.renameTopic.replacement=clean-$1
~~~

SMTs are configured as a chain and execute in the declared order. For a sink connector, transforms are applied to records after reading from Kafka and before the connector writes to the destination; for a source connector, transforms are applied before records are written to Kafka.

SMTs fit simple per-record operations. If you need to join multiple topics, maintain state, windowing, aggregation, or complex business processing, use Kafka Streams or a dedicated stream processing application.

## 9. Configuring a connector

Connectors are declared in JSON via the REST API. Specific properties depend on the plugin, but typically include:

- `name`: unique connector name within the Connect cluster.
- `connector.class`: plugin class.
- `tasks.max`: maximum task limit.
- Source/destination connection properties.
- Related Kafka topics or source tables/files.
- Converters, SMTs, and error handling if needed.

Example skeleton of a source connector configuration:

~~~json
{
  "name": "orders-source",
  "config": {
    "connector.class": "com.example.connect.OrdersSourceConnector",
    "tasks.max": "2",
    "topic.prefix": "raw-",
    "connection.url": "jdbc:postgresql://db:5432/orders",
    "connection.user": "CONFIG_PROVIDER_REFERENCE_DB_USER",
    "connection.password": "CONFIG_PROVIDER_REFERENCE_DB_PASSWORD"
  }
}
~~~

This is an illustrative structural example; `com.example.connect.OrdersSourceConnector` and the properties `topic.prefix`, `connection.url` are hypothetical configurations for a sample plugin, not a built-in connector in Apache Kafka. Use the exact class name and properties from the installed plugin's documentation. The user/password values in the example are placeholders; production requires `ConfigProvider`/secret stores or security mechanisms provided by the platform.

Do not put real passwords in JSON sent through terminal history, source control, or logs.

## 10. REST API for managing connectors

Distributed workers expose a REST API to manage connectors. The default port is typically 8083; the address and listener can change depending on worker configuration.

Common endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /connectors` | List connectors |
| `POST /connectors` | Create a connector |
| `GET /connectors/{name}` | Read connector configuration |
| `GET /connectors/{name}/status` | View connector and task status |
| `GET /connectors/{name}/tasks` | List tasks |
| `GET /connectors/{name}/tasks/{taskId}/status` | View status of a single task |
| `PUT /connectors/{name}/config` | Update connector configuration |
| `PUT /connectors/{name}/pause` | Pause connector |
| `PUT /connectors/{name}/resume` | Resume connector |
| `POST /connectors/{name}/restart` | Restart connector |
| `DELETE /connectors/{name}` | Delete connector |

You can list plugins discovered by a worker with `GET /connector-plugins`. This endpoint is useful for verifying `plugin.path` and the connector versions installed on the worker.

Create a connector using curl:

~~~bash
curl -X POST http://localhost:8083/connectors \
  -H "Content-Type: application/json" \
  --data @orders-source.json
~~~

Check status:

~~~bash
curl http://localhost:8083/connectors/orders-source/status
~~~

Pause and resume:

~~~bash
curl -X PUT http://localhost:8083/connectors/orders-source/pause
curl -X PUT http://localhost:8083/connectors/orders-source/resume
~~~

The REST API can be exposed over the network. Production requires restricting access with network policies, authentication/authorization, or an appropriate reverse proxy; never expose management endpoints publicly.

## 11. Plugin path and installing connectors

The Kafka Connect runtime can only load plugins present on the worker's classpath/plugin path. Workers typically use the `plugin.path` setting to specify directories containing connector plugins and dependencies.

Example:

~~~properties
plugin.path=/opt/kafka/plugins,/opt/connect/custom
~~~

In distributed mode:

- Install the same plugin version and compatible dependencies on every worker that can receive tasks.
- Keep `plugin.path` consistent across workers.
- Restart workers following a rollout procedure after installing plugins.
- Verify that the plugin has been discovered via the plugin endpoint or worker logs.
- Avoid placing multiple conflicting library versions in the same classloader/plugin directory.

If a connector is present on one worker but missing on another, tasks may fail when assigned to the worker missing the plugin. Treat plugin deployment as part of the Connect cluster release process.

## 12. Offsets, retries, and record redelivery

Kafka Connect manages progress differently for sources and sinks:

**Source connector**

- The connector creates a source partition and source offset.
- The worker stores the source offset in the offset store.
- After a restart, the connector uses the stored offset to resume reading from the source.
- If the source does not provide a stable offset or the connector does not checkpoint properly, data may be lost or re-read.

**Sink connector**

- The sink connector reads topics using a consumer.
- Kafka reading progress is stored as a consumer group offset.
- If writing to the destination system succeeds but the Kafka offset has not been committed yet, records may be redelivered.
- If the offset is committed too early before the destination writes durably, there is a risk of missing data.

Therefore, sink connectors and destination systems should be designed to tolerate replay. For example, writing via upsert with a stable key or using an idempotency key is safer than unguarded duplicate-prone inserts.

Do not assume every connector has exactly-once guarantees. The guarantee depends on the connector type, source/destination APIs, checkpointing mechanism, transaction support, and configuration. Read the plugin documentation and test crashes/restarts between reading, writing, and committing.

## 13. Error handling and Dead Letter Queue

Connectors can encounter errors when parsing records, converting schemas, executing SMTs, or writing destination data. Workers support error-handling configurations such as:

~~~properties
errors.tolerance=all
errors.log.enable=true
errors.log.include.messages=false
errors.deadletterqueue.topic.name=connect-errors
errors.deadletterqueue.context.headers.enable=true
~~~

General meaning:

- `errors.tolerance=none`: stops the task/connector when encountering an error the framework considers unrecoverable.
- `errors.tolerance=all`: allows skipping supported errors and continuing; should be combined with a DLQ so failed records are not lost track of.
- `errors.deadletterqueue.topic.name`: topic receiving failed records when the error type and connector path support DLQ.
- `errors.log.enable`: enables error logging.
- `errors.log.include.messages`: whether to include record contents in logs; consider sensitive data.

Not every error is routed to the DLQ. Database connection failures, lost access permissions, worker crashes, or severe system errors can stop the task rather than routing individual records. Retries and DLQs must be designed per error type rather than blindly enabling `tolerance=all`.

## 14. Monitoring status and performance

When operating Connect, observe connectors, tasks, workers, and source/destination systems:

- Connector state: `RUNNING`, `PAUSED`, `FAILED`, or version-specific states.
- Task state: which tasks are running, which tasks failed, and stack traces.
- Source record poll/write rate.
- Sink record read/write rate.
- Source offset commits and sink consumer lag.
- Retry count, DLQ record count, and conversion errors.
- Batch size, task duration, and request latency to external systems.
- Worker CPU, heap, GC, network, and rebalance count.
- Health of the destination database, API, or storage.

REST status helps with quick checks:

~~~bash
curl http://localhost:8083/connectors/orders-source/status
curl http://localhost:8083/connectors/orders-sink/status
~~~

REST status does not replace metrics. For production, export Connect worker metrics to a monitoring system and set alerts for `FAILED` tasks, stalled connectors, steadily rising sink lag, and DLQ spikes.

When workers join or leave a distributed Connect cluster, the framework can perform a rebalance to reassign tasks. Thus, live workers do not mean every task is immediately `RUNNING`; monitor task status after rollouts or restarts.

## 15. When should you use Kafka Connect?

Kafka Connect is a good fit when:

- You need to ingest data from databases, files, object storage, or external services into Kafka.
- You need to move data from Kafka to search engines, data lakes, or warehouses.
- Existing plugins satisfy the protocol and data model.
- You want to manage connectors/tasks via REST API and scale workers.
- You want standardized offsets, retries, converters, transforms, and monitoring.

Consider a Java/Spring Kafka application or Kafka Streams when:

- Business logic requires multiple steps and fine-grained flow control.
- You need joins, aggregations, windows, or complex stateful processing.
- You need synchronous request/response communication with external systems.
- You need cross-system transactions with custom requirements.
- No suitable plugin exists and a custom connector becomes as complex as a standalone application.

Kafka Connect does not eliminate the need to design schemas, idempotency, security, retention, retries, and fault tolerance for source/destination systems.

## 16. Integration deployment workflow

1. Identify the source, destination, data to synchronize, and acceptable latency.
2. Choose an appropriate source/sink connector; verify Kafka, plugin, and external system versions.
3. Choose standalone for testing plugins or distributed for environments needing resilience.
4. Configure workers, internal topics, replication factors, and security.
5. Install the same plugin across all workers.
6. Choose a consistent converter and schema strategy across producers/consumers/connectors.
7. Configure the connector, `tasks.max`, topic mapping, credentials, and SMTs.
8. Create the connector via the REST API and inspect the status of each task.
9. Produce test data and verify records in Kafka or the destination system.
10. Test worker restarts, source/destination disconnects, and malformed records to verify offsets/retries/DLQ.
11. Set up dashboards, alerts, and runbooks before going to production.

## 17. Common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Connector cannot be created | Wrong `connector.class` or plugin not installed | Check plugin list and worker logs |
| Task `FAILED` after redistribution | A worker is missing the plugin/dependency | Compare `plugin.path` and plugin versions across all workers |
| Source re-reads data | Source offset not committed or source replayed | Check offset store and connector semantics |
| Sink writes duplicates | Destination wrote but Kafka offset not committed | Use upsert/idempotency keys and check the sink connector |
| Sink lag increasing | Slow destination, too few tasks, retry errors, or insufficient workers | Check task throughput, destination latency, and consumer lag |
| Wrong data format | Incompatible converter/schema | Check key/value converters and Schema Registry |
| Records skipped | `errors.tolerance` or SMT filter | Check worker config, DLQ, and transform chain |
| REST API unreachable | Listener, firewall, or authentication | Check REST listener and network policies |
| Connector not progressing | Hung task, no source data, or connection error | Check status, logs, source offsets, and metrics |

## 18. Self-check exercises

1. How does Kafka Connect differ from writing a custom Kafka consumer/producer for each system?
2. Distinguish between worker, connector, and task.
3. How does a source offset differ from a Kafka record offset and a sink consumer offset?
4. Why does distributed mode require config, offset, and status internal topics?
5. Why must `config.storage.topic` have one partition?
6. How does a converter differ in role from an SMT?
7. Why can a sink connector write duplicate records after a restart?
8. When should you use Kafka Streams instead of SMTs?
9. Why must every worker have the same plugin version?
10. When DLQ is enabled, what types of errors can still stop a task?

## Conclusion

Kafka Connect provides a standard runtime for integrating data between Kafka and external systems. Source connectors bring data into Kafka; sink connectors deliver data from Kafka to destinations. Workers run connectors and tasks, converters handle data formats, SMTs perform per-record transformations, and the REST API manages lifecycle and status.

Standalone fits experimentation; distributed mode supports scaling and recovery using multiple workers and internal topics. In real deployments, design source offsets, sink consumer offsets, retries, DLQs, converters, plugin versions, and idempotency according to the capabilities of the connector and destination system. Connect reduces repetitive integration work, but flow quality and reliability still depend on the configuration and semantics of each plugin.
