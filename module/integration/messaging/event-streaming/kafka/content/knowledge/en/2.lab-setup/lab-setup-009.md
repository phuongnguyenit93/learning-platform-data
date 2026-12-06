# Organizing the Java Project, Connection Configuration, and Practice Data

A Kafka lab requires a stably running broker environment, a Java application that can connect to the broker, consistent producer/consumer configuration, and clear sample data to observe the event flow. This lesson sets up a local Kafka environment with Docker Compose in single-node KRaft mode, organizes a Spring Boot project, configures connectivity, and creates the `orders.created` topic to produce and consume order events.

A single-node environment is suitable for learning and development on a personal machine. It lets learners test producers, consumers, partitions, consumer groups, and offsets without provisioning multiple servers. This configuration does not represent a production cluster with replication and fault tolerance.

After completing this lesson, learners will be able to:

- Start and verify a local Kafka broker.
- Distinguish connection addresses used from host-machine applications versus applications inside a Docker network.
- Organize Java/Spring Kafka source code by configuration, event, producer, consumer, and API roles.
- Declare a topic with a partition count and replication factor suited to a lab environment.
- Send sample JSON payloads and confirm the consumer receives the right key, payload, partition, and offset.
- Clean up the practice environment while understanding which data will be deleted.

## 1. Preparing Tools

Prepare the following components:

| Tool | Purpose | Verification |
|---|---|---|
| JDK 17 or higher | Compile and run the Spring Boot 3 application | `java -version` |
| Maven or Maven Wrapper | Manage dependencies and run the application | `mvn -version` or check `mvnw.cmd` |
| Docker Desktop with Docker Compose | Run the Kafka broker in a container | `docker version` and `docker compose version` |
| Java-capable IDE | Write, run, and debug the application | Opens the Maven project |
| Terminal | Run Docker and Kafka CLI commands | PowerShell, Windows Terminal, or an equivalent shell |

Ensure port `9092` on the host machine is not occupied by another service. Port `9093` is used for the KRaft controller inside the container; Java applications do not connect directly to this controller port. If the machine already has Kafka running on `9092`, stop that service or update both the Compose host port and the application bootstrap address consistently.

In this lesson, Docker commands are written in syntax compatible with modern PowerShell. On Linux or macOS, the corresponding Maven Wrapper command is `./mvnw` instead of `mvnw.cmd`.

## 2. Starting Local Kafka with Docker Compose

Create a working directory, such as `kafka-lab`, then create `compose.yaml` at the root. The configuration runs Kafka in KRaft mode combining broker and controller on one node. Two listeners serve two client types: host applications use `localhost:9092`; applications on the same Docker network use `kafka:29092`.

```yaml
services:
  kafka:
    image: apache/kafka:3.9.1
    container_name: kafka-lab
    ports:
      - "9092:9092"
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://:9092,CONTROLLER://:9093,DOCKER://:29092
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://localhost:9092,DOCKER://kafka:29092
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT,DOCKER:PLAINTEXT
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@localhost:9093
      KAFKA_INTER_BROKER_LISTENER_NAME: PLAINTEXT
      KAFKA_LOG_DIRS: /tmp/kraft-combined-logs
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 1
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0
      KAFKA_NUM_PARTITIONS: 3
      KAFKA_AUTO_CREATE_TOPICS_ENABLE: "false"
    volumes:
      - kafka_data:/tmp/kraft-combined-logs

volumes:
  kafka_data:
```

Notable settings:

- `KAFKA_PROCESS_ROLES=broker,controller` runs both roles on the same node under KRaft.
- `KAFKA_LISTENERS` declares the addresses the Kafka process listens on. `PLAINTEXT` serves host applications, `DOCKER` serves other containers on the same network, and `CONTROLLER` handles KRaft metadata coordination.
- `KAFKA_ADVERTISED_LISTENERS` specifies the addresses the broker publishes to clients after bootstrap connection. These addresses must be reachable from the client's actual runtime environment.
- `KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR` and transaction settings are set to `1` because the lab has only one broker.
- Volume `kafka_data` preserves Kafka data across container stops and restarts.
- Automatic topic creation is disabled so the lab creates topics explicitly and verifies configurations before sending data.

Start the service from the directory containing `compose.yaml`:

```powershell
docker compose up -d
docker compose ps
```

Inspect startup logs if needed:

```powershell
docker compose logs -f kafka
```

Once the broker is ready, `docker compose ps` shows the container running. You can test that the broker responds to metadata requests using the Kafka CLI:

```powershell
docker exec kafka-lab /opt/kafka/bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092
```

If the command fails right after `up -d`, check the logs, wait for the broker to finish starting, and try again. A container state of `running` only indicates the process is alive, not necessarily that the broker is ready to handle requests.

## 3. Organizing the Java Project

