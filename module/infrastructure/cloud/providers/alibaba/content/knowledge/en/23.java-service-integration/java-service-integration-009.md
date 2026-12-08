# Connecting Kafka or RabbitMQ from a Java Service

## 1. Context and Goals

In the **CLOUD_PROVIDERS_ALIBABA** module, applications are deployed on Alibaba Cloud alongside VPC networking, ECS/ACK, databases, IAM/RAM, and observability systems. The **Service Integration in Java** chapter covers connecting applications to real infrastructure services. This lesson focuses on **ApsaraMQ for Kafka** and **ApsaraMQ for RabbitMQ** from Java, especially with **Spring Boot**.

Suppose an `Order Service` saves an order to RDS or PolarDB and then publishes an `OrderCreated` event. A `Notification Service` receives the event and sends notifications; another task may update analytics reports. Message brokers enable asynchronous service processing, provided you choose the right broker, configure connections properly, and handle duplicates safely.

After this lesson, you will be able to:

- Choose between Kafka and RabbitMQ based on messaging patterns and business requirements.
- Prepare endpoints, VPC networking, permissions, topics/consumer groups or vhosts/exchanges/queues/bindings.
- Connect Spring Boot to ApsaraMQ using the Kafka client or Spring AMQP.
- Write producers and consumers, confirm publishing and processing, and distinguish Kafka offsets from RabbitMQ acknowledgments.
- Design retries, dead-letter handling, idempotency, timeouts, and recovery from network failures.
- Verify security, latency, backlog, storage, and cost before going to production.

Examples use **Spring Boot 3.x** with the corresponding starters. If a project uses Boot 2.x or another version, cross-check the APIs and configuration properties against the BOM in use; some asynchronous method return types differ across versions.

## 2. Choosing Kafka vs. RabbitMQ

Both services deliver messages, yet they have different storage and delivery models:

| Aspect | ApsaraMQ for Kafka | ApsaraMQ for RabbitMQ |
| --- | --- | --- |
| Model | Partitioned event log by `topic`; consumers read from an `offset`. | Messages are sent to an `exchange` and routed via a `binding` into a `queue`. |
| Distribution | Independent consumer groups can read the same topic concurrently; members within a group share partitions. | A queue distributes messages across consumers; for fan-out, bind multiple queues to an exchange. |
| Processing progress | Tracked per consumer group offset; records can be re-read within the retention window. | Tracked via `ack/nack` per delivery; once acked, the message is considered removed from the queue. |
| Ordering | Order is preserved **within a partition**, not globally across the entire topic. | Delivery order is affected by consumer count, prefetch, requeuing, and concurrency. |
| Best-fit scenarios | Event streaming, analytics, CDC, data replay, multiple consumer groups. | Asynchronous jobs/commands, work queues, flexible exchange routing, retry/DLX. |
| Reprocessing | Replay offsets while records remain within retention; side effects must be guarded. | Requires retry/DLQ or explicitly storing the message; acked messages are not replayed from the queue. |
| Java libraries | `org.apache.kafka:kafka-clients`, `spring-kafka`. | `com.rabbitmq:amqp-client`, `spring-boot-starter-amqp`/Spring AMQP. |

Do not pick one simply because you need to "send a message": an event needed by multiple independent consumer groups with replay capability usually fits Kafka; a job dispatched to workers with routing-key selection usually fits RabbitMQ. Both require idempotency and monitoring; the final choice also depends on instance limits, edition features, and cost.

```mermaid
flowchart TB
    A["Order Service<br/>Java/Spring Boot"] -->|"OrderCreated"| K["Kafka topic: orders.events"]
    K --> G1["Consumer group: notifications"]
    K --> G2["Consumer group: analytics"]
    A -->|"Email send job"| X["RabbitMQ exchange: jobs.exchange"]
    X -->|"routing key: email.send"| Q["Queue: email.jobs"]
    Q --> C1["Email Worker A"]
    Q --> C2["Email Worker B"]
```

These two flows represent two integration options; a single system is not required to deploy both. If used side by side, establish clear data contracts and deduplication rules.

