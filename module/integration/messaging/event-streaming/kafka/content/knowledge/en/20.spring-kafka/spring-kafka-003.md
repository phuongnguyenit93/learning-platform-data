# ProducerFactory, ConsumerFactory, and Environment-Based Configuration

Spring Kafka provides factories to create and manage Kafka producers and consumers. `ProducerFactory` supplies producers to `KafkaTemplate`; `ConsumerFactory` supplies consumers to listener containers. These two factories are the central points for configuring serializers, deserializers, broker connections, security, and Kafka client options.

In applications running across multiple environments, the same business flow may require different bootstrap servers, security protocols, consumer groups, listener counts, and timeouts. Configuration should be organized into a shared part and an environment-specific part. That way, business code does not need to know whether the application is running in local, staging, or production.

## 1. Roles of ProducerFactory and ConsumerFactory

`ProducerFactory<K, V>` is the abstraction that creates producers with key type `K` and value type `V`. The common implementation is `DefaultKafkaProducerFactory`. `KafkaTemplate<K, V>` uses this factory to send records, manage callbacks, and provide convenient send operations for Spring applications.

`ConsumerFactory<K, V>` is the abstraction that creates consumers. The common implementation is `DefaultKafkaConsumerFactory`. In Spring Kafka, the listener container obtains consumers from the factory, runs the `poll()` loop, invokes listeners, manages offsets, and coordinates rebalances. Applications using `@KafkaListener` normally do not create consumers or call `poll()` themselves.

| Component | Responsibility | Component that typically uses it |
|---|---|---|
| `ProducerFactory` | Creates and manages producer lifecycle, applies producer configuration | `KafkaTemplate`, transactional producer |
| `KafkaTemplate` | Sends records, selects topic/key/partition, and receives send results | Event-publishing services |
| `ConsumerFactory` | Creates consumers with group, deserializers, and client configuration | Listener container |
| `ConcurrentKafkaListenerContainerFactory` | Creates listener containers, configures concurrency, ack mode, and error handler | `@KafkaListener` |
| `@KafkaListener` | Declares record-receiving methods | Application service/component |

The two factories are not message storage. Producers still send records to brokers, and consumers still read records from topics according to Kafka's consumer groups, offsets, and partition assignments.

## 2. Producer and Consumer Lifecycle Managed by Factories

### ProducerFactory

`DefaultKafkaProducerFactory` creates producers from a configuration map. In a standard setup, the factory manages a shared producer and reuses it to avoid creating a new connection on every send. When transactions are enabled, the factory manages transactional producers by `transactional.id` and the corresponding caching mechanism.

Applications typically declare a single shared factory in the Spring context. Do not create a new `KafkaProducer` per event because each producer carries its own network resources, buffers, I/O threads, and initialization overhead. If there is a special need such as per-thread producers, configure it explicitly and close producers properly according to their lifecycle.

`KafkaTemplate` is usually created from `ProducerFactory` and injected into services:

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String payload) {
        kafkaTemplate.send("orders", orderId, payload);
    }
}
```

The send result is asynchronous. Applications must observe the future/callback when the business logic needs confirmation that the broker received the record. Calling `send()` must not be treated as proof that the record was successfully written.

### ConsumerFactory

`DefaultKafkaConsumerFactory` provides new consumers for listener containers. Each consumer belongs to a consumer group and is assigned partitions by Kafka. For a listener container with concurrency greater than 1, Spring Kafka creates multiple consumer instances for parallel processing; the number of useful consumers cannot exceed the number of partitions assigned to the group.

Do not share the same `KafkaConsumer` across multiple threads. `KafkaConsumer` is not thread-safe. Let the listener container manage poll threads, assignments, rebalances, and shutdown. If an application uses the consumer API directly outside Spring listeners, the application itself must follow thread-confinement rules and close consumers properly.

## 3. Common Configuration with Spring Boot

Spring Boot can auto-configure `ProducerFactory`, `ConsumerFactory`, `KafkaTemplate`, `KafkaAdmin`, and listener infrastructure from the `spring.kafka` namespace. When no special customization is needed, start with this configuration instead of manually declaring every bean.

Example `application.yml` containing shared values:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:localhost:9092}

    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        "[enable.idempotence]": true
        "[delivery.timeout.ms]": 120000

    consumer:
      group-id: ${KAFKA_CONSUMER_GROUP:orders-service}
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      enable-auto-commit: false
      auto-offset-reset: earliest
      properties:
        "[isolation.level]": read_committed

    listener:
      ack-mode: record
      concurrency: ${KAFKA_LISTENER_CONCURRENCY:3}
```

