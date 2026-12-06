# Retries, Error Tolerance, and Dead-Letter Queues by Connector Type

Kafka Connect moves data through a pipeline consisting of connector tasks, converters, Single Message Transforms (SMTs), and Kafka clients. Errors can occur at many different points. A JSON parsing error in a converter differs from a database connection error in JDBC Sink, and both differ from an exception when a source task calls `poll()`.

Therefore, do not enable retries or error tolerance using a single uniform formula for every connector. Identify the connector type, the stage where the error occurs, the plugin's retry capabilities, and the consequences of skipping a record.

Kafka Connect provides shared settings such as **errors.tolerance**, **errors.retry.timeout**, **errors.retry.delay.max.ms**, **errors.log.enable**, and a dead-letter queue (DLQ). Connector plugins may add their own retry mechanisms. These mechanisms have different scopes: framework retries do not replace connector retries, a DLQ does not automatically fix data, and source connectors do not follow the same error path as sink connectors.

## 1. The pipeline and potential failure points

Kafka Connect has two main connector types:

- **Source connector:** reads data from an external system and writes records into Kafka.
- **Sink connector:** reads records from Kafka and writes data to an external system.

Conceptual pipeline:

~~~mermaid
flowchart LR
    subgraph SOURCE["Source connector"]
        A["External system"] --> B["SourceTask.poll()"]
        B --> C["SMT"]
        C --> D["Converter"]
        D --> E["Kafka topic"]
    end
    subgraph SINK["Sink connector"]
        F["Kafka topic"] --> G["Converter"]
        G --> H["SMT"]
        H --> I["SinkTask.put()"]
        I --> J["External system"]
        H -. "Failed record" .-> K["DLQ"]
    end
~~~

Key failure points:

| Stage | Source connector | Sink connector |
|---|---|---|
| External connection | Failure opening connection or reading source | Failure opening connection or writing destination |
| Task poll/put | `SourceTask.poll()` cannot read data | `SinkTask.put()` cannot write batch/record |
| Converter | Converting `SourceRecord` to Kafka record fails | Deserializing Kafka bytes into Connect data fails |
| SMT | Transforming `SourceRecord` fails | Transforming `SinkRecord` fails |
| Kafka I/O | Producing record into Kafka fails | Consuming records from Kafka or committing offsets fails |

The same exception class can carry different meanings depending on stage. For example, a database call timeout may be retriable, whereas an incompatible schema error usually requires fixing the contract or data.

### 1.1. Record-level errors vs. task-level errors

Distinguish between:

- **Record-level error:** a specific record cannot be deserialized, converted, or transformed by an SMT.
- **Batch/task-level error:** a connector task cannot read the source, write a batch, or maintain a connection.
- **Configuration/plugin error:** missing credentials, missing plugin class, bad config, or incompatible dependencies.
- **Infrastructure error:** broker, network, database, or object storage outage.

Framework error handling can handle certain errors in the record pipeline. It does not turn every task error or configuration error into an individual record routed to a DLQ.

For example, a `SinkTask` writes a batch of 200 records and the database returns a transaction error. The connector may retry the entire batch because it has not isolated which record caused the error. If the plugin throws a task-level exception, Connect may retry or mark the task `FAILED` depending on exception type and plugin implementation. Do not assume a DLQ can always isolate a single bad row out of a batch.

## 2. Source connectors and sink connectors have different error paths

### 2.1. Source connector

A source connector reads from a database, filesystem, API, or other system and constructs `SourceRecord` instances.

Processing flow:

~~~text
External source
    |
    v
SourceTask.poll()
    |
    v
SourceRecord
    |
    v
SMT
    |
    v
Key/value/header converter
    |
    v
Kafka producer
    |
    v
Kafka topic
~~~

Example with JDBC Source:

- Database unreachable: source read error or task error.
- Query timeout: connector may retry per plugin config or throw `RetriableException`.
- `SourceRecord` has a field incompatible with converter: converter error.
- SMT accesses a missing field: transformation error.
- Kafka broker unavailable: Kafka publish error, not a source data error.

