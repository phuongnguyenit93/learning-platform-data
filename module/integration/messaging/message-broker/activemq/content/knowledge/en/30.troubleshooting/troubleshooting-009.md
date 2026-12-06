# DLQ Growth Due to Converter, Schema, Permissions, or Business Logic Failures

> **Chapter:** Troubleshooting  
> **Scope:** Apache ActiveMQ Classic and Artemis, Java/JMS applications, Spring JMS, and DLQ operations. This guide focuses on finding why messages are redelivered and routed to a Dead Letter Queue due to **converters, schemas, authorization, or business processing**; how to separate real faults from observation issues; and how to recover and replay safely.

DLQ growth is a **symptom**, not a root cause. A message landing in a DLQ has usually undergone one or more redeliveries after rollback/negative acknowledgment, or been moved by broker/operator policy for expiration or quarantine. Simply scaling consumer concurrency, purging the DLQ, or resetting redelivery counters leaves the root cause intact, and messages will return to the DLQ.

Separate four failure groups right away:

- **Converter:** the consumer cannot decode the message type, encoding, JSON/XML, class mapping, or byte payload.
- **Schema:** the message decodes, yet misses required fields, has wrong types/versions, unknown enums, constraint violations, or an incompatible contract.
- **Permissions:** the principal lacks permission to consume/browse/send or access a downstream destination within the processing transaction.
- **Business logic:** data is syntactically valid yet violates business state/rules, or a downstream dependency is temporarily unavailable.

An important distinction: **a consumer lacking read permission on the source queue usually grows the source queue backlog**, rather than automatically routing messages to the DLQ. If a consumer receives a message and then gets denied sending to a downstream queue, updating a database, or committing, the listener may roll back; subsequent redeliveries then send it to the DLQ. Therefore, identify which broker policy moved the message to the DLQ and which operation failed.

## 1. Understand DLQs Properly and the Limits of "DLQ Growing" Signals

A **Dead Letter Queue (DLQ)** is where the broker or application isolates messages that cannot proceed under configured policy. It retains data for investigation, remediation, and controlled replay. A DLQ is neither an infinite retry queue nor exclusively a bin for business errors.

### 1.1. Paths by which messages enter a DLQ

| Reason for move | Example | What to distinguish |
|---|---|---|
| **Poison message / max redeliveries exceeded** | Converter always throws, consumer rolls back every time | Same message retried up to configured limit |
| **Expired message** | `JMSExpiration` passed before consumer received it | May route to an expiry destination or be discarded per policy; not necessarily poison |
| **Non-persistent / delivery policy** | Non-persistent messages handled by separate settings | Do not assume every delivery mode is retained in the DLQ |
| **Application quarantine** | Listener explicitly routes bad-schema payloads to an isolation queue | Distinguish from broker dead-letter forwarding |
| **Operator replay/transfer** | Moving messages across queues during an incident | DLQ depth changes do not necessarily reflect new failures |

**Rising DLQ count** is only an aggregate number. It does not tell you which source queue, which exception, how many distinct `eventId`s exist, or whether one event is being resent repeatedly. Measure at minimum:

- **DLQ enqueue rate** over time, not just current depth.
- **Oldest message age** and total waiting messages.
- Origin: original address/queue, destination, consumer/client ID if broker metadata exists.
- **`JMSMessageID`, `eventId`/`commandId`, `JMSRedelivered`, `JMSXDeliveryCount`** where available.
- Exception class/error code, converter/schema version, and application release.
- Unique business IDs vs. total delivery attempts.

### 1.2. DLQ growth vs. source queue growth

~~~mermaid
flowchart TD
    S["Producer sends to source queue"] --> Q["Source queue"]
    Q --> C["Consumer receives message"]
    C --> X{"Processing succeeded?"}
    X -->|Yes| A["Commit / ACK"]
    X -->|Transient error| R["Rollback / redelivery"]
    R --> Q
    X -->|Repeated errors reach threshold| D["Broker dead-letter routing"]
    D --> DLQ["DLQ / quarantine"]
    Q --> B["Consumer disconnected / unauthorized"]
    B --> G["Source queue backlog grows"]
~~~

This diagram shows the common path. Real deployments may include expiry routing, application quarantine, and broker-specific policies. **Consumers denied consume permission** usually never pull messages from the source queue, causing source queue growth. **Consumers permitted to receive that fail processing and roll back** trigger the redelivery loop that routes messages to the DLQ.

### 1.3. Identify which DLQ is growing

ActiveMQ Classic and Artemis organize and configure DLQs differently:

| Broker | Common organization | Signals to read |
|---|---|---|
| **ActiveMQ Classic** | Defaults commonly to `ActiveMQ.DLQ`; can configure `individualDeadLetterStrategy` to create `DLQ.<queue>` | Queue name, destination policy, redelivery policy, original-destination metadata |
| **Artemis** | Configures `dead-letter-address` in `address-setting`; DLQ queue must have proper provisioning/routing | `_AMQ_ORIG_ADDRESS`, `_AMQ_ORIG_QUEUE`, delivery count, and `address-setting` match |
| **Application quarantine** | Dedicated queues per error class/schema or domain | Header `quarantineReason`, `eventId`, app version, and audit record |

Do not merge all DLQs onto one dashboard if doing so hides origin. For example, `DLQ.orders.commands` and `DLQ.billing.commands` should be tracked separately if they have different owners, SLOs, and replay procedures.

## 2. Triage Process Before Changing Broker Config or Replaying

When a DLQ spikes suddenly, the first priority is **preserving evidence and grouping by message cohort**. Never bulk-replay while a broken converter/schema is still deployed.

### 2.1. Initial triage sequence

1. Record when DLQ growth started and any recent releases/configuration changes.
2. Snapshot metrics for source queues, DLQs, enqueue/dequeue, in-flight, consumer counts, oldest age, and store usage.
3. Read-only browse a small sample of messages; record `JMSMessageID`, `eventId`, original destination, delivery count, and headers.
4. Group by **exception class + source queue + schemaVersion + producer version**, not just timestamp.
5. Correlate producer, consumer, broker, and downstream logs on the same correlation/event ID.
6. Classify errors as deterministic/permanent vs. transient before deciding on retries.
7. Pause or throttle faulty producers/consumers if necessary; keep healthy consumers processing unrelated queues.
8. Replay only after deploying a fix and validating a small batch via canary.

