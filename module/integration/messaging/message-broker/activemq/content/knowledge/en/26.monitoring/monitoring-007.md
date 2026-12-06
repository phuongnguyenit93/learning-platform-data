# Monitoring Redelivery, DLQ, Expiry, and Authentication Failures

> **Chapter:** Monitoring  
> **Scope:** Observing message lifecycle events and access failures in Apache ActiveMQ **Artemis** and **Classic**: redeliveries, dead-letter queues (DLQs), message expiration (expiry), and authentication/authorization failures. This guide focuses on broker configuration, metric collection, Java/Spring consumer instrumentation, alerting, and evidence-backed incident handling.

## 1. Four signal groups reflecting four distinct problems

Queue `orders.in` is receiving 800 messages/second. Consumers complete 760 messages/second; a small portion roll back due to Inventory API timeouts. After a few minutes, redeliveries climb, some messages exhaust delivery limits and route to the DLQ. Another batch expires by TTL before consumers reach them. Meanwhile, broker logs show authentication errors because one pod is still using an old secret.

If a dashboard shows only queue depth, operators see backlog growing without knowing whether the cause is slow consumers, retry loops, expired messages, or bad credentials. You must monitor **each lifecycle event group**:

| Group | Meaning | Key signals | Operational question |
|---|---|---|---|
| **Redelivery** | Broker redelivers a message because a prior delivery was not completed/ACKed under active semantics | `JMSRedelivered`, `JMSXDeliveryCount`, rollbacks, delivery attempts | Are consumers hitting transient errors or poison messages? |
| **DLQ** | Messages moved off the main stream after exceeding redelivery limits or manual/policy dead-lettering | DLQ message count, arrival rate, oldest age, source address/queue | Which messages are no longer processed automatically and who owns investigation? |
| **Expiry** | Messages exceeded their time-to-live (TTL/expiration) before processing | Expired count, expiry address/queue, age at expiration | Are SLAs/TTLs too short, or is backlog making events stale? |
| **Authentication / authorization** | Client failed identity verification or lacked permission for an operation | Login failures, permission denials, TLS handshakes, connection churn | Bad credentials, missing roles, wrong endpoint, or expired certs? |

These groups can occur together yet **are not equivalent**:

- Redelivery does not guarantee the message already executed side effects earlier. A consumer might crash right after `receive()` before running business code.
- A DLQ is not an expiry queue. Poison messages still carry business value but failed automatic processing; expired messages passed their processing deadline by contract.
- Authentication failures typically happen before a consumer receives any message; authorization failures can happen after connecting when sending/receiving on a forbidden destination.
- A message absent from a ready queue might be delivering, scheduled for redelivery, in the DLQ, in the expiry queue, or already ACKed; trace its exact state.

```mermaid
flowchart TD
    A["Producer sends message"] --> B["Queue / subscription"]
    B --> C{"Consumer receives and processes"}
    C -->|"Commit / ACK"| D["Acknowledged"]
    C -->|"Rollback / error"| E{"Delivery attempts remaining?"}
    E -->|"Yes"| F["Scheduled redelivery"]
    F --> B
    E -->|"Exhausted"| G["Dead-letter address / DLQ"]
    B -->|"TTL expired"| H["Expiry address / expiry queue"]
    I["Client connects / operates"] --> J{"Authentication + authorization"}
    J -->|"Pass"| B
    J -->|"Fail"| K["Security log / denied operation"]
```

## 2. Define metrics and events before building dashboards

### 2.1. Do not collapse “message count” into a single number

A queue has multiple states:

- **Ready/message count:** messages ready to be delivered.
- **Delivering count:** messages dispatched to consumers by the broker but not yet confirmed complete.
- **Scheduled count:** messages waiting for redelivery timing or scheduled delivery.
- **Acknowledged:** messages confirmed processed per JMS/broker semantics.
- **Expired:** messages past TTL handled according to expiry policy.
- **Killed/dead-lettered:** messages removed from the source queue or moved to DLQ via the corresponding mechanism.

In Artemis, Queue Control/JMX commonly exposes attributes like `MessageCount`, `MessagesAdded`, `MessagesAcknowledged`, `MessagesExpired`, `MessagesKilled`, `DeliveringCount`, `ScheduledCount`, and `ConsumerCount`. Exact names and visibility depend on version, management interface, and exporter. **Never sum counters with different units or scopes** to create a meaningless “total messages.”

| Metric | Type | Scope/meaning |
|---|---|---|
| `MessagesAdded` | Counter | Total messages added to the queue since counter creation/reset |
| `MessagesAcknowledged` | Counter | Total messages ACKed on the queue |
| `MessagesExpired` | Counter | Expired messages processed on the queue |
| `MessagesKilled` | Counter | Messages killed/dead-lettered/removed by broker mechanisms |
| `MessageCount` | Gauge | Messages remaining in the queue as counted by the broker |
| `DeliveringCount` | Gauge | Messages currently being delivered to consumers |
| `ScheduledCount` | Gauge | Messages scheduled, including delayed/redelivery cases depending on mechanism |
| `ConsumerCount` | Gauge | Consumers currently attached to the queue |

Broker counters are usually **cumulative** and can reset on broker restarts, queue recreation, or counter resets. Dashboards must handle resets rather than showing negative deltas as magical message drops. During HA active-node failovers, tag metrics with broker/node identity and failover time.

### 2.2. Redelivery rate requires consumer-side metrics

Not every broker/version exposes a single sufficiently detailed redelivery counter for dashboards. Consumers can capture delivery counts from JMS:

- `JMSRedelivered`: provider flag marking that this message was previously delivered per JMS semantics.
- `JMSXDeliveryCount`: standard JMS property when supported by the provider; typically starts at 1 and increments per delivery attempt.
- `eventId`: application-assigned logical event ID kept stable across publisher retries.
- `JMSMessageID`: provider-assigned ID for a physical send; useful for log correlation, not as an idempotency key.

Consumer-level metric definition:

\[
\text{redelivery ratio} =
\frac{\text{delivery attempts with count}>1}
{\text{total delivery attempts}}
\]

This is a ratio over **delivery attempts within a time window**, not the fraction of unique logical events retried. One message delivered 10 times contributes multiple attempts. To measure duplicated logical events, use a separate inbox/event-ID deduplication counter.

### 2.3. DLQ and expiry need both message counts and message ages

Checking `DLQ message count` alone is not enough:

- A DLQ growing by 1 message/hour whose oldest message has sat for 10 days can be worse than 100 messages arriving from a just-noticed transient outage.
- Rising expiry can stem from down consumers, overly tight TTLs, bad producer timestamps, or prolonged backlogs.
- A sudden DLQ drop could mean successful replay, or an accidental purge or retention cleanup.

Track at least:

| Metric | Meaning |
|---|---|
| `dlq_messages` | Messages currently sitting in each DLQ |
| `dlq_arrivals_total` | Cumulative messages entering DLQ over time |
| `dlq_oldest_age_seconds` | Age of the oldest message in the DLQ |
| `dlq_replay_total` | Messages replayed per runbook |
| `expired_total` | Expired messages per queue/address |
| `expiry_queue_messages` | Messages currently sitting in the expiry destination |
| `message_age_seconds` | Message age when received/observed by consumer |
| `expiry_ratio` | Expired delta over total eligible/processed messages in the same scope |

Message age can be calculated from `JMSTimestamp` or a producer-set `occurredAt` property, with timezone/clock skew and semantics documented clearly. If a producer retries by publishing a new message, its fresh `JMSTimestamp` no longer reflects the original logical event age; keep `occurredAt`/`eventCreatedAt` immutable in payload/properties.

### 2.4. Authentication and authorization must have separate metrics

| Failure type | Examples | Where observed |
|---|---|---|
| Authentication | Wrong username/password, disabled user, SASL mechanism mismatch | Broker security logs, client connection/auth errors |
| Authorization | Logged in, yet missing `send`, `consume`, `browse`, `manage`, or destination-create rights | Broker security logs, JMS exceptions on operations |
| TLS | Expired cert, untrusted CA, hostname mismatch, incompatible protocol/cipher | Broker/client TLS handshake logs, certificate monitoring |
| Endpoint/protocol | Client speaking OpenWire to an Artemis Core acceptor or vice versa, wrong host/port | Connection failure/handshake errors |
| Credential rotation | One group of pods using old secret, another using new secret | Failure rate by app instance/secret version (never log secret values) |

**Login failure ≠ permission denied.** When a client connects fine yet sends to `payments.commands` are rejected, changing the password will not fix it; inspect the principal's ACL/role on that exact address/queue.

## 3. Artemis: configuring redelivery, DLQ, and expiry

### 3.1. Provision source, DLQ, and expiry queues

Example elements added to the **existing** `<addresses>` block in `broker.xml`. This is an ANYCAST lab configuration:

```xml
<address name="orders.in">
    <anycast>
        <queue name="orders.in"/>
    </anycast>
</address>
<address name="DLQ">
    <anycast>
        <queue name="DLQ"/>
    </anycast>
</address>
<address name="ExpiryQueue">
    <anycast>
        <queue name="ExpiryQueue"/>
    </anycast>
</address>
```

DLQ and expiry queues must have proper bindings; declaring `dead-letter-address`/`expiry-address` without a matching destination and routing type can leave operators unable to find routed messages where expected. In production, consider per-domain or per-source DLQs instead of one shared queue for all data types.

### 3.2. Address settings for retries and expiry

Insert into existing `<address-settings>`:

```xml
<address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <expiry-address>ExpiryQueue</expiry-address>

    <max-delivery-attempts>6</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
    <redelivery-collision-avoidance-factor>0.15</redelivery-collision-avoidance-factor>
</address-setting>
```

Meaning:

- `match="orders.#"` applies to addresses matching the Artemis wildcard pattern.
- `dead-letter-address` is the target address when messages are dead-lettered after exhausting delivery attempts per policy or via admin action.
- `expiry-address` is the target address for expired messages.
- `max-delivery-attempts` limits total delivery attempts; do not confuse with retry count **after** the first attempt. Verify actual counts and delivery-count behavior on your broker/client version.
- `redelivery-delay`, `redelivery-delay-multiplier`, and `max-redelivery-delay` create capped exponential backoff.
- `redelivery-collision-avoidance-factor` adds jitter so multiple failed messages do not return simultaneously.

With these settings, nominal delays are 2s, 4s, 8s, 16s, then capped at 30s; real timings vary with jitter, scheduling, and broker load. Never rely on these delays as millisecond-exact SLA timers.

### 3.3. Producer TTL and expiry policy

In JMS, a producer can set TTL:

```java
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.setTimeToLive(60_000L); // 60 seconds
producer.send(message);
```

`timeToLive` is measured from send time per provider/JMS semantics; the broker stores an expiration timestamp. When a message expires before consumption, Artemis routes it to `expiry-address` if configured; otherwise it follows the broker's expiry discard behavior.

