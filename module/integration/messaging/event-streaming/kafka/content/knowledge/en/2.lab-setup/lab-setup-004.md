# Setting Up a Multi-Broker and Multi-Controller Cluster for Failure Simulation

## Objectives

In this lab, you deploy a Kafka cluster running KRaft with three dedicated controllers and three brokers. After verifying producers, consumers, partitions, and replicas, you intentionally stop individual brokers or controllers to observe leader election, quorum maintenance, and data protection.

Upon completing this lab, you will be able to:

- Distinguish the controller's metadata coordination role from the broker's role of storing and serving records.
- Explain why KRaft requires a controller quorum and why a three-controller cluster tolerates one stopped controller.
- Configure separate listeners for intra-Docker network communication and host-machine connections.
- Create a topic with a replication factor of three and inspect leader, replica, and ISR states.
- Observe the impact of broker and controller failures on reads, writes, and metadata operations.

## 1. Lab Architecture

KRaft replaces ZooKeeper with a metadata log managed by a controller quorum. In this model, controllers are dedicated to processing metadata and coordinating the cluster; brokers are dedicated to handling client requests, storing partitions, and replicating records. Nodes have unique `node.id` values across the entire cluster.

```mermaid
flowchart TB
    P[Producer / Consumer]
    subgraph CTRL[Controller quorum - KRaft]
        C1[controller-1\nnode.id=1]
        C2[controller-2\nnode.id=2]
        C3[controller-3\nnode.id=3]
        C1 <--> C2
        C2 <--> C3
        C1 <--> C3
    end
    subgraph DATA[Broker cluster]
        B1[broker-1\nnode.id=4]
        B2[broker-2\nnode.id=5]
        B3[broker-3\nnode.id=6]
        B1 <--> B2
        B2 <--> B3
        B1 <--> B3
    end
    P --> B1
    P --> B2
    P --> B3
    DATA <--> CTRL
```

| Component | Count | Role |
|---|---:|---|
| Controller | 3 | Elects controller leader, stores and synchronizes the metadata log, coordinates metadata changes |
| Broker | 3 | Stores partitions, handles client requests, performs replication, and serves consumers |
| Client | As needed | Connects to one or more brokers via `bootstrap.servers` |

Three controllers form a quorum with a majority of two nodes. When one controller stops, the remaining two nodes can still maintain quorum. When two controllers stop, the single remaining node lacks a majority to continue processing metadata changes. The cluster uses three brokers so that each partition of the test topic can have three replicas, one on each broker.

The lab uses a static KRaft quorum so initialization is easy to observe: every node declares the same `KAFKA_CONTROLLER_QUORUM_VOTERS` list. Kafka also supports a dynamic controller quorum; the two modes differ in how they bootstrap and manage members, so do not configure both quorum styles simultaneously for the same cluster.

## 2. Environment Preparation

You need:

- Docker Desktop or Docker Engine running and Docker Compose v2 (`docker compose version`).
- Ports `29092`, `39092`, and `49092` available on the host machine.
- Sufficient memory to run six Kafka processes in containers. When Docker lacks RAM, nodes may start slowly or be killed by the operating system.
- A terminal opened in the directory where you want to save `compose.yaml`.

The example below uses the official `apache/kafka:4.4.0` image, three controllers, and three brokers. All nodes share a single `CLUSTER_ID`, but each node has its own `node.id` and data volume. Controllers only open an internal coordination listener. Brokers open two listeners: `PLAINTEXT` for containers on the Docker network and `PLAINTEXT_HOST` for applications running on the host machine.

## 3. Declaring the Cluster with Docker Compose

Create `compose.yaml` with the following contents:

```yaml
name: kafka-kraft-lab

x-controller-env: &controller-env
  CLUSTER_ID: "4L6g3nShT-eMCtK--X86sw"
  KAFKA_PROCESS_ROLES: controller
  KAFKA_LISTENERS: "CONTROLLER://:9093"
  KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
  KAFKA_CONTROLLER_QUORUM_VOTERS: "1@controller-1:9093,2@controller-2:9093,3@controller-3:9093"
  KAFKA_INTER_BROKER_LISTENER_NAME: PLAINTEXT
  KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: "CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT"
  KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0

x-broker-env: &broker-env
  CLUSTER_ID: "4L6g3nShT-eMCtK--X86sw"
  KAFKA_PROCESS_ROLES: broker
  KAFKA_INTER_BROKER_LISTENER_NAME: PLAINTEXT
  KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
  KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: "CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT"
  KAFKA_CONTROLLER_QUORUM_VOTERS: "1@controller-1:9093,2@controller-2:9093,3@controller-3:9093"
  KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 3
  KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 3
  KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 2
  KAFKA_MIN_INSYNC_REPLICAS: 2
  KAFKA_DEFAULT_REPLICATION_FACTOR: 3
  KAFKA_NUM_PARTITIONS: 6
  KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0

services:
  controller-1:
    image: apache/kafka:4.4.0
    hostname: controller-1
    environment:
      <<: *controller-env
      KAFKA_NODE_ID: 1
    volumes:
      - controller-1-data:/var/lib/kafka/data

  controller-2:
    image: apache/kafka:4.4.0
    hostname: controller-2
    environment:
      <<: *controller-env
      KAFKA_NODE_ID: 2
    volumes:
      - controller-2-data:/var/lib/kafka/data

  controller-3:
    image: apache/kafka:4.4.0
    hostname: controller-3
    environment:
      <<: *controller-env
      KAFKA_NODE_ID: 3
    volumes:
      - controller-3-data:/var/lib/kafka/data

  broker-1:
    image: apache/kafka:4.4.0
    hostname: broker-1
    ports:
      - "29092:9092"
    environment:
      <<: *broker-env
      KAFKA_NODE_ID: 4
      KAFKA_LISTENERS: "PLAINTEXT://:19092,PLAINTEXT_HOST://:9092"
      KAFKA_ADVERTISED_LISTENERS: "PLAINTEXT://broker-1:19092,PLAINTEXT_HOST://localhost:29092"
    depends_on:
      - controller-1
      - controller-2
      - controller-3
    volumes:
      - broker-1-data:/var/lib/kafka/data

  broker-2:
    image: apache/kafka:4.4.0
    hostname: broker-2
    ports:
      - "39092:9092"
    environment:
      <<: *broker-env
      KAFKA_NODE_ID: 5
      KAFKA_LISTENERS: "PLAINTEXT://:19092,PLAINTEXT_HOST://:9092"
      KAFKA_ADVERTISED_LISTENERS: "PLAINTEXT://broker-2:19092,PLAINTEXT_HOST://localhost:39092"
    depends_on:
      - controller-1
      - controller-2
      - controller-3
    volumes:
      - broker-2-data:/var/lib/kafka/data

  broker-3:
    image: apache/kafka:4.4.0
    hostname: broker-3
    ports:
      - "49092:9092"
    environment:
      <<: *broker-env
      KAFKA_NODE_ID: 6
      KAFKA_LISTENERS: "PLAINTEXT://:19092,PLAINTEXT_HOST://:9092"
      KAFKA_ADVERTISED_LISTENERS: "PLAINTEXT://broker-3:19092,PLAINTEXT_HOST://localhost:49092"
    depends_on:
      - controller-1
      - controller-2
      - controller-3
    volumes:
      - broker-3-data:/var/lib/kafka/data

volumes:
  controller-1-data:
  controller-2-data:
  controller-3-data:
  broker-1-data:
  broker-2-data:
  broker-3-data:
```

Key configurations:

| Setting | Meaning |
|---|---|
| `KAFKA_PROCESS_ROLES` | Separates nodes into `controller` or `broker`; the lab does not use combined-role nodes |
| `KAFKA_NODE_ID` | Unique ID of each node: controllers `1–3`, brokers `4–6` |
| `KAFKA_CONTROLLER_QUORUM_VOTERS` | List of three controllers and their quorum listener addresses; must be identical on all nodes |
| `KAFKA_CONTROLLER_LISTENER_NAMES` | Listener name used for broker/controller communication |
| `KAFKA_INTER_BROKER_LISTENER_NAME` | Listener brokers use to exchange data with one another |
| `KAFKA_ADVERTISED_LISTENERS` | Addresses Kafka returns in metadata so clients connect to the right broker |
| `KAFKA_MIN_INSYNC_REPLICAS` | Minimum ISR level for writes with `acks=all` when a topic uses this setting |
| `CLUSTER_ID` | Cluster identifier; all nodes must be formatted with the same cluster ID |

Two bootstrap addresses depend on where the application runs:

| Where Client Runs | `bootstrap.servers` |
|---|---|
| Inside the Docker network | `broker-1:19092,broker-2:19092,broker-3:19092` |
| On the host machine | `localhost:29092,localhost:39092,localhost:49092` |

Kafka clients use the bootstrap address to fetch metadata, then connect directly to the broker specified in metadata. Therefore, `advertised.listeners` must contain hostnames and ports that the client can actually reach. An application inside Docker cannot use `localhost:29092` to reach brokers on its host; that application must use the service names and internal listener.

## 4. Starting and Verifying the Cluster

From the directory containing `compose.yaml`, start the six nodes:

```bash
docker compose up -d
docker compose ps
```

`depends_on` only ensures controller containers are launched before brokers; it does not guarantee controllers have elected a leader or are ready to serve requests. If check commands run too early, inspect the logs and retry shortly:

```bash
docker compose logs --tail=100 controller-1 controller-2 controller-3 broker-1 broker-2 broker-3
```