## 3. Preparing Networking, Resources, and Credentials

Before running Java code:

1. Create the ApsaraMQ instance in the appropriate **region**, selecting an edition and VPC/vSwitch aligned with ECS/ACK. Prefer **internal VPC** endpoints; access from another network requires proper routing/peering/CEN/VPN, as private hostnames are not reachable by default.
2. Configure security groups, source IP ACLs/whitelists, and outbound rules for the required ports. Verify DNS resolution from the **Pod/host running the application**. Never open broad rules like `0.0.0.0/0` as a quick connectivity fix.
3. Provision resources before starting consumers: **Kafka:** topics, consumer groups, and SASL users/ACLs if enabled; **RabbitMQ:** vhosts, exchanges, queues, bindings, and connection username/password.
4. Store sensitive credentials in Secrets Manager or the platform secret store; inject them at runtime via controlled secret mounts or environment variables. Never commit usernames/passwords, JAAS configs, or URLs containing credentials to the repository.
5. Select **TLS-encrypted** endpoints when required by policy; verify the server certificate and hostname rather than disabling validation.

### 3.1. Kafka: Endpoints and Protocols Must Match in Pairs

According to ApsaraMQ for Kafka documentation, common endpoints include:

| Endpoint Type | Network | Typical Port | `security.protocol` | Characteristics |
| --- | --- | --- | --- | --- |
| Default | VPC | `9092` | `PLAINTEXT` | Unencrypted, no SASL authentication. |
| SASL | VPC | `9094` | `SASL_PLAINTEXT` | SASL authentication enabled, but payloads traverse an unencrypted connection. |
| SSL (Internet) | Internet | `9093` | `SASL_SSL` | SASL and TLS; must strictly control IPs, accounts, and certificates. |
| SSL (VPC) | VPC | `9095` | `SASL_SSL` | Internal TLS and SASL; availability depends on edition, ACLs, and instance configuration. |

**Copy the exact `bootstrap.servers` (`host:port`) from the instance page** instead of guessing the port from a table. Displayed endpoints also depend on VPC, edition, and ACL settings. Use the Console hostname so the app adapts if broker addresses change after maintenance.

The Kafka client uses `bootstrap.servers` to fetch **broker metadata** and then connects directly to the advertised brokers, not just the initial bootstrap host. Therefore, opening TCP to a single bootstrap endpoint can succeed and still fail if DNS or routing to the advertised brokers is blocked. Check all advertised endpoints, firewalls, and container networking.

For SASL, pick the mechanism matching the configured account: `PLAIN` or `SCRAM-SHA-256` on supported editions; some editions/serverless tiers differ in supported mechanisms, so check the exact SASL account in the Console. Enable ACLs with least-privilege permissions per topic and consumer group rather than sharing one default admin account across all applications.

### 3.2. RabbitMQ: AMQP Endpoints, Vhosts, and Dedicated Credentials

ApsaraMQ for RabbitMQ supports **AMQP 0-9-1** and is compatible with standard RabbitMQ Java clients. Two ports are common:

- `5672`: unencrypted AMQP connection.
- `5671`: AMQP over TLS, when transport encryption is supported and enabled on the instance. TLS availability depends on the edition.

Retrieve the **VPC endpoint** or public endpoint from the Console and specify the exact **vhost** you created. Unlike Kafka SASL, ApsaraMQ for RabbitMQ with standard RAM accounts requires generating a **static AMQP username/password** on the **Users and Permissions** page from the corresponding AccessKey. **Never pass a raw AccessKey ID and AccessKey Secret directly as the AMQP username/password**; authentication may be rejected. For cross-account RAM role scenarios, Alibaba Cloud provides a dedicated authentication library.

**Note on Serverless:** under current guidance, static username/password pairs generated from an AccessKey may have short lifetimes (e.g., 5 minutes for shared, 30 minutes for dedicated); choose an appropriate authentication mechanism and refresh before expiry. Do not assume once-generated static credentials are permanent across all editions. Non-Serverless instances may have different expiration rules.

