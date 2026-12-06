# Initializing a Single-Node KRaft Cluster with Docker Compose

Apache Kafka can run in KRaft mode, in which cluster metadata is managed by an integrated controller quorum inside Kafka. For learning environments, a single container can simultaneously serve both the broker and controller roles. Docker Compose lets you declare configurations, network ports, and storage volumes in one file so you can start, stop, and rebuild the environment consistently.

This lab sets up a single-node Kafka KRaft cluster using the official `apache/kafka` image. After completing it, learners can connect from the host machine or from another container on the same Docker network, create topics, produce and consume records, inspect quorum status, and verify that data persists after the container is recreated.

## 1. Lab Objectives and Limitations

The topology uses a single Kafka process with two roles:

- **Broker:** receives records from producers, stores partitions, and serves consumers.
- **Controller:** manages metadata such as topics, partitions, broker state, and replica assignments via the KRaft metadata quorum.

~~~mermaid
flowchart TB
    subgraph Docker["Docker Compose network"]
        C["Kafka container: broker + controller"]
        D[("Named volume: kafka-data")]
        A["Client container"]
        A -->|"broker:19092"| C
        C <-->|"KRaft metadata"| C
        C <--> D
    end
    H["Host machine application"] -->|"localhost:9092"| C
~~~

This is **combined mode**: the same node has both `broker` and `controller` in `process.roles`. It is suitable for learning, local development, testing configurations, and running integration tests.

A single node does not provide real fault tolerance:

- When the container or Docker host stops, both the broker and controller stop operating.
- The metadata quorum has only one voter, so quorum cannot be maintained when that node goes down.
- Topics in this lab should use a replication factor of 1; there are no standby replicas on other brokers.
- Setting internal replication factors to 1 only makes the configuration compatible with one node; it does not turn the cluster into a high-durability environment.

Do not use this setup as a production cluster. A production cluster requires multiple brokers, a controller quorum with an appropriate number of voters, broker distribution across racks or availability zones, connection security, monitoring, and backup/recovery procedures.

## 2. Environment Preparation

Prerequisites:

- Docker Engine or Docker Desktop running.
- Docker Compose V2, using the `docker compose` command.
- Docker version 20.10.4 or higher to avoid certain configuration directory write-permission issues in the Kafka image.
- TCP port 9092 available on the host machine.
- Internet connectivity on the first run to pull the `apache/kafka:4.4.0` image.

You do not need to install Java on the host machine when the Kafka server and all CLI commands run inside the container. The official JVM image packages the required runtime.

Verify Docker and Compose:

~~~powershell
docker version
docker compose version
docker info
~~~

If Docker Desktop is not running yet, start Docker Desktop and wait for Docker Engine to become ready before running the remaining commands.

## 3. Creating the Lab Directory

Create a dedicated directory to store the Compose file:

~~~powershell
mkdir kafka-kraft-lab
cd kafka-kraft-lab
~~~

Create a file named `compose.yaml` in this directory. The file will contain one Kafka service and one named volume to persist log data.

## 4. Declaring Kafka KRaft in Docker Compose

Full contents of `compose.yaml`:

~~~yaml
services:
  broker:
    image: apache/kafka:4.4.0
    hostname: broker
    ports:
      - "9092:9092"
    environment:
      KAFKA_NODE_ID: "1"
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: "CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT"
      KAFKA_ADVERTISED_LISTENERS: "PLAINTEXT_HOST://localhost:9092,PLAINTEXT://broker:19092"
      KAFKA_PROCESS_ROLES: "broker,controller"
      KAFKA_CONTROLLER_QUORUM_VOTERS: "1@broker:29093"
      KAFKA_LISTENERS: "CONTROLLER://:29093,PLAINTEXT_HOST://:9092,PLAINTEXT://:19092"
      KAFKA_INTER_BROKER_LISTENER_NAME: "PLAINTEXT"
      KAFKA_CONTROLLER_LISTENER_NAMES: "CONTROLLER"
      CLUSTER_ID: "4L6g3nShT-eMCtK--X86sw"
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: "1"
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: "0"
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: "1"
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: "1"
      KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR: "1"
      KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR: "1"
      KAFKA_LOG_DIRS: "/tmp/kraft-combined-logs"
    volumes:
      - kafka-data:/tmp/kraft-combined-logs
    restart: unless-stopped

