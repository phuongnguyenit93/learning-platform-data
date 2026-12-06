# tasks.max, Work Splitting, and Source Parallelism Limits

Kafka Connect uses connectors to link Kafka with external systems. A connector is typically split into multiple tasks to process work in parallel. The `tasks.max` property sets the maximum number of tasks a connector is allowed to create.

The key point to remember is that `tasks.max` is an **upper bound**, not a guarantee that Connect will always run that exact number of tasks. The connector decides how to divide work and may create fewer tasks than the limit. Actual parallelism also depends on how the source data is partitioned, the topic partition count for sink connectors, worker capacity, and destination system limits.

Understanding the relationship between connector, task, and worker helps scale throughput under control, avoiding adding tasks that yield no extra processing capacity or overload source/destination systems.

## 1. How do connector, task, and worker differ?

Kafka Connect has three components to distinguish:

- **Connector:** component that manages configuration and generates tasks. A connector describes how to connect to a source or destination system.
- **Task:** unit of work execution. A source task reads data from an external system and creates `SourceRecord` instances; a sink task receives `SinkRecord` instances from Kafka and writes them to a destination system.
- **Worker:** Kafka Connect process executing connectors and tasks. One worker can run many tasks.

Overview diagram:

~~~mermaid
flowchart TB
    C["Connector: orders-source"] --> T1["Task 0"]
    C --> T2["Task 1"]
    C --> T3["Task 2"]
    T1 --> W1["Connect worker A"]
    T2 --> W2["Connect worker B"]
    T3 --> W1
    W1 --> K["Kafka cluster"]
    W2 --> K
~~~

In distributed mode, multiple workers join a single Connect cluster. The framework distributes tasks across workers. One worker can run multiple tasks, and the total number of tasks in the cluster can exceed the number of workers.

Therefore:

- `tasks.max=8` does not mean you must have 8 workers.
- 3 workers can still run 8 tasks if resources are sufficient.
- Having 8 workers does not guarantee the connector can create 8 tasks.
- `tasks.max` is configured per connector, not as a global task limit for the entire Connect cluster.

## 2. What does `tasks.max` actually control?

`tasks.max` is the maximum number of tasks a connector may request Kafka Connect to create. The framework passes this limit to the connector when fetching task configurations. The connector returns a list of task configs matching its ability to split work.

Example:

~~~properties
connector.class=com.example.OrdersSourceConnector
tasks.max=8
~~~

If the connector can split the source into 6 independent parts, it may create 6 tasks. If the source has only 2 parts or the connector supports only one task, the actual task count will be lower.

| `tasks.max` | Connector's ability to split work | Actual task count |
|---:|---:|---:|
| 8 | Has 8 independent parts | May be 8 |
| 8 | Has only 3 independent parts | May be 3 |
| 8 | Connector creates only one task | 1 |
| 2 | Has 8 independent parts | At most 2 |

Do not assume the running task count equals `tasks.max` without checking connector status. To see the actual task count, use the Connect REST API to read task configs and task status.

## 3. `tasks.max` is neither worker count nor partition count

These three numbers represent distinct limits:

| Property | Represents | Controlled at |
|---|---|---|
| `tasks.max` | Task cap for a single connector | Connector configuration |
| Worker count | Number of Kafka Connect processes joining the cluster | Connect deployment infrastructure |
| Kafka partition count | Log subdivision level of a topic | Topic configuration |

Increasing `tasks.max` does not automatically:

- Add more workers.
- Increase the topic's partition count.
- Increase the number of shards/tables/query partitions in the source database.
- Increase the database connection limit.
- Increase the destination system's write capacity.

To increase actual parallelism, you must identify whether the bottleneck lies in the connector, source, topic partitions, workers, or downstream.

## 4. Source connector: task parallelism is bounded by source splitting

A source connector reads data from an external system and writes records to Kafka. The connector must divide work into independent units so multiple source tasks can read in parallel.