RabbitMQ resources should be created and verified in order:

```text
Instance
└── Vhost: orders-vhost
    ├── Exchange: jobs.exchange (type=direct)
    ├── Queue: email.jobs (durable)
    ├── Binding: jobs.exchange --[email.send]--> email.jobs
    └── (recommended) DLX + dead-letter queue for failed messages
```

In particular, if Spring AMQP uses `spring.rabbitmq.cache.connection.mode=connection` per Alibaba Cloud's connection-distribution recommendation, **RabbitAdmin auto-declaration** will not automatically create exchanges/queues/bindings as in simple demos. Pre-create the topology via the Console/IaC or run an explicit verified declaration step; the examples in this lesson assume resources are pre-created.

## 4. Connecting to Kafka with Spring Kafka

### 4.1. Dependency

In a Spring Boot project with managed dependencies:

```xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

Spring Kafka pulls in the underlying Apache Kafka Java Client automatically. Do not add a separate `kafka-clients` version when the Spring Boot BOM already selects a compatible one; override only when explicitly verified.

### 4.2. Configuring `application.yml` for a `SASL_SSL` Endpoint

This Spring Boot example targets an **SSL endpoint** using the Console-provided port (9093 public or 9095 VPC, if supported):

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: ${KAFKA_SASL_MECHANISM:PLAIN}
      sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
      ssl.endpoint.identification.algorithm: https
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 120000
    consumer:
      group-id: orders-notification
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      ack-mode: manual_immediate
```

Environment variables:

- `KAFKA_BOOTSTRAP_SERVERS`: `hostname:port` string from the Console, potentially listing multiple brokers.
- `KAFKA_SASL_MECHANISM`: `PLAIN` or `SCRAM-SHA-256` matching the user and edition.
- `KAFKA_SASL_JAAS_CONFIG`: JAAS string for the authentication module, **provided via secret**, e.g. with placeholder credentials:

```properties
org.apache.kafka.common.security.plain.PlainLoginModule required username="demo-user" password="demo-password";
```

If using SCRAM-SHA-256, change the module to `org.apache.kafka.common.security.scram.ScramLoginModule` matching server support. **Never print `KAFKA_SASL_JAAS_CONFIG`** during startup or in configuration logs. If the service CA is not in the default JVM truststore, deploy a trusted truststore and pass `ssl.truststore.location` / `ssl.truststore.password` via secrets/secure config; never clear `ssl.endpoint.identification.algorithm` to skip hostname verification.

In a pure-VPC lab using an unauthenticated **default endpoint**, set `security.protocol: PLAINTEXT` and **omit all** `sasl.*` and TLS settings above. For unencrypted SASL endpoints, use `SASL_PLAINTEXT` with the matching SASL mechanism; TLS settings must always match the endpoint. These security profiles are **distinct alternatives**, never mixed in one configuration file.

Note that `auto-offset-reset: earliest` only applies when the consumer group has no committed offset yet (or its current offset is no longer valid in Kafka); it does not cause an active group to automatically re-read all historical data.

### 4.3. Producer: Sending Asynchronously and Tracking Outcomes

Assuming topic `orders.events` exists, Spring Kafka 3.x `KafkaTemplate.send(...)` returns a `CompletableFuture<SendResult<...>>`:

```java
import java.util.concurrent.CompletableFuture;

import org.apache.kafka.clients.producer.RecordMetadata;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

@Service
public class KafkaOrderPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(KafkaOrderPublisher.class);
    private final KafkaTemplate<String, String> kafka;

    public KafkaOrderPublisher(KafkaTemplate<String, String> kafka) {
        this.kafka = kafka;
    }

    public CompletableFuture<SendResult<String, String>> publish(
            String orderId, String jsonEvent) {
        return kafka.send("orders.events", orderId, jsonEvent)
                .whenComplete((result, failure) -> {
                    if (failure != null) {
                        log.warn("kafka publish failed; topic=orders.events orderId={}",
                                orderId);
                        return;
                    }
                    RecordMetadata meta = result.getRecordMetadata();
                    log.info("kafka sent topic={} partition={} offset={}",
                            meta.topic(), meta.partition(), meta.offset());
                });
    }
}
```

