# Stream Tasks, Stream Threads, and Workload Distribution

Kafka Streams divides a topology into **tasks** tied to input partitions, then distributes tasks across **stream threads** inside application processes sharing the same application ID. A task is the logical unit of processing and state management per partition; a thread is the unit of parallel execution within an application instance. When scaling, you can increase threads or add instances, yet maximum parallelism remains bounded by the number of tasks the topology creates.

Understanding the relationship between application instances, stream threads, and tasks answers key operational questions: how many tasks does a 12-partition topic produce, does adding threads increase parallelism, why do some threads sit idle, and how do standby tasks speed up state recovery after a rebalance?

## 1. Three Execution Levels: Application Instance, Stream Thread, and Task

A Kafka Streams application can run across one or more JVMs/containers. Each running process is an **application instance**. Inside each instance, Kafka Streams creates one or more **StreamThread** instances based on the num.stream.threads setting. Each thread is assigned one or more **StreamTask** units to execute.

| Component | Role | Scope |
|---|---|---|
| Application instance | A process/JVM/container running the same topology and application.id | One host or container |
| Stream thread | Thread owning consumers/producers and executing assigned tasks | Inside one instance |
| Stream task | Processing unit bound to a subtopology and input partitions; manages processor context and matching state stores | Assigned to one stream thread at a time |
| Standby task | State replica for a stateful task to cut recovery time | Typically placed on a different instance than the active task |

~~~mermaid
flowchart TB
    subgraph APP1["Application instance A"]
        T11["StreamThread 1"] --> A1["Active task 0_0"]
        T11 --> A2["Active task 0_1"]
        T12["StreamThread 2"] --> A3["Active task 0_2"]
        T12 --> S1["Standby task 0_3"]
    end
    subgraph APP2["Application instance B"]
        T21["StreamThread 1"] --> A4["Active task 0_3"]
        T21 --> S2["Standby task 0_0"]
        T22["StreamThread 2"] --> A5["Active task 0_4"]
        T22 --> S3["Standby task 0_1"]
    end
~~~

The diagram illustrates one possible assignment; actual task counts, active/standby placement, and thread counts depend on the topology, partitions, configuration, and assignor. There is no fixed rule that each thread executes only one task.

A thread can execute multiple tasks in turn. Within one thread, task execution is sequential; two tasks assigned to the same thread do not run concurrently across two CPUs. Different threads can execute tasks in parallel. Consequently:

- Increasing num.stream.threads can utilize more CPUs within the same instance if tasks are not yet running in parallel.
- Adding application instances provides more threads and resources, after which tasks rebalance across instances.
- Increasing threads or instances does not create more tasks if input partition counts remain unchanged.

## 2. Tasks Are Created from Subtopologies and Input Partitions

Kafka Streams does not create tasks based on thread count. It decomposes the topology into **subtopologies**. A subtopology is a section of the processing graph that can execute independently by input partitions; repartition boundaries typically split a topology into multiple subtopologies.

Task IDs generally take the form subtopology-partition, such as 0_0, 0_1, 1_0. The first number identifies the subtopology, and the second identifies the task's partition index. A task ID is the logical identifier of a processing unit; the stream thread and instance running it can change after a rebalance.

For a subtopology reading one topic with 6 partitions, Kafka Streams typically creates 6 tasks for that subtopology:

~~~text
Topic orders (6 partitions)
        |
        v
Subtopology 0
        |
        +-- Task 0_0 -> partition 0
        +-- Task 0_1 -> partition 1
        +-- Task 0_2 -> partition 2
        +-- Task 0_3 -> partition 3
        +-- Task 0_4 -> partition 4
        +-- Task 0_5 -> partition 5
~~~

If a subtopology has multiple source topics, corresponding partitions by index are paired inside a task; task count is not simply the sum of partitions across all topics. A subtopology's task count is normally determined by the largest partition count among its source topics. For joins requiring co-partitioning, input topics must have compatible partitioning: identical partition counts and compatible key distribution per join requirements. Incompatible configurations can prevent the topology from starting or force data repartitioning.

