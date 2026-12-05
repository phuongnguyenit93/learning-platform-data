# Deploying Multiple Producer/Consumer Replicas

## 1. Goal: Scale Throughput While Preserving Business Correctness

In the **Deployment and Operations** chapter of the **SPRING_AMQP** module, we already have familiar building blocks: `RabbitTemplate` publishes messages, `@RabbitListener` consumes them, exchanges/queues/bindings route them, and publisher confirms, consumer acknowledgments, retries, dead-lettering, and observability keep things reliable. On a single machine, this flow looks simple. When deploying **multiple replicas** on Kubernetes or across hosts, several assumptions break down:

- Two producers can concurrently publish the same business event.
- Multiple consumers subscribing to the same queue will **compete for messages**, rather than each replica receiving a copy.
- A consumer can commit to the database and get killed before ACKing; RabbitMQ may redeliver the message to another replica.
- Total concurrent DB/API calls grow by **replicas × per-replica concurrency**.
- Rolling updates run old and new producer/consumer versions **side by side**, requiring compatible schemas and message contracts.
- HPA/KEDA can scale pods on queue backlog, yet scaling too fast can overload the DB/API and trigger extra retries.

**Lesson goal:** design multi-replica publisher and consumer deployments grounded in true RabbitMQ semantics; size replica counts, concurrency, prefetch, and topology; protect events from loss or duplicate side effects; execute rolling updates and graceful shutdowns; set autoscaling limits; and monitor and rehearse node or pod failures.

Running example: an order API writes `OrderPlaced`, a producer group publishes to exchange `orders.x` with routing key `orders.created`, and a consumer group writes inventory reservations from queue `inventory.reserve.q`. Pods are **stateless processes**: critical state lives in the database/RabbitMQ, never in a Pod's RAM.

## 2. First Distinguish Three Kinds of Replication

| Component | What "Multiple Replicas" Means | What Is Shared | What Is Not Automatically Guaranteed |
|---|---|---|---|
| **Producer service** | Multiple JVMs/Pods authorized to publish to an exchange | RabbitMQ cluster/topology and business database | Does not automatically prevent two Pods from publishing the same business event |
| **Consumer service** | Multiple JVMs/Pods subscribed to **the same queue name** | Messages waiting in the queue | Not every replica receives every message; does not guarantee exactly-once processing |
| **RabbitMQ broker cluster** | Multiple RabbitMQ nodes operating one broker cluster | Topology metadata; queue data depending on queue type/replication | Does not auto-scale app consumers and does not guarantee every queue is replicated |

For example, if three consumer Pods listen to `inventory.reserve.q`, RabbitMQ may deliver message A to Pod 1, B to Pod 2, and C to Pod 3. This is the **competing consumers** pattern for load sharing. If Inventory, Analytics, and Notification all need to receive `OrderPlaced`, declare **three separate queues** bound to the exchange—do not launch three replicas on a single queue expecting broadcast.

### 2.1. Deployment Diagram

```mermaid
flowchart LR
    LB["HTTP Service / Ingress"] --> P1["Producer Pod A"]
    LB --> P2["Producer Pod B"]
    P1 --> O[("Payments/Orders DB<br/>transactional outbox")]
    P2 --> O
    O --> R1["Outbox Relay A"]
    O --> R2["Outbox Relay B"]
    R1 --> X["RabbitMQ exchange<br/>orders.x"]
    R2 --> X
    X -->|orders.created| Q1["inventory.reserve.q"]
    X -->|orders.created| Q2["analytics.orders.q"]
    Q1 --> C1["Inventory Pod 1"]
    Q1 --> C2["Inventory Pod 2"]
    Q1 --> C3["Inventory Pod 3"]
    Q2 --> A1["Analytics Pods"]
    C1 --> DB[("Inventory DB<br/>inbox + reservations")]
    C2 --> DB
    C3 --> DB
```

**Two separate queues** receive copies of an event when the exchange is bound accordingly. **Three inventory Pods** do not create three copies of a message; they compete for messages from the inventory queue. RabbitMQ can redeliver messages when a client loses its connection or fails to ACK, so every business action must be **idempotent**.

## 3. Choosing Topology for Multiple Replicas

### 3.1. One Queue Sharing Load: Competing Consumers

```text
exchange orders.x
  -- routing key orders.created -->
queue inventory.reserve.q
  |-- consumer replica inventory-1
  |-- consumer replica inventory-2
  |-- consumer replica inventory-3
```

This is the standard pattern for scaling throughput on independent tasks:

- Each delivery is dispatched by the broker to **one consumer at a time** per the queue's dispatch/credit mechanics; if unacked and the channel/connection drops, the broker can redeliver to another consumer.
- RabbitMQ dispatches across available consumers influenced by prefetch/credits, processing speed, and consumer priorities. It does **not** promise an exact even split across replicas.
- A single queue does not mean **completion ordering** of tasks is preserved across multiple consumers.
- Queues must be durable per application needs; queue names and virtual hosts must match across Pods.

### 3.2. Multiple Queues to Broadcast One Event to Independent Groups

```text
orders.x (direct / topic exchange)
    ├─ inventory.reserve.q   -> Inventory replicas (competing)
    ├─ analytics.orders.q    -> Analytics replicas (competing)
    └─ email.notifications.q -> Email replicas (competing)
```

Each consumer group can independently choose its retries, DLQ, concurrency, and message retention. If one group slows down, its queue builds a backlog without blocking other groups. Each queue needs appropriate queue type/quorum/retention and SLAs.

**Never create a dedicated queue per Pod** just to scale consumers of the same business function: doing so causes every Pod to execute **the same business side effect** while complicating queue creation/cleanup during scaling.

### 3.3. Quorum Queues and Single Active Consumer

If queues must remain available when a broker node fails, consider **quorum queues** with an appropriately sized cluster/quorum. `durable=true` on a classic queue does not provide replication.

If sequential processing per queue is required, consider `x-single-active-consumer=true` at queue declaration; multiple Pods remain connected, yet **only one consumer is active** at a time. When the active consumer stops, another is promoted.

Therefore:

- **Need high throughput for independent messages:** multiple competing consumers.
- **Need queue-level sequentiality:** Single Active Consumer (SAC) or a single consumer, trading off throughput.
- **Need per-business-key ordering while staying parallel across keys:** partition by key across multiple queues/shards with sequential handling per shard; add versions/CAS if needed.
- `prefetch=1` with **multiple consumers** still does not guarantee global queue business ordering; it only bounds each consumer's unacked delivery window.