### 2.2. Quick classification matrix

| Symptom | Suspected group | First check |
|---|---|---|
| Consistent `ClassCastException`, `MessageFormatException`, Jackson mapping error | Converter/message type | JMS body type, content-type, encoding, converter config |
| `UnrecognizedProperty`, missing required field, invalid enum, unsupported schema version | Schema | Schema registry/contract, producer rollout, version compatibility |
| `JMSSecurityException`, `SecurityException`, broker authorization logs | Permissions | Effective principal, denied operation, destination/role ACL |
| DB timeout, HTTP 503, lock timeout, rate limit | Transient dependency failure | Timeouts, retry budget, circuit breaker, transaction boundary |
| Domain exceptions like order state conflict, account closed | Business logic | Is this a valid terminal state to record, or truly unprocessable? |
| Source queue grows while DLQ stays flat | Consumer not receiving, wrong routing, or low throughput | `ConsumerCount`, credentials, subscriptions, listener state |
| DLQ spikes right after a deployment | Converter/schema/logic/config regression | Compare versions and payload cohorts before vs. after deploy |

### 2.3. Preserve evidence

For each sampled message, record at minimum:

~~~text
broker = artemis-prod-a
sourceAddress = orders
sourceQueue = orders.commands
deadLetterQueue = DLQ
JMSMessageID = ID:...
eventId = evt-...
JMSRedelivered = true
JMSXDeliveryCount = 5
schemaVersion = 3
producerVersion = orders-api-2026.11.17
consumerVersion = orders-worker-2026.11.16
exceptionClass = InvalidOrderStateException
firstSeenAt = ...
lastSeenAt = ...
~~~

Provider-specific fields must come from actual broker metadata. Do not infer `sourceQueue` from the DLQ name if one shared DLQ holds multiple sources. On Classic, original destination properties depend on DLQ strategy and version; on Artemis, read broker-added `_AMQ_ORIG_*` properties.

**Do not log full message bodies by default.** Payloads may contain tokens, personal information, or payment data. Use hashes, `eventId`, schema version, and an allowlisted subset of fields; if raw payloads must be saved for investigation, use storage with dedicated access controls, retention, and auditing.

## 3. Converter Errors: Message Reaches Consumer but Fails Decoding

A converter turns a JMS representation into an application object. Converters may live in Spring `MessageConverter`, Jackson, JAXB, custom serializers, or code reading `BytesMessage`. Converter errors are typically **deterministic**: identical bytes + identical configuration fail identically, so retrying the message will not fix the cause.

### 3.1. Check JMS message type before inspecting DTOs

JMS defines distinct message types:

| JMS type | Contents | Common mistakes |
|---|---|---|
| `TextMessage` | Text string | Malformed JSON/XML, wrong encoding, content violates contract |
| `BytesMessage` | Byte sequence | Wrong length/offset reads, confusing binary with UTF-8 text |
| `MapMessage` | JMS primitive key/value map | Consumer expects JSON `TextMessage` |
| `ObjectMessage` | Java serialized object | Class missing on consumer, `serialVersionUID` mismatch, deserialization policy |
| `StreamMessage` | Sequential primitive stream | Reading out of order or wrong type |
| Header/property-only `Message` | No body | Consumer casts/reads body and fails |

Do not blindly call `getBody(String.class)` for every message type. Before converting to a DTO, record `message.getClass()`, `JMSMessageID`, `JMSType`, `content-type` property, and delivery count. **Never deserialize `ObjectMessage` from untrusted sources**; native Java serialization carries security risks and classpath coupling. Prefer JSON/Avro/Protobuf with explicit schemas.

### 3.2. Safely inspect metadata with Jakarta JMS

A diagnostic listener receiving raw `Message` to inspect headers before DTO conversion runs:

~~~java
package com.example.messaging.diagnostics;

import jakarta.jms.JMSException;
import jakarta.jms.Message;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class MessageMetadataProbe {
    @JmsListener(destination = "ops.converter.probe")
    public void inspect(Message message) throws JMSException {
        String messageId = message.getJMSMessageID();
        String type = message.getJMSType();
        boolean redelivered = message.getJMSRedelivered();

        String eventId = message.propertyExists("eventId")
            ? message.getStringProperty("eventId")
            : null;

        String contentType = message.propertyExists("contentType")
            ? message.getStringProperty("contentType")
            : null;

        Integer deliveryCount =
            message.propertyExists("JMSXDeliveryCount")
                ? message.getIntProperty("JMSXDeliveryCount")
                : null;

        System.out.printf(
            "messageId=%s eventId=%s type=%s contentType=%s " +
            "redelivered=%s deliveryCount=%s%n",
            messageId, eventId, type, contentType,
            redelivered, deliveryCount
        );
    }
}
~~~

This probe targets a **dedicated test queue**. When a listener container uses a transacted session, returning normally commits the message; never attach it to a production queue just to "take a look" because it will consume messages. For non-destructive inspection, use management browse or a read-only `QueueBrowser` suitable for your broker/client.

This example uses `jakarta.jms`; ActiveMQ Classic clients require a Jakarta-compatible artifact if using Spring Framework 6/Spring Boot 3. For `javax.jms` environments, adjust imports and dependencies accordingly; never mix both namespaces on one classpath.

### 3.3. Spring/Jackson converter errors

A JSON converter can explicitly define target type and type ID mappings:

~~~java
package com.example.messaging.config;

import java.util.Map;

import com.example.orders.events.OrderCreated;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;

@Configuration
public class JmsConverterConfiguration {

    @Bean
    MappingJackson2MessageConverter jmsMessageConverter() {
        var converter = new MappingJackson2MessageConverter();
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("_type");
        converter.setTypeIdMappings(
            Map.of("order-created-v1", OrderCreated.class)
        );
        return converter;
    }
}
~~~

Producers must send `_type=order-created-v1` per this contract, or the converter must configure an appropriate fallback. Never trust arbitrary Java class names coming from messages and dynamically load classes. **Type IDs should be allowlisted contract names**, not class names controlled arbitrarily by external producers.

