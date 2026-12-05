# Connection Names, Metrics, and Logs per Broker or Client

## 1. Why Do Multiple Brokers Require Per-Target Observability?

In **Spring AMQP**, applications send messages via `RabbitTemplate`, route through **exchanges, queues, and bindings**, and consume via `@RabbitListener`. With a single RabbitMQ broker, a "connection lost" or "publisher timeout" log might be enough to start troubleshooting. When an application serves **multiple brokers or multiple clients (tenants)**, generic logs cannot tell you which broker failed, which client group is affected, or which events remain unprocessed.

For example, a payment system uses two RabbitMQ clusters:

- **Orders**: receives and emits order events.
- **Audit**: stores audit event records.

If Audit triggers a disk alarm, Orders may continue operating. If a developer accidentally injects `auditRabbitTemplate` instead of `ordersRabbitTemplate`, events can land on **the wrong broker** even though exchange names and routing keys look valid. If a listener connects to the wrong vhost, the queue may not exist or it may consume messages from another context.

Three observability layers must work together:

| Layer | Goal | Example |
| --- | --- | --- |
| **Connection name** | Inspect the broker and identify the app, environment, role, and instance. | `payment/prod/audit/publisher/pod-03/1` |
| **Metrics** | Measure error rates, latency, and load across bounded-cardinality groups. | `broker=audit`, `client_group=enterprise` |
| **Structured logs/tracing** | Locate the exact send, receive, and business event under investigation. | `eventId`, `traceId`, `routingKey` |

This lesson focuses on **connection names, metrics, and logs per broker or client** in Spring AMQP. Examples incorporate publisher confirms, returns, retries, dead-lettering, and reconciliation to preserve end-to-end reliability.

## 2. Distinguishing Broker, Vhost, Connection, and Client

| Concept | Example | Boundary |
| --- | --- | --- |
| **Broker/cluster alias** | `orders`, `audit` | Logical name used by the app to know which RabbitMQ system it targets. |
| **RabbitMQ node** | `rabbit@node01` | A RabbitMQ process; a cluster can have multiple nodes. |
| **Virtual host** | `/orders`, `/audit` | Namespace for exchanges/queues/bindings and access permissions within a broker/cluster. |
| **Connection** | A client TCP connection | Has user, vhost, node, client-provided name, and multiple channels. |
| **Channel** | AMQP channel | Publishes/consumes and delivery tags operate on a channel. |
| **Tenant/client** | Business group, service tier, or customer | A tenant may share a broker or receive a dedicated vhost/cluster. |

Two common models:

~~~text
Model A: two separate clusters
  Spring Boot
    +-- ordersConnectionFactory --> Orders cluster, /orders
    +-- auditConnectionFactory  --> Audit cluster,  /audit

Model B: one cluster, multiple vhosts
  Spring Boot
    +-- tenantAConnectionFactory --> Shared cluster, /tenant-a
    +-- tenantBConnectionFactory --> Shared cluster, /tenant-b
~~~

Vhosts separate topology and permissions; they **do not create separate physical nodes**. Multiple vhosts on the same cluster still share broker resources like RAM/disk; a memory/disk resource alarm on one node can throttle publishers across the entire cluster.

**A connection name is metadata only, not a security identity.** Clients can supply duplicate names; RabbitMQ still enforces authorization by user/vhost/permissions. Never put passwords, tokens, emails, or sensitive data in a connection name.

## 3. Setting Connection Names with ConnectionNameStrategy

RabbitMQ AMQP 0-9-1 lets clients declare a **client-provided connection name**. In Spring AMQP, `CachingConnectionFactory.setConnectionNameStrategy(...)` accepts a naming strategy invoked when opening a physical connection.

An easily searchable naming convention:

~~~text
<service>/<env>/<broker-alias>/<role>/<instance>/<sequence>

payment-service/prod/orders/client/pod-03/1
payment-service/prod/audit/client/pod-03/1
~~~

