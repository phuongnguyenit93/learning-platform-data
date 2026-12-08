# Integrating RocketMQ Producers and Consumers in Java Applications on Alibaba Cloud

## 1. Context and Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: accounts/RAM, VPC, ECS, ACK, OSS, RDS/PolarDB, serverless, and event integration. A Java/Spring Boot e-commerce system typically includes **order-service**, **inventory-service**, **payment-service**, **notification-service**, and **analytics-service**. If order-service makes synchronous HTTP calls to every other service, slow email sending or an analytics outage can cause an order request to time out even after the order has already been saved in RDS.

**ApsaraMQ for RocketMQ** provides a managed message broker infrastructure on Alibaba Cloud. Producers publish events to a **topic**, and consumers belonging to **consumer groups** receive and process them asynchronously. This lesson focuses on **integrating producers and consumers in Java applications**, covering protocol selection, delivery, ACK/retry handling, database consistency, security, observability, and cost.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain the roles of **producer, topic, message, consumer, consumer group, and broker**.
2. Choose between the **RocketMQ 5.x gRPC SDK** and existing Remoting/4.x/ONS SDKs.
3. Prepare an instance, a topic with the right **message type**, consumer groups, endpoints, and authentication credentials.
4. Build a **Java Producer** sending **normal messages**, reading `SendReceipt`/Message ID, and managing lifecycle.
5. Implement a **PushConsumer** with a `MessageListener` returning **ConsumeResult.SUCCESS/FAILURE**.
6. Implement a **SimpleConsumer** using receive/invisibility/ack and explicit concurrency control.
7. Safely decode a UTF-8 JSON body from a **MessageView ByteBuffer**.
8. Distinguish **message ID, business event ID, message key, tag, and message group**.
9. Design **idempotent** consumers that ACK only after the business transaction commits.
10. Apply a **transactional outbox** for RDS + publish; understand the boundaries of RocketMQ transactional messages.
11. Properly use **Normal/FIFO/Delay/Transaction** topics and their constraints.
12. Diagnose **delivery retries, DLQ, backlog, timeouts, duplicates, auth/network issues, and routing**.
13. Wrap Java clients in the **Spring Boot lifecycle** and deploy on ECS/ACK/SAE.
14. Protect data and credentials using **VPC, secret management, TLS**, and least-privilege permissions.
15. Measure throughput, latency, consumer lag, retries, DLQ, and estimate costs.
16. Run controlled fault-injection labs, canary/rollback, and recovery drills.

**Timeframe:** Documentation and SDK tables are verified up to **2026-11-29**. Code examples target an **ApsaraMQ for RocketMQ 5.x instance + Apache RocketMQ 5.x gRPC Java SDK**. If you use a 4.x instance, the ONS SDK, or a Spring Cloud Stream binder, choose the appropriate compatible path; you cannot simply swap the hostname to run 5.x gRPC code. Inputs, messages, and configurations in this lesson are **sandbox/placeholder** examples, not evidence of execution on a live system. Technical QA and empirical compilation belong to the post-STEP 4 phase.

## 2. Why Do Java Microservices Need a Message Broker?

### 2.1. Too Many Synchronous Calls Increase Coupling

Synchronous example:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as order-service
    participant R as RDS
    participant P as payment-service
    participant N as notification-service
    participant A as analytics-service
    U->>O: POST /orders
    O->>R: Insert order
    O->>P: Authorize payment
    P-->>O: Payment accepted
    O->>N: Send email
    N--xO: Timeout
    O->>A: Track conversion
    A--xO: 503
    O-->>U: Timeout despite saved order
~~~

Downstream failures outside the critical response path can degrade checkout UX, trigger timeouts, and cause duplicate order retries.

### 2.2. Event-Driven Design

~~~mermaid
flowchart LR
    U["Client"] --> O["order-service"]
    O --> DB["RDS orders + transactional outbox"]
    DB --> RELAY["Outbox relay"]
    RELAY --> MQ["ApsaraMQ RocketMQ: orders-created topic"]
    MQ --> IC["inventory consumer group"]
    MQ --> NC["notification consumer group"]
    MQ --> AC["analytics consumer group"]
    IC --> IDB["Inventory RDS"]
    NC --> EMAIL["Email provider"]
    AC --> WARE["Analytics sink"]
~~~

- The Order API waits only for steps **truly required** for a correct response.
- Separate consumers can scale and retry independently according to downstream capacity.
- Slow email delivery does not block analytics.
- **Eventual consistency** requires an explicit contract: "order created" does not mean "payment captured."
- A broker does not replace **idempotency, state machines, or business reconciliation**.

### 2.3. When Not to Use RocketMQ

Do not introduce a message broker when:
- A small application can complete the operation cleanly in a simple local transaction.
- The caller strictly needs an immediate result from downstream with no valid pending state.
- There is no owner for poison messages, DLQ inspection, or replay procedures.
- The team lacks logging/metrics, schema versioning, or monitoring.
- The cost and operational overhead of a managed broker outweigh its benefits.

A system can combine **synchronous HTTP/gRPC** for mandatory lookups/validations with **asynchronous RocketMQ** for follow-on side effects.

## 3. Core Concepts to Understand Before Writing Java

| Concept | Definition | Example |
| --- | --- | --- |
| **Instance** | Managed RocketMQ cluster and resource scope | Regional `rmq-prod` instance |
| **Topic** | Logical message stream/category on the broker | `orders-created` |
| **Message** | Payload bytes and metadata attributes | JSON `OrderCreated` v1 |
| **Message type** | Normal/FIFO/Delay/Transaction | Normal for independent events |
| **Producer** | Client that creates and sends messages | `order-service` outbox-relay |
| **Consumer** | Client that receives and processes messages | `inventory-service` |
| **Consumer group** | Logical group sharing a processing purpose | `inventory-reservation-group` |
| **Message ID** | Broker/SDK-assigned message identifier | Used to look up message traces |
| **Message key(s)** | Business lookup index on a message | `orderId`/`eventId` |
| **Tag** | Filtering/subscription attribute | `OrderCreated` |
| **Message group** | Ordering key for FIFO messages | `orderId` |
| **ACK/commit** | Consumer confirmation of successful processing | Push `SUCCESS` or Simple `ack` |
| **Retry** | Broker redelivery after failure/timeout | Transient Inventory DB outage |
| **DLQ** | Dead-letter state/topic for unprocessable messages | Poison payload requiring review |
| **Outbox** | DB table recording publish intent in the same transaction | `order` + `outbox` rows |
| **Inbox/dedupe** | Table/constraint tracking processed business events | Unique `eventId+consumerName` |

### 3.1. Broker Message ID Differs from Business Event ID

A **Message ID** is useful for tracing a broker delivery, but producer retries can create a **new message with a different Message ID** for the same business intent. Therefore, deduplication must rely on an application-managed **`eventId`/business key**, not solely on the broker Message ID.

### 3.2. Consumer Group Is Not a Topic

Two consumer groups subscribing to **orders-created** execute independent workloads:
- The inventory group updates stock.
- The notification group sends emails.
- The analytics group records metrics.

Within the **same group**, instances cooperate to split the workload rather than every instance processing every message by default. Depending on the SDK and consumption mode, understand clustering, rebalancing, and retry semantics.

### 3.3. Normal Messages Do Not Guarantee Global Ordering

If `order-service` emits `OrderCreated` followed by `PaymentCaptured`, a **normal topic** does not guarantee all consumers see them in that order under every condition. When strict FIFO is genuinely required **within an `orderId`**, use a FIFO topic/message group and process sequentially; never try to enforce global ordering across all customers.

## 4. Delivery Semantics: "Sent Successfully" vs. "Processed Successfully"

A message can transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Initialized
    Initialized --> Ready: Producer publish accepted
    Ready --> Inflight: Consumer fetch
    Inflight --> Acked: Business effect committed + ACK
    Inflight --> WaitingRetry: Failure or timeout
    WaitingRetry --> Ready: Retry scheduled
    WaitingRetry --> DeadLetter: Retry limit reached and DLQ enabled
    DeadLetter --> Ready: Operator redrive after repair
    Acked --> Retained: Retention period
    Retained --> [*]: Expired/deleted
~~~

This is an illustrative overview; internal state machines differ between **PushConsumer and SimpleConsumer**. **Acked does not mean the message is deleted immediately**: the broker enforces retention and cleanup policies, and replay depends on your instance version, edition, and retention period.

### 4.1. `SendReceipt` Does Not Prove Downstream Processing

When `producer.send` returns a **`SendReceipt`**:
- The broker accepted the request under the producer delivery contract.
- The consumer **may not have received the message yet**.
- Consumer RDS **may not have committed yet**.
- Downstream email/PSP calls **may not have executed yet**.

Applications must track **business state** and **consumer outcomes** independently of the Message ID.

### 4.2. At-Least-Once Delivery Can Create Duplicates

Example:
1. Consumer receives `OrderCreated`.
2. DB transaction commits reservation.
3. Process crashes before ACK.
4. Broker sees no ACK and redelivers the message.
5. A new consumer receives the same event again.

Without a unique constraint, the reservation can be recorded twice. **At-least-once delivery + an idempotent business consumer** is the practical engineering baseline—do not claim "the broker guarantees exactly-once business effects in RDS."

### 4.3. Defining the Scope of Exactly-Once

Even with transactional messages or broker transactions:
- Guarantees apply strictly within the broker and local transaction integration per SDK/mode.
- They do **not** turn an HTTP PSP charge, email send, OSS upload, and RDS transaction into **a single cross-system ACID transaction**.
- External side effects still require outbox/inbox tables, API idempotency keys, sagas, and reconciliation.

## 5. Choosing SDK and Protocol Before Creating a Maven Project

Per the **ApsaraMQ for RocketMQ Java SDK Version guide (updated 2026-08-27)**:

| Java SDK Type | Maven Artifact | Protocol | Instance Compatibility | When to Use |
| --- | --- | --- | --- | --- |
| **RocketMQ 5.x gRPC SDK** | **`org.apache.rocketmq:rocketmq-client-java`** | **gRPC v2** | RocketMQ **5.x** | **Recommended for new projects** |
| **RocketMQ 5.x Remoting SDK** | **`org.apache.rocketmq:rocketmq-client`** and **`rocketmq-acl`** | Remoting | 5.x and 4.x per product matrix | Existing Remoting apps or missing gRPC features |
| **Legacy RocketMQ 4.x/3.x SDK** | Legacy `rocketmq-client` | Remoting | Per version/instance compatibility | Maintaining legacy systems; not for new projects |
| **Legacy ONS TCP SDK** | `ons-client` | Generation-specific protocol | Per edition and instance | Verified migration/compatibility only |

Spring Boot starters also differ:
- **`rocketmq-v5-client-spring-boot-starter`** targets gRPC v2.
- **`rocketmq-spring-boot-starter`** targets Remoting.
- **`spring-cloud-starter-stream-rocketmq`** is the **Spring Cloud Alibaba / Spring Cloud Stream binder**; it is not interchangeable with the gRPC SDK.

### 5.1. Versions Verified by Alibaba Cloud in 2026

| Component | Published Example Version | Notes |
| --- | --- | --- |
| `rocketmq-client-java` | **5.2.2** | Guide-recommended Java gRPC v2 SDK |
| `rocketmq-v5-client-spring-boot-starter` | **2.3.6** | Guide-recommended; minimum 2.2.2 |
| `rocketmq-client` and `rocketmq-acl` | **5.3.1** | Remoting path, distinct from gRPC |
| `rocketmq-spring-boot-starter` | **2.3.6** | Remoting starter |

**Do not confuse Remoting's 5.3.1 with the gRPC client version.** For new projects, start with gRPC 5.2.2 per the guide and check security advisories and the latest verified release before shipping. Managed features and quotas still depend on region, instance, and SDK support.

### 5.2. Why You Must Not Mix Artifacts

