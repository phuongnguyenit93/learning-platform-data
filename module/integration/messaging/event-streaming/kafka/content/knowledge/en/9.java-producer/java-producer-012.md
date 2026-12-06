# Building a Complete Java Producer with Externalized Configuration

A Kafka producer used in real-world applications must do more than just call `send()`: it must load environment-specific configuration, connect to the right cluster, serialize data, choose keys to preserve ordering, handle callbacks and send failures, manage retries, and shut down gracefully when the application stops. Values that vary across local, staging, and production environments must be kept outside source code; credentials must be provided via a secret store or the deployment platform's security mechanism.

This lesson builds a standalone Java producer using the Kafka Producer API, Java 17, Maven, and the Kafka client. The application reads `bootstrap.servers`, topic, and batching parameters from an external properties file, allows environment variables to override corresponding settings, publishes keyed JSON events, reads metadata in callbacks, and awaits all sends before closing the producer.

The sample producer enables `acks=all` and idempotence to improve reliability across retries. This provides a solid foundation for extending to Spring Kafka: `KafkaTemplate` uses the same Kafka producer client, so the same principles for configuration, partition keys, batching, callbacks, timeouts, and secret management apply.

## 1. Application architecture and send flow

The application consists of these components:

| Component | Responsibility |
|---|---|
| `ProducerConfigLoader` | Loads external config file, applies environment overrides, and validates values |
| `ProducerSettings` | Holds the topic and validated Kafka client properties |
| `OrderCreatedEvent` | Business event model to be sent |
| `KafkaOrderProducer` | Serializes events, builds records, sends asynchronously, and handles callbacks |
| `ProducerApplication` | Bootstraps the app, emits sample data, awaits completion, and closes the producer |

```mermaid
flowchart LR
    A[producer.properties] --> C[ProducerConfigLoader]
    E[Environment variables] --> C
    C --> S[ProducerSettings]
    S --> P[KafkaOrderProducer]
    D[OrderCreatedEvent] --> P
    P --> R[Kafka Producer API]
    R --> B[Kafka broker / partition leader]
    B --> CB[Send callback: metadata or error]
```

Flow for sending an event:

1. Read and validate configuration before opening connections.
2. Create an event with a unique `eventId` and stable `orderId`.
3. Serialize the event to JSON.
4. Use `orderId` as the key so events for the same order route to the same partition.
5. Send the record asynchronously; the callback receives metadata or an exception.
6. Wait for futures to complete at points requiring confirmation, then close the producer to release resources.

## 2. Setting up the Java and Maven project

Environment requirements:

| Tool | Requirement |
|---|---|
| JDK | Java 17 or higher |
| Maven | Maven 3.8 or higher, or Maven Wrapper |
| Kafka | A cluster with broker listeners reachable from the application host |
| IDE | IntelliJ IDEA, Eclipse, or VS Code with Java support |

Create the project layout:

```text
kafka-java-producer/
├── config/
│   └── producer.properties
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/kafkaproducer/
                ├── ProducerApplication.java
                ├── config/
                │   ├── ProducerConfigLoader.java
                │   └── ProducerSettings.java
                ├── event/
                │   └── OrderCreatedEvent.java
                └── producer/
                    └── KafkaOrderProducer.java
```

`config/producer.properties` lives outside `src/main/resources`, so it is not packaged inside the JAR by default. At deployment time, mount this file from an external config directory or pass another path when running the application.

Create `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>kafka-java-producer</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <kafka.version>3.9.1</kafka.version>
        <jackson.version>2.18.2</jackson.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.kafka</groupId>
            <artifactId>kafka-clients</artifactId>
            <version>${kafka.version}</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.datatype</groupId>
            <artifactId>jackson-datatype-jsr310</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>1.7.36</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The versions in the POM are illustrative. In production, choose a Kafka client version compatible with your cluster and your organization's dependency policy; upgrade libraries with proper testing rather than bumping dependencies ad hoc.

## 3. Creating an external configuration file

Create `config/producer.properties`:

```properties
# Application setting: removed before KafkaProducer is created.
app.topic=orders.created

# Bootstrap addresses are seed brokers, not a proxy for every request.
bootstrap.servers=localhost:9092
client.id=orders-java-producer

# Reliability settings.
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5

# Batching and compression.
batch.size=32768
linger.ms=5
buffer.memory=33554432
compression.type=lz4

