# The Role of Debezium in a CDC-to-Kafka Pipeline

A business application typically writes data to a database before other systems need to know about the change. If a service both commits to the database and sends a separate event to Kafka, the two operations can diverge: the database commits while publishing fails, or Kafka receives the event while the database transaction rolls back. Change Data Capture (CDC) solves this problem by observing changes already recorded by the database and turning them into an event stream.

Debezium is an open-source CDC platform that provides connectors to read a database's transaction log or CDC mechanism and emit change events. In a common architecture, Debezium runs as a source connector on Kafka Connect. Kafka Connect manages workers, connectors, tasks, configurations, and source offsets; Debezium understands each database's log format, produces structured events, and writes them to Kafka topics.

Debezium does not replace the database, Kafka brokers, or Kafka Connect. Its role is to turn source data changes into a consumable event stream while tracking read positions so it can resume after restarts.

## 1. What Problem Does CDC Solve?

Suppose the Order Service creates an order in its database. The Payment Service, Search Service, and Analytics need to know about the new order.

If the Order Service writes to the database and then publishes to Kafka as two separate operations:

1. The database commit succeeds.
2. The process crashes before publishing the event.

The order exists, but downstream services never receive the event. If the order is reversed, Kafka could receive the event while the database transaction fails. Transactional Outbox is one way to handle this by writing the business row and an outbox row in the same transaction; CDC can read the outbox table and emit events.

Database-level CDC is broader than Outbox: it can capture inserts, updates, and deletes on selected tables even when the source application does not emit dedicated domain events. However, row changes do not automatically carry full business semantics. For example, an update to the `status` column from `PENDING` to `PAID` indicates data changed, but does not necessarily describe all the business rules of a `PaymentCaptured` event.

| Need | CDC fits when | Considerations |
|---|---|---|
| Sync data between database and other systems | You want to detect row changes without modifying each service | Consumers must understand row schemas and semantics |
| Build read models/search indexes | You need to update projections from source changes | Must handle snapshots, deletes, and per-key ordering |
| Replicate data to a data lake | You want continuous change streaming instead of full table scans | Need to manage schemas, retention, and backfills |
| Audit changes | You need a trail of database changes | CDC does not replace business auditing or retention policies |
| Emit domain events | You want to communicate stable business meaning | Outbox/domain events are usually better than inferring from every row update |

## 2. Where Does Debezium Fit in the Architecture?

A CDC-to-Kafka architecture typically includes these components:

~~~mermaid
flowchart LR
    A[Application transaction] --> B[(Source database)]
    B --> C[Transaction log / CDC mechanism]
    C --> D[Debezium source connector]
    D --> E[Kafka Connect worker]
    E --> F[Kafka topic]
    F --> G[Consumer group]
    G --> H[Search / cache / data platform]
    G --> I[Other services]
~~~

Role of each component:

| Component | Role |
|---|---|
| Source database | Stores business state and transaction log/CDC change records |
| Database log | Records committed changes via the database's native mechanism |
| Debezium connector | Reads snapshots/logs, interprets changes, and creates SourceRecords |
| Kafka Connect worker | Runs connector tasks, manages lifecycle, offsets, and configurations |
| Kafka topic | Stores change events for multiple consumers to read independently |
| Consumer | Transforms change events into read models, caches, search documents, or other pipelines |

Debezium can be deployed in multiple ways. The most common setup when targeting Kafka is a Debezium connector running on a Kafka Connect distributed cluster. Debezium can also be embedded via the Embedded Engine or run via Debezium Server to send data to other destinations. This article focuses on the Kafka Connect source connector model.

## 3. Kafka Connect, Connectors, and Tasks

Kafka Connect is a data integration runtime between Kafka and other systems:

