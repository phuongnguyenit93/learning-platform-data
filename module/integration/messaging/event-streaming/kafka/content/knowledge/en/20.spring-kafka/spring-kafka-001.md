# Role of Spring for Apache Kafka and Spring Boot auto-configuration

## Lesson Objectives

Apache Kafka provides a Java client for producers to send records and consumers to read records. When building Spring applications, development teams often also need dependency injection, centralized configuration, consumer lifecycle management, listener annotations, error handling, and integration with the Spring ecosystem. Spring for Apache Kafka provides those components; Spring Boot auto-configuration wires them to application configuration to reduce manual configuration.

After this lesson, you can:

- Distinguish the roles of the Apache Kafka Java client, Spring for Apache Kafka, and Spring Boot.
- Explain `KafkaTemplate`, `ProducerFactory`, `ConsumerFactory`, and the listener container.
- Understand how Spring Boot creates default Kafka beans based on the classpath and configuration.
- Configure the broker, producer, consumer, and listener via `application.yml`.
- Use `@KafkaListener` and inject `KafkaTemplate` into services.
- Know when Boot auto-configuration creates default beans and when custom beans replace that configuration.
- Choose an appropriate customization approach without creating duplicate producer/consumer configurations.
- Inspect the actual configuration, handle startup errors, and organize configuration by environment.

## 1. Three Technology Layers in a Spring Kafka Application

### 1.1. Apache Kafka Java client

The Kafka client is the official Java library for communicating with a Kafka cluster. The two core APIs are:

- `KafkaProducer<K, V>` sends records to topics.
- `KafkaConsumer<K, V>` subscribes to topics, polls records, and manages offsets.

The client provides capabilities such as serialization, partitioning, batching, retries, consumer groups, offset commits, and transactions. If used directly, the application must create, configure, and manage the lifecycle of producers and consumers itself.

### 1.2. Spring for Apache Kafka

Spring for Apache Kafka is a framework that integrates Kafka with the Spring programming model. It builds abstractions and management components around the Java client, for example:

- `KafkaTemplate` provides a Spring-style messaging API.
- `ProducerFactory` creates and manages producers.
- `ConsumerFactory` creates consumers for listener containers.
- Listener containers run the poll loop and invoke methods annotated with `@KafkaListener`.
- `KafkaAdmin` supports Kafka resource administration such as declaring topics.
- Error handlers, retry, recovery, transactions, and message conversion integrate with Spring.

Spring Kafka does not replace the Kafka broker or the Kafka protocol. Ultimately, operations are still executed by the Kafka Java client.

### 1.3. Spring Boot auto-configuration

Spring Boot auto-configures common beans based on dependencies present on the classpath, externalized application configuration, and beans declared by the application itself. For Spring Kafka, Boot can create the producer factory, consumer factory, `KafkaTemplate`, listener container factory, and necessary administrative components.

The goal is to let applications start with a small configuration and customize only what is actually needed. Boot does not create a Kafka cluster automatically; `bootstrap-servers` must still point to a running broker.

```text
application.yml / environment variables
                 |
                 v
       Spring Boot configuration
                 |
                 v
          KafkaProperties
                 |
                 v
        Boot auto-configuration
                 |
       +---------+----------+
       |         |          |
       v         v          v
 Producer     Consumer   Listener
 Factory      Factory    Container Factory
       |         |          |
       v         v          v
 KafkaTemplate  KafkaConsumer  @KafkaListener
       |         |          |
       +---------+----------+
                 |
                 v
             Kafka cluster
```

## 2. Dependencies and Initial Configuration

### 2.1. Adding Spring Kafka to a Project

For a Spring Boot project using Maven, add the `spring-kafka` dependency. If the project already uses the Spring Boot parent or dependency management/BOM, it is common to let Boot manage compatible versions:

```xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

Do not arbitrarily pick a Spring Kafka version without checking the compatibility matrix with Spring Boot, Spring Framework, and the Kafka client. Spring Boot dependency management already selects a set of versions tested together; only override when there is a reason and compatibility has been verified.

For Java applications that do not use Boot, Spring Kafka can still be used, but configuration and required beans must be declared manually. This lesson focuses on Spring Boot.

### 2.2. Declaring the Broker in `application.yml`

Example minimal configuration for a producer and consumer using `String`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
```

Meaning:

- `bootstrap-servers`: broker addresses used to initiate the connection and fetch metadata.
- `consumer.group-id`: default consumer group for listeners if a listener does not specify its own group.
- `consumer.auto-offset-reset`: policy when the group has no valid offset.
- `consumer.enable-auto-commit`: enables/disables the Kafka client's auto-commit offset.
- `key-serializer` and `value-serializer`: convert objects on the producer side into bytes.
- `key-deserializer` and `value-deserializer`: convert bytes on the consumer side into objects.

`localhost:9092` is only appropriate when the application runs on a machine that can reach the broker at that address. If the application runs in containers or Kubernetes, the address may need to use service DNS and a listener matching the application's network.

### 2.3. Configuration Does Not Mean the Broker Is Ready

Boot can create Kafka beans even if the broker is not yet reachable when the context initializes. Actual connections usually happen when a producer sends or a consumer starts operating. When the application starts up but cannot consume, check DNS, ports, listeners, authentication, TLS, and ACL permissions, not just whether the YAML parses successfully.

## 3. Which Beans Does Spring Boot Create?

Default beans may vary by version and application configuration, but the core components typically include:

| Bean/Component | Role |
|---|---|
| `KafkaProperties` | Holds configuration bound from the `spring.kafka` namespace |
| `ProducerFactory<K, V>` | Creates Kafka producers with serializers and producer properties |
| `ConsumerFactory<K, V>` | Creates Kafka consumers with deserializers and consumer properties |
| `KafkaTemplate<K, V>` | API for sending records/messages from the application |
| `ConcurrentKafkaListenerContainerFactory<K, V>` | Configures listener containers for `@KafkaListener` |
| `KafkaAdmin` | Executes Kafka administrative operations declared via Spring |

### 3.1. `KafkaProperties`

`KafkaProperties` is the configuration class bound by Spring Boot from `spring.kafka`. Auto-configuration uses these values to build configurations for the producer, consumer, admin, and listener.

Applications generally do not need to create `KafkaProperties` themselves. It can be injected if some configuration needs to be read in code, but avoid pulling configuration from multiple inconsistent sources.

### 3.2. `ProducerFactory`

`ProducerFactory` is responsible for creating Kafka producers with the defined configuration. `KafkaTemplate` uses this factory to send records.

Using a factory keeps the application from having to call `new KafkaProducer` for every send. The factory manages how producers are created and options related to caching/closing depending on implementation and version.

### 3.3. `ConsumerFactory`

`ConsumerFactory` creates consumers for listener containers. Applications normally do not call `poll()` directly when using `@KafkaListener`; the container owns the consumer, polls records, and invokes the listener method.

### 3.4. `KafkaTemplate`

`KafkaTemplate<K, V>` is the message-sending abstraction. It supports sending key/value, `ProducerRecord`, messages with headers, callbacks, or asynchronous results depending on the API version.

Example of injecting into a service:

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

`KafkaTemplate.send()` returns an asynchronous result. In real applications, you need to observe the send outcome and handle errors appropriately; do not assume a successful method return means the broker has written the record.

### 3.5. Listener Container Factory

`ConcurrentKafkaListenerContainerFactory` is used to configure the listener containers created for `@KafkaListener`, such as the consumer factory, concurrency, error handler, ack mode, and transaction manager.

When using Boot auto-configuration, the application usually has a default factory named `kafkaListenerContainerFactory`. The annotation can specify another factory using the `containerFactory` attribute if the application has multiple listener groups requiring separate configurations.

## 4. Using `KafkaTemplate` to Publish Events

### 4.1. Simple Publisher

```java
@Service
public class OrderPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventJson) {
        kafkaTemplate.send("orders", orderId, eventJson)
            .whenComplete((result, error) -> {
                if (error != null) {
                    // Log/emit metrics and propagate the error per application policy.
                    log.error("Cannot publish order event {}", orderId, error);
                    return;
                }

                RecordMetadata metadata = result.getRecordMetadata();
                log.info("Published topic={} partition={} offset={}",
                    metadata.topic(), metadata.partition(), metadata.offset());
            });
    }
}
```

This snippet illustrates the `CompletableFuture`-returning API style in modern Spring Kafka versions. Some older versions return a different future type; check the signature in your project's dependency before copying code.

### 4.2. Sending `Message<?>` with Headers

Spring Kafka supports sending a Spring `Message<?>` to attach headers:

```java
Message<String> message = MessageBuilder
    .withPayload("{\"orderId\":\"ORD-101\"}")
    .setHeader(KafkaHeaders.TOPIC, "orders")
    .setHeader(KafkaHeaders.KEY, "ORD-101")
    .setHeader("event-type", "OrderCreated")
    .build();

kafkaTemplate.send(message);
```

Specific header names and APIs may vary by Spring Kafka version. Business headers such as `event-type` must be understood by the consumer according to the contract; Kafka does not interpret them automatically.

### 4.3. Choosing a Default Topic

You can configure a default topic for `KafkaTemplate` via the corresponding Boot property or pass the topic explicitly when calling `send()`. For services with multiple event types, passing the topic explicitly is usually easier to review and avoids accidental publishing due to an inappropriate default.

## 5. Using `@KafkaListener` to Receive Events

### 5.1. Simple Listener

```java
@Component
public class OrderListener {

    @KafkaListener(topics = "orders", groupId = "order-projection")
    public void onOrderEvent(String payload) {
        log.info("Received order event: {}", payload);
        processOrderEvent(payload);
    }
}
```

Spring Kafka detects the annotation and creates a listener container. The container creates a consumer from `ConsumerFactory`, subscribes to the topic, calls `poll()`, and passes records to the listener method.

In a Spring Boot application using Kafka auto-configuration, you normally do not need to create `KafkaConsumer` yourself or write a poll loop. If you create a manual consumer alongside a listener container, clearly define partition and group ownership to prevent two mechanisms from reading data unexpectedly.

In Spring Framework applications not using Boot, you need to enable annotation processing with `@EnableKafka` and configure a listener container factory manually. In a Spring Boot application using default Kafka auto-configuration, annotation-driven infrastructure is typically already configured; only add `@EnableKafka` when the application intentionally replaces or excludes the corresponding auto-configuration and clearly understands which beans must be created.

### 5.2. Receiving Key, Metadata, and Payload

You can also receive the key, partition, offset, or the entire record:

```java
@KafkaListener(topics = "orders", groupId = "order-audit")
public void onOrderEvent(
        @Payload String payload,
        @Header(KafkaHeaders.RECEIVED_KEY) String key,
        @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
        @Header(KafkaHeaders.OFFSET) long offset) {

    log.info("topic=orders key={} partition={} offset={}",
        key, partition, offset);
    audit(payload);
}
```

Specific header constant names and data types depend on the Spring Kafka version. If you need all metadata or record-level operations, you can accept `ConsumerRecord<K, V>` directly.

### 5.3. Choosing a Group ID

`groupId` on `@KafkaListener` can specify the group for the listener. If omitted, the listener can use the configured `spring.kafka.consumer.group-id`. Keep in mind:

- Instances of the same pipeline use the same group ID to share partitions.
- Applications that need to receive all events independently use different group IDs.
- Do not generate a random group ID per instance if the goal is to scale out the same pipeline.

### 5.4. Concurrency

You can configure concurrency so a listener container runs multiple consumer threads:

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-projection",
    concurrency = "3"
)
public void onOrderEvent(String payload) {
    processOrderEvent(payload);
}
```

Concurrency creates multiple consumer members in the same group according to container configuration. The partition count bounds useful parallelism; if a topic has two partitions and concurrency is five, some consumers may not receive any partitions.

Concurrency can be configured on the annotation or the listener container factory. Choose one place as the primary configuration source to avoid discrepancies between code and environment.

## 6. How Does Spring Boot Auto-Configuration Work?

### 6.1. Classpath and Condition Based

Spring Boot auto-configuration is a set of conditional configurations. When the Spring Kafka dependency is present, Boot can register the required beans if the application has not already provided suitable replacements.

Conceptual overview:

```text
Is spring-kafka on the classpath?
       |
       +-- No --> Do not configure Kafka integration
       |
       +-- Yes
            |
            v
KafkaProperties is bound
            |
            v
Has the application declared ProducerFactory/ConsumerFactory/KafkaTemplate?
            |
            +-- Not yet --> Boot creates appropriate default beans
            |
            +-- Already --> Auto-configuration backs off per bean conditions
            |
            v