Common causes:

- Producer sends `BytesMessage` while consumer converter accepts only `TextMessage`.
- Mismatched `contentType`/encoding; producer serializes UTF-16 or non-UTF-8 bytes while consumer assumes UTF-8.
- `_type` missing, misspelled, or absent from type mappings.
- Producer sends a Java class/object missing from the consumer classpath or version-incompatible.
- Jackson fails on date/time formats, numbers-as-strings, enums, or polymorphic types.
- Consumer deployed a new converter while old producers still emit the old contract, or vice versa.

### 3.4. How to isolate converter issues

1. Sample one DLQ message and one still-succeeding message from the same source queue.
2. Compare **JMS type**, body length, content-type, encoding, type ID, and schema version.
3. Run offline converter tests against the exact raw bytes/payload without consuming production messages.
4. Test the converter using the exact dependency/classpath of the failing consumer release.
5. Inspect the producer serializer: does actual output match the contract?
6. Check whether older messages in the queue can be read by the new consumer.
7. Update the converter to be backward-compatible or route unsupported payloads to quarantine.

Never debug production converters using reformatted copy-pasted payloads, as reformatting can alter byte encodings or strip JMS properties responsible for the original failure.

## 4. Schema Incompatibility: Decoded Successfully, Yet Violates the Contract

A converter may parse JSON into an object and still fail schema rules. For instance, the producer adds a required field, changes an enum, switches an integer to a string, changes nullability, or bumps a version the consumer does not yet support.

### 4.1. Types of schema drift

| Change | Risk to old consumers | Remediation |
|---|---|---|
| Adding optional field with default | Usually compatible if converter ignores unknown fields | Test old consumers against new payloads |
| Adding required field without default | New consumers fail reading old payloads | Versioning/default migration |
| Changing `amount` from number to string | Type mismatch or parse error | Preserve contract or bump version |
| Renaming enum `PENDING` to `AWAITING_PAYMENT` | Enum deserialization may fail | Add explicit mapping/unknown-state handling |
| Changing nullable field to non-null | Old payloads with `null` get rejected | Migration or versioned event |
| Changing field semantics while keeping field name | Parses cleanly yet breaks business logic | Create a new event type/version |
| Changing timezone/date format | Parse failures or shifted timestamps | Standardize ISO-8601 and test boundaries |

**Syntactic schema compatibility does not guarantee semantic compatibility.** If `amount` remains a decimal yet switches units from major currency to minor units, JSON parses cleanly while business effects break severely.

### 4.2. Envelopes with `schemaVersion`

~~~json
{
  "eventId": "evt-2026-9001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-17T10:00:00Z",
  "payload": {
    "orderId": "order-9001",
    "currency": "VND",
    "totalMinor": 1250000
  }
}
~~~

Consumers should inspect `eventType` and `schemaVersion` before applying business rules. Do not rely on Jackson ignoring unknown fields as proof a payload is valid. If a version is unsupported, return a clearly classified error to route to a **quarantine/compatibility queue** or DLQ per policy; infinite retries will not teach an old consumer a new schema.

### 4.3. Separate validation from deserialization

~~~java
public record OrderCreated(
    String orderId,
    String currency,
    Long totalMinor
) {
    public void validate() {
        if (orderId == null || orderId.isBlank()) {
            throw new InvalidEventException("orderId is required");
        }
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new InvalidEventException("currency must be ISO code");
        }
        if (totalMinor == null || totalMinor < 0) {
            throw new InvalidEventException("totalMinor is invalid");
        }
    }
}
~~~

JSON may deserialize into a record while `orderId` is blank, `currency` has whitespace, or `totalMinor` is negative. Run validation **before side effects** and classify the error. If schema validation fails, never write an inbox marker as if it succeeded.

### 4.4. Schema compatibility testing in CI

Every producer/consumer change should pass a test matrix:

| Producer payload | Current consumer | Required outcome |
|---|---|---|
| Current payload version | Current consumer version | PASS |
| Previous payload version | New consumer | PASS if backward compatibility promised |
| New payload version | Old consumer | PASS only if forward compatibility promised; else explicit failure/quarantine |
| Optional field omitted | New consumer | Valid default |
| Unknown enum | New consumer | Explicit unknown-value policy, no crash loop |
| Wrong field type/missing required field | All consumers | Classified permanent validation failure |

If using a schema registry, verify **compatibility mode** on the registry and test serializers/deserializers against real schemas. Registry acceptance alone does not prove every deployed consumer is compatible.


## 5. Configure Dead-Letter and Redelivery per Broker

Before tuning retries, verify whether the broker is **Classic or Artemis**, its version, destination type, and the effective policy matching that destination. While both share the DLQ concept, config files, wildcards, metadata, and naming differ.

### 5.1. ActiveMQ Classic: redelivery policy and individual DLQs

Classic typically uses **client redelivery policies** to control delays and retry counts. When a transacted session rolls back or a client calls recover appropriately, client/broker perform redelivery. Once the threshold is exceeded, the client sends a poison acknowledgment so the broker applies its dead-letter strategy.

Example policy configuration for a queue in Classic's `activemq.xml`:

This is a broker configuration fragment; keep existing persistence, transport, and plugin elements intact in the actual file.

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-classic"
        persistent="true">

    <destinationPolicy>
        <policyMap>
            <policyEntries>
                <policyEntry queue="orders.commands">
                    <deadLetterStrategy>
                        <individualDeadLetterStrategy
                            queuePrefix="DLQ."
                            useQueueForQueueMessages="true"
                            processExpired="false"
                            processNonPersistent="false"/>
                    </deadLetterStrategy>
                </policyEntry>
            </policyEntries>
        </policyMap>
    </destinationPolicy>

    <!-- persistenceAdapter, transportConnectors, etc. -->
</broker>
~~~

With this policy, poison messages from the source queue route into **`DLQ.orders.commands`**. Two choices are highlighted intentionally:

- **`processExpired=false`:** expired messages do not go to the poison-message DLQ under this strategy; if expired messages must be kept, configure and monitor them separately.
- **`processNonPersistent=false`:** non-persistent messages are not saved to the DLQ by this strategy. If you need to investigate those too, weigh enabling `true` against storage capacity.

