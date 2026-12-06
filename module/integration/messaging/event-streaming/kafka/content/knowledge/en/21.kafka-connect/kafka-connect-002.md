# Connector, Task, Worker, and Worker Group

Kafka Connect is a framework for moving data between Kafka and external systems such as databases, object storage, search engines, or other message brokers. Instead of writing a separate producer/consumer service for each integration, applications can use existing connector plugins, configure the source/destination, and let Kafka Connect manage the lifecycle, work distribution, offsets, and operational state.

To operate Kafka Connect properly, you must distinguish four concepts: a **connector** describes an integration job; a **task** executes a divisible portion of the work; a **worker** is the process running connectors and tasks; and a **worker group** is the group of workers coordinating in distributed mode. Understanding the relationships between them helps design parallelism, scale the cluster, and handle rebalances.

## 1. Overview architecture of Kafka Connect

An integration flow typically looks like:

- **Source connector:** reads data from an external system, converts it into Kafka records, and writes them to topics.
- **Sink connector:** reads Kafka records and writes data to a destination system.

For example, a source connector reads changes from a database and writes to `dbserver1.inventory.customers`; a sink connector reads the `orders` topic and writes orders to a search system or data warehouse.

```mermaid
flowchart LR
    DB[(Database)] --> SC[Source Connector]
    SC --> ST1[Source Task 0]
    SC --> ST2[Source Task 1]
    ST1 --> K[(Kafka topics)]
    ST2 --> K
    K --> SK[Sink Connector]
    SK --> KT1[Sink Task 0]
    SK --> KT2[Sink Task 1]
    KT1 --> DEST[(Destination system)]
    KT2 --> DEST
```

Connector and task are logical concepts in the framework. The worker is the execution process. One worker can run multiple tasks from multiple connectors; one connector can have multiple tasks distributed across multiple workers in distributed mode.

Kafka Connect does not automatically infer how to partition data for every system. The connector plugin decides how many tasks can be created, how each task reads/writes data, and how offsets are stored. Therefore, setting a large `tasks.max` does not guarantee the connector will actually run that many tasks.

## 2. Connector: defining the integration job

A connector is a plugin component implementing integration logic with a specific system. It takes configuration such as database address, table names, topics, authentication credentials, filters, or sync strategy.

Conceptual example of a source connector configuration:

```json
{
  "name": "inventory-jdbc-source",
  "config": {
    "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
    "connection.url": "jdbc:postgresql://db:5432/inventory",
    "connection.user": "connect_reader",
    "connection.password": "${file:/opt/connect/secrets.properties:db.password}",
    "mode": "timestamp+incrementing",
    "timestamp.column.name": "updated_at",
    "incrementing.column.name": "id",
    "topic.prefix": "inventory-",
    "tasks.max": "2"
  }
}
```

This is an illustrative example for the JDBC source connector; property names, task splitting capabilities, and secret management depend on the specific plugin and version. Never place plaintext passwords in configurations sent over the REST API or stored in committed files. Use an appropriate `ConfigProvider`/secret store and restrict secret read permissions to the worker.

A connector has these core responsibilities:

- Validate and check the integration configuration.
- Discover or identify the data sources/destinations to process.
- Generate a list of task configurations based on its ability to divide work.
- Track the lifecycle and state of the connector.
- Provide the information needed for the framework to start, stop, or restart tasks.

The connector is where the job is described at a high level. In distributed mode, the framework can instantiate the connector instance on one worker and distribute the tasks created by the connector across workers in the same cluster.

## 3. Task: unit of execution and parallel scaling

A task is the unit of actual work execution. The connector generates task configurations; Kafka Connect launches and manages those tasks. Each task runs inside one worker process at a time.

For a source connector, a task typically reads part of the source data and emits `SourceRecord` instances into Kafka. For a sink connector, a task receives a portion of records from topics and writes them to the destination system.