You can use `expiry-delay` in address settings to assign expiration to messages lacking a producer TTL, but that is a **stream-wide policy decision**; do not force a uniform TTL when business events carry different deadlines. Parameters like `min-expiry-delay`/`max-expiry-delay` depend on version; add them only after checking docs/runtime for your version.

**Expiry is not a DLQ:** expired messages generally should not be replayed like ordinary poison messages. If audit trails are required, preserve event IDs, source addresses, original timestamps, and expiration reasons for reconciliation; replay only when business owners confirm data remains valid.

### 3.4. Metadata for tracing messages in DLQ/expiry

Artemis commonly attaches source properties to dead-lettered messages, such as:

- `_AMQ_ORIG_ADDRESS`
- `_AMQ_ORIG_QUEUE`
- `_AMQ_ORIG_MESSAGE_ID`
- `_AMQ_ORIG_ROUTING_TYPE`

These properties are helpful for identifying where a message originated. They are broker-specific metadata; never substitute them for application `eventId`, `orderId`, or `sagaId`. During replay, preserve the **logical event ID** and write an audit record noting operator, reason, source/destination, and timestamp.

## 4. Instrumenting consumers: measuring deliveries, errors, and message age

### 4.1. Which fields should consumers log?

A useful delivery log for investigations should include:

- `destination`, `consumerGroup`, or logical consumer name.
- `eventId`/`correlationId` to cross-reference publisher, inbox, and business records.
- `JMSMessageID` to locate the physical message in broker logs if needed.
- `JMSRedelivered` and `JMSXDeliveryCount` when supported by the provider.
- `JMSTimestamp` and `eventCreatedAt` to compute event age.
- `outcome`: `processed`, `duplicate`, `rolled_back`, `invalid`, `expired` (use clear, well-defined labels).
- Classified exception class/type; never log sensitive payloads or credentials.

Never put `eventId`, `orderId`, username, raw exception message, or `JMSMessageID` into **metric labels**. They have very high cardinality; keep them in structured logs or controlled trace attributes.

### 4.2. Spring Boot project and full consumer instrumentation

Required dependencies in a Spring Boot 3.x project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

These dependencies assume a `pom.xml` with the matching Spring Boot BOM/parent. Example configuration:

```yaml
spring:
  artemis:
    mode: native
    broker-url: ${ARTEMIS_URL:tcp://localhost:61616}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
  jms:
    listener:
      auto-startup: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Create `MonitoredOrdersConsumer.java`:

```java
package lab.monitoring;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

import java.util.concurrent.TimeUnit;

@Component
public class MonitoredOrdersConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(MonitoredOrdersConsumer.class);

    private final Counter deliveries;
    private final Counter redeliveries;
    private final Counter missingTimestamp;
    private final Timer processing;
    private final Timer messageAge;

    public MonitoredOrdersConsumer(MeterRegistry registry) {
        this.deliveries = Counter.builder("jms.consumer.deliveries")
                .description("Total JMS delivery attempts observed")
                .tag("destination", "orders.in")
                .register(registry);
        this.redeliveries = Counter.builder("jms.consumer.redeliveries")
                .description("JMS delivery attempts marked as redelivered")
                .tag("destination", "orders.in")
                .register(registry);
        this.missingTimestamp = Counter.builder(
                "jms.consumer.invalid_event_timestamp")
                .tag("destination", "orders.in")
                .register(registry);
        this.processing = Timer.builder("jms.consumer.processing")
                .description("Business processing duration")
                .tag("destination", "orders.in")
                .register(registry);
        this.messageAge = Timer.builder("jms.consumer.message.age")
                .description("Age of event when consumed")
                .tag("destination", "orders.in")
                .register(registry);
    }

    @JmsListener(destination = "orders.in")
    public void onMessage(Message message) throws JMSException {
        deliveries.increment();

        boolean redelivered = message.getJMSRedelivered();
        int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                ? message.getIntProperty("JMSXDeliveryCount") : -1;
        if (redelivered || deliveryCount > 1) {
            redeliveries.increment();
        }

        String eventId = message.getStringProperty("eventId");
        log.info(
            "JMS_DELIVERY destination=orders.in eventId={} messageId={} " +
            "redelivered={} deliveryCount={}",
            eventId, message.getJMSMessageID(), redelivered, deliveryCount);

        long started = System.nanoTime();
        try {
            processBusinessMessage(message);
        } finally {
            processing.record(
                    System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }

        if (message.propertyExists("eventCreatedAt")) {
            long createdAt = message.getLongProperty("eventCreatedAt");
            long ageMillis = Math.max(
                    0L, System.currentTimeMillis() - createdAt);
            messageAge.record(ageMillis, TimeUnit.MILLISECONDS);
        } else {
            missingTimestamp.increment();
        }
    }

    private void processBusinessMessage(Message message)
            throws JMSException {
        // Production delegates to an idempotent service/inbox transaction.
        String eventId = message.getStringProperty("eventId");
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
    }
}
```

`/actuator/prometheus` exports application metrics via Micrometer. It does not automatically turn Artemis queue JMX attributes into Prometheus metrics; broker metrics must be collected separately via JMX Exporter, the Artemis metrics plugin, or your deployed monitoring stack.

For the listener to roll back delivery when the handler throws an exception, configure the container factory to use JMS transacted sessions:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class JmsMonitoringConfig {
    @Bean(name = "jmsListenerContainerFactory")
    DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {
        var factory = new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("2-8");
        return factory;
    }
}
```

Exceptions must propagate out of the listener method so the container rolls back. If your code catches, logs, and returns, the listener may commit the transaction and ACK the message, preventing expected redelivery metrics from increasing. Secure Prometheus/Actuator endpoints with authentication/network policies; never expose metrics or broker management to the public Internet.