The policy entry above matches only that exact queue. When using wildcards, check destination policy precedence so you do not inadvertently alter other queues/topics. Classic defaults to shared **`ActiveMQ.DLQ`** when no individual strategy is configured; verify the real DLQ name from config and broker rather than guessing.

Java example configuring Classic client redelivery:

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://broker-a:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1_000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveries(5);
~~~

These values apply to clients using this factory. Verify which factory is actually injected into the listener container, as another factory might still hold an old policy. **`maximumRedeliveries`** counts redeliveries per Classic client semantics, not application-level business retries. Once exceeded, the broker applies dead-letter handling; inspect logs and the DLQ instead of assuming config loaded properly.

### 5.2. Artemis: `dead-letter-address` and `max-delivery-attempts`

Artemis configures retry/DLQ in **`address-settings`**. The example below scopes the policy to addresses starting with `orders`:

Both `address-settings` and `addresses` fragments must sit inside `<core>` of Artemis `broker.xml`, not in a standalone XML file.

~~~xml
<address-settings>
    <address-setting match="orders.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>30000</max-redelivery-delay>
    </address-setting>
</address-settings>

<addresses>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ"/>
        </anycast>
    </address>
</addresses>
~~~

Meaning:

- **`dead-letter-address`:** target address for messages exceeding delivery attempts.
- **`max-delivery-attempts`:** delivery threshold; keep finite so poison messages do not tie up consumers forever.
- **`redelivery-delay`:** initial wait before redelivery.
- **`redelivery-delay-multiplier` / `max-redelivery-delay`:** exponential backoff and delay ceiling.
- **DLQ address/queue:** must be provisioned with the right routing type. This example uses an anycast queue named `DLQ`.

Do not treat Classic's `maximumRedeliveries=5` as identical to Artemis's `max-delivery-attempts=5`. Classic client policy counts redeliveries after the initial delivery; Artemis limits total delivery attempts per broker semantics. Measure initial delivery and redeliveries on your exact version to confirm actual thresholds.

Artemis wildcards use dots as separators; **`#`** matches multiple segments and asterisk **`*`** matches a single segment. Check the exact address a queue binds to, not just the queue name. A broader or more specific `address-setting` may override expectations. Read the effective configuration and management metrics from the running broker.

### 5.3. Do not raise `max-delivery-attempts` to mask deterministic errors

If a converter fails every time because a message is a `BytesMessage` while the consumer accepts only `TextMessage`, raising retries from 5 to 50 only increases latency, CPU, and log noise. When a dependency is temporarily unavailable, retrying with backoff makes sense. Classify failures before choosing:

- **Transient:** temporary broker/downstream outage, timeout, deadlock/serialization contention likely to clear; bounded retries with backoff.
- **Permanent:** unsupported schema, malformed payload, misconfigured permissions, unprocessable state; quarantine/DLQ after few attempts or route explicitly.
- **Valid business rejection:** e.g., payment declined or order already canceled; record terminal domain outcome and ACK rather than treating it as a poison message.

## 6. Permissions: Distinguish Consume Errors from In-Handler Errors

Authorization can fail at several points: opening a connection, subscribing/consuming the source queue, browsing messages, sending to a downstream destination, managing the DLQ, or replaying. Identify **which principal performs which operation on which destination**.

### 6.1. Symptom table by denied operation

| Denied operation | Typical symptom | Where is the message? |
|---|---|---|
| Connect/authenticate | JMS connection fails to open | Usually remains in source queue |
| Consume/read source queue | Consumer receives no messages | Source queue backlog grows |
| Browse DLQ | Operator cannot inspect messages | Messages stay in DLQ |
| Send to downstream queue inside listener transaction | Listener throws security exception/rolls back | Source message redelivers; may enter DLQ after limit |
| Consume/replay from DLQ | Cannot recover messages | Messages remain in DLQ |
| Dynamic queue/address creation | Consumer cannot provision destination | May lack queue/subscription to receive; does not automatically DLQ |

**Authorization failure does not automatically mean dead-letter.** If the broker denies consume before dispatch, the message never leaves the source queue. If the application receives a message and then a downstream send is denied causing a rollback, redeliveries can hit the limit and dead-letter. Distinguish the two using broker security logs, consumer logs, and queue counters.

### 6.2. ActiveMQ Classic authorization entries

Conceptual example of per-queue permissions in Classic:

This fragment sits inside the broker's plugin/authorization configuration; group names must match the groups assigned to principals by the authentication plugin.

~~~xml
<authorizationPlugin>
    <map>
        <authorizationMap>
            <authorizationEntries>
                <authorizationEntry
                    queue="orders.commands"
                    read="orders-consumer"
                    write="orders-producer"
                    admin="broker-admin"/>

                <authorizationEntry
                    queue="DLQ.orders.commands"
                    read="dlq-operator"
                    write="broker-admin"
                    admin="broker-admin"/>
            </authorizationEntries>
        </authorizationMap>
    </map>
</authorizationPlugin>
~~~

`read`/`write`/`admin` values are **group names** mapped from users by the authentication plugin. Never put passwords in ACL blocks and never grant `broker-admin` to a consumer just to silence errors. If using a shared DLQ or wildcard destinations, add matching rules; the specific rule above does not cover every DLQ automatically.

### 6.3. Artemis `security-settings`

Example splitting permissions between source addresses and DLQ:

This is a `security-settings` fragment in Artemis core configuration. Roles must be declared in the active security domain.

~~~xml
<security-settings>
    <security-setting match="orders.#">
        <permission type="consume" roles="orders-consumer"/>
        <permission type="send" roles="orders-producer"/>
        <permission type="browse" roles="orders-ops"/>
    </security-setting>

    <security-setting match="DLQ">
        <permission type="consume" roles="dlq-operator"/>
        <permission type="browse" roles="dlq-operator"/>
        <permission type="send" roles="dlq-replay"/>
    </security-setting>
</security-settings>
~~~

This illustrates client permissions on matching addresses; roles must exist in the broker's security domain. In production, separate **producer, consumer, operator, and replay identities**. Do not grant `manage` to DLQ readers. When the broker routes messages internally via `dead-letter-address`, application consumers do not need admin privileges for internal broker routing; verify broker logs and ACLs for the exact operation failing.