Depending on the connector, these units may be:

- Database tables or groups of tables.
- Database shards or partitions.
- Non-overlapping query ranges.
- Files, collections, buckets, or logical source partitions.
- CDC streams or connector-defined units of work.

Example of a source connector reading order data from 4 shards:

~~~mermaid
flowchart LR
    S["Order database"] --> S0["Shard 0"]
    S --> S1["Shard 1"]
    S --> S2["Shard 2"]
    S --> S3["Shard 3"]
    S0 --> T0["Source task 0"]
    S1 --> T1["Source task 1"]
    S2 --> T2["Source task 2"]
    S3 --> T3["Source task 3"]
    T0 --> K["Kafka topic: orders"]
    T1 --> K
    T2 --> K
    T3 --> K
~~~

If configured with `tasks.max=10` while the connector has only 4 shards that can be read independently, the connector typically creates at most 4 useful tasks. Setting it higher does not create extra shards or query ranges.

### 4.1. The connector decides how to split the source

Not every source connector can scale linearly with `tasks.max`. A connector might:

- Create a single task because the source provides only one stream.
- Create one task per database partition.
- Split tables or queries according to custom configuration.
- Cap the number of tasks by plugin or edition.
- Use one coordinator task and multiple execution tasks, depending on design.

Read the documentation for the exact connector and version in use. Do not infer task counts from table counts or database connections unless the connector supports splitting that way.

### 4.2. Source partition and source offset

Kafka Connect tracks a source connector's reading position via source partition and source offset. The connector must assign stable source partition identifiers so the framework knows which portion of the source a position belongs to.

Conceptual example:

~~~json
{
  "sourcePartition": {
    "database": "orders-db",
    "shard": "shard-02"
  },
  "sourceOffset": {
    "changeSequence": "000000000045"
  }
}
~~~

When increasing tasks, the connector may redistribute source segments across tasks. Correctness depends on how the connector:

- Splits the source without overlap or provides deduplication.
- Keeps source partition identities stable.
- Restores offsets after tasks move between workers.
- Handles restarts and rebalances without missing data.
- Preserves snapshot and streaming semantics if the connector supports CDC.

Do not manually alter source partition identities or offset schemas when scaling tasks. Use the scaling mechanism supported by the connector documentation.

### 4.3. Source system limits

Increasing source tasks concurrently increases:

- Number of database connections.
- Number of open queries or cursors.
- Database CPU and I/O.
- Request rate to source APIs.
- Read bandwidth and file handle usage.
- Pressure on log/CDC retention.

If a database can sustain only 5 concurrent queries, increasing tasks from 5 to 20 can overload the source without improving throughput. Coordinate `tasks.max` with connection pools, query partitioning, rate limits, and source resource limits.

## 5. Sink connector: task parallelism is bounded by Kafka partitions and destination system

A sink connector reads records from Kafka and writes them to an external system. Sink tasks receive partition assignments from a consumer group managed by Kafka Connect.

Example topic `orders` with 6 partitions:

~~~mermaid
flowchart TB
    K["Kafka topic: orders"]
    K --> P0["Partition 0"]
    K --> P1["Partition 1"]
    K --> P2["Partition 2"]
    K --> P3["Partition 3"]
    K --> P4["Partition 4"]
    K --> P5["Partition 5"]
    P0 --> T0["Sink task 0"]
    P1 --> T1["Sink task 1"]
    P2 --> T2["Sink task 2"]
    P3 --> T3["Sink task 3"]
    P4 --> T4["Sink task 4"]
    P5 --> T5["Sink task 5"]
    T0 --> D["Target database"]
    T1 --> D
    T2 --> D
    T3 --> D
    T4 --> D
    T5 --> D
~~~

If the connector has 6 input partitions and `tasks.max=10`, all 10 tasks cannot read from the same partition within the same consumer group. At any point in time, a partition is assigned to at most one consumer in the group. Some tasks may receive zero partitions.