Separating Kafka connection and configuration from business processing makes the application easier to read, test, and extend. A simple Maven layout for the lab:

```text
kafka-lab/
├── compose.yaml
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/kafkalab/
    │   │   ├── KafkaLabApplication.java
    │   │   ├── config/
    │   │   │   └── KafkaTopicConfig.java
    │   │   ├── event/
    │   │   │   └── OrderCreatedEvent.java
    │   │   ├── producer/
    │   │   │   └── OrderEventPublisher.java
    │   │   ├── consumer/
    │   │   │   └── OrderCreatedListener.java
    │   │   └── api/
    │   │       ├── CreateOrderRequest.java
    │   │       └── OrderEventController.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/com/example/kafkalab/
```

Role of each part:

| Component | Responsibility |
|---|---|
| `config` | Declares topics and shared configuration |
| `event` | Defines event structures exchanged over Kafka |
| `producer` | Encapsulates event publishing logic |
| `consumer` | Receives and processes events from topics |
| `api` | Exposes an HTTP test endpoint to trigger events |
| `application.yml` | Configures connectivity, serializers, and consumer group |
| `compose.yaml` | Starts the broker used in the lab environment |

Place the startup class in the root package so Spring component scanning picks up subpackages:

`KafkaLabApplication.java`:

```java
package com.example.kafkalab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class KafkaLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(KafkaLabApplication.class, args);
    }
}
```

Create a Spring Boot project with Spring Boot 3.x and JDK 17 or higher. Use Spring Boot's dependency management so Spring Kafka and Kafka client libraries have compatible versions. Required dependencies in `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.kafka</groupId>
        <artifactId>spring-kafka</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.kafka</groupId>
        <artifactId>spring-kafka-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the project uses the Spring Boot parent or BOM, do not declare explicit versions on managed dependencies. Avoid upgrading `kafka-clients` or `spring-kafka` independently without checking the compatibility matrix for your Spring Boot version.

## 4. Configuring Connection Addresses and Serializers

Create `src/main/resources/application.yml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: kafka-lab
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:localhost:9092}
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      group-id: orders-lab
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.trusted.packages: com.example.kafkalab.event
        spring.json.value.default.type: com.example.kafkalab.event.OrderCreatedEvent
        spring.json.use.type.headers: false
```

`bootstrap-servers` is the address used to initiate connections and fetch cluster metadata. The default `localhost:9092` works when Spring Boot runs directly on the host machine. It can be overridden via the `KAFKA_BOOTSTRAP_SERVERS` environment variable in other environments.

If Spring Boot also runs inside Docker Compose on the same network as the broker, set the environment variable to `kafka:29092`. Never configure `localhost:9092` for an application inside a container: `localhost` points to the application container itself, not the Kafka container. Likewise, the broker should not advertise an address reachable only from a different environment than the client.

The producer uses `StringSerializer` for keys so the order ID serves as the partition key, and `JsonSerializer` for events. The consumer uses `JsonDeserializer` with default type `OrderCreatedEvent`; `trusted.packages` restricts packages allowed for deserialization. Setting `use.type.headers: false` makes the consumer rely on the declared default type rather than requiring type headers in records. In systems with multiple event types, design explicit type mappings or schemas instead of forcing every payload into one class.

`auto-offset-reset: earliest` only takes effect when the group has no valid committed offset or the saved offset is no longer in the log. It does not reset an active group back to the beginning of the topic.

## 5. Declaring the Topic and Data Model

Create the `event` package and define an order event. An event should have its own unique ID so consumers can detect duplicate processing, a business entity ID as the key, necessary payload fields for downstream consumers, and an occurrence timestamp.

`OrderCreatedEvent.java`:

```java
package com.example.kafkalab.event;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String customerId,
        BigDecimal amount,
        Instant occurredAt
) {
}
```

Create the `orders.created` topic with three partitions and a replication factor of one for a single-broker environment. Set a seven-day retention to leave plenty of time to practice replaying data:

`KafkaTopicConfig.java`:

```java
package com.example.kafkalab.config;

import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.common.config.TopicConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
public class KafkaTopicConfig {

    @Bean
    public NewTopic ordersCreatedTopic() {
        return TopicBuilder.name("orders.created")
                .partitions(3)
                .replicas(1)
                .config(TopicConfig.RETENTION_MS_CONFIG, "604800000")
                .build();
    }
}
```

Spring Boot auto-configures KafkaAdmin from `spring.kafka.bootstrap-servers` and uses `NewTopic` beans to create topics at startup. If the topic already exists, KafkaAdmin will not arbitrarily alter all existing settings just because the bean declaration changed; inspect the topic via CLI and alter explicitly when needed. In multi-broker environments, the replication factor must be less than or equal to the available brokers and designed for fault tolerance. Do not use the lab's replication factor of `1` in production.

