# Responsibilities of the broker, controller, and client

A Kafka cluster consists of broker processes, a controller quorum under the KRaft architecture, and client applications. These three components work together to store events, manage metadata, and provide interfaces for sending and reading data. Understanding responsibility boundaries helps identify the right place to inspect when a producer fails to send, a consumer loses partitions, or the cluster becomes unstable.

Kafka can be envisioned as two operating planes:

- **Data plane:** brokers receive, store, replicate, and serve records in topic partitions.
- **Control plane:** controllers manage cluster metadata, broker status, replicas, and partition leadership.
- **Client:** producer, consumer, or AdminClient applications use metadata to send requests directly to the appropriate broker.

In modern Kafka using KRaft, the controller quorum manages metadata directly inside Kafka through a Raft-based consensus mechanism. ZooKeeper is no longer a required coordination component of this architecture.

## 1. Architectural overview

A cluster typically has multiple brokers to store partitions and a controller quorum to maintain metadata. Applications connect to the cluster through the Kafka client library.

```mermaid
flowchart TB
    subgraph Apps["Applications"]
        P["Producer"]
        C["Consumer"]
        A["AdminClient"]
    end

    subgraph Data["Data plane - Kafka brokers"]
        B1["Broker 1\nPartition leader"]
        B2["Broker 2\nPartition follower / leader"]
        B3["Broker 3\nPartition follower / leader"]
    end

    subgraph Control["Control plane - KRaft controller quorum"]
        K1["Controller leader"]
        K2["Controller follower"]
        K3["Controller follower"]
    end

    P -->|"Produce to leader"| B1
    C -->|"Fetch from broker owning partition"| B2
    A -->|"Admin requests"| B3
    B1 <-->|"Replica fetch / replication"| B2
    B2 <-->|"Replica fetch / replication"| B3
    K1 <-->|"Replicate metadata log"| K2
    K1 <-->|"Replicate metadata log"| K3
    K1 -.->|"Metadata and state changes"| B1
    K1 -.->|"Metadata and state changes"| B2
    K1 -.->|"Metadata and state changes"| B3
```

The diagram is conceptual: a broker can simultaneously be the leader of one partition and a follower of another. The controller leader coordinates metadata; the controller does not sit in the middle to forward every record sent by a producer or read by a consumer.

## 2. Broker: storing and serving data

A broker is a Kafka server participating in the cluster. Each broker has a unique node identifier, stores assigned partition data, and serves requests from clients or other brokers.

### 2.1. Managing partitions and logs

A topic is divided into partitions. A partition is an append-only log in which each record has a sequential offset within that partition. A broker can store multiple partitions from multiple topics on disk.

For each partition replica:

- **Leader replica** receives write requests from producers and typically serves read requests.
- **Follower replica** fetches data from the leader to maintain a copy.
- **ISR (In-Sync Replicas)** is the set of replicas keeping up with the leader according to the criteria Kafka uses at that time.

For example, topic `orders` has partition 0 with a replication factor of 3. The three replicas may reside on three different brokers. If broker 1 holds the leader, producers send records for partition 0 to broker 1; followers on the other brokers replicate data from the leader.

The broker leader assigns offsets to records in the partition. An offset is not a topic-wide sequence number and must not be used to compare order between two different partitions.

### 2.2. Receiving writes and serving reads

When receiving a Produce request, the broker leader validates the request, appends the records to the log, and processes the acknowledgment requirement according to producer configuration and replication state. With `acks=all`, the response is sent after acknowledgment conditions based on ISR and `min.insync.replicas` are met. This configuration helps control data durability but can cause requests to fail when the ISR count drops below the required threshold.

When receiving a Fetch request, the broker serves data from the partition the client needs to read. Consumers typically fetch from the broker that is the partition leader; depending on the version and configuration, Kafka also supports mechanisms to read from an eligible replica.

A broker is also responsible for:

- Writing and reading log segments, indexes, and local partition metadata.
- Applying retention or log compaction according to topic configuration.
- Tracking replicas and exchanging replication data with other brokers.
- Enforcing authentication, authorization, quotas, and request limits as configured.
- Performing certain partition-bound coordination roles, such as group coordinator or transaction coordinator.

### 2.3. A broker leader is not the controller

These two leader concepts have different scopes:

| Concept | Scope | Responsibility |
|---|---|---|
| Controller leader | Entire cluster metadata quorum | Coordinates metadata, brokers, and partition state |
| Partition leader | A specific partition | Receives writes and serves data for that partition |

A cluster has one controller leader at a time in the KRaft quorum, but has many partition leaders simultaneously. Partition leaders can reside on different brokers to distribute load.

When a broker fails, the controller handles metadata changes and the process of electing a new leader based on replica state. The broker elected as partition leader then continues serving data requests. The controller itself does not become the storage or processing place for all partition data.