Check the controller quorum from a broker container:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-metadata-quorum.sh --bootstrap-controller controller-1:9093 describe --status
```

The output should show a valid `LeaderId`, `CurrentVoters` containing three controllers, and the metadata log high watermark. Any active controller can be used as the bootstrap address.

Verify the brokers accepting requests:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-broker-api-versions.sh --bootstrap-server broker-1:19092,broker-2:19092,broker-3:19092
```

The output lists broker IDs `4`, `5`, and `6`. If a node is missing, check its logs and verify the node ID, cluster ID, quorum voter list, and DNS name in the Docker network.

## 5. Creating a Topic and Observing Replication

Create topic `orders` with six partitions, replication factor three, and `min.insync.replicas=2`:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-1:19092,broker-2:19092,broker-3:19092 --create --topic orders --partitions 6 --replication-factor 3 --config min.insync.replicas=2
```

Inspect topic state:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-1:19092 --describe --topic orders
```

Reading the columns in the output:

- `Partition`: partition index within the topic.
- `Leader`: broker currently handling read/write requests for that partition.
- `Replicas`: brokers storing copies of the partition.
- `Isr`: replicas currently in sync with the leader and eligible to participate in safe leader election.

With three brokers and a replication factor of three, each partition has one replica on each broker. When the cluster is healthy, each partition's ISR normally includes all three broker IDs `4,5,6`. Leaders can differ across partitions.

Open a console producer in one terminal:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server broker-1:19092,broker-2:19092,broker-3:19092 --topic orders --producer-property acks=all
```

Enter a few lines, such as `order-1001 created`, `order-1002 paid`, then press `Ctrl+C` to exit the producer. Open another terminal and read the data:

```bash
docker compose exec broker-2 /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server broker-1:19092,broker-2:19092,broker-3:19092 --topic orders --from-beginning
```

The consumer will read back the written records and continue waiting for new ones. Press `Ctrl+C` to stop the consumer.

If a Spring Boot application runs directly on the host machine, configure the bootstrap servers as follows:

```properties
spring.kafka.bootstrap-servers=localhost:29092,localhost:39092,localhost:49092
spring.kafka.producer.acks=all
```

If the Spring Boot application also runs inside the Docker Compose network, use `broker-1:19092,broker-2:19092,broker-3:19092` instead of the `localhost` addresses.

## 6. Simulating Broker Failures

### 6.1. Stopping One Broker

Stop `broker-1`:

```bash
docker compose stop broker-1
```

Re-check the topic via `broker-2`:

```bash
docker compose exec broker-2 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-2:19092 --describe --topic orders
```

Observe the leader of several partitions. With replicas still in sync, Kafka can elect new leaders on `broker-2` or `broker-3`. Each partition's ISR typically shrinks from three to two. Because `min.insync.replicas=2`, a producer using `acks=all` can still write while the remaining two replicas stay in sync.

Restart `broker-1`:

```bash
docker compose start broker-1
```

Wait for the broker to re-register and replicas to catch up. Rerun `--describe`; the ISR will expand again once the replica finishes synchronizing. Simply having the container in a running state does not mean data has fully caught up.

### 6.2. Stopping Two Brokers to Test `min.insync.replicas`

After `broker-1` has recovered and all ISRs are back to three, stop `broker-1` and `broker-2`:

```bash
docker compose stop broker-1 broker-2
```

`broker-3` still holds one replica for each partition. Open a producer targeting `broker-3` and require `acks=all`:

```bash
docker compose exec broker-3 /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server broker-3:19092 --topic orders --producer-property acks=all
```

Write a test record. Because the ISR has only one replica left while the topic requires at least two, Kafka rejects the write with an error related to `NotEnoughReplicas`. This mechanism prioritizes the configured durability condition over acknowledging a record when the in-sync replica count falls below the threshold.

Restore both brokers:

```bash
docker compose start broker-1 broker-2
```

Wait for both brokers to catch up and verify the ISR before continuing the lab.

## 7. Simulating Controller Quorum Failures

Controllers manage metadata and cluster state. With three voters, the quorum needs at least two voters. We will stop one controller first, then stop another to observe the fault-tolerance boundary.

### 7.1. Losing One Controller

Stop `controller-1`:

```bash
docker compose stop controller-1
```

Check the quorum via `controller-2`:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-metadata-quorum.sh --bootstrap-controller controller-2:9093 describe --status
```

The remaining two controllers still form a majority. The quorum still has a leader and metadata operations can continue. Note the `LeaderId` to compare before and after the failure.

### 7.2. Losing Quorum

Next, stop `controller-2`:

```bash
docker compose stop controller-2
```

Only `controller-3` remains active, which is not a two-of-three majority. Try creating a new topic:

```bash
docker compose exec broker-3 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-3:19092 --create --topic quorum-test --partitions 1 --replication-factor 3
```

