# Standalone Mode and Distributed Mode

## Objectives

Kafka Connect has two ways to deploy workers: standalone and distributed. Both run source connectors to bring data from external systems into Kafka, or sink connectors to move data from Kafka to destination systems. The biggest differences lie in how workers manage offsets, store configurations, distribute tasks, and recover when a process fails.

Standalone fits learning, testing connectors, or a simple data collection process. Distributed fits production when you need multiple workers, automatic task distribution, and continued operation when one worker fails. Choosing the wrong mode can introduce a single point of failure, duplicate processing, or loss of reading position upon restart.

This lesson explains the architecture of both modes, worker configurations, internal topics, the REST API, scaling, and the migration procedure.

After this lesson, you will be able to:

- Distinguish between worker, connector, and task.
- Describe how standalone and distributed store state and offsets.
- Configure and start each mode.
- Design internal topics for a distributed cluster.
- Manage connectors via the REST API and check task status.
- Scale workers, deploy plugins consistently, and handle rebalances.
- Choose a mode based on availability, throughput, and operational requirements.

## 1. What components make up Kafka Connect?

Kafka Connect is a data integration framework that runs independently of ordinary producer/consumer applications. A Connect worker is a JVM process running the framework runtime and executing connector tasks.

| Component | Role |
|---|---|
| Worker | Kafka Connect process; loads plugins, receives configs, and manages connector/task lifecycles |
| Connector | Component defining how to connect to a source or destination system, creating and managing tasks |
| Task | Actual unit of work; reads data from a source or writes data to a sink |
| Converter | Translates between the Kafka Connect data model and bytes written to/read from Kafka |
| Transformation (SMT) | Lightweight per-record transformation such as renaming fields, adding metadata, or routing topics |
| Plugin | Package containing connectors, converters, transformations, or extensions |
| Offset | Progress position of a source or sink connector to resume after a restart |

For example, a source connector reads the `orders` table from a database. The connector can split the work into multiple tasks, each reading a set of tables or a data range. Tasks emit records into Kafka topics. A sink connector performs the reverse: reading topics and writing records to a database, search engine, or object storage.

`tasks.max` is the maximum number of tasks a connector is allowed to create. A connector may create fewer because parallelism depends on the plugin, partition count, table count, or source splitting. Increasing `tasks.max` does not guarantee a proportional increase in throughput.

## 2. Standalone mode

In standalone mode, all work of a Connect worker runs inside a single process. The worker can run one or more connectors; tasks execute on threads within the same process.

```mermaid
flowchart TD
    A[connect-standalone process] --> B[Worker runtime]
    B --> C[Source connector]
    B --> D[Sink connector]
    C --> E[Source task 0]
    C --> F[Source task 1]
    D --> G[Sink task 0]
    E --> H[Kafka cluster]
    F --> H
    H --> G
    B --> I[Local offset file]
```

Characteristics:

- Starts a single process using `connect-standalone.sh`.
- Worker configuration is passed via a properties file.
- One or more connector configuration files can be passed at startup; those connectors run together in that process.
- Connectors can also be created via the REST API after the worker has started.
- Source connectors store offsets in a local file declared by `offset.storage.file.filename`.
- There is no mechanism to automatically distribute tasks across multiple standalone workers.
- If the process or host stops, all connectors/tasks in that process stop.

Standalone has no Connect-cluster-level fault tolerance. You can restart the worker and resume if the offset file remains intact, but no other worker automatically takes over tasks while the primary process is down.

### 2.1. Offset file

Example:

```properties
bootstrap.servers=localhost:9092
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
plugin.path=/opt/kafka/plugins
offset.storage.file.filename=/var/lib/kafka-connect/standalone.offsets
offset.flush.interval.ms=10000
```

`offset.storage.file.filename` is where source connector offsets are stored in standalone mode. The directory containing the file must exist, be writable, and reside on persistent storage if you need to resume after a machine or container replacement.