## 3. Controller: managing metadata and cluster state

The controller handles the control plane. In the KRaft architecture, nodes with the controller role form a quorum and maintain the metadata log using the Raft mechanism.

### 3.1. What does metadata include?

Metadata describes the structure and state of the cluster, for example:

- Which brokers are participating in the cluster and their identifying information.
- Which topics exist and which partitions each topic has.
- Which broker each partition's replicas are placed on.
- Which broker is currently the leader of each partition and which replicas belong to the ISR.
- Topic configurations, cluster configurations, and related administrative metadata.

Metadata is distinct from event data. An `OrderCreated` record belongs to a partition's log on a broker; the information that partition 0 belongs to topic `orders` and which brokers hold its replicas is metadata managed by the controller.

### 3.2. KRaft controller quorum

In KRaft, controllers maintain an ordered metadata log. One controller is elected as the quorum leader; the remaining controllers follow and replicate the metadata log. Metadata changes are recorded via the quorum mechanism before being considered committed.

The quorum requires a majority of nodes to continue accepting metadata changes. For example:

| Number of controller voters | Minimum votes for majority | Number of nodes that can be lost while retaining majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

The table above assumes voters operate independently without complex network partition issues. Losing a controller majority can prevent the cluster from committing new metadata changes, even if brokers are still running and some already-stored data can still be served. Exact serving capability depends on the state of the cluster, brokers, partitions, and requests.

The number of controller voters is not the topic replication factor. The controller quorum protects metadata; the replication factor protects the data copies of each partition. The two mechanisms have separate goals and modes of operation.

### 3.3. Main tasks of the controller

The controller coordinates cluster-level changes, including:

1. Receiving and managing broker registration information and status.
2. Managing topic, partition, replica assignment, and configuration metadata.
3. Monitoring partition state, updating leaders and ISR based on broker reports.
4. Coordinating partition leader transitions when a broker stops, recovers, or requires reassignment.
5. Propagating metadata changes so brokers and clients can update how they route requests.

When a broker disconnects, the controller detects the broker state change via the cluster's heartbeat and timeout mechanisms. Depending on available replicas and configuration policies, the controller coordinates leader election or updates partition state. The new broker acting as leader will continue accepting writes for the partition after metadata is updated.

The controller does not read individual events to make business decisions, does not run order-processing logic, and does not replace consumers.

## 4. Client: applications using Kafka

A client is a component outside the Kafka server, typically using the Kafka client library to communicate with the cluster. The three common groups are producer, consumer, and AdminClient.

### 4.1. Producer client

The producer is responsible for converting application data into Kafka records and sending them to a topic. Key tasks include:

- Serializing keys and values into bytes.
- Selecting a partition based on the partitioner, key, or explicit application specification.
- Grouping records into batches and optionally compressing them before sending.
- Connecting to the broker leader of the target partition.
- Handling retries, timeouts, metadata refreshes, and error responses.
- Managing idempotence or transactions if the application enables those mechanisms.

The producer does not send every record to the controller so the controller can pick a broker. The client fetches topic metadata, determines the target partition, and sends the request directly to the broker that is the leader of that partition.

Java producer example:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

try (KafkaProducer<String, String> producer =
        new KafkaProducer<>(props)) {
    ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", "order-1001", "OrderCreated");
    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            exception.printStackTrace();
            return;
        }
        System.out.printf(
                "topic=%s partition=%d offset=%d%n",
                metadata.topic(),
                metadata.partition(),
                metadata.offset()
        );
    });
}
```

The snippet illustrates how a producer sends a keyed record to a topic and receives the resulting metadata. In a real application, error handling, timeouts, callbacks, and producer lifecycle must be managed appropriately for the framework in use.

### 4.2. Consumer client

The consumer reads records from partitions and converts the data into application objects. The consumer is responsible for:

- Fetching metadata and sending Fetch requests to the appropriate broker.
- Calling `poll()` to receive records.
- Deserializing keys and values.
- Tracking the current read position and committing offsets according to policy.
- Joining a consumer group, sending heartbeats, and handling rebalances.
- Executing the application's business logic.

In a consumer group, partitions are distributed among member consumers according to the assignment protocol. A consumer processes data for its assigned partitions and commits offsets to Kafka when appropriate. The group coordinator running on a broker manages group membership and offsets; this is a broker-level role, not the KRaft controller leader.

Condensed Java consumer example:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

try (KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrder(record.value());
        }

        consumer.commitSync();
    }
}
```

This is an example illustrating a synchronous read-and-commit flow. If `processOrder()` fails, the application needs to clearly define how to handle the error before committing. In production, retries, dead-letter topics, idempotency, and processing time between polls must be considered.