**errors.tolerance** can apply to framework-managed record stages such as converters and SMTs. If a source record is skipped due to errors in these stages, that data may never be emitted to Kafka. This behavior must be explicitly monitored and accepted.

Kafka Connect's built-in dead-letter queue is designed for sink connectors. Do not configure **errors.deadletterqueue.topic.name** assuming a source connector will automatically route failing `SourceRecord`s to a DLQ. For source connectors, review the plugin's own retry/error handling capabilities, logs, source-side quarantine, or an application-built error flow.

Errors inside **SourceTask.poll()** happen before the worker receives a concrete record to route to a DLQ. The connector must manage re-reading, checkpointing, and source offsets so data is not lost.

### 2.2. Sink connector

A sink connector reads records from Kafka, converts them, applies SMTs, and sends data to a destination system.

~~~text
Kafka topic
    |
    v
Consumer fetch
    |
    v
Key/value/header converter
    |
    v
SMT
    |
    v
SinkRecord
    |
    v
SinkTask.put()
    |
    v
External destination
~~~

Example with JDBC Sink:

- JSON/Avro fails to deserialize: converter error.
- SMT fails to cast a field type: transformation error.
- Target column does not exist: may be a schema error or a plugin database write error.
- Database temporarily unavailable: connection/destination write error.
- Unique constraint violation: may be conflicting data or an operation needing idempotency.

Kafka Connect supports a DLQ for sink processing errors that the framework can identify and report per record. However, if a connector throws an error while writing a batch inside **put()**, retry or tolerance behavior depends on how the plugin is implemented and how errors are reported. A batch failure is not necessarily classified as a single failed record.

Therefore, check the specific connector's documentation and test actual error scenarios before relying on a DLQ to isolate every destination write error.

## 3. Classify errors before choosing retries

Not every error should be retried.

| Error group | Examples | Typical appropriate handling |
|---|---|---|
| Transient errors | Network timeout, connection reset, HTTP 503 | Bounded retries with backoff |
| Rate limits | HTTP 429, API quota | Retry per `Retry-After` or backoff with jitter |
| Data errors | Malformed JSON, missing required field | Quarantine/DLQ if sink record; fix data before replay |
| Schema errors | Schema ID missing in Schema Registry, incompatible schema | Check schema and rollout; retry only if registry error is transient |
| Business errors | Destination state forbids transition | Business policy, quarantine, or compensation |
| Configuration errors | Bad credentials, missing ACLs, wrong endpoint | Fix configuration; infinite retries will not resolve |
| Plugin errors | Incompatible connector class or dependency | Fix installation/plugin version |
| Source errors | Query or snapshot cannot execute | Use plugin's retry/checkpoint mechanisms |

A practical rule of thumb:

- Retry when the root cause is likely to clear after a short period.
- Use DLQ/quarantine when a specific record cannot be processed automatically but must be preserved for investigation.
- Stop the task and alert when configuration or infrastructure causes every record to fail.
- Never skip errors if those records are essential to business integrity.

## 4. Kafka Connect error tolerance

Kafka Connect provides **errors.tolerance** to control how the framework reacts to errors within its error-handling scope.

Two common values:

| Value | Behavior |
|---|---|
| `none` | Zero tolerance for errors; unrecovered errors can fail the task |
| `all` | Skips errors after applying configured retry/error reporting policies |

The default is **none**.

**errors.tolerance=all** does not mean every connector error is repaired or every error goes to a DLQ. It applies only to stages the framework can handle under this mechanism. Task-level failures, configuration errors, or infrastructure failures can still stop the task.

### 4.1. When to use `none`?

Use **none** when:

- Every record matters and must not be skipped.
- Bad data must halt the pipeline for investigation.
- No DLQ or quarantine/replay workflow exists yet.
- The destination system requires strict integrity.
- Continuing past an error could create invalid state.

The benefit is that errors are quickly surfaced and never hidden. The trade-off is that a single bad record can halt task progress until handled.

### 4.2. When to use `all`?

Use **all** when:

- You have identified which error types may be skipped or quarantined.
- The sink connector has an actively operated and monitored DLQ.
- A data-fix and replay process is in place.
- The business allows the main flow to continue while bad records are handled separately.
- Impact on ordering and offsets is understood.