Here, `orderId` acts as the **message key** to route events for the same order to the same partition while partition count remains stable. Only log `orderId` if data policies allow it; logging metadata (`topic/partition/offset`) is generally safer than logging raw JSON payloads.

**Publishing is asynchronous.** Calling `send()` does not prove the broker accepted the message; observe the `future` and failure path. `acks=all` improves durability over `acks=0`, though it still depends on broker replica/ISR configuration. `enable.idempotence=true` prevents certain producer retries from creating duplicate records within one producer session; **it does not** stop an application from re-sending the same business event after a crash.

### 4.4. Consumer: Commit Offsets Only After Processing

With `enable-auto-commit=false` and `ack-mode=manual_immediate`, the listener commits the offset only after processing succeeds:

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class KafkaOrderConsumer {
    private final OrderEventHandler handler;

    public KafkaOrderConsumer(OrderEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "orders.events")
    public void receive(ConsumerRecord<String, String> record,
                        Acknowledgment acknowledgment) {
        // Handler must validate schema and process idempotently;
        // if writing to DB, a @Transactional method in a separate bean
        // must complete/commit before calling acknowledge.
        handler.handle(record.value());
        acknowledgment.acknowledge();
    }
}
```

`OrderEventHandler` is an application-implemented business service—for example, checking whether `eventId` was already processed in the database before creating a notification. If `handler.handle()` throws an exception, the offset is not acked; the Spring Kafka error handler decides whether to retry/seek or route to a DLT. Always **configure a bounded error handler and DLT** in real environments so a single poison message does not block a partition indefinitely.

If a DB transaction commits and the subsequent offset ack fails, the event can be redelivered. Therefore, DB writes need a **unique key/idempotency table**; Kafka offset commits are not atomically combined with RDS/PolarDB transactions by default.

## 5. Connecting to RabbitMQ with Spring AMQP

### 5.1. Dependency

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The starter provides `RabbitTemplate` for publishing and `@RabbitListener` for consuming. Spring Boot manages the connection factory, caching, and listener containers.

### 5.2. Configuring `application.yml` for AMQP/TLS

The template below applies when the instance **supports TLS** and exposes the corresponding endpoint/port:

```yaml
spring:
  rabbitmq:
    host: ${RABBIT_HOST}
    port: ${RABBIT_PORT:5671}
    username: ${RABBIT_USERNAME}
    password: ${RABBIT_PASSWORD}
    virtual-host: ${RABBIT_VHOST}
    connection-timeout: 10000
    requested-heartbeat: 30
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
    cache:
      connection:
        mode: connection
        size: 8
      channel:
        size: 2
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

Key settings:

- `RABBIT_HOST` holds only the endpoint hostname, **without** `amqp://`; port `5671` is for TLS, `5672` is non-TLS. Match the endpoint shown in the Console.
- `RABBIT_USERNAME` and `RABBIT_PASSWORD` are the **static AMQP credentials** generated in ApsaraMQ, **not** raw AccessKeys.
- `RABBIT_VHOST` is the created vhost; permissions and path must match to access queues.
- `publisher-confirm-type=correlated` receives broker acknowledgments; `publisher-returns=true` with `mandatory=true` detects messages that cannot be routed to any queue.
- `acknowledge-mode=manual` requires the listener to explicitly call `basicAck`/`basicNack`.
- `prefetch=20` caps unacked deliveries per consumer, tuned to processing time; some ApsaraMQ configurations enforce server-side prefetch caps.
- `cache.connection.mode=connection` distributes connections across ApsaraMQ nodes; in this mode, topology **must be pre-created** and `dynamic: false` disables RabbitAdmin auto-declaration. The connection/cache/concurrency numbers above are for testing; benchmark before sizing production.

If TLS requires a custom CA, configure a truststore with Spring AMQP/Java trust managers; never disable CA or hostname verification on handshake failures. If your edition does not support TLS, use port `5672` strictly inside a tightly scoped VPC after proper risk assessment.