Meaning of key settings:

- `bootstrap-servers` is the initial address for producers/consumers to discover brokers and cluster metadata.
- Serializers/deserializers must match the data types the application sends and receives.
- `acks: all` requires broker acknowledgement according to the active replica policy; combined with idempotence, this helps the producer handle protocol-level retries more safely.
- `enable-auto-commit: false` lets the Spring Kafka container manage when offsets are committed according to the ack mode.
- `auto-offset-reset: earliest` only applies when the group has no valid offset; it does not automatically rewind already-committed offsets of an active group.
- `isolation.level: read_committed` suits consumers that should only read committed transactional records.
- `ack-mode: record` instructs the container to commit offsets after the listener successfully processes each record, following the container's ack/commit mechanism.
- `concurrency` is the number of concurrent consumer containers for the listener factory; balance it against partition count and downstream capacity.

Kafka client keys containing dots in the `properties` map are enclosed in brackets so Spring Boot preserves the key names intact, such as `[enable.idempotence]` and `[isolation.level]`.

If the application uses JSON instead of strings, you can replace `StringSerializer`/`StringDeserializer` with `JsonSerializer`/`JsonDeserializer`, then configure the default type and trusted packages for the consumer. Only trust packages of the event types you expect to receive; avoid broad wildcards in systems ingesting data from multiple sources.

## 4. Separating Environment Configuration with Profiles

Place stable properties in `application.yml`, and environment-specific values in `application-dev.yml`, `application-test.yml`, `application-staging.yml`, or `application-prod.yml`. Spring Boot loads files according to the active profile and allows environment variables to override configuration.

Example `application-dev.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:localhost:9092}
    properties:
      "[security.protocol]": PLAINTEXT
```

Example `application-prod.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    properties:
      "[security.protocol]": SASL_SSL
      "[sasl.mechanism]": SCRAM-SHA-512
      "[sasl.jaas.config]": ${KAFKA_SASL_JAAS_CONFIG}
```

Activate the profile via environment variables:

```bash
SPRING_PROFILES_ACTIVE=prod
KAFKA_BOOTSTRAP_SERVERS=broker-1.example.net:9093,broker-2.example.net:9093
KAFKA_SASL_JAAS_CONFIG='org.apache.kafka.common.security.scram.ScramLoginModule required username="app" password="...";'
```

These values only illustrate how configuration is passed. Actual credentials should come from a secret manager or the deployment platform's secret management mechanism; do not commit passwords or JAAS configs containing secrets to Git. Production also needs truststore/certificate configuration matching the cluster's TLS policy if the default JVM truststore is insufficient.

You can use environment variables that map directly to Spring Boot properties, such as `SPRING_KAFKA_BOOTSTRAP_SERVERS`, `SPRING_KAFKA_CONSUMER_GROUP_ID`, and `SPRING_KAFKA_PRODUCER_ACKS`. If you use custom placeholders like `KAFKA_BOOTSTRAP_SERVERS`, standardize variable names across manifests, Helm charts, or deployment pipelines.

### Values That Should Differ Across Environments

