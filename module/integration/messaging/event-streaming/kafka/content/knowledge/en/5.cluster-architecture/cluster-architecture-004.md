# Metadata discovery and the role of bootstrap.servers

A Kafka client does not need to know the entire cluster topology in advance to start working. The application simply configures a list of initial addresses in `bootstrap.servers`. The client connects to a broker in that list, sends a metadata request, and receives information about brokers, topics, partitions, leaders, and the endpoints the cluster advertises to clients. From this metadata, producers and consumers know which broker to connect to for sending or reading records.

`bootstrap.servers` is therefore the starting point for cluster discovery, not a proxy address forwarding every record. After receiving metadata, Kafka clients connect directly to the appropriate broker, such as the partition leader or group coordinator. The bootstrap list may contain only a few brokers; multiple addresses should be declared so the client still has an entry point when one broker is temporarily unreachable.

This article explains the bootstrap and metadata discovery process in a KAFKA system, distinguishes `bootstrap.servers`, `listeners`, and `advertised.listeners`, and then guides Java/Spring Kafka configuration and troubleshooting of common network errors. This is the foundation for deploying event streaming applications that connect to the right cluster, track leader changes, and continue operating when topology changes.

## 1. Why do Kafka clients need metadata?

A Kafka cluster can consist of multiple brokers. Each topic is divided into partitions and each partition has one broker as leader at a time. Producers send records to the target partition's leader; consumers fetch data from the broker holding the leader of their assigned partitions. If a client knew only a single address without knowing partition leader locations, it could not route each operation to the right broker on its own.

Metadata provides the necessary routing information, typically including:

- List of brokers and their corresponding node IDs.
- Topics for which the client requested metadata.
- List of partitions for each topic.
- Current leader of each partition.
- Replicas and the in-sync replica (ISR) set of each partition.
- Relevant cluster information the client needs for routing and state refresh.

For example, topic `orders` has three partitions residing on three different brokers:

```mermaid
flowchart TB
    C[Java Producer / Consumer]
    C -->|bootstrap.servers| B1[Broker 1]
    B1 -->|Metadata response| C
    C -->|Produce partition 0| B1
    C -->|Produce partition 1| B2[Broker 2]
    C -->|Produce partition 2| B3[Broker 3]
    subgraph Kafka Cluster
      B1
      B2
      B3
    end
```

In the diagram, the client uses Broker 1 to fetch metadata. Metadata shows that partition 1 has its leader on Broker 2 and partition 2 has its leader on Broker 3, so the client connects to those two brokers when sending corresponding records. The bootstrap broker does not have to handle every request on behalf of the remaining brokers.

Metadata also helps clients detect topology changes. When a broker stops and partitions elect new leaders, clients can refresh metadata and send requests to the new leaders. If a client continues using stale information, requests can receive errors such as `NOT_LEADER_OR_FOLLOWER`; the Kafka client handles the error and updates metadata according to its retry/refresh mechanism.

## 2. The bootstrap and metadata discovery process

The connection process typically proceeds through these steps:

1. The application initializes the Kafka client with one or more `host:port` addresses in `bootstrap.servers`.
2. The client attempts to connect to a reachable bootstrap address.
3. The client sends a metadata request to that broker. The request can query metadata for specific topics or fetch needed cluster information.
4. The broker returns metadata containing broker IDs, advertised broker addresses, and relevant partition/leader information.
5. The client caches metadata in memory and opens connections to the brokers needed for produce, fetch, group coordination, or transaction operations.
6. When metadata expires per refresh policy, new topics appear, leaders change, or requests encounter routing errors, the client can request fresh metadata.

Values typically take the form `kafka-1:9092,kafka-2:9092`; each entry is a hostname/IP with port, without prefixes like `PLAINTEXT://` or `SASL_SSL://`. Security protocol and authentication mechanisms are declared using separate client security properties.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Client as Kafka client
    participant Seed as Bootstrap broker
    participant Leader as Partition leader
    App->>Client: Initialize with bootstrap.servers
    Client->>Seed: TCP connection and Metadata request
    Seed-->>Client: Broker list, topic, partition, leader
    Client-->>App: Client ready to send/read
    Client->>Leader: Produce or Fetch request
    Leader-->>Client: Record result or data
    Note over Client,Leader: Client refreshes metadata when needed