### 5.3. Producer: Publishing to an Exchange with a Routing Key

Assuming `jobs.exchange` (direct) and binding `email.send → email.jobs` already exist, here is how to publish JSON with a message ID and request broker confirmation:

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RabbitEmailPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RabbitEmailPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CorrelationData enqueue(String eventId, String jsonEvent) {
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                "jobs.exchange", "email.send", jsonEvent,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    return message;
                },
                correlation
        );
        return correlation;
    }
}
```

Callers can inspect `correlation.getFuture()` (with Spring AMQP) for broker publisher confirms (**ack/nack**), and register a `ReturnsCallback` to catch **unroutable** messages. **Broker confirmation does not mean the consumer has processed the message.** Persistent delivery also requires durable queues and matching broker persistence; do not treat the `PERSISTENT` flag as a guarantee against data loss under every failure.

### 5.4. Consumer: Ack After Processing and Dead-Letter on Error

The listener below uses manual acks; `EmailJobHandler` is an application business service that must be idempotent. Before calling `basicNack(..., false)`, ensure the queue has a **dead-letter exchange (DLX)** and binding configured so messages are not dropped:

```java
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import com.rabbitmq.client.Channel;

@Component
public class RabbitEmailConsumer {
    private final EmailJobHandler handler;

    public RabbitEmailConsumer(EmailJobHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "email.jobs")
    public void receive(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            handler.handle(message.getBody());
        } catch (RuntimeException processingFailure) {
            // Routes to DLX if the queue is configured with a DLX.
            // Production code must distinguish transient vs. permanent failures.
            channel.basicNack(tag, false, false);
            return;
        }
        // Only ack after side effects have completed.
        channel.basicAck(tag, false);
    }
}
```

In production, never treat "all errors as permanent." Combine **bounded retries**, exponential backoff, and DLX/DLQ: transient errors like HTTP 503 can be retried, whereas invalid schemas/payloads should move to inspection. Immediate requeuing via `basicNack(tag, false, true)` can cause a tight spin loop; passing `false` without a configured DLX can discard the message. In ApsaraMQ, retry mechanisms and max-attempt limits also depend on service/edition features; consult your instance documentation.

## 6. Ack, Offsets, Retries, and Dead-Lettering: How Do They Differ?

```mermaid
flowchart LR
    P["Producer"] --> B["Broker"]
    B --> C["Consumer"]
    C --> D{"Processing succeeded?"}
    D -->|Yes| A["Kafka: commit offset<br/>RabbitMQ: basicAck"]
    D -->|No| R["Bounded retry<br/>Backoff / transient errors"]
    R -->|Persistent error| DL["Kafka: DLT topic<br/>RabbitMQ: DLX/DLQ"]
    R -->|Retry| C