### 4.3. AdminClient

AdminClient performs administrative operations through the Kafka protocol, for example:

- Creating, deleting, or describing topics.
- Reading topic and cluster configurations.
- Inspecting consumer groups and offsets.
- Requesting partition or replica assignment changes when supported.
- Performing other administrative operations according to broker version and granted permissions.

AdminClient is a client library inside an application or administrative tool. It sends requests to a broker; the broker handles them or forwards the appropriate control request to the controller. AdminClient is not a controller node and does not maintain the metadata quorum itself.

## 5. How does a client connect to a broker?

### 5.1. Bootstrap is only the initial entry point

The `bootstrap.servers` configuration provides one or more broker addresses for the client to initiate a connection. The client does not need to know all brokers and the leader of each partition in advance.

Common connection flow:

1. The client connects to a broker listed in `bootstrap.servers`.
2. The client requests metadata about the cluster, topics, and partitions it needs to use.
3. The broker returns the necessary metadata, including leader information and advertised broker addresses.
4. The producer or consumer connects directly to the broker serving the corresponding partition.
5. When metadata changes, the client updates its metadata and reroutes requests.

Therefore, the broker used for bootstrapping is not necessarily the broker receiving all Produce or Fetch requests. If the bootstrap broker stops after the client has fetched metadata, the client can continue working with other brokers; when a metadata refresh is needed, the client uses the remaining reachable addresses.

### 5.2. Listeners and advertised addresses

A broker can open multiple listeners for different networks or purposes. `advertised.listeners` defines the addresses that the broker publishes to clients after clients fetch metadata. These addresses must be reachable from the corresponding client's network.

A common error is when a client can connect to the bootstrap broker but subsequently cannot connect to the leader broker because metadata returns a hostname or port that is not routable from the client environment. When encountering this kind of error, check:

- The addresses and ports in `bootstrap.servers`.
- The listeners the broker is opening.
- The `advertised.listeners` addresses returned.
- DNS, firewalls, NAT, container networking, and TLS hostname verification.
- Whether the client is using an internal listener or an external listener.

In KRaft, the listener dedicated to the controller quorum is the coordination channel between controllers and brokers per cluster configuration. Normal producer/consumer applications connect through a client or inter-broker listener per network design; do not use the controller listener as a bootstrap endpoint for applications.

## 6. Coordination flow when a producer sends a record

Suppose a producer sends an `OrderCreated` event to topic `orders` with key `order-1001`:

```mermaid
sequenceDiagram
    participant P as Producer client
    participant B0 as Bootstrap broker
    participant B1 as Partition leader
    participant B2 as Follower broker
    participant K as KRaft controller

    P->>B0: Connect and request metadata
    B0-->>P: Topic metadata, partition leader
    P->>B1: Produce record to partition leader
    B1->>B2: Replicate record
    B2-->>B1: Replica fetch / acknowledge progress
    B1-->>P: Produce response per acks
    Note over K: Controller manages metadata and cluster state
    K-->>B1: Updated metadata when changes occur
```

The actual sequence of replication and responses depends on `acks`, ISR, `min.insync.replicas`, version, and cluster state. The diagram highlights the roles: the producer chooses the target based on metadata, the broker leader processes the record, followers replicate, and the controller maintains cluster state.

## 7. Coordination flow when a consumer reads data

With a consumer group, the consumer first connects to a broker to fetch metadata and join the group. The group coordinator manages membership and the rebalance process. After receiving a partition assignment, the consumer fetches records from the broker owning the corresponding partition.

```mermaid
sequenceDiagram
    participant C as Consumer client
    participant G as Broker - group coordinator
    participant B as Partition leader broker

    C->>G: Join group / heartbeat
    G-->>C: Group coordination and assignment
    C->>B: Fetch from assigned partition
    B-->>C: Records and offsets
    C->>G: Commit offset
    G-->>C: Commit response
```

The group coordinator and the controller have different responsibilities:

- The group coordinator is a role performed by a broker for a consumer group; it tracks members, coordinates rebalances, and stores group offsets.
- The KRaft controller manages cluster-level metadata, including broker, topic, and partition states.
- The consumer client executes business processing, polls records, and decides when to commit according to application configuration.

Do not equate the group coordinator with the controller leader just because both have "coordinator" or "controller" in their role names.

## 8. How are brokers and controllers deployed on nodes?

KRaft allows a node to run the broker role, controller role, or both combined. Choosing a model depends on cluster scale, availability requirements, and operations.

| Model | Characteristics | Suitable for |
|---|---|---|
| Combined broker/controller | A single node both serves data and participates in the controller quorum | Local development, testing, or small environments |
| Dedicated broker | Node focuses on storing partitions and serving clients | Clusters needing to scale data plane capacity independently |
| Dedicated controller | Node focuses on maintaining the metadata quorum | Production environments needing to isolate coordination and data load |