Never enable **all** mechanically. Without a DLQ and proper logging, records may be silently dropped without operations noticing.

## 5. Framework retries: `errors.retry.timeout`

**errors.retry.timeout** defines the maximum total duration the framework keeps retrying an error within its error-handling scope before applying tolerance/recovery.

Guidelines:

- A value of **0** means do not wait/retry under this mechanism.
- A positive value bounds the retry duration.
- Some Kafka Connect versions support **-1** for infinite retries; check your version and weigh carefully before using.
- Exhausting the retry timeout does not mean data was repaired; the framework falls through to **errors.tolerance** and configured error reporters.

Example bounded configuration:

~~~properties
errors.retry.timeout=60000
errors.retry.delay.max.ms=10000
~~~

In this example, the framework may retry supported errors for up to roughly 60 seconds. Wait intervals between retries grow progressively but are capped by **errors.retry.delay.max.ms**.

Do not confuse this property with plugin-specific retries. A JDBC Sink may have its own **max.retries** for database operations. The two mechanisms operate at different layers.

### 5.1. Backoff and retry limits

Continuous immediate retries can worsen overload on a struggling system. Backoff introduces waits between attempts.

Illustrative example:

~~~text
Attempt 1: failed
    wait 500 ms
Attempt 2: failed
    wait 1 second
Attempt 3: failed
    wait 2 seconds
Attempt 4: failed
    wait 4 seconds
...
Not exceeding errors.retry.delay.max.ms
~~~

Exact timings depend on implementation and version. Do not rely on the sketch above to calculate the exact retry schedule of a connector.

### 5.2. Infinite retries can build backlogs

If an error persists under infinite retries:

- The sink task may hold onto unprocessed records/batches.
- Consumer lag rises.
- Partitions stall at uncommitted progress.
- Subsequent records on the same partition may be blocked from reaching destination writes.
- Kafka storage and downstream systems endure prolonged pressure.
- A permanent configuration mistake may prevent the pipeline from ever recovering.

Consider infinite retries only with alerting, resource caps, and an outage runbook. For permanent data errors, infinite retries only delay discovering the root cause.

## 6. Connector-plugin-specific retries

Connector plugins understand their source/destination systems and often provide their own retry configs. These properties are not standardized across connectors.

For example, JDBC Sink may offer:

~~~properties
max.retries=10
retry.backoff.ms=3000
~~~

These illustrative properties control retry attempts and wait intervals for certain database operations in JDBC Sink's implementation. Names, defaults, and scopes vary by connector version.

Key distinctions:

| Mechanism | Owner | Scope |
|---|---|---|
| `errors.retry.timeout` | Kafka Connect framework | Errors at framework-managed record stages |
| `errors.retry.delay.max.ms` | Kafka Connect framework | Cap on framework retry delay |
| `max.retries` | Connector plugin if supported | Connector-specific operations |
| `retry.backoff.ms` | Connector plugin if supported | Plugin retry wait interval |
| Task restart policy | Connect worker/cluster | Restarting tasks after task failure |

Not every connector has **max.retries** or **retry.backoff.ms**. Read the exact plugin and version docs before adding settings to connector JSON.

### 6.1. JDBC Sink configuration example

An illustrative configuration:

~~~json
{
  "name": "orders-jdbc-sink",
  "config": {
    "connector.class": "io.confluent.connect.jdbc.JdbcSinkConnector",
    "tasks.max": "2",
    "topics": "orders",
    "connection.url": "jdbc:postgresql://db:5432/orders",
    "connection.user": "connect_user",
    "connection.password": "__DB_PASSWORD_FROM_SECRET_PROVIDER__",
    "insert.mode": "upsert",
    "pk.mode": "record_key",
    "pk.fields": "order_id",
    "max.retries": "10",
    "retry.backoff.ms": "3000",
    "errors.tolerance": "all",
    "errors.retry.timeout": "60000",
    "errors.retry.delay.max.ms": "10000",
    "errors.log.enable": "true",
    "errors.log.include.messages": "false",
    "errors.deadletterqueue.topic.name": "orders-jdbc-dlq",
    "errors.deadletterqueue.topic.replication.factor": "3",
    "errors.deadletterqueue.context.headers.enable": "true"
  }
}
~~~