If `tasks.max=3`, each task may receive multiple partitions. That can reduce connections to the destination system, though each task must process more data.

### 5.1. Never apply a rigid formula to every sink connector

For a single simple topic, the number of sink tasks doing useful work is typically bounded by the number of subscribed partitions. With multiple topics, total partition count and connector logic together influence assignments.

However, you cannot always apply:

`actual tasks = min(tasks.max, total topic partitions)`

as an exact formula for every connector. A connector may cap tasks itself, manage special subscriptions, or use custom parallelism. Inspect actual task configs, partition assignments, and metrics.

### 5.2. Destination system limits

Each sink task may open its own connection pool, batch writer, or requests. Increasing tasks can increase:

- Number of database connections.
- Number of concurrent transactions.
- Number of concurrent batch writes.
- Database CPU, lock contention, and I/O.
- Request rate to REST APIs.
- Likelihood of hitting rate limits or throttling.

For example, a database allows 30 connections and other applications already use 20. If each sink task opens 3 connections, raising tasks from 2 to 6 can exceed remaining capacity. Check the connector's pool configuration before scaling.

## 6. Worker capacity and distributed mode

In distributed mode, workers join a Connect cluster via shared worker configuration, including group ID and internal topics storing configs, offsets, and status.

The framework distributes connectors/tasks across workers. When a new worker joins or an old worker leaves the cluster, tasks can be reassigned and restarted on other workers.

~~~mermaid
flowchart TB
    H["Connect cluster / herder"] --> W1["Worker A"]
    H --> W2["Worker B"]
    H --> W3["Worker C"]
    W1 --> A["Source task 0"]
    W1 --> B["Sink task 0"]
    W2 --> C["Source task 1"]
    W2 --> D["Sink task 1"]
    W3 --> E["Source task 2"]
~~~

One worker can run multiple tasks. If task count grows while worker count and resources remain fixed, existing workers must shoulder additional CPU, heap, threads, connections, and network I/O.

### 6.1. Standalone mode

In standalone mode, a single worker process runs connectors and tasks in the same process. Increasing `tasks.max` can let the connector create more tasks within that process, but does not distribute work across other workers.

If the goal is horizontal scaling across multiple machines, use distributed mode and deploy additional workers in the same Connect cluster.

### 6.2. Multiple tasks on one worker

A worker running multiple tasks does not isolate CPU or connections per task. Tasks share process and host resources.

When increasing tasks, monitor:

- CPU and load average.
- JVM heap, GC pauses, and thread counts.
- Network throughput.
- Connections to source/destination.
- Worker task failures and restarts.
- Batch processing latency.

Do not scale tasks beyond worker capacity simply because the cluster has few workers. Adding workers can help distribute load, but only helps if the connector and source/destination have sufficient parallelism.

## 7. How to choose `tasks.max` for a source connector

A practical workflow:

1. Determine how many independent parts the source can be split into.
2. Read the connector documentation to understand how it builds task configs.
3. Check source connection limits, query limits, and rate limits.
4. Determine the worker resources available for the connector.
5. Start with a small task count and measure throughput.
6. Increase gradually while source and workers still have headroom.
7. Verify source offsets, duplicates, gaps, and data ordering.
8. Stop increasing once throughput stops improving or the source begins overloading.

For example, a source has 12 independent shards, the database permits 8 concurrent readers, and workers have ample resources. You might start at `tasks.max=4`, observe, and scale up to 6 or 8. You do not have to set 12 just because there are 12 shards.

### 7.1. Measuring scaling effectiveness

Monitor:

- Source records polled per second.
- Source records written per second.
- Read duration per batch.
- Source-to-Kafka latency.
- Query errors, timeouts, and reconnects.
- Count of `RUNNING`/`FAILED` tasks.
- Source database and worker load.

If doubling tasks only slightly raises throughput, the source may have hit an I/O limit or workers may be saturated.