In production, it is usually advisable to deploy a dedicated group of controllers, typically 3 or 5 voters, and separate brokers. This prevents data read/write load from competing directly for resources with the controller quorum. However, actual design also depends on availability requirements, failure domains, resources, and recommendations for the Kafka version.

With the combined model, a single node both stores partitions and participates in the quorum. It is convenient for personal machines and labs, but when the node is overloaded or stops, both the data plane and control plane can be affected.

When configuring KRaft, each node needs a unique identifier and must declare roles matching the deployment model. Controller nodes must agree on quorum configuration and connection details per the Kafka version. Do not mix ZooKeeper mode configuration with KRaft configuration in the same cluster.

## 9. What happens when a component fails?

| Failure | Primary responsible component | Observable impact |
|---|---|---|
| A broker stops | Controller monitors state and coordinates metadata; other brokers continue serving remaining replicas | Partition leaders may be re-elected; clients refresh metadata and retry |
| A partition leader stops | Controller coordinates leader election; an elected follower can take over | Produce/Fetch temporarily interrupted during the transition |
| A follower falls behind | Broker replication and controller metadata coordinate to update ISR state | ISR shrinks; requests requiring `acks=all` may be rejected if `min.insync.replicas` is not met |
| Controller leader stops while quorum keeps majority | Controller quorum elects a new leader | Control plane may be briefly interrupted during election; running brokers can continue some data operations |
| Loss of controller voter majority | KRaft quorum cannot commit new metadata | Metadata operations and some cluster activities are restricted; quorum must be restored |
| Producer loses connection to broker | Producer client and broker | Client retries, refreshes metadata, or returns an error after timeout |
| Consumer leaves group | Group coordinator and consumer group | Rebalance occurs and partition assignments change |

Distinguish between the ability to serve data and the ability to change metadata. A broker may still be running and storing data when the controller quorum encounters an issue, but the cluster cannot perform all administrative operations or react to new state changes.

Read/write availability in each scenario depends on the state of the partition leader, ISR, acknowledgment configuration, Kafka version, and timing of the failure. Do not assume that losing the controller quorum immediately stops all data requests, or that a running broker means the cluster can still recover every partition.

## 10. Responsibility assignment matrix

| Task | Broker | Controller | Client |
|---|---|---|---|
| Store partition logs | Primary | Does not store user records like a broker | No |
| Receive Produce/Fetch requests | Primary | Not in the normal data path | Sends requests |
| Replicate partition replicas | Leader/followers perform this | Manages related metadata and state | No |
| Manage cluster metadata | Receives and applies metadata | Primary | Reads metadata for routing |
| Manage partition leaders | Serves when holding leader | Coordinates state and leader changes | Updates routing |
| Consumer group | Broker can act as group coordinator | Not the group coordinator | Joins group and processes records |
| Serialize/deserialize records | Stores and transfers bytes | No | Primary |
| Business logic | No | No | Primary |
| Create topics or inspect configs | Handles Admin requests | Performs appropriate metadata changes | AdminClient sends requests |

## 11. Misconceptions to avoid

**Confusing the controller leader with a partition leader.** The controller leader coordinates metadata for the entire cluster; a partition leader serves data for one partition. A cluster has one controller leader but many partition leaders.

**Assuming clients always send records to the bootstrap broker.** A bootstrap broker is only an entry point to fetch metadata. Producers send records to the broker leader of the target partition.

**Assuming the controller processes every record.** The controller processes metadata and cluster state. Brokers are what receive, store, replicate, and serve records.

**Assuming the group coordinator is the KRaft controller.** The group coordinator is a broker-level role for consumer groups; the KRaft controller manages the metadata quorum.

**Assuming replication factor and controller voter count are the same.** Replication factor determines the number of replicas for a partition; controller voters determine the size of the metadata quorum.

**Assuming clients do not need to refresh metadata.** When a broker or partition leader changes, stale metadata may no longer be accurate. Clients need to refresh and reroute requests, typically combined with retries according to client library policy.

## 12. Conclusion

When analyzing a Kafka cluster, identify which component is responsible for the issue:

- Record write/read errors, disk, replicas, or request latency: start with the relevant broker and partitions.
- Topic changes, broker membership, leader election, or metadata quorum: look at the controller and KRaft.
- Serialization, partitioning, retry, poll, commit, or business processing errors: check the producer/consumer client.
- Group join, rebalance, or offset commit errors: check both the consumer client and the broker acting as group coordinator.

Brokers provide the data plane, the controller maintains the control plane, and clients connect those two parts with applications. This boundary is the foundation for systematically deploying, monitoring, and troubleshooting Kafka.