### 4.3. Reading counters and calculating redelivery ratio

The consumer class in section 4.2 increments `jms.consumer.deliveries` on every delivery and `jms.consumer.redeliveries` when the provider marks the message as previously delivered. Over a time window:

\[
\text{redelivery ratio} =
\frac{\Delta \text{redeliveries}}
{\max(\Delta \text{deliveries}, 1)}
\]

This ratio is based on **delivery attempts**, not unique duplicated logical events. One event delivered 10 times contributes 10 attempts. To count logical duplicate event IDs, increment a separate counter when the inbox detects a duplicate; never put event IDs in labels.

Timer `jms.consumer.processing` measures handler execution duration. Timer `jms.consumer.message.age` measures event age at consumption using producer-written `eventCreatedAt`. Record age only when the property exists and follows the UTC epoch milliseconds convention; when missing/invalid, increment `jms.consumer.invalid_event_timestamp`. Processing exceptions must still escape the listener so container transactions roll back when needed.

### 4.4. Handling duplicates is still a successful outcome

With a consumer using a transactional inbox:

1. Receive message and extract `eventId`.
2. Inside one DB transaction, run `INSERT inbox ... ON CONFLICT DO NOTHING`.
3. If a new row is inserted, execute the side effect and commit; if already present, skip the side effect.
4. Only after the DB transaction commits does the listener return so the JMS transaction commits/ACKs.

Log/record `outcome=duplicate` to track ongoing redeliveries/replays, without incrementing business failure counters for safely deduplicated messages. If duplicates spike unexpectedly, investigate publisher retries, ACK ambiguity, or HA event replays.

## 5. DLQ: tracking backlog, origin, and resolution lifecycle

### 5.1. A DLQ is an investigation queue, not a trash can

Messages entering the DLQ should be classified:

| Category | Example | Action |
|---|---|---|
| Poison payload | Invalid JSON/schema, missing required field | Safely capture sample, fix producer/consumer contract, then replay selectively |
| Business invariant | Order already canceled, reservation missing | Verify business state; may require compensation instead of replay |
| Dependency outage exceeding retry budget | Prolonged DB/downstream outage | Confirm dependency recovered, then replay with rate limiting |
| Authorization/configuration | Consumer missing permissions or wrong secret | Fix ACL/secret first; replay once consumers can process |
| Version incompatibility | Producer sending schema version unsupported by consumer | Deploy compatible code or transform messages under an audited procedure |

DLQ growth is not always a code bug. If all consumers fail authentication, messages accumulate on the source queue; if consumers connect yet roll back continuously, messages redeliver and land in the DLQ. Correlate security failures, consumer counts, delivery counts, and DLQ arrivals over time.

### 5.2. Controlled replay procedure

1. Browse the DLQ to extract source metadata, event IDs, schema versions, and dead-letter reasons; do not ACK/delete while merely investigating.
2. Identify the source address/queue and message owner.
3. Check the inbox/business DB to verify whether side effects already committed. Especially after a crash between DB commit and JMS ACK, the message may already be processed even though it appears for replay/redelivery.
4. Fix the root cause (code, schema, permissions, dependency) and test on a copy/small subset.
5. Replay preserving the logical `eventId`/`commandId`; audit who replayed, when, from where to where, reason, and batch ID.
6. Rate-limit replay, monitor redelivery/DLQ/expiry/consumer latency, and halt if errors climb again.
7. Clean up DLQ messages only after business outcomes are reconciled and retention allows.

**Never schedule automatic blind replays of the entire DLQ** without fixing the root cause. Poison messages will simply re-enter the source queue, burn through the retry budget, and return to the DLQ—creating a management loop without resolving the incident.

### 5.3. Metrics to set up for DLQs

| Metric | Suggested alert | Interpretation |
|---|---|---|
| DLQ current count | `> 0` for financial/order flows, or above domain threshold | Messages awaiting owner triage |
| DLQ arrival rate | Sudden spike over 5 minutes | A deployment/dependency may be causing consumer rollbacks |
| DLQ oldest age | Exceeds DLQ triage SLA | Investigation backlog is stalling |
| DLQ replay rate | Replay exceeds approved rate limit | Risk of overload or duplicate side effects |
| DLQ source distribution | One source queue accounts for most arrivals | Pinpoint failing consumer/service |

Alert per **queue/domain**, not just on one global DLQ. If multiple domains share a DLQ, keep `_AMQ_ORIG_ADDRESS`/`_AMQ_ORIG_QUEUE` and event metadata for classification; dashboards must break down message origins.

## 6. Expiry: measuring expired messages and why they expired

### 6.1. Rising expiry can signal broken SLAs

A message has a 60-second TTL, yet queue backlog delays delivery until 90 seconds. The broker expires the message; consumers never see it in the ready queue. This may be intended contract behavior (stale event no longer useful) or a capacity incident requiring action.

Questions to ask:

- Is TTL set per event type by producers or using a global default?
- Must the event still be processed even if late (e.g., settlement/audit), or is discarding allowed?
- Is `eventCreatedAt` skewed across producer clocks?
- Did backlog grow due to consumer throughput, broker paging, outages, or consumer authorization?
- Is an expiry address actually receiving messages with proper retention and ownership?

### 6.2. Separate expiry from DLQ on dashboards

Never lump `Expired` and `DeadLettered` into `Failed`:

- **Expired:** passed its deadline/TTL; may no longer have processing value.
- **Dead-lettered:** failed processing after retry policy or moved administratively; may still need fixing and replay.