If your code uses **`org.apache.rocketmq.client.apis.ClientServiceProvider`**, that is the gRPC SDK API and requires a gRPC endpoint. **`DefaultMQProducer`**, **`DefaultMQPushConsumer`**, and **`NameServerAddr`** belong to the Remoting stack. Pulling both into the same project without isolated adapters causes:
- Dependency confusion.
- Endpoint/protocol mismatches.
- Wrong authentication models.
- Connection failures even when DNS works.
- Misunderstood ACK/retry semantics.

### 5.3. JDK and BOM

The gRPC SDK guide requires **JDK 8+**; modern Spring Boot services typically run on JDK 17 or 21 depending on the release train. Pin versions via Maven dependency management and check for gRPC/Netty/SLF4J conflicts with other SDKs. Examples here use **Java 17**; we do not claim the full Spring Boot/driver suite was compiled and tested in this authoring step.

## 6. Creating ApsaraMQ Resources for a Sandbox Environment

Before writing producer and consumer code:

1. Select a **region** matching your ECS/ACK/SAE workloads.
2. Create or select an **ApsaraMQ for RocketMQ 5.x instance** sized for your edition/capacity needs.
3. Configure **VPC/vSwitch/security groups** on a private network for your services.
4. In the RocketMQ Console, create a **topic** with **`MessageType=Normal`**.
5. Create a **consumer group** for the inventory service.
6. Create another group for the notification service if independent consumption is needed.
7. From Instance Details, copy the **endpoint matching your protocol and network**; never guess.
8. Enable public access only when required and approved through risk review.
9. Provision credentials if using a public endpoint.
10. Verify the Java runtime can resolve and connect to the endpoint.
11. Configure monitoring/tracing, retries, max retry count, and DLQ per edition.
12. Tag owner, environment, and cost budget; clean up after practice.

### 6.1. Topic Type Must Match Message Type

RocketMQ 5.x enforces matching topic types:
- **Normal**: regular messages.
- **FIFO**: ordered messages within a message group.
- **Delay**: scheduled/delayed messages.
- **Transaction**: transactional messages.
- **Lite**: newer topic type for compatible workloads (not the default).

Sending a FIFO message to a Normal topic or a Delay message to the wrong topic type can fail or cause unexpected operational behavior. **Never cram every message type into one topic simply because they share a domain.**

### 6.2. Environment-Scoped Resource Naming

| Resource | Sandbox Example | Rule |
| --- | --- | --- |
| Instance | `commerce-rmq-dev` | Never share a production broker for testing |
| Topic | `orders-created-test` | `MessageType` Normal |
| Consumer group | `inventory-consumer-test` | Dedicated to inventory |
| Consumer group | `notification-consumer-test` | Dedicated to notifications |
| Tag | `OrderCreated` | Exact filter match |
| Business `eventId` | Stable UUID/ULID | Must not change on producer retries |
| Message Key | `eventId` or `orderId` | For lookup/tracing, never an auth token |
| Endpoint | Copy from Console | Match VPC/public; do not prepend `http://` arbitrarily |

**Important:** Topics belong to an instance; instances never share topics simply because topic names match.

## 7. Endpoints, Authentication, and Networking on Alibaba Cloud

**ApsaraMQ 5.x Normal messages** documentation distinguishes:

| Scenario | Connection | Authentication per Docs |
| --- | --- | --- |
| ECS in same VPC via VPC endpoint | gRPC private endpoint | Per VPC config, typically no instance username/password required |
| Serverless instance in VPC | Private endpoint | No credentials needed if **authentication-free in VPCs** is enabled/supported |
| Public endpoint (Internet enabled) | gRPC public endpoint | Uses **instance username/password** via `StaticSessionCredentialsProvider` |
| Legacy Remoting/ONS | Remoting-specific endpoint | Different ACL/auth mechanisms per SDK and edition |

### 7.1. Never Use Alibaba Cloud AK/SK as the gRPC Instance Password

For public endpoints per 2026 documentation, **`StaticSessionCredentialsProvider`** expects the **instance username/password from Intelligent Authentication**, not your Alibaba Cloud account's AccessKey ID/Secret.

On VPC paths, documentation allows omitting the credentials provider when VPC-based identity is supported. **Do not assume VPC automatically replaces authentication across all editions and SDKs**; verify product control plane settings, resource ACLs, security groups, and account policies.

### 7.2. Endpoint Rules

- Format is **`host:port`** provided by the RocketMQ Console.
- Do not prepend **`http://`** or **`https://`** to a gRPC endpoint when the SDK expects `host:port`.
- Never substitute a resolved IP for the hostname, as TLS/certificates/routing can depend on the domain.
- Avoid proxies that alter protocol, TLS SNI/hostname, or ports.
- On ACK/SAE, verify NAT/VPC DNS, routes, SG/NACL, and Pod egress.
- For cross-region/cross-VPC setups, check supported connectivity options and network charges.

### 7.3. TLS

The ApsaraMQ 5.x gRPC SDK uses **TLS per supported configuration and version**; 2026 comparison docs note TLS is enabled by default for gRPC v2, unlike Remoting. Never disable TLS to "fix" a handshake failure; check hostname, certificate trust, SDK version, and networking first.

### 7.4. Managing Secrets in Java

When instance username/password credentials are required:
- Never hardcode literals in source code or Docker images.
- Inject from **Secrets Manager / Kubernetes Secrets / SAE secret injection** per policy.
- Never log environment variables, passwords, or full client configs.
- Implement a rotation/restart strategy compatible with the SDK.
- Apply least-privilege account scopes.

## 8. Message Envelope and Data Contracts

A business event should follow an explicit envelope structure:

~~~json
{
  "eventId": "9d092fd0-3aca-4eb0-9b37-b6c8ea370205",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T04:00:00Z",
  "source": "order-service",
  "tenantId": "tenant-demo",
  "aggregateType": "Order",
  "aggregateId": "ORDER-DEMO-001",
  "payload": {
    "items": [
      {"sku": "COURSE-A", "quantity": 1}
    ],
    "currency": "VND"
  }
}
~~~

This is a **fictional payload** containing no real customer info or card numbers. In production:
- Event schemas must be versioned.
- Type/field additions must consider backward/forward compatibility.
- Consumers must not blindly trust a payload just because it arrived via the broker.
- Omit PII/secrets, or enforce payload encryption and retention policies.
- Include `correlationId`/`traceparent` when distributed tracing is required.
- Keep **`eventId`** immutable across publish retries.

### 8.1. Message Keys, Tags, and Bodies

Example mapping:
- **Topic:** `orders-created-test`.
- **Tag:** `OrderCreated`.
- **Key:** `eventId` or `orderId`, depending on lookup needs.
- **Body:** UTF-8 JSON.
- **Properties:** `schemaVersion`, `traceparent`, `source` if allowed by SDK and policy.

**Never place AccessKeys, JWTs, passwords, or raw PII in tags or keys**, as metadata is visible in consoles and traces.

### 8.2. A Message Key Is Not a Unique Constraint in RDS

Multiple messages can share the same key. Deduplication must live in **database/application state**, such as a unique index on **`(consumer_name, event_id)`**; broker keys do not automatically suppress duplicate business events.

## 9. Maven Dependency for RocketMQ 5.x gRPC Java

Per the version guide updated 2026-08-27:

~~~xml
<!-- pom.xml: dependency snippet only; pin inside a real project build. -->
<dependency>
    <groupId>org.apache.rocketmq</groupId>
    <artifactId>rocketmq-client-java</artifactId>
    <version>5.2.2</version>
</dependency>
~~~

- **`rocketmq-client-java`** is the gRPC v2 SDK.
- Do not add Remoting's **`rocketmq-client`** and **`rocketmq-acl`** to a gRPC project unless you genuinely need two separate adapters.
- If using a Spring Boot starter, pick **`rocketmq-v5-client-spring-boot-starter` 2.3.6** per the guide; do not confuse it with the Remoting starter.
- With Spring Boot's BOM, verify dependency convergence and check for gRPC/Netty conflicts.
- After every SDK upgrade, run integration tests for send/receive, auth/TLS, retries, and shutdown.

### 9.1. Core Classes in the gRPC SDK

| Java API | Role |
| --- | --- |
| **`ClientServiceProvider.loadService()`** | Loads SDK service factory/provider |
| **`ClientConfiguration.newBuilder()`** | Configures endpoints and credential providers |
| **`Producer`** | Publishes messages |
| **`SendReceipt`** | Broker acceptance receipt |
| **`MessageBuilder`** | Sets topic, keys, tag, body, messageGroup/delivery timestamp |
| **`PushConsumer`** | Callback listener consumer |
| **`ConsumeResult.SUCCESS/FAILURE`** | Listener acknowledgment outcome |
| **`SimpleConsumer`** | Explicit receive/ack and invisibility control |
| **`MessageView`** | Read-only view of a received message |
| **`FilterExpression`** | Consumer-side tag filter |

### 9.2. Do Not Turn SDK Clients into Unmanaged Static Globals

Producers and consumers manage connection pools, threads, callbacks, and network resources. Create them **once per application lifecycle**, reuse them, and close them on graceful shutdown—never create/close a `Producer` per HTTP request. When publishing to multiple topics, configure the builder with the **topics the producer actually sends to** and tune connections per the guide.

## 10. Sending Normal Messages with the 5.x Java SDK Producer

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class OrderEventProducerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        // Create one Producer for the lifecycle and reuse across events.
        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(clientConfig)
                .setTopics(topic)
                .build()) {

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"OrderCreated\","
                + "\"schemaVersion\":1,"
                + "\"aggregateId\":\"ORDER-DEMO-001\"}";

            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys(eventId)
                .setTag("OrderCreated")
                .setBody(json.getBytes(StandardCharsets.UTF_8))
                .build();

            SendReceipt receipt = producer.send(message);
            System.out.println("Broker accepted message ID: "
                + receipt.getMessageId());
        }
    }
}
~~~

**Example scope:** gRPC Producer over a VPC endpoint, pre-created **Normal** topic, test JSON with no customer PII. Use a proper JSON serializer (Jackson/`ObjectMapper`) instead of string concatenation in production. For public endpoints, add **`StaticSessionCredentialsProvider(instanceUsername, instancePassword)`** sourced from secret injection; never embed credentials in code.

### 10.1. Why Pass `setTopics` When Building a Producer?

The gRPC producer builder uses the topic list to pre-fetch and register routing metadata; transactional message docs specifically warn that undeclared topics can delay transaction checks. For multi-topic publishers, declare the exact topics being published rather than sending to arbitrary undeclared topics.

### 10.2. `SendReceipt` and Message ID

After **`producer.send`**:
- Receiving a `SendReceipt` means the broker accepted the message under synchronous send semantics.
- Log the Message ID, topic, business `eventId`, and latency.
- If `ClientException` is thrown, do not assume the broker **did not** receive it; on network timeouts, treat the outcome as **UNKNOWN** and retry via outbox/idempotency.
- A Message ID never proves consumer email or DB updates have happened.

### 10.3. Closing the Producer

Try-with-resources ensures **`Producer.close()`** runs at the end of `main()`, fitting console demos. In a Spring Boot service, manage one Producer bean across the application lifecycle and close it on shutdown—**never open a connection per request**.

## 11. Sync, Async, and Producer Retry Limits

| Publishing Option | When to Use | Risks / Trade-Offs |
| --- | --- | --- |
| **`producer.send(message)`** | Need broker confirmation before continuing | Latency, network timeouts, backpressure |
| **Async send API** | High throughput without blocking the caller thread | Callback/future error handling, graceful shutdown, in-flight cap |
| **Transactional producer** | Coordinating local state with broker half-messages | Half-message lifecycle, transaction checks/unknown outcomes |
| **Outbox relay** | Guaranteeing DB-recorded intent is eventually published | Polling/claiming/retries, duplicates, eventual consistency |

### 11.1. Match Sync vs. Async to Your Business Contract