## 6. Writing the Producer and Consumer

The producer sends events to topic `orders.created`, using `orderId` as the key. Events for the same order are therefore routed consistently by key as long as the partitioner and partition count remain unchanged.

`OrderEventPublisher.java`:

```java
package com.example.kafkalab.producer;

import com.example.kafkalab.event.OrderCreatedEvent;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class OrderEventPublisher {
    private static final String TOPIC = "orders.created";

    private final KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreatedEvent>> publish(
            OrderCreatedEvent event) {
        return kafkaTemplate.send(TOPIC, event.orderId(), event);
    }
}
```

The consumer listens to the same topic. Log the key, partition, and offset to observe how Kafka distributes records:

`OrderCreatedListener.java`:

```java
package com.example.kafkalab.consumer;

import com.example.kafkalab.event.OrderCreatedEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.KafkaHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private static final Logger log = LoggerFactory.getLogger(OrderCreatedListener.class);

    @KafkaListener(topics = "orders.created")
    public void onOrderCreated(
            OrderCreatedEvent event,
            @Header(KafkaHeaders.RECEIVED_KEY) String key,
            @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
            @Header(KafkaHeaders.OFFSET) long offset) {

        log.info("Received eventId={}, orderId={}, key={}, partition={}, offset={}",
                event.eventId(), event.orderId(), key, partition, offset);
    }
}
```

Group ID `orders-lab` comes from consumer configuration. If you run two application instances with the same group ID, Kafka divides partitions between the two instances. If you want an analytics application to independently read all events, that application needs its own group ID.

## 7. Creating an Endpoint to Send Sample Data

To emit events without writing a standalone producer program, create an HTTP endpoint accepting order requests.

`CreateOrderRequest.java`:

```java
package com.example.kafkalab.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

import java.math.BigDecimal;

public record CreateOrderRequest(
        @NotBlank String orderId,
        @NotBlank String customerId,
        @NotNull @Positive BigDecimal amount
) {
}
```

`OrderEventController.java`:

```java
package com.example.kafkalab.api;

import com.example.kafkalab.event.OrderCreatedEvent;
import com.example.kafkalab.producer.OrderEventPublisher;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

@RestController
@RequestMapping("/lab/orders")
public class OrderEventController {
    private final OrderEventPublisher publisher;

    public OrderEventController(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping
    public CompletableFuture<ResponseEntity<Void>> create(
            @Valid @RequestBody CreateOrderRequest request) {

        var event = new OrderCreatedEvent(
                UUID.randomUUID().toString(),
                request.orderId(),
                request.customerId(),
                request.amount(),
                Instant.now()
        );

        return publisher.publish(event)
                .thenApply(result -> ResponseEntity.accepted().<Void>build());
    }
}
```

The endpoint returns HTTP `202 Accepted` once the Kafka send future completes successfully. If sending fails, the future completes exceptionally and Spring MVC returns an error instead of reporting acceptance. In business applications, standardize error mapping, timeouts, and correlation IDs according to your API contract.

## 8. Creating and Inspecting the Topic via Kafka CLI

You can let Spring Kafka create the topic from the `NewTopic` bean at application startup. To practice administrative operations independently, create the topic via CLI before starting the application. If Spring already created the topic, use `--describe` to inspect it rather than recreating it.

```powershell
docker exec kafka-lab /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic orders.created --partitions 3 --replication-factor 1
```

Inspect partition count, leader, and replicas:

```powershell
docker exec kafka-lab /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders.created
```

The output should show that topic `orders.created` has three partitions. Because the cluster has only one broker, every partition's replica resides on that broker. This validates the data flow but does not demonstrate fault tolerance when a broker stops.

To observe records with the console consumer, open a separate terminal:

```powershell
docker exec -it kafka-lab /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders.created --from-beginning --property print.key=true --property print.partition=true --property print.offset=true
```

The console consumer displays the value along with the key, partition, and offset. Because it reads raw JSON, it can inspect payloads even when the Spring Boot application is stopped.

## 9. Sending Practice Data

Start Spring Boot from the project directory:

```powershell
.\mvnw.cmd spring-boot:run
```

Once the application has started, send an order creation request with PowerShell:

```powershell
$body = @{
    orderId = "ORD-1001"
    customerId = "CUS-01"
    amount = 125000.00
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8080/lab/orders" `
    -ContentType "application/json" `
    -Body $body
```

The consumer in the application will log a line similar to:

```text
Received eventId=..., orderId=ORD-1001, key=ORD-1001, partition=1, offset=0
```

Exact partition and offset depend on topic state at send time. When sending additional events with the same `orderId`, they will be routed to the same partition under the current configuration. Try sending different order IDs to observe them landing on different partitions.