If no expiry address is configured, expired messages may be discarded per broker behavior; thus both `MessagesExpired` counters and app-side event counts must be watched. Never assume an expiry queue exists solely because producers set TTLs.

### 6.3. Example TTL from a business deadline

Producers can compute TTL from remaining deadline:

```java
long remainingMillis =
        Math.max(0L, Duration.between(Instant.now(), deadline).toMillis());
producer.setTimeToLive(remainingMillis);
producer.send(message);
```

If `remainingMillis == 0`, the app should make an explicit choice: reject publishing, record expired/pending-review state, or emit an event with different semantics. Never send with TTL 0 without understanding JMS semantics: **TTL 0 typically means no expiration**, not “expire immediately.”

For events requiring an audit trail, you can let the message expire off the hot processing path while retaining an outbox/audit record in the DB. Never rely on the expiry queue as a long-term audit archive.

## 7. Authentication and authorization: monitoring from connection to operation

### 7.1. Enable security and scope permissions per address

In Artemis, enable security and manage users/roles through an appropriate realm/config mechanism. Example `<security-settings>` in `broker.xml`:

Inside `<core>`, verify `<security-enabled>true</security-enabled>` is enabled. Security settings only map roles/permissions; they do not create users or assign secrets.

```xml
<security-setting match="orders.#">
    <permission type="send" roles="order-producer"/>
    <permission type="consume" roles="order-consumer"/>
    <permission type="browse" roles="ops-monitor"/>
    <permission type="manage" roles="ops-admin"/>
</security-setting>
```

This illustrates permissions by address pattern. In real deployments:

- Create roles and assign users via your chosen user store/JAAS/LDAP/identity provider; never put production passwords in `broker.xml`.
- Producers need only `send` on relevant addresses; consumers need only `consume`; monitors get needed browse/metrics-read rights; only admins get `manage`.
- If apps require durable subscriptions or dynamic queue creation, grant exact `createDurableQueue`/`createNonDurableQueue` and delete permissions as needed. Better yet, pre-provision destinations and avoid broad create/delete rights.
- Use specific patterns for `payments.#`, `inventory.#`, and `orders.#`; never use `match="#"` with broad permissions for all application users.
- Verify wildcard matching and effective security settings on your running broker version.

### 7.2. Authentication failures vs. authorization denials

| Step | Failure | Example |
|---|---|---|
| TLS handshake | Client cannot establish TLS channel | Invalid CA/hostname/certificate |
| SASL/login | Broker rejects identity | Wrong user/password, disabled user, mechanism mismatch |
| Connection/session | Authenticated client fails session/resource creation | Broker forbids resource creation or incompatible protocol |
| Send | Missing send permission on address | Role lacks `send` |
| Consume | Missing consume permission on queue | Role lacks `consume` |
| Browse/manage | Missing monitoring/admin permission | Role lacks `browse`/`manage` |

Some providers report errors only when a specific operation executes. Therefore, a health check that merely opens a connection may **miss missing consume permissions**; test role permissions on a lab destination or via broker management.

### 7.3. Secret rotation without simultaneous outages

Safe rotation procedure:

1. Create the new credential/secret version and assign proper roles first.
2. Deploy a small canary group of consumers with the new secret; verify authentication success and consumer count.
3. Roll out across remaining instances; watch login/permission-denied rates and reconnect churn.
4. Revoke the old secret once no clients still use it.
5. Never log secret values, tokens, URIs containing passwords, or full environment variables.

If the new secret connects yet `send`/`consume` fails, check role mappings and address patterns; never roll back a secret simply to mask an ACL error. When TLS certificates change, verify truststores, hostnames, and chains before switching all clients.

## 8. Collecting metrics from Artemis: queue controls, JMX, and exporters

### 8.1. Choose the right metric sources

Artemis offers management API/JMX access for broker, addresses, and queues. Monitoring systems can collect queue control attributes such as:

| Management attribute | Dashboard usage |
|---|---|
| `MessageCount` | Current backlog per queue |
| `MessagesAdded` | Ingress message rate |
| `MessagesAcknowledged` | Successful processing/ACK rate |
| `MessagesExpired` | Expiration rate |
| `MessagesKilled` | Messages killed/dead-lettered/removed per broker semantics |
| `DeliveringCount` | In-flight messages |
| `ScheduledCount` | Messages awaiting scheduled/redelivery delivery |
| `ConsumerCount` | Currently attached consumers |

Available collection paths:

1. **Artemis management console/JMX:** inspect by broker, address, and queue, viewing attributes/operations.
2. **JMX exporter:** scrape MBeans from the broker or a secured management endpoint; verify MBean/attribute mappings after broker upgrades.
3. **Artemis metrics plugin/Prometheus integration:** when supported by your version and deployment, configure the exporter per version docs.
4. **Application Micrometer:** measure delivery attempts, redeliveries, processing latency, event age, and business outcomes in consumers.

**Do not confuse Spring Boot `/actuator/prometheus` with broker metrics.** That endpoint exports only registered/bound application metrics. To observe `MessagesExpired` or `DeliveringCount`, scrape broker management/JMX or the broker metrics plugin.

### 8.2. Expose counters and gauges properly on dashboards

- For cumulative counters, use windowed rates/deltas; handle resets on broker restart or queue recreation.
- For gauges, use current values; never take `rate()` of a gauge as if it were a counter.
- Attach bounded-cardinality labels like `broker`, `address`, `queue`, `routing_type`, and `environment`.
- Never attach `eventId`, `JMSMessageID`, username, arbitrary client IP, or exception text as metric labels.
- In HA, record node/role so dashboards identify the active primary and do not double-count both primary and backup when exporters scrape both.