- A test HTTP endpoint sending one event: synchronous `send` is simple.
- A relay flushing 1,000 outbox events: batching/async raises throughput, provided you cap **outstanding sends**, memory, and retries.
- If you update an order and publish directly without an outbox or transaction, **both sync and async sends have a crash window**.

### 11.2. Never Retry Infinitely When the Broker Is Unreachable

Common failure causes:
- Wrong DNS/endpoint.
- Blocked by VPC/SG rules.
- Invalid public-endpoint credentials.
- Throttling/capacity saturation.
- Mismatched topic type.
- Timeout leaving the outcome unknown.

Classify permanent vs. transient errors, apply exponential backoff with jitter, cap attempts, use circuit breakers, and alert. Never accelerate retries against an overloaded broker.

### 11.3. Keep `eventId` Constant Across Retries

When re-publishing after an `UNKNOWN` outcome, **keep the exact same `eventId` in both the JSON payload and message key**. The broker may assign two different Message IDs, yet the consumer's unique inbox constraint ensures the business event is processed only once.

## 12. Integrating the Producer into the Spring Boot Lifecycle

A `main()` demo creating and closing a Producer immediately is good for learning. A long-running Spring Boot application needs **one lifecycle-managed Producer bean**, never a new client per HTTP request.

### 12.1. Explicit Configuration Properties

~~~yaml
# application.yml; endpoint is a placeholder and not runnable as-is.
app:
  rocketmq:
    endpoint: "REPLACE_WITH_5X_GRPC_VPC_ENDPOINT"
    order-events-topic: "orders-created-test"
    inventory-consumer-group: "inventory-consumer-test"
    notification-consumer-group: "notification-consumer-test"
server:
  port: 8080
~~~

In production, use environment overlays and Secrets Manager per policy. Never put plaintext instance usernames/passwords in Git. Keep test topics off production instances across environments.

### 12.2. Creating the Producer Bean

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.producer.Producer;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class RocketMqProducerConfig {
    @Bean(destroyMethod = "close")
    public Producer rocketMqOrderProducer(Environment env)
            throws Exception {
        String endpoint = env.getRequiredProperty("app.rocketmq.endpoint");
        String topic = env.getRequiredProperty(
            "app.rocketmq.order-events-topic");

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        return provider.newProducerBuilder()
            .setClientConfiguration(config)
            .setTopics(topic)
            .build();
    }
}
~~~

**Note:** This example uses a VPC endpoint where the broker permits VPC access. For a public endpoint, add an instance-specific **`StaticSessionCredentialsProvider`** loaded from secret injection. When the Spring context closes, Spring invokes **`close`**. Write integration tests for context startup and shutdown, as different starters or SDK versions can register conflicting beans.

### 12.3. Publisher Service Sharing the Bean

~~~java
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import org.springframework.stereotype.Service;
import org.springframework.core.env.Environment;
import java.nio.charset.StandardCharsets;

@Service
public class OrderEventPublisher {
    private final Producer producer;
    private final String topic;
    private final ClientServiceProvider provider =
        ClientServiceProvider.loadService();

    public OrderEventPublisher(Producer producer, Environment env) {
        this.producer = producer;
        this.topic = env.getRequiredProperty("app.rocketmq.order-events-topic");
    }

    public String send(String eventId, String jsonPayload) throws Exception {
        Message msg = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(eventId)
            .setTag("OrderCreated")
            .setBody(jsonPayload.getBytes(StandardCharsets.UTF_8))
            .build();

        SendReceipt result = producer.send(msg);
        return result.getMessageId().toString();
    }
}
~~~

**This is only a messaging adapter**; it does not solve atomicity between an RDS transaction and the broker. Never call **`publisher.send`** inside an order-insert transaction assuming both commit or roll back together. Section 19 covers the transactional outbox.

### 12.4. Readiness and Graceful Shutdown

- HTTP service readiness/liveness should not fail unnecessarily on brief broker blips unless required by the endpoint's business contract.
- When a Pod terminates, stop accepting new HTTP requests and scheduled outbox claims first.
- Wait for in-flight sends/consumptions to finish within the shutdown timeout.
- **Close** the Producer and Consumer to release threads and connections.
- If a send was not confirmed, leave the outbox event unpublished for retry.
- Never turn "in-flight unknown" into "delivered exactly once."

## 13. `PushConsumer`: Callbacks and Commit Results

**PushConsumer** works well when per-message processing time is predictable and you do not need a custom application worker queue. The SDK fetches and dispatches messages while the application supplies a synchronous **`MessageListener`**.

### 13.1. 5.x Java gRPC SDK Code

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;

import java.util.Collections;

public final class InventoryPushConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";
        String consumerGroup = "inventory-consumer-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression expression =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        try (PushConsumer consumer = provider.newPushConsumerBuilder()
                .setClientConfiguration(clientConfig)
                .setConsumerGroup(consumerGroup)
                .setSubscriptionExpressions(
                    Collections.singletonMap(topic, expression))
                .setMessageListener(message -> {
                    try {
                        // In production: decode, validate, @Transactional
                        // business handler; return success only after COMMIT.
                        validateAndHandle(message);
                        return ConsumeResult.SUCCESS;
                    } catch (RuntimeException failed) {
                        // Never return SUCCESS if business effects did not commit.
                        return ConsumeResult.FAILURE;
                    }
                })
                .build()) {

            // Console lab pause only; never use Thread.sleep inside a Spring bean.
            Thread.sleep(120_000);
        }
    }

    static void validateAndHandle(MessageView message) {
        // Pseudocode: integrate real service and persistence layer.
        if (message.getBody().remaining() == 0) {
            throw new IllegalArgumentException("Empty event");
        }
    }
}
~~~

This snippet illustrates wiring only; the handler merely checks for a non-empty body. Production listeners must enforce **event schema validation, DB idempotent transactions, and metrics**.

### 13.2. `SUCCESS` vs. `FAILURE`

Per **Consumer types (2026-08-07)** docs:
- **`ConsumeResult.SUCCESS`**: SDK notifies the broker of successful consumption.
- **`ConsumeResult.FAILURE`**: broker applies its retry policy.
- **Exception in listener**: typically treated as a failure.
- **Timeout**: the SDK may treat processing as failed even while the business thread is still running.

Consequently, a listener might still commit late after the broker already timed out and redelivered the message to another consumer. A unique inbox constraint remains **mandatory**.

### 13.3. Never Dispatch Async and Return `SUCCESS`

Anti-pattern:

~~~java
// BROKEN delivery semantics: acking before background work finishes.
.setMessageListener(message -> {
    backgroundExecutor.submit(() -> processPayment(message));
    return ConsumeResult.SUCCESS;
})
~~~

If the background task fails, the broker already received `SUCCESS` and will never retry that message. When you need async workflows, custom batching, or custom concurrency, use **`SimpleConsumer`** or hand off into a durable local outbox/queue with an explicit recovery contract.

### 13.4. Long-Running Processing

If business logic takes several minutes:
- `PushConsumer` timeouts easily trigger retries and duplicates.
- Do not crank timeouts to infinity just to park SDK listener threads.
- Use **`SimpleConsumer`** with managed invisibility durations, or offload to a durable job orchestrator.
- Cap worker threads and downstream DB/HTTP concurrency.
- Propagate cancellation/timeouts cleanly in application code rather than assuming the SDK can kill a blocked thread.

## 14. `SimpleConsumer`: Controlled Receive, Process, and ACK

**`SimpleConsumer`** lets the application explicitly:
1. Call **`receive(maxMessages, invisibilityDuration)`**.
2. Process each `MessageView`.
3. Call **`ack(messageView)`** after the business transaction commits.
4. On failure, **skip ACK** so the broker redelivers after the invisibility window expires.
5. If processing exceeds the window, call **`ChangeInvisibleDuration`** before expiry.

### 14.1. Java Code with a Bounded Poll Loop

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.SimpleConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;

import java.time.Duration;
import java.util.Collections;
import java.util.List;

public final class InventorySimpleConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";
        String group = "inventory-consumer-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration cfg = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression filter =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        try (SimpleConsumer consumer = provider.newSimpleConsumerBuilder()
                .setClientConfiguration(cfg)
                .setConsumerGroup(group)
                .setAwaitDuration(Duration.ofSeconds(10))
                .setSubscriptionExpressions(
                    Collections.singletonMap(topic, filter))
                .build()) {

            // Demo runs 5 poll iterations. Production needs a loop with a shutdown signal.
            for (int poll = 0; poll < 5; poll++) {
                List<MessageView> batch =
                    consumer.receive(16, Duration.ofSeconds(30));

                for (MessageView message : batch) {
                    try {
                        // Process synchronously and COMMIT business DB first.
                        validateAndHandle(message);
                        consumer.ack(message);
                    } catch (Exception failure) {
                        // Do not ACK: broker redelivers per policy/invisibility.
                        // Log redacted eventId, messageId, and error code.
                    }
                }
            }
        }
    }

    static void validateAndHandle(MessageView message) {
        if (message.getBody().remaining() == 0) {
            throw new IllegalArgumentException("Empty message");
        }
    }
}
~~~

**Caution:** The 30-second invisibility duration above is purely illustrative, not a universal recommended threshold. If processing overruns the duration, the broker can redeliver the message **while the first worker is still running**. Size the duration to tail latency and extend it when appropriate.

### 14.2. `SimpleConsumer` vs. `PushConsumer`

| Criterion | `PushConsumer` | `SimpleConsumer` |
| --- | --- | --- |
| Delivery model | SDK fetches and dispatches to listener | Application calls `receive` |
| ACK | Return `SUCCESS`/`FAILURE` | Application calls `ack` |
| Concurrency | Managed by SDK | Controlled by application |
| Retry | Push retry policy/group | Invisibility duration and retry limits |
| Predictable short tasks | Great fit | Works, with more boilerplate |
| Long workflows / custom batching | Prone to timeouts/SDK thread limits | Better fit when designed carefully |
| Flow control | Limited customization | Application throttles polling |
| Lite topics | Dedicated `LitePushConsumer` | `SimpleConsumer` does not support Lite per docs |

### 14.3. `ChangeInvisibleDuration`

When processing takes longer than expected:
- Track the **actual deadline** of the current invisibility lease.
- Call **`ChangeInvisibleDuration`** per the SDK before expiry.
- Respect product/SDK limits and state preconditions.
- Still enforce **idempotency**, because network/ACK drops can trigger redelivery anyway.
- Never extend infinitely for a hung workflow; rely on job orchestration and retry/DLQ policies.

### 14.4. An Empty `receive` Does Not Mean the Topic Is Empty

**Consumer types** docs note that due to distributed storage, a single **`receive`** call can return an empty list even when messages exist on the broker. Schedule subsequent polls with backoff rather than treating an empty list as "all event backlog is drained."

## 15. Reading the JSON Body Safely from `MessageView`

`MessageView` exposes a **read-only `ByteBuffer`**. Never call **`message.toString()`** expecting the JSON payload; `toString` generally prints metadata only.

### 15.1. Decoding UTF-8 Bytes