Here `role` can be `publisher`, `consumer`, or `client` when one connection serves multiple purposes. Never label a role inaccurately. `instance` distinguishes replicas, and `sequence` distinguishes connections opened by the same instance.

Example strategy using `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

public final class RabbitConnectionNaming {
    private RabbitConnectionNaming() {
    }

    public static void setName(CachingConnectionFactory factory,
                               String prefix) {
        AtomicInteger connectionSequence = new AtomicInteger();
        factory.setConnectionNameStrategy(
                ignored -> prefix + "/" + connectionSequence.incrementAndGet());
    }
}
~~~

Spring AMQP documentation calls this **`ConnectionNameStrategy`**; it **does not run per message or per channel**. `CachingConnectionFactory` can reuse one TCP connection across many channels. After a reconnect, the broker sees a new connection and the strategy may produce a new sequence number. Names can collide across instances using the same prefix; include a unique instance ID to differentiate them.

A shorter form:

~~~java
factory.setConnectionNameStrategy(
        ignored -> "payment-service/prod/orders/client");
~~~

This suffices for some test setups; with multiple replicas/connections, include instance and sequence.

## 4. Explicit Two-Broker Configuration in Spring Boot

Assumes Spring Boot, Java 17+, and the `spring-boot-starter-amqp` dependency. The application uses two separate connection sets and explicitly qualifies beans for producers/consumers. **Hosts and vhosts below are illustrative**; substitute your environment's endpoints and credentials.

### 4.1. application.yml

~~~yaml
app:
  amqp:
    environment: prod
    instance-id: ${HOSTNAME:local}
    orders:
      host: orders-rmq.internal
      port: 5672
      vhost: /orders
      username: orders-app
      password: ${ORDERS_RABBIT_PASSWORD}
    audit:
      host: audit-rmq.internal
      port: 5672
      vhost: /audit
      username: audit-app
      password: ${AUDIT_RABBIT_PASSWORD}
~~~

`app.amqp.*` is a **custom-defined** namespace, not automatically applied by Spring Boot to every `CachingConnectionFactory` the way `spring.rabbitmq.*` is. Values must be bound/read in Java. For production, configure TLS, hostname verification, secret rotation, and least-privilege permissions per user.

### 4.2. Creating Two Named CachingConnectionFactory Beans

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerConnectionConfig {

    @Bean("ordersConnectionFactory")
    CachingConnectionFactory ordersConnectionFactory(
            @Value("${app.amqp.orders.host}") String host,
            @Value("${app.amqp.orders.port:5672}") int port,
            @Value("${app.amqp.orders.vhost:/}") String vhost,
            @Value("${app.amqp.orders.username}") String username,
            @Value("${app.amqp.orders.password}") String password,
            @Value("${app.amqp.environment:dev}") String env,
            @Value("${app.amqp.instance-id:local}") String instance) {
        return factory(host, port, vhost, username, password,
                "payment-service/" + env + "/orders/client/" + instance);
    }

    @Bean("auditConnectionFactory")
    CachingConnectionFactory auditConnectionFactory(
            @Value("${app.amqp.audit.host}") String host,
            @Value("${app.amqp.audit.port:5672}") int port,
            @Value("${app.amqp.audit.vhost:/}") String vhost,
            @Value("${app.amqp.audit.username}") String username,
            @Value("${app.amqp.audit.password}") String password,
            @Value("${app.amqp.environment:dev}") String env,
            @Value("${app.amqp.instance-id:local}") String instance) {
        return factory(host, port, vhost, username, password,
                "payment-service/" + env + "/audit/client/" + instance);
    }

    private static CachingConnectionFactory factory(
            String host, int port, String vhost,
            String username, String password, String namePrefix) {

        CachingConnectionFactory result =
                new CachingConnectionFactory(host, port);
        result.setVirtualHost(vhost);
        result.setUsername(username);
        result.setPassword(password);

        AtomicInteger sequence = new AtomicInteger();
        result.setConnectionNameStrategy(
                ignored -> namePrefix + "/" + sequence.incrementAndGet());

        // Based on publish confirmation needs across both brokers.
        result.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        result.setPublisherReturns(true);
        return result;
    }
}
~~~

This sample does not yet configure TLS; do not use unencrypted port 5672 directly when policy mandates TLS connections. Configure TLS on each underlying RabbitMQ Java client connection factory or via compatible Spring AMQP configuration.

**Note:** a single `CachingConnectionFactory` does not necessarily open just one physical connection: the count also depends on cache mode, listeners, separate publisher connections, reconnects, and application replica count.

### 4.3. Creating RabbitTemplate and Listener Factories for the Right Broker

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerMessagingConfig {

    @Bean("ordersRabbitTemplate")
    RabbitTemplate ordersTemplate(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);
        return template;
    }

    @Bean("auditRabbitTemplate")
    RabbitTemplate auditTemplate(
            @Qualifier("auditConnectionFactory")
            ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);
        return template;
    }

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("auditListenerFactory")
    SimpleRabbitListenerContainerFactory auditListenerFactory(
            @Qualifier("auditConnectionFactory")
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

`template.setMandatory(true)` allows receiving publisher returns for unroutable messages when the factory and callback/return handlers are configured properly. A confirm ACK still does not prove a listener processed the message.

When an application has multiple beans of the same type, use **`@Qualifier`** or an explicit routing mechanism. Unqualified `RabbitTemplate` injection causes bean ambiguity errors or silently picks the wrong broker when `@Primary` is used. Never use `@Primary` to mask a design flaw.

### 4.4. Consumers Specifying the Broker via containerFactory

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BrokerConsumers {
    @RabbitListener(
        queues = "orders.inbox.q",
        containerFactory = "ordersListenerFactory"
    )
    public void onOrder(String payload) {
        // Consumes from Orders broker and vhost /orders.
    }

    @RabbitListener(
        queues = "audit.inbox.q",
        containerFactory = "auditListenerFactory"
    )
    public void onAudit(String payload) {
        // Consumes from Audit broker and vhost /audit.
    }
}
~~~

The queues in this example are **assumed to be provisioned** on the right broker/vhost. If the app manages exchanges, queues, and bindings via `RabbitAdmin`, you must control **which admin declares which topology**. With multiple `RabbitAdmin` beans, an unscoped `@Bean Queue` or `Declarables` can be declared unexpectedly on multiple brokers. Scope declarables to their matching admin or provision them externally.

Queue names only have meaning within the vhost where the connection operates. Two clusters can have queues with the same name; they do not automatically share messages.

## 5. Verifying Actual Connection Names

A connection name appears only after the underlying connection is established. Once the application connects, open **RabbitMQ Management → Connections** on each broker to inspect:

~~~text
Orders cluster: payment-service/prod/orders/client/pod-03/1
               user=orders-app, vhost=/orders

Audit cluster:  payment-service/prod/audit/client/pod-03/1
               user=audit-app, vhost=/audit
~~~

You can also use the RabbitMQ CLI on the broker:

~~~bash
rabbitmqctl list_connections name user vhost state client_properties
~~~

Depending on the RabbitMQ/Management version, the client-provided name may appear in its own field or inside client properties. If the expected name is missing, check that the strategy was set **before opening the connection**, that the app actually uses the right connection factory, and whether an existing cached connection is being reused. When investigating, combine **node, vhost, user, peer address, client-provided name, and connection creation timestamp**.

## 6. Designing Metrics per Broker or Client Group

A multi-broker system needs telemetry from **three layers**:

| Layer | What to observe | Data source |
| --- | --- | --- |
| **RabbitMQ broker** | Connection state, RAM/disk alarms, connection/channel counts, ready/unacked messages, publish/deliver/ACK rates. | RabbitMQ Management API, Prometheus plugin, or CLI. |
| **Spring AMQP client** | Publish attempts, confirm ACK/NACKs, returned messages, timeouts, listener errors/retries, duration. | Application metrics, Micrometer, Spring AMQP callbacks/events. |
| **Business domain** | Outbox pending, completed jobs, consumer lag, aged DLQ items, outcomes per client group. | Database, transactional outbox/inbox, reconciliation jobs, business metrics. |

Never equate `connection open` with a healthy broker, `publisher confirm ACK` with successful business processing, or `queue depth = 0` with completed work. An event might already be ACKed off the queue while the business task remains `RUNNING` in the database.

### 6.1. Useful Tags Must Bound Cardinality

| Tag | Example values | When to use |
| --- | --- | --- |
| `broker` | `orders`, `audit` | Almost all custom application metrics. |
| `environment` | `dev`, `staging`, `prod` | Separating environments. |
| `operation` | `publish`, `consume` | Separating processing roles. |
| `client_group` | `internal`, `enterprise`, `standard` | Bounded-size tenant tiers. |
| `result` | `ack`, `nack`, `timeout`, `returned` | Classifying outcomes of a processing step. |
| `listener` | `orders-inbox`, `audit-inbox` | Stable logical listener names. |

**Never put `eventId`, `customerId`, `orderId`, emails, sequenced connection names, or raw exception messages into metric tags.** With many events/customers, each distinct value creates a new time series, exploding cardinality, memory usage, and storage cost. Detailed IDs belong in **logs, traces, and audit stores** with appropriate access controls.

If a system has only a tiny fixed number of tenants, a concrete tenant tag may be acceptable after sizing. For products serving tens of thousands of tenants, tag metrics with `client_group` or `service_tier`, and use `eventId`/`tenantId` in logs to trace individual cases.

### 6.2. Example Custom Micrometer Counters

Spring Boot Actuator and Micrometer make it straightforward to emit bounded-tag metrics:

~~~xml
<!-- Maven, inside <dependencies> -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<!-- Add the Spring Boot-compatible Micrometer Prometheus registry
     if exporting via /actuator/prometheus. -->
~~~

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class BrokerOperationMetrics {
    private final MeterRegistry registry;

    public BrokerOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordPublishRequest(String broker, String clientGroup) {
        Counter.builder("app.amqp.publish.requests")
                .description("RabbitMQ publish requests initiated by application")
                .tag("broker", broker)
                .tag("client_group", clientGroup)
                .register(registry)
                .increment();
    }

    public void recordPublishOutcome(String broker, String result) {
        Counter.builder("app.amqp.publish.outcomes")
                .tag("broker", broker)
                .tag("result", result)
                .register(registry)
                .increment();
    }
}
~~~

These are **custom application metrics**, not default metric names exported by RabbitMQ or Spring AMQP. In production code, `broker` and `clientGroup` must come from a controlled allowlist, never arbitrary strings from HTTP requests; `result` should be restricted to values like `ack`, `nack`, `returned`, `timeout`. Use enums or mapping classes to avoid unbounded tags.

**Distinguish measurement points:** `recordPublishRequest()` counts **publish attempts** by the application, not broker acceptance. `recordPublishOutcome()` must be called only where the confirm/return/timeout outcome is actually known. A confirm ACK accompanied by a returned message must never be reported as routed successfully.

### 6.3. Micrometer Observation and Tracing

Modern Spring AMQP releases support **Micrometer Observation** for `RabbitTemplate` and listener containers. Example on supported versions:

~~~java
// Enable on each specific template if using Observation.
ordersTemplate.setObservationEnabled(true);
auditTemplate.setObservationEnabled(true);
~~~

For listeners, enable observation on the corresponding **listener container factory** per your Spring AMQP version's API. Combined with Micrometer Tracing, publishes/consumes contribute spans to trace end-to-end flows.

Tag names, context propagation, and interaction between **legacy Micrometer timers** and Observation depend on the Spring AMQP/Spring Boot version. Do not assume enabling Observation automatically tags your app's logical broker alias; add metadata or custom conventions per version, and avoid double-instrumenting that duplicates metrics.

### 6.4. What Should a Dashboard Include?

| Panel | Useful breakdown | Alert when |
| --- | --- | --- |
| Connection blocked/reconnects | broker, node, environment | A broker stays blocked or reconnects spike abnormally. |
| Confirm ACK/NACK/timeouts | broker, result, client_group | Timeouts/NACKs rise or publishes lack confirms within SLA. |
| Publisher returns | broker, fixed exchange/routing class | Messages fail to route due to broken topology. |
| Queue ready/unacked, consumer count | broker, vhost, critical queue | Backlog climbs continuously or consumers drop to zero. |
| Listener failures and retries | broker, listener, error_category | Error rates spike by group or a poison loop appears. |
| Outbox oldest age, DLQ age | broker, client_group | Events sit beyond business SLA age. |
| End-to-end completion latency | service, client_group | P95/P99 exceeds SLA, even while queues look empty. |

The RabbitMQ Prometheus plugin exposes node/queue-level metrics depending on configuration; **do not assume it includes the same `broker` tag as your application**. You can attach cluster labels at the scrape/monitoring layer per RabbitMQ target; check your monitoring stack's labeling rules.

## 7. Structured Logs per Broker and Client

Logs should answer queries like: "Over the past 10 minutes, which Enterprise events were published to the Audit broker without receiving a confirm or without a consumer creating a task?" Answering that requires **stable, meaningful fields**:

~~~json
{
  "level": "WARN",
  "event": "amqp.publish.confirm_timeout",
  "service": "payment-service",
  "environment": "prod",
  "broker": "audit",
  "vhost": "/audit",
  "clientGroup": "enterprise",
  "eventId": "evt-1385",
  "exchange": "audit.events.x",
  "routingKey": "audit.payment",
  "result": "unknown",
  "traceId": "trace-example"
}
~~~

This is a **recommended log schema**, not an automatic output format of RabbitMQ or Spring AMQP. In many organizations, tenant-scoped logs require access controls and retention policies; never log passwords, access tokens, or full message payloads containing sensitive data.

Distinguish:

- **Broker alias**: which RabbitMQ system is handling the traffic.
- **Business event ID**: stable identifier for retries, idempotency, and reconciliation.
- **Trace ID**: request path across multiple services and messages.
- **AMQP correlation ID**: useful for request–reply; does not automatically replace business IDs.
- **AMQP delivery tag**: meaningful only on one channel, not a system-wide unique ID.

### 7.1. Attaching MDC on the Publisher

SLF4J `MDC` binds contextual fields to the execution thread. Example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersPublisher.class);

    private final RabbitTemplate ordersTemplate;
    private final BrokerOperationMetrics metrics;

    public OrdersPublisher(
            @Qualifier("ordersRabbitTemplate") RabbitTemplate ordersTemplate,
            BrokerOperationMetrics metrics) {
        this.ordersTemplate = ordersTemplate;
        this.metrics = metrics;
    }

    public void publish(String eventId, String jsonBody) {
        try (MDC.MDCCloseable broker =
                     MDC.putCloseable("broker", "orders");
             MDC.MDCCloseable group =
                     MDC.putCloseable("clientGroup", "internal");
             MDC.MDCCloseable event =
                     MDC.putCloseable("eventId", eventId)) {

            metrics.recordPublishRequest("orders", "internal");
            CorrelationData correlation = new CorrelationData(eventId);
            log.info("Publish requested exchange={} routingKey={}",
                    "orders.events.x", "order.created");

            ordersTemplate.convertAndSend(
                    "orders.events.x",
                    "order.created",
                    jsonBody,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation
            );

            correlation.getFuture().whenComplete((confirm, error) -> {
                // Callback may run on another thread without MDC.
                if (error != null || confirm == null) {
                    metrics.recordPublishOutcome("orders", "error");
                    log.warn("Publish outcome unknown broker={} eventId={}",
                            "orders", eventId, error);
                } else if (!confirm.isAck()) {
                    metrics.recordPublishOutcome("orders", "nack");
                    log.warn("Publish NACK broker={} eventId={}",
                            "orders", eventId);
                } else if (correlation.getReturned() != null) {
                    metrics.recordPublishOutcome("orders", "returned");
                    log.warn("Publish returned broker={} eventId={}",
                            "orders", eventId);
                } else {
                    metrics.recordPublishOutcome("orders", "ack");
                    log.info("Publish confirmed broker={} eventId={}",
                            "orders", eventId);
                }
            });
        }
    }
}
~~~

This snippet uses `CorrelationData.getFuture()` per compatible Spring AMQP APIs and requires **publisher confirms/returns** to be enabled as configured earlier. It does not yet include an outbox, timeout timer, or exception branches when `convertAndSend` throws; production code must handle those cases and persist outcomes durably.

Inside the callback, logs explicitly pass `broker`/`eventId` because callbacks can execute on a different thread. An `MDC.put(...)` on an HTTP thread is not guaranteed to propagate into `CompletableFuture` callbacks, scheduled threads, `@Async`, or `@RabbitListener`. Use tracing context propagation or pass required values explicitly as data. `MDC.putCloseable` clears/restores context after each request, preventing leaks across pooled threads.

**Never log `convertAndSend` returning as business success.** It only indicates the client-side API call completed; confirms, returns, and consumer ACKs are separate steps.

### 7.2. Attaching MDC on the Listener

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersLoggedListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersLoggedListener.class);

    @RabbitListener(
        queues = "orders.inbox.q",
        containerFactory = "ordersListenerFactory"
    )
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing messageId");
        }

        try (MDC.MDCCloseable broker =
                     MDC.putCloseable("broker", "orders");
             MDC.MDCCloseable event =
                     MDC.putCloseable("eventId", eventId)) {
            log.info("Message received queue={} routingKey={}",
                    "orders.inbox.q",
                    message.getMessageProperties().getReceivedRoutingKey());

            // Process inside a database transaction, using eventId to dedupe.
            log.info("Listener returned normally");
        }
    }
}
~~~

This listener demonstrates logging and validating `eventId`. If a message lacks a valid ID, the exception must be handled via **bounded retries/DLX/DLQ** or a suitable error handler; setting `defaultRequeueRejected=false` on a queue without a DLX can silently drop the message. Do not run `BrokerConsumers.onOrder` and `OrdersLoggedListener` concurrently on the same queue during testing, as they would compete for messages.

Logging "Listener returned normally" also **does not prove the broker recorded the ACK**, since the listener container sends the ACK according to its configuration after the handler returns.

## 8. Many Clients and the Risk of Exploding Connection/Metric Counts

Not every tenant requires its own `CachingConnectionFactory`:

| Scale and requirements | Commonly considered design | What to control |
| --- | --- | --- |
| Few tenants, strict isolation | Dedicated vhost or cluster and factory per tenant. | Connection/channel count, permissions, RAM, lifecycle. |
| Many tenants sharing a system | Share factories by broker/tier; pass tenant context at the app layer. | Prevent cross-tenant leaks, enforce fairness and rate limits. |
| Tenants demanding high isolation | Dedicated cluster and separate credentials/TLS/network where needed. | Cost, operations, disaster recovery, and SLAs. |

With 100 tenants and 20 app instances each opening a connection per tenant, connection counts already hit thousands before counting separate publisher/listener connections. Each connection and channel consumes broker memory and resources. Measure RabbitMQ limits and growth projections before choosing a design.

When tenants share connections, **the connection name should reflect broker/role/instance**—never cram every customer ID into a single name. Metrics should only tag bounded `client_group` or service tiers; logs/tracing record safe tenant aliases and business event IDs. Never trust a `tenantId` header from an untrusted producer as authentication: the service must verify tenant authority against a trusted source.

## 9. When a Broker Fails: Metrics and Logs Must Guide Safe Recovery

Suppose at 10:00 the Audit broker hits a disk alarm. The dashboard shows:

~~~text
broker=orders: confirm p95 normal; consumers still ACKing.
broker=audit:  publish confirm timeouts rising; connection blocked.
RabbitMQ Audit: node-02 disk_free dropped below disk limit.
Business: audit outbox pending age rising.
~~~

How to respond:

1. Verify the alarm and affected node via RabbitMQ Management, `rabbitmq-diagnostics alarms`, and resource metrics.
2. Throttle or pause the Audit publisher; retain critical messages in a durable outbox. Avoid disrupting Orders if both systems can operate independently.
3. Resolve the root cause of disk/memory exhaustion; never rely on reconnect loops to mask resource alarms.
4. Once the Audit broker recovers, drain the outbox at a rate-limited pace, preserving original `eventId` values on retry because prior publish outcomes may be unknown.
5. Audit consumers must be idempotent; reconcile business data before declaring full recovery.

**Never automatically divert Audit messages onto Orders** just to suppress errors without an explicit fallback architecture. Two brokers may have different purposes, permissions, and consumers.

### 9.1. Distinguishing Types of Evidence

| Evidence | What it tells you | What it does NOT tell you |
| --- | --- | --- |
| `convertAndSend` invoked | The app requested a publish. | Whether the broker stored or routed the message. |
| Publisher confirm ACK | The broker confirmed the publish per confirm semantics. | Whether a consumer has processed it. |
| Publisher return | A mandatory publish could not be routed. | Not all consumer errors produce returns. |
| Message in queue | The message is currently waiting for processing. | Whether the business outcome is complete. |
| Consumer ACK | Delivery was acknowledged per ACK semantics. | Whether all external side effects committed atomically. |
| Outbox/inbox/task records | Provides an end-to-end audit trail for reconciliation. | Does not guarantee an external system applied exactly one side effect without idempotency. |

For end-to-end reliability, combine **transactional outbox, stable eventId, publisher confirms/returns, idempotent inbox, bounded retries, DLQs, and reconciliation**. Connection names and metrics pinpoint where a failure occurred, while business records prove whether work actually completed.

## 10. Common Incident Table

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Expected connection name missing | Connection not yet opened, strategy set too late, or app uses another factory. | Check which factory is active and inspect live connections on the broker. |
| Two brokers show identical connection names | Same naming config, different endpoints. | Check node, vhost, username, and connection address. |
| One factory creates multiple connections | Reconnects, multiple replicas, separate publisher connections, or cache mode. | Inspect lifecycle and factory configuration. |
| Audit queue grows despite logs saying sent to Orders | Wrong template injected or listener/admin points to wrong broker. | Cross-check bean names, host/vhost, and correlated eventId. |
| Metrics lack a `broker` tag | Exporter does not emit that label. | Add cluster labels at scrape layer or in custom app metrics. |
| Time-series count grows rapidly | Putting tenantId/eventId/connection name with sequence in metric tags. | Remove high-cardinality labels and move IDs to logs/traces. |
| Confirm callback logs lose tenant/broker | Callback thread lacks caller's MDC. | Capture context and pass explicitly or use context propagation. |
| Broker A failure stalls entire service | Shared thread pool/transaction/retry/connection not isolated. | Check bulkheads, timeouts, queues, and outbox per broker. |
| Connection named properly, yet publishes miss the queue | Wrong routing or topology missing in target vhost. | Check mandatory returns, exchange–binding–queue, and RabbitAdmin. |

## 11. Hands-on Exercise

**Context:** A Spring Boot service uses an Orders broker and an Audit broker; customers belong to Standard or Enterprise tiers. You need to observe which broker failed, which group is impacted, and which events remain unprocessed.

1. Create two `CachingConnectionFactory` beans with separate host/vhost/credentials, and set `ConnectionNameStrategy` following `service/env/broker/role/instance/sequence`.
2. Create `ordersRabbitTemplate`, `auditRabbitTemplate`, and separate listener factories. Provision exchanges, queues, and bindings on the right brokers; prevent cross-declaration via `RabbitAdmin`.
3. Start the app and publish/consume test messages on each broker. Inspect client-provided connection names, users, and vhosts in the Management UI.
4. Add `app.amqp.publish.requests` and `app.amqp.publish.outcomes` metrics with `broker`, `client_group`, and `result`; verify neither `eventId` nor `customerId` appears in metric tags.
5. Use MDC to log `broker`, `eventId`, `exchange`, and `routingKey` on both publisher and consumer; verify async callbacks explicitly include `broker` and `eventId`.
6. Enable correlated confirms and publisher returns. Send a message with an **unbound routing key** on the Audit broker; observe confirm ACK paired with a returned message.
7. In a test environment, stop the Audit consumer or cleanly disconnect Audit; verify metrics/logs identify `broker=audit` while Orders keeps processing independently.
8. Add an outbox with stable `eventId` and bounded retries; verify consumer idempotency when replaying an old event.
9. Generate many new `eventId` values and confirm metric series count does not grow with `eventId` because `eventId` is never used as a label.

### Self-Check Questions

**Q1.** Are two connections both named `payment-service` guaranteed to belong to the same broker?

**Answer:** No. Names are client-provided and can collide. Check node, endpoint, user, and vhost.

**Q2.** Why shouldn't `customerId` and `eventId` be attached as Prometheus tags in a large SaaS system?

**Answer:** Unbounded distinct values cause extremely high cardinality; use bounded groups for metrics and store detailed IDs in logs/traces and reconciliation tables.

**Q3.** The Audit broker returns a confirm ACK, yet the Audit consumer does not receive the message. Was delivery successful?

**Answer:** Not conclusively. Check publisher returns, mandatory, exchange–binding–queue, consumers, and downstream state. A confirm ACK does not confirm business processing.

**Q4.** Is MDC set on an HTTP thread guaranteed to exist inside a `CompletableFuture` callback?

**Answer:** No. Callbacks may run on another thread; pass required context explicitly or use tracing/context propagation.

**Q5.** When the Audit broker is unavailable, should you automatically use the Orders template to send the same message?

**Answer:** Not without an explicit fallback design. Respect each broker's routing/permissions, persist durably in an outbox, and retry safely with the original `eventId`.

## 12. Key Takeaways

In Spring AMQP with multiple RabbitMQ brokers or clients, **use structured connection names**, configure **ConnectionFactory–RabbitTemplate–listener factory–RabbitAdmin** per broker, and standardize broker aliases across metrics, logs, and tracing. **Metric tags** require low cardinality, whereas **tenantId, eventId, and traceId** belong in access-controlled logs or audit stores. Combine observability with **publisher confirms/returns, consumer ACKs, retries, DLQs, outbox/inbox, and reconciliation** to detect and recover from message-delivery failures. Connection names help pinpoint where traffic goes—they do not replace business-level delivery guarantees.

### References for Version Verification

- [Spring AMQP – Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, naming, and publisher connections.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms, returns, and publishing.
- [Spring AMQP – Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container factories.
- [Spring AMQP – Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): observation/tracing; verify APIs by version.
- [RabbitMQ – Connections](https://www.rabbitmq.com/docs/connections): connection states, properties, and management.
- [RabbitMQ – Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): broker, node, and queue metrics.