## 8. How to choose `tasks.max` for a sink connector

For sink connectors, start from the partition counts of subscribed topics and the destination system's write capacity.

Workflow:

1. List subscribed topics and partition counts per topic.
2. Check how many sink tasks the connector supports and how it distributes partitions.
3. Determine connection/batch/transaction limits of the destination system.
4. Set an initial `tasks.max` high enough to utilize partitions without exceeding capacity.
5. Observe task assignments and sink throughput.
6. Increase gradually if partitions lag behind and the target still has headroom.
7. Reduce tasks if the target hits lock contention, rate limits, or connection exhaustion.

For example, a topic has 12 partitions and the target database sustains 6 concurrent writers. You might start with 4 or 6 tasks. Setting 20 does not create extra partitions and can leave some tasks idle or overload the target if the connector opens many connections.

### 8.1. One sink task does not necessarily equal one partition

One task can be assigned multiple partitions. Partition count is the consumer group's source of parallelism, while how tasks batch and write to the destination depends on the connector.

If one partition holds a hot key or far more records than others, one task can become a bottleneck even when total tasks equal total partitions. Inspect per-partition throughput and lag, not just total connector lag.

## 9. `tasks.max` and record ordering

Increasing tasks can change how work is partitioned, but it does not establish global ordering across multiple partitions.

### 9.1. Source connector

When a source connector reads multiple source portions in parallel, ordering across tasks is usually not guaranteed. If business logic requires per-entity ordering, the connector must use stable source partitions/offsets or an appropriate Kafka key so events for the same entity route to the same Kafka partition.

Increasing tasks must never cause two tasks to concurrently read overlapping source ranges without coordination.

### 9.2. Sink connector

Kafka preserves record ordering within each partition. The consumer group distributes partitions across sink tasks, so there is no total order across partitions.

If a sink connector writes concurrently or batches asynchronously, write ordering at the destination also depends on the implementation. Check connector semantics if strict write ordering is mandatory.

### 9.3. Increasing partitions differs from increasing tasks

Increasing a topic's partition count can increase sink connector parallelism, but it can change key-to-partition mapping for new records. That affects key-based ordering when using the default partitioner.

Do not increase partitions just to make the partition count equal `tasks.max`. Choose partition counts based on throughput, key distribution, ordering, and long-term topic planning.

## 10. Configuring `tasks.max` in connector config

`tasks.max` is a property in each connector's configuration. Source connector example:

~~~json
{
  "connector.class": "com.example.OrdersSourceConnector",
  "tasks.max": "6",
  "topic.prefix": "orders",
  "source.endpoint": "https://source.example.internal"
}
~~~

Sink connector example:

~~~json
{
  "connector.class": "com.example.OrdersSinkConnector",
  "tasks.max": "4",
  "topics": "orders",
  "target.endpoint": "https://target.example.internal"
}
~~~

Class names and connection properties in the examples are placeholders; replace them with an installed real plugin. Kafka Connect REST config values are usually passed as strings.

Do not set `tasks.max` in worker properties to govern the entire cluster. Set it inside each connector configuration.

## 11. Updating `tasks.max` via Kafka Connect REST API

To change the task limit, read the current configuration and then update the complete connector config.

Read config:

~~~bash
curl -s http://connect-1:8083/connectors/orders-source/config
~~~

Example `orders-source-config.json` after adjustment:

~~~json
{
  "connector.class": "com.example.OrdersSourceConnector",
  "tasks.max": "8",
  "topic.prefix": "orders",
  "source.endpoint": "https://source.example.internal"
}
~~~

Submit the new configuration:

~~~bash
curl -X PUT \
  -H "Content-Type: application/json" \
  --data-binary @orders-source-config.json \
  http://connect-1:8083/connectors/orders-source/config
~~~

The `PUT` endpoint takes the complete connector configuration. Do not send only `tasks.max` when other properties exist; keep all required settings including converters, transforms, connections, topics, and security settings.