### 6.4. Diagnosing security exceptions

1. Capture the full exception chain and broker-side authorization log at the same timestamp.
2. Confirm the actual user/role of the JMS connection, not merely the Kubernetes service name.
3. Identify the denied operation: consume, browse, send, create, or manage.
4. Record exact destination/address, including prefix/vhost/tenant.
5. Inspect wildcard ACLs and precedence.
6. Test with that exact principal in a test environment; never test with admin and assume consumer permissions are valid.
7. After fixing ACLs, confirm source queue messages are consumed and downstream sends commit.

If operators cannot browse the DLQ, grant temporary audited read-only browse access to the on-call group. Never move messages using the consumer app's account to avoid expanding production permissions.

## 7. Business Errors: Classify Transient, Permanent, and Valid Outcomes

Not every exception from a business handler indicates a poison message. A declined payment can be a **valid business outcome**. A DB timeout can be transient. An event referencing a missing order might be out-of-order, missing data, or a producer bug requiring domain policy before retrying or rejecting.

### 7.1. Classification table

| Category | Example | Action |
|---|---|---|
| **Transient dependency** | DB unavailable, HTTP 503, lock timeout, rate limit | Bounded rollback/retry, backoff, circuit breaker |
| **Permanent payload** | Missing `orderId`, negative amount, unsupported schema version | Quarantine/DLQ with clear reason; no infinite retry |
| **Valid business terminal rejection** | Payment declined, order canceled, duplicate command already finished | Persist terminal outcome/idempotency, then ACK |
| **Recoverable business state conflict** | Event version 8 arrives before version 7 | Bounded retry or hold per aggregate ordering |
| **Programming defect** | `NullPointerException`, post-deploy mapping bug | Halt rollout/roll back, cap retries, retain messages for replay after fix |
| **Security/config defect** | Consumer lacks downstream send permission | Fix ACL/config, check redelivery, replay after fix |

### 7.2. Do not roll back a valid declined outcome

Example:

~~~java
public ProcessResult handlePayment(PaymentRequested event) {
    PaymentResult result = paymentGateway.authorize(
        event.paymentAttemptId(),
        event.amount()
    );

    if (result == PaymentResult.DECLINED) {
        paymentRepository.markDeclined(
            event.paymentAttemptId(), result.reason());
        return ProcessResult.TERMINAL_REJECTION;
    }

    paymentRepository.markAuthorized(event.paymentAttemptId());
    return ProcessResult.APPLIED;
}
~~~

If `DECLINED` is a final domain outcome, the listener should commit the DB outcome and the JMS receive. Throwing an exception and rolling back merely retries the same payment even though the gateway already returned a decline. For timeouts with unknown outcomes, use the provider's idempotency key and reconcile by merchant reference; never infer decline or success from a timeout alone.

### 7.3. Never ACK a message if side effects were not saved

A dangerous mistake is catching all exceptions, logging them, and returning normally:

~~~java
@JmsListener(destination = "orders.commands")
public void onMessage(OrderCommand command) {
    try {
        orderService.apply(command);
    } catch (Exception error) {
        log.error("Processing failed", error);
        // Wrong if the listener container ACKs when the method returns.
    }
}
~~~

If the listener container commits the session upon callback return, the message disappears from the queue even though the business transaction rolled back or never persisted. ACK only when:

- Business updates committed together with the inbox/idempotency marker.
- Or the failed message was durably transferred to quarantine/DLQ per defined transaction/contract.
- Or the domain persisted a valid terminal rejection.

For transient errors, throw so the transacted listener rolls back, with bounded broker/client redelivery. For permanent errors, move to quarantine via an explicit workflow preserving event IDs and original metadata.

### 7.4. External APIs with unknown outcomes

If a consumer calls a payment provider and times out, the provider may have charged while the response was lost. Rolling back JMS and calling the API with a new request can double-charge. Pass the exact same **`paymentAttemptId`/idempotency key** on every retry; if the provider lacks idempotency support, query by merchant reference before retrying.

An inbox protects database updates, not HTTP APIs atomically. For side effects outside the database, use **downstream idempotency, sagas/compensation, or reconciliation** per domain.

## 8. Distinguish Errors Before vs. After the Listener Receives the Message

Converters, listener adapters, and business handlers live at different layers. Without knowing where the exception occurs, adding `try/catch` inside a business method may never catch the failure.

~~~mermaid
flowchart TD
    B["Broker dispatches JMS Message"] --> H["JMS headers / body"]
    H --> CV["Spring/JMS converter"]
    CV -->|Fail| CE["Conversion exception"]
    CV -->|Success| DTO["DTO / schema validation"]
    DTO -->|Fail| SE["Schema validation error"]
    DTO -->|Pass| L["Business listener"]
    L -->|Dependency error| TE["Transient failure"]
    L -->|Domain terminal result| OK["Persist outcome + ACK"]
    L -->|Permanent domain error| PE["Quarantine / DLQ"]
    CE --> RB["Rollback / bounded redelivery"]
    SE --> RB
    TE --> RB
~~~

- **Converter failure:** the listener method may never be invoked; the exception flows through the listener adapter/container.
- **Schema validation failure:** the converter built the object, then validation rejected the payload.
- **Business failure:** the listener received the object and started processing.
- **Terminal business result:** not an exception; save outcome and commit.
- **Quarantine:** if the application moves the message proactively, ensure quarantine persistence succeeds before ACKing the source message.

To control conversion errors, receive the raw JMS `Message` and parse manually inside the listener, or configure an appropriate container error handler. Receiving raw messages lets you classify body types and route bad payloads, at the cost of managing parsing, validation, and error semantics yourself.

### 8.1. Raw-message listener to classify converter errors

Example illustrating `TextMessage` inspection before calling Jackson; use only in test queues or production listeners with explicit quarantine policies:

~~~java
package com.example.orders.messaging;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class RawOrderListener {
    private final ObjectMapper mapper;
    private final OrderHandler handler;

    public RawOrderListener(ObjectMapper mapper, OrderHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @JmsListener(
        destination = "orders.commands.raw",
        containerFactory = "transactedJmsListenerContainerFactory"
    )
    public void onMessage(Message message) throws JMSException {
        if (!(message instanceof TextMessage textMessage)) {
            throw new UnsupportedMessageTypeException(
                message.getClass().getName());
        }

        final OrderCommand command;
        try {
            command = mapper.readValue(
                textMessage.getText(), OrderCommand.class);
        } catch (Exception conversionFailure) {
            throw new InvalidPayloadException(
                "Cannot decode orders.commands.raw",
                conversionFailure);
        }

        command.validate();
        handler.apply(command);
    }
}
~~~

In this example, `UnsupportedMessageTypeException` and `InvalidPayloadException` are application-defined `RuntimeException` subclasses; `OrderCommand` and `OrderHandler` are domain types. `InvalidEventException` in Section 4's validation example is likewise a domain exception. In your codebase, declare them explicitly and classify retryable vs. permanent errors in your error policy.

Here, exceptions propagate so the container rolls back; past the retry threshold, broker policy moves the message to the DLQ. In production, you can replace that with early quarantine for permanent errors, provided a transaction or outbox mechanism guarantees **quarantine send + source receive commit**. Never catch conversion exceptions and return normally, as that ACKs and loses the failing message.




## 9. Read the DLQ and Metrics to Identify Failure Cohorts

Do not browse the entire DLQ through a business consumer. Investigation tooling should use **read-only browse**, bound message counts, and inspect metadata before bodies. If the broker management API supports browsing, use read-only permissions; if using a JMS `QueueBrowser`, close the browser/session/connection and never call `receive`.

### 9.1. Metadata to collect

| Field | Purpose |
|---|---|
| `JMSMessageID` | Provider-assigned message instance identifier |
| `eventId` / `commandId` | Groups deliveries/replays of the same logical event |
| Redelivered flag | Indicates provider marked prior delivery |
| `JMSXDeliveryCount` | Delivery count when supported by provider |
| `JMSType` / `contentType` / `schemaVersion` | Converter and contract analysis |
| Original destination/address/queue | Identifies source prior to dead-lettering |
| Timestamp/expiration | Detects stale or expired messages |
| Producer/application version | Pinpoints cohorts introduced after deployments |
| Failure reason/error class | Groups failures by root cause |

`JMSXDeliveryCount` is a standard property when the provider supports JMSX; check `propertyExists` before reading and never use it as an event ID. The redelivered flag is boolean and does not replace delivery count. Broker-added original metadata is provider-specific; Artemis commonly sets `_AMQ_ORIG_ADDRESS`, `_AMQ_ORIG_QUEUE`, and `_AMQ_ORIG_MESSAGE_ID`. Classic attaches original destination/transaction/message ID metadata depending on strategy and version. Verify on a real message from your running broker.

### 9.2. Minimal metrics

The metrics below are application/exporter-defined; names are not a unified out-of-the-box Classic and Artemis API.

| Metric | Type | Meaning |
|---|---|---|
| `messaging_dlq_depth` | Gauge per broker/DLQ | Messages currently in DLQ |
| `messaging_dlq_enqueue_total` | Counter per source/reason | Rate of new messages entering DLQ |
| `messaging_dlq_oldest_age_seconds` | Gauge | Age of oldest message |
| `messaging_redelivery_total` | Counter per consumer/source | Observed redelivery count |
| `messaging_consumer_failure_total` | Counter per exception class | Consumer error groups |
| `messaging_converter_failure_total` | Counter per message type | Decoding failures |
| `messaging_schema_rejection_total` | Counter per schema version | Rejected payloads |
| `messaging_authorization_failure_total` | Counter per operation | Denied permissions |
| `messaging_business_retry_total` | Counter per error class | Dependency/domain retries |
| `messaging_quarantine_total` | Counter per reason | Intentionally quarantined messages |
| `messaging_replay_total` | Counter per source/replay batch | Tracks controlled redrives |

Never attach `eventId`, `orderId`, `customerId`, or `JMSMessageID` as Prometheus labels due to unbounded cardinality and potential data leakage. Keep detailed IDs in access-controlled logs/traces; label metrics only with bounded values such as source queue, event type, version, error class, and broker.

### 9.3. PromQL for DLQ growth

~~~promql
# Rate of new messages entering DLQ over 5 minutes.
sum by (broker, dlq, source_queue, reason) (
  rate(messaging_dlq_enqueue_total[5m])
)

# Which DLQ holds the oldest message.
max by (broker, dlq) (
  messaging_dlq_oldest_age_seconds
)

# Converter failure rate by consumer.
sum by (consumer) (
  rate(messaging_converter_failure_total[5m])
)

# Authorization failures by operation.
sum by (broker, operation) (
  rate(messaging_authorization_failure_total[5m])
)
~~~

Base alerts on **growth rate and message age**, not absolute depth alone. A DLQ depth of 100 may be normal for a long-term quarantine queue; jumping from 0 to 100 in two minutes right after a deploy signals an incident. Include `source_queue`/`reason` so the right owning team gets paged.

## 10. Safe Recovery and Replay

A DLQ is an evidence store, not a button to hit "redrive all" whenever depth rises. Before replaying, answer three questions:

1. **Has the root cause been fixed?** Were the updated converter/schema/ACL/business handler tested against real payloads?
2. **Is the message still valid for the business?** The order/payment may already have completed via another path or expired.
3. **Could replaying create duplicate side effects?** Do the consumer inbox/idempotency and downstream idempotency keys handle it safely?

### 10.1. Replay workflow by cohort

1. Capture metadata, event IDs, source queue, failure reason, and timestamps before moving anything.
2. Select a small cohort sharing the same error/version; do not mix messages from multiple source queues with different owners.
3. Fix and deploy the consumer/converter/ACL; run integration tests using representative payloads.
4. Replay a tiny canary batch into a controlled destination.
5. Watch redeliveries, DLQ enqueue rate, consumer failures, business outcomes, and duplicate-suppressed counts.
6. If the canary holds, scale batch replay under rate limits; if failures recur, halt replay and leave the remaining cohort untouched.
7. Reconcile `eventId`/business IDs against databases and downstream systems before closing the incident.
8. Record an audit trail: who replayed, when, from which queue, to where, how many messages, and outcome.

### 10.2. Preserve `eventId` when replaying the same event

Replaying the same business event must keep the **original `eventId`/`commandId`**. Generating a new `eventId` prevents the inbox from recognizing prior processing and can trigger side effects a second time.

If the business requires a new action (e.g., refunding an earlier payment), that is a **new command/event** with its own new ID and correlation/causation IDs pointing to the original event. Never edit a payload under an old `eventId` and replay it; a different payload with the same ID creates an identity conflict.

### 10.3. Quarantine by reason

For systems with distinct error groups, separate destinations by owner/purpose:

~~~text
DLQ.orders.converter
DLQ.orders.schema
DLQ.orders.business
DLQ.billing.authorization
DLQ.billing.business
~~~

This is an operational naming convention, not queues auto-created by default by the broker. If sharing one DLQ, attach controlled metadata such as:

~~~text
quarantineReason = SCHEMA_VERSION_UNSUPPORTED
sourceAddress = orders
sourceQueue = orders.commands
consumerName = orders-worker-v2
failureClass = UnsupportedSchemaVersion
failureAt = 2026-11-17T10:15:00Z
eventId = evt-...
~~~

These properties are added by the application quarantine handler; never overwrite JMS reserved properties or broker metadata. If broker dead-letter forwarding triggers automatically before the app attaches a reason, classify using original destination + delivery count + consumer/broker logs, or build an audited enrichment step afterward.

### 10.4. Never replay to the source queue before confirming idempotency

When replaying directly to the source queue, production consumers can pick up messages immediately. If inbox retention, event IDs, or external side effects have not been verified, duplicate risk is high. You can use a replay queue/canary consumer first to validate payloads, yet still verify final destinations and aggregate ordering afterward.

**Never purge the DLQ after replay** until outcomes are verified. Keep audit records or backups per retention rules; deleting evidence early destroys reconciliation capability.


## 11. Testing Failure Causes and DLQ Policies

A meaningful DLQ test must prove **messages are handled properly for each failure class**, not merely assert queue depth increased.

### 11.1. Test matrix

| Test | Controlled fault | Expected result |
|---|---|---|
| Converter type mismatch | Send `BytesMessage` to consumer accepting only `TextMessage` | Error classified; bounded rollback/redelivery or quarantine |
| Invalid JSON | Send malformed JSON text | Message not ACKed away; moves to DLQ per policy |
| Unsupported schema version | Send unsupported version | Permanent rejection/quarantine; no infinite retries |
| Missing required field | Omit `orderId` or `amount` | Validation fails prior to side effects |
| Consumer lacks consume permission | Revoke consume ACL in sandbox | Source queue backlog grows; does not automatically DLQ |
| Downstream send denied | Consumer receives message, denied sending to next queue | Transaction rolls back; redelivers then DLQs if ACL unfixed |
| Transient DB outage | Briefly make DB unavailable | Retry/backoff; once DB recovers, message succeeds |
| Permanent business invalid | Send invalid-state command | Quarantine or terminal rejection per domain contract |
| Max attempts exceeded | Force listener rollback intentionally | Message enters DLQ per effective policy |
| Expired message | Set short TTL with consumer stopped | Verify separate expiry policy; not confused with poison DLQ |
| Replay duplicate | Replay event already marked in inbox | No repeated business effect |
| DLQ permission | Revoke operator browse/read permission | Operator denied; messages remain in DLQ |

### 11.2. Testing converters with fixed payloads

Store test fixtures in raw original bytes alongside required metadata: message type, encoding, content-type, type ID, and schema version. Run converter tests offline with the consumer's exact libraries/versions. Do not rely solely on reformatted JSON copied from logs, since logs may alter encodings, escaping, or strip JMS properties.

### 11.3. Testing redelivery and max attempts

In a sandbox broker:

1. Create a test queue with low max attempts, e.g., 3–5.
2. Send a persistent message with a unique `eventId`.
3. Have a transacted consumer intentionally roll back with a defined exception.
4. Record delivery counts and delays between deliveries.
5. Verify the message lands in the configured DLQ.
6. Fix the handler, replay one copy, and confirm successful processing.
7. Verify the original message caused no duplicate side effects.

Do not assert exact callback counts against config values without accounting for initial delivery, client semantics, and version. Record actual behavior from broker delivery counts/logs.

### 11.4. Testing security with exact principals

Never run authorization tests as admin. Use the actual producer, consumer, operator, and replay tool accounts/roles:

- Consumer has consume permission only on the source queue.
- Operator can only browse/read the DLQ per approved permissions.
- Replay principal can only send to authorized destinations.
- Consumer workflows sending downstream must hold explicit send permissions on target queues.
- Unauthorized users must be denied with expected message state preserved.

## 12. Runbooks by Root-Cause Category

### 12.1. Post-deploy converter/schema failure

1. Pinpoint when DLQ growth started and which consumer/producer releases deployed.
2. Sample 3–5 representative messages from the same source queue, keeping bytes/headers intact.
3. Compare message type, content-type, encoding, type ID, and schema version.
4. Run converter/validation tests using the exact deployed artifact.
5. Roll back the consumer or deploy a backward-compatible converter if a regression occurred.
6. Route unsupported payload versions to quarantine with explicit reasons; avoid infinite retries.
7. Run canary replay and monitor DLQ enqueue rate before broad replay.

### 12.2. Authorization failure

1. Pull broker-side denial logs and client exceptions.
2. Identify denied operation and destination.
3. Verify effective principal/role and wildcard precedence.
4. Grant narrow permission for that operation; never grant broker-wide admin.
5. Inspect source queue backlog and consumer reconnects.
6. If messages redelivered/DLQed due to downstream send denial, replay the cohort after fixing ACLs.
7. Reconcile any side effects committed before rollbacks.

### 12.3. Business dependency or logic failure

1. Classify transient vs. permanent.
2. For transient, check timeouts, circuit breakers, retry/backoff, and dependency health.
3. For terminal business rejections, persist outcome and ACK.
4. For permanently invalid state, quarantine with `eventId` and domain reason.
5. For external API timeouts with unknown outcomes, reconcile by idempotency key before retrying.
6. After recovery, replay with rate limits and inbox/idempotency.
7. Close the incident only once business outcomes and the DLQ cohort are reconciled, not merely when DLQ depth reaches 0.

### 12.4. Quick verification before declaring recovery

- Has the DLQ enqueue rate returned to baseline?
- Do source queues have healthy consumers and shrinking backlogs?
- Is oldest message age within SLO?
- Have converter/schema error rates dropped?
- Have authorization denials stopped in broker logs?
- Are business terminal outcomes growing in line with accepted work?
- Did replay batches suppress duplicates without repeated side effects?
- Are any unclassified or unowned messages left in the DLQ?

## 13. Hands-On Labs

### Lab A — JMS type incompatible converter

1. Send a `BytesMessage` to a test queue.
2. Run a consumer expecting only `TextMessage` inside a transacted session.
3. Observe exceptions, redelivery count, and source queue.
4. Let the message exceed max attempts in the sandbox.
5. Browse the DLQ and verify original metadata.
6. Update the consumer to read `BytesMessage` or standardize the contract; replay one `eventId`.

**Pass:** show converter failure differs from broker connectivity; never ACK messages on type-cast failures.

### Lab B — Unsupported schema version

1. Producer sends a `schemaVersion` newer than the consumer supports.
2. Consumer parses the envelope yet rejects the version.
3. Verify quarantine/permanent error policy.
4. Deploy a consumer supporting that version in test.
5. Replay the same `eventId` and verify outcome.

**Pass:** distinguish successful parsing from valid schema/business contracts.

### Lab C — Consumer lacking consume permission

1. Create a consumer user permitted only on a different queue.
2. Send messages to the source queue.
3. Attempt to connect/consume with that user.
4. Observe source queue backlog growing while DLQ does not necessarily rise.
5. Grant consume permission on the right queue and confirm messages process.

**Pass:** do not assume every authorization failure dead-letters messages.

### Lab D — Downstream send denied

1. Consumer receives from the source queue in a transacted session.
2. Revoke send permission to the downstream queue in sandbox.
3. Handler receives the message, fails downstream send with denial, and rolls back the transaction.
4. Observe redeliveries and DLQ movement once threshold is reached.
5. Fix ACLs, replay messages, and reconcile side effects.

**Pass:** recognize authorization errors occurring post-receive can drive messages to the DLQ.

### Lab E — Transient and permanent business errors

1. Set up a dependency returning temporary HTTP 503.
2. Consumer rolls back with retry/backoff; restore the dependency.
3. Confirm the message succeeds before max attempts.
4. Send a payload permanently violating a business invariant.
5. Route that payload to quarantine/terminal rejection per policy.
6. Verify no infinite retry loop occurs.

**Pass:** retry transient failures and isolate permanent failures appropriately.

### Lab F — Replay without repeated side effects

1. Process an `eventId` successfully and store its inbox marker.
2. Replay the exact message from the DLQ.
3. Verify the consumer detects the duplicate.
4. Verify business updates/external idempotency execute only once.
5. Replay a new command with a new `eventId` and confirm it executes as a separate business action.

**Pass:** preserve event identity across replays.

### Lab G — Classifying DLQ cohorts

1. Trigger three failure groups: converter, schema, and business.
2. Route each group to DLQ/quarantine with appropriate metadata.
3. Count DLQ enqueue rate by reason/source.
4. Build a cohort-based dashboard/alert.
5. Verify `eventId` is never used as a metric label.

**Pass:** dashboards surface owning teams/root-cause cohorts instead of one aggregate DLQ number.

### Lab H — Comparing Classic and Artemis

1. Stand up two separate sandbox brokers.
2. Classic: configure individual DLQ strategy and client redelivery policy.
3. Artemis: configure `dead-letter-address`, `max-delivery-attempts`, and `redelivery-delay`.
4. Send identical poison messages; observe delivery counts and target DLQs.
5. Record each broker's original metadata and namespace/client differences.
6. Never copy XML config from one broker to the other.

**Pass:** explain equivalent goals implemented with different configurations and observability signals.

## 14. Operations and Release Checklist

- [ ] Exact broker/version, source queue/address, and effective DLQ identified.
- [ ] Poison redelivery, expiry, application quarantine, and operator transfers distinguished.
- [ ] DLQ enqueue rate, depth, oldest age, and source/reason grouping instrumented.
- [ ] Messages browsed read-only; `JMSMessageID`, `eventId`, delivery count, and original destination recorded.
- [ ] Sensitive bodies omitted from logs; exports/replays audited.
- [ ] Converters validate JMS message type, encoding, content-type, and type ID.
- [ ] `ObjectMessage` never deserialized from untrusted sources.
- [ ] Schemas include `eventType`/`schemaVersion`, compatibility tests, and pre-side-effect validation.
- [ ] Authorization tested with real principals and specific operations/destinations.
- [ ] Source consume denial distinguished from post-receive downstream send denial.
- [ ] Valid business rejections record terminal outcomes and ACK rather than rolling back forever.
- [ ] Transient errors have timeouts, backoff, retry budgets, and circuit breakers.
- [ ] Permanent errors go to quarantine/DLQ with clear reasons and owners.
- [ ] Classic redelivery/DLQ policies verified on the actual client factory and destination policy.
- [ ] Artemis `address-setting` match, `max-delivery-attempts`, and `dead-letter-address` verified.
- [ ] Replays preserve `eventId` for the same event; side effects guarded by inbox/downstream idempotency.
- [ ] Replays executed in canary/rate-limited batches with auditing and business reconciliation.
- [ ] Inbox/DLQ retention spans longer than the replay horizon.
- [ ] DLQ depth returning to 0 is never considered full recovery if business outcomes remain missing.

**Conclusion:** DLQ growth due to converters, schemas, permissions, or business logic must be diagnosed by **failure point in the processing pipeline**. Converter/schema faults are typically deterministic; authorization must distinguish source consumption from downstream sending; business errors must separate transient, permanent, and terminal rejections. ActiveMQ Classic and Artemis configure redelivery and dead-lettering differently, yet the shared principles remain **preserve evidence, bound retries, classify quarantine, and replay with idempotency and audit trails**. Declare recovery only after messages process cleanly and business outcomes are reconciled.