~~~java
import org.apache.rocketmq.client.apis.message.MessageView;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class RocketBodyDecoder {
    public static String bodyAsUtf8(MessageView view) {
        ByteBuffer buffer = view.getBody();
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

### 15.2. Validating the Event Schema

Assuming the payload contains `eventId/eventType/schemaVersion/aggregateId`:
- Verify required fields, allowed `eventType`, and supported `schemaVersion`.
- Enforce a maximum message byte size below configured limits.
- Never pass untrusted raw JSON directly into SQL, SpEL, or XML parsers.
- Never deserialize arbitrary classes from payload type hints.
- Verify tenant/resource authorization against trusted context.
- Validate `eventId` format and deduplication/expiry horizon.
- Separate malformed permanent failures (quarantine/DLQ) from transient DB/network errors (retry).
- Never log plaintext PII or access tokens.

### 15.3. Typed Record and Jackson Example

~~~java
public record OrderCreatedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String aggregateId
) {}

public final class EventParser {
    private final com.fasterxml.jackson.databind.ObjectMapper mapper =
        new com.fasterxml.jackson.databind.ObjectMapper();

    public OrderCreatedEvent read(String json) throws Exception {
        OrderCreatedEvent event = mapper.readValue(
            json, OrderCreatedEvent.class);
        if (event.eventId() == null || event.eventId().isBlank()
                || !"OrderCreated".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event");
        }
        return event;
    }
}
~~~

**This record is simplified to teach deserialization**; it omits the nested `payload.items` shown in Section 8. Production parsers require full field validation, backward-compatible schema evolution, dead-letter handling, and explicit tenant checks.

## 16. Tag Filtering and Consumer Groups: Design Deliberately

### 16.1. Tags

Producer:

~~~java
Message message = provider.newMessageBuilder()
    .setTopic("orders-created-test")
    .setTag("OrderCreated")
    .setKeys(eventId)
    .setBody(payloadBytes)
    .build();
~~~

Consumer:

~~~java
FilterExpression filter = new FilterExpression(
    "OrderCreated", FilterExpressionType.TAG);
~~~

**Tag filtering is subscription routing**, not data access control. Never publish sensitive events to a shared topic expecting a different tag to prevent an unauthorized consumer from reading them. Enforce topic/group ACLs and network/identity boundaries.

### 16.2. Separating Independent Event Types

Options:
- One topic **`order-domain-events`** with tags `OrderCreated` / `OrderCancelled`.
- Two consumer groups or one group per business boundary.
- Or separate topics **`orders-created`** and **`orders-cancelled`** if retention, ACLs, routing, or reliability differ.

Base the split on:
- Domain ownership and contracts.
- Fan-out consumer groups.
- Type-specific topic constraints.
- Quotas and message sizes.
- Data classification and access permissions.
- Retry/DLQ blast radius if one event type produces poison messages.

### 16.3. Consumer Groups and Deployment Replicas

Within a consumer group:
- Multiple Pods share load.
- Scaling Pods up/down triggers rebalancing.
- An event can be reprocessed due to ACK loss or timeouts.
- One Pod crashing should leave remaining replicas processing (when replicas > 1).
- **Different** consumer groups receive independent copies per subscription.

Never put inventory and notification into the same consumer group if **both** services must process every event: within a single group, messages are load-balanced across consumers rather than broadcast independently.

## 17. Retries and ACKs: Four Failure Windows to Test

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as RDS
    B->>C: Deliver OrderCreated event E
    C->>D: BEGIN transaction
    C->>D: Insert inbox unique E + business effect
    alt DB commit succeeds
        D-->>C: COMMIT
        C-->>B: ACK / SUCCESS
        Note over C,B: ACK loss -> redelivery possible
    else DB commit fails
        D-->>C: ROLLBACK
        C-->>B: FAILURE or no ACK
        Note over C,B: Broker retries after delay
    end
~~~

### 17.1. Crash Windows Table

| Crash Point | DB Effect | Broker ACK | Desired Outcome |
| --- | --- | --- | --- |
| Before processing | Not written | Not sent | Normal retry |
| Mid-DB transaction | Rolled back | Not sent | Retry applies effect once |
| After COMMIT, before ACK | Written | Not sent | Retry sees duplicate in inbox → ACK |
| ACK reached broker, app crashes | Written | Acked | No retry needed; effect stays intact |
| Timeout while DB thread still runs | Initially uncertain | Broker marks failure | Dedupe / concurrency guard |
| Redis dedupe OK, DB fails | Not written | App might wrongly return success | **Never rely on a standalone Redis marker** |

### 17.2. ACK Must Follow Business Effects, Not "JSON Parsed"

Returning `SUCCESS` right after parsing JSON and before RDS commits destroys business integrity: the broker believes the event succeeded while the DB transaction fails.

**Pattern:** Validate → start DB transaction → write unique inbox + business ledger → commit → ACK. If sending the ACK fails, the idempotent handler safely absorbs the retry.

### 17.3. Failure Classification

| Failure Type | Handling |
| --- | --- |
| Transient RDS deadlock/connection timeout | Bounded retry with jitter |
| External API 429/503 | Backoff/bulkhead; prevent retry storms |
| Malformed JSON / unsupported schema | Quarantine/DLQ; do not let poison block indefinitely |
| Invalid tenant / authorization failure | Reject and audit; write nothing |
| Duplicate `eventId` already committed | No-op and ACK |
| Same `orderId` with new `eventId` | Enforce **business uniqueness / aggregate version** |
| Payment provider timeout after request | `UNKNOWN` → reconcile / provider idempotency key |
| Message expired past retention | Recover from source of truth/outbox/backups; never assume infinite replay |

## 18. Idempotent Consumer on RDS: Same-Transaction Inbox

A safe design for **inventory reservation** executes inside a single RDS/PolarDB transaction:
- **`processed_events`** unique on `(consumer_name, event_id)`.
- **`inventory_reservations`** unique on the appropriate business key.
- Commit only after both the inbox marker and business effect succeed.
- ACK only after commit.

### 18.1. Sample SQL Schema (PostgreSQL-Compatible)

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(128) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(128) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Names and schemas are teaching examples, not production migrations. For multi-item orders, the primary key needs `order_id` plus `sku`/`line_id` or a separate reservation header.

### 18.2. Spring Service Enforcing Atomicity

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryReservationService {
    private final JdbcTemplate jdbc;

    public InventoryReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(OrderCreatedEvent event) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "inventory-reservation", event.eventId());

        if (inserted == 0) {
            // This consumer already committed this event earlier: no-op.
            return;
        }

        jdbc.update(
            "INSERT INTO inventory_reservations (order_id, status) " +
            "VALUES (?, 'RESERVED') ON CONFLICT (order_id) DO NOTHING",
            event.aggregateId());

        // Production logic must check stock availability, acquire
        // row locks, decrement stock, enforce SKU uniqueness, and check
        // cancellation invariants. Transaction can throw to roll back.
    }
}
~~~

**Note:** This example illustrates deduplication and atomic marker/effect writes; it **does not** implement real stock checks. Never equate inserting a reservation row with having verified inventory. In production:
- Update available stock via conditional SQL.
- Prevent negative stock balances.
- Apply proper locks or optimistic concurrency control.
- On business failure, ensure the transaction **rolls back `processed_events` as well**.
- Guard against same `orderId` + different `eventId` via business constraints/state machines.
- Never replace RDS unique consistency with a Redis-only marker.

### 18.3. Concurrent Duplicates Arriving at Two Pods

Both A and B attempt to insert `(consumer, eventId)`:
- The database unique constraint serializes the conflict.
- One transaction waits for the other.
- If A commits, B sees zero inserted rows and returns as a no-op.
- If A rolls back, B proceeds to insert and execute the business logic.
- Each returns ACK only when its transaction succeeds or cleanly no-ops.

Thus the DB unique constraint is the **source of guarantee**—unlike a racy **`SELECT`-then-`INSERT`**.

### 18.4. Inbox Retention / Replay Horizon

Do not purge `processed_events` too early. If a broker replay or DLQ redrive re-emits an event after its inbox row was deleted, duplicate business effects can occur. Keep retention >= **max broker retention/replay horizon + business recovery window** per policy. For payment/financial ledgers, business uniqueness keys often need much longer or indefinite retention per regulatory requirements.

## 19. Producer Transactional Outbox: Preventing Lost Events Between RDS and Broker

If `order-service` runs:
1. `COMMIT` order in RDS.
2. Send `OrderCreated` to RocketMQ.

A crash between steps 1 and 2 creates a saved order with no emitted event. Reversing the order:
1. Publish event.
2. `COMMIT` RDS.

Can expose consumers to an event whose order never existed if RDS rolls back.

A **transactional outbox** fixes this by writing **orders + outbox** in one local DB transaction; a relay publishes asynchronously afterward and updates status.

### 19.1. Illustrative SQL

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(128) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(128) NOT NULL,
    topic VARCHAR(128) NOT NULL,
    tag VARCHAR(128) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Inside the same RDS transaction:

~~~text
BEGIN;
  INSERT INTO orders(order_id, status) VALUES(orderId, 'CREATED');
  INSERT INTO outbox_events(event_id, aggregate_id, topic, tag, payload)
  VALUES(eventId, orderId, 'orders-created-test', 'OrderCreated', json);
COMMIT;
~~~

### 19.2. Relay Publish and Status Transition

~~~mermaid
flowchart TD
    TX["RDS local transaction"] --> O["Orders + Outbox COMMIT"]
    O --> POLL["Outbox relay claim pending event"]
    POLL --> SEND["RocketMQ Producer.send"]
    SEND --> RESULT{"SendReceipt returned?"}
    RESULT -->|Yes| MARK["Mark event published in RDS"]
    RESULT -->|No/unknown| RETRY["Retain intent, bounded retry/backoff"]
    RETRY --> POLL
    MARK --> COMPLETE["Monitor consumer group progress"]
~~~

Tricky window:
- The broker accepts the message and returns success.
- The relay crashes **before marking it published**.
- Another relay retries → the broker may store **two messages**.

This **does not break correctness** as long as consumers are idempotent on the same `eventId`. **Outbox guarantees no lost intent; inbox prevents duplicate effects; neither promises the broker receives a message only once.**

### 19.3. Multi-Replica Relays Need Claim Locks/Leases

Prevent two relay replicas from publishing the same outbox row concurrently:
- Use **`SELECT ... FOR UPDATE SKIP LOCKED`** in a short claim transaction.
- Or track `lease_owner`/`lease_until` on the row with state `PUBLISHING`.
- Retry after lease expiry if a worker dies.
- Never hold a DB transaction open across long network sends.
- Monitor stuck rows, `attempt_count`, and redacted `last_error`.

### 19.4. Outbox vs. RocketMQ Transactional Messages

| Pattern | Durable Source | Failure Handling | Requirements |
| --- | --- | --- | --- |
| **Outbox** | Local RDS transaction with outbox row | Relay retries; idempotent consumer | Easy to audit; broker-API agnostic |
| **RocketMQ transaction message** | Broker half-message + local tx callback/check | Commit/rollback half-message based on tx state | Requires `Transaction` topic type, SDK checker, and recovery contract |
| **Direct send after COMMIT** | RDS order only | Crash loses events | Unsafe for mandatory events |
| **Publish before COMMIT** | Broker only | Consumers see events for rolled-back DB transactions | Unsafe for most flows |

Outbox is usually the most solid option for Java/Spring Boot + RDS on Alibaba Cloud. Transactional messages have valid uses, provided you understand broker handshakes and transaction checks—and they still do not replace idempotent consumers.

## 20. RocketMQ Transactional Messages and Local Transactions

ApsaraMQ 5.x supports **transactional messages**, where:
- Producer sends a **half message** to the broker.
- Local transaction executes.
- Producer instructs the broker to **commit** or **rollback** based on the local outcome.
- If the outcome is unknown, the broker issues a **transaction check** back to the producer.
- Consumers receive the message only after the transaction is committed.

### 20.1. Risk of a Faulty Transaction Checker

If local RDS committed, yet the checker returns rollback because it failed to find the business row:
- Events can be lost.
If local RDS rolled back, yet the checker returns commit:
- Consumers process events with no source of truth.
If the checker reads an in-memory map lost on crash:
- Transaction state cannot be determined durably.

**The checker must query authoritative RDS state** or a durable transaction state table with idempotent semantics.

### 20.2. Specific 5.x gRPC Requirement

Per **2026 ApsaraMQ Java sample code**, when using the gRPC producer for transactional messages, **topics must be declared when building the producer**; otherwise, transaction checks can be delayed and half-messages risk timing out/discard per documented limits. Use a dedicated `Transaction` topic and match the pinned SDK release examples.