This is a structural example, not a ready-to-paste config for every environment. Verify:

- Whether the connector plugin supports the listed JDBC properties.
- That converters and schemas match database column types.
- That `insert.mode`, `pk.mode`, and `pk.fields` match business keys; for instance, `pk.fields=order_id` assumes keys have a schema containing field `order_id`.
- That the DLQ topic exists or the worker has permission to create topics per policy.
- That workers have permission to write to the DLQ and operational consumers can read it.
- That DLQ partition count, replication factor, retention, and quotas are appropriate.
- That secret configuration avoids plaintext storage in connector configs or logs.

**errors.tolerance=all** should only be enabled after defining clearly which records may be quarantined and how replay works. If an error occurs inside the plugin's **put()**, verify via integration tests whether the plugin retries, the worker retries, or the task restarts; do not infer from an example that every database error automatically becomes a DLQ record.

## 7. Logging and observing errors

Kafka Connect can log errors via these properties:

~~~properties
errors.log.enable=true
errors.log.include.messages=false
~~~

- **errors.log.enable** enables error logging in supported pipeline stages.
- **errors.log.include.messages** controls whether record contents are included in error logs.

Avoid enabling `include.messages` broadly if records contain PII, tokens, payment details, or sensitive data. Logs may ship to centralized systems with different retention and access policies than Kafka.

Logging aids diagnosis but does not replace a DLQ. If records are skipped without proper logs or metrics, failures can go unnoticed.

### 7.1. Log details to trace

Collect:

- Connector name and task ID.
- Connector type: source or sink.
- Stage where the error occurred.
- Sanitized exception class and message.
- Topic, partition, and offset if the record already has Kafka metadata.
- Key or event ID per data policy.
- Retry attempt and elapsed time if available.
- Error timestamp.
- Task state and restart reason.

Never log credentials, sensitive payloads, or raw records unless genuinely necessary and properly access-controlled.

## 8. Kafka Connect Dead-Letter Queue

A DLQ is a dedicated topic to store sink records that cannot be processed through the normal pipeline but are permitted to be quarantined.

Basic configuration:

~~~properties
errors.tolerance=all
errors.deadletterqueue.topic.name=orders-dlq
errors.deadletterqueue.topic.replication.factor=3
errors.deadletterqueue.context.headers.enable=true
~~~

A DLQ is useful when certain records fail conversion or transformation, yet the sink pipeline must continue processing valid records.

A DLQ does not automatically:
- Fix payloads.
- Change schemas.
- Guarantee records will be replayed.
- Preserve ordering between the original topic and the DLQ.
- Replace backups or the source of truth.
- Resolve all task-level failures.

### 8.1. Configuring DLQ per sink connector

Example:

~~~properties
connector.class=io.confluent.connect.jdbc.JdbcSinkConnector
topics=orders
errors.tolerance=all
errors.deadletterqueue.topic.name=orders-jdbc-dlq
errors.deadletterqueue.context.headers.enable=true
errors.log.enable=true
errors.log.include.messages=false
~~~

DLQ topic names must be unique or follow clear conventions if multiple connectors publish errors. You can use separate DLQs per connector/domain for independent permissions, retention, and replay.

Avoid routing all connectors into a single shared DLQ unless metadata, quotas, and operational consumers are strong enough to classify errors cleanly.

### 8.2. Context headers

When **errors.deadletterqueue.context.headers.enable** is enabled, Connect can attach headers describing provenance and the error. Depending on version, headers may contain details such as:

- Connector/task that produced the error.
- Original topic, partition, and offset.
- Exception class and message.
- Processing stage or context.
- Metadata tied to the original record.

Exact header names and sets vary by version. Inspect actual DLQ records and your deployed version's docs rather than hard-coding internal header names.

Context headers help pinpoint the original record, yet can expose error details or sensitive metadata. Protect DLQ read permissions and logs like production data.

### 8.3. Keys and values in the DLQ