You can also send JSON directly using the console producer to test the broker without running the REST API. Open a terminal:

```powershell
docker exec -it kafka-lab /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders.created --property parse.key=true --property key.separator=:
```

Enter each record on one line in `key:value` format:

```text
ORD-2001:{"eventId":"evt-2001","orderId":"ORD-2001","customerId":"CUS-02","amount":89000.00,"occurredAt":"2026-11-20T09:00:00Z"}
ORD-2002:{"eventId":"evt-2002","orderId":"ORD-2002","customerId":"CUS-03","amount":215000.00,"occurredAt":"2026-11-20T09:01:00Z"}
```

The console producer sends values as JSON strings without adding Spring Kafka type headers. Because our consumer configuration sets `spring.json.use.type.headers: false` and defaults to `OrderCreatedEvent`, these records can still be deserialized into events. Stop the console producer with `Ctrl+C` when done.

## 10. Inspecting the Consumer Group and Data

Check the progress of group `orders-lab`:

```powershell
docker exec kafka-lab /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group orders-lab
```

Observe the `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG` columns. How far the consumer has processed and committed appears in the group's offset; the log end offset shows the end of the partition's log. Persistent high lag can indicate the consumer is not keeping up with the write rate.

If the group does not appear yet, verify the consumer application has connected, the listener is subscribed to the topic, and there are no deserialization errors. Consumer groups are typically recorded by the broker once a consumer joins and begins using the group.

Self-check questions:

1. Why does Spring Boot running on the host use `localhost:9092`, while an application running inside the Docker network uses `kafka:29092`?
2. If a topic is created with one partition, what limits the parallel processing capacity of a single consumer group?
3. Why is `orderId` used as the key for events belonging to the same order?
4. If you change `auto-offset-reset` from `latest` to `earliest` after a group already has committed offsets, will the consumer automatically replay from the beginning?
5. Why is a replication factor of one appropriate only for a single-node lab broker?

## 11. Common Issues and Troubleshooting

| Symptom | Common Cause | How to Check or Fix |
|---|---|---|
| `Connection to node ... could not be established` | Broker not ready, wrong port, or unreachable advertised listener | Check `docker compose logs kafka`; verify the client uses `localhost:9092` or `kafka:29092` appropriately |
| Container runs but app fails to connect | App inside a container is using `localhost` | Change bootstrap servers to `kafka:29092` |
| `Topic ... does not exist` | Topic not created and auto-create is disabled | Run `kafka-topics.sh --create` or start the app with the `NewTopic` bean |
| Consumer reports deserialization error | Malformed JSON, wrong default type, or untrusted package | Check payload, `spring.json.value.default.type`, and `spring.json.trusted.packages` |
| HTTP returns error when publishing event | Producer not connected to broker or Kafka rejected the record | Check root cause in application logs and broker logs |
| Consumer does not see old records | Group has committed offsets at the end of the log or records expired past retention | Inspect group offsets; use a new group or intentionally reset offsets |
| Cannot create topic with replication factor 3 | Lab cluster has only one broker | Use replication factor 1 in the lab; multiple brokers are required to practice replication |
| Port 9092 already in use | Another service occupies the host port | Stop that service or update both the port mapping and advertised listener consistently |

When diagnosing connection issues, distinguish bootstrap errors from advertised listener errors. A client may connect to the initial bootstrap address and subsequently fail if the broker returns an advertised address unreachable from the client. This is why separate listeners are configured for the host and Docker network in the Compose file.

## 12. Stopping and Resetting the Environment

Stop containers while preserving the data volume:

```powershell
docker compose down
```

Restart with `docker compose up -d`; topics, records, and offsets saved in the volume remain intact. This is useful when pausing your study session.

To wipe all lab data and start with a clean cluster, run:

```powershell
docker compose down -v
```

The `-v` option deletes the `kafka_data` named volume, removing all topics, records, and metadata stored in the lab volume. Use it only when you intentionally want to start from scratch. Never run this command against a volume holding data you need to keep.

## 13. Expected Outcomes

The environment is ready when:

- Docker Compose starts the KRaft broker and the Kafka CLI can query the broker.
- Topic `orders.created` exists with three partitions and a replication factor of one.
- The Spring Boot application connects via `localhost:9092` when running on the host.
- The REST API publishes events keyed by `orderId` and the consumer receives them.
- The console consumer displays payload, key, partition, and offset.
- `kafka-consumer-groups.sh --describe` shows the `orders-lab` group and its consumption progress.

In subsequent lessons, you can expand this lab to multiple brokers to practice replication and recovery, add multiple consumer instances to observe rebalances, and configure retries, dead-letter topics, and transactions. Keeping the Compose file, project structure, and sample data consistent will help later exercises focus on the Kafka behaviors being studied.