## 4. Calculating Total Concurrency Across Replicas

Three parameters are frequently confused:

- `R`: number of consumer replicas.
- `C`: concurrent consumers **per replica** in a `SimpleMessageListenerContainer`.
- `P`: `prefetchCount`, maximum unacked deliveries granted by the broker **per consumer** under standard QoS.

For a **synchronous** listener that receives one message and processes it before returning, initial estimates:

\[
\text{Business invocations concurrently} \lesssim R \times C
\]

\[
\text{Unacked deliveries upper estimate} \approx R \times C \times P
\]

The second formula is a **theoretical ceiling** based on per-consumer prefetch without special batching/QoS; it does not imply all deliveries are actively executing. Prefetched deliveries may sit queued inside the container.

Examples:

| Replicas `R` | Consumers/pod `C` | Prefetch `P` | Approx. max sync invocations | Theoretical max unacked deliveries |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 2 | 4 | 4 | 16 |
| 3 | 2 | 4 | 6 | 24 |
| 6 | 2 | 4 | 12 | 48 |
| 6 | 4 | 10 | 24 | 240 |

The **real bottlenecks** are PostgreSQL, Redis, downstream HTTP APIs, CPU, or disk IOPS. If a downstream API only allows 8 concurrent requests cluster-wide, 6 Pods × 2 consumers can exceed that limit. Enforce cluster-wide limits or constrain `maxReplicas × consumersPerPod`.

### 4.1. DB and API Budgets

Let:

- `B_api`: cluster-wide in-flight HTTP request budget allocated to consumers.
- `B_db`: cluster-wide DB connection budget allocated to this worker group.
- `k_api`/`k_db`: concurrent requests/connections a single job may use **simultaneously**.
- `C_max`: designed concurrency per Pod.
- `R_max`: scale-out Pod cap.

A conservative constraint is:

\[
R_{\max} C_{\max} k_{api} \le B_{api}
\quad\text{and}\quad
R_{\max} C_{\max} k_{db} \le B_{db}
\]

HikariCP's `maximumPoolSize` is a **per-process/DataSource** limit, not cluster-wide. With 8 Pods capped at 10 connections each, theoretically **80 connections** can come from this service alone, excluding other services. Never scale replicas without checking DB `max_connections`.

Also separate two factors:

- **Concurrent requests (in-flight):** bounded by consumer concurrency/bulkheads/semaphores; across multiple Pods, a local semaphore does not bound the cluster.
- **Requests per second (QPS):** requires a dedicated rate limiter, potentially backed by shared API quotas; low in-flight counts can still breach rate limits when requests are very fast.

**Never hold a DB transaction open across a slow HTTP call** if avoidable, as it holds connections and locks too long. Enforce timeouts, bounded retries, and monitor downstream p95/p99 latency.

## 5. A Sample Spring Boot App for Multi-Replica Consumer Pods

The example is conceptually compatible with **Spring Boot 3.x + Spring AMQP 3.x + Java 17+** over **AMQP 0.9.1**. When using Spring AMQP 4.x, verify dependency compatibility and APIs for your exact version. The beans below illustrate application structure—replace hosts, accounts, databases, and business services per environment.

### 5.1. Shared Topology Declaration

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersAmqpTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.x", true, false);
    }

    @Bean
    Queue inventoryQueue() {
        return QueueBuilder.durable("inventory.reserve.q")
                .quorum()
                .deadLetterExchange("inventory.dlx")
                .deadLetterRoutingKey("inventory.failed")
                .build();
    }

    @Bean
    DirectExchange inventoryDlx() {
        return new DirectExchange("inventory.dlx", true, false);
    }

    @Bean
    Queue inventoryDlq() {
        return QueueBuilder.durable("inventory.reserve.dlq")
                .quorum()
                .build();
    }

    @Bean
    Binding inventoryBinding(Queue inventoryQueue,
                             DirectExchange ordersExchange) {
        return BindingBuilder.bind(inventoryQueue)
                .to(ordersExchange)
                .with("orders.created");
    }

    @Bean
    Binding inventoryDlqBinding(Queue inventoryDlq,
                                DirectExchange inventoryDlx) {
        return BindingBuilder.bind(inventoryDlq)
                .to(inventoryDlx)
                .with("inventory.failed");
    }
}
```

**Operational notes:**

- All instances must declare the **same names and identical arguments**. If one version declares classic and a new version declares quorum under the same name, the broker will reject with an incompatibility error; **never upgrade queue types in place** by editing `QueueBuilder`.
- When every Pod runs `RabbitAdmin`, all may issue declarations. With identical arguments, declarations are intentionally idempotent, yet production typically manages topology **outside the app lifecycle** (IaC, definition imports, deploy jobs) to avoid old/new version clashes during rolling updates.
- Check quorum queue dead-letter behavior and internal publisher permissions for your RabbitMQ version; ensure DLQs have proper capacity, retention, and access control.
- Actual cluster size and replication must satisfy quorum requirements; calling `.quorum()` alone does not provision a broker cluster.

### 5.2. Bounding Concurrent Consumers per Pod

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InventoryListenerConfiguration {

    @Bean("inventoryListenerFactory")
    SimpleRabbitListenerContainerFactory inventoryListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Fixed cap: 2 consumers per replica.
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);

        // Limit messages held before processing.
        factory.setPrefetchCount(4);

        // ACK after the synchronous listener completes successfully.
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // On stop: finish current message, return remaining prefetched
        // messages to the queue; helpful during scale-down/rolling updates.
        factory.setForceStop(true);
        factory.setShutdownTimeout(30_000L);

        return factory;
    }
}
```

`setForceStop(true)` is available in Spring AMQP versions supporting it (introduced in 2.4.x/3.0.x lines). On stop, the container tries to finish **currently executing** work while prefetched-but-unstarted messages are requeued for other Pods. With the default `forceStop=false`, the container may drain all prefetched deliveries before stopping, lengthening drain time.

`setShutdownTimeout(30_000L)` is the **maximum wait during container stop**; if exceeded, under standard settings the container can close channels so unacked messages get requeued. No setting makes DB/RabbitMQ effects atomic when a Pod is killed.