volumes:
  kafka-data:
~~~

This configuration uses the official Apache Kafka JVM image version 4.4.0. The version tag is pinned so lab builds do not change silently with `latest`. When switching to another version, recheck the corresponding configuration properties and Docker examples.

### 4.1 Explaining KRaft Roles

| Property | Lab Value | Meaning |
|---|---|---|
| `KAFKA_NODE_ID` | `1` | Unique ID of the node in the cluster |
| `KAFKA_PROCESS_ROLES` | `broker,controller` | Node runs both broker and controller roles simultaneously |
| `KAFKA_CONTROLLER_QUORUM_VOTERS` | `1@broker:29093` | Declares controller voter: node 1 at hostname `broker`, port 29093 |
| `KAFKA_CONTROLLER_LISTENER_NAMES` | `CONTROLLER` | Listener name dedicated to controller communication |
| `CLUSTER_ID` | Fixed UUID value | KRaft cluster identifier stored alongside metadata |
| `KAFKA_LOG_DIRS` | `/tmp/kraft-combined-logs` | Default location for partition logs and metadata logs when no separate metadata dir is configured |

`broker` and `controller` are two logical roles of the same process. The `process.roles` setting does not create two independent containers. This is a simple choice for a lab; in a larger cluster, controllers and brokers can be separated onto distinct nodes.

### 4.2 Why Are Three Listeners Needed?

Kafka returns advertised addresses to clients after the client makes a bootstrap connection. Therefore, the addresses in `advertised.listeners` must be reachable from the client's actual runtime environment.

The Compose file declares three listeners:

| Listener | Listen Address | Advertised Address | Purpose |
|---|---|---|---|
| `CONTROLLER` | Port 29093 inside container | Not advertised to clients | Controller communication and metadata quorum |
| `PLAINTEXT` | Port 19092 inside container | `broker:19092` | Communication between broker and clients inside the Docker network |
| `PLAINTEXT_HOST` | Port 9092 inside container | `localhost:9092` | Clients running on the host machine |

`KAFKA_LISTENERS` specifies which addresses and ports Kafka binds inside the container. `KAFKA_ADVERTISED_LISTENERS` specifies the addresses Kafka returns to clients for subsequent connections. The two settings are related but not interchangeable.

Examples:

- A Java application running directly on the host machine uses `localhost:9092`.
- An application running in another container on the same Compose network uses `broker:19092`.
- A client inside a container should not use `localhost:9092` to find the broker: `localhost` points to the client container itself.
- An application on the host cannot resolve the internal hostname `broker`, so it cannot use `broker:19092`.

The `CONTROLLER` listener is not published to the host machine. Ordinary producer and consumer clients do not connect to this listener.

### 4.3 Why Are Internal Replication Factors Set to 1?

Several internal topics are used by Kafka to store consumer group offsets, transaction state, and share coordinator state. Their default replication factors can exceed the number of brokers in a single-node lab.

Therefore, Compose sets:

- `KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1`.
- `KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=1`.
- `KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=1`.
- `KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR=1`.
- `KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR=1`.

These values allow Kafka to create internal topics compatible with one broker. They are not recommended settings for production. When scaling to more brokers, redesign replication factors and min ISR according to fault-tolerance goals.

### 4.4 Cluster ID and Storage

`CLUSTER_ID` is the Kafka cluster identifier. The official image has a default value for labs, but Compose declares one explicitly for readability and reproducibility. In a real cluster, all nodes belonging to the same cluster must use the same cluster ID.

The `kafka-data` volume is mounted at `/tmp/kraft-combined-logs`. It preserves log data and metadata across container stops or recreations. Without a named volume, data can be lost when the container is removed.

Do not change the cluster ID while keeping a volume containing metadata from an old cluster. On-disk metadata stores the cluster ID; if the configured ID and existing metadata do not match, Kafka may refuse to start.

## 5. Validating and Starting the Cluster

Before running, verify that Compose can parse the file:

~~~powershell
docker compose config --quiet
~~~

If the command reports no errors, start Kafka in the background:

~~~powershell
docker compose up -d
~~~

Check container status:

~~~powershell
docker compose ps
~~~

View startup logs:

~~~powershell
docker compose logs -f broker
~~~