### 20.3. Do Not Equate Transaction Messages with Distributed ACID

Even transactional messages:
- Do not wrap arbitrary remote HTTP services.
- Do not automatically roll back emails or OSS uploads.
- Do not guarantee exactly-once consumer business effects.
- Do not replace reconciliation for external payments.

## 21. FIFO Messages: Ordering by `MessageGroup`

When an order must receive transitions strictly as **Created → Paid → Shipped**, use a **FIFO topic** with **`MessageGroup = orderId`**.

### 21.1. Illustrative Builder

~~~java
// Requires a topic created with MessageType=FIFO.
Message fifo = provider.newMessageBuilder()
    .setTopic("order-lifecycle-fifo-test")
    .setKeys(eventId)
    .setTag("OrderStateChanged")
    .setMessageGroup(orderId)
    .setBody(payloadBytes)
    .build();
~~~

### 21.2. Scope of the Ordering Guarantee

- Ordering applies within the **same `MessageGroup`**, not globally across all orders.
- Producers must emit events for the same group sequentially rather than concurrently out of order.
- Ordered-mode consumers must **process synchronously** and ACK in order.
- One poison message can stall subsequent messages in the same `MessageGroup`.
- Replays and duplicates can still happen; store **`aggregateVersion`** and validate state transitions.
- Hot message groups restrict parallelism, so pick group keys carefully.

### 21.3. Guarding Against Out-of-Order Updates in the Database

`OrderPaid` (version 3) and `OrderCreated` (version 1) can arrive from different sources or retries. Use an optimistic version/state guard:

~~~sql
UPDATE order_projections
SET status = 'PAID', version = 3
WHERE order_id = :orderId AND version = 2;
~~~

If affected rows = 0, distinguish duplicates, missing predecessors, or conflicts. Never blindly overwrite status just because a message arrived.

## 22. Scheduled/Delayed Messages in Java

Use cases:
- Payment reminders after 15 minutes.
- Rechecking `PENDING` orders after a timeout window.
- Scheduled business retries.
- Deferred notifications.

Requires a **`MessageType=Delay`** topic.

### 22.1. `setDeliveryTimestamp`

~~~java
// Requires MessageType=Delay topic; timestamp is UTC epoch milliseconds.
long deliverAtMillis = System.currentTimeMillis()
    + 15L * 60L * 1000L;

Message delayMessage = provider.newMessageBuilder()
    .setTopic("order-followup-delay-test")
    .setKeys(eventId)
    .setTag("OrderPaymentTimeoutCheck")
    .setDeliveryTimestamp(deliverAtMillis)
    .setBody(payloadBytes)
    .build();
~~~

**Do not assume the broker supports arbitrary horizons or millisecond precision**; check limits per edition, topic, and SDK. Clock skew on ECS/ACK nodes can shift scheduling. Delayed messages do not replace database deadlines or durable schedulers when strict timing is required.

### 22.2. Delay Event Handlers Must Be Idempotent

When `OrderPaymentTimeoutCheck` fires:
- Read current order status from RDS.
- If already `PAID` → no-op.
- If still `PENDING` and past deadline → expire via conditional optimistic update.
- Never cancel a paid order because a delayed message arrived late or replayed.

## 23. Neither Producers Nor Consumers Should Hold Long DB Transactions

Anti-pattern:
- Open RDS transaction.
- Call broker `send` waiting 30 seconds.
- Hold row locks.
- Time out and retry.
- Exhaust DB connection pool and take down `order-service`.

Solution:
- Outbox: DB transaction writes order + intent and commits quickly.
- Relay: network send happens outside the business transaction; mark published in a separate short transaction.
- Consumer: short DB transaction, ACK after COMMIT.
- Slow external effects: separate into explicit steps with state machines, leases, or sagas.
- Never block `PushConsumer` SDK worker threads on long external API calls without timeout/invisibility management.

### 23.1. End-to-End Latency in Async Architectures

~~~text
End-to-end event latency =
  time to COMMIT outbox +
  relay scheduling delay +
  broker send latency +
  broker queue wait +
  consumer fetch wait +
  business processing latency +
  ACK latency
~~~

Each segment has separate metrics, and user-facing HTTP latency is only one piece. If the outbox relay polls every 5 seconds, do not expect notification events within 100 ms.

## 24. Spring Cloud Alibaba RocketMQ Binder vs. Spring Boot Starters

Three common API layers:

| Layer | Examples | When to Choose |
| --- | --- | --- |
| **Direct gRPC client** | `rocketmq-client-java`, `Producer`/`PushConsumer`/`SimpleConsumer` | New projects needing explicit RocketMQ 5.x semantics |
| **RocketMQ Spring Boot gRPC starter** | `rocketmq-v5-client-spring-boot-starter` | Spring DI/lifecycle/config tailored to this SDK |
| **Spring Cloud Alibaba Stream binder** | `spring-cloud-starter-stream-rocketmq` | Function/binding abstraction after verifying compatibility |

### 24.1. Spring Cloud Stream Function Interface

~~~java
// PSEUDOCODE for Spring Cloud Function, NOT RocketMQ gRPC API.
@Configuration
public class EventBindings {
    @Bean
    public java.util.function.Consumer<OrderCreatedEvent>
            inventoryEventConsumer(InventoryReservationService service) {
        return event -> service.reserve(event);
    }
}
~~~

~~~yaml
# PSEUDO Spring Cloud Stream config; will not run as-is against a gRPC endpoint.
spring:
  cloud:
    function:
      definition: inventoryEventConsumer
    stream:
      bindings:
        inventoryEventConsumer-in-0:
          destination: "orders-created-test"
          group: "inventory-consumer-test"
~~~

**Warning:** The Spring Cloud Alibaba RocketMQ binder historically wraps the **Remoting/NameServer API**; you cannot paste a **gRPC endpoint** into **`name-server`** and expect it to work. Verify your SCA release train, underlying binder client, broker version, supported message types, and ACK semantics. If you need 5.x gRPC-specific features unsupported by the binder, use the direct gRPC SDK/starter.

### 24.2. Never Mix All Three Starters Arbitrarily

Combining the Spring Cloud Stream binder, Remoting starter, and gRPC starter in one Boot app can cause:
- Multiple auto-configured clients.
- Duplicate consumers.
- Endpoint/auth protocol conflicts.
- Dependency convergence / Netty conflicts.
- Hard-to-debug retry behavior.

Select **one integration strategy per topic/group path** and document it in an architecture decision record.

## 25. Managing `PushConsumer` as a Spring Boot Bean

A service should start consuming only after business dependencies (schema, DB connections, config) are ready.

### 25.1. Consumer Bean Using `InventoryReservationService`

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import java.util.Collections;

@Configuration
public class RocketMqConsumerConfig {
    @Bean(destroyMethod = "close")
    public PushConsumer inventoryPushConsumer(
            Environment env, InventoryMessageHandler handler)
            throws Exception {

        String endpoint = env.getRequiredProperty("app.rocketmq.endpoint");
        String topic = env.getRequiredProperty(
            "app.rocketmq.order-events-topic");
        String group = env.getRequiredProperty(
            "app.rocketmq.inventory-consumer-group");

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration client = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression filter =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        return provider.newPushConsumerBuilder()
            .setClientConfiguration(client)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(
                Collections.singletonMap(topic, filter))
            .setMessageListener(view -> {
                try {
                    // Handler validates, runs transactional DB write,
                    // and returns only after COMMIT.
                    handler.process(view);
                    return ConsumeResult.SUCCESS;
                } catch (RuntimeException ex) {
                    return ConsumeResult.FAILURE;
                }
            })
            .build();
    }
}
~~~

**You must add** `InventoryMessageHandler`, database configuration, and Jackson wiring for your project. Never swallow exceptions on business errors or permanent malformed payloads and accidentally ACK; route them to **quarantine/audit** cleanly.

### 25.2. Handler Executing Outside the Callback API on the Same Thread

~~~java
import org.apache.rocketmq.client.apis.message.MessageView;
import org.springframework.stereotype.Component;

@Component
public class InventoryMessageHandler {
    private final InventoryReservationService inventory;
    private final EventParser parser;

    public InventoryMessageHandler(
            InventoryReservationService inventory) {
        this.inventory = inventory;
        this.parser = new EventParser();
    }

    public void process(MessageView view) {
        try {
            String body = RocketBodyDecoder.bodyAsUtf8(view);
            OrderCreatedEvent event = parser.read(body);
            inventory.reserve(event); // Transaction commits before return
        } catch (Exception ex) {
            // Map failure and emit redacted structured logs cleanly.
            throw new IllegalStateException("Cannot process order event", ex);
        }
    }
}
~~~

**Spring transaction constraint:** `@Transactional` only activates across a Spring-managed proxy call, not via self-invocation inside the same object. When `inventory.reserve` returns cleanly, the Spring proxy has already committed or rolled back per transaction manager rules. External side effects still need dedicated state machines and idempotency.

### 25.3. Readiness and Graceful Shutdown

- Start consumers after the Spring application context has initialized datasources and config.
- Avoid creating duplicate consumers across a `@Bean` and a separate `@PostConstruct`.
- During ACK rolling updates, stop receiving new messages and close consumers within `terminationGracePeriodSeconds`.
- If shutdown times out mid-flight, redelivery will occur: idempotent handlers are mandatory.
- Do not extend termination grace indefinitely; balance against replica availability and cost.
- Track in-flight counts, active threads, and last successful consume timestamps.
- If the broker disconnects, evaluate service-specific readiness instead of unnecessarily marking every HTTP route unavailable.

## 26. Retries and Dead-Letter Queues (DLQ) on RocketMQ 5.x

**ApsaraMQ Consumption Retry (2026-06-20)** docs note that retries are a failure recovery mechanism, **not a rate-limiting tool**.

### 26.1. `PushConsumer` Retries

- Callback returns `FAILURE`, throws an exception, or exceeds processing timeout.
- Broker/SDK moves the message into the waiting/retry path.
- Retry intervals and max retry counts depend on consumer group/console settings and message type.
- Exceeding max retries routes the message to the DLQ if dead-letter retention is enabled, or discards it per policy.
- In FIFO topics, a failure can block subsequent messages in the same `MessageGroup`.

### 26.2. `SimpleConsumer` Retries

- `receive` assigns a message **`InvisibleDuration`**.
- After the deadline without an ACK, the message becomes visible for redelivery.
- For long tasks, call **`ChangeInvisibleDuration`** before expiry.
- Retry budgets/max retry counts and DLQ policies still need configuration and verification on your instance/group.

**Note:** Do not apply retry defaults from **Message Integration tasks** to **ApsaraMQ broker consumer groups**; they are distinct features with separate policies despite sharing product branding.

### 26.3. Error Classification Prevents Poison Loops

| Error | Recoverable via Retry? | Handling |
| --- | --- | --- |
| Brief DB connection timeout | Possibly | Retry with backoff and circuit breaker |
| RDS unique duplicate already committed | No retry needed | No-op + ACK |
| Malformed JSON | No if payload is unchanged | Quarantine/DLQ and alert |
| Unsupported schema version | Needs compatible code deploy | Hold in DLQ with owner |
| Invalid tenant / authorization | Never auto-retry | Audit/quarantine; write nothing |
| External HTTP 429/503 | Possibly | Retry budget, jitter, rate control |
| Wrong topic/group config | Retrying cannot fix it | Fix deployment/config |
| Customer payment `UNKNOWN` | Never assume paid | Reconciliation / idempotency |
| FIFO missing predecessor | Needs state policy | Bounded retry or hold/reconcile |

### 26.4. Every DLQ Needs an Owner

A dead-lettered event is not done. Production needs:
- Dashboards for DLQ depth and age.
- Assigned owner/service and alert thresholds.
- Retention/expiry matching edition and group settings.
- Root-cause investigation and code/schema/dependency fixes.
- **Idempotent redrive** back to the target topic/group using supported tooling.
- Safeguards against infinite redrive loops or double-charging payments.
- Audit trail of who redrove what, counts, and outcomes.