Metadata-change requests will not be committed by the quorum and may wait until timeout or return an error related to controller/quorum availability. Stop the command with `Ctrl+C` if needed. Losing quorum does not mean all ongoing read/write requests stop immediately: brokers may continue serving some partitions that already have leaders based on current metadata, but metadata changes and operations requiring controller coordination will be impacted. Whether serving continues also depends on broker state, leader placement, and outage duration.

Restore the quorum:

```bash
docker compose start controller-1 controller-2
```

Wait for the controllers to rejoin, then rerun `kafka-metadata-quorum.sh --bootstrap-controller controller-1:9093 describe --status`. Proceed only once there is a leader and the quorum has all three voters.

## 8. Result Table to Record

| Scenario | Controller Quorum | Partition ISR | Expected Outcome |
|---|---|---|---|
| Normal cluster | 3/3 | 3 | Reads/writes succeed; replicas stay in sync |
| One broker stopped | 3/3 | Typically 2 | Leaders can move to another replica; `acks=all` writes still satisfy `min.insync.replicas=2` |
| Two brokers stopped | 3/3 | 1 on the surviving broker | `acks=all` writes are rejected because ISR is below 2 |
| One controller stopped | 2/3 | Does not necessarily change | Controller quorum remains operational; metadata continues to be coordinated |
| Two controllers stopped | 1/3 | Does not necessarily change immediately | No quorum to commit metadata changes; some existing data traffic may continue |

While executing, record the leader IDs, ISRs, and actual error messages. Exact observations may vary depending on partition leader placement, when controllers detect a disconnected node, and how quickly replicas catch up.

## 9. Recovery and Cleanup

Bring all nodes back to the running state:

```bash
docker compose start controller-1 controller-2 controller-3 broker-1 broker-2 broker-3
```

Check `docker compose ps`, the controller quorum, and the ISR of topic `orders`. To stop the lab while keeping data for another run, use:

```bash
docker compose down
```

That command removes Compose containers and networks while preserving named volumes. When you want to delete all lab data and initialize a fresh cluster, use:

```bash
docker compose down -v
```

`-v` deletes all volumes declared in the file, including controller metadata logs and broker partition data. Run this command only when you accept losing lab data.

## 10. Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| Broker fails to register in the cluster | Controllers not ready yet, wrong voter hostname, or duplicate node ID | Inspect controller/broker logs; compare `KAFKA_NODE_ID` and `KAFKA_CONTROLLER_QUORUM_VOTERS` |
| Client bootstraps but subsequent requests time out | `advertised.listeners` returns a hostname/port unreachable by the client | Clients in Docker use `broker-N:19092`; clients on the host use `localhost` and the published port |
| Topic creation fails right after `up -d` | `depends_on` only waits for container startup, not Kafka readiness | Check the quorum and broker list, then retry |
| ISR has not returned to three after starting a broker | Replica is still catching up on data | Watch `--describe` and logs; wait for ISR catch-up |
| Node cannot rejoin after changing cluster config | Volume contains metadata formatted for an old configuration/cluster | Check cluster ID and volume data; delete the volume only if lab data can be discarded |
| Host port already in use | Another application is occupying `29092`, `39092`, or `49092` | Change both the host port in `ports` and the corresponding host endpoint in `KAFKA_ADVERTISED_LISTENERS` |

## 11. Self-Check Questions

1. Why can a three-controller cluster keep operating when it loses one controller, yet fail to commit metadata when only one controller remains?
2. How does `controller.quorum.voters` differ in purpose from a Kafka client's `bootstrap.servers`?
3. Why does a broker need both an internal listener and a host-facing listener in a multi-node Docker configuration?
4. What states do `Leader`, `Replicas`, and `Isr` describe? What does it mean when a replica appears in `Replicas` but not in `Isr`?
5. When a topic has `min.insync.replicas=2`, what happens to a producer using `acks=all` if only one replica remains in the ISR?
6. Why does losing the controller quorum not necessarily halt all existing read/write requests immediately?
7. How does Kafka data differ between running `docker compose down` and `docker compose down -v`?

## References

- [Apache Kafka Docker image — Multiple nodes](https://hub.docker.com/r/apache/kafka): example deploying three brokers and three controllers in KRaft isolated mode, along with configuring internal and host listeners.
- [Apache Kafka — KRaft](https://kafka.apache.org/44/operations/kraft/): broker/controller roles, static and dynamic controller quorums, quorum mechanics, and the metadata log.
- [Apache Kafka — Broker configuration](https://kafka.apache.org/44/configuration/broker-configs/): definitions of broker, controller, and replication settings.

> This is a learning environment running PLAINTEXT over a Docker network with no TLS or SASL configured. Do not expose these listeners to public networks and do not use this raw lab configuration as a production configuration.