Once the logs show that Kafka has started and there are no configuration errors, press `Ctrl+C` to exit log following. This only stops displaying logs; the container continues running in the background.

If the container exits or restarts continuously, inspect the full logs with `docker compose logs broker` before attempting configuration edits.

### 5.1 Checking Broker Connectivity and Metadata Quorum

Run the broker API check inside the container:

~~~powershell
docker compose exec broker /opt/kafka/bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092
~~~

The command returns the broker's API information if the connection succeeds.

Check KRaft metadata quorum status:

~~~powershell
docker compose exec broker /opt/kafka/bin/kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
~~~

For a single-node lab, the output should show one voter and the controller leader corresponding to node ID 1. If the quorum is not ready, inspect broker logs and verify the controller listener, voter endpoint, and cluster ID settings.

## 6. Creating a Topic and Exchanging Records

Create the `orders` topic with three partitions and replication factor 1:

~~~powershell
docker compose exec broker /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders --partitions 3 --replication-factor 1
~~~

Inspect the topic:

~~~powershell
docker compose exec broker /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
~~~

The output should display three partitions. Each partition has one replica and an ISR containing the single running broker. In a single-node lab, a replication factor of 1 matches the available broker count.

### 6.1 Sending Records with the Console Producer

Open a terminal and run:

~~~powershell
docker compose exec -it broker /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders
~~~

Enter a few records, one per line:

~~~text
order-1001,CREATED
order-1002,PAID
order-1003,SHIPPED
~~~

Press `Ctrl+C` to exit the producer.

### 6.2 Reading Records with the Console Consumer

Open another terminal:

~~~powershell
docker compose exec -it broker /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders --from-beginning --group orders-lab
~~~

The consumer will read the sent records. The `--from-beginning` flag reads from the start of the log when the group does not yet have a suitable committed offset. The `--group` flag names the consumer group so you can inspect offsets.

Press `Ctrl+C` to stop the consumer. Inspect group progress:

~~~powershell
docker compose exec broker /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group orders-lab
~~~

The output shows each partition, current offset, log end offset, and consumer group lag. If the consumer has read all records and committed offsets, lag typically returns to 0.

### 6.3 Connecting from Applications Outside the Container

For a Java or Spring Boot application running directly on the host machine, configure the bootstrap server:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
~~~

If the application also runs inside the Docker Compose network, configure:

~~~yaml
spring:
  kafka:
    bootstrap-servers: broker:19092
~~~

Do not share one bootstrap address across both environments if the advertised listeners differ. Kafka clients fetch metadata from the broker and then connect to the advertised address; therefore, initial bootstrap can succeed while an incorrect advertised listener still causes the producer or consumer to fail at the next step.

## 7. Verifying Volume Persistence

To verify the named volume works:

1. Send a recognizable record, for example `persistence-check-001`.
2. Stop and remove the container with `docker compose down`.
3. Start it again with `docker compose up -d`.
4. Read the topic from the beginning with the console consumer.
5. Verify that `persistence-check-001` still appears.

Commands:

~~~powershell
docker compose down
docker compose up -d
docker compose exec broker /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
docker compose exec -it broker /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders --from-beginning --group persistence-check
~~~

`docker compose down` removes Compose containers and networks while keeping named volumes. When the new container is created, Kafka reads logs and metadata back from that volume.

Do not use `docker compose down -v` during the persistence check. The `-v` option deletes Compose-managed named volumes, wiping the lab's Kafka data.

## 8. Stopping, Restarting, and Cleaning Up

Stop the container while keeping both container and volume:

~~~powershell
docker compose stop
~~~

Restart a stopped container:

~~~powershell
docker compose start
~~~

Stop and remove containers/networks while keeping the named volume:

~~~powershell
docker compose down
~~~

Delete all lab data as well when no longer needed:

~~~powershell
docker compose down -v
~~~