- **Worker:** the process running Kafka Connect. Distributed mode allows multiple workers to join a Connect cluster.
- **Connector:** configures and coordinates a data source or sink. Debezium MySQL Connector and Debezium PostgreSQL Connector are source connectors.
- **Task:** the unit of execution created by a connector. Tasks read data from the source and turn it into records for the Connect framework.
- **Converter:** translates keys/values between Connect's internal data model and the wire format on Kafka, such as JSON or Avro.
- **Transformation (SMT):** modifies a SourceRecord before writing to a topic, such as renaming a topic or unwrapping an envelope.

~~~mermaid
flowchart TD
    A[Kafka Connect distributed cluster] --> B[Worker 1]
    A --> C[Worker 2]
    B --> D[Debezium connector]
    D --> E[Task 0]
    D --> F[Task 1]
    E --> G[Read DB log]
    F --> H[Read assigned tables / partitions]
    G --> I[Connect SourceRecord]
    H --> I
    I --> J[Converter / SMT]
    J --> K[Kafka topic]
~~~

A connector can spawn one or more tasks depending on the connector and how the source can be partitioned. Increasing `tasks.max` does not linearly speed up Debezium reading a single database. Some connectors have limits on task count or how snapshots/logs are split. Check the specific connector's documentation before setting `tasks.max`.

In distributed mode, workers coordinate to assign connectors/tasks and recover when a worker fails. Connector configs are stored in the Connect config topic; source offsets are stored in the offset topic; connector/task statuses are stored in the status topic. These internal topics belong to Kafka Connect, not Debezium's change event topics.

### Distributed Mode Worker Configuration Example

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=inventory-connect-cluster

config.storage.topic=connect-configs
config.storage.replication.factor=3

offset.storage.topic=connect-offsets
offset.storage.partitions=25
offset.storage.replication.factor=3

status.storage.topic=connect-status
status.storage.partitions=5
status.storage.replication.factor=3

key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=false
value.converter.schemas.enable=false

plugin.path=/opt/kafka-connect/plugins
rest.port=8083
~~~

This example illustrates the role of worker properties; partition counts and replication factors should match cluster scale. The Connect config topic must have exactly one partition and use a `compact` cleanup policy; offsets and status topics also need cleanup policies matching Kafka Connect requirements (typically `compact`). If you pre-create internal topics, create them with the exact partition count, replication, and cleanup policy rather than waiting for workers to create defaults. All workers in the same Connect cluster must have the same Debezium plugin and compatible versions; installing a plugin on only one worker does not guarantee a task can run on another worker after a rebalance.

## 4. How Does Debezium Read the Transaction Log?

Instead of continuously polling tables for new rows, Debezium uses the database's CDC mechanism. Depending on the database, the change source can be:

| Database | Common mechanism | Position Debezium tracks |
|---|---|---|
| MySQL/MariaDB | Binary log (binlog) | File/position or GTID and related metadata |
| PostgreSQL | Logical decoding via replication slot, typically `pgoutput` | LSN and replication slot state |
| SQL Server | SQL Server CDC change tables | LSN and CDC read position |
| Oracle | LogMiner or version-supported adapter | SCN and mining state |
| Db2 | Connector-specific transaction log/CDC integration | Corresponding log position |

The transaction log records changes in the order the database uses for recovery and replication. Debezium reads the log to detect committed changes, builds events, and persists read progress into Kafka Connect source offset storage.

### Why is Reading the Log Better Than Table Polling?

- Captures inserts, updates, and deletes without each service querying by timestamp.
- Reduces reliance on application-managed `updated_at` columns.
- Avoids missing rapid changes when multiple updates occur between polls.
- Can preserve change order per the log within the scope supported by the connector/database.
- Can resume from a log position after a restart if the source log still exists.

However, CDC depends on the transaction log. If logs are purged before the connector reads them, the connector may be unable to resume from the old offset and require a snapshot/recovery. Debezium cannot re-read a transaction log that the database has already discarded.

## 5. Snapshot and Streaming Phases