A DLQ typically preserves original record data in a form suited for investigation and replay, alongside error metadata in headers. If the error occurred during deserialization, the record may lack a converted Connect object; raw bytes must remain accessible.

DLQ consumers must be able to read using the right deserializer or handle raw bytes. Do not assume every DLQ record can be deserialized with the original topic's value converter.

### 8.4. Operate DLQ topics like production topics

Define explicit properties:

- Appropriate replication factor.
- Sufficient partitions for DLQ load.
- Retention long enough for investigation and replay.
- ACLs restricting read/write access.
- Quotas and alerts when backlog grows.
- Data deletion workflow per retention policy.
- Monitoring for DLQ producer failures.

If workers cannot publish to the DLQ due to ACLs, broker issues, or missing topics, recovery itself can fail and tasks continue failing. A DLQ is not immune to infrastructure outages.

## 9. Ordering and offsets when a record goes to the DLQ

When a failing record is quarantined and the sink continues with subsequent records, the source topic's consumer offset advances past that record per recovery policy.

Example:

~~~text
orders partition 0:
offset 100: order-1 -> written to database successfully
offset 101: order-2 -> converter error, sent to DLQ
offset 102: order-3 -> written to database successfully

orders-jdbc-dlq:
original record offset 101: order-2
~~~

The main sink has already processed offset 102 while `order-2` has not been written to the database. When replaying the DLQ later, `order-2` may be applied after `order-3`.

If records with the same key require strict order, skipping one record and continuing can yield invalid business state. Use event versions/sequences, idempotent upserts, or a holdback/stop policy depending on requirements.

### 9.1. A DLQ is not an ordered retry queue

A retry topic usually implies records will be retried after a delay. A DLQ indicates records have been quarantined out of automated processing under current policy.

Never blindly replay a DLQ back into the source topic. Verify:
- Has the root cause been fixed?
- Is the record still valid from a business standpoint?
- Have newer versions already been applied?
- Will replay cause duplicate side effects?
- Is compensation or state rebuilding required?

### 9.2. Idempotency before replay

Sink destinations should have idempotency keys or upserts by business key whenever possible. For example, JDBC Sink can use **insert.mode=upsert** with an appropriate primary key, though update semantics and version ordering still require evaluation.

If an older record is replayed after a newer record, a plain upsert can overwrite newer state. You may need conditional versioned updates or a replay service that checks current state.

## 10. Source connector: handling source read errors

For source connectors, data is fetched from external systems. Common scenarios:

| Error | Example | How to handle |
|---|---|---|
| Source connection | Database/API unavailable | Plugin retries, reconnect, and backoff |
| Query/read | Query timeout, invalid cursor | Tune query, timeout, or checkpoint |
| Snapshot | Snapshot overload or schema change | Use plugin snapshot/recovery policy |
| Source offset | Invalid or lost offset | Restore checkpoint per connector docs |
| SMT/converter | Wrong field type or transform failure | Framework tolerance/log; verify records before skipping |
| Kafka publish | Broker unavailable or authorization failure | Producer retries and task handling per worker/plugin |

**poll()** errors are not necessarily tied to a specific `SourceRecord`. When a source task cannot read data, there is no record to route to a sink-style DLQ. The connector must preserve source offsets/checkpoints accurately to re-read after recovery.

### 10.1. Never skip source errors just to keep tasks `RUNNING`

If a source connector skips a span of data due to query or parse errors, Kafka may never receive those records. Task `RUNNING` does not mean data is complete.

For critical data:
- Monitor source offsets and watermarks.
- Reconcile record counts between source and Kafka.
- Check snapshot/binlog/CDC positions.
- Use connector-native retries and recovery.
- Record failed source rows on the source side if supported by the plugin.
- Maintain a backfill procedure from the source system.

## 11. Connector-specific error handling

Each plugin has distinct semantics. Read configurations and documentation for the exact connector class and version.