# Timeouts in milliseconds.
request.timeout.ms=30000
delivery.timeout.ms=120000
max.block.ms=60000

# Security for local development. Use SSL/SASL_SSL in secured environments.
security.protocol=PLAINTEXT
```

Meaning of key properties:

| Property | Role |
|---|---|
| `bootstrap.servers` | Seed broker list for initial client metadata discovery |
| `client.id` | Client identifier in broker logs and metrics |
| `acks=all` | Wait for acknowledgements from current replicas in ISR |
| `enable.idempotence=true` | Reduces duplicates caused by retries within the same producer session |
| `retries` | Number of retriable error retries allowed within delivery timeout |
| `max.in.flight.requests.per.connection` | Maximum unacknowledged requests per connection |
| `batch.size` | Target batch size per partition |
| `linger.ms` | Wait time for additional records to form a batch |
| `buffer.memory` | Buffer memory for records waiting to be sent |
| `compression.type` | Batch compression codec, e.g., `lz4`, `zstd`, `gzip`, `snappy`, or `none` |
| `request.timeout.ms` | Wait time for a response to a single request |
| `delivery.timeout.ms` | Maximum total time for a record to succeed or report failure |
| `max.block.ms` | Time limit for certain send operations waiting on metadata or buffer availability |

`batch.size` is a target size, not a guarantee every batch will be full. Batches may be dispatched earlier when `linger.ms` expires, when buffer space needs freeing, or when other send triggers occur. `delivery.timeout.ms` must be greater than or equal to `request.timeout.ms + linger.ms` as required by the Kafka producer.

Never store real usernames/passwords in properties files committed to Git. Sample files contain only non-sensitive settings; credentials are injected via environment variables, secret managers, mounted secret files, or the deployment platform's security mechanisms.

`acks=all` waits for all replicas currently in ISR to acknowledge, not necessarily every replica originally assigned. For a topic with replication factor 3 requiring at least two synchronized replicas, configure `min.insync.replicas=2` at the topic or broker level. If ISR drops to one, Kafka rejects `acks=all` writes to protect durability. Example creating the topic on a three-broker cluster:

```bash
kafka-topics.sh \
  --bootstrap-server broker-1:9092 \
  --create \
  --topic orders.created \
  --partitions 3 \
  --replication-factor 3 \
  --config min.insync.replicas=2
```

With a single-broker lab, use replication factor 1 and min ISR 1; that setup only tests local sending flow and does not verify broker fault tolerance.

## 4. Loading configuration and overriding with environment variables

Application precedence order:

1. Read the specified properties file.
2. Apply matching environment variables if present and non-blank.
3. Populate safe defaults for undeclared properties.
4. Validate configuration before instantiating the Kafka producer.

Create `ProducerSettings.java`:

```java
package com.example.kafkaproducer.config;

import java.util.Properties;

public record ProducerSettings(String topic, Properties kafkaProperties) {
}
```

Create `ProducerConfigLoader.java`:

```java
package com.example.kafkaproducer.config;

import org.apache.kafka.common.serialization.StringSerializer;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.Properties;

public final class ProducerConfigLoader {
    private static final Map<String, String> ENV_OVERRIDES = Map.ofEntries(
            Map.entry("KAFKA_BOOTSTRAP_SERVERS", "bootstrap.servers"),
            Map.entry("KAFKA_CLIENT_ID", "client.id"),
            Map.entry("KAFKA_SECURITY_PROTOCOL", "security.protocol"),
            Map.entry("KAFKA_SASL_MECHANISM", "sasl.mechanism"),
            Map.entry("KAFKA_SASL_JAAS_CONFIG", "sasl.jaas.config"),
            Map.entry("KAFKA_SSL_TRUSTSTORE_LOCATION", "ssl.truststore.location"),
            Map.entry("KAFKA_SSL_TRUSTSTORE_PASSWORD", "ssl.truststore.password"),
            Map.entry("KAFKA_SSL_KEYSTORE_LOCATION", "ssl.keystore.location"),
            Map.entry("KAFKA_SSL_KEYSTORE_PASSWORD", "ssl.keystore.password"),
            Map.entry("KAFKA_ACKS", "acks"),
            Map.entry("KAFKA_COMPRESSION_TYPE", "compression.type"),
            Map.entry("KAFKA_LINGER_MS", "linger.ms"),
            Map.entry("KAFKA_BATCH_SIZE", "batch.size"),
            Map.entry("KAFKA_BUFFER_MEMORY", "buffer.memory"),
            Map.entry("KAFKA_REQUEST_TIMEOUT_MS", "request.timeout.ms"),
            Map.entry("KAFKA_DELIVERY_TIMEOUT_MS", "delivery.timeout.ms"),
            Map.entry("KAFKA_MAX_BLOCK_MS", "max.block.ms")
    );