| Property | Local/dev | Staging | Production |
|---|---|---|---|
| Bootstrap servers | Local or container broker | Staging cluster | Production cluster |
| Security protocol | Can be `PLAINTEXT` in isolated environments | TLS/SASL per staging setup | TLS/SASL with managed secrets |
| Consumer group | Developer/test dedicated group | Staging group | Stable production service group |
| Topic | Dev/test topics | Staging topics | Production topics |
| Concurrency | Low for debugging | Close to production config | Tuned to partitions, load, and downstream capacity |
| Logging | More verbose | Controlled | Structured, avoiding payload/credential exposure |

Do not share consumer groups across dev, staging, and production. Environments sharing a group will compete for partitions and commit offsets together, causing testing to disrupt real data streams.

## 5. Customizing ProducerFactory and ConsumerFactory

When Spring Boot auto-configuration meets your needs, there is no need to redeclare factories. If you need custom serializers, custom partitioners, interceptors, transactions, or distinct client settings, you can declare factories explicitly.

Minimal example creating a producer factory:

```java
@Configuration
public class KafkaFactoryConfig {

    @Bean
    ProducerFactory<String, String> producerFactory(
            @Value("${spring.kafka.bootstrap-servers}") String bootstrapServers) {

        Map<String, Object> props = new HashMap<>();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class);
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class);
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

        return new DefaultKafkaProducerFactory<>(props);
    }
}
```

Example consumer factory:

```java
@Configuration
public class KafkaConsumerFactoryConfig {

    @Bean
    ConsumerFactory<String, String> consumerFactory(
            @Value("${spring.kafka.bootstrap-servers}") String bootstrapServers,
            @Value("${spring.kafka.consumer.group-id}") String groupId) {

        Map<String, Object> props = new HashMap<>();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");

        return new DefaultKafkaConsumerFactory<>(props);
    }
}
```

These are minimal examples showing that factories accept a configuration map. When declaring a factory manually, the application must put all required properties into the map, including security, SSL/SASL, timeouts, serializers/deserializers, and environment-specific properties. Do not assume all `spring.kafka.*` properties will automatically merge into a custom factory you create yourself. For applications with extensive configuration, build the map from strongly typed configuration or use Spring Boot's binding mechanism to avoid missing properties.

If you only need to adjust a few behaviors, consider keeping auto-configuration and customizing only the necessary beans. Declaring a custom `ProducerFactory` or `ConsumerFactory` may cause part of the default auto-configuration to back off; verify which beans Spring creates and which beans get injected into `KafkaTemplate`/listener containers.

## 6. Configuring Listener Containers per Flow

`ConsumerFactory` only creates consumers. `ConcurrentKafkaListenerContainerFactory` controls how the listener container uses those consumers, including concurrency, ack mode, batch mode, error handler, and interceptors.

Example creating a dedicated listener factory:

```java
@Configuration
public class OrdersListenerConfig {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String> ordersListenerFactory(
            ConsumerFactory<String, String> consumerFactory) {

        var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);
        factory.setConcurrency(3);
        factory.getContainerProperties()
                .setAckMode(ContainerProperties.AckMode.RECORD);
        return factory;
    }
}
```

A listener can select the factory by name:

```java
@KafkaListener(
        topics = "orders",
        containerFactory = "ordersListenerFactory"
)
public void onOrder(String payload) {
    orderService.handle(payload);
}
```

When another flow needs a batch listener, different concurrency, or a dedicated error handler, you can declare additional container factories. You do not necessarily need a separate `ConsumerFactory` for every listener if listeners share client settings; only split when group, deserializer, isolation, or consumer properties actually differ.

Concurrency does not mean an arbitrary number of processing threads. Each consumer in a group receives a set of partitions; if concurrency exceeds the assigned partitions, some consumers will remain idle. Increasing concurrency also increases connections and pressure on downstream databases/APIs.

## 7. Transactional Producers and Factories