This file does not store every offset in Connect. Sink connectors consume Kafka using a consumer group; sink reading progress is stored by Kafka in consumer group offsets on the brokers. When investigating or backing up standalone, distinguish the source offset file from sink consumer offsets.

Do not configure the same offset file for multiple concurrently running standalone workers. Each standalone process manages its own state; they do not join a Connect cluster to coordinate tasks.

If the offset file is deleted or lost, the source connector may re-read from the initial position or a default position decided by the plugin. The consequence can be replaying data and creating duplicates downstream. Exact behavior depends on the connector and how it defines source partitions/offsets.

### 2.2. Starting standalone

Command:

```bash
bin/connect-standalone.sh config/connect-standalone.properties config/orders-source.properties
```

The worker config is the first argument; subsequent files are connector configs. Multiple connector files can be passed:

```bash
bin/connect-standalone.sh config/connect-standalone.properties config/orders-source.properties config/orders-sink.properties
```

Example source connector file:

```properties
name=local-file-source
connector.class=org.apache.kafka.connect.file.FileStreamSourceConnector
tasks.max=1
file=/tmp/orders.txt
topic=connect-orders-demo
```

`FileStreamSourceConnector` is an example connector. In Kafka 4.1, this example plugin is not automatically included on the worker's default classpath or `plugin.path`. If using it for a lab, install the matching-version `connect-file` package and add its plugin directory to `plugin.path`. In production, use supported connectors for your actual source systems.

### 2.3. When to use standalone?

Standalone is suitable when:

- Learning Kafka Connect and testing a connector for the first time.
- Developing SMTs or testing converters locally.
- Running a small integration job where downtime during a host failure is acceptable.
- Needing a simple workflow without multi-worker coordination.

Do not treat running two standalone processes with identical configurations as a redundant cluster. They do not divide tasks among themselves, do not share offset files, and can concurrently read/write the same source if configured identically.

## 3. Distributed mode

In distributed mode, multiple Connect workers join the same cluster group. Workers share a `group.id` and point to the same internal topics to coordinate storing configurations, offsets, and status.

```mermaid
flowchart TD
    A[Kafka Connect cluster] --> B[Worker 1]
    A --> C[Worker 2]
    A --> D[Worker 3]
    B --> E[Connector tasks]
    C --> F[Connector tasks]
    D --> G[Connector tasks]
    E --> H[Kafka source/sink data]
    F --> H
    G --> H
    B --> I[Connect internal topics]
    C --> I
    D --> I
    I --> J[Config topic]
    I --> K[Offset topic]
    I --> L[Status topic]
```

Characteristics:

- Each worker is still a separate process, but workers in the same group form a Connect cluster.
- Connector configurations are managed centrally and stored in Kafka internal topics.
- Source connector offsets are stored in the offset storage topic.
- Connector/task statuses are written to the status storage topic.
- Connect automatically distributes connector tasks among workers and rebalances when membership or configs change.
- When a worker is lost, tasks are reassigned to surviving workers if the cluster has sufficient resources.
- Workers can be added or removed to scale execution capacity.

Distributed mode provides fault tolerance for task assignment and framework state. That does not mean every connector is exactly-once or that every failure in a source/destination system recovers automatically. Processing semantics still depend on the connector, offset handling, transactions, and external systems.

## 4. Three internal topics of distributed mode

A distributed cluster requires three internal topics. These topics hold critical metadata/state; never share them with business data topics.

| Internal topic | Data | Recommended config |
|---|---|---|
| `config.storage.topic` | Connector configs and task configs | One partition, high replication factor, `cleanup.policy=compact` |
| `offset.storage.topic` | Source connector offsets | Multiple partitions, high replication factor, `cleanup.policy=compact` |
| `status.storage.topic` | Connector and task status | Multiple partitions, high replication factor, `cleanup.policy=compact` |

Example topic names:

```text
connect-prod-configs
connect-prod-offsets
connect-prod-status
```

### 4.1. Config topic

The config topic must have exactly one partition because the entire Connect cluster requires a single consistent ordering for configuration updates.