Updating config can cause connectors/tasks to reconfigure and the cluster to redistribute tasks. Exact impact depends on Kafka Connect and connector versions. Perform updates in an appropriate deployment window if stopping/restarting tasks affects the source or destination.

## 12. Checking actual task count and status

After updating, do not check only the `tasks.max` value. Inspect how many tasks were created and the status of each task.

Fetch connector and task status:

~~~bash
curl -s http://connect-1:8083/connectors/orders-source/status
~~~

Illustrative output:

~~~json
{
  "name": "orders-source",
  "connector": {
    "state": "RUNNING",
    "worker_id": "connect-1:8083"
  },
  "tasks": [
    {
      "id": 0,
      "state": "RUNNING",
      "worker_id": "connect-1:8083"
    },
    {
      "id": 1,
      "state": "RUNNING",
      "worker_id": "connect-2:8083"
    }
  ]
}
~~~

Read task configs:

~~~bash
curl -s http://connect-1:8083/connectors/orders-source/tasks
~~~

Read status of a single task:

~~~bash
curl -s http://connect-1:8083/connectors/orders-source/tasks/1/status
~~~

Useful APIs:

| Endpoint | Purpose |
|---|---|
| `GET /connectors/{name}/config` | Read connector configuration |
| `GET /connectors/{name}/status` | Status of connector and tasks |
| `GET /connectors/{name}/tasks` | List of task configs |
| `GET /connectors/{name}/tasks/{taskId}/status` | Status of a single task |
| `PUT /connectors/{name}/config` | Update connector configuration |
| `GET /connectors` | List connectors |

`worker_id` shows which worker runs each task. If the task count is lower than `tasks.max`, inspect task configs and plugin documentation to see where the connector caps it.

## 13. Rebalances and task lifecycle when scaling

In distributed mode, Connect distributes tasks across workers. When connector config changes or workers join/leave the cluster, the framework may reconfigure and rebalance.

Possible impacts:

- Old tasks stop and new tasks are created.
- Tasks move to different workers.
- Source tasks recover source offsets before resuming reads.
- Sink tasks rejoin the consumer group and receive new partition assignments.
- During the transition, throughput may dip or lag may rise.

Thus, increasing `tasks.max` is not completely disruption-free. Monitor task status until stable.

### 13.1. Do not manually edit Connect internal topics

Distributed Connect uses internal topics to store connector configs, source offsets, and statuses. Never directly edit these topics to force task counts or control assignments.

Task counts are governed via connector configuration and the framework. Altering internal topic contents can corrupt cluster metadata, offsets, or state.

## 14. Parallelism limits and signs you need to scale

| Symptom | Possible bottleneck | Resolution |
|---|---|---|
| Fewer source tasks than `tasks.max` | Connector cannot split source further | Check source partitions and plugin capability |
| Many sink tasks but some are idle | Fewer Kafka partitions than tasks or unbalanced assignment | Check topic partitions and task assignments |
| All tasks `RUNNING` yet throughput flat | Source/destination or workers saturated | Measure CPU, I/O, connections, and batch latency |
| High worker CPU/GC after increasing tasks | Too many tasks on the same worker | Add workers or reduce `tasks.max` |
| Many source database query timeouts | Too many concurrent source tasks | Reduce tasks, cap connections and query concurrency |
| Destination database lock contention | Too many sink writers | Reduce tasks, tune batch sizes, optimize indexes/transactions |
| One task has far higher lag | Hot partition or uneven work split | Check key distribution and partition assignment |
| Tasks repeatedly `FAILED` after scaling | Connector lacks parallelism support or hits resource limits | Inspect task logs, connector docs, and source/destination limits |

### 14.1. Measure before and after increasing tasks

Record a baseline:

- Actual task count.
- Records per second.
- Batch size and batch latency.
- Source-to-Kafka latency or sink write latency.
- Consumer lag for sinks.
- CPU, heap, and GC on workers.
- Connection count and source/destination load.
- Task failure/restart count.