**Do not mix container types:** `SimpleMessageListenerContainer` uses `concurrentConsumers/maxConcurrentConsumers`; `DirectMessageListenerContainer` uses `consumersPerQueue`. If one factory manages multiple queues, recalculate consumer and channel counts accordingly.

### 5.3. Idempotent Consumer with a Database Unique Constraint

Suppose each `OrderPlaced` event has a stable `eventId` and business key `orderId`. Define beforehand what counts as "the same effect":

- One `orderId` reserves inventory **once**: unique on `orderId` and operation.
- If an order may be reserved multiple times (e.g., order amendments), use a finer key like `orderId + version` or `reservationId`; keying only on `orderId` would drop legitimate updates.

PostgreSQL schema for one reservation per order:

```sql
CREATE TABLE inventory_inbox (
    consumer_name TEXT NOT NULL,
    business_key TEXT NOT NULL,
    first_event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, business_key)
);

CREATE TABLE inventory_reservations (
    order_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL DEFAULT 'RESERVED'
);
```

DTO:

```java
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        String orderId,
        String sku,
        int quantity
) {}
```

Service protecting the *inbox marker* and *business effect* in a **single transaction**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryReservationService {
    private final JdbcTemplate jdbc;

    InventoryReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserveOnce(OrderPlaced event) {
        int inserted = jdbc.update("""
                INSERT INTO inventory_inbox
                    (consumer_name, business_key, first_event_id)
                VALUES ('inventory-reserve', ?, ?)
                ON CONFLICT (consumer_name, business_key) DO NOTHING
                """, "reserve:" + event.orderId(), event.eventId());

        if (inserted == 0) {
            return; // Another replica/prior attempt already completed.
        }

        jdbc.update("""
                INSERT INTO inventory_reservations
                    (order_id, sku, quantity)
                VALUES (?, ?, ?)
                """, event.orderId(), event.sku(), event.quantity());
    }
}
```

**Never rely on `SELECT` followed by `INSERT` as your sole deduplication guard**: two replicas can both read "not present" and both proceed. A unique constraint plus transaction resolves the race inside the database.

Edge case: events sharing `orderId` with differing `sku`/`quantity`. The pattern above ignores them as duplicates; production systems should store a payload fingerprint or validate contracts to **detect conflicting duplicates** instead of silently dropping conflicting content.

Listener reading raw messages so it does not blindly trust publisher type headers:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryReservationListener {
    private final ObjectMapper json;
    private final InventoryReservationService service;

    InventoryReservationListener(
            ObjectMapper json, InventoryReservationService service) {
        this.json = json;
        this.service = service;
    }

    @RabbitListener(
            id = "inventoryReservations",
            queues = "inventory.reserve.q",
            containerFactory = "inventoryListenerFactory")
    public void handle(Message raw) {
        final OrderPlaced event;
        try {
            event = json.readValue(raw.getBody(), OrderPlaced.class);
        }
        catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid OrderPlaced JSON", ex);
        }

        if (event == null || event.eventId() == null
                || event.orderId() == null || event.orderId().isBlank()
                || event.sku() == null || event.sku().isBlank()
                || event.quantity() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid OrderPlaced contract");
        }

        // DB transaction commits before the method returns.
        service.reserveOnce(event);
        // AUTO mode: container ACKs after successful processing.
    }
}
```

With three Pods running this code, all compete on `inventory.reserve.q`. If one Pod commits a reservation and dies **before ACKing**, the broker can redeliver the event to another Pod; the retry hits the inbox conflict and skips applying the business effect a second time.

**Boundary:** the transaction in `reserveOnce` covers only the database. If the listener also calls an external HTTP API with side effects, that target API needs an idempotency key or an outbox/saga workflow; do not treat `@Transactional` as a distributed transaction across RabbitMQ + DB + HTTP.

## 6. Multiple Producers: Scaling Event Publishing Safely

Producer replicas have no "competing consumer" concept. If an HTTP load balancer sends two retried requests to two different Pods, both may try to persist and publish the same business event.

### 6.1. Unsafe Pattern

```java
@Transactional
void placeOrder(CreateOrder cmd) {
    repository.save(new OrderEntity(cmd));
    rabbitTemplate.convertAndSend("orders.x", "orders.created", cmd);
}
```

This shortened snippet **does not guarantee atomicity** between the database transaction and the publish. The DB can roll back while the message is already in the broker, or the DB can commit while the publish fails. Multiple Pods make retries and failovers even more likely.

### 6.2. Transactional Outbox as a Durable Event Source

Design:

1. Every request carries a client-supplied **idempotency key** or business command ID so two Pods never create two distinct orders when a client retries.
2. Within the **same DB transaction**, persist the order and an outbox row with a unique `eventId`.
3. Multiple relay Pods claim outbox rows via `FOR UPDATE SKIP LOCKED` or an equivalent mechanism with lease/claim tokens to handle dead workers.
4. Publish via `RabbitTemplate` with **publisher confirms + mandatory returns**.
5. Mark the outbox row `SENT` only after broker confirmation and routing per contract.
6. If a confirm is lost, marking `SENT` fails, or the lease expires, a relay can republish the **same `eventId`**. Consumers use their inbox/unique constraints to tolerate duplicates.

```mermaid
sequenceDiagram
    participant API as Order API Pod
    participant DB as Orders DB
    participant R1 as Relay Pod A
    participant R2 as Relay Pod B
    participant MQ as RabbitMQ
    participant C as Inventory Pod
    API->>DB: BEGIN: order + outbox(eventId)
    DB-->>API: COMMIT
    R1->>DB: Claim outbox row (lease + token)
    DB-->>R1: eventId, payload
    R1->>MQ: Publish messageId=eventId
    MQ-->>R1: Confirm ACK
    Note over R1: Pod crashes before marking SENT
    R2->>DB: Reclaim when lease expires
    R2->>MQ: Republish SAME eventId
    MQ->>C: Delivery / redelivery
    C->>C: Inbox + business unique key
    C-->>MQ: ACK after DB COMMIT
```