```

| Scenario | Kafka | RabbitMQ |
| --- | --- | --- |
| Producer send failure | Client future/callback reports error; manage producer retries and idempotency. | Publisher confirm nack or connection error; returns report unroutable messages when `mandatory` is set. |
| Consumer success | Commit/ack group offset after processing. | `basicAck(deliveryTag, false)`. |
| Consumer transient failure | `DefaultErrorHandler` with `BackOff`; enforce retry cap. | Nack/requeue or Spring retry with appropriate backoff. |
| Consumer non-recoverable failure | `DeadLetterPublishingRecoverer` to DLT; ensure DLT exists and has publish permissions. | `basicNack(..., false)` / reject with configured DLX. |
| Duplicates | Possible on replay, retry, or crash before offset commit. | Possible on connection drop before ack, redelivery, or retry. |
| Ordering | Within each partition when sequential; DLT/retries can affect ordering. | Multiple consumers/prefetch/requeuing can alter observed order. |

**Do not assume end-to-end exactly-once.** Kafka transactions/EOS support specific Kafka-to-Kafka pipelines under strict conditions, but do not automatically cover MySQL/PostgreSQL or external APIs; RabbitMQ acknowledgments likewise do not form a distributed transaction with your database.

### 6.1. Deduplication Using `eventId`

An event JSON payload should include at least:

```json
{
  "eventId": "2db34009-196a-44f2-80d3-705a77990ef8",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "order-1042",
  "occurredAt": "2026-11-29T07:00:00Z",
  "data": {
    "orderId": "order-1042"
  }
}
```

On the consumer, store `eventId` under a unique key in a `processed_events` table, applying the business update and marking the event processed **within the same database transaction**. If the insert hits a unique constraint violation because the event was already processed, treat it as a safe duplicate and ack accordingly. Never do a separate `SELECT`-then-`INSERT`, as concurrent consumers can both pass the check.

### 6.2. Emitting Events Alongside DB Writes: Transactional Outbox

Suppose an HTTP request must save an order to RDS and publish a message. If the DB commits and the process crashes before publishing, the event is lost. If you publish first and the DB rolls back, consumers see an event for a nonexistent order.

The **transactional outbox** pattern closes this gap:

1. In a **single DB transaction**, write `orders` and insert an `outbox_events` row with `eventId`, a versioned payload, and status `NEW`.
2. A relay/worker reads unpublished outbox rows, publishes to Kafka/RabbitMQ, waits for broker confirmation, and marks them sent.
3. If the relay crashes after broker acceptance but before updating the outbox, the message may be sent again. Consumers must be idempotent by `eventId`.
4. Add retries, backoff, backlog alerting, and retention-based cleanup of processed outbox rows.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as RDS/PolarDB
    participant Relay as Outbox relay
    participant MQ as ApsaraMQ
    participant Worker as Consumer
    API->>DB: Transaction: save order + outbox event
    DB-->>API: Commit succeeded
    Relay->>DB: Read unsent events
    Relay->>MQ: Publish eventId
    MQ-->>Relay: Broker confirm
    Relay->>DB: Mark as sent
    MQ->>Worker: Deliver event (possible duplicate)
    Worker->>Worker: Dedupe + side effect
    Worker-->>MQ: Offset commit / ack
```

Never place passwords, card numbers, tokens, or unnecessary personal data in events; brokers retain messages, replay them, send them to DLQs, and operators may inspect payloads.

## 7. Resilient Connections, Resource Tuning, and Security

### 7.1. Client Lifecycles and Timeouts

- **Kafka:** reuse `KafkaProducer`/`KafkaTemplate` for the application's lifetime; never instantiate a new producer per HTTP request. Match consumer counts in a group to partition counts; adding more consumers than partitions does not increase parallelism within the same group.
- **RabbitMQ:** TCP connections are relatively expensive, so reuse them; channels are lighter but **not safe to share freely across threads**. Spring AMQP containers/caches manage them; separate producer and consumer connections under heavy load so publisher flow control does not stall consumer acks.
- **Timeouts:** Kafka exposes `request.timeout.ms`, `delivery.timeout.ms`, and metadata timeouts; RabbitMQ exposes connection/handshake timeouts and heartbeats. Never let HTTP requests block indefinitely on a congested broker.
- **Backpressure:** bound concurrency/prefetch, publish rates, and worker throughput. Monitor consumer lag (Kafka) or ready/unacked messages (RabbitMQ); scale workers only if the database and downstream services have headroom.
- **Failover:** DNS/endpoints may change; clients need proper reconnect policies. Publish retries can generate duplicates, so keys/`eventId` must remain independent of retry attempts.

### 7.2. Security Rules

- Use VPC endpoints and least-privilege firewalls/whitelists. Use `SASL_SSL` for Kafka TLS and AMQPS/port `5671` for RabbitMQ TLS where supported.
- Load SASL credentials and static AMQP credentials from a secrets manager; when using RAM roles, follow the provider's supported SDK mechanism. Never assign a raw AccessKey to AMQP username/password variables.
- Scope publish/consume permissions per topic, group, vhost, and queue; keep dev/test/prod accounts and resources isolated.
- Never log `sasl.jaas.config`, passwords, raw payloads, headers containing tokens, or secret paths. Log safe correlation fields such as `correlationId`, `eventId` (if permitted), topic/partition/offset or exchange/queue, and normalized error types.
- Verify CA certificates and hostnames. Never disable TLS verification to bypass connection errors; check certificates, truststores, and clock sync.
- Enforce message size limits, schema/version validation, and strict payload parsing on consumers; unsafe deserialization expands attack surface.