Do not increase the partition count of the config topic after the cluster has used it. If the config topic has multiple partitions, the Connect cluster may error or fail to guarantee configuration recovery as designed.

### 4.2. Offset topic

The offset topic stores progress for source connectors. This topic typically has multiple partitions to distribute offset storage and access.

Kafka 4.1 defaults `offset.storage.partitions=25`; this is the default when a worker creates the topic, not a mandatory count for every cluster. Size it according to the number of connectors/tasks and offset update load. The partition count of the offset topic cannot be arbitrarily changed once the topic has been created and used.

### 4.3. Status topic

The status topic stores connector and task status. Kafka 4.1 defaults `status.storage.partitions=5`.

### 4.4. Replication and compaction

For production clusters with enough brokers, replication factor 3 is typically set for all three internal topics. The replication factor must not exceed the number of brokers eligible to host replicas.

Example pre-creating the topics before starting Connect:

```bash
bin/kafka-topics.sh --bootstrap-server broker1:9092 --create --topic connect-prod-configs --partitions 1 --replication-factor 3 --config cleanup.policy=compact

bin/kafka-topics.sh --bootstrap-server broker1:9092 --create --topic connect-prod-offsets --partitions 25 --replication-factor 3 --config cleanup.policy=compact

bin/kafka-topics.sh --bootstrap-server broker1:9092 --create --topic connect-prod-status --partitions 5 --replication-factor 3 --config cleanup.policy=compact
```

Pre-creating internal topics is recommended to control partition count, replication factor, and cleanup policy. If a worker auto-creates topics with unsuitable broker defaults, fixing them after the cluster is running can be complex and risky.

Do not delete, rename, or truncate internal topics while the cluster is in use. Losing the config topic can wipe connector configs; losing the offset topic can cause source connectors to lose their resume position and replay data; losing the status topic loses persisted state information.

## 5. Configuring a distributed worker

Example `connect-distributed.properties` file:

```properties
bootstrap.servers=broker1:9092,broker2:9092,broker3:9092

group.id=connect-prod

config.storage.topic=connect-prod-configs
config.storage.replication.factor=3

offset.storage.topic=connect-prod-offsets
offset.storage.partitions=25
offset.storage.replication.factor=3

status.storage.topic=connect-prod-status
status.storage.partitions=5
status.storage.replication.factor=3

key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false

plugin.path=/opt/kafka/plugins
offset.flush.interval.ms=60000

listeners=http://0.0.0.0:8083
```

All workers in the same Connect cluster must consistently configure:

- `group.id`.
- `bootstrap.servers` and security configurations to the Kafka cluster.
- Names of the three internal topics and related settings.
- Default converters or compatible override policies.
- Plugins and plugin versions required by the connectors.

`group.id` identifies the Connect cluster, not a business application's consumer group ID. If two independent Connect clusters use the same `group.id` and the same internal topics, they will join the same group and may share configs/tasks unexpectedly.

Start each worker with the same worker configuration:

```bash
bin/connect-distributed.sh config/connect-distributed.properties
```

Workers can run on different machines or containers. When a new worker joins, the cluster performs a rebalance to distribute tasks.

## 6. Comparing the two modes

| Criterion | Standalone | Distributed |
|---|---|---|
| Process | Single process for the worker | Multiple worker processes sharing a cluster group |
| Connector config | Properties/JSON file or REST API | REST API |
| Source offset storage | Local file via `offset.storage.file.filename` | Kafka offset storage topic |
| Connector config storage | Worker manages locally; no shared config topic | Kafka config storage topic |
| Task assignment | Within the same process | Connect cluster distributes tasks across workers |
| Rebalance | No cluster rebalance | Rebalances when workers/configs/tasks change |
| Worker failure | Connectors/tasks in the process stop | Tasks can be reassigned to surviving workers |
| Horizontal scaling | No coordinated scaling | Add workers to increase task capacity |
| High availability | No Connect-cluster-level HA | Tolerates worker loss while other workers and internal Kafka remain healthy |
| Operations | Simple, fits labs | Requires managing internal topics, REST endpoints, plugin parity, and rebalances |
| Exactly-once source support | No framework-level exactly-once source support | Can be enabled if connector supports it and cluster config satisfies requirements |