### 6.3. Illustrative Producer Code with Stable Event ID

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderOutboxPublisher {
    private final RabbitTemplate template;

    OrderOutboxPublisher(RabbitTemplate template) {
        this.template = template;
    }

    CorrelationData publish(UUID eventId, byte[] serializedJson) {
        var correlation = new CorrelationData(eventId.toString());

        template.convertAndSend(
                "orders.x",
                "orders.created",
                serializedJson,
                message -> {
                    message.getMessageProperties()
                            .setContentType("application/json");
                    message.getMessageProperties()
                            .setMessageId(eventId.toString());
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation
        );
        return correlation;
    }
}
```

This sample **only sends and returns `CorrelationData`**. The relay must await `correlation.getFuture()` and inspect `getReturned()` when mandatory returns are enabled; never treat `convertAndSend` returning as durable success. Production relays need timeouts, retries with backoff, outbox retention/monitoring, and caps on in-flight publishes.

Spring Boot publisher configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Do not confuse them:** a publisher confirm ACK proves the broker processed the publish under confirm semantics; it does **not** prove the Inventory consumer reserved stock. With `mandatory`, an unroutable message can be returned **before** the confirm ACK; never mark an outbox row `SENT` based solely on ACK.

### 6.4. Multiple Relays Are Competing Claimers, Not Broadcast Senders

Ensure:

| Issue | Safeguard |
|---|---|
| Two Pods claim the same row | Atomic claim via row lock/`SKIP LOCKED` or proper partitioning |
| Relay dies after claiming | Bounded lease; row becomes retryable again |
| Lease expires while old relay still publishes | Duplicate publish possible; consumer is idempotent |
| Stale relay tries to mark SENT after reclaim | `WHERE event_id=? AND claim_token=?` prevents stale updates |
| Two HTTP Pods receive the same command | Unique idempotency key/business key in the order DB |
| Broker unavailable | Outbox intent is preserved; alert on oldest unsent age |

**An outbox is not a second queue consumed exactly once per record.** It is durable storage preserving intent; at-least-once publishing pairs with consumer-side deduplication.

## 7. Single-Replica vs. Multi-Replica Configuration

An illustrative baseline `application.yml`:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-1.messaging.svc:5672,rabbit-2.messaging.svc:5672,rabbit-3.messaging.svc:5672"
    username: "app_inventory"
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/orders"
    requested-heartbeat: 30s
    connection-timeout: 5s
  datasource:
    url: ${JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 8
      connection-timeout: 2s
  lifecycle:
    timeout-per-shutdown-phase: 40s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
```

Explanation:

- `spring.rabbitmq.addresses` lists **multiple nodes of the same RabbitMQ cluster**—never mix two independent clusters to fake replication.
- `RABBITMQ_PASSWORD`/`DB_PASSWORD` come from secret mounts/env vars, never committed to source control. When using TLS, configure SSL/certificates and the proper port; the snippet shows an internal-network demo connection.
- `maximum-pool-size: 8` applies **per process**; sum across all replicas.
- `timeout-per-shutdown-phase` caps each Spring lifecycle shutdown phase; coordinate it with listener `shutdownTimeout` and Kubernetes termination grace periods.
- `health,liveness/readiness` serve Kubernetes probes, while `prometheus` requires Actuator + registry dependencies. Never expose all Actuator endpoints publicly to the Internet.

**Be careful with custom listener factories:** `spring.rabbitmq.listener.simple.*` properties are auto-applied by Boot only to the default factory or a factory configured via Boot's configurer. Custom factories like Section 5.2 must set concurrency/prefetch directly on that bean.

### 7.1. Separating Producer-Only and Consumer-Only Roles

One container image can be deployed as distinct workloads:

- `orders-api`: runs REST endpoints and writes outbox rows; does **not** run Inventory listeners.
- `inventory-worker`: runs `@RabbitListener` for inventory queues; does **not** expose public REST endpoints.
- `orders-outbox-relay`: runs schedulers/workers claiming outbox rows; does **not** serve low-latency HTTP API traffic.

If sharing one codebase, toggle beans via profiles or `@ConditionalOnProperty`:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        name = "app.role.inventory-consumer",
        havingValue = "true")
class InventoryWorkerMarker {
    // Illustrates role-based bean selection.
    // In real apps, place the annotation on the @Component hosting @RabbitListener.
}
```

This snippet only illustrates **how to split roles**; `InventoryWorkerMarker` is not an actual listener. In production code, place the condition directly on `InventoryReservationListener` or on a conditional `@Configuration`. Give each workload least-privilege credentials: producers only need write on exchanges, consumers need read on queues, and a provisioning job gets `configure` permissions.

**Benefit:** scale API by HTTP QPS, scale consumers by backlog, and scale relays by outbox age/rate **independently**. Bundling them in one Deployment forces HTTP spikes to spawn extra RabbitMQ consumers, or queue backlogs to spawn unnecessary API Pods.

## 8. Kubernetes Deployment Example for Consumers

The following manifest illustrates two stateless consumer Pods. It **does not create a RabbitMQ broker**; RabbitMQ and PostgreSQL must already be deployed and provisioned. The image is a placeholder to replace with your project's actual build.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-worker
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: inventory-worker
  template:
    metadata:
      labels:
        app: inventory-worker
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: inventory-worker
          image: registry.example.com/inventory-worker:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: APP_ROLE_INVENTORY_CONSUMER
              value: "true"
            - name: SPRING_RABBITMQ_ADDRESSES
              value: "rabbit-1.messaging.svc:5672,rabbit-2.messaging.svc:5672,rabbit-3.messaging.svc:5672"
            - name: SPRING_RABBITMQ_VIRTUAL_HOST
              value: "/orders"
            - name: SPRING_RABBITMQ_USERNAME
              value: "app_inventory"
            - name: RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: inventory-messaging-secret
                  key: password
            - name: JDBC_URL
              valueFrom:
                secretKeyRef:
                  name: inventory-db-secret
                  key: jdbc-url
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: inventory-db-secret
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: inventory-db-secret
                  key: password
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 2
```

**Reading the manifest accurately:**

- `replicas=2` means **two Java processes**. With 2 consumers per process, steady state has **4 consumers**.
- `maxSurge=1` allows **one extra Pod temporarily** during rolling updates: total can reach **3 Pods × 2 consumers = 6 consumers**. When sizing DB/API budgets and RabbitMQ limits, **always include surge**. `maxUnavailable=0` lowers the risk of losing all workers at once, though it does not guarantee single execution per message.
- `terminationGracePeriodSeconds=75` provides budget for JVM shutdown; this illustrative value must be validated against p99 processing + timeouts + shutdown phases. Kubernetes sends SIGKILL once grace expires.
- `startupProbe` helps slow-starting apps; Spring Boot probes require an Actuator endpoint listening on the HTTP port Kubernetes queries.
- `readinessProbe` governs **HTTP traffic** through a Service; it **does not automatically stop `@RabbitListener`**. Consumers may still receive messages while readiness is false. Monitor container/listener state separately.
- `livenessProbe` should generally not depend directly on RabbitMQ/DB health: a shared broker outage must not make Kubernetes kill-loop every consumer pod.