Example with two topics:

| Topic | Partition Count | Meaning |
|---|---:|---|
| orders | 6 | Order events |
| payments | 6 | Payment events |

One task can process partition 2 of orders alongside partition 2 of payments for key-based joining. If orders had 6 partitions while payments had 3, the subtopology's task count might be driven by the 6 partitions of orders, yet the two topics are not co-partitioned for that join. You would need to redesign partition counts or introduce an appropriate repartition topic.

A task is the logical unit of processing and state. One task can contain multiple processor nodes, state stores, and related input partitions; it is not synonymous with one record, one processor node, or one thread.

## 3. Subtopologies and Repartition Topics

Operations that alter keys or require data redistribution can create repartition boundaries. Kafka Streams writes intermediate data to an internal repartition topic; an upstream subtopology writes to that topic and a downstream subtopology reads from it.

Example:

~~~java
KStream<String, String> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), Serdes.String()));

orders
        .selectKey((oldKey, value) -> extractCustomerId(value))
        .repartition(
                Repartitioned.<String, String>as("orders-by-customer")
                        .withKeySerde(Serdes.String())
                        .withValueSerde(Serdes.String())
                        .withNumberOfPartitions(12))
        .groupByKey()
        .count()
        .toStream()
        .to("customer-order-counts",
                Produced.with(Serdes.String(), Serdes.Long()));
~~~

selectKey() changes the record key. repartition() forces data to be written and read back under the new key, establishing a work-distribution boundary. The downstream subtopology can then have tasks based on the repartition topic's partitions.

~~~mermaid
flowchart LR
    A["orders source partitions"] --> B["Subtopology 0: selectKey"]
    B --> R[("Internal repartition topic")]
    R --> C["Subtopology 1: groupByKey / count"]
    C --> O["customer-order-counts"]
~~~

Repartitioning incurs serialization, produce, consume, disk, and network costs. Do not call repartition unnecessarily; use it only when changing partitioning/keys or ensuring co-partitioning. When using DSL operations like groupBy() or joins on a new key, Kafka Streams may automatically insert internal repartitioning per topology requirements; check Topology.describe() to verify.

A topology with multiple subtopologies can have different task counts in each subtopology. Therefore, do not look solely at the first input topic's partition count to deduce total task count.

## 4. How StreamThread Executes Tasks

Each StreamThread is an independent execution thread inside an application instance. The thread manages processing components such as consumer, producer, task manager, and record scheduling. It polls inputs, routes records to matching tasks, executes the processor topology, commits progress, and handles rebalance events.

One thread can be assigned multiple tasks:

~~~text
StreamThread-1
  poll records
    -> Task 0_0: process batch
    -> Task 0_2: process batch
    -> Task 1_0: process batch
  next poll
    -> Task 0_0
    -> Task 0_2
    -> Task 1_0
~~~

This is a conceptual view, not a fixed scheduling order. Kafka Streams schedules tasks and records based on consumer polls, task state, and topology. One task is never processed concurrently by two stream threads; when a task moves to another thread, ownership transfers through the assignment/rebalance mechanism.

If a thread runs multiple stateful tasks, each task has its own state store and progress. One failing or restoring task can affect throughput of the thread hosting it; balanced task assignment helps avoid overloading one thread while others sit idle.

### num.stream.threads

num.stream.threads determines the number of StreamThreads in one application instance. Setting it to 3 means each instance creates three stream threads; it does not mean the topology has only three tasks or will create three tasks.

Points to remember:

- If an instance holds 2 tasks while configured with 6 threads, at most 2 threads will hold active tasks in that subtopology; remaining threads can stay idle.
- If an instance is assigned 12 tasks and has 3 threads, each thread can process multiple tasks in turn.
- If a single task is a bottleneck due to heavy logic or large state, adding threads does not split that task.
- Total threads across a multi-instance application equal the sum of threads across active instances, yet active task count remains bounded by the topology.

## 5. Distributing Tasks Across Multiple Instances