| Connector type | Error examples | Mechanisms to inspect |
|---|---|---|
| JDBC Source | Database timeout, query failure | Connection retries, poll/query interval, source offsets |
| Debezium Source | Snapshot, schema, or log position failure | Snapshot/recovery policy, connector-specific error handling |
| JDBC Sink | Constraint violation, database unavailable | Plugin retries, batch semantics, Connect tolerance/DLQ |
| S3 Sink | Upload/multipart failure, schema/format issue | Upload retries, flush/rotation, task recovery, and DLQ stage |
| Elasticsearch Sink | Mapping conflict, cluster unavailable | Plugin retries, bulk response handling, DLQ behavior |
| HTTP Sink | Rate limits, timeouts, 4xx/5xx | Plugin retries, `Retry-After`, plugin dead-letter policy |

Do not generalize JDBC Sink settings to Debezium, S3, or Elasticsearch. One plugin may retry HTTP 429 on its own, while another fails the task immediately upon HTTP 400.

### 11.1. JDBC Sink: data errors vs. connection errors

Examples:

- Database down: transient error, retry with backoff.
- Unique constraint violation: may be a duplicate or business conflict; check whether upsert is appropriate.
- Missing column: schema/configuration error; retries will not help until schema is fixed.
- Null in a `NOT NULL` column: data error; needs quarantine or producer fix.
- Transaction deadlock: entire transaction may be retriable if supported by the connector.

For batches, one bad record can fail the entire batch. Check whether the connector supports batch splitting, per-record retries, or per-record error reporting.

### 11.2. Debezium Source: checkpoints and recovery

Debezium is a source connector reading database transaction logs or snapshots. On error, distinguish:

- Cannot connect to database.
- Snapshot failed.
- Invalid log position/offset.
- Unreadable schema history.
- SMT/converter cannot process emitted records.

Source offsets and schema history are critical recovery components. Do not reset offsets or delete schema history just to make a task restart without understanding the impact on CDC completeness.

### 11.3. S3 or object storage Sink

Upload errors can stem from network, credentials, bucket policies, multipart uploads, or format writers. Plugins may commit offsets only after files/objects are successfully written.

Consider:
- SDK and connector retries.
- Flush size/time.
- File rotation and partitioner.
- Partial upload cleanup.
- Object naming idempotency.
- Whether format errors route to DLQ per stage or fail the task.

## 12. Worker and connector configuration

Kafka Connect runs in standalone or distributed mode. Error-handling properties are often set in worker configuration, and some settings can be supplied/overridden per connector depending on version and deployment.

Illustrative worker config:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=connect-cluster
config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false

errors.tolerance=none
errors.retry.timeout=30000
errors.retry.delay.max.ms=5000
errors.log.enable=true
errors.log.include.messages=false
~~~

Worker configuration establishes a shared baseline. For each connector, check how your Kafka Connect version applies **errors.*** properties and connector-level overrides. Do not make **all** the cluster-wide default if connectors have differing integrity requirements.

You can run a strict worker baseline and enable tolerance/DLQ selectively for sink connectors that have runbooks. Exact property placement must follow your deployment model and version.

If the REST API rejects an **errors.*** property in connector config, configure it at the worker level per your Connect version. Acceptance of connector JSON does not prove the plugin supports every retry property; verify effective config and actual runtime behavior after deployment.

### 12.1. Verifying effective configuration

After creating or updating a connector, inspect config via the REST API:

~~~bash
curl -s http://connect-worker:8083/connectors/orders-jdbc-sink/config
~~~

Check status:

~~~bash
curl -s http://connect-worker:8083/connectors/orders-jdbc-sink/status
~~~

These endpoints are examples for the default REST API. Production environments may use TLS, authentication, reverse proxies, or different endpoints.

Do not check only `HTTP 200` when creating a connector. Verify task states, worker logs, the DLQ, and actual data at the destination.

## 13. Controlled DLQ replay workflow

A safe replay workflow:

1. Read the DLQ and aggregate by connector, stage, exception, and original topic.
2. Classify data errors, schema errors, infrastructure errors, and business errors.
3. Fix the root cause in producers, schemas, SMTs, or destination systems.
4. Verify whether records are still valid and not already applied.
5. Read original topic/partition/offset and event ID from headers.
6. Sort records by key and version if business logic requires ordering.
7. Test on staging or a small data subset.
8. Replay with rate limiting.
9. Monitor duplicates, task lag, and new errors.
10. Reconcile destination state after replay.
11. Delete/expire the DLQ only per approved retention and archival policies.