```

`bootstrap.servers` only needs to provide enough addresses for the client to find at least one active broker. If one address does not respond, the client can try another address in the list. Once metadata is obtained, the client uses the broker addresses advertised by the cluster; it is not required to keep using the seed broker for every request.

The bootstrap list does not need to contain all brokers. For example, in a 12-broker cluster, the application can configure 3 brokers as starting points. However, these addresses must belong to the intended cluster and be reachable from the application's runtime environment. Declaring multiple seeds improves the ability to initialize connections when a broker is under maintenance or experiencing an outage.

## 3. Distinguishing bootstrap.servers, listeners, and advertised.listeners

These three configurations relate to connectivity but have different responsibilities:

| Configuration | Where declared | Role |
|---|---|---|
| `bootstrap.servers` | Kafka client/application | List of seed brokers to initiate connection and fetch metadata |
| `listeners` | Kafka broker | Addresses and ports the broker binds to accept network connections |
| `advertised.listeners` | Kafka broker | Addresses the broker publishes in metadata for clients to use after bootstrapping |

For example, a broker may listen on all container interfaces on port `9092`, yet publish `kafka-1.internal:9092` for applications on the internal network:

```properties
listeners=PLAINTEXT://0.0.0.0:9092
advertised.listeners=PLAINTEXT://kafka-1.internal:9092
```

`0.0.0.0` is suitable as a bind address to listen across interfaces; it is not an address for clients to use in `bootstrap.servers` or as an advertised address. Clients need an actually routable hostname or IP.

A common error is bootstrapping succeeding while produce/fetch fails. For example, an application running on the host machine connects to `localhost:9092`, but the broker advertises `kafka:9092`, a hostname that only resolves inside the Docker network. After receiving metadata, the client tries connecting to `kafka:9092` from the host machine and fails. In this case, fix the advertised address for the listener the client is using, not just `bootstrap.servers`.

`advertised.listeners` must be configured appropriately for each client network. A broker can declare multiple listeners, such as one for host applications and one for internal containers. The broker publishes the endpoint corresponding to the listener that the client connection is using. In a multi-broker cluster, each broker must publish its own endpoint reachable from clients; you cannot advertise the same `localhost` address for all brokers and expect clients to distinguish nodes.

## 4. Address example for host machine and Docker network

Suppose a lab environment has a broker named `kafka`; a Spring Boot application can run in two ways:

| Where the application runs | Example bootstrap address | Reason |
|---|---|---|
| Directly on the host machine | `localhost:9092` | Broker port is published to the host |
| Inside a container on the same Docker network | `kafka:29092` | Container resolves service name `kafka` inside the network |

Example single-node broker configuration with listeners for two client types:

```yaml
services:
  kafka:
    image: apache/kafka:3.9.1
    ports:
      - "9092:9092"
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: HOST://:9092,DOCKER://:29092,CONTROLLER://:9093
      KAFKA_ADVERTISED_LISTENERS: HOST://localhost:9092,DOCKER://kafka:29092
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: HOST:PLAINTEXT,DOCKER:PLAINTEXT,CONTROLLER:PLAINTEXT
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@localhost:9093
      KAFKA_INTER_BROKER_LISTENER_NAME: HOST
```

This is an illustrative configuration for a single-node local environment. Applications on the host use `localhost:9092`; containers on the same network use `kafka:29092`. If service names, ports, or networks change, listeners, advertised listeners, and bootstrap addresses must be updated consistently. KRaft configuration also requires storage/cluster ID settings matching the image and initialization procedure used by the environment.

Do not use `localhost` as an advertised address for brokers in a multi-machine cluster. From each client's perspective, `localhost` always points to the client's own machine/container. If a broker advertises that address, clients may mistakenly connect to their own machine instead of the Kafka broker.

## 5. Configuring bootstrap.servers in Java and Spring Kafka

In the Java Kafka client, multiple seed brokers can be specified separated by commas:

```java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka-1.internal:9092,kafka-2.internal:9092,kafka-3.internal:9092");
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.ACKS_CONFIG, "all");