Instances of the same Kafka Streams application must share the same application.id. This value serves as the consumer group ID and typically the prefix for the application's internal topics. Kafka Streams uses group membership and StreamsPartitionAssignor to distribute tasks to stream threads across instances.

~~~mermaid
flowchart TB
    G["application.id = orders-enricher"]
    G --> I1["Instance A"]
    G --> I2["Instance B"]
    G --> I3["Instance C"]
    I1 --> T1["Stream threads A"]
    I2 --> T2["Stream threads B"]
    I3 --> T3["Stream threads C"]
    T1 --> A["Active tasks"]
    T2 --> A
    T3 --> A
~~~

Example of a topology with 12 active tasks, three instances, and two stream threads per instance:

| Component | Count |
|---|---:|
| Application instances | 3 |
| Stream threads per instance | 2 |
| Total stream threads | 6 |
| Topology active tasks | 12 |
| Average tasks per thread | 2 |

In this example, each thread processes an average of two tasks. Actual assignment may vary to balance load and respect state/standby constraints; do not rely on averages to assume which thread owns a specific task.

If there are only 4 tasks across 9 total stream threads, many threads have no active task. If there are 20 tasks and only 4 threads, each thread must handle more tasks. Scale based on task count, CPU, processing latency, state restoration, and throughput rather than blindly raising thread counts.

### Role of application.id

- All instances of the same logical Streams application share the same application.id.
- Two independent applications must not share an application.id, as they would contend for the same consumer group and internal topics.
- Dev, staging, and production environments should have distinct IDs to avoid sharing state or assignments.
- Changing application.id creates a different logical application, usually bringing separate internal topics and state; it is not how you scale a running application.

state.dir is the local directory storing an instance's state stores and local metadata. Each instance/process needs its own storage space with sufficient capacity. Never configure multiple processes to share one local state directory.

## 6. Active Tasks and Standby Tasks

An **active task** reads input partitions and executes the processor topology. A **standby task** maintains a state store copy for another active task—typically on another instance—by reading the changelog topic. Standbys do not process input business records like active tasks; their primary purpose is keeping state near-current to reduce restoration time when an active task moves.

num.standby.replicas configures the desired number of standby replicas per stateful task. A value of 0 means no standby tasks are created. Setting 1 instructs Kafka Streams to attempt maintaining one standby copy subject to assignment capacity and available instances.

~~~mermaid
flowchart LR
    IN[("Input topic partition 3")] --> A["Active task 0_3"]
    A --> S[("State store")]
    S --> CH[("Changelog topic partition 3")]
    CH --> ST["Standby task 0_3"]
    ST --> SS[("Standby state store")]
~~~

State stores can be restored from changelog topics. Standby tasks read the changelog to maintain state; when an active instance fails, a standby can be promoted to active if assignment and recovery conditions permit. Without standbys, a new task must restore state from the changelog before fully resuming processing.

Benefits and costs:

| Setting | Benefit | Cost |
|---|---|---|
| num.standby.replicas=0 | Lower resource and changelog traffic | Failover may face lengthy state restoration |
| num.standby.replicas=1 | One backup state copy for stateful tasks | Extra disk, network, broker I/O, and processing |
| Multiple standby replicas | Can improve resilience during multiple instance failures | Significantly higher resource use and requires enough instances for placement |

Standby tasks help stateful topologies such as aggregations, joins, or windowed operations. Stateless topologies have no state stores needing this type of recovery. Standbys do not replace Kafka topic replication factors; changelog topics still require proper replication so state remains recoverable.

Do not set standby replicas higher than the number of instances able to distribute them usefully. With a single instance, a standby in the same process provides no fault tolerance if the process or host fails; multiple independent instances are needed to improve availability.

## 7. GlobalKTable and GlobalStreamThread Differ from Regular Tasks

GlobalKTable replicates all data to every application instance instead of partitioning state like a standard KTable. Kafka Streams uses a GlobalStreamThread to maintain global state on each instance. Therefore, GlobalKTable is not counted as active/standby tasks like regular source-partition tasks.