**Prerequisites:** the manifest assumes Secrets exist; never hardcode passwords in documentation manifests. Spring Boot must expose web/actuator on port 8080 for HTTP probes; headless workers without an HTTP server need an alternative probe mechanism or an internal management HTTP endpoint.

### 8.1. How Does the Producer Deployment Differ?

A Producer API uses the same Deployment principles, except:

- `app.role.inventory-consumer=false` or a separate profile so **no listeners are created**.
- Replica count is driven by HTTP traffic/CPU/API latency, not inventory queue depth.
- Enables publisher confirms/returns, timeouts, and outbox; enforces unique idempotency keys in the order DB.
- Uses separate producer/consumer secrets; avoids giving a single AMQP user unnecessary configure/read/write privileges.
- Includes a Service and Ingress if serving HTTP traffic. **A consumer-only Deployment does not necessarily need a Kubernetes Service**, unless scraping HTTP metrics/probes via a Service or exposing another endpoint.

## 9. Rolling Updates and Graceful Shutdown

This is where message redeliveries most commonly happen in multi-replica deployments.

### 9.1. Timeline When Kubernetes Terminates a Pod

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant P as Inventory Pod 1
    participant MQ as RabbitMQ
    participant DB as Inventory DB
    participant P2 as Inventory Pod 2
    K->>P: Start termination grace period
    Note over P: PreStop if configured, then SIGTERM
    P->>P: Spring context shutdown<br/>stop listener container
    P->>DB: Commit in-flight job
    DB-->>P: Commit OK
    P->>MQ: ACK if connection open and in time
    P->>P: Cancel consumer / close channel
    alt Unacked remains or killed before ACK
      MQ->>P2: Redeliver to Pod 2
      P2->>DB: INSERT unique inbox; skip duplicate
      P2->>MQ: ACK
    end
```

**Shutdown policy considerations:**

1. Kubernetes starts the `terminationGracePeriodSeconds` countdown.
2. If a `preStop` hook exists, it runs **inside the grace period** before SIGTERM is sent. A hook waiting too long eats up drain time.
3. The JVM must receive SIGTERM properly: run `java -jar app.jar` as PID 1 or use an init/entrypoint that forwards signals; avoid shell wrappers that swallow SIGTERM.
4. Spring closes the `ApplicationContext`, containers stop accepting deliveries, and try to finish in-flight deliveries within `shutdownTimeout`.
5. If timeout expires or the Pod is killed, unacked deliveries can be requeued by the broker once connection/channel closure is detected.
6. Another replica receives the redelivery and processes it **idempotently**.

**Sample timings:** listener `shutdownTimeout=30s`, lifecycle shutdown phase `40s`, Kubernetes `terminationGracePeriodSeconds=75s`. This is not an ironclad formula because shutdown phases/callbacks, in-flight HTTP, schedulers, broker/network detection, and JVM behavior vary. Measure **p99 processing time** and add headroom.

### 9.2. Force Stop and Prefetched Messages

In Spring AMQP, by default when a container stops it may finish processing already-prefetched messages before exiting. With `setForceStop(true)` (on supported versions), the container stops after the currently executing message and requeues unprocessed prefetched messages.

Trade-offs:

| Choice | Advantage | Risk / Caveat |
|---|---|---|
| `forceStop=false` | Minimizes requeuing of prefetched batches during stops | Drain can take long with high prefetch or slow jobs |
| `forceStop=true` | Faster scale-down; other Pods pick up leftover prefetched messages | Increases redeliveries; idempotency mandatory |
| `prefetch=1` | Fewer held deliveries and simpler shutdown | May reduce throughput under high RTT or fast jobs |
| High `prefetch` | Can boost throughput for lightweight jobs | Accumulates unacked messages and RAM; slow drain or heavy requeue |

With **Single Active Consumer**, `forceStop=true` can help hand over ownership faster; however, ordering semantics and requeued messages must still be tested for your specific queue type.

### 9.3. Readiness Is Not Consumer Drain

Kubernetes readiness probes primarily control **HTTP Service traffic** routed to a Pod. RabbitMQ does not inspect Kubernetes Endpoints to decide whether consumers stay active. To actively drain consumers prior to container termination, **stop the listener container** or configure lifecycle hooks—do not merely flip a readiness flag.

You can control a container programmatically via:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
class InventoryListenerControl {
    private final RabbitListenerEndpointRegistry registry;

    InventoryListenerControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopInventoryListener() {
        var container =
                registry.getListenerContainer("inventoryReservations");
        if (container != null) {
            container.stop();
        }
    }
}
```

This is an internal control API and **should never be exposed as a public HTTP endpoint**. If a `preStop` hook calls a drain endpoint, authenticate it, restrict it to internal/control-plane traffic, ensure the hook cannot block until grace expires, and remember that **Spring shutdown already stops listeners via lifecycle**. Most apps should start with **proper SIGTERM + Spring shutdown + listener timeouts** before building custom hooks.

### 9.4. Version Compatibility During Rolling Updates

During a rollout, **version N and version N+1** producers and consumers coexist:

- New producers should not emit schemas readable only by N+1 until N consumers are ready (or use **schema versioning** and backward compatibility).
- Never abruptly rename queues/exchanges or change immutable arguments; changing queue types (classic → quorum) requires a dedicated migration.
- Follow **expand → migrate → contract** for DB schemas; never drop columns still read by old pods before the rollout finishes.
- If changing the idempotency key from `orderId` to `eventId`, plan a transition so concurrent versions do not create duplicates.
- Test sending events with the same `eventId` across both old and new versions to verify deduplication/contracts.

**If a rollout fails and you roll back the app**, already-emitted payloads or DB migrations may not be backward compatible. Validate the rollback path before deploying rather than blindly trusting `kubectl rollout undo`.

## 10. Backlog-Based Consumer Autoscaling: HPA/KEDA