try (KafkaProducer<String, String> producer =
        new KafkaProducer<>(properties)) {
    producer.send(new ProducerRecord<>("orders", "ORD-1001", "created"));
}
```

In a Spring Boot application, the corresponding configuration in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka-1.internal:9092,kafka-2.internal:9092,kafka-3.internal:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
    consumer:
      group-id: order-service
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
```

Environment-specific addresses should be placed in configuration variables rather than hard-coded in source code:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:kafka-1.internal:9092,kafka-2.internal:9092}
```

In the deployment environment, set `KAFKA_BOOTSTRAP_SERVERS` according to the actual DNS and network. The same application image can run in local, staging, and production with different seed lists without modifying source code.

Bootstrapping only solves finding brokers. For clusters with TLS or SASL enabled, the client must still configure truststores/certificates, security protocol, SASL mechanism, and credentials matching the listener. A successful TCP connection does not imply Kafka authentication and authorization have succeeded.

## 6. Inspecting metadata with AdminClient

The Kafka Java AdminClient provides APIs to query cluster information. The example below lists the brokers and controller that AdminClient sees from the cluster:

```java
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.common.Node;

import java.util.Properties;

public class ClusterMetadataExample {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");

        try (Admin admin = Admin.create(properties)) {
            var description = admin.describeCluster();

            System.out.println("Cluster ID: " + description.clusterId().get());
            System.out.println("Controller: " + description.controller().get());

            for (Node node : description.nodes().get()) {
                System.out.printf("Broker id=%d host=%s port=%d rack=%s%n",
                        node.id(), node.host(), node.port(), node.rack());
            }
        }
    }
}
```

To inspect the leader and replicas of a topic, use AdminClient `describeTopics`:

```java
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;

import java.util.List;
import java.util.Properties;

Properties properties = new Properties();
properties.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");

try (Admin admin = Admin.create(properties)) {
    var result = admin.describeTopics(List.of("orders"));
    var topic = result.topicNameValues().get("orders").get();

    topic.partitions().forEach(partition -> {
        System.out.printf("partition=%d leader=%s replicas=%s isr=%s%n",
                partition.partition(),
                partition.leader(),
                partition.replicas(),
                partition.isr());
    });
}
```

The output helps verify which brokers the client sees, who the leader of each partition is, and which replicas belong to the ISR. The host/port values in the result reflect the broker endpoints the client received via metadata; if these addresses are unreachable from the application environment, inspect listeners and DNS.

## 7. Metadata discovery for producer, consumer, and coordinator

Producers and consumers use metadata in different ways:

- Producers use metadata to identify the target partition and the broker leader of that partition. After the partitioner chooses a partition, the producer sends produce requests to the leader.
- Consumers use metadata to know topic partitions and the broker leader to fetch data from. Assigning partitions to consumers is a separate coordination step of the consumer group.
- Consumer groups send coordination requests such as join, heartbeat, and offset commit to the group coordinator for that group. The client must discover the coordinator and may re-discover it when the group transitions states.
- Transactional producers interact with the transaction coordinator to begin, record, and complete transactions.

Therefore, not every request after bootstrapping goes to a partition leader. Metadata and coordinator APIs help the client locate the right broker for the corresponding operation type. This is also why network configuration must allow clients to reach the brokers advertised by the cluster, not just a single seed broker.

## 8. When is metadata refreshed?

Kafka clients keep metadata in memory to avoid querying the cluster before every record. Clients refresh metadata at configured intervals and when signs indicate current metadata is no longer valid, such as:

- The application begins using a topic for which the client does not yet have metadata.
- A topic or partition is created/modified.
- A partition leader changes due to broker failure, recovery, or reassignment.
- A request returns an error indicating the broker is no longer the leader or metadata is stale.
- The metadata refresh interval expires.

Some clients provide the `metadata.max.age.ms` property to control the maximum interval before proactively refreshing metadata. Default values may vary by Kafka client version; adjust only when there is an operational reason and the impact is understood. Setting it too low increases metadata requests; setting it too high can prolong the time before a client notices topology changes in cases that do not trigger an early refresh.

When a leader changes, clients may temporarily encounter retriable errors while updating metadata. Applications should use bounded retries and handle final send failures rather than assuming every send succeeds immediately. Producer retries must also consider idempotence and record ordering per producer configuration.

## 9. Diagnosing bootstrap and metadata errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `Connection to node ... could not be established` at startup | Wrong host/port, broker not running, firewall, or DNS error | Check seed addresses, ports, DNS, broker logs, and network routes |
| Bootstrap connects but produce/fetch times out | `advertised.listeners` returns an address the client cannot reach | Check metadata broker host/port; test DNS resolution and connectivity to each endpoint |
| `UnknownHostException` | Advertised hostname does not resolve in the client environment | Fix DNS or advertised listener for the client network |
| `NOT_LEADER_OR_FOLLOWER` | Stale metadata or partition leader just changed | Check partition state; allow client to refresh metadata and retry |
| `TopicAuthorizationException` | Client authenticates but principal lacks topic permissions | Check ACL/RBAC and the principal in use |
| `SaslAuthenticationException` or SSL handshake error | SASL/TLS configuration mismatches listener or wrong credential/certificate | Check security protocol, truststore, certificates, and SASL mechanism |
| Consumer group does not work despite having topic metadata | Client has not found group coordinator or group has config/permission error | Check coordinator, group ID, ACLs, and consumer logs |
| Only some clients can connect | Differences in DNS, routing, container network, or chosen listener | Test from the exact machine/container running each client |

A useful inspection procedure:

1. Confirm the broker process is running and listener ports are listening.
2. From the exact application environment, test DNS and TCP connectivity to the bootstrap endpoints.
3. Use the Kafka CLI with the same bootstrap address to query broker and topic metadata.
4. Inspect broker host/port in metadata, then test whether each address is reachable from the application.
5. If TCP and metadata are fine, check TLS/SASL, ACLs, topics, and group IDs.
6. When suspecting a recent leader change, inspect partition descriptions and observe retries/metadata refreshes in client logs.

Example broker and topic checks:

```bash
kafka-broker-api-versions.sh --bootstrap-server kafka-1.internal:9092