| Construct | State Distribution |
|---|---|
| Regular KTable | Split by partition/task; each task holds its portion of state |
| GlobalKTable | Each instance holds a full copy of the data |
| GlobalStreamThread | Dedicated thread maintaining global stores, separate from StreamThreads executing regular tasks |

GlobalKTable is convenient when reference tables are small and need joining without repartitioning the main stream by the table key. However, if the global table is large, every instance must load and store all data; adding instances also multiplies state storage and restore traffic.

## 8. Calculating Parallelism and Choosing Partition Counts

To estimate parallelism, count tasks per subtopology and compare against total stream threads:

~~~text
max active parallelism of a subtopology
    ~= number of tasks created from input partitions of the subtopology

total stream threads
    = number of application instances x num.stream.threads per instance
~~~

Examples:

| Scenario | Tasks | Total Threads | Notes |
|---|---:|---:|---|
| 1 topic, 4 partitions | 4 | 2 | Two threads can handle roughly two tasks each |
| 1 topic, 4 partitions | 4 | 8 | At most four threads have active tasks; extra threads may idle |
| 1 topic, 12 partitions | 12 | 6 | Can distribute roughly two tasks per thread |
| 1 topic, 12 partitions | 12 | 12 | Can achieve one task per thread if assignment/capacity fits |
| 1 topic, 1 partition | 1 | 16 | One task cannot be split into 16 tasks by adding threads |

This is the logical parallelism limit; actual throughput also depends on record rates, CPU work, state stores, RocksDB, disk, network, brokers, producer batching, consumer polls, and external calls.

### When Should Partitions Be Increased?

If a subtopology has only 4 tasks yet needs more than four independent processing streams, increasing stream threads is not enough. You may need to increase source topic partitions or redesign the topology to yield more tasks.

However, adding partitions to a topic that already holds data can alter hash partitioning for new keys. Events for the same key might previously have landed on an old partition and afterward route to a different partition, affecting key ordering and state migration. Evaluate:

- Whether per-key ordering is a business invariant.
- Whether the topic is compacted.
- Whether consumers/state stores need rebuilding or migration.
- Whether joined topics share the same partition count/partitioner.
- Whether creating a new topic and migrating traffic is safer than expanding partitions in place.

Choose initial partition counts based on target throughput, expected consumer/task counts, key cardinality, retention, state size, and broker capacity. Do not choose partition count solely by CPU count.

## 9. Example Configuration and Running Multiple Threads

Simple topology example reading orders, normalizing values, and writing orders-normalized:

~~~java
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Produced;

public class OrdersNormalizer {
    public static void main(String[] args) {
        StreamsBuilder builder = new StreamsBuilder();

        builder.stream(
                    "orders",
                    Consumed.with(Serdes.String(), Serdes.String()))
                .mapValues(String::toUpperCase)
                .to(
                    "orders-normalized",
                    Produced.with(Serdes.String(), Serdes.String()));

        Topology topology = builder.build();
        System.out.println(topology.describe());

        Properties props = new Properties();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-normalizer");
        props.put(
                StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                "broker-1:9092,broker-2:9092,broker-3:9092");
        props.put(StreamsConfig.NUM_STREAM_THREADS_CONFIG, 3);
        props.put(StreamsConfig.NUM_STANDBY_REPLICAS_CONFIG, 1);
        props.put(StreamsConfig.STATE_DIR_CONFIG, "/var/lib/orders-normalizer/state");

        KafkaStreams streams = new KafkaStreams(topology, props);
        streams.setStateListener((newState, oldState) ->
                System.out.printf("Kafka Streams state: %s -> %s%n",
                        oldState, newState));

        Runtime.getRuntime().addShutdownHook(new Thread(streams::close));
        streams.start();
    }
}
~~~

This example uses modern Kafka Streams APIs; exact imports and signatures must match your project's dependency version. When running multiple processes on the same host, each process needs its own state.dir. In containers, mount a local volume if state should persist across restarts; Kafka changelogs remain the durable recovery source for logged state stores.