### 26.5. DLQ Redrive Procedure

1. Capture incident context (`RequestId`/Message ID, `eventId`, failure reason).
2. Verify authoritative RDS/state and payload security.
3. Classify permanent vs. transient cause.
4. Deploy a compatible fix.
5. Test a small batch in sandbox/canary.
6. Reprocess idempotently, ACKing items already applied.
7. Monitor duplicate suppression, DB load, and retry rates.
8. If healthy, gradually widen batches without causing a retry storm.
9. Confirm DLQ shrinks and consumer backlog normalizes.
10. Record audit/reconciliation logs and clean up.

## 27. Monitoring Producers, Consumers, and Message Traces

Reliable integration observes three layers:
- **Producer:** publish rate, send latency, success/error counts, pending outbox rows.
- **Broker:** topic storage/throughput, queue backlog, retries, DLQ, quotas.
- **Consumer:** consume rate, handler duration, success/failure, in-flight count, business outcomes.

### 27.1. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `producer_send_total{topic,result}` | Published messages and failures |
| `producer_send_latency_seconds` | Send p50/p95/p99 latency |
| `outbox_pending_rows` | Committed events awaiting publish |
| `outbox_oldest_age_seconds` | Relay lag |
| `consumer_received_total{group,topic}` | Inbound consumption rate |
| `consumer_committed_total{group}` | Successful processing count |
| `consumer_failure_total{reason}` | Transient vs. permanent failure breakdown |
| `consumer_processing_duration` | Handler DB/HTTP execution time |
| `consumer_inflight` | Messages currently in progress |
| `consumer_backlog_age_seconds` | Age of unprocessed messages |
| `consumer_retry_total` | Retry pressure |
| `consumer_dlq_total` | Dead-letter count/age |
| `business_duplicate_suppressed_total` | Duplicates blocked by inbox |
| `inventory_reservation_invariant_failures` | Business correctness alerts |
| `broker_connection_errors_total` | Network/auth/TLS failures |

These are **custom-designed metric names**, not claims of built-in metrics across every edition/SDK. Combine **ApsaraMQ Console message traces, CloudMonitor, ARMS/OpenTelemetry, and SLS** according to product capabilities.

### 27.2. Correlation Chain

~~~mermaid
sequenceDiagram
    participant API as order-service
    participant DB as RDS + Outbox
    participant RELAY as Outbox relay
    participant MQ as RocketMQ
    participant CONS as inventory-consumer
    API->>DB: Save Order + eventId E
    RELAY->>DB: Claim E
    RELAY->>MQ: Publish E / broker messageId M
    MQ-->>RELAY: SendReceipt M
    MQ->>CONS: MessageId M + eventId E
    CONS->>DB: Commit inbox E and reservation
    CONS-->>MQ: ACK
~~~

Log **`eventId`, `aggregateId`, `topic`, `group`, `Message ID`, `traceId`, consumer attempt, and app version** in secure logs. Never log full payloads, PII, or secrets, and never put unbounded-cardinality IDs (Message ID, Order ID) in Prometheus metric labels.

### 27.3. Message Traces Do Not Replace Application Tracing

Broker traces show:
- When the producer sent the message.
- Transitions across Ready/Inflight/Retry/DLQ.
- Which consumer received it and what result it reported.

Application distributed tracing shows:
- How long the RDS transaction took.
- Which external API slowed down.
- Where business validation failed.
- Which events were deduplicated.
- When business state reconciled.

Combine both for end-to-end diagnostics.

### 27.4. Retention and Sensitive Data

Messages are retained per edition/instance/billing settings. Console message traces may expose headers, keys, or payloads depending on features, so:
- Keep PII and secrets out of keys, tags, and properties.
- When sensitive payloads are unavoidable, encrypt at the application layer with managed keys.
- Grant minimal permissions for Console/trace access.
- Plan retention and erasure workflows across data copied into multiple consumer groups.

## 28. Security When Integrating ApsaraMQ on Alibaba Cloud

### 28.1. Three Boundaries to Keep Distinct

| Boundary | Mechanism |
| --- | --- |
| **Network** | VPC/private endpoint, SG/NACL, DNS, public access control |
| **Broker identity/auth** | Instance auth mode, username/password on public paths if required, TLS |
| **Business authorization** | Consumer schema, tenant/source validation, and downstream RDS/OSS permissions |

**Receiving a message from the broker does not authorize the payload to modify any order or tenant.** Consumers must verify origin, schema, tenant ownership, and business state per contract.

### 28.2. VPC Auth-Free Access Does Not Eliminate Network Security

Even when VPC endpoints allow omitting explicit instance username/password per 2026 configs:
- Permit network paths only for required workloads.
- VPC membership never replaces business-level authorization.
- For cross-account or cross-network access, verify IAM and network policies.
- Disable public endpoints unless explicitly required.
- Never casually disable TLS trust checks.

### 28.3. When Using a Public Endpoint

**Illustrative** configuration; never hardcode passwords:

~~~java
// For public endpoints when ApsaraMQ requires instance credentials.
// Import StaticSessionCredentialsProvider from the matching gRPC SDK version.
ClientConfiguration client = ClientConfiguration.newBuilder()
    .setEndpoints(publicEndpointFromConsole)
    .setCredentialProvider(
        new StaticSessionCredentialsProvider(
            secretStore.getInstanceUsername(),
            secretStore.getInstancePassword()))
    .build();
~~~

**Instance username/password** is not your Alibaba Cloud account root AccessKey. In production, use a rotatable secret provider with scoped permissions; never log or hardcode secrets.

### 28.4. Producer and Consumer Permissions

Where the identity model/edition supports broker-level permissions:
- Producers may publish only to authorized topics.
- Consumers may subscribe only to required groups and topics.
- CI/CD roles must not delete production topics unnecessarily.
- Audit Console trace/DLQ readers.
- Separate sandbox and production identities and endpoint configs.
- Never allow an internal HTTP API to publish arbitrary unvalidated topics, tags, or tenants.

### 28.5. TLS and Transport Encryption

With gRPC v2 SDK and 5.x brokers, TLS is typically enabled by default per 2026 tables. Before turning off TLS due to handshake errors:
- Verify the endpoint host matches the region.
- Verify port and protocol.
- Inspect proxy/certificate chains.
- Check SDK version and TLS support.
- Check OS clock synchronization if cert validation fails.
- Inspect Security Groups and firewalls.

## 29. Backpressure, Concurrency, and Sizing

### 29.1. Do Not Scale Consumers by CPU Alone

Suppose:
- Producers emit **3,000 messages/sec**.
- Average consumer handler time is 20 ms.
- One ideal worker thread processes **50 messages/sec**.
- With 20 effective worker threads → theoretical capacity is **1,000 messages/sec**.

Backlog grows at roughly:

\[
\Delta Q/\Delta t \approx \lambda_{\mathrm{in}}-\mu_{\mathrm{out}}
=3000-1000=2000\ \text{messages/s}
\]

This is an **estimation model**, not a real benchmark. Actual throughput depends on SDK scheduling, DB connections, broker queues, networking, message type, and downstream limits.

### 29.2. Time Required to Drain a Backlog

With a 600,000-message backlog and net excess drain capacity of **2,000 messages/s** above inbound rate after scaling workers, theoretical drain time is:

\[
T_{\mathrm{drain}}\approx
\frac{600000}{2000}=300\ \text{seconds}
\]

In practice, add margin for retries, poison events, RDS locks, and throttling. Never scale Pods indefinitely when RDS or a PSP is the bottleneck.

### 29.3. Setting Practical Bounds

- Producer: cap in-flight async sends with bounded queues and backoff.
- `SimpleConsumer`: size batch count, poll concurrency, and `invisibilityDuration` to tail latency.
- `PushConsumer`: avoid blocking listeners beyond SDK thread/timeout budgets.
- DB: bound pool size, lock scope, and transaction duration with admission control.
- External APIs: enforce rate limits, circuit breakers, and retry budgets.
- ACK: base HPA on CPU plus lag/latency via reliable metrics adapters.
- Broker: check Console quotas, throughput caps, and instance SKUs.
- FIFO: distribute keys across `MessageGroup`s so no single group becomes a bottleneck.

### 29.4. Little's Law for In-Flight Processing

With arrival throughput **λ** and mean processing time **W**:

\[
L\approx \lambda W
\]

If a consumer processes 500 msg/s with W = 0.2 seconds, roughly **100 messages are in-flight** concurrently. This steady-state identity does not replace load testing; heavy tail latency requires extra headroom and alerts.

## 30. Managed RocketMQ Cost and FinOps

Cost drivers include:
- Instance edition/SKU, reserved capacity, or serverless request pricing.
- Message throughput, message counts, and resource charges per billing model.
- Storage/retention and message traces where applicable.
- Public/cross-region transfer or NAT/private connectivity fees.
- Producer/consumer compute on ECS/ACK/SAE.
- RDS outbox/inbox tables, indexes, and transaction load.
- ARMS/SLS/CloudMonitor logs, traces, and metrics.
- Retries, DLQ redrives, duplicate processing, and prolonged backlogs.
- Operations, on-call support, and DR drills.

### 30.1. High-Level Cost Model

\[
C_{\mathrm{month}}\approx
C_{\mathrm{broker}}+
C_{\mathrm{message\ volume}}+
C_{\mathrm{storage}}+
C_{\mathrm{compute}}+
C_{\mathrm{network}}+
C_{\mathrm{observability}}+
C_{\mathrm{operations}}
\]

**Not an official billing formula.** Unit pricing and included retention vary across 5.x instance types, regions, editions, and public access. Consult the Pricing/Billing Console rather than estimating from message count alone.

### 30.2. Reducing Cost Without Sacrificing Correctness

- Use async messaging where justified, avoiding pointless topics or idle consumer groups.
- Set retention to match recovery and compliance requirements rather than keeping everything indefinitely.
- Never put large binary payloads or PII in messages; store large files in OSS and send a scoped **object reference**.
- Prevent retry storms against saturated downstream DBs.
- Optimize consumer batching and connection pooling.
- Enforce **idempotency** to prevent expensive duplicate external side effects.
- Configure reasonable log sampling and retention.
- Assign owners, cost budgets, and alerts across broker, DB, network, and observability.
- Clean up sandbox resources immediately after labs.

## 31. Deploying on ECS, ACK, SAE, and Serverless

| Environment | Producer/Consumer Lifecycle | Key Operational Notes |
| --- | --- | --- |
| **ECS Java process** | Systemd/service runner or Docker | VPC endpoint, OS patching, daemon restarts |
| **ACK Deployment** | Spring Beans inside container Pods | Pod termination, readiness, autoscaling, node egress |
| **SAE** | Managed JAR/image deployment | Endpoint connectivity and supported versions |
| **Function Compute / ECI** | Event-driven / ephemeral processes | Cold starts, lifecycle, long-lived consumer compatibility |
| **Local laptop** | Sandbox only | Public access/credential/egress risk; never use prod |

### 31.1. ACK Deployment: Operational Checklist

- Producers and consumers share the VPC or have approved routing to the 5.x endpoint.
- Spring Boot closes Producers/Consumers cleanly on Pod shutdown.
- `terminationGracePeriodSeconds` allows active handlers to finish or clean broker retries.
- Consumer HPA considers broker backlog alongside RDS pool/capacity.
- Liveness probes should not fail on transient broker blips and trigger restart storms.
- Readiness on message-only workers can reflect consumer/DB health per business policy.
- Attach `app`/`version`/`group`/`topic` labels to metrics, never Message IDs.
- Prevent uncoordinated Pods from running duplicate outbox pollers without locking/leasing.
- Separate **relay** and **consumer** Deployments when their scaling/retry profiles diverge.