kafka-topics.sh \
  --bootstrap-server kafka-1.internal:9092 \
  --describe \
  --topic orders
```

CLI commands are also Kafka clients, so they follow the same bootstrap and advertised listener rules. Running a command from a laptop does not prove an application inside a container or production network can reach the same endpoint; test from the exact network namespace.

## 10. Configuration principles in real-world environments

- Declare multiple healthy seed brokers to reduce the risk of failing to bootstrap when one broker experiences an outage.
- Use stable DNS or addresses routable from every application node that needs access; avoid relying on ephemeral container IPs.
- Configure `advertised.listeners` per client network type and ensure every broker publishes reachable endpoints.
- Do not use the KRaft controller listener as a bootstrap endpoint for applications. Normal Kafka clients connect to broker listeners to send/read data and execute client APIs.
- Manage TLS/SASL and ACLs alongside listeners; do not treat a successful bootstrap as proof that the client has been granted topic access.
- Monitor connection errors, request timeouts, metadata refreshes, leader changes, and coordinator discovery.
- Do not place a generic TCP load balancer in front of all brokers and assume it can replace individual per-broker endpoints. After bootstrapping, Kafka clients need to connect to the specific broker indicated by metadata; only use a proxy/load balancer solution if it understands and supports appropriate Kafka routing.
- When changing hostnames, ports, listeners, or DNS, test from all client types and deployment environments before rollout.

## 11. Key takeaways

| Concept | Role |
|---|---|
| `bootstrap.servers` | Initial addresses for a Kafka client to discover the cluster |
| Metadata | Broker, topic, partition, leader, and replica information used for routing |
| `listeners` | Addresses a broker binds to accept connections |
| `advertised.listeners` | Addresses a broker publishes to clients in metadata |
| Partition leader | Broker receiving produce/fetch requests for a partition |
| Group coordinator | Broker coordinating the operations of a consumer group |
| Metadata refresh | Updating information when topology or cluster state changes |

Remember that bootstrapping only begins the discovery process. Afterwards, Kafka clients rely on metadata and coordinators to connect directly to the appropriate brokers. A sound configuration must ensure both seed addresses and all advertised endpoints are reachable from the application's runtime environment.