For example, a sink connector reads a topic with 12 partitions. If the plugin supports partition-based splitting, the connector can create multiple tasks to process in parallel. Each task receives a subset of partition assignments. However, the actual number of tasks depends on the connector's algorithm and limits, not just the partition count.

### What does `tasks.max` mean?

`tasks.max` is the maximum number of tasks a connector is allowed to create. It is not a command forcing the connector to create that exact number of tasks.

- A connector may create fewer tasks if the source work cannot be subdivided.
- Some connectors create only a single task even if `tasks.max` is set high.
- The actual task count also depends on the number of shards, tables, partitions, source streams, or destination system limits.
- Increasing tasks can increase throughput, but it also increases connections, threads, requests, and load on the database/destination.

Do not set `tasks.max` to a large arbitrary number. Check the plugin documentation, the number of divisible data units, connection limits, and actual throughput.

### Tasks and ordering

Kafka guarantees ordering within each partition. When a sink connector processes multiple partitions using multiple tasks, ordering across partitions is not guaranteed globally. If data for the same entity must be processed in order, producers need to choose an appropriate key so that records for that entity land in the same partition, and the connector must preserve that partition's processing semantics.

Increasing the number of tasks does not automatically create more partitions and does not change the order of records already written by Kafka into a partition. Topic partition count, connector parallelism, and destination system capacity are three factors that must be balanced separately.

## 4. Worker: the process running connectors and tasks

A worker is a Kafka Connect process running in a JVM. The worker loads connector plugins, instantiates connectors/tasks, connects to Kafka and external systems, and exposes a REST API to manage configurations and status.

Worker config typically contains properties such as:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
plugin.path=/opt/connect/plugins
```

These properties configure Kafka connectivity, converters, and where to find plugins. In distributed mode, the worker also needs `group.id` and internal topics for config, offset, and status. In standalone mode, the worker uses a local offset storage configuration for source connectors instead of joining a worker group.

One worker process can run:

- Multiple connector instances.
- Multiple source tasks or sink tasks.
- A REST endpoint to receive administrative commands.
- Internal components to exchange state and coordinate with other workers in distributed mode.

A worker is not a Kafka broker. Workers use the Kafka cluster to store records and internal state, but the worker itself is a separate application process that can be deployed on machines or containers distinct from the brokers.

## 5. Standalone mode and distributed mode

Kafka Connect has two main deployment modes.

| Criterion | Standalone mode | Distributed mode |
|---|---|---|
| Process | A single worker process running independently | Multiple worker processes coordinating as a Connect cluster |
| Task assignment | Within a single process | Framework distributes tasks across workers |
| Worker group | Does not participate in group coordination | Workers share a `group.id` to coordinate |
| Config/offset/status storage | Config passed at startup; source offsets usually stored in a local file | Stored in shared Kafka internal topics |
| Scalability | Limited to one process | Can add workers to increase resources and fault tolerance |
| Best suited for | Local development, testing, small jobs, or simple environments | Production, requiring scaling and recovery on worker failures |

Standalone mode is typically run via the `connect-standalone` command with a worker properties file and one or more connector properties files. Source offsets for a standalone worker are typically stored via `offset.storage.file.filename` in a local file. This is convenient for testing plugins or debugging configs. If the process stops, tasks stop running until the process is restarted.

Distributed mode runs multiple workers via `connect-distributed`. Workers sharing the same `group.id` and the same set of internal topics join a Connect cluster. When a new worker joins or an existing worker leaves the group, the framework can rebalance and redistribute connectors/tasks.

Do not mix standalone and distributed workers in the same cluster. The two modes have different state storage and coordination mechanisms.

## 6. Worker group in distributed mode

`group.id` in the worker configuration identifies the group of Kafka Connect workers coordinating together. Workers in the same Connect cluster must use the same `group.id`, the same Kafka cluster, and the same corresponding internal topics.

Condensed configuration example:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092
group.id=connect-prod

config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status
config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false

plugin.path=/opt/connect/plugins
rest.port=8083
```

The worker group serves several roles:

- Identifies workers belonging to the same Connect cluster.
- Coordinates connector and task assignment across workers.
- Detects workers joining or leaving the cluster via group membership mechanisms.
- Triggers rebalances when worker topology or task configurations change.
- Synchronizes necessary administrative state via internal topics and group coordination.

A worker group is not the consumer group of business applications. For sink connectors, Connect also manages a consumer to read topics; a sink connector's consumer group is a separate concept from the worker cluster's `group.id` (usually generated by the framework based on the connector name). Do not share or arbitrarily alter these two group types.

Workers in the same group need compatible configurations: the same internal topics, appropriate converters, and required plugins. If one worker lacks a plugin or uses a different plugin version from the rest, connectors/tasks assigned to that worker may fail at startup.

## 7. Three internal topics in distributed mode

Distributed mode uses internal Kafka topics to store the state of the Connect cluster:

| Internal topic | Contents | Key requirements |
|---|---|---|
| `config.storage.topic` | Connector and task configurations | Must have exactly one partition; uses log compaction and appropriate replication |
| `offset.storage.topic` | Source connector offsets | Uses log compaction; can have multiple partitions for scaling |
| `status.storage.topic` | Connector and task statuses | Uses log compaction; can have multiple partitions for scaling |

These topics are not business topics. They belong to the Kafka Connect control plane and must be protected from manual deletion or modification.

Example of pre-creating the internal topics with replication factor 3:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-configs --partitions 1 --replication-factor 3 \
  --config cleanup.policy=compact

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-offsets --partitions 25 --replication-factor 3 \
  --config cleanup.policy=compact

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-status --partitions 5 --replication-factor 3 \
  --config cleanup.policy=compact
```

The partition counts for offsets/status are examples and must be chosen according to the Connect cluster's scale. `config.storage.topic` needs one partition to guarantee configuration update ordering. A replication factor of 3 is common for environments with at least three brokers; if the cluster is smaller, adjust according to broker count and durability requirements.

You can let Connect auto-create internal topics if configuration and permissions allow, but production should generally pre-create them with defined partition counts, replication factors, and cleanup policies. If topics are auto-created with wrong settings, fixing them later can be difficult; in particular, you cannot decrease the partition count of a Kafka topic.

## 8. Plugins and consistency across workers

Connectors are plugins loaded into workers. A plugin can include connector classes, converters, transforms, and dependent libraries. `plugin.path` specifies the directories where Kafka Connect looks for plugins.

When running in distributed mode, any worker can receive a connector's tasks at any time after a rebalance. Therefore:

- Install the same connector plugins on all workers that can receive tasks.
- Keep plugin versions and dependencies consistent across workers.
- Ensure `plugin.path` is identical or points to directories with equivalent contents.
- After upgrading plugins, perform a planned rolling restart and check connector/task status.
- Do not delete JARs or dependencies actively used by tasks while workers are running.

If worker A has the JDBC connector but worker B does not, tasks may run when assigned to A and fail when a rebalance moves them to B. This is a common cause of unstable connector behavior even when connector configuration has not changed.

## 9. REST API for managing connectors and observing tasks

Kafka Connect exposes a REST API on each worker, defaulting typically to port `8083`. In distributed mode, requests can be sent to a worker; operations requiring coordination are handled or forwarded to the appropriate worker in the cluster.

Common endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /connectors` | List connectors |
| `POST /connectors` | Create a new connector from configuration |
| `GET /connectors/{name}` | View connector configuration |
| `PUT /connectors/{name}/config` | Update connector configuration |
| `GET /connectors/{name}/status` | View connector and task status |
| `GET /connectors/{name}/tasks` | List connector tasks |
| `POST /connectors/{name}/pause` | Pause connector |
| `POST /connectors/{name}/resume` | Resume connector |
| `POST /connectors/{name}/restart` | Request connector restart |
| `DELETE /connectors/{name}` | Delete connector |

Example creating a connector:

```bash
curl -X POST http://connect-worker-1:8083/connectors \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "inventory-jdbc-source",
    "config": {
      "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
      "connection.url": "jdbc:postgresql://db:5432/inventory",
      "connection.user": "connect_reader",
      "mode": "incrementing",
      "incrementing.column.name": "id",
      "topic.prefix": "inventory-",
      "tasks.max": "2"
    }
  }'
```

Example checking status:

```bash
curl http://connect-worker-1:8083/connectors/inventory-jdbc-source/status
```

The status response shows whether the connector and each task are `RUNNING`, `FAILED`, `PAUSED`, or another version-specific state. When a task fails, inspect the returned `trace`/exception, the logs of the worker running the task, and the health of the source/destination. `RUNNING` status only indicates the task is running; it does not prove data is being synchronized correctly or without lag.

The REST API must be protected with appropriate network policies, authentication/authorization, or a reverse proxy. Never expose the Connect management port to an uncontrolled public network.

## 10. Rebalance and recovery of a worker group

In distributed mode, task assignments can change when:

- A new worker joins the group.
- A worker stops, crashes, or loses connection past the session timeout.
- A connector is created, deleted, paused, or resumed.
- Connector configuration changes cause the task count or task configurations to change.
- Group members need to resynchronize state after a coordination event.

During a rebalance, some tasks may stop on the old worker and start on a new worker. The handoff time can cause a brief interruption. Source connectors must persist offsets properly to resume reading from the processed position; sink connectors must rely on offset/commit and destination write mechanisms to prevent unintended data loss or duplication.

Kafka Connect does not make every connector exactly-once by default. Semantics depend on the connector, source/destination systems, how offsets are committed, and write idempotency. A sink connector might write successfully to the destination system but fail before the Kafka offset is committed; when the task restarts, records may be sent again. Use upserts, unique keys, or destination-side idempotency mechanisms when needed.

## 11. Choosing worker and task counts at deployment

Worker groups and task counts address two different scaling layers:

- Adding workers increases execution resources and the number of places tasks can be distributed.
- Increasing `tasks.max` allows a connector to create more tasks if the plugin and source/destination support it.
- Adding workers does not automatically make a single-task connector run in parallel.
- Increasing tasks beyond the number of divisible data units will not yield proportional throughput gains.

For example, a connector with 8 tasks and a Connect cluster with 3 workers can distribute tasks into roughly balanced groups, though actual placement depends on the assignor and resources. If there is only one task, the other two workers cannot split that task into multiple parts simply by increasing the worker count.

When sizing, evaluate:

- The actual number of tasks the connector creates.
- CPU, heap, network, and number of connections used per task.
- Throughput and latency of the source/destination.
- Number of topic partitions for sink connectors.
- Rebalance duration and acceptable interruption window.
- Replication, partitions, and capacity of internal topics.

## 12. Kafka Connect operational checklist

- Identify whether the connector is a source or sink and understand how the plugin splits tasks.
- Verify that `tasks.max` is an upper bound; observe the actual task count via the REST API.
- Use standalone for simple development/testing and distributed mode for clusters requiring scaling/resilience.
- Ensure distributed workers share the same `group.id`, Kafka cluster, and internal topics.
- Create `config.storage.topic` with one partition, compacted; offset/status topics also compacted with appropriate replication.
- Install identical plugin versions, dependencies, and `plugin.path` on every worker.
- Protect the REST API and connector secrets; do not put plaintext passwords in stored configs or logs.
- Monitor connector/task status, error logs, source offsets, sink lag, and throughput.
- Understand that rebalances can move tasks between workers and design duplicate handling accordingly.
- Verify idempotency at the destination system if sink tasks may rewrite records.

A connector describes the integration job, tasks execute divisible portions of the work, workers are the processes running those components, and a worker group coordinates multiple workers in distributed mode. When you understand these four layers and properly configure internal topics, plugins, task counts, and rebalance handling, Kafka Connect can scale and recover reliably when integrating Kafka with external systems.