If the orders topic has 9 partitions and one instance sets num.stream.threads=3, this simple topology creates roughly 9 tasks in the source subtopology; each thread can receive roughly 3 tasks. Running another instance with the same application.id splits active tasks across instances without creating more tasks if partition counts stay unchanged.

topology.describe() describes the processor graph and subtopologies, not a report of which thread/instance currently owns each task. To observe runtime assignment, use Kafka Streams metadata APIs, JMX metrics, and lifecycle logs matching your deployed version.

## 10. Rebalancing and Task Migration

Kafka Streams rebalances when membership or assignment conditions change, such as:

- An application instance starts or stops.
- A stream thread fails or is added/removed via configuration/restarts.
- Input topic partitions or subscriptions change.
- An instance misses heartbeats or fails to respond to the group protocol.
- Topology/internal topic changes alter the task set.

During a rebalance, tasks can be revoked from old threads and assigned to new threads/instances. For stateful tasks, the new instance must restore state from valid local state, standbys, or changelog topics before normal processing resumes.

~~~mermaid
sequenceDiagram
    participant A as Instance A / Thread 1
    participant G as Streams group coordinator
    participant B as Instance B / Thread 1
    participant K as Changelog topic

    A->>G: Membership change / rebalance
    G-->>A: Revoke task 0_2
    G-->>B: Assign task 0_2
    B->>K: Restore state if required
    K-->>B: Changelog records
    B->>B: Promote task to active and resume processing
~~~

Recovery time depends on state size, changelog read speed, disk, network, cache, and standby lag. Having nearly synced standbys cuts restore duration, though it does not eliminate rebalances or all failure modes.

Avoid restarting all instances simultaneously when state is large unless necessary. Rolling restarts, graceful closes, and monitoring task migration reduce how many tasks must restore at once.

## 11. State Stores, Changelogs, and Task Ownership

State stores are tied to tasks/partitions so each task maintains its corresponding slice of state. For example, aggregating order counts per customer stores state partitioned by key partition. Kafka Streams can create changelog topics to record state store updates, enabling state recovery if local disk is lost or tasks move instances.

Components:

- Local state store: on-disk state on the instance, typically using RocksDB for default persistent stores.
- Changelog topic: Kafka log storing state store updates for restoration.
- Active task: processes inputs and updates the state store.
- Standby task: reads the changelog to keep a near-latest state copy.
- Restore consumer: reads the changelog when a task needs to restore state.

Changelog partitioning aligns with tasks/state stores. Do not delete changelog topics or alter cleanup/retention arbitrarily; losing changelogs when local state is gone can prevent tasks from restoring intended state.

num.standby.replicas is only one part of availability. You still need suitable replication factors and ISR for internal topics, durable disks, rack/zone placement, restore lag monitoring, and recovery runbooks.

## 12. Observing Tasks and Threads in Production

Monitor at thread, task, and application levels:

| Group | Metrics/States to Track | Meaning |
|---|---|---|
| Application | RUNNING, REBALANCING, ERROR, NOT_RUNNING | Whether the app is operating steadily |
| Stream thread | Alive thread count, thread state, uncaught exceptions | Detects dead threads or halted processing |
| Task | Active/standby count, tasks created/closed, task migrations | Checks assignment and workload balance |
| Processing | Records processed, process latency, punctuate latency | Identifies slow processors |
| Consumer | Records consumed, poll latency, commit latency, lag | Detects input falling behind |
| State | Restore rate, restore latency, standby lag, state size | Estimates recovery readiness |
| Rebalance | Rebalance count and duration | Detects group churn |
| Internal topics | Changelog/repartition throughput, under-replicated partitions | Detects bottlenecks or state risks |

Exact metric names and tags can vary across Kafka Streams versions and metrics reporters. Use JMX or your application's metrics integration, and avoid hardcoding dashboards against unverified metric names for your running version.