Listener factory and remaining components are configured
```

This is a conceptual model; exact conditions and bean names may vary by Spring Boot version. When you need to know which beans are created, use the condition evaluation report or inspect the ApplicationContext rather than guessing from a tutorial for a different version.

### 6.2. Application-Declared Beans Can Cause Boot to Back Off

If the application declares a custom bean for a component, auto-configuration may stop creating the corresponding default bean. This mechanism is commonly called back-off.

For example, when a producer factory needs custom serializers or properties, the application can declare a custom `ProducerFactory`. However, if that bean replaces the default factory, Boot properties the application expects may no longer be applied automatically.

Therefore:

- Only override the beans that need customization.
- Keep common configuration in `spring.kafka` if it remains appropriate.
- When creating a factory manually, actively preserve required properties such as bootstrap servers, serializers, security, retries, and timeouts.
- Verify the actual beans after context initialization.

### 6.3. Avoiding Duplicate Bean Declarations

A common mistake is using Boot auto-configuration while also declaring another `KafkaTemplate` or listener factory without knowing which bean gets injected. This can lead to:

- `NoSuchBeanDefinitionException` if a required bean is not created.
- `NoUniqueBeanDefinitionException` if multiple beans of the same type exist and injection does not distinguish them.
- Listeners using the wrong factory or consumer group.
- Producers using a serializer different from the actual payload.

When there are multiple factories/templates, name beans clearly and specify them using `@Qualifier` or `containerFactory`.

## 7. Customizing `ConcurrentKafkaListenerContainerFactory`

### 7.1. When Is a Separate Factory Needed?

A separate factory is useful when listeners have different requirements, for example:

- One group of listeners handles `String`, while another handles JSON objects.
- Different concurrency by workload.
- Different ack modes or error handlers.
- One listener uses transactions while another does not.
- One group needs separate retry/DLT handling.

If all listeners share the same configuration, the default factory is usually sufficient and requires less code.

### 7.2. Example of Declaring a Custom Factory

```java
@Configuration
public class KafkaListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String>
            auditKafkaListenerContainerFactory(
                    ConsumerFactory<String, String> consumerFactory) {

        var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);
        factory.setConcurrency(2);
        return factory;
    }
}
```

Listener using this factory:

```java
@KafkaListener(
    topics = "audit-events",
    groupId = "audit-service",
    containerFactory = "auditKafkaListenerContainerFactory"
)
public void onAuditEvent(String payload) {
    processAudit(payload);
}
```

This example uses the `ConsumerFactory` provided by Boot and only creates a separate listener factory. If you want a different deserializer, create a dedicated `ConsumerFactory` with the corresponding configuration and inject it into this factory. Avoid changing a shared deserializer if other listeners still need the old type.

### 7.3. Ack Mode and Offset Commit

Listener containers have acknowledgment/commit modes. The specific configuration must match processing semantics:

- Record listeners typically process one record at a time, and the container decides commits based on the ack mode.
- Batch listeners receive a batch and must determine when the entire batch has succeeded.
- Manual acknowledgment lets the listener confirm after completing side effects, but must follow commit rules and processing order.
- When using Kafka transactions, configure an appropriate transaction manager/factory instead of committing offsets independently.

Do not pick manual ack just to feel "safe." If you ack before the side effect, there is still a risk of lost processing; if you ack after the side effect, duplicates can still occur on a crash before commit. Combine with idempotency if side effects lie outside Kafka.

## 8. Environment-Based Configuration

### 8.1. Profiles for Local and Production

Configuration can be separated using Spring profiles:

`application-local.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service-local
      auto-offset-reset: earliest
```

`application-prod.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka-1.internal:9092,kafka-2.internal:9092
    consumer:
      group-id: order-service
      auto-offset-reset: earliest
      enable-auto-commit: false
```

Activate the profile via `spring.profiles.active` or the appropriate environment variable. Avoid committing credentials or truststore passwords to source control.

### 8.2. Externalized Configuration

Spring Boot can load configuration from YAML, properties, environment variables, command-line arguments, and config servers. This allows using the same application artifact across environments while varying brokers, group IDs, security, and tuning per environment.

Example environment variables:

```text
SPRING_KAFKA_BOOTSTRAP_SERVERS=kafka:9092
SPRING_KAFKA_CONSUMER_GROUP_ID=order-service
```

Environment variable mapping rules follow Spring Boot relaxed binding. Verify bound configuration if property names contain hyphens or complex map structures.

### 8.3. Security

For clusters requiring SASL/TLS, configure client properties according to the cluster's security mechanism. You can use the `spring.kafka.properties` namespace or dedicated producer/consumer/admin properties depending on needs and Boot version.

Do not put usernames, passwords, private keys, or truststore secrets directly in committed YAML. Use a secret manager, environment injection, or the deployment platform's secret management mechanism.

## 9. Creating Topics with Spring Kafka

Spring Kafka provides `KafkaAdmin` and the `NewTopic` type to declare topics as beans:

```java
@Configuration
public class TopicConfiguration {