When a new connector is created, the database may already contain millions of rows before CDC begins. Reading only from the current log point will not give downstream systems a complete initial state. Debezium typically solves this by taking a snapshot and then switching to streaming.

Typical initial snapshot workflow:

1. Connect to the database and verify permissions/CDC configuration.
2. Determine a log position consistent with the snapshot.
3. Read the schemas and data of selected tables within the snapshot consistency boundary.
4. Emit snapshot rows to Kafka as change events with an operation indicating a snapshot, typically `r`.
5. Continue reading the transaction log from the position coordinated with the snapshot.
6. Emit inserts/updates/deletes occurring after the snapshot.

~~~mermaid
sequenceDiagram
    participant DB as Source database
    participant D as Debezium connector
    participant K as Kafka
    D->>DB: Open snapshot and determine log position
    D->>DB: Read schema and rows
    D->>K: Emit snapshot records (op=r)
    D->>DB: Continue reading transaction log
    DB-->>D: Committed insert / update / delete
    D->>K: Emit change events
    D->>K: Persist source offset via Connect
~~~

The snapshot must be coordinated with the log position so there is no gap between the table data read and changes occurring during the snapshot. Locking, isolation, and concurrent write handling depend on the database connector and snapshot mode.

### Snapshot Mode

Debezium connectors provide a snapshot mode setting to choose how initialization or recovery works. A common example is `snapshot.mode=initial`, which performs an initial data snapshot when needed. Other modes may support always snapshotting, schema-only snapshots, streaming-only, or specific behavior when a log position is no longer valid. Mode names and semantics vary by connector/version; consult the documentation for your exact version.

Do not arbitrarily change the snapshot mode on a running connector. Re-snapshotting can re-emit a massive number of rows, causing downstream duplicate processing or heavy database/Kafka load.

### Snapshot Events vs. Change Events

Debezium's envelope typically includes an `op` field to distinguish change types:

| Operation | Common meaning |
|---|---|
| `r` | Row read during snapshot |
| `c` | Insert/create |
| `u` | Update |
| `d` | Delete |

Consumers need to handle snapshot events as initial state, not assume every record is a brand-new user action. For upsert-style projections, snapshots and inserts can update the same row by key; for analytics, you need to distinguish snapshots from events occurring after start time.

## 6. Debezium Change Event Structure

For relational connectors using the default envelope, a change event typically has these parts:

| Field | Content |
|---|---|
| `before` | Row state before the change, if provided by connector/database |
| `after` | Row state after the change |
| `source` | Source metadata such as database, table, log position, transaction, and snapshot marker |
| `op` | Operation type: read, create, update, or delete |
| `ts_ms` | Timestamp related to event processing as defined by the connector |
| `transaction` | Transaction metadata if enabled and supported by the version |

Illustrative update event example:

~~~json
{
  "before": {
    "id": 1042,
    "status": "PENDING",
    "total_amount": 125000
  },
  "after": {
    "id": 1042,
    "status": "PAID",
    "total_amount": 125000
  },
  "source": {
    "connector": "mysql",
    "db": "commerce",
    "table": "orders"
  },
  "op": "u",
  "ts_ms": 1795169700000
}
~~~

The payload above is a simplified example; actual metadata may contain many connector-specific fields such as server ID, binlog position, GTID, snapshot state, or transaction ID. Do not depend on metadata fields outside the contract of the connector/version in use.

### Kafka Record Key

Debezium typically uses the row's primary key as the Kafka record key. A stable key routes all changes for the same row to the same partition when the partitioning strategy stays constant. This supports per-row ordering and downstream upserts.

If a table lacks a primary key or suitable unique key, the connector may generate a different key or emit keyless records depending on configuration/connector. For compacted topics, a stable key is especially critical because Kafka compaction relies on keys.

Do not change a primary key just to change partitioning without evaluating downstream impact. Changing keys can cause events for the same entity to land in different partitions and lose per-entity ordering.

## 7. Topic Naming and Data Flow