The REST API is available in both modes. The difference is that distributed mode uses the REST API as the shared management interface and for worker-to-worker communication; requests received by a follower can be forwarded to the leader worker.

## 7. REST API for managing connectors

The Connect REST API listens on HTTP port `8083` by default if `listeners` is not configured. Separate HTTP/HTTPS listeners can be configured. In production, restrict access to the REST API via network policies, firewalls, reverse proxies, or proper authentication/authorization; do not expose administrative endpoints to the public Internet.

### 7.1. Checking workers and plugins

```bash
curl http://localhost:8083/
curl http://localhost:8083/connectors
curl http://localhost:8083/connector-plugins
```

`GET /connector-plugins` only checks plugins on the worker handling the request. During a rolling upgrade or when plugin deployment is inconsistent, responses from different workers may differ.

### 7.2. Creating a connector

File `connector.json`:

```json
{
  "name": "orders-file-source",
  "config": {
    "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
    "tasks.max": "1",
    "file": "/tmp/orders.txt",
    "topic": "connect-orders-demo"
  }
}
```

Create the connector:

```bash
curl -X POST http://localhost:8083/connectors -H "Content-Type: application/json" --data-binary @connector.json
```

Standalone also supports creating connectors via REST after the worker starts. In distributed mode, connector configurations are managed through the REST API rather than passing connector files on the command line.

### 7.3. Checking status and config

```bash
curl http://localhost:8083/connectors/orders-file-source/config
curl http://localhost:8083/connectors/orders-file-source/status
curl http://localhost:8083/connectors/orders-file-source/tasks
```

The status response shows whether the connector/tasks are `RUNNING`, `FAILED`, `PAUSED`, or in a corresponding state; it may also report which worker is running the task and error details on failure.

### 7.4. Pause, resume, restart, and delete

```bash
# Pause connector and tasks
curl -X PUT http://localhost:8083/connectors/orders-file-source/pause

# Resume connector
curl -X PUT http://localhost:8083/connectors/orders-file-source/resume

# Restart connector and task instances
curl -X POST "http://localhost:8083/connectors/orders-file-source/restart?includeTasks=true&onlyFailed=true"

# Delete connector
curl -X DELETE http://localhost:8083/connectors/orders-file-source
```

`pause` keeps the resources held by tasks so they can resume quickly. `stop` halts tasks and releases resources; some offset management operations are only permitted when the connector is in the `stopped` state. Do not confuse `pause` with `stop`.

## 8. Task assignment and rebalance

In distributed mode, the connector determines how many tasks can be created; the worker cluster distributes those tasks among workers.

Example:

- Cluster has three workers.
- Connector has `tasks.max=6`.
- Connector actually creates four tasks.
- Four tasks are distributed across up to three workers; one worker may receive two tasks.

Worker count does not equal task count. If a connector creates only one task, adding more workers does not make that connector run more in parallel.

Rebalances can occur when:

- A new worker joins the cluster.
- A worker disconnects or stops.
- A connector is created, deleted, or has its config updated.
- A connector's task count changes.
- A worker is upgraded or restarted.

During a rebalance, tasks may stop on the old worker and start on a new worker. Recovery time depends on connector shutdown, flushing/committing offsets, source/destination connections, and the time it takes workers to rejoin the group.

### 8.1. Designing for safe rebalances

- Use an appropriate shutdown grace period so tasks flush data and commit progress.
- Ensure source connectors handle offsets properly before replaying records.
- Ensure sink connectors can reprocess records without creating duplicate side effects.
- Monitor rebalance counts and task restart times.
- Avoid rapid batch connector updates that cause unnecessary rebalances.
- Ensure workers have sufficient CPU, memory, network, and file descriptors for assigned tasks.