Logs should include application.id, client.id, thread name, task ID, topic/partition, and event ID if available. Do not log sensitive payloads. When task migration happens, these fields link processor errors to specific instances/threads.

## 13. Troubleshooting Workload Distribution

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| Some threads idle | Fewer tasks than threads or assignment left no tasks for those threads | Check task counts per subtopology and input partitions |
| One thread has too many tasks | Too few total threads, many partitions/tasks, or imbalanced assignment/capacity | Monitor process latency, CPU, and task assignment; increase threads/instances if parallelism remains |
| Adding instances does not boost throughput | Task count is already saturated or bottleneck is in processors/state/brokers | Inspect task parallelism and per-task processing time |
| One task processes slowly | Key skew, hot partition, large state, or heavy logic | Check key distribution, record rate, and processor latency |
| Frequent rebalances | Instance restarts, thread deaths, slow polls/processing, or unstable infra | Inspect state transitions, uncaught exceptions, heartbeats, and processing time |
| Slow state restoration | Large changelog, standby lag, slow disk/network | Monitor restore rate, state size, and changelog throughput |
| Join fails to run/start | Input topics not co-partitioned or incompatible key serde/partitioner | Inspect partition counts, keys, and repartition topology |
| Task moves instance and produces duplicates | Reprocessing within commit/rebalance window or non-idempotent external side effects | Review processing guarantees and side-effect idempotency |

When diagnosing, start from Topology.describe() to see how many subtopologies and repartition boundaries exist. Then compare source/repartition topic partition counts against runtime task counts, thread counts, and per-instance assignments.

## 14. Common Misconceptions

- **"One stream thread equals one task."** One thread can run multiple tasks; tasks are the logical units tied to partitions.
- **"Increasing num.stream.threads increases task count."** Threads only add execution capacity; task count depends on topology and partitions.
- **"Every topic always produces one task."** A multi-partition topic creates multiple tasks for a subtopology; multiple topics can be paired by partition index.
- **"Adding instances always increases throughput."** If task count is exhausted or the bottleneck lies elsewhere, new instances may sit idle.
- **"Task ID is the thread ID."** Task IDs identify subtopology/partition; threads can change after rebalances.
- **"Standby tasks process business records alongside active tasks."** Standbys primarily maintain state from changelogs to assist failover.
- **"GlobalKTable is partitioned like KTable."** GlobalKTable is replicated completely on every instance via GlobalStreamThread.
- **"Increasing partitions does not affect key ordering."** Hash mappings can change; events with the same key may land on different partitions afterward.
- **"Topology.describe() shows runtime assignment."** It describes the graph/subtopologies, not live task placement.

## 15. Design and Operations Checklist

- [ ] Identify source topics, partition counts, and task counts per subtopology.
- [ ] Distinguish application instance, StreamThread, StreamTask, and GlobalStreamThread.
- [ ] Share application.id across instances of one logical application; isolate IDs between environments/independent apps.
- [ ] Size num.stream.threads based on CPU and concurrently runnable tasks.
- [ ] Avoid setting threads far above task count without clear justification.
- [ ] Check co-partitioning for joins and repartition when key/partitioning changes are needed.
- [ ] Evaluate ordering/key/state impacts before expanding partitions.
- [ ] Choose num.standby.replicas based on RTO, state size, and independent instance count.
- [ ] Protect changelog/repartition topics with proper replication, ACLs, and cleanup policies.
- [ ] Provide separate, sufficiently sized state.dir paths per instance.
- [ ] Monitor task assignment, thread states, rebalances, consumer lag, and state restoration.
- [ ] Test instance restarts, thread failures, rebalances, and state restoration.
- [ ] Keep external side effects idempotent if tasks can reprocess records.

Kafka Streams uses tasks to partition a topology and stream threads to run those tasks on each application instance. Task count defines the logical parallelism ceiling; thread and instance counts determine execution resources available for those tasks. Active/standby tasks together with changelog topics maintain and restore state across rebalances. When designing, calculate tasks per subtopology, ensure co-partitioning for joins, and scale based on actual task count rather than merely adding threads or containers.