    @Bean
    NewTopic ordersTopic() {
        return TopicBuilder.name("orders")
            .partitions(6)
            .replicas(3)
            .build();
    }
}
```

When admin integration is configured with sufficient administrative permissions, Spring Kafka can request the broker to create topics at application startup. Keep in mind:

- The cluster must have enough suitable brokers for the replication factor.
- The application needs topic creation permissions if ACLs are enabled on the cluster.
- Existing topics do not automatically reduce partitions or change all settings just because a `NewTopic` bean differs.
- Startup topic creation must be managed carefully in production, especially when multiple services start simultaneously.
- Broker auto topic creation is a different mechanism from declaring `NewTopic` via Spring Kafka.

In production infrastructure, topics may be managed by platform/IaC workflows rather than having each application create them.

## 10. Spring Kafka and Error Handling

Spring Kafka adds error-handling mechanisms for listeners, such as error handlers, retries, backoff, and dead-letter recoverers. However, auto-configuration does not automatically know the business policy for each event.

When a listener throws an exception, determine:

- Is this a transient error like database/network unavailability, or unprocessable data?
- Should it be retried in place with backoff?
- Will retries block the partition and increase lag?
- After the retry limit, is the record sent to a DLT or does the container stop?
- Should offsets only be committed after a record succeeds or is recovered under a defined policy?
- Are side effects idempotent if the record is redelivered?

For example, a transient database error can be retried a bounded number of times. A malformed schema payload generally should not be retried indefinitely; it should go to a DLT with source metadata for investigation. Error handler and DLT configuration should be designed in a dedicated lesson rather than enabling a single generic retry policy for every listener.

## 11. Inspecting Auto-Configuration

When the application fails to create beans or listeners do not run as expected, check in order:

1. Is the `spring-kafka` dependency on the runtime classpath?
2. Are the Spring Boot version and Spring Kafka version compatible?
3. Did `spring.kafka.bootstrap-servers` bind properly?
4. Do producer/consumer serializers and deserializers match the payload?
5. Is any custom bean causing auto-configuration to back off?
6. Are multiple `KafkaTemplate`, `ProducerFactory`, or listener factory beans causing ambiguity?
7. Is `@KafkaListener` included in Spring component scanning?
8. Is the listener using the right topic, group ID, and container factory?
9. Is the broker reachable with the right listener and security protocol?
10. Does the consumer have assignments, polls, and appropriate ACL permissions?

You can enable debug logging for auto-configuration or use Spring Boot's condition evaluation report to see which configurations applied and which conditions were not met. Do not leave sensitive logging enabled long-term in production.

## 12. Minimal Spring Boot Application Example

A simple package structure:

```text
com.example.orders
  OrderApplication.java
  config/
    KafkaTopicConfiguration.java
  messaging/
    OrderPublisher.java
    OrderListener.java
```

Application:

```java
@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

Publisher:

```java
@Service
public class OrderPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, String>> publish(
            String orderId, String payload) {
        return kafkaTemplate.send("orders", orderId, payload);
    }
}
```

Listener:

```java
@Component
public class OrderListener {
    @KafkaListener(topics = "orders", groupId = "order-projection")
    public void consume(String payload) {
        process(payload);
    }
}
```

With Spring Kafka versions whose API returns `CompletableFuture`, the publisher can return the future so the caller decides how to observe the outcome. If your project version uses another result type, adjust the signature to match the actual API.

This minimal application uses Boot auto-configuration to provide the template and listener infrastructure. It does not yet include schemas, retry/DLT, transactions, or database idempotency; those components must be added according to business requirements.

## 13. Spring Boot Auto-Configuration vs. Manual Configuration

| Criterion | Using auto-configuration | Declaring beans manually |
|---|---|---|
| Starting a project | Less code, uses `spring.kafka` | More configuration |
| Common settings | YAML/environment | Java config or custom properties |
| Multiple distinct producers/consumers | Needs additional dedicated beans/factories when configs differ | Explicit control over each factory |
| Customizing listeners | Uses default factory and supplements when needed | Full control over container factory |
| Risk | Not understanding back-off/default beans | Duplicate beans, missing properties, or omitted security config |
| Best suited for | Typical applications with one main Kafka configuration | Multiple clusters, multiple formats, listeners with different semantics |