### 8.2. Exactly-once source support

Kafka Connect has framework-level exactly-once support for source connectors in distributed mode if the connector supports it and the cluster is configured appropriately. Standalone workers do not provide this exactly-once source mechanism.

This is not a universal exactly-once guarantee for every source/sink connector. You must verify connector support, enable the proper mode on the worker cluster, ensure complete ACL/transaction configurations, and confirm source system semantics. For sinks writing to databases or APIs, destination-side idempotency/transactions still need evaluation.

For new clusters using Kafka 4.1, worker configuration can enable this support with:

```properties
exactly.once.source.support=enabled
```

All workers in the cluster must be configured following Kafka and connector procedures; do not enable it just to get an "exactly-once" label if the plugin does not support it.

## 9. Plugin deployment in a distributed cluster

Plugins include connectors, converters, and transformations. Workers locate plugins via `plugin.path` and the classpath.

Example:

```properties
plugin.path=/opt/kafka/plugins,/opt/company/connectors
```

Directories in `plugin.path` should contain JARs and dependencies in the layout supported by the Connect plugin scanner. Placing each plugin in its own subdirectory reduces dependency conflicts between connectors.

In a distributed cluster:

- Install the same connector plugins on all workers that can receive tasks.
- Use consistent plugin versions across workers.
- Synchronize dependencies and converter/SMT configurations.
- After adding JARs, restart workers so plugins are discovered.
- Inspect the plugin list on each worker, especially after a rolling upgrade.

If worker A has the connector plugin but worker B does not, tasks may run on A and fail when rebalanced to B. Therefore, plugin parity is an operational requirement of a distributed cluster.

Do not copy a different version of a JAR set onto individual workers while connectors are running without a rolling upgrade plan. Version mismatches can cause classloading errors, serialization failures, or behavioral differences between tasks.

## 10. Converters and connector configuration

Converters are configured at the worker level and can be overridden at the connector level:

```properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
```

Converters determine how the Kafka Connect data model is translated into bytes in Kafka. They are decoupled from the connector: the same connector can use JSON, Avro, or Protobuf depending on the installed converter/plugin.

Common connector configs:

| Property | Meaning |
|---|---|
| `name` | Unique name of the connector |
| `connector.class` | Class or alias of the plugin |
| `tasks.max` | Maximum number of tasks the connector may create |
| `key.converter` | Override for the key converter |
| `value.converter` | Override for the value converter |
| `topics` | Source topics read by a sink connector |
| `topics.regex` | Regex selecting topics for a sink connector |

Remaining properties depend on the specific connector. Always inspect the plugin config definition and use the validate API before creating a connector:

```bash
curl -X PUT "http://localhost:8083/connector-plugins/org.apache.kafka.connect.file.FileStreamSourceConnector/config/validate" -H "Content-Type: application/json" --data-binary @connector-config-only.json
```

The validation API catches misspelled property names, missing required configs, and invalid values before tasks launch.

## 11. Security and operating the REST endpoint

Workers connect to Kafka to manage internal topics, source producers, and sink consumers. On secured clusters, SSL/SASL settings may need to apply separately to:

- Worker management/internal topic connections.
- Producers used by source tasks.
- Consumers used by sink tasks.

Do not assume a single client configuration automatically applies to every connection if workers or connectors use separate prefixes/overrides. Grant least-privilege ACLs for internal topics, business topics, and connector resources.

The Connect management REST API must be protected:

- Only allow administrative networks or trusted service accounts to access it.
- Use HTTPS when traversing untrusted networks.
- Place authentication/authorization at a proxy or extension appropriate to the deployment.
- Do not put passwords, tokens, or private keys in connector configs stored in unprotected locations.
- Use a `ConfigProvider`/secret store to reference secrets outside config files whenever possible.
- Audit connector config changes, restarts, pauses, and offset management operations.