Debezium relational connectors typically name topics using a configured prefix and the database/schema/table names. For example:

~~~text
fulfillment.inventory.orders
fulfillment.inventory.order_items
fulfillment.inventory.customers
~~~

`topic.prefix` (or its equivalent property in older connectors/versions) creates a namespace for the connector's data. Using distinct prefixes per environment and source prevents topic name collisions when multiple databases emit data.

Topic naming should be treated as part of the consumer contract. Changing the prefix or topic routing may require updating consumers, ACLs, retention policies, schema subjects, and monitoring dashboards.

### One Table Typically Maps to One Topic

With relational connectors, changes for each table are usually emitted to a dedicated topic. This lets consumers subscribe only to the tables they need, though it does not mean the topic represents normalized domain events. It still reflects database row-level changes.

A consumer can subscribe to multiple topics to build a read model. If joining data across multiple tables is required, the consumer must handle relationships and event ordering; do not assume a transaction updating multiple tables will always appear as a single record.

## 8. Debezium MySQL Source Connector Configuration Example

Before creating the connector, the database must have binlog enabled and retain logs long enough for connector recovery. Typical MySQL settings include:

- Binary logging enabled.
- `binlog_format=ROW`.
- `binlog_row_image=FULL` if the connector/capture mode needs the full row image.
- Unique MySQL instance server ID within the replication topology.
- Debezium account with permissions to read metadata/snapshots and required replication privileges.
- Binlog retention long enough to survive expected connector outages.

Simplified connector configuration example:

~~~json
{
  "name": "inventory-mysql-cdc",
  "config": {
    "connector.class": "io.debezium.connector.mysql.MySqlConnector",
    "tasks.max": "1",
    "database.hostname": "mysql",
    "database.port": "3306",
    "database.user": "debezium",
    "database.password": "INJECT_FROM_SECRET_STORE",
    "database.server.id": "5401",
    "topic.prefix": "fulfillment",
    "database.include.list": "inventory",
    "table.include.list": "inventory.orders,inventory.order_items",
    "snapshot.mode": "initial",
    "schema.history.internal.kafka.bootstrap.servers": "kafka-1:9092,kafka-2:9092",
    "schema.history.internal.kafka.topic": "schema-history.inventory"
  }
}
~~~

This is an illustrative example, not a complete production configuration. Property names and privilege requirements depend on the Debezium connector version. Do not put real passwords in JSON files; use a secret provider or Kafka Connect's secure configuration mechanism. The database account should only have the permissions needed for snapshots, metadata, and replication.

Submit the configuration to the Kafka Connect REST API:

~~~bash
curl -X POST http://connect-1:8083/connectors \
  -H "Content-Type: application/json" \
  --data @inventory-mysql-cdc.json
~~~

After creation, inspect the connector/task status and worker logs:

~~~bash
curl http://connect-1:8083/connectors/inventory-mysql-cdc/status
~~~

Do not rely solely on HTTP 201 when creating the connector. The connector may be created successfully while its task transitions to `FAILED` due to bad database credentials, inability to read the binlog, or inability to write to Kafka topics.

## 9. Debezium PostgreSQL Configuration Example

PostgreSQL uses logical decoding. Debezium typically uses a logical replication slot and publication to receive changes for selected tables.

Prerequisites typically checked:

- `wal_level=logical`.
- Sufficient `max_replication_slots` and `max_wal_senders`.
- Connector account with replication privileges and appropriate schema/table read access.
- Logical replication slot and publication created according to DBA/connector policy.
- Monitoring WAL retention because an unconsumed slot can retain WAL and fill up disk space.

Simplified configuration example:

~~~json
{
  "name": "inventory-postgres-cdc",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "tasks.max": "1",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "INJECT_FROM_SECRET_STORE",
    "database.dbname": "inventory",
    "topic.prefix": "fulfillment-pg",
    "plugin.name": "pgoutput",
    "slot.name": "debezium_inventory",
    "publication.name": "debezium_inventory_publication",
    "publication.autocreate.mode": "filtered",
    "table.include.list": "public.orders,public.order_items",
    "snapshot.mode": "initial"
  }
}
~~~