Suggested dashboard panels:

| Panel | Charts | Purpose |
|---|---|---|
| Queue flow | `rate(MessagesAdded)` and `rate(MessagesAcknowledged)` | Identify whether ingress exceeds throughput |
| Queue state | `MessageCount`, `DeliveringCount`, `ScheduledCount` | Separate ready/in-flight/scheduled |
| Redelivery | `rate(jms.consumer.redeliveries)` and redelivery ratio | Detect rollback loops |
| DLQ | Count, arrivals, oldest age by source | Find messages needing triage |
| Expiry | Expired rate, expiry queue count, event age | Spot misaligned SLAs/TTLs |
| Security | Authentication failures, authorization denials, TLS errors | Catch secret/ACL/certificate issues |
| Runtime | Consumer count, processing p95/p99, reconnects | Assess consumer and broker stability |

### 8.3. Application-layer PromQL examples

Prometheus metric names emitted by Micrometer typically append `_total` to Counters; verify exact names at `/actuator/prometheus`.

```promql
# Redelivery ratio over 5 minutes.
sum(rate(jms_consumer_redeliveries_total[5m]))
/
clamp_min(sum(rate(jms_consumer_deliveries_total[5m])), 1e-9)

# Total redelivery attempts per destination.
sum by (destination) (
  increase(jms_consumer_redeliveries_total[15m])
)

# Processing p95 if Timer is exported as a histogram.
histogram_quantile(
  0.95,
  sum by (le, destination) (
    rate(jms_consumer_processing_seconds_bucket[5m])
  )
)
```

Metric names here follow the **naming convention of the declared Counters/Timers**, not Artemis defaults. Verify scrape output and adjust. `clamp_min` prevents division by zero, though near-zero denominators yield noisy ratios; pair alerts with a minimum traffic threshold.

### 8.4. Alerting by threshold and rate of change