## 8. Monitoring and Troubleshooting

| Symptom | What to Check for Kafka | What to Check for RabbitMQ |
| --- | --- | --- |
| Connection timeouts | `bootstrap.servers`, DNS, VPC, whitelist, advertised broker endpoints, port/protocol. | Endpoint, port `5671/5672`, vhost, whitelist, TLS, and heartbeat. |
| Authentication errors | `SaslAuthenticationException`, mechanism, SASL user/password, JAAS, ACLs. | Static AMQP credentials, Serverless expiry window, vhost, and account permissions. |
| Sent but not received | Topic/group/partition assignment, offsets, producer callback, lag, retention. | Exchange, routing key, binding, queue, publisher confirms, and returns. |
| Duplicate consumer processing | Offset commits, ack after DB commit, replay, retry handler; `eventId` dedupe. | Redelivery from nack/dropped ack, retry/DLX; `eventId` dedupe. |
| Growing backlog | Consumer lag, throughput, partition skew, processing latency. | Queue ready/unacked counts, prefetch, too few workers, or slow downstream. |
| Slow publishes/timeouts | `acks`, broker throttle/quota, batching, network, replication, message size. | Channel/connection reuse, broker flow control, confirms, quota/TPS. |
| SSL handshake failure | CA/truststore, hostname, `SASL_SSL`, and matching SSL endpoint. | TLS feature/edition support, port `5671`, truststore, certificate, and hostname. |

### Minimal Logging and Metrics

Collect at minimum:

- **Producer:** messages sent, errors, broker confirm latency, retry counts; log metadata without secrets or payloads.
- **Kafka consumer:** lag per consumer group/topic/partition, records processed/sec, deserialization errors, retries, DLT count, and processing duration.
- **RabbitMQ:** ready/unacked/total queue depth, connections/channels, consumer counts, nacks/redeliveries, DLQ depth, publisher returns/confirms.
- **Business:** duplicate `eventId` rate, event age from `occurredAt` to completion, end-to-end latency, and pending outbox backlog.

Distinguish **broker acceptance** from **business completion**. Publish-confirm logs cannot replace consumer-side tracing and outcome metrics. Never put high-cardinality fields like `eventId`, offsets, or order IDs into Prometheus metric labels; keep them in access-controlled logs and traces.

## 9. Practice Labs for Both Options

### Lab A — Kafka: Publish and Consume

1. Create an ApsaraMQ for Kafka instance, topic `orders.events`, consumer group `orders-notification`, and a scoped SASL user. Use the VPC SSL endpoint if supported by your edition; if using a VPC default endpoint in lab, adjust `security.protocol` accordingly.
2. From ECS/ACK, verify DNS and port reachability. Run Spring Boot with `spring-kafka`, injecting environment variables from secrets.
3. Publish two `OrderCreated` JSON events with different `eventId`s and the same `aggregateId`. Observe the topic/partition/offset in the producer callback.
4. Verify the consumer receives, processes, and acks the offset. Re-send the same `eventId`; confirm idempotent handling produces no duplicate side effect.
5. Simulate a handler failure before ack. Observe retries under the configured error handler and DLT routing after max attempts.
6. Compare lag and latency before and after scaling consumer count; explain the partition limit.

### Lab B — RabbitMQ: Route, Ack, and DLX

1. Create an ApsaraMQ for RabbitMQ instance, vhost `orders-vhost`, direct exchange `jobs.exchange`, durable queue `email.jobs`, binding key `email.send`, and a DLX/DLQ.
2. Generate AMQP username/password under **Users and Permissions**, check expiration rules for your edition, and use the supported TLS endpoint/port.
3. Start Spring Boot with `spring-boot-starter-amqp`; pre-create topology because the example sets `cache.connection.mode=connection` and `dynamic=false`.
4. Send a message with routing key `email.send`, confirm publisher ack and listener execution; send with an unbound routing key to observe `ReturnsCallback` when `mandatory` is enabled.
5. Simulate a failing message, observe `basicNack(..., false)` routing it to DLX/DLQ, inspect the cause, and test controlled reprocessing.
6. Re-send the same `eventId` and verify the side effect executes only once.