### 31.2. Example Kubernetes Env Wiring

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-consumer
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-consumer
  template:
    metadata:
      labels:
        app: inventory-consumer
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: inventory-consumer
          image: REPLACE_WITH_APPROVED_IMAGE_DIGEST
          env:
            - name: APP_ROCKETMQ_ENDPOINT
              value: REPLACE_WITH_APPROVED_5X_GRPC_VPC_ENDPOINT
            - name: APP_ROCKETMQ_ORDER_EVENTS_TOPIC
              value: orders-created-test
            - name: APP_ROCKETMQ_INVENTORY_CONSUMER_GROUP
              value: inventory-consumer-test
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Spring relaxed binding for Kubernetes environment variables must be **tested against exact property names**; for stricter setups, use `SPRING_APPLICATION_JSON` or structured config files. This YAML omits production `securityContext`, liveness/readiness probes, secret injection, node placement, and resource quotas—do not apply verbatim.

### 31.3. Serverless Does Not Mean Always-On Consumers

Long-lived Push/Simple consumers require an active process polling/receiving continuously. Event-triggered Function Compute runtimes are usually poorly suited to an infinite `while(true)` loop; choose supported event triggers/connectors or use managed containers (SAE/ACK) for long-running workers.

## 32. Troubleshooting Matrix

| Symptom | Common Causes | What to Check |
| --- | --- | --- |
| gRPC client cannot connect | Wrong Remoting endpoint or port | SDK artifact and instance endpoint |
| Cannot resolve host | DNS/VPC/endpoint typo | Instance Console, DNS, routes |
| TLS handshake fails | Hostname/cert/proxy/version | TLS config, SDK, endpoint |
| Public endpoint unauthorized | Missing instance username/password | `StaticSessionCredentialsProvider` |
| VPC still unauthorized | VPC auth-free unsupported/disabled or wrong route | Instance edition/auth setting |
| Topic not found | Missing topic or wrong instance/region | Console topic/instance |
| Message type mismatch | Publishing Normal to FIFO/Delay/Transaction topic | `MessageType` and builder |
| Producer send timeout | Broker/network/throttling | Send latency, retries, quotas |
| Send succeeded, consumer receives nothing | Wrong group/tag or consumer not running | Subscription, trace, group status |
| Consumer receive returns empty | Distributed poll scheduling or filter mismatch | Retry receive, message trace |
| Push callback returns `SUCCESS` too early | Dispatched async background work before ACK | Remove async handoff |
| Consumer keeps retrying | DB/network error or permanent poison payload | Error causes, retry count, DLQ |
| DLQ growing | Malformed schema or DB outage | DLQ inspection/redrive |
| Message processed twice | ACK loss/timeout or duplicate publish | Unique inbox / business constraints |
| FIFO messages out of order | Wrong `MessageGroup` or async callbacks | FIFO topic, group key, version guard |
| Delay message misses target time | Wrong type, timestamp, limits, or clock skew | Delay topic, UTC clock, docs |
| Outbox rows stuck | Relay claim/lease bug, crash, or publish errors | Outbox age, lease expiry |
| Read OK, duplicate write | Missing business unique key | Domain invariants, RDS constraints |
| Spring Boot startup error | gRPC vs. Remoting starters colliding | Dependency tree / autoconfig |
| ACK consumer killed during rollout | Graceful shutdown/timeout too short | Pod termination, retries |
| Sudden cost spike | Retry storm, backlog, verbose logging | Billing/metrics/quotas |

### 32.1. Investigation Order for Producer Send Errors

1. Confirm SDK artifact/version and gRPC vs. Remoting protocol.
2. Confirm 5.x instance, region, and exact endpoint.
3. Verify VPC/public path, DNS, port, and TLS.
4. Check auth mode: VPC exemption vs. public instance credentials.
5. Verify topic exists with the matching **`MessageType`**.
6. Check payload byte size and required fields.
7. Check throttling and instance quotas.
8. Classify success vs. `UNKNOWN` outcome from exceptions.
9. Log `eventId`, `RequestId`/Message ID if present, and latency.
10. Never retry infinitely or generate a fresh `eventId` after a timeout.

### 32.2. Investigation Order When Consumers Receive Nothing

1. Confirm broker accepted the message via **`SendReceipt`/trace**.
2. Verify consumer group and subscription tag filter.
3. Check consumer client connectivity/health.
4. Inspect Ready/Inflight/WaitingRetry/DLQ states.
5. Check whether another replica in the same group is consuming the messages.
6. Verify `SimpleConsumer` is still actively polling.
7. Check if `PushConsumer` callbacks are throwing or timing out.
8. Check whether the idempotency inbox wrongly suppressed valid events due to namespace/group bugs.
9. Verify broker retention and DLQ status.
10. Check actual RDS business state rather than relying solely on callback logs.

## 33. Lab A: Java Producer and `PushConsumer`

**Goal:** Send a Normal message via the 5.x gRPC SDK, observe `SendReceipt`, and see `PushConsumer` return `SUCCESS` after processing.

### 33.1. Prerequisites

- An ApsaraMQ for RocketMQ **5.x sandbox instance**.
- Topic **`orders-created-test`** created with `MessageType` **Normal**.
- Consumer group **`inventory-consumer-test`** created.
- **5.x gRPC** endpoint for your network, JDK 17, and Maven.
- Dependency **`rocketmq-client-java:5.2.2`** per the 2026 version guide.
- Properly configured VPC or public auth; never use production credentials.

### 33.2. Steps

1. Confirm topic, consumer group, and endpoint in the Console.
2. Build the Java Producer from Section 10.
3. Build `PushConsumer` from Section 13 using tag `OrderCreated`.
4. Start the consumer first and keep it running.
5. Have the producer emit an event with a **unique `eventId`** in both JSON and message key.
6. Record the Message ID from `SendReceipt`.
7. Inspect Message Trace in the Console and consumer logs.
8. Confirm the consumer validates the event and returns `SUCCESS`.
9. Change the producer tag to `OtherEvent` and verify the consumer's tag filter skips it.
10. Restore the tag and test again.
11. Stop and restart the consumer, verifying reconnection and group stability.
12. Clean up sandbox resources and close clients.

### 33.3. Acceptance Table

| Check | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| `SendReceipt` | Returns Message ID | ... | ... |
| Topic type | Normal | ... | ... |
| Consumer group | `inventory-consumer-test` | ... | ... |
| Matching tag | Listener receives message | ... | ... |
| Different tag | Not delivered to this listener | ... | ... |
| `SUCCESS` | Consumption recorded | ... | ... |
| Security | No leaked secrets | ... | ... |
| Cleanup | No leftover test resources | ... | ... |

**Never fill in fake Actual values or fabricated Message IDs** before executing the lab for real.

## 34. Lab B: `SimpleConsumer`, Crash Windows, and ACK

**Goal:** Understand post-COMMIT ACK and duplicate redelivery behavior.

### 34.1. Normal Path

1. Producer sends `eventId=E-01`.
2. `SimpleConsumer` receives the message.
3. Decode/validate body and verify schema/tenant.
4. RDS transaction writes inbox marker and reservation.
5. `COMMIT`.
6. Consumer calls `ack`.
7. Verify exactly one inbox marker and one business reservation.

### 34.2. Crash After COMMIT, Before ACK

1. Producer sends `E-02`.
2. Consumer commits inbox + reservation.
3. Simulate a process crash **before `consumer.ack`** in sandbox.
4. Start a new consumer and wait for redelivery after `InvisibleDuration`.
5. Consumer sees `processed_events(E-02)` already exists and performs a no-op.
6. ACK the redelivered message.
7. Confirm reservation count stays **1**, not 2.

### 34.3. Processing Longer Than Invisibility

1. Configure a short `InvisibleDuration` in sandbox.
2. Simulate a handler sleeping past the deadline.
3. Observe the message can be redelivered while worker 1 is still running.
4. Practice calling `ChangeInvisibleDuration` before expiry per SDK docs.
5. Verify unique inbox and business constraints prevent duplicate side effects.
6. Measure handler p99 and size the duration with a safe margin.

### 34.4. Outcome Matrix

| Scenario | Pass Criterion |
| --- | --- |
| Crash before DB transaction | Retry applies effect once |
| Crash mid-transaction | Rollback, then retry |
| Crash after COMMIT before ACK | Redelivery becomes a safe no-op |
| Lost ACK | Handler does not duplicate side effect |
| Concurrent duplicate `eventId` | Blocked by unique constraint |
| New `eventId` for same `orderId` | Domain unique key prevents bad state |
| Handler timeout still running | Business state stays safe |
| DLQ redrive | Remains idempotent |

## 35. Lab C: Transactional Outbox + Idempotent Inbox

**Goal:** Prevent lost events between RDS and RocketMQ while preventing duplicate business effects on relay retries.

### 35.1. Setup

- Sandbox Postgres/RDS with **`orders`**, **`outbox_events`**, **`processed_events`**, and **`inventory_reservations`**.
- RocketMQ 5.x Normal topic.
- Outbox relay with a claim/lease mechanism.
- gRPC Push or Simple consumer with a transactional handler.
- No production payments or real secrets.

### 35.2. Steps

1. In one RDS transaction, insert an order + outbox event `E-10`.
2. Intentionally throw an exception before COMMIT and verify both rows roll back.
3. Repeat and COMMIT; verify order and outbox coexist.
4. Relay claims the outbox event.
5. Publish `E-10` and receive `SendReceipt`.
6. Relay marks the row published.
7. Consumer writes inbox + reservation in one transaction, then ACKs.
8. Simulate crashing the relay **after `SendReceipt` and before updating published state**.
9. Another relay republishes `E-10`; the broker may issue a new Message ID.
10. Consumer performs a no-op thanks to unique inbox `E-10`.
11. Simulate crashing the consumer after COMMIT and before ACK.
12. Confirm zero lost events and zero duplicate business records.
13. Measure outbox age, retry count, and consumer lag.
14. Clean up sandbox.

### 35.3. Lab Takeaway

**Outbox** protects publish intent from the DB without requiring the broker to receive each message only once. **Inbox and business uniqueness constraints** protect business outcomes; ACKs always follow COMMIT.

## 36. Lab D: FIFO, Delay, and Dead-Letter Queues

### 36.1. Strict FIFO Within Contract

1. Create a **`MessageType=FIFO`** topic and a consumer group configured for **ordered delivery**.
2. Set `messageGroup=ORDER-DEMO-1`.
3. Have a single producer send **sequentially on one thread**: `Created(v1)`, `Paid(v2)`, `Shipped(v3)`.
4. Consumer processes synchronously and ACKs each event.
5. Verify version and state transitions in RDS.
6. Inject a failure at `v2` and observe `v3` in the same group waiting behind it.
7. Send `ORDER-DEMO-2` in a separate `messageGroup` and confirm independent progress.
8. Test parallel sending to see why strict FIFO requires **single producer + serial sends + same message group**.

### 36.2. Delay Messages

1. Create a **`MessageType=Delay`** topic.
2. Publish an event with `deliveryTimestamp = now + 60,000 ms`.
3. Confirm the consumer does not receive it prematurely.
4. After delay expiry, consumer checks the order's current status in RDS.
5. If `PAID` → no-op; if still `PENDING` past deadline → conditional expire.
6. Replay the event and confirm it never expires/cancels twice.
7. Do not attempt to edit the timestamp after send: 2026 docs state **sent delay messages cannot be cancelled or rescheduled**.

Documented max scheduling windows: **7 days** for Standard and Serverless Professional, **40 days** for Professional/Enterprise Platinum depending on edition. Always verify exact instance limits before testing.

### 36.3. Poison Events and DLQ