After increasing tasks, compare over an equivalent time window and similar input load. If throughput does not improve while CPU, connections, or error rates climb, roll back to the previous task count and locate the bottleneck.

## 15. Safe `tasks.max` scaling workflow

An applicable workflow:

1. Identify whether the connector is a source or sink.
2. Read the exact plugin version documentation to learn task limits.
3. Determine how many independent parts the source can split into, or how many input partitions the sink has.
4. Check connection limits and capacity of source/destination systems.
5. Check worker count, CPU, heap, GC, and network.
6. Record baseline configuration and metrics.
7. Increase `tasks.max` in small increments.
8. `PUT` the complete connector config via the REST API.
9. Monitor connector/task status until stable.
10. Verify source offsets or sink partition assignments have no unexpected gaps/duplicates.
11. Compare throughput, latency, lag, and resource usage.
12. Continue increasing only if a bottleneck remains that adding tasks can solve.
13. Lower `tasks.max` or restore the prior config if tasks fail, source/destination overloads, or throughput degrades.

Do not scale multiple connectors simultaneously if they share a connection-limited database or API. Changing one connector at a time makes impact attribution and rollback accurate.

## 16. Common mistakes

| Symptom | Possible cause | How to handle |
|---|---|---|
| Set `tasks.max=10` but only 2 tasks appear | Connector only generates 2 task configs | Check plugin capability and source splitting |
| Increased `tasks.max` but throughput unchanged | Source/destination, workers, or partitions already bottlenecked | Measure every layer before scaling further |
| Task `RUNNING` yet zero records | Task assigned no source split or sink partition | Check task assignment and connector logs |
| Adding tasks causes database timeouts | Too many concurrent connections/queries | Reduce `tasks.max` and limit concurrency |
| Sink has idle tasks | Task count exceeds useful partition count | Adjust task count to match partitions and connector |
| Scaling increases lag | Rebalance, task restarts, or slow target | Monitor reconfiguration duration and downstream |
| Source creates duplicates after reconfiguration | Connector fails to split/restore source offsets cleanly | Check source partition identity and offset behavior |
| Record ordering changes | Multiple source tasks or differing retries/partitions | Verify ordering keys and connector semantics |
| `PUT` config drops other properties | Sent only `tasks.max` instead of full config | `GET` config first, keep all fields, then `PUT` |
| Workers saturate after increasing tasks | Multiple tasks competing for CPU/heap/connections | Add workers or reduce tasks |

## 17. Checklist for choosing and operating `tasks.max`

- [ ] Distinguished connector, task, and worker.
- [ ] Understood `tasks.max` is an upper bound, not a guaranteed task count.
- [ ] Verified how many task configs the connector actually produces.
- [ ] Source connector has sufficient independent source partitions/ranges.
- [ ] Sink connector has sufficient useful Kafka partitions.
- [ ] Checked source/destination connection, query, and rate limits.
- [ ] Workers have adequate CPU, heap, network, and thread capacity.
- [ ] Assessed source offsets, duplicates, and ordering on task reassignment.
- [ ] Did not confuse `tasks.max` with worker count or partition count.
- [ ] Updated via REST API with the complete connector config.
- [ ] Verified status of connector and every task after changes.
- [ ] Monitored throughput, latency, lag, CPU, GC, and connection counts.
- [ ] Prepared baseline and rollback plan.
- [ ] Never manually edited Connect internal topics.
- [ ] Tested scaling in a test environment under near-realistic load.

`tasks.max` caps the number of tasks a connector can create; the connector itself decides how to divide actual work. Source connectors are bounded by source system splittability, while sink connectors are typically bounded by assigned Kafka partitions and destination write capacity. Workers supply execution resources, yet worker count does not dictate task count. Scale `tasks.max` incrementally, inspect task status, and measure throughput, lag, and source/destination load to find truly useful parallelism.