Example rule logic (tune thresholds to your system's SLAs):

| Alert | Suggested condition | Severity |
|---|---|---|
| `OrdersRedeliveryHigh` | Redelivery ratio > 5% for 10 minutes **and** delivery rate above minimum traffic | Warning |
| `OrdersRedeliveryCritical` | Redelivery ratio > 25% continuously for 5 minutes, ACK throughput dropping | Critical |
| `OrdersDLQNotEmpty` | Orders DLQ receives new messages | Warning/Critical per domain |
| `OrdersDLQOldestTooOld` | DLQ message age exceeds triage SLA | Critical |
| `OrdersExpirySpike` | Expired rate exceeds baseline while event age/backlog rises | Warning |
| `BrokerAuthFailures` | Login/permission failures exceed baseline or span multiple instances | Warning/Critical |
| `ConsumerMissing` | Consumer count = 0 while queue has backlog | Critical |
| `BrokerDiskPressure` | Paging/storage disk usage nears quota/volume limit | Critical |

Never alert on redelivery ratio alone without a traffic floor: one message retrying twice during a very quiet hour yields a 50% ratio without indicating an outage. Combine **absolute counts, rates, ages, business impact, and sustained duration**.

## 9. Classic: monitoring redelivery, DLQ, and expiry with its own mechanisms

ActiveMQ Classic uses different client/broker mechanisms than Artemis. Redelivery is commonly configured on the JMS client via `RedeliveryPolicy`; poison messages follow the broker's dead-letter strategy. Never apply Artemis's `address-setting`, `dead-letter-address`, or JMX queue attributes directly to Classic.

### 9.1. Classic Dead Letter Strategy example

Fragment inside `destinationPolicy` in an existing `activemq.xml`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

With an individual dead-letter strategy, messages from `orders.in` typically route to a prefixed DLQ like `DLQ.orders.in` per configuration. Provision and authorize these queues properly; do not assume every message lands in `ActiveMQ.DLQ` once an individual strategy is enabled.

### 9.2. Client RedeliveryPolicy

Classic JMS client example:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(2000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(30000L);
policy.setMaximumRedeliveries(5);
policy.setUseCollisionAvoidance(true);
policy.setCollisionAvoidancePercent((short) 15);
```

`maximumRedeliveries` is the number of **redeliveries** in Classic's client policy; do not copy Artemis's `max-delivery-attempts` value without adjusting for how attempts are counted. Once exhausted, the client/provider sends a poison acknowledgment so the broker dead-letters the message per strategy.

### 9.3. Classic expired messages and DLQ

Classic handles expired messages according to broker policies and dead-letter strategies; `processExpired` controls whether expired messages go to the DLQ. Decide explicitly:

- If expired events carry no remaining value, avoid mixing them with poison messages meant for replay.
- If expired events require auditing, configure a dedicated destination/retention workflow.
- Monitor expired counts and DLQ arrivals via Classic JMX/management or a Classic-compatible exporter.

**Do not assume** `processExpired` has identical semantics to Artemis `expiry-address`. Verify exact syntax, defaults, and behavior for your Classic version.

### 9.4. Classic JMX and authorization

Classic exposes queue/topic JMX attributes such as enqueue/dequeue/dispatch counts, queue size, in-flight count, expired count, consumer/producer counts, and enqueue time. Verify MBean/attribute names on your exact version and JMX config; when exporting to Prometheus, avoid double-counting across broker replicas.

Example Classic authorization fragment (placed in the broker's authorization plugin/map):

```xml
<authorizationEntry queue="orders.>"
    read="order-consumer"
    write="order-producer"
    admin="ops-admin"/>
```

Classic's `read`/`write`/`admin` rights are not Artemis's `consume`/`send`/`manage` permissions. Configure the authentication plugin/JAAS/LDAP and authorization map properly; broker logs distinguish invalid users from authenticated users lacking permissions.

## 10. Runbook: handling redeliveries, DLQ, expiry, and auth failures

### 10.1. When redeliveries spike

1. Identify source queue/address, consumer group, event type, and start time; correlate with recent releases/deployments.
2. Compare redelivery attempts against total deliveries, ACK throughput, processing p95/p99, rollback rate, and downstream errors.
3. Sample representative event IDs and inspect delivery counts, exception classes, inbox DB rows, and business side effects.
4. Classify failures as transient (timeouts/503s), permanent (invalid schema), authorization/configuration, or business invariant violations.
5. During widespread outages, pause/throttle consumers cleanly or cap concurrency; do not let all replicas hammer retries simultaneously.
6. Verify which backoff/max-attempts/DLQ policy actually applies to that address/queue.
7. After the dependency/code recovers, ramp consumers back up gradually while watching backlog age, redelivery ratio, and DLQ arrivals.

### 10.2. When new messages hit the DLQ

1. Record DLQ count/arrival rate/oldest age and origins `_AMQ_ORIG_ADDRESS`, `_AMQ_ORIG_QUEUE` (Artemis) or equivalent metadata (Classic).
2. Browse selectively without ACKing/purging during investigation.
3. Use event IDs to look up logs/traces, inbox rows, database state, and the last processing attempt.
4. Determine whether the message failed from a poison payload, dependency outage, auth issue, business rejection, or schema mismatch.
5. Fix the root cause; replay a single message or small batch under rate limits while keeping the logical event ID.
6. Reconcile replayed events against committed side effects; never declare success simply because the DLQ shrank.

### 10.3. When expiry rises

1. Check TTLs by event type, `eventCreatedAt`, `JMSTimestamp`, clock skew, and backlog age.
2. Inspect consumer count/throughput, scheduled deliveries, paging/disk, and outage windows.
3. Separate events that genuinely expired from events requiring audit/settlement.
4. If TTL is too short, fix the producer/contract deadline thoughtfully; never raise TTLs across the board to mask backlogs.
5. If consumer capacity is too low, fix throughput/scaling or throttle ingress; raising TTL alone only delays expiration.
6. Retain audit/expiry records per retention policy; replay expired events only when the domain owner confirms validity.

### 10.4. When authentication/authorization failures rise

1. Classify TLS handshakes, SASL/logins, permission denials, and protocol/endpoint mismatches.
2. Group by app, pod, broker node, credential version, and destination; never log passwords/tokens.
3. Inspect secret rotations, role memberships, wildcard security matches, connectors/acceptors, truststores, and cert expirations.
4. Test with a client using the **application's actual principal**, not an admin account that masks ACL errors.
5. Roll out fixes per instance group; watch login successes, consumer counts, and denied operations.
6. Never grant broad `manage` or destination create/delete permissions to work around missing `consume`/`send` rights.

## 11. Lab: observing all four event types

The lab uses an Artemis instance with queues `orders.in`, `DLQ`, `ExpiryQueue`, the policies from section 3, and a Spring Boot 3 app running the transacted consumer from section 4. Use synthetic data only; never run against a production broker.

### 11.1. Testing redelivery and DLQ

Create a message with an `eventId` property and a failure-trigger payload/property:

```java
TextMessage message = session.createTextMessage("LAB_POISON");
message.setStringProperty("eventId", UUID.randomUUID().toString());
message.setBooleanProperty("forceFailure", true);
producer.send(message);
```

In the lab listener, throw an exception when `forceFailure=true`:

```java
if (message.getBooleanProperty("forceFailure")) {
    throw new IllegalStateException("LAB poison message");
}
```

With `sessionTransacted=true` on the listener container, an exception escaping the method rolls back the JMS session. Observe:

- Consumer logs: `JMSRedelivered`, `JMSXDeliveryCount`, `eventId`.
- Broker queue control: `DeliveringCount`, `ScheduledCount`, `MessagesAcknowledged`.
- After exhausting delivery attempts: DLQ `MessageCount`/`MessagesAdded` increases, with source address/queue metadata preserved.
- The consumer must not swallow the exception and return, otherwise the container may ACK the message and no redelivery will occur.

### 11.2. Testing expiry

Send a persistent message with a short TTL:

```java
TextMessage expiring = session.createTextMessage("LAB_EXPIRES");
expiring.setStringProperty("eventId", UUID.randomUUID().toString());
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.setTimeToLive(2_000L);
producer.send(expiring);
```

Pause the lab consumer longer than the TTL, then inspect `ExpiryQueue`/`MessagesExpired`. If a consumer receives the message before expiration, the test did not prove expiry; ensure consumers are stopped and no other instance is reading the queue.

### 11.3. Testing authentication and authorization

Create two lab principals:

- `orders-publisher`: allowed only `send` on `orders.in`.
- `orders-consumer`: allowed only `consume` on `orders.in`.

Test:

1. Wrong password → authentication failure.
2. `orders-publisher` opens producer and sends → succeeds.
3. `orders-publisher` attempts consume → authorization denial.
4. `orders-consumer` opens consumer → succeeds.
5. `orders-consumer` attempts send → authorization denial.

Record broker security logs and client exception classes; never use an admin role for testing, as excessive privileges hide ACL bugs.

### 11.4. Expected results table

| Test | Expected counters/logs | Final state |
|---|---|---|
| Poison message rollback | Deliveries rise, redelivery attempts rise, ACKs do not rise correspondingly | Message lands in DLQ after budget |
| Message TTL expires | `MessagesExpired` rises, expiry destination receives message if configured | Gone from source ready queue |
| Wrong password | Broker logs authentication failure, client gets connection error | No active consumer/session |
| Valid login, missing `consume` | Authentication succeeds, operation rejected | No valid consumer opened |
| Controlled DLQ replay | DLQ drops, source/consumer activity rises, inbox dedup observed | Business side effect occurs once |

**Do not require exact 1:1 equality between counter numbers and sent messages in every scenario.** Transaction batching, concurrent consumers, counter resets, pre-delivery expiration, and broker management semantics can affect counts. Cross-check using event IDs and queue/inbox state.

## 12. Anti-patterns in monitoring and operations

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Watching only queue ready count | Misses scheduled, delivering, DLQ, and expiry | Combine queue controls, DLQ/expiry metrics, and consumer logs |
| Merging DLQ with expiry | Replays expired messages or misses poison ones | Separate destinations, counters, retention, and owners |
| Treating `JMSRedelivered` as an idempotency key | Producer resending the same event creates a new physical message | Use stable `eventId` and inbox/business unique keys |
| Logging only exception messages | Lacks correlation and risks leaking payloads/secrets | Log exception class, event ID, destination, and sanitized trace ID |
| Putting event IDs in Prometheus labels | Per-message cardinality explosion overloads metrics backend | Keep IDs in logs/traces; use only domain/destination/outcome labels |
| Replaying the entire DLQ right after deploy | Triggers retry storms and duplicate side effects | Replay small batches, rate-limit, check inbox first |
| Increasing max delivery attempts to shrink DLQ | Prolongs poison loops without fixing root causes | Classify errors, set proper backoff/caps and budgets |
| Increasing TTL so expiry stops climbing | Hides backlogs and violates event age SLAs | Fix throughput/consumer outages or deadline contracts |
| Using an admin account for health checks | Hides missing permissions on real principals | Test with least-privilege service identities |
| Writing passwords/tokens into security logs | Credential exposure, widens incident blast radius | Log username/role/secret version, never secret values |
| Treating HTTP health UP as broker OK | Fails to verify destinations/ACLs/consumers | Track dependency health and queue consumer metrics |
| Summing primary and backup metrics | Double-counts or skews rates | Label broker role/node; aggregate only active owners |

## 13. Exercises and completion criteria

**Exercise 1 — Redelivery ratio:** Send one message, intentionally roll back three times, then commit on the next attempt. Record `JMSXDeliveryCount`, `JMSRedelivered`, total deliveries, and redeliveries. Explain why attempt-based ratio differs from unique duplicated logical events.

**Exercise 2 — DLQ origin:** Configure two source queues sharing one DLQ. Send a poison message to each queue, browse the DLQ, and classify by `_AMQ_ORIG_ADDRESS`/`_AMQ_ORIG_QUEUE`. Design a per-source DLQ dashboard.

**Exercise 3 — Expiry:** Send two events to the same queue with different TTLs; intentionally slow down consumers. Compare `MessagesExpired`, expiry queue count, `eventCreatedAt`, and backlog age. Explain when raising TTL is the wrong fix.

**Exercise 4 — Authentication vs. authorization:** Test a user with a wrong password, a send-only user, and a consume-only user. Compare broker security logs and client exceptions. Why does a successful connection not prove consume permission?

**Exercise 5 — Secret rotation:** Rotate credentials on one replica first, observe login failures and consumer counts, then roll out to the rest. Build an alert without logging secrets.

**Exercise 6 — Classic vs. Artemis:** Configure Classic individual DLQs and `RedeliveryPolicy`; compare `maximumRedeliveries` with Artemis `max-delivery-attempts`. Test expiry behavior and JMX metrics on both brokers.

**Exercise 7 — Production-style dashboard:** Build panels for queue flow, scheduled/delivering, redelivery ratio, DLQ oldest age, expiry rate, auth failures, consumer count, and disk/paging pressure. Configure alerts with minimum traffic floors and sustained durations.

### Acceptance checklist

- [ ] Distinguish redelivery, dead-lettering, expiry, authentication, and authorization.
- [ ] Read queue metrics `MessageCount`, `MessagesAdded`, `MessagesAcknowledged`, `MessagesExpired`, `DeliveringCount`, `ScheduledCount`, `ConsumerCount`.
- [ ] Instrument consumers with `JMSRedelivered`, `JMSXDeliveryCount`, `eventId`, and processing/message-age metrics.
- [ ] Configure Artemis `dead-letter-address`, `expiry-address`, delivery attempts, and backoff; verify DLQ/expiry bindings exist.
- [ ] Replay DLQ batches with auditing, preserving logical event IDs and checking inbox/business state.
- [ ] Measure expiry separately, comparing TTL against event age and SLAs.
- [ ] Distinguish login failures, permission denials, TLS errors, and protocol mismatches; verify with real principals.
- [ ] Keep high-cardinality IDs and sensitive secrets out of metric labels and logs.
- [ ] Understand differences between Artemis address settings and Classic `RedeliveryPolicy`/dead-letter strategies.

**Conclusion:** Reliable messaging monitoring requires connecting **broker counters, consumer delivery metadata, DLQ/expiry backlogs, and security logs**. Redelivery indicates deliveries did not finish, DLQs isolate messages needing investigation, expiry reflects elapsed deadlines, and authentication/authorization reveals whether clients can enter the broker and perform allowed actions. When all four signal groups are measured separately, correlated via event IDs, and handled with runbooks, operations teams can pinpoint root causes instead of just staring at queue depth and restarting consumers.