1. Enable **dead-letter message retention** on the consumer group/policy in the Console.
2. Use a dedicated **Normal/FIFO** dead-letter topic, never the original topic.
3. Publish an event with `schemaVersion=999` or malformed JSON.
4. Ensure the consumer does not fake an ACK; let retries reach the limit.
5. Confirm the event lands in the DLQ when retention is enabled.
6. Fix the consumer and test with a valid event.
7. Redrive a small batch and verify unique inbox prevents duplicate side effects.
8. Monitor DLQ depth/age, audit trail, and cleanup.

**Constraint:** 2026 RocketMQ 5.x docs note dead letters are **discarded by default** unless retention is enabled; never assume a DLQ is always active out of the box. Redriving in a loop directly into the original topic without fixes can trigger a retry avalanche.

## 37. Case Study: Checkout and Loyalty Points on ACK

### 37.1. Fictional Scenario

A digital storefront runs:
- Spring Boot `order-service` on ACK, 6 Pods.
- `payment-service` calling a PSP with idempotency keys.
- RDS/PolarDB for orders, payments, and points ledgers.
- ApsaraMQ 5.x **`Normal` topic `OrderPaid`**.
- `loyalty`, `notification`, and `analytics` as three independent consumer groups.
- Normal load 200 events/s; flash sale 2,000 events/s.
- Internal SLO: normal backlog age under 30 seconds.
- Zero double-charging or duplicate loyalty points on redeliveries.

Numbers above define a **fictional design exercise**, not an Alibaba Cloud benchmark.

### 37.2. Diagram

~~~mermaid
flowchart TD
    WEB["Web checkout"] --> ORDER["Order service on ACK"]
    ORDER --> PAY["Payment with PSP idempotency"]
    ORDER --> RDS["RDS orders/payment + outbox"]
    RDS --> RELAY["Outbox relay + lease"]
    RELAY --> MQ["RocketMQ 5.x OrderPaid Normal topic"]
    MQ --> L["Loyalty group"]
    MQ --> N["Notification group"]
    MQ --> A["Analytics group"]
    L --> LEDGER["RDS inbox + points ledger"]
    N --> EMAIL["Email adapter"]
    A --> DW["Analytics projection"]
    OBS["RocketMQ traces + ARMS/SLS"] -. "Latency, retries, DLQ" .-> MQ
    OBS -. "Business effects" .-> L
~~~

### 37.3. Design

1. Orders transition to **`PAID`** only after verified confirmation from the PSP/authoritative source.
2. An RDS transaction atomically records **`payment` state + `OrderPaid` outbox row**.
3. The outbox relay publishes `OrderPaid` with a **stable `eventId`**.
4. The `loyalty` consumer group writes **unique inbox + points ledger** inside one RDS transaction.
5. The `notification` group sends email backed by an idempotent notification log.
6. The `analytics` group updates read models respecting `schemaVersion`.
7. Consumers ACK only after verified business commits or durable handoffs.
8. Broker retries absorb transient faults; DLQ retention catches poison events.
9. RocketMQ message traces and ARMS link HTTP requests, broker deliveries, and DB writes.
10. After `UNKNOWN` timeouts, reconciliation queries authoritative PSP status rather than blindly re-charging.

### 37.4. Failure Modes

| Failure | Mitigation |
| --- | --- |
| Relay publishes then crashes | Retries with same `eventId`; inbox blocks duplicates |
| Loyalty DB transient outage | Retry/backoff, backlog monitoring, and alerts |
| Different Message ID, same `eventId` | Single business effect |
| Payment provider timeout | `UNKNOWN` → reconcile; never assume `PAID` |
| Notification sent then crash before ACK | Notification idempotency / outbound log |
| Poison schema event | DLQ retention, owner, and controlled redrive |
| Consumer group scale-up | Measure DB bottlenecks, not just CPU |
| ACK Pod killed inside callback | ACK loss/retry handled safely by inbox |
| Strict FIFO needed for order states | Proper `MessageGroup`, serial sends, ordered group, and state guards |
| Rising costs | Inspect retries, throughput, logging, and NAT transfer |

### 37.5. Acceptance Criteria

- Zero lost events after outbox COMMIT within the recovery window.
- Zero duplicate points ledger entries.
- Zero duplicate PSP charges.
- Consumer groups cleanly separated by business domain.
- Message schemas enforce versioning and tenant/source validation.
- DLQ retention and redrive tested.
- p95/p99 latency and backlog age meet internal SLOs.
- Zero secrets or PII in keys, tags, or logs.
- Billing alerts and sandbox cleanup configured.

## 38. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`SendReceipt` = consumer finished" | Only confirms broker accepted the producer's publish |
| "RocketMQ guarantees exactly-once RDS effects" | ACK loss/redelivery still requires inbox/idempotency |
| "Message ID is the business idempotency key" | Use a producer-generated stable `eventId` |
| "One group for all services broadcasts to all" | Separate groups are required for independent processing |
| "Same topic name works across instances" | Every topic belongs strictly to one instance |
| "Normal/FIFO/Delay/Transaction share one topic" | 5.x requires matching topic `MessageType` |
| "Normal topics preserve global order" | No; FIFO has its own specific contract |
| "Setting `MessageGroup` gives strict FIFO alone" | Also needs serial producer and ordered consumer |
| "Delay messages can be cancelled after send" | Timestamps cannot be edited or cancelled per docs |
| "DLQ always keeps failed messages by default" | 5.x discards dead letters unless retention is enabled |
| "`PushConsumer` can ACK before background tasks" | Wrong; finish business work before returning `SUCCESS` |
| "`SimpleConsumer` ACKs automatically" | Application must call `ack` explicitly |
| "Longer `InvisibleDuration` is always better" | Delays recovery when a worker crashes |
| "A Redis marker alone ensures RDS exactly-once" | Requires atomic marker + effect and DB uniqueness |
| "`@Transactional` spans RDS and MQ automatically" | They do not form a single ACID transaction |
| "Transaction messages roll back PSP/OSS" | External HTTP/storage side effects are not covered |
| "gRPC endpoint = Remoting NameServer" | Different protocols and client stacks |
| "Public gRPC uses root AccessKey" | 2026 docs use instance username/password per auth mode |
| "More consumer Pods always shrink backlog" | DB pools, hot FIFO groups, or rate limits can bottleneck |
| "Broker message trace suffices for RDS debugging" | Combine with application traces and business metrics |
| "More retries are always safer" | Can trigger avalanches, higher bills, and duplicate effects |
| "Switching SDKs is just editing `pom.xml`" | Must validate endpoints, auth, protocols, and ACK semantics |

## 39. Pre-Production Checklist

- [ ] Service genuinely needs async/event-driven integration.
- [ ] Instance, region, edition selected; topics and groups have owners.
- [ ] gRPC vs. Remoting SDK matches compatibility matrix.
- [ ] Maven SDK versions pinned with security/dependency scans.
- [ ] Topic `MessageType` matches usage (`Normal`/`FIFO`/`Delay`/`Transaction`).
- [ ] Conventions documented for producer Message ID, `eventId`, keys, and tags.
- [ ] Endpoint copied from Console matching VPC/public protocol.
- [ ] TLS, identity, private network, SG, and NACL verified.
- [ ] Public credentials stored in Secrets Manager; never root AK or hardcoded values.
- [ ] Producer reused, closed cleanly, and graceful shutdown tested.
- [ ] Send timeout `UNKNOWN` outcomes handled idempotently.
- [ ] RDS outbox shares transaction with business writes and uses claim/lease/retry.
- [ ] Consumer processing + inbox DB transaction commits before ACK.
- [ ] Business unique constraints block duplicate `eventId`/order side effects.
- [ ] `PushConsumer` never dispatches async work and returns `SUCCESS`.
- [ ] `SimpleConsumer` ACK/invisibility/timeout behavior tested.
- [ ] Tag/topic/group filtering configured properly without using tags as authorization.
- [ ] FIFO uses `MessageGroup` + serial producer + ordered consumer.
- [ ] Delay uses `Delay` topics and respects max schedule windows.
- [ ] Transaction message checker reads durable local source of truth.
- [ ] Retry budgets and DLQ retention enabled per policy with assigned owners.
- [ ] Poison events quarantined and redriven under control.
- [ ] Schema versioning, tenant validation, and no secrets/PII in metadata enforced.
- [ ] Message traces, business `eventId` correlation, and SLOs active.
- [ ] Outbox age, backlog age, failure/duplicate/DLQ dashboards built.
- [ ] Node/Pod graceful shutdown tested on ACK/SAE.
- [ ] Concurrency scaled within downstream RDS/broker limits.
- [ ] Cost/billing budgets, retention policies, and sandbox cleanup ready.
- [ ] Runbooks ready for network/TLS/auth, signatures, topics, retries, and DLQ.
- [ ] Canary/rollback and fault-injection tests passed before release.

## 40. Official Documentation and Conclusion

### 40.1. SDKs and Java Integration

1. [ApsaraMQ 5.x — Java SDK version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — gRPC/Remoting artifacts, Spring Boot starters, tested versions; updated 2026-08-27.
2. [ApsaraMQ 5.x — SDK reference overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — compatibility.
3. [ApsaraMQ 5.x — Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — producer/consumer examples.
4. [ApsaraMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — send, Push/Simple consume, endpoints/auth.
5. [ApsaraMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — callback/ACK, invisibility.
6. [ApsaraMQ 5.x — Topic management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics) — `MessageType` and topic creation.
7. [ApsaraMQ 5.x — Message model](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — ID/key/tag, message types, size limits.
8. [ApsaraMQ 5.x — SDK differences 4.x/5.x](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/differences-between-apsaramq-for-rocketmq-4-x-instances-and-apsaramq-for-rocketmq-5-x-instances) — protocols/features.

### 40.2. Reliability, DLQ, Tracing, Security

9. [ApsaraMQ 5.x — Consumption retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/Simple policies.
10. [ApsaraMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — dead-letter retention, topic rules.
11. [ApsaraMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — FIFO contract.
12. [ApsaraMQ 5.x — Scheduled/delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/scheduled-and-delayed-messages) — delivery time and limits.
13. [ApsaraMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half messages and transaction checks.
14. [ApsaraMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — broker trace.
15. [ApsaraMQ 5.x — TLS/encryption](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/message-storage-encryption) — gRPC vs. Remoting TLS.
16. [Spring Cloud Alibaba — RocketMQ 2025.x Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/quick-start/) — binder/Stream path.
17. [Apache RocketMQ clients source](https://github.com/apache/rocketmq-clients) — gRPC SDK APIs/examples.
18. [Apache RocketMQ Spring](https://github.com/apache/rocketmq-spring) — Spring Boot starters.

**Verify against your real deployment:** instance type, region, SDK protocol, endpoint, credentials, topic type, delivery mode, retention/quotas/billing, and message size. Examples here are **STEP 4 teaching material** not yet compiled or run against a live broker; runtime verification and technical QA happen in a subsequent step.

### 40.3. Conclusion

**Integrating RocketMQ producers and consumers in Java goes far beyond calling `send` and receiving messages.** With ApsaraMQ 5.x, new projects should consider the **RocketMQ gRPC Java SDK** with properly matched instance, endpoint, topic, and group types. **Producers** emit events carrying stable business IDs, inspect `SendReceipt`, and handle unknown outcomes; **PushConsumers** complete business logic before returning `SUCCESS`; **SimpleConsumers** explicitly manage receive, invisibility, and ACK. **Normal/FIFO/Delay/Transaction** message types carry distinct semantics and constraints.

To stay reliable under failure, pair a **transactional outbox** on the producer with a **unique inbox and business constraints** on the consumer, **ACK only after COMMIT**, enforce bounded retries, configure DLQ retention with an owner, validate schemas, trace messages, and reconcile external side effects. On Alibaba Cloud, design **VPC/TLS/auth, Spring Boot lifecycle, ACK/SAE graceful shutdown, backlog monitoring, sizing, and cost controls** from the start. Only after duplicate deliveries, crash windows, handler timeouts, FIFO/delay behaviors, and DLQ redrives have been tested is a RocketMQ integration ready for safe production operation.