When an application needs Kafka transactions, the factory must be configured to create transactional producers. In Spring Boot, you can set `spring.kafka.producer.transaction-id-prefix` with a unique prefix per application instance:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: ${KAFKA_TRANSACTION_ID_PREFIX}
```

The prefix must produce non-overlapping transactional IDs across concurrently active producers. When deploying multiple replicas, each replica needs its own stable value across the logical instance lifecycle. Reusing the same prefix/ID causes instances to fence each other.

For transactional listeners, configure the container and transaction manager to match the processing model. When using consume-transform-produce, input offsets must be sent in the same Kafka transaction as the output using the mechanism supported by Spring Kafka. Enabling a transactional producer does not automatically place database or HTTP operations inside that transaction.

Consumers reading transactional data need `isolation.level=read_committed` if they must not receive records from aborted transactions. This property is typically set in `spring.kafka.consumer.properties` as shown in the shared configuration example above.

## 8. Security Configuration and Secret Separation

`ProducerFactory` and `ConsumerFactory` use the same bootstrap servers, but may need the same or different access permissions. If a service only reads a topic, do not grant write or topic-admin permissions to that principal. If a service both consumes and produces, restrict permissions to only the necessary topics and operations.

Security properties are typically placed in `spring.kafka.properties` when shared, or in `spring.kafka.producer.properties`/`spring.kafka.consumer.properties` if applied to only one client:

```properties
spring.kafka.properties[security.protocol]=SASL_SSL
spring.kafka.properties[sasl.mechanism]=SCRAM-SHA-512
spring.kafka.properties[sasl.jaas.config]=${KAFKA_SASL_JAAS_CONFIG}
```

Do not include credentials in logs or exception messages returned to clients. Use TLS to encrypt connections, authenticate with SASL or a cluster-supported mechanism, and grant least-privilege permissions per principal. If producer and consumer use different authentication mechanisms, configure them in their separate namespaces rather than shared properties.

## 9. Verifying Configuration at Application Startup

A syntactically valid configuration can still be operationally wrong. For example, bootstrap servers pointing to the wrong cluster, consumer groups shared across environments, deserializers mismatched with listener types, or concurrency exceeding downstream capacity.

At startup or in a health/diagnostic endpoint, verify:

- Active profile and selected cluster bootstrap servers (without printing secrets).
- Producer serializers/deserializers and schema/type mappings matching the event contract.
- Consumer group, `auto.offset.reset`, `enable.auto.commit`, and `isolation.level` matching requirements.
- Security protocol, principal, and permissions on required topics.
- Partition count, concurrency, and downstream service capacity.
- Unique transaction ID prefix if transactions are enabled.

Do not expose the entire configuration map in logs because it may contain JAAS configs, passwords, or truststore credentials. Log non-sensitive fields such as profile, sanitized bootstrap hosts, group ID, and client ID.

## 10. Environment-Based Design Checklist

- Use shared `ProducerFactory` and `ConsumerFactory` beans in the Spring context; do not create clients per record.
- Let Spring Boot auto-configure factories when no special customization is needed.
- Put shared config in `application.yml`, and environment differences in profiles or environment variables.
- Use separate consumer groups and topics for dev, staging, and production.
- Manage credentials via a secret manager; do not commit passwords or JAAS configs.
- Ensure serializers/deserializers match data types and schema contracts.
- Disable auto-commit if the Spring Kafka container manages offsets; choose an appropriate ack mode.
- Size concurrency according to partition count and downstream capacity.
- If declaring factories manually, merge all security and client properties from the environment.
- Use a unique transactional ID prefix per instance if Kafka transactions are enabled.
- Monitor connection errors, serialization errors, authentication errors, consumer lag, and processing time.

`ProducerFactory` and `ConsumerFactory` form the configuration boundary between the Spring application and the Kafka client. Combining shared factories, Spring Boot profiles, and environment variables enables one codebase to run across environments while keeping producer, consumer, listener, and security configurations consistent. When factory customization is required, manage the full property map and client lifecycle carefully to avoid accidentally omitting production settings or opening too many connections.