### 10.1. Why CPU-Only HPA Is Not Enough

Consumers often spend most of their time waiting on DB/API calls—CPU stays low while queue backlogs climb. Conversely, scaling replicas purely on backlog can cause spikes in 429s and API timeouts. You can use the **KEDA RabbitMQ scaler** or HPA external metrics to adjust replicas from queue length, publish rate, or other signals.

KEDA's `rabbitmq` trigger supports modes like `QueueLength`, `MessageRate`, and additional metrics in newer releases. **Field names and connection options depend on KEDA version**; the example below illustrates **KEDA 2.21**.

### 10.2. KEDA ScaledObject Example

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: inventory-worker-scaler
spec:
  scaleTargetRef:
    name: inventory-worker
  pollingInterval: 15
  cooldownPeriod: 120
  minReplicaCount: 2
  maxReplicaCount: 4
  triggers:
    - type: rabbitmq
      metadata:
        protocol: http
        queueName: inventory.reserve.q
        vhostName: /orders
        mode: QueueLength
        value: "100"
        excludeUnacknowledged: "true"
      authenticationRef:
        name: inventory-rabbitmq-scaler-auth
```

**This manifest cannot be applied as-is without a `TriggerAuthentication`** providing the RabbitMQ Management HTTP endpoint and credentials. Create `TriggerAuthentication`/`ClusterTriggerAuthentication` per your organization's secret/workload-identity policy. Grant minimal metric-query permissions; never embed passwords directly in `metadata.host`. Also allow Management API access in network policies.

Meaning:

- `minReplicaCount=2`: keeps two Pods running with zero backlog for availability/HA.
- `maxReplicaCount=4`: caps steady-state concurrency (excluding rolling update `maxSurge`) at **4 Pods × 2 consumers/pod = 8**.
- `value="100"`: target queue length **per replica** used by the scaler, not "scale only when the queue hits exactly 100 messages."
- `excludeUnacknowledged="true"` in HTTP mode: measures **ready messages** rather than including unacked ones; other modes interpret backlog differently. Alert separately on large unacked counts caused by stuck consumers instead of watching queue length alone.
- `cooldownPeriod` governs scale-down behavior via KEDA/HPA; it does not guarantee instantaneous scale-down.

**Critical warning:** Never configure **a separate manual HPA targeting the same Deployment** while KEDA manages an HPA for that `ScaledObject`. Two controllers will fight over desired replicas.

### 10.3. KEDA Does Not Know Your DB/API Budget

Suppose the inventory check API allows 8 concurrent requests cluster-wide, and each consumer Pod runs 2 concurrent handlers. A 4-Pod limit puts theoretical concurrency at **exactly 8**, leaving zero headroom for `maxSurge=1` during rollouts (which hits 10) or other workloads.

Solutions:

- Lower `maxReplicaCount`, `consumersPerPod`, or `maxSurge` so upgrades never exceed the budget.
- Add a **cluster-wide bulkhead/rate limiter** if downstream quotas are shared with other services.
- When backlogs grow because the DB/API is already saturated, adding Pods will not help—increase downstream capacity, lower per-message cost, or adjust SLAs.
- Track **message completion rate, p95/p99 queue age, retries, and 429/503s**, not just Pod count and ready queue depth.
- Avoid aggressive scale-downs during long-running jobs; factor in `shutdownTimeout`, redeliveries, and async in-flight work.

### 10.4. Is Scale-to-Zero Appropriate for Consumers?

KEDA can scale to 0 in certain setups, but consider:

- Polling/wakeup delay when new messages arrive impacts cold-start latency.
- If the app **self-declares topology** at startup and starts at 0 Pods, ensure queues/exchanges already exist **before** producers publish.
- Never judge health by ready queue length alone when many messages sit **unacked**.
- Critical consumers with tight SLAs or HA needs typically require `minReplicas >= 1` or `>= 2`.

## 11. Cluster-Wide Observability

### 11.1. Measure Layer by Layer

| Layer | Signals | Anomaly Indicators |
|---|---|---|
| Producer | Publish attempts/s, confirm ACK/NACK, returns, latency | Confirm timeouts or rising returns |
| Outbox | Unsent rows, oldest unsent age, claim retries | DB holds intent yet broker hasn't received it |
| RabbitMQ | `messages_ready`, `messages_unacknowledged`, consumer count | Backlog climbing or unacked stuck |
| RabbitMQ | Publish/deliver/ack/redelivery rates | Redelivery storm after rolling update |
| Consumer | Active consumers per Pod, success/failure, p95/p99 | Replicas scaled up yet completions flat |
| Database | Hikari active/pending/max, DB connections, lock waits | Exhaustion driven by total replicas |
| Downstream API | In-flight, QPS, 429/503, timeouts | Replicas exceeding API quota |
| Kubernetes | Ready/desired pods, restarts, OOMKilled, termination duration | Unsafe rollouts or scale-downs |
| Business | Unique orders reserved, skipped duplicates, DLQ count | Business outcomes missing SLA |

**Monitoring rule:** use bounded labels such as `service`, `environment`, `queue`, `listener`, `version`, and `pod`. Avoid putting `eventId` or `orderId` into Prometheus metric labels due to extreme cardinality. Use trace/log correlation for per-message investigation.

### 11.2. Misleading Dashboard Situations

- **Low CPU, growing queue:** consumers may be blocked on DB/API; do not assume CPU is sufficient or bottlenecked.
- **Ready dropping, unacked climbing:** broker dispatched deliveries to consumers, yet work may be stalled; do not assume throughput improved.
- **Consumer count doubles after deployment:** could be `maxSurge` or undrained old Pods; check downstream limits.
- **Outbox `SENT` climbs while business completions stay flat:** broker accepted publishes, yet consumers may be failing/routing to DLQ.
- **Redeliveries spike after scale-down:** expected when prefetched messages requeue, but you must verify idempotency and recovery time.
- **A Pod has readiness=false yet active consumers remain:** Kubernetes HTTP readiness does not control RabbitMQ listeners; this can be normal by design.

### 11.3. Sample Alerts

Thresholds are illustrative and must be tuned to SLOs:

| Condition | Action |
|---|---|
| `ready > 1000` and queue age rises steadily for 10 min | Check completion rate, downstream capacity, autoscaling |
| High `unacked` with near-zero successful processing | Check deadlocks, DB pools, API timeouts |
| Rising confirm timeouts and outbox age > 5 min | Check broker connectivity, publishing, relay retries |
| `messages_ready > 0` while consumer count = 0 | Check listener startup, queue permissions, deployment |
| Rapid DLQ depth growth | Triage poison messages, schema/version mismatches |
| Pods killed before finishing shutdown | Increase grace sensibly, optimize p99 job time, lower prefetch |
| Total DB pool connections nearing limit | Reduce replicas/concurrency, adjust pools/DB capacity |

## 12. Safe Strategies When Multiple Pods Touch Topology

### 12.1. `RabbitAdmin` Can Run on Every Pod

Spring AMQP declarable beans are typically processed by `RabbitAdmin` when AMQP connections open. In a 10-Pod Deployment, multiple instances can issue declarations for the same exchanges/queues/bindings.

Repeated declarations with **equivalent configuration** are benign by design. Problems arise from **inequivalent configuration** or immutable attributes:

- Old Pods declare `inventory.reserve.q` as classic while new Pods expect quorum.
- New Pods alter DLX/TTL/arguments while old Pods still declare the old settings.
- Mixed versions modify bindings/routing keys mid-rollout.
- A cluster withholds `configure` permission from app users, causing startup failures.
- Pods scale to zero without pre-provisioned topology before producers publish.

Solutions:

1. Manage topology via an external pipeline/IaC or RabbitMQ definitions; give apps least-privilege runtime permissions.
2. If apps self-declare, **keep declarables compatible** across all coexisting versions.
3. Never change queue types in place; use new names/versions and planned migration/cutover.
4. Use an idempotent deployment job or a designated topology owner rather than letting Pods race on configuration.

### 12.2. Credentials and Networking

- Producers only need publish access to target exchanges; consumers need consume access on target queues. Never share one RabbitMQ admin account across all Pods.
- Use AMQPS/TLS with certificate verification over any untrusted or partially trusted network.
- Isolate environments/tenants using dedicated virtual hosts where appropriate.
- Never log or emit passwords or full connection URIs containing secrets into logs or metrics.
- Plan secret rotations carefully; open connections will not automatically pick up rotated credentials immediately.
- Test losing a RabbitMQ node, ensuring `addresses` belong to one cluster: **an address list does not replicate across independent brokers**.

## 13. Testing Deployments and Scale-Up/Scale-Down

### 13.1. Test Matrix

| Test | Action | Expected Result |
|---|---|---|
| DEP-01 | 1 producer/1 consumer Pod, send N unique events | N business effects succeed, zero DLQ |
| DEP-02 | 3 producer Pods receive retried command with same idempotency key | One order, one logical outbox event |
| DEP-03 | Scale 1 → 4 consumer Pods on one queue | Completion rate scales until downstream saturates; zero duplicates |
| DEP-04 | Publish via one exchange to two distinct group queues | Each group receives events; 4 Pods within a group compete |
| DEP-05 | Consumer commits DB then Pod killed before ACK | Another Pod redelivers; unique constraint blocks duplicate effect |
| DEP-06 | Rolling update mid-long-running job | Old Pod drains within timeout; if killed, job safely redelivers |
| DEP-07 | Scale 4 → 2 Pods, `prefetch=4` | Zero lost messages; unacked returns to 0 after drain/requeue |
| DEP-08 | Block RabbitMQ connectivity during publish | Outbox keeps intent; relay recovers with zero lost events |
| DEP-09 | Broker confirms ACK but relay crashes before marking SENT | Retried with same event ID; consumer applies once |
| DEP-10 | KEDA scales on ready backlog within bounds | Replicas scale cleanly; DB/API stay within quota |
| DEP-11 | Schema evolution across rolling update versions | Old/new handle valid messages; rollback preserves data integrity |
| DEP-12 | Worker fails startup due to wrong queue/vhost | Clear alert; liveness/readiness and consumer count reflect state |

### 13.2. How to Prove "No Duplicate Business Effects"

Do not only assert that `@RabbitListener` ran once: under faults, listeners **can execute multiple times**; the true invariant is a single valid reservation.

Verify in SQL:

```sql
-- No two reservations for the same order:
SELECT order_id, count(*) AS n
FROM inventory_reservations
GROUP BY order_id
HAVING count(*) > 1;