In distributed mode, the REST API is also used for worker-to-worker communication. The configured advertised host/port/listener must be an address reachable by other workers, especially when running in containers, Kubernetes, or behind a load balancer.

## 12. Monitoring and troubleshooting

Monitor at least the following groups:

| Group | Metrics/status to observe |
|---|---|
| Worker | Worker alive, JVM heap/GC, CPU, memory, thread pool, REST request failures |
| Connector | `RUNNING`/`FAILED`/`PAUSED`, connector restarts, config validation errors |
| Task | Count of `RUNNING`/`FAILED` tasks, task assignment, task startup/shutdown time |
| Source | Poll rate, records produced, source offset commit failures, source lag if provided by connector |
| Sink | Records read, records sent, batch latency, sink retries/failures, consumer lag |
| Rebalance | Rebalance count, rebalance duration, task recovery time |
| Internal topics | Topic availability, ISR, under-replicated partitions, disk usage |
| Error handling | Retry count, skipped records, DLQ/DLT throughput, and DLQ publish failures |

Exact JMX metric names depend on the Kafka version and connector. Use the metric reference for your deployed version and plugin vendor; do not create alerts based on a single metric name assumed to exist across all connectors.

### 12.1. Worker fails to start

Check:

1. Is `bootstrap.servers` reachable?
2. Do the internal topics exist with the right names, partition counts, replication, and cleanup policies?
3. Are `group.id` and internal topic configs consistent across all workers?
4. Does the worker have read/write permissions on the internal topics?
5. Does `plugin.path` exist and contain valid plugins?
6. Are there classloading errors or dependency conflicts?

### 12.2. Connector is in FAILED state

Check:

1. `GET /connectors/{name}/status` and the state of each task.
2. Error trace in the worker logs.
3. Are the plugin class and config correct?
4. Are credentials, ACLs, network, and source/sink endpoints valid?
5. Can the converters, schemas, and SMTs process the records?
6. Does the source/sink system have rate limits or transaction timeouts?

Do not restart repeatedly before understanding the root cause; restarting only clears temporary symptoms if the config or data remains broken.

### 12.3. Tasks not distributed or throughput not increasing

- Check how many tasks the connector actually created.
- Check `tasks.max` and the plugin's parallelism capability.
- Check that workers have matching plugin versions.
- Check worker capacity and task assignments.
- Check source partition/table splits or sink topic partitions.
- Check bottlenecks in the database, API, network, or Kafka brokers.

### 12.4. Duplicates or missing data after restart

- Check the offset file if running standalone.
- Check the offset storage topic and rebalance state if running distributed.
- Check when offsets are flushed/committed relative to when data is written.
- Check whether the source connector can replay records when offsets have not yet been committed.
- Check whether the sink is idempotent or upserts by key.
- Reconcile source coordinates, event IDs, and sink transaction logs.

## 13. Migrating from standalone to distributed

Changing modes is not just switching `connect-standalone.sh` to `connect-distributed.sh`. Offset storage changes from a local file to a Kafka offset topic; connector configurations also move to centralized management.

The migration needs a plan:

1. Inventory current connectors, plugins, plugin versions, and configurations.
2. Stop the standalone worker in a controlled manner so two processes are not processing the same source/destination concurrently.
3. Back up the offset file and connector configs; record relevant source positions and sink group offsets.
4. Create distributed internal topics with the right partitions, replication, and compaction.
5. Install identical plugins/dependencies on all distributed workers.
6. Configure `group.id`, internal topics, security, converters, and REST listeners.
7. Decide how to initialize offsets for each connector. Do not assume the standalone offset file is automatically imported into the distributed offset topic.
8. If the plugin provides an offset migration tool/API, follow the plugin documentation. Otherwise, determine the new starting position and assess replay/duplicate impact.
9. Create connectors via the REST API, start them in a controlled window, and monitor status.
10. Reconcile record counts, source positions, sink data, and duplicates before completing migration.

Do not run the old standalone worker and new distributed cluster concurrently against the same source partition or sink target unless the connector and business logic have explicit fencing/ownership mechanisms. Otherwise, both may read or write duplicates.