Start with auto-configuration. When genuinely distinct requirements arise, extend specific components while keeping the remaining configuration in one clear source.

## 14. Common Mistakes and Anti-Patterns

| Mistake/Anti-pattern | Cause | Resolution |
|---|---|---|
| Thinking Spring Boot creates a Kafka broker automatically | Auto-configuration only creates client-side beans | Run/provision a separate Kafka cluster and configure bootstrap servers |
| Adding the dependency without configuring the broker | The client does not know the bootstrap endpoint | Declare `spring.kafka.bootstrap-servers` |
| Producer and consumer use mismatched serializer/deserializer | Both sides interpret bytes differently | Align key/value formats and configure accordingly |
| Creating `KafkaConsumer` manually in a service using `@KafkaListener` | Two mechanisms own consumers and assignments | Use listener containers or intentionally manage manual consumers separately |
| Creating a custom `KafkaTemplate` without understanding default beans | Auto-configuration back-off or injection ambiguity | Use clear names/qualifiers and check the condition report |
| Multiple listeners sharing a factory despite needing different ack/error policies | Shared config cannot satisfy different semantics | Create dedicated factories for listener groups that differ |
| Using different `group.id` values per instance | Each instance becomes an independent group, reading duplicate data | Use a stable group ID for the same pipeline |
| Treating `KafkaTemplate.send()` returning as broker persistence | Sending is asynchronous | Observe the future/callback and handle failures |
| Enabling auto-commit with long-running side effects | Offsets may commit before business logic completes | Design ack/commit around semantics and idempotency |
| Creating topics in every application without ownership | Hard to manage partitions, replication, and configs | Manage topics via platform/IaC or a clear workflow |
| Committing secrets into `application.yml` | Exposes credentials | Use a secret manager or environment injection |
| Copying configs from another Boot version | Properties/APIs may change across versions | Cross-check documentation for your project's version |

## 15. Spring Kafka Deployment Checklist

Before running the application, verify:

- The `spring-kafka` dependency is compatible with the Spring Boot version.
- `bootstrap-servers` points to brokers reachable from the runtime environment.
- Producer serializers and consumer deserializers match the topic format.
- `group.id` accurately reflects the subscription logic and stays stable across restarts.
- `auto-offset-reset` is chosen according to data requirements.
- Auto/manual commit policy aligns with side effects.
- `KafkaTemplate` is injected from the intended bean.
- `@KafkaListener` is scanned and uses the right topic/group/container factory.
- Concurrency does not exceed useful partition parallelism.
- Custom beans do not inadvertently disable required Boot configurations.
- Multiple factories/templates have clear bean names and qualifiers.
- Security credentials are managed outside source control.
- Retry, DLT, transactions, and idempotency are designed per business needs.
- Logs/metrics cover publish failures, listener errors, lag, and rebalances.
- Topics are managed by an owner/process with clear responsibility.

## 16. Self-Check Questions

1. How do the roles of Apache Kafka Java client, Spring for Apache Kafka, and Spring Boot differ?
2. What does `KafkaTemplate` use `ProducerFactory` for?
3. How does `ConsumerFactory` differ from a listener container factory?
4. What conditions does Spring Boot auto-configuration rely on to create Kafka beans?
5. Why can declaring a custom bean cause Boot to back off?
6. Does `spring.kafka.bootstrap-servers` start the broker automatically?
7. Which component executes `@KafkaListener`?
8. When is a separate `ConcurrentKafkaListenerContainerFactory` needed?
9. Can listener concurrency exceed the number of useful partitions?
10. Why should you observe the asynchronous result of `KafkaTemplate.send()`?
11. How do the default `group.id` and `groupId` on the annotation relate?
12. How do Spring `NewTopic` and broker auto topic creation differ?
13. What should you check when a listener receives no records even though the application started?
14. When should you keep auto-configuration versus declaring factories manually?

## Conclusion

Spring for Apache Kafka provides abstractions such as `KafkaTemplate`, producer/consumer factories, and listener containers to integrate Kafka into Spring applications. Spring Boot auto-configuration binds `spring.kafka` and creates default beans when dependencies and conditions match, helping applications start quickly without building all infrastructure manually. When different configurations or semantics are needed, you can declare custom beans; understand the back-off mechanism and manage beans clearly. Grasping the boundaries between the Kafka client, Spring Kafka, and Boot makes application configuration controllable, observable, and suited to each deployment environment.