-- No two inbox markers for the same consumer/business key:
SELECT consumer_name, business_key, count(*) AS n
FROM inventory_inbox
GROUP BY consumer_name, business_key
HAVING count(*) > 1;

-- Count committed reservations:
SELECT count(*) FROM inventory_reservations;
```

The first two queries return 0 due to unique constraints; the last **must equal the number of valid orders sent**. A broken system that drops everything also produces zero duplicates, so tests must prove both **no duplicates and no lost effects**.

When using Redis locks for deduplication, never omit DB unique keys/transactions—locks can expire mid-pause, vanish on restart, or fail to cover all side effects. Database constraints provide durable protection for local state.

### 13.3. Controlled Fault Injection

Simulate faults at every boundary:

- **Before DB commit:** rollback; message must retry and succeed later.
- **After DB commit, before ACK:** message redelivers; single effect preserved.
- **After broker receives publish, before confirm reaches publisher:** outbox retries with the same `eventId`.
- **After confirm, before marking outbox `SENT`:** republish; consumer handles idempotently.
- **During rollout:** old Pod receives SIGTERM while new Pod is ready; measure drain duration and peak concurrency including surge.
- **When DB/API saturates:** does completion rate improve after scaling out, or do 429s/timeouts/retries merely climb?

Use real RabbitMQ and PostgreSQL in integration/chaos tests to prove ACK, confirm, transaction, and unique-constraint behavior. Unit tests or `TestRabbitTemplate` cannot replicate broker delivery/redelivery semantics. For async assertions, use Awaitility against **committed state** instead of `Thread.sleep`, and never annotate an entire end-to-end test `@Transactional` and expect background relays to see uncommitted rows.

## 14. Step-by-Step Deployment Runbook

### 14.1. Pre-Rollout Preparation

1. Define per-consumer-group queues and exchange/binding topology; select appropriate queue types.
2. Compute `maxReplicas × consumersPerPod`, **including `maxSurge`**, against DB connections and API quotas.
3. Verify producer outbox, publisher confirms/returns, and stable `eventId`s.
4. Verify consumer idempotency via unique constraints + DB transactions.
5. Ensure old and new message schemas coexist cleanly during overlapping rollouts.
6. Configure secrets/TLS, vhost permissions, liveness/readiness probes, and logging/metrics.
7. Size `prefetch`, `shutdownTimeout`, lifecycle timeout, and Kubernetes termination grace to p99 job duration.
8. Run rollback/redelivery suites and rehearse Pod/broker failures in staging.

### 14.2. During Rollout

1. Watch ready/desired Pods, surge count, and active `@RabbitListener` status.
2. Watch queue ready/unacked counts, publish/ack rates, redeliveries, DLQ depth, and outbox age.
3. If API/DB saturation climbs, pause scale-out or reduce concurrency—**never** blindly add Pods just because backlog grows.
4. Check for schema-drift errors or declaration conflicts while two versions coexist.
5. Let old Pods drain properly; never force-delete without grace unless prepared for redeliveries.

### 14.3. Post-Rollout

1. Confirm no old-version Pods remain unless intentionally running a canary.
2. Reconcile business effects against unique committed events/commands.
3. Confirm no `NEW/IN_FLIGHT` outbox rows are stuck past SLA and DLQ growth is normal.
4. Compare p95/p99 processing, queue age, CPU/memory, DB/API load, and consumer count against baseline.
5. Execute prepared rollback if contract/migration anomalies appear.
6. Update capacity plans whenever changing `min/maxReplicaCount`, listener concurrency, or downstream quotas.

## 15. Common Misconceptions

**"Adding three consumer Pods means each Pod gets every event."** False if all three subscribe to **the same queue**; they are competing consumers. Give each consumer group its own queue to fan out events.

**"Every message is processed exactly once."** False under at-least-once delivery: Pods can crash before ACKing and publishers can retry after lost confirms. Use business-key idempotency and DB transactions.

**"Setting `concurrency=2` means two consumers cluster-wide."** False: that is two consumers **per Pod**; scaling to 5 Pods yields roughly 10 consumers.

**"Prefetch=10 means 10 concurrent HTTP calls."** Not necessarily; in a synchronous listener, one callback may be executing while others wait buffered. Prefetch controls the unacked window.

**"A multi-node RabbitMQ cluster means every queue is replicated."** False: verify queue type/quorum and replication settings explicitly.

**"Readiness=false stops RabbitMQ from delivering messages."** False: Kubernetes HTTP Service readiness does not cancel RabbitMQ subscriptions; stop the listener container if you need to drain.

**"SIGTERM always guarantees ACKs succeed."** False if processing exceeds grace, signals are swallowed, or connections drop. Any callback with pre-ACK side effects must tolerate redelivery.

**"Scaling replicas on a long queue always boosts throughput."** False once DB/APIs saturate. Downstream capacity, QPS, lock waits, and retries dictate the real ceiling.

**"A publisher confirm ACK proves the consumer finished."** False: publish confirmation and consumer acknowledgment are independent boundaries.

**"Let every Pod self-declare the same queue; mismatched arguments don't matter."** False: mismatched queue types/arguments can fail consumer startup. Use explicit topology ownership and migrations.

**"Rolling updates don't affect business logic because Kubernetes handles everything."** False: old and new Pods run concurrently, especially during surge; schema compatibility, concurrency, graceful shutdown, and idempotency remain application responsibilities.

**"Every queue needs Single Active Consumer to be safe."** False: SAC caps throughput and does not replace idempotency; independent messages fit competing consumers when handlers are idempotent.

## 16. Final Checklist

- [ ] Distinguished **multiple producers**, **multiple consumers**, **multiple RabbitMQ nodes**, and **multiple broadcast queues**?
- [ ] Each consumer group owns an appropriate queue; Pods in the same group listen to **the same queue name**?
- [ ] Defined ordering/business keys, event versions, and duplicate-handling policies?
- [ ] Producers enforce command idempotency and outbox/confirms/returns when events cannot be lost?
- [ ] Consumers commit **inbox marker + business effect** inside one transaction?
- [ ] Tested crash windows after DB commit before ACK and after publish before outbox `SENT`?
- [ ] Sized per-Pod concurrency, prefetch, DB pools, and API quotas for **maxReplicas + rolling surge**?
- [ ] Designed per-key ordering via partitioning/versioning/CAS or SAC where needed?
- [ ] Configured graceful shutdown, `forceStop`/`shutdownTimeout`, and Kubernetes grace from p99 timings?
- [ ] Probes serve their intended roles; liveness cannot trigger cascade restarts during broker outages?
- [ ] Autoscaler avoids competing with a manual HPA, respects downstream caps, and handles scale-down safely?
- [ ] Planned topology/schema compatibility and rollback when old/new versions coexist?
- [ ] Metrics cover ready/unacked/consumer counts, outbox age, confirms/returns, redeliveries/DLQ, and unique business outcomes?
- [ ] Rehearsed rolling updates, scale-downs, broker outages, and concurrent consumers with real RabbitMQ and DB?

**Conclusion:** scaling producers/consumers in Spring AMQP means **scaling the number of processes participating in an at-least-once delivery protocol**, not multiplying an exactly-once guarantee. Producers need durable publish intent and handling for uncertain confirms; consumers need transactions and idempotency; operators must budget downstream capacity, topology, graceful shutdown, and autoscaling. Getting these right lets systems scale throughput reliably across rolling updates, scale-outs, and node failures.

## Official References

- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, `consumersPerQueue`.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch, balancing across consumers, container lifecycle.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, `forceStop`, handling prefetched messages on stop.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `shutdownTimeout`, `forceCloseChannel`, recovery, `forceStop`.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, `mandatory`, confirms/returns.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): unacked requeue, delivery/consumer ack, publish confirm.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, single active consumer, consumer priorities.
- [RabbitMQ — Queues and Message Ordering](https://www.rabbitmq.com/docs/queues): ordering, key partitioning, quorum.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): liveness/readiness and principles for health checks with external dependencies.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `spring.lifecycle.timeout-per-shutdown-phase`.
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): TERM/KILL, grace period, and lifecycle hooks.
- [KEDA 2.21 — RabbitMQ Scaler](https://keda.sh/docs/2.21/scalers/rabbitmq-queue/): `ScaledObject`, `QueueLength`, `excludeUnacknowledged`, and scaling policies.