You can replay into the original topic or a dedicated recovery topic. If replaying into the original topic, replayed records get new offsets and will be processed after current events. Understand ordering and idempotency implications clearly.

## 14. Monitoring and alerting

Do not monitor only connector status `RUNNING`. Monitor progress, errors, and backlogs.

| Metric/signal | Meaning |
|---|---|
| Connector/task state | Whether tasks are `RUNNING`, `PAUSED`, or `FAILED` |
| Source record poll rate | Rate of reading from the source system |
| Source record write rate | Rate of writing records into Kafka |
| Sink record read rate | Rate of consumer reading records |
| Sink record send rate | Rate of writing records to destination |
| Consumer lag | Distance between read offset and log end offset |
| Retry count/latency | Frequency of transient errors and recovery duration |
| DLQ produce rate | Rate of quarantined records |
| DLQ topic lag/size | Backlog of unresolved errors |
| Task restart count | Whether tasks repeatedly crash/restart |
| Error stage distribution | Whether converter, SMT, connector, or Kafka I/O is failing |
| Source offset progress | Whether source checkpoints are advancing |

Exact metric names depend on Kafka Connect version, connector plugin, and metrics reporter. Combine JMX, Prometheus exporters, the REST API, and logs.

### 14.1. Recommended alerts

- Task `FAILED` or restarting repeatedly.
- Source offset stalled past threshold.
- Sink consumer lag steadily climbing.
- New records appearing in DLQ or backlog exceeding threshold.
- Retry duration exceeding SLA.
- Sudden spike in skipped record rate.
- DLQ producer failing to publish.
- Connector `RUNNING` yet throughput zero for an unusual period.

A `RUNNING` connector with **errors.tolerance=all** can still skip many records. Measure error/skip rates rather than looking solely at task state.

## 15. DLQ security and governance

A DLQ often holds unprocessable records and exception metadata. Contents may include sensitive data or internal system information.

Requirements:

- Write ACLs for Connect workers on the DLQ topic.
- Read ACLs restricted to necessary operations/replay teams.
- TLS and authentication for producers/consumers.
- Encryption at rest per cluster policy.
- Clear retention and deletion policies.
- Avoid logging payloads unless needed.
- Never store credentials in plaintext connector configs.
- Mask or strip PII before sending to DLQ if required by policy.
- Audit every replay and record deletion operation.

Context headers can expose exception messages, hostnames, or source/destination metadata. Review before granting multiple teams access to the DLQ.

## 16. Runbook when connectors encounter errors

### Scenario A: Sink task `FAILED` due to database unavailable

1. Check database health, DNS, network, and credentials.
2. Determine whether the error is a transient timeout or authentication/configuration failure.
3. Check whether plugin retries and Connect error retries are active.
4. Monitor consumer lag and task restarts.
5. Restore the database.
6. Verify tasks return to `RUNNING` and sink throughput recovers.
7. Reconcile unwritten records and retried records.

Do not switch to **errors.tolerance=all** just to keep tasks showing `RUNNING` when the entire database is unavailable.

### Scenario B: Some records fail in the converter

1. Identify topic, partition, offset, and schema/format.
2. Check converter and Schema Registry.
3. Determine whether the failure stems from bad data or a transient registry issue.
4. For sink connectors, if policy permits, use a DLQ to quarantine the records.
5. Preserve raw bytes and original metadata.
6. Fix the producer/schema or data.
7. Replay after verifying idempotency and ordering.

### Scenario C: DLQ growing rapidly

1. Group errors by connector, stage, and exception.
2. Check the latest deployment or schema rollout.
3. Check the destination system and plugin version.
4. Determine whether errors affect many keys or a specific subset of records.
5. Pause or throttle the connector if skipping/replaying could corrupt data.
6. Fix the root cause.
7. Replay in small batches and reconcile.

### Scenario D: Source task stalled

1. Check task state and `SourceTask.poll()` logs.
2. Check source database/API and checkpoints.
3. Check source offset and snapshot/binlog position.
4. Distinguish `poll()` errors from post-poll SMT/converter errors.
5. Use connector-native recovery.
6. Reconcile source data with the topic after recovery.