Treat `down -v` as a data-destruction command. Run it only when you are sure you do not need to keep existing topics, records, consumer offsets, or metadata.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Port 9092 already in use | Another process or container is occupying the port | Stop the conflicting service or change the host port; if changing the host port, also update `PLAINTEXT_HOST` in `KAFKA_ADVERTISED_LISTENERS` |
| Container restarts continuously | Wrong listener, voter, or cluster ID config, or volume write permission error | Read `docker compose logs broker`; inspect KRaft properties and Docker volume permissions |
| Host app cannot resolve `broker` | Host app is using a hostname that only exists inside the Docker network | Use `localhost:9092` from the host machine |
| Container app cannot connect to `localhost:9092` | `localhost` resolves to the application container itself | Use `broker:19092` within the same Compose network |
| Bootstrap connects but send/read fails | Kafka returns an advertised listener unreachable from the client's environment | Check `KAFKA_ADVERTISED_LISTENERS` and select the appropriate listener |
| Replication factor greater than broker count error | Topic or internal topic requests more replicas than available brokers | For a single-node lab, use replication factor 1 and configure internal topics for one node |
| Cluster ID mismatches on-disk metadata | `CLUSTER_ID` changed while reusing the old volume | Restore the original cluster ID used with that volume; only remove the volume if lab data can be discarded |
| Topics disappear after rebuild | Data lived in the container filesystem instead of a named volume, or the volume was deleted | Check the `volumes` section and any cleanup commands that were run |

When changing the host port from 9092 to 19092, for example:

~~~yaml
ports:
  - "19092:9092"
environment:
  KAFKA_ADVERTISED_LISTENERS: "PLAINTEXT_HOST://localhost:19092,PLAINTEXT://broker:19092"
~~~

The right-hand side of the port mapping remains the container listening port. The advertised address for host clients must be updated to the new host port. After editing Compose, apply the configuration again:

~~~powershell
docker compose up -d
~~~

## 10. Scaling Beyond a Single-Node Lab

Once you understand the single-node setup, you can expand to a multi-node cluster by:

- Assigning a unique `node.id` to each broker/controller.
- Placing nodes on the same Docker network using hostnames resolvable between containers.
- Declaring `controller.quorum.voters` with the cluster's controller voters.
- Considering separating controller and broker roles via appropriate `process.roles`.
- Configuring dedicated listeners for controller, inter-broker, and client traffic.
- Setting replication factors for user and internal topics according to actual broker count.
- Distributing replicas across distinct brokers and racks/availability zones.
- Adding health checks, resource limits, TLS/SASL security, metrics, and centralized logging.

In a cluster with multiple controller voters, the quorum requires a majority of voters to be active to commit metadata changes. Thus, a three-controller cluster can tolerate one controller failure; a single controller cannot. Configuring multiple brokers also does not automatically provide fault tolerance if replicas reside on the same physical machine or share a single failure domain.

Do not copy a single-node configuration and merely increment `KAFKA_NODE_ID` to build a production cluster. You must redesign voters, listeners, advertised listeners, storage, replication factors, security, and failure-domain placement for the whole cluster.

## 11. Lab Completion Checklist

- [ ] Docker Engine and Docker Compose V2 are working.
- [ ] `compose.yaml` is parsed successfully by Docker Compose.
- [ ] The Kafka container starts and stays healthy.
- [ ] Broker APIs return information when queried via CLI.
- [ ] Metadata quorum shows node 1 as voter and leader in the lab.
- [ ] Topic `orders` is created with three partitions and replication factor 1.
- [ ] Producer sends records and consumer reads records.
- [ ] Consumer group `orders-lab` can be described via CLI.
- [ ] Records persist across `docker compose down` followed by `docker compose up -d`.
- [ ] Learner can distinguish connection addresses used from the host versus from containers.
- [ ] Learner understands that a single node provides no fault tolerance for brokers or controllers.

## References

- [Apache Kafka Quickstart](https://kafka.apache.org/quickstart/) — pulling the official image and running Kafka KRaft.
- [Apache Kafka Docker documentation](https://kafka.apache.org/documentation/#docker) — configuring the Kafka image via defaults, config files, and environment variables.
- [Apache Kafka single-node Docker Compose example](https://github.com/apache/kafka/blob/trunk/docker/examples/docker-compose-files/single-node/plaintext/docker-compose.yml) — official example of listeners, cluster ID, and replication configuration for one node.
- [Apache Kafka Docker examples guide](https://github.com/apache/kafka/blob/trunk/docker/examples/README.md) — explanation of single-node and multi-node examples.

The examples in this article target a learning environment using the Apache Kafka 4.4.0 image. When using another version, consult the Docker documentation and Compose examples for that exact version.