### Lab C — Recovery Testing

In a **test environment**, briefly block TCP or point to an invalid endpoint and then restore it. Distinguish network errors from authentication errors; measure reconnect time, unprocessed message counts, and duplicates after stabilization. Never disrupt a production instance or put real credentials in logs or screenshots.

### Acceptance Criteria

- [ ] Java service connects to the right endpoint/port and VPC; TLS/authentication matches the endpoint type.
- [ ] Kafka: topic/group/ACL prepared, producer checks async confirmations, consumer commits after processing.
- [ ] RabbitMQ: vhost/exchange/queue/binding ready, producer confirms/returns observed, consumer ack/nack handled cleanly.
- [ ] Messages carry `eventId` and `schemaVersion`; consumers enforce idempotent side effects.
- [ ] Bounded retries, DLT or DLQ, and dead-letter monitoring are configured.
- [ ] No credentials, JAAS configs, or sensitive payloads logged; lag/backlog, failure, and latency metrics active.
- [ ] Accounted for replay/redelivery, failover, instance limits, and message/retention/egress costs.

## 10. Self-Check Questions

1. An event needs three independent consumer groups and 7-day replay: is Kafka or RabbitMQ a better fit, and why?
2. Why can Kafka `bootstrap.servers` connect while publishing still times out?
3. What is the difference between a Kafka offset commit and RabbitMQ `basicAck`?
4. In RabbitMQ, the broker confirms a publish succeeded, yet no queue received the message: which setting and callback reveal this?
5. Why can retrying a whole create-order command after a timeout still create a duplicate even with Kafka idempotent producer enabled?
6. When a worker crashes after a DB commit and before acking, what guarantees safe reprocessing?
7. Pick the right port and `security.protocol` for a Kafka VPC SSL endpoint; what is the risk of `SASL_PLAINTEXT`?
8. Why should you not pass a raw AccessKey directly as the AMQP username/password for ApsaraMQ for RabbitMQ?
9. When setting `cache.connection.mode=connection` in RabbitMQ Spring AMQP, what limitation affects automatic exchange/queue declaration?

## 11. References

Always verify parameters against your **edition, endpoint type, and SDK version**:

1. [Alibaba Cloud — ApsaraMQ for Kafka: View endpoints](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-endpoints) — VPC/Internet endpoints.
2. [Alibaba Cloud — ApsaraMQ for Kafka: Endpoints and protocols](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-among-endpoints) — ports, `PLAINTEXT`, `SASL_PLAINTEXT`, `SASL_SSL`, and mechanisms.
3. [Alibaba Cloud — ApsaraMQ for Kafka: Java SDK demo](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/use-the-sdk-for-java-to-connect-to-the-default-endpoint-to-send-and-receive-messages) — Java producer and consumer setup.
4. [Alibaba Cloud — ApsaraMQ for Kafka: Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters) — durability and throughput settings.
5. [Alibaba Cloud — ApsaraMQ for RabbitMQ: SDKs and sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/supported-sdks) — AMQP 0-9-1 and SDKs.
6. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Connecting with RAM users](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/open-source-rabbitmq-sdks-for-the-alibaba-cloud-account-or-ram-user-scenario) — endpoints, static credentials, and Serverless notes.
7. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Spring integration](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/best-practice-for-using-a-spring-boot-client) — Spring AMQP, connection caching, and manual ack.
8. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange) — DLX/DLQ and `basicNack`.
9. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Connections and channels](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/connection-and-channel) — lifecycle, concurrency, and flow control.
10. [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/) — `KafkaTemplate`, listeners, ack modes, error handlers, and DLT.
11. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, publisher confirms, and listener containers.