## 17. Common anti-patterns

- **Enabling `errors.tolerance=all` on all workers:** data errors may be silently skipped on connectors that should fail fast.
- **Assuming every error goes to the DLQ:** task, poll, configuration, or infrastructure errors do not necessarily produce DLQ records.
- **Using infinite retries for data errors:** malformed records do not become valid over time.
- **Confusing framework retries with plugin retries:** the two layers have different scopes and limits.
- **Logging payloads in production:** risks leaking PII, tokens, or sensitive data.
- **Leaving the DLQ unmonitored:** failures get quarantined and never addressed.
- **Replaying the entire DLQ unchecked:** risks duplicates or out-of-order overwrites.
- **Assuming task `RUNNING` means zero data loss:** `tolerance=all` can allow records to be skipped.
- **Ignoring `SinkTask` batch semantics:** one bad write in a batch can cause the whole batch to retry or fail.
- **Sharing one DLQ across all connectors without access controls:** hard to operate and manage retention.
- **Resetting source offsets to fix a failing task:** can miss data or replay massive volumes.
- **Merely raising retry timeouts during prolonged errors:** configuration or credential failures are not solved by backoff.

## 18. Retry and DLQ decision matrix

| Error type | Source connector | Sink connector |
|---|---|---|
| External connection error | Plugin reconnect/retry; preserve source offset | Plugin write retry; monitor lag |
| Converter error | Framework tolerance/log; evaluate skip and backfill | Framework retry/log/DLQ if stage supported |
| SMT error | Framework tolerance/log; source record may be skipped | Framework tolerance/log/DLQ if stage supported |
| Business data error | Connector-native quarantine or separate error flow | DLQ if record-level failure is isolated |
| Task-level error | Task restart and source checkpoint | Plugin retry/task restart; do not assume record-level DLQ |
| Kafka broker error | Producer retry and task recovery | Consumer retry/reconnect and task recovery |
| Config/ACL error | Stop and fix configuration | Stop and fix configuration |

This matrix is directional guidance. Verify exact error stage, plugin behavior, and Kafka Connect version before finalizing policy.

## 19. Production checklist

| Item | Question |
|---|---|
| Connector type | Is this a source or sink connector? |
| Error stage | Does the error occur at poll, converter, SMT, put, or Kafka I/O? |
| Error class | Is it transient, data, business, configuration, or infrastructure? |
| Framework retry | Are `errors.retry.timeout` and delay bounded appropriately? |
| Plugin retry | Does the plugin have its own `max.retries`, backoff, or retry policy? |
| Tolerance | Is `errors.tolerance=all` genuinely necessary? |
| DLQ support | Do the connector type and stage support the built-in DLQ? |
| DLQ topic | Does the topic have suitable replication, partitions, retention, ACLs, and quotas? |
| Context headers | Are error metadata headers enabled and evaluated for information leakage? |
| Logging | Are errors logged without exposing sensitive payloads? |
| Ordering | Could skipping/DLQ let later events overtake failing events? |
| Idempotency | Can replay create duplicate side effects? |
| Monitoring | Are alerts configured for task state, lag, retries, and DLQ? |
| Replay | Are runbooks, rate limits, and reconciliation ready? |
| Recovery | Can source or sink offsets recover safely? |

## 20. Conclusion

Kafka Connect provides retries and error tolerance at the framework layer, while each connector adds its own behaviors. Source connectors must protect source reading and checkpointing; sink connectors must handle transformation and destination write errors. The built-in DLQ is primarily meant for sink connectors and handles only framework-identifiable record errors, without replacing task or plugin recovery mechanisms.

Distinguish **errors.retry.timeout** from connector retries, classify errors before choosing **errors.tolerance**, and enable **all** only when logs, a DLQ or quarantine, and a replay workflow are in place. A DLQ must be secured, monitored, and reconciled as part of any production data pipeline.

An effective strategy requires knowing exactly which stage fails, which component owns retries, which records may be skipped, which offsets advance, and how to recover data once the root cause is resolved.