## 14. Choosing a mode by requirement

| Need | Choice |
|---|---|
| Learning Kafka Connect on a laptop | Standalone |
| Testing plugins/SMTs/converters | Standalone |
| A simple job where stopping on host failure is acceptable | Standalone |
| Multiple production connectors needing centralized management | Distributed |
| Need automatic task distribution across multiple workers | Distributed |
| Need task recovery when a worker fails | Distributed |
| Need to scale workers with load | Distributed |
| Need framework-level exactly-once source support | Distributed and connector must support it |

Distributed mode requires operating internal topics, worker membership, plugin parity, REST networking, and monitoring. In return, it provides better scalability and task recovery than standalone.

## 15. Hands-on labs and self-check

### Lab A — Running standalone

1. Prepare a local Kafka broker.
2. Create `connect-standalone.properties` with `bootstrap.servers`, converters, `plugin.path`, and `offset.storage.file.filename`.
3. Install the connector plugin used in the lab.
4. Create connector properties for a source connector.
5. Start using `connect-standalone.sh`.
6. Check the topic receiving records and observe the offset file being created/updated.
7. Stop the worker, restart it, and observe the connector resuming from the stored offset.

### Lab B — Running a distributed cluster

1. Prepare a lab Kafka cluster with enough brokers for the chosen replication factor.
2. Create a single-partition config topic, a multi-partition offset topic, and a multi-partition status topic; set `cleanup.policy=compact`.
3. Create `connect-distributed.properties` with `group.id` and internal topic names.
4. Start two workers using the same configuration.
5. Check the REST endpoint and plugin list.
6. Create a connector via `POST /connectors`.
7. Inspect connector status and task assignments.
8. Start a third worker and observe the rebalance.
9. Stop one worker and verify tasks are redistributed.

### Lab C — Comparing failure recovery

1. Run the same connector in the standalone and distributed labs.
2. Record the source position and number of emitted records.
3. Abruptly stop the standalone process and restart it.
4. Stop one distributed worker while the others stay alive.
5. Compare recovery time, task reassignment, and duplicates.
6. Explain why distributed mode does not automatically guarantee exactly-once for every connector.

### Self-check questions

1. How do worker, connector, and task differ?
2. Where does standalone store source offsets?
3. Why do multiple standalone workers not automatically form a Connect cluster?
4. What three internal topics does distributed mode use?
5. Why should the config storage topic have only one partition?
6. Why does the offset storage topic need compaction?
7. What does `group.id` identify, and why must it be consistent across workers?
8. Does `tasks.max` guarantee the connector creates that exact number of tasks?
9. Is the REST API supported in standalone mode?
10. Why must plugins be identical across all distributed workers?
11. Does exactly-once source support apply to standalone?
12. Why does migrating from standalone to distributed require a separate offset plan?

## Conclusion

Standalone mode runs all connector tasks in a single process and saves source offsets to a local file, fitting labs or simple integrations. Distributed mode uses multiple workers sharing a `group.id`, stores configs/offsets/statuses in three Kafka internal topics, and automatically redistributes tasks when the cluster changes. When deploying distributed mode in production, create internal topics with proper partitions, replication, and compaction; synchronize plugins/configs across all workers; secure the REST API; and monitor rebalances and task statuses. Choose a mode based on availability, scaling, and operational requirements, and plan offsets carefully when migrating.

## References

- [Apache Kafka 4.1 — Kafka Connect User Guide](https://kafka.apache.org/41/kafka-connect/user-guide/)
- [Apache Kafka 4.1 — Kafka Connect Configs](https://kafka.apache.org/41/configuration/kafka-connect-configs/)
- [Apache Kafka 4.1 — Kafka Connect REST API](https://kafka.apache.org/41/kafka-connect/user-guide/#rest-api)
- [Apache Kafka 4.1 — Kafka Connect Monitoring](https://kafka.apache.org/41/operations/monitoring/)