Property names and semantics may vary by Debezium version. Align with your DBA on publication/slot creation privileges, slot management when a connector is deleted, and database failover procedures. Do not drop a replication slot holding WAL without confirming whether the connector can re-snapshot or resume from a specific position.

## 10. Source Offsets and Schema History

These two types of metadata serve different purposes and must not be confused with topics holding row change events.

### Kafka Connect Source Offsets

Kafka Connect stores source offsets so the connector knows how far it has read in the database. Examples include MySQL binlog/GTID positions or PostgreSQL LSNs. When the connector restarts, it uses the saved offset to resume.

The offset storage topic belongs to the Connect cluster and is configured via `offset.storage.topic` in the distributed worker configuration. This is not a consumer offset in `__consumer_offsets`: downstream consumer groups manage their own progress reading change events.

### Debezium Schema History

Some relational connectors, especially MySQL and SQL Server, need to store schema change history to accurately interpret older transaction logs. The schema history topic stores DDL/schema changes in the order required by the connector. It is distinct from source offsets and distinct from data topics.

Notes:

- Do not delete the schema history topic while the connector still needs to read older log positions.
- Do not share a schema history topic across connectors with different scopes.
- Ensure appropriate replication, retention, and access permissions.
- Some connectors require the schema history topic to have a specific partition count/cleanup policy; follow the connector/version documentation.
- Do not rename or recreate the schema history topic just to clean up a cluster without a snapshot/recovery plan.

### Comparison Table

| Metadata | Used by | Purpose |
|---|---|---|
| Connect config topic | Kafka Connect workers | Stores connector configurations |
| Connect offsets topic | Kafka Connect source runtime | Stores database read positions |
| Connect status topic | Kafka Connect workers/API | Stores connector/task statuses |
| Debezium schema history topic | Connectors requiring schema history | Recovers schema at a log position |
| Debezium data topic | Downstream consumers | Contains row change events |
| `__consumer_offsets` | Kafka consumer group coordinator | Stores committed offsets of downstream consumers |

Never reset a consumer group offset to fix a source connector offset. The two progress trackers belong to two separate systems.

## 11. Deletes, Tombstones, and Log Compaction

When a row is deleted, Debezium typically emits a delete event with operation `d`, where `before` may contain the row state prior to deletion and `after` is `null`. The connector may then emit a tombstone record with the same key and a `null` value so Kafka log compaction knows the key has been removed.

Consumers must distinguish:

1. Delete event: a record with a Debezium envelope and `op=d`, carrying metadata about the delete operation.
2. Tombstone: a Kafka record with a key and `null` value, with no change event envelope.

If a consumer only wants to remove a document from a search index, it can handle the delete event and ignore the tombstone per its contract. If a consumer uses a compacted topic to reconstruct the latest state, the tombstone is an important signal to remove the key from state.

Do not configure an unwrap SMT or converter in a way that drops delete/tombstone signals if downstream needs to know rows were deleted.

## 12. Transactions and Event Ordering

A database transaction can modify multiple rows or multiple tables. Debezium may emit multiple corresponding change events. Consumers should not assume a database transaction always arrives in Kafka as a single record.

Some connectors/versions can emit transaction metadata and boundary events when configured. Metadata can provide the transaction ID, total event count, or event sequence within the transaction. However:

- Events are typically distributed by topic/table, not necessarily in the same partition.
- Kafka only guarantees ordering within a single partition.
- A consumer subscribing to multiple topics does not automatically receive a global transaction order.
- If the business logic needs to apply a multi-table transaction as a single unit, design for transaction metadata, buffering, or a dedicated domain event/outbox.