    private ProducerConfigLoader() {
    }

    public static ProducerSettings load(Path configPath) throws IOException {
        Properties properties = new Properties();

        try (Reader reader = Files.newBufferedReader(configPath, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }

        applyEnvironmentOverrides(properties);

        String topic = properties.getProperty("app.topic", "orders.created").trim();
        properties.remove("app.topic");

        properties.putIfAbsent("client.id", "orders-java-producer");
        properties.putIfAbsent("acks", "all");
        properties.putIfAbsent("enable.idempotence", "true");
        properties.putIfAbsent("retries", "2147483647");
        properties.putIfAbsent("max.in.flight.requests.per.connection", "5");
        properties.putIfAbsent("batch.size", "32768");
        properties.putIfAbsent("linger.ms", "5");
        properties.putIfAbsent("buffer.memory", "33554432");
        properties.putIfAbsent("compression.type", "lz4");
        properties.putIfAbsent("request.timeout.ms", "30000");
        properties.putIfAbsent("delivery.timeout.ms", "120000");
        properties.putIfAbsent("max.block.ms", "60000");

        // This application serializes event JSON to String before sending.
        properties.setProperty("key.serializer", StringSerializer.class.getName());
        properties.setProperty("value.serializer", StringSerializer.class.getName());

        validate(topic, properties);
        return new ProducerSettings(topic, properties);
    }

    private static void applyEnvironmentOverrides(Properties properties) {
        ENV_OVERRIDES.forEach((environmentName, propertyName) -> {
            String value = System.getenv(environmentName);
            if (value != null && !value.isBlank()) {
                properties.setProperty(propertyName, value.trim());
            }
        });
    }

    private static void validate(String topic, Properties properties) {
        if (topic.isBlank()) {
            throw new IllegalArgumentException("app.topic must not be blank");
        }

        String bootstrapServers = properties.getProperty("bootstrap.servers", "").trim();
        if (bootstrapServers.isBlank()) {
            throw new IllegalArgumentException("bootstrap.servers is required");
        }

        String acks = properties.getProperty("acks", "all")
                .trim().toLowerCase(java.util.Locale.ROOT);
        properties.setProperty("acks", acks);
        if (!"all".equalsIgnoreCase(acks) && !"-1".equals(acks)) {
            throw new IllegalArgumentException(
                    "This producer requires acks=all (or -1) for the configured durability policy");
        }

        if (!Boolean.parseBoolean(properties.getProperty("enable.idempotence", "true"))) {
            throw new IllegalArgumentException("enable.idempotence must be true");
        }

        int retries = Integer.parseInt(properties.getProperty("retries"));
        int maxInFlight = Integer.parseInt(
                properties.getProperty("max.in.flight.requests.per.connection"));
        if (retries < 1 || maxInFlight < 1 || maxInFlight > 5) {
            throw new IllegalArgumentException(
                    "Idempotent producer requires retries > 0 and max.in.flight.requests.per.connection between 1 and 5");
        }

        long requestTimeout = Long.parseLong(properties.getProperty("request.timeout.ms"));
        long deliveryTimeout = Long.parseLong(properties.getProperty("delivery.timeout.ms"));
        long linger = Long.parseLong(properties.getProperty("linger.ms"));
        if (deliveryTimeout < requestTimeout + linger) {
            throw new IllegalArgumentException(
                    "delivery.timeout.ms must be >= request.timeout.ms + linger.ms");
        }

        String protocol = properties.getProperty("security.protocol", "PLAINTEXT")
                .trim().toUpperCase(java.util.Locale.ROOT);
        properties.setProperty("security.protocol", protocol);
        if (!Map.of("PLAINTEXT", true, "SSL", true,
                "SASL_PLAINTEXT", true, "SASL_SSL", true).containsKey(protocol)) {
            throw new IllegalArgumentException("Unsupported security.protocol: " + protocol);
        }

        if (protocol.startsWith("SASL_")) {
            require(properties, "sasl.mechanism");
            require(properties, "sasl.jaas.config");
        }
    }

    private static void require(Properties properties, String name) {
        if (properties.getProperty(name, "").isBlank()) {
            throw new IllegalArgumentException(name + " is required for SASL connections");
        }
    }
}
```

The loader fixes serializers to `StringSerializer` because the producer class converts events into JSON strings before sending. `app.topic` is an application-specific setting, so it is extracted and removed from `Properties` before passing the properties to the Kafka client.

Validating `acks`, idempotence, and in-flight request count prevents misconfigurations from accidentally weakening this example's durability policy. If a workload requires `acks=1` or a non-idempotent producer, define a separate profile, evaluate the risk, and update validation intentionally.

## 5. Defining the business event

Create `OrderCreatedEvent.java`:

```java
package com.example.kafkaproducer.event;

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

`eventId` is a unique identifier for correlation and to help consumers process idempotently. `orderId` is the Kafka record key, ensuring events for the same order are normally routed to the same partition. `occurredAt` records when the business event occurred; the event's timestamp does not replace broker timestamps or offsets.

Do not use an arbitrary Java object as a key without defining explicit serialization rules. Here, the key is the string `orderId`, which is easy to inspect with CLI tools and stable across application versions.

## 6. Building KafkaOrderProducer

Create `KafkaOrderProducer.java`:

```java
package com.example.kafkaproducer.producer;

import com.example.kafkaproducer.config.ProducerSettings;
import com.example.kafkaproducer.event.OrderCreatedEvent;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class KafkaOrderProducer implements AutoCloseable {
    private static final Logger log = LoggerFactory.getLogger(KafkaOrderProducer.class);

    private final String topic;
    private final KafkaProducer<String, String> producer;
    private final ObjectMapper objectMapper;

    public KafkaOrderProducer(ProducerSettings settings) {
        this.topic = settings.topic();
        this.producer = new KafkaProducer<>(settings.kafkaProperties());
        this.objectMapper = new ObjectMapper()
                .registerModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }

    public CompletableFuture<RecordMetadata> send(OrderCreatedEvent event) {
        CompletableFuture<RecordMetadata> result = new CompletableFuture<>();
        final String json;

        try {
            json = objectMapper.writeValueAsString(event);
        } catch (JsonProcessingException exception) {
            result.completeExceptionally(exception);
            return result;
        }

        ProducerRecord<String, String> record =
                new ProducerRecord<>(topic, event.orderId(), json);
        record.headers().add("event-type", "OrderCreated".getBytes(StandardCharsets.UTF_8));
        record.headers().add("event-id", event.eventId().getBytes(StandardCharsets.UTF_8));

        try {
            producer.send(record, (metadata, exception) -> {
                if (exception != null) {
                    log.error("Kafka send failed for eventId={}", event.eventId(), exception);
                    result.completeExceptionally(exception);
                    return;
                }

                log.info("Sent eventId={} topic={} partition={} offset={}",
                        event.eventId(), metadata.topic(),
                        metadata.partition(), metadata.offset());
                result.complete(metadata);
            });
        } catch (RuntimeException exception) {
            // send() can fail synchronously, for example if the producer is closed
            // or the metadata/buffer wait exceeds max.block.ms.
            result.completeExceptionally(exception);
        }

        return result;
    }

    @Override
    public void close() {
        producer.close(Duration.ofSeconds(10));
    }
}
```

The producer is created once and reused throughout the application's lifecycle. `KafkaProducer` is thread-safe; never create a new producer per record, as that increases connections, buffers, threads, and startup overhead.

`send()` returns immediately after the record enters the asynchronous send pipeline. The callback runs when the Kafka client receives an outcome or error. On success, `RecordMetadata` provides topic, partition, offset, and timestamp. On failure, the future completes exceptionally so callers can aggregate outcomes.

Distinguish two error groups:

- Synchronous errors right at the `send()` call, such as a closed producer, invalid configuration, or metadata/buffer wait exceeding `max.block.ms`.
- Asynchronous errors in the callback, such as broker timeouts, authorization failures, or requests exhausting retries/delivery timeout.

Never log passwords, JAAS configs, or the entire `Properties` object. Logging the event ID, topic, partition, offset, and error type is sufficient for routine troubleshooting.

## 7. Creating the publishing application and closing the producer properly

Create `ProducerApplication.java`:

```java
package com.example.kafkaproducer;

import com.example.kafkaproducer.config.ProducerConfigLoader;
import com.example.kafkaproducer.config.ProducerSettings;
import com.example.kafkaproducer.event.OrderCreatedEvent;
import com.example.kafkaproducer.producer.KafkaOrderProducer;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public class ProducerApplication {
    private static final Logger log = LoggerFactory.getLogger(ProducerApplication.class);

    public static void main(String[] args) throws Exception {
        String configFile = args.length > 0
                ? args[0]
                : System.getenv().getOrDefault(
                        "PRODUCER_CONFIG", "config/producer.properties");
        int count = args.length > 1 ? Integer.parseInt(args[1]) : 10;

        if (count < 1) {
            throw new IllegalArgumentException("record count must be greater than zero");
        }

        ProducerSettings settings = ProducerConfigLoader.load(Path.of(configFile));
        log.info("Starting producer: topic={}, bootstrap.servers={}, client.id={}",
                settings.topic(),
                settings.kafkaProperties().getProperty("bootstrap.servers"),
                settings.kafkaProperties().getProperty("client.id"));

        try (KafkaOrderProducer producer = new KafkaOrderProducer(settings)) {
            List<CompletableFuture<RecordMetadata>> sends = new ArrayList<>();

            for (int i = 1; i <= count; i++) {
                OrderCreatedEvent event = new OrderCreatedEvent(
                        UUID.randomUUID().toString(),
                        "ORD-%05d".formatted(i),
                        "CUS-%02d".formatted(i % 10),
                        BigDecimal.valueOf(100_000L + i * 1_000L),
                        Instant.now()
                );
                sends.add(producer.send(event));
            }

            CompletableFuture.allOf(sends.toArray(CompletableFuture[]::new))
                    .get(2, TimeUnit.MINUTES);

            log.info("Successfully acknowledged {} records", sends.size());
        } catch (Exception exception) {
            log.error("Producer execution failed", exception);
            throw exception;
        }
    }
}
```

The application sends a batch of records asynchronously and awaits all futures. When every future succeeds, execution exits try-with-resources and the producer closes. `close(Duration)` gives the Kafka client a window to finish pending requests and release resources.

In continuously running services, never collect unbounded futures in a list. Cap the number of records awaiting acknowledgement, split work into send windows, or apply backpressure. If the producer emits faster than brokers can accept, buffers fill and sends block up to `max.block.ms` or fail.

## 8. Security configuration via environment variables

For clusters using SASL/SCRAM over TLS, the properties file can hold non-sensitive parameters:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
```

Credentials are supplied via environment variables or the platform's secret injection. PowerShell example for a lab environment:

```powershell
$env:KAFKA_SECURITY_PROTOCOL = "SASL_SSL"
$env:KAFKA_SASL_MECHANISM = "SCRAM-SHA-512"
$env:KAFKA_SASL_JAAS_CONFIG = 'org.apache.kafka.common.security.scram.ScramLoginModule required username="<username>" password="<password>";'
$env:KAFKA_SSL_TRUSTSTORE_LOCATION = "C:\secrets\kafka-truststore.jks"
$env:KAFKA_SSL_TRUSTSTORE_PASSWORD = "<truststore-password>"
```

Environment variables only illustrate dynamic configuration injection. In production, prefer a secret manager or restricted mounted secrets; avoid recording credentials in shell history, committed config files, logs, or process listings. Clear environment variables from your terminal session after testing.

For TLS using the JVM's default truststore, configure the truststore via JVM options instead of placing passwords in properties. For mTLS, configure the client keystore and certificate appropriately. DNS names in certificates must match the broker hostnames advertised to clients.

If using `SASL_PLAINTEXT`, credentials are not encrypted by TLS; use it only when network and security policies allow. In production environments, `SASL_SSL` or `SSL` is normally preferred.

## 9. Running the producer

From the project root directory, verify JDK and Maven:

```powershell
java -version
mvn -version
```

Build the project:

```powershell
mvn clean package
```

Run and send 10 records using the default configuration:

```powershell
mvn exec:java "-Dexec.mainClass=com.example.kafkaproducer.ProducerApplication" "-Dexec.args=config/producer.properties 10"
```

You can change the config file path and record count:

```powershell
mvn exec:java "-Dexec.mainClass=com.example.kafkaproducer.ProducerApplication" "-Dexec.args=config/producer.properties 100"
```

Or override the bootstrap server via an environment variable without editing the file:

```powershell
$env:KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
mvn exec:java "-Dexec.mainClass=com.example.kafkaproducer.ProducerApplication" "-Dexec.args=config/producer.properties 10"
```

To read the config file from another location, pass the path as the first argument:

```powershell
mvn exec:java "-Dexec.mainClass=com.example.kafkaproducer.ProducerApplication" "-Dexec.args=C:/app-config/producer.properties 10"
```

On successful send, logs look like:

```text
Sent eventId=... topic=orders.created partition=1 offset=0
Sent eventId=... topic=orders.created partition=2 offset=0
Successfully acknowledged 10 records
```

Exact partitions and offsets depend on metadata and existing data. Because `orderId` is the key, events sharing an `orderId` route to the same partition under the current partitioner; different orders may land on different partitions.

## 10. Verifying records in Kafka

Open another terminal and read the topic from the beginning:

```bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic orders.created \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

The consumer displays keys `ORD-...`, JSON payloads, partitions, and offsets. Confirm `eventId`, `orderId`, `customerId`, `amount`, and `occurredAt` have the expected values. If the topic already contains older data, reading from the beginning includes records from prior runs; filter by `eventId` or timestamp to reconcile.

Check the topic and partition count:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders.created
```

If the topic does not exist and broker auto-creation is disabled, create the topic beforehand with `kafka-topics.sh --create` or your application's topic management workflow. The producer in this example does not create topics automatically.

## 11. Error handling and retries

The Kafka producer automatically retries retriable errors within `delivery.timeout.ms`. With idempotence enabled, the producer uses its producer ID and sequence numbers so brokers identify retries from the same producer session, preventing protocol-level retry duplicates.

| Error / Symptom | Common Cause | Resolution |
|---|---|---|
| `TimeoutException` on send | Slow broker, network failure, full buffer, or unacknowledged request | Inspect broker/network, request timeout, delivery timeout, and buffer waits |
| `NotEnoughReplicas` | ISR is below `min.insync.replicas` while using `acks=all` | Restore replicas and inspect ISR; do not lower the threshold just to hide errors |
| `NotLeaderOrFollowerException` | Stale metadata or partition just changed leader | Kafka client refreshes metadata and retries; check leader broker if persistent |
| `SerializationException` | Unserializable payload or serializer type mismatch | Inspect event, `ObjectMapper`, and configured serializers |
| `TopicAuthorizationException` | Principal lacks write permission on topic | Check ACLs/RBAC and active principal |
| `SaslAuthenticationException` | Invalid SASL mechanism or credentials | Check mechanism, JAAS config, and injected secrets |
| `SSLHandshakeException` | Mismatched certificate, truststore, hostname, or TLS protocol | Check CA, SAN hostnames, and truststore/keystore |
| `BufferExhaustedException` or blocked sends | Application emits faster than brokers acknowledge | Cap in-flight requests in the application; monitor buffers and throughput |

Avoid writing retry loops in callbacks that blindly resend all errors without classification. A timeout can happen after the broker appended the record while the response was lost; retrying at the application layer can produce duplicate events. Use an idempotent producer for protocol retries and pair `eventId` with consumer idempotency to handle duplicates at the business layer.

`delivery.timeout.ms` bounds the total time the producer tries to deliver a record, including retries. Increasing timeouts will not fix broken brokers or networks; it only extends how long the application waits before receiving a final failure.

## 12. Batching, throughput, and backpressure

The producer batches records per topic-partition. `batch.size`, `linger.ms`, `buffer.memory`, and `compression.type` affect batching efficiency:

| Situation | Tuning Action to Measure |
|---|---|
| Batches consistently small under steady load | Try increasing `linger.ms` or `batch.size` |
| `p95`/`p99` latency too high | Reduce linger, inspect broker/network, and check serialization time |
| High CPU during compression | Compare `lz4`, `zstd`, `snappy`, `gzip`, and `none` on real payloads |
| Buffer frequently full | Reduce emission rate, scale broker capacity, or adjust `buffer.memory` within limits |
| One partition is hot | Inspect key distribution; a high-volume key concentrates traffic onto one partition |

Do not change every parameter at once. Hold data, partition count, and `acks` constant, adjust one related group of parameters, and measure throughput, `p95`/`p99` latency, CPU, network, and buffer wait times. When order-level ordering is required, never drop the key solely to spread load; evaluate `orderId` distribution and size partitions accordingly.

## 13. Principles for operating a producer in production

- Externalize `bootstrap.servers`, topic, timeouts, compression, and producer parameters into config files or environment configuration.
- Never commit passwords, JAAS configs, or private keys to Git.
- Provide multiple seed brokers and ensure all `advertised.listeners` are reachable from the application environment.
- Choose `acks`, idempotence, and `min.insync.replicas` to match topic durability requirements.
- Use stable entity keys whenever partition-level ordering is needed.
- Reuse a single long-lived producer; never instantiate a producer per record.
- Handle both synchronous errors and asynchronous callbacks.
- Cap pending records and implement backpressure.
- Close the producer with a bounded timeout during application shutdown.
- Monitor send rate, request latency, batch size, record queue time, available buffer bytes, retries, and error rates.
- Use `eventId` for tracing and make consumers idempotent when business side effects cannot share a transaction with Kafka.

## 14. Extending with Spring Kafka

When moving to Spring Boot 3 and Spring Kafka 3, Spring Kafka manages the Kafka client through `ProducerFactory` and `KafkaTemplate`. Equivalent settings can live in `application.yml` or external configuration:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:localhost:9092}
    producer:
      acks: all
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        compression.type: lz4
        linger.ms: 5
        batch.size: 32768
```

Producer service sending keyed events:

```java
import java.util.concurrent.CompletableFuture;

import com.example.kafkaproducer.event.OrderCreatedEvent;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreatedEvent>> publish(
            OrderCreatedEvent event) {
        return kafkaTemplate.send("orders.created", event.orderId(), event);
    }
}
```

Spring manages producer lifecycle with the application context; you do not need to instantiate and close `KafkaProducer` manually inside each service. The application must still handle futures/callbacks, send errors, and appropriate retry rules. With Spring Boot, rely on Spring Boot's dependency management to select a compatible Spring Kafka version rather than overriding the Kafka client version independently without checking compatibility matrices.

## 15. Hands-on exercises and completion criteria

Complete the following exercises:

1. Run the producer against `localhost:9092`, send 10 events, and verify keys, JSON payloads, partitions, and offsets.
2. Change `KAFKA_BOOTSTRAP_SERVERS` to another endpoint without editing the config file; confirm the environment variable takes precedence.
3. Change `app.topic` in the config file and verify records are sent to the new topic.
4. Vary `linger.ms` and `batch.size`, send the same record count, and compare latency and throughput.
5. Stop a broker in a lab cluster, observe error/retry callbacks, and watch the producer resume succeeding.
6. Configure `SASL_SSL` via environment secrets in a secured lab cluster and verify no credentials appear in logs.
7. Test setting `acks=1`; confirm the loader rejects it because this producer profile requires `acks=all`.

The application meets requirements when:

- It reads configuration from an external file outside source code.
- Environment variables override properties declared in the file.
- It rejects configs missing bootstrap servers or weakening the profile's idempotence/`acks` policy.
- It sends JSON events with stable keys and `event-type`, `event-id` headers.
- Callbacks record metadata on success and fail the future on failure.
- It awaits pending sends and closes the producer with a bounded timeout.
- It never writes credentials or full Kafka properties into logs.

## 16. Summary

| Component | Role |
|---|---|
| External properties | Configuration that changes per environment without editing source code |
| Environment override | Injects runtime settings and secrets from the deployment environment |
| `bootstrap.servers` | Starting point for discovering the cluster and metadata |
| `acks=all` + idempotence | Improves reliability during sends and retries |
| Record key | Routes partitions and preserves entity-level order within a partition |
| Callback/Future | Receives asynchronous send outcomes |
| `delivery.timeout.ms` | Bounds total record delivery time |
| `batch.size` and `linger.ms` | Controls batch accumulation behavior |
| `close(Duration)` | Completes pending requests and releases producer resources |

A complete Java producer must manage configuration, data contracts, connectivity, retries, error handling, and resource lifecycles. By externalizing configuration, enforcing durability policies, using stable keys, sending asynchronously under backpressure, and closing the producer cleanly, applications can deploy consistently across environments and transition smoothly to Spring Kafka.