For row/aggregate ordering, keep keys stable and the partitioning strategy consistent. If ordering across an aggregate larger than a single row is required, use the aggregate ID as the key or create domain events at the application layer.

## 13. Converters, Schemas, and Single Message Transforms

Connect converters determine how Connect's internal data model is serialized to Kafka:

| Converter | Use case |
|---|---|
| JSON converter | Easy to inspect and integrate with JSON systems; decide on envelope schemas |
| Avro converter | Schema Registry and versioned contracts |
| Protobuf converter | Typed contracts, field numbers, and schema evolution |
| String/ByteArray converter | Custom payloads or direct byte handling |

The Debezium event envelope typically contains `before`, `after`, `source`, `op`, and metadata. Consumers may need the full envelope to distinguish snapshot/update/delete events and trace the source.

A Single Message Transform (SMT) can rename topics, filter fields, add headers, or unwrap the envelope. For example, unwrapping lets consumers receive the row state in `after` directly, but can drop `op`, `before`, and certain metadata unless preserved in headers.

Only unwrap when consumers do not need the change type or have moved required metadata into headers/other fields. For deletes, test tombstone and `null` value behavior after applying transforms.

## 14. From Row-Level CDC to Domain Events and Outbox

Debezium detects database changes, but row changes are not always equivalent to domain events.

For example:

- CDC event: the `orders` table has `status` changed from `PENDING` to `PAID`.
- Domain event: `PaymentCaptured` with payment ID, amount, currency, method, and confirmed business meaning.

If downstream systems need business-level integration, Transactional Outbox is often suitable:

1. The application executes the business transaction.
2. Within the same transaction, it writes an outbox row containing the defined event.
3. Debezium reads the outbox table via the transaction log.
4. The Event Router SMT routes the outbox row to the appropriate topic/domain event.
5. Consumers receive events with stable event IDs and process them idempotently.

Debezium's `EventRouter` SMT helps transform outbox table records into events per configuration. Ensure the table name, ID column, aggregate key, event type, payload, and routing topic are properly configured. Do not apply `EventRouter` to all CDC tables; regular data tables can continue using the default envelope.

Outbox keeps the intent to emit events atomic with the database transaction. Still, the connector can re-emit events after a restart or before offsets are saved; downstream should still deduplicate by event ID.

## 15. Reliability, Duplicates, and Recovery

When a connector reads the log and writes events to Kafka, failures can happen at multiple points:

- The connector reads the log but has not yet written the event to Kafka.
- Kafka writes the event, but the connector has not saved the source offset.
- A worker stops between publishing and saving the offset.
- The database log is purged before the connector catches up.
- A worker loses access to the database or Kafka.

Therefore, do not assume CDC is always end-to-end exactly-once. Under common configurations and modes, consumers should tolerate duplicate deliveries. If an event was published but the source offset was not committed, the connector may re-read the same change after a restart.

Measures to take:

- Keep primary keys or event IDs stable.
- Consumers use upserts or inbox/unique constraints to prevent duplicates.
- Monitor source lag and log retention/WAL usage.
- Do not arbitrarily delete the Connect offset topic or Debezium schema history topic.
- Have a snapshot/recovery plan when the log position no longer exists.
- Test worker and connector restarts before production.

### MySQL: Binlog Retention

If the connector stops for too long and MySQL purges the binlog containing the required read position, the connector cannot resume from the old log. Determine whether to re-snapshot or recover from backups/archives. Size binlog retention based on maximum expected outage, log generation rate, and backlog catch-up time.

### PostgreSQL: Replication Slots and WAL

A logical replication slot retains WAL needed by the consumer. If Debezium cannot read, WAL can accumulate and increase disk usage. Monitor slot lag, retained WAL, and disk headroom. Do not drop a slot to free disk space without assessing the impact; dropping a slot can lose the ability to resume from the old LSN and force a re-snapshot.

## 16. Security and Access Control

A Debezium connector needs permissions on both the source database and Kafka:

| System | Permissions to consider |
|---|---|
| MySQL | Read metadata/snapshots, replication client, and privileges required to read the binlog |
| PostgreSQL | Replication/logical decoding, `SELECT` on captured tables, publication/slot privileges per governance |
| Kafka | Write data topics, read/write Connect internal topics, access schema history topic if used |
| Kafka Connect REST | Authentication/authorization to create, update, pause, resume, or delete connectors |
| Secret manager | Read database and Kafka credentials at runtime |

Do not use a DBA/superuser account for the connector if a dedicated CDC account can be created. Separate the Kafka Connect worker principal from downstream application principals; grant ACLs scoped to topic prefixes and internal topics.

Connector configs may contain passwords or secrets. Use a `ConfigProvider`/secret manager, restrict REST API access, and avoid logging decrypted configurations. Anyone authorized to create/modify connectors can alter where a connector reads or writes data, making the Connect REST API a sensitive control plane.

## 17. Monitoring Debezium and Kafka Connect

Do not only monitor the `RUNNING` status. A connector can be running while falling far behind the database log.

Signals to monitor:

| Signal | Meaning |
|---|---|
| Connector/task state | Whether connectors and tasks are `RUNNING`, `PAUSED`, or `FAILED` |
| Source lag | Distance between database log position and connector read position |
| Snapshot progress | How many tables/rows are complete or whether the snapshot is stalling |
| Queue remaining capacity | Whether the connector's internal queue is filling up |
| Batch processing time | Whether the connector is processing slower than log generation |
| Error/retry count | Whether database, Kafka, schema, or converter errors are increasing |
| MySQL binlog age/retention | Whether the required log position still exists |
| PostgreSQL replication slot lag/WAL retained | Whether the slot is retaining too much WAL |
| Kafka topic throughput/partition lag | Whether events are being published and consumed downstream |
| Connect worker rebalance/restart | Whether tasks frequently move between workers or fail |

Debezium connectors typically emit JMX metrics; Kafka Connect also exposes a REST API to inspect connector/task status. Combine metrics from the database, Connect workers, Kafka brokers, and downstream consumers for end-to-end pipeline visibility.

## 18. Common Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Connector task `FAILED` on start | Wrong DB credentials, privileges, or CDC not enabled | Check worker logs and database config/permissions |
| Snapshot runs very slowly | Large tables, locks/isolation, DB load, or slow fetches | Evaluate snapshot mode, table scope, DB capacity, and snapshot duration |
| No change events seen | Wrong database/table include list or topic prefix | Verify connector config and created topics |
| Connector cannot resume after downtime | Binlog/WAL position purged or slot invalid | Evaluate re-snapshot/backup recovery per runbook |
| Duplicate events in Kafka topic | Connector restarted before source offset saved or downstream replay | Deduplicate by primary key/event ID and process idempotently |
| PostgreSQL disk growing continuously | Replication slot retaining WAL because connector is not consuming | Check slot lag, connector health, and disk headroom |
| Consumer not deleting rows on source delete | Consumer ignoring `op=d` or tombstones | Check envelope, SMT, and delete handling |
| Schema history error | Topic deleted, wrong ACLs, or incomplete history | Restore metadata per connector guide; avoid creating an empty replacement topic |
| Tasks restarting repeatedly | Transient errors, timeouts, worker instability, or invalid config | Classify exceptions, check Connect status/logs and dependencies |

When investigating, always record the connector name, task ID, database/table, source offset/LSN/binlog position, target topic, and timestamp. Never reset source offsets or drop replication slots just to force a connector into `RUNNING`; that can drop changes or trigger a full data snapshot.

## 19. Lab Exercise: Deploying MySQL CDC to Kafka

Create a lab environment with MySQL, Kafka KRaft, and distributed Kafka Connect with the Debezium MySQL plugin:

1. Enable binlog with `ROW` format and `FULL` row image; set a unique server ID.
2. Create an `inventory` database and an `orders` table with a primary key.
3. Create a Debezium user with minimal privileges for snapshots and replication.
4. Start a Kafka Connect worker with dedicated config, offset, and status internal topics.
5. Register the Debezium MySQL source connector with `initial` snapshot mode and a scoped table include list.
6. Check connector/task status and wait for the snapshot to finish.
7. Consume topic `fulfillment.inventory.orders` and observe snapshot events with `op=r`.
8. Insert a new order, update its status, and delete the row; observe `op=c/u/d` and tombstones if emitted.
9. Stop the worker, make several changes in MySQL, restart, and verify the connector resumes from the source offset.
10. Stop the connector long enough in the lab to observe source lag; do not purge the binlog without a recovery plan.
11. Use an idempotent consumer to build a projection by primary key and verify replays do not create duplicate rows.
12. Make a compatible schema change and verify consumers can read both old and new records.

You can extend the lab with a PostgreSQL logical replication slot to compare LSN tracking and WAL retention impact. Only perform fault injection in a lab environment.

## 20. Pre-Production Checklist for Debezium

- Determine whether row-level CDC or Outbox domain events fit downstream needs.
- Choose the right database connector and verify supported versions.
- Enable transaction logging/CDC in the proper format and configure sufficient retention.
- Create a dedicated database principal with least-privilege permissions.
- Select the snapshot mode and restrict captured schemas/tables.
- Grant Kafka ACLs for data topics, Connect internal topics, and schema history topics.
- Create Connect config/offset/status topics with replication and cleanup policies matching runtime requirements.
- For connectors using schema history, protect the topic and retain all required history.
- Set stable topic prefixes, keys, and partitioning suitable for ordering.
- Define schema compatibility, delete/tombstone semantics, and event envelopes.
- Design idempotent consumers and handle snapshots/replays.
- Monitor connectors/tasks, source lag, log retention, WAL/binlog, and Kafka throughput.
- Maintain runbooks for restarts, re-snapshotting, offset recovery, and expired log positions.
- Secure the Kafka Connect REST API and connector configuration secrets.

## 21. Common Misconceptions

- **Debezium is a Kafka broker:** Debezium is a CDC platform; with Kafka, its connectors typically run on Kafka Connect and write to brokers.
- **Debezium only polls tables:** many connectors read the database's transaction log or CDC mechanism.
- **Snapshots are newly occurring change events:** snapshots describe state that already existed at initialization, usually marked `op=r`.
- **Source offsets are the same as consumer group offsets:** source offsets are stored by Kafka Connect; consumer group offsets are managed by downstream consumers.
- **Schema history topics contain row data:** schema history is for the connector to interpret logs/schemas; data topics contain change events.
- **Each database transaction becomes a single Kafka record:** one transaction can produce multiple records, potentially across multiple topics/partitions.
- **CDC events are always domain events:** row changes reflect data; domain events require clear business semantics.
- **Delete events and tombstones are identical:** delete envelopes carry `op=d`; tombstones have a key and a `null` value.
- **Connector `RUNNING` means zero lag:** tasks can be running while trailing far behind the source log.
- **Restarts can always resume:** log positions may have been purged; PostgreSQL slots/WAL or MySQL binlog retention must be monitored.
- **Debezium guarantees end-to-end zero duplicates:** restarts/recovery can re-emit records; consumers need idempotency.
- **Deleting Connect offsets/schema history is a quick reset:** it can trigger re-snapshots, lose progress, or break decoding of older logs.

Debezium bridges database transaction logs and Kafka event streams. Kafka Connect provides the runtime managing connectors/tasks, configurations, and source offsets; Debezium reads snapshots and change logs, normalizes them into change events, and writes them to topics. To operate the pipeline reliably, manage log retention, schema history, deletes/tombstones, keys/ordering, access control, and replayability. For business integration, choose row-level CDC or Transactional Outbox based on the event semantics downstream actually requires.
