# Testing Schemas, Converters, Headers, and Selectors

> **Chapter:** Testing  
> **Goal:** Build a JMS message contract test suite: verify versioned schema/payload compatibility, verify converter serialization/deserialization types, ensure headers and properties preserve exact names/data types, ensure broker-side selectors filter messages accurately, and handle conversion failures as controlled poison messages. Primary examples use **Java 17, Spring Boot 3, Jakarta Messaging, Jackson, and ActiveMQ Artemis**; the end contrasts ActiveMQ Classic.

## 1. Why Can a Successfully Sent Message Still Fail to Be Processed by the Consumer?

Suppose the Order Service emits a JSON `OrderCreated` event:

```json
{
  "schemaVersion": 2,
  "eventId": "5ec6f0e8-3e31-4a1c-9d77-9d7f3b8e2a10",
  "orderId": "O-1001",
  "amountMinor": 129900,
  "currency": "VND",
  "region": "apac"
}
```

The Billing consumer was deployed from an older version that only understands `schemaVersion=1`. Another message sets `schemaVersion` as a **String** `"2"` in a JMS property while the selector performs a numeric comparison `schemaVersion >= 2`. The consumer never receives that message, even though the JSON body has the right version. Another producer puts `eventType` inside the payload but forgets the JMS property of the same name, causing the selector `eventType = 'OrderCreated'` not to match. Finally, a consumer receives a `TextMessage`, yet its converter is configured to expect a `BytesMessage`, triggering a conversion exception.

These are four distinct contract layers:

| Layer | Question | Example to test |
|---|---|---|
| **Schema / payload** | Does JSON have the right fields, types, required fields, and version? | `amountMinor` is an integer, `eventId` is valid |
| **Converter** | Is the body encoded/decoded into the right message type and Java DTO? | JSON <-> record, type ID mapping |
| **Header / property** | Does metadata have the right name and JMS data type? | `eventType` is String, `schemaVersion` is Integer |
| **Selector** | Does the broker filter messages accurately by headers/properties? | `eventType='OrderCreated' AND schemaVersion >= 2` |

**Never test a selector by calling a Java `if` function and treating that as testing the broker.** Selectors are evaluated by the broker when dispatching messages to consumers/subscriptions. To prove it works, send messages through a real broker (or compatible test broker) and receive using the selector.

## 2. Contract Design: Payload, Version, and Metadata

### 2.1. Separating Event Schema from JMS Transport Metadata

An event can use this payload structure:

Place each record in its own file, corresponding to OrderCreatedV1.java and OrderCreatedV2.java; the snippet below illustrates both versions side by side.

```java
public record OrderCreatedV1(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency
) {}

public record OrderCreatedV2(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency,
        String region
) {}
```

In this example:

- `schemaVersion` lives in the payload so consumers can store/replay events independently of JMS.
- `eventId` identifies a **logical event** and stays stable across publisher retries.
- `orderId` is the aggregate/business identifier.
- `amountMinor` is an integer in the smallest currency unit (e.g., Vietnamese dong or the agreed minor unit of the currency) to avoid floating-point rounding errors.
- `region` is added in V2; if a V1 consumer does not need this field, V1 can still read V1 events. You must not change the meaning of `amountMinor` or `currency` while keeping the old schema version.

JMS metadata can duplicate certain fields for routing/tracing:

| JMS property/header | Type | Purpose |
|---|---|---|
| `eventType` | String property | Selector classifying `OrderCreated`, `OrderCancelled` |
| `schemaVersion` | Integer property | Selector filtering version by numeric comparison |
| `eventId` | String property | Correlation/logging/inbox deduplication |
| `region` | String property | Routing/filtering when genuinely needed |
| `JMSCorrelationID` | Header | Correlating request/reply or traces |
| `JMSType` | Header | Message type label if specified by contract |
| `_type` | Converter type-id property | Mapping JSON body to an allowlisted Java DTO |

**Consistency rule:** if `schemaVersion`, `eventId`, and `eventType` appear in both JSON and JMS properties, the producer must write identical values. Consumers should verify consistency; never allow a selector to route by header version 2 while the body declares version 1.

### 2.2. Schema Evolution and Backward/Forward Compatibility

Not all JSON changes are compatible:

| Change | Typical compatibility | Handling |
|---|---|---|
| Add optional field with default | Usually backward-compatible if old consumer ignores unknown fields | Test old and new ObjectMapper/contracts |
| Add required field | May break old consumers or old events | New version, explicit migration/default |
| Remove/rename field | Breaking change | New version or dual-read period |
| Change `amountMinor` integer to decimal/string | Breaking type change | New field/new version; do not reuse name with different type |
| Add enum value | Old consumer may fail to parse | Consumer needs unknown-enum strategy or versioning |
| Change field meaning while keeping type | Most dangerous because parsing still succeeds | Create new field/version and document semantics |
| Rename JMS property or change String to Integer | Selectors/consumers may stop matching | Test header contract as an independent schema |

A V1 consumer can read V2 JSON if the new field is optional and the converter ignores unknown fields. However, **being readable does not mean being semantically understood**. Do not turn on `ignoreUnknown=true` to mask a new field that carries mandatory meaning for billing or authorization.

### 2.3. Producer/Consumer Contract Matrix

Before deploying, document explicitly:

| Producer | Consumer | Expected outcome |
|---|---|---|
| V1 | Consumer V1 | Read and process |
| V2 (optional field added only) | Consumer V1 | Readable if unknown-fields policy allows; old semantics still hold |
| V1 | Consumer V2 | Readable if V2 has a default for the new field |
| V2 (breaking change) | Consumer V1 | Rejected in a controlled way or routed to another version; never misparsed |
| Unsupported version | Current consumer | Quarantine/DLQ with event ID and version for investigation |

Contract tests must run across **all version pairs deployed concurrently**, not only testing the current DTO against itself.

### 2.4. Example JSON Schema for V2

When multiple languages produce/consume events, storing schemas independently of Java DTOs lets CI validate contracts without coupling to a single class:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedV2",
  "type": "object",
  "required": [
    "schemaVersion",
    "eventId",
    "orderId",
    "amountMinor",
    "currency",
    "region"
  ],
  "properties": {
    "schemaVersion": { "const": 2 },
    "eventId": { "type": "string", "format": "uuid" },
    "orderId": { "type": "string", "minLength": 1 },
    "amountMinor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string", "minLength": 3, "maxLength": 3 },
    "region": { "type": "string", "minLength": 1 }
  },
  "additionalProperties": true
}
```

Here `additionalProperties=true` is used so future consumers can add fields without breaking V2; new fields still require semantic and compatibility review. If `additionalProperties=false` is used, the schema becomes strict and adding any field becomes a breaking change against this validator. Choose the policy per contract rather than toggling strict/loose out of habit.

## 3. Spring Boot 3 Converter: JSON <-> Jakarta JMS Message

### 3.1. Dependencies and Configuration

Example using Spring Boot 3.x parent/BOM, Java 17:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-json` provides the Jackson JSON foundation in Spring Boot 3; if the project already has the web starter, it may already be included transitively. What matters is that the application uses a consistently configured Jackson 2 `ObjectMapper` and the JMS API is `jakarta.jms.*`.

Example `application.yml` for a test broker:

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

app:
  messaging:
    order-events-destination: orders.events
```

Do not put secrets in source control. For integration tests, use a dedicated broker or test endpoint; never run destructive tests on production queues.

### 3.2. Allowlist Type IDs Instead of Deserializing Arbitrary Classes

`MappingJackson2MessageConverter` supports storing a type ID in a JMS property. Use a map from logical name -> allowed DTO:

```java
package lab.contract;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;

import java.util.Map;

@Configuration
@EnableJms
public class JmsContractConfig {
    @Bean
    MappingJackson2MessageConverter jmsMessageConverter(
            ObjectMapper objectMapper) {
        var converter = new MappingJackson2MessageConverter();
        converter.setObjectMapper(objectMapper);
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("_type");
        converter.setTypeIdMappings(Map.of(
                "order-created-v1", OrderCreatedV1.class,
                "order-created-v2", OrderCreatedV2.class
        ));
        return converter;
    }

    @Bean
    JmsTemplate jmsTemplate(
            ConnectionFactory connectionFactory,
            MappingJackson2MessageConverter converter) {
        var template = new JmsTemplate(connectionFactory);
        template.setMessageConverter(converter);
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        return template;
    }

    @Bean(name = "jmsListenerContainerFactory")
    DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer,
            MappingJackson2MessageConverter converter) {
        var factory = new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setMessageConverter(converter);
        factory.setSessionTransacted(true);
        return factory;
    }
}
```

Explanation:

- `MessageType.TEXT` tells the converter to encode JSON as a `TextMessage`, matching a JSON text contract.
- `_type` holds a logical ID like `order-created-v2`, not an arbitrary Java class name sent by the producer.
- `setTypeIdMappings` allowlists the DTOs the consumer is permitted to deserialize. Never enable native Java serialization/`ObjectMessage` for cross-service messages.
- `JmsTemplate` and the listener container must use the same converter so producer/consumer share the same contract.
- `setSessionTransacted(true)` in the example lets the listener roll back JMS when the handler throws an exception; it does not automatically join a shared transaction with the database.

**Compatibility note:** `MappingJackson2MessageConverter` is the Jackson 2 converter in Spring JMS. If a project upgrades its Jackson generation or Spring Framework version, check the actual package/API in the BOM; do not mix Jackson 3 converters with Jackson 2 configuration.

### 3.3. DTOs Must Have Clear Contracts

Example Java records:

```java
package lab.contract;

public record OrderCreatedV1(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency
) {}

public record OrderCreatedV2(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency,
        String region
) {}
```

In production, add validators for `eventId`, `orderId`, `schemaVersion`, currency, value ranges, and semantics. The converter only proves JSON can become a Java object; it does not prove the message is valid in business terms.

### 3.4. Sending Payload with Accurately Typed Headers/Properties

V2 Producer:

```java
package lab.contract;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;
import java.util.UUID;

@Component
public class OrderEventPublisher {
    private final JmsTemplate jms;
    private final String destination;

    public OrderEventPublisher(
            JmsTemplate jms,
            @Value("${app.messaging.order-events-destination}")
            String destination) {
        this.jms = jms;
        this.destination = destination;
    }

    public UUID publishV2(String orderId, long amountMinor,
                          String currency, String region) {
        UUID eventId = UUID.randomUUID();
        var event = new OrderCreatedV2(
                2, eventId.toString(), orderId,
                amountMinor, currency, region);

        jms.convertAndSend(destination, event, message -> {
            message.setStringProperty("eventType", "OrderCreated");
            message.setIntProperty("schemaVersion", 2);
            message.setStringProperty("eventId", eventId.toString());
            message.setStringProperty("region", region);
            message.setJMSCorrelationID(orderId);
            message.setJMSType("OrderCreated");
            return message;
        });
        return eventId;
    }
}
```

Points to verify:

1. The converter writes `_type=order-created-v2` per the mapping.
2. The JSON body contains `schemaVersion=2`.
3. The JMS property `schemaVersion` is an **Integer** via `setIntProperty`, not the string `"2"`.
4. `eventId` in the property matches `event.eventId`.
5. `JMSCorrelationID` is a standard header, set via `setJMSCorrelationID`; never manually create an application property named `JMSCorrelationID`.
6. `JMSType` is a standard header; `eventType` is an application property used in selectors.

If `schemaVersion` exists in JSON without a corresponding property, consumer selectors cannot read the JSON body field. JMS selectors do not parse JSON content.

## 4. Headers and Properties: Testing Exact Names, Types, and Sources

### 4.1. Distinguishing Standard JMS Headers from Application Properties

JMS messages have standard headers accessed via `jakarta.jms.Message` methods; some are set by the provider and some may be set by the producer. Application properties are application-defined metadata typically used in selectors.

| Field | Who usually sets it? | API | Usable in selector? |
|---|---|---|---|
| `JMSMessageID` | Provider | `getJMSMessageID()` | Yes |
| `JMSTimestamp` | Provider | `getJMSTimestamp()` | Yes |
| `JMSCorrelationID` | Application | `setJMSCorrelationID()` | Yes |
| `JMSType` | Application | `setJMSType()` | Yes |
| `JMSPriority` | Producer/provider | `setJMSPriority()` | Yes |
| `JMSDeliveryMode` | Producer/provider | `setJMSDeliveryMode()` | Yes |
| `JMSDestination` | Provider | `getJMSDestination()` | Not used as a standard selector field |
| `JMSReplyTo` | Application | `setJMSReplyTo()` | Not used as a standard selector field |
| `eventType` | Application | `setStringProperty()` | Yes |
| `schemaVersion` | Application | `setIntProperty()` | Yes |
| `JMSXDeliveryCount` | Provider | `getIntProperty()` | A JMSX property; selector support depends on provider, do not use as portable routing contract |

Provider-set headers such as `JMSMessageID`/`JMSTimestamp` should not be faked with application properties of the same name. Avoid custom application properties starting with `JMSX` or `JMS_` since those namespaces are reserved for JMS/providers; use your own prefix such as `app_` or explicit contract names.

### 4.2. JMS Properties Have Specific Data Types

JMS selectors compare by **property type**; do not expect the broker to coerce Strings into numbers:

```java
message.setStringProperty("eventType", "OrderCreated");
message.setIntProperty("schemaVersion", 2);
message.setLongProperty("amountMinor", 129900L);
message.setBooleanProperty("priorityOrder", false);
message.setStringProperty("region", "apac");
message.setStringProperty("eventId", eventId.toString());
```

Avoid:

```java
// Breaks contract if selector expects schemaVersion to be numeric.
message.setStringProperty("schemaVersion", "2");

// JMS properties do not accept arbitrary Java objects.
message.setObjectProperty("eventId", UUID.randomUUID());
message.setObjectProperty("occurredAt", java.time.Instant.now());
```

Portable property types include corresponding primitive wrappers (Boolean, Byte, Short, Integer, Long, Float, Double) and String. UUID/Instant/BigDecimal/enums should be converted to String or integers per the agreed contract. Property names are case-sensitive; `schemaVersion` and `SchemaVersion` are two different names.

### 4.3. Checking Header Consistency at the Consumer

When version and event ID appear in both body and properties, the validator must cross-check them:

```java
package lab.contract;

import jakarta.jms.JMSException;
import jakarta.jms.Message;

public final class MessageContractValidator {
    private MessageContractValidator() {}

    public static void validate(OrderCreatedV2 event, Message message)
            throws JMSException {
        if (event.schemaVersion() != 2) {
            throw new IllegalArgumentException("Expected body schema v2");
        }
        Object eventTypeProperty = message.getObjectProperty("eventType");
        if (!(eventTypeProperty instanceof String eventType)
                || !"OrderCreated".equals(eventType)) {
            throw new IllegalArgumentException("Wrong eventType property");
        }
        Object versionProperty = message.getObjectProperty("schemaVersion");
        if (!(versionProperty instanceof Integer headerVersion)
                || headerVersion != event.schemaVersion()) {
            throw new IllegalArgumentException(
                    "Header/body schemaVersion mismatch");
        }
        Object eventIdProperty = message.getObjectProperty("eventId");
        if (event.eventId() == null || event.eventId().isBlank()
                || !(eventIdProperty instanceof String headerEventId)
                || !event.eventId().equals(headerEventId)) {
            throw new IllegalArgumentException(
                    "Header/body eventId mismatch");
        }
        if (event.orderId() == null || event.orderId().isBlank()
                || event.amountMinor() < 0) {
            throw new IllegalArgumentException("Invalid event fields");
        }
    }
}
```

In real code, check for null before invoking methods on fields, validate currency/region against an allowlist, and use Bean Validation or a domain validator where appropriate. The snippet illustrates the contract between body and JMS metadata; successful converter parsing alone is not enough to accept an event.

### 4.4. Header/Property Test Matrix

| Case | How it is sent | Expected |
|---|---|---|
| Integer schemaVersion | `setIntProperty("schemaVersion", 2)` | Numeric selector matches |
| String schemaVersion | `setStringProperty("schemaVersion", "2")` | Not treated as numeric 2; test must catch type mismatch |
| Missing eventType | Property not set | Equality selector does not match |
| Wrong casing in eventType | `ordercreated` instead of `OrderCreated` | Does not match exact string selector |
| Body eventId differs from property | Set two different values | Validator rejects/quarantines |
| Different property name casing | `SchemaVersion` instead of `schemaVersion` | Selector cannot find expected property |
| JMSCorrelationID | Use `setJMSCorrelationID` | Read back via `getJMSCorrelationID`, not confused with application property |

## 5. Selectors: SQL Subset Syntax and Semantics

### 5.1. Selectors Run on the Broker and Read Only Headers/Properties

A valid selector:

```sql
eventType = 'OrderCreated'
AND schemaVersion >= 2
AND region IN ('apac', 'emea')
AND priorityOrder = FALSE
```

Selectors only read supported standard JMS headers and message properties. They **do not** access JSON bodies like `payload.orderId`, do not call Java methods, and do not execute JSONPath. To filter by `region`, the producer must publish a String property named `region`.

JMS selectors use an SQL-92 expression subset:

| Operator/syntax | Example |
|---|---|
| Comparison | `schemaVersion >= 2` |
| Logical | `A = 1 AND B = 'x'` |
| `BETWEEN` | `amountMinor BETWEEN 1000 AND 500000` |
| `IN` | `region IN ('apac', 'emea')` |
| `LIKE` | `eventType LIKE 'Order%'` |
| `IS NULL` | `region IS NULL` |
| `IS NOT NULL` | `eventId IS NOT NULL` |
| `NOT` | `NOT (priorityOrder = TRUE)` |

Do not use arbitrary syntax like `contains()`, regex, nested JSON traversal, or custom functions. Use parentheses to state `NOT`, `AND`, `OR` precedence explicitly.

### 5.2. Three-Valued Logic and Missing Properties

Selectors are not purely TRUE/FALSE; expressions can evaluate to **UNKNOWN** when a property is missing or NULL under selector semantics. Consumers receive a message only when the selector evaluates to TRUE.

For example:

```sql
region = 'apac'
```

If a message lacks the `region` property, it does not match. With:

```sql
region IS NULL OR region <> 'blocked'
```

a message missing `region` can match the `IS NULL` branch; write selectors intentionally rather than assuming "a missing field is always false."

### 5.3. Numeric and String Types Do Not Auto-Convert

If the producer sends:

```java
message.setIntProperty("schemaVersion", 2);
```

the selector:

```sql
schemaVersion >= 2
```

performs a numeric comparison. If the producer sends the same value as a String, do not expect the broker to cast types. Results may fail to match or produce an invalid expression depending on the selector/provider; tests must catch the contract error rather than relying on coercion.

For strings, literals must be enclosed in single quotes:

```sql
eventType = 'OrderCreated'
```

Selector strings are case-sensitive; property names must also match casing exactly.

### 5.4. Queue Selectors vs. Topic Subscription Selectors

- **Queue:** multiple consumers with different selectors can compete for messages matching their respective selectors. A message not matching one consumer can remain in the queue for another consumer whose selector matches; if no consumer matches, queue depth does not drop.
- **Non-durable topic:** only active subscribers receive messages matching their selectors; offline subscribers have no backlog.
- **Durable topic:** the selector is part of the logical subscription configuration. Do not silently change the selector on a subscription that already has backlog expecting older messages to be re-filtered under the new rule. Changing a selector requires a migration plan: new subscription, dual-run/backlog reconciliation, cutover, and controlled cleanup.
- **Shared durable:** multiple consumers share messages of the same subscription; the selector must be uniform across the subscription identity rather than each replica defining a different filter.

An overly narrow selector can cause queue backlog to grow even while consumer count > 0. Dashboards should monitor MessageCount, ConsumerCount, selector config, and matched message rates together.

### 5.5. Selectors Are Not an Authorization Mechanism

Selectors filter messages for dispatch; they do not replace ACLs. A consumer without consume permissions is still rejected by the broker regardless of how narrow its selector is. Conversely, a consumer with consume permissions can read any permitted message on the queue if it omits a selector. Access control must be managed via broker security policies, while selectors strictly serve routing/filtering logic.

## 6. Consumer Contract: Deserialize, Validate, Then Run Business Logic

### 6.1. Separating Listeners by Version

When V1 and V2 have different semantics, listeners can select DTOs via converter type IDs and use selectors to receive the right version:

```java
package lab.contract;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumers {
    @JmsListener(
        destination = "orders.events",
        selector = "eventType = 'OrderCreated' AND schemaVersion = 1",
        containerFactory = "jmsListenerContainerFactory")
    public void onV1(OrderCreatedV1 event) {
        validateV1(event);
        // Call V1 handler or adapter converting to canonical domain command.
    }

    @JmsListener(
        destination = "orders.events",
        selector = "eventType = 'OrderCreated' AND schemaVersion = 2",
        containerFactory = "jmsListenerContainerFactory")
    public void onV2(OrderCreatedV2 event) {
        validateV2(event);
    }

    private void validateV1(OrderCreatedV1 event) {
        if (event.schemaVersion() != 1
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.amountMinor() < 0) {
            throw new IllegalArgumentException("Invalid OrderCreated V1");
        }
    }

    private void validateV2(OrderCreatedV2 event) {
        if (event.schemaVersion() != 2
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.amountMinor() < 0
                || event.region() == null || event.region().isBlank()) {
            throw new IllegalArgumentException("Invalid OrderCreated V2");
        }
    }
}
```

This example shows two independent selectors. If headers must be cross-checked against the body, the listener should receive both the raw Message and the payload via an appropriate method signature/adapter, or perform validation inside a converter/interceptor before handler dispatch. Never ignore header/body mismatches just because DTO parsing succeeded.

### 6.2. Selectors Without a Matching Consumer Leave Messages Sitting

Suppose a queue has:

- A V1 consumer with selector `schemaVersion = 1`.
- A V2 consumer with selector `schemaVersion = 2`.

If a producer sends version 3, neither consumer matches; the message can remain sitting in the ready queue. It **does not automatically go to the DLQ** merely because no selector matched. You need a strategy for unsupported versions:

1. Use a dedicated inspection/quarantine consumer whose selector catches unsupported versions, e.g., `schemaVersion IS NULL OR schemaVersion NOT IN (1, 2)`.
2. Or use a single dispatching consumer that reads the envelope and routes versions inside the application.
3. Alert on queue backlog and unmatched messages; never leave unknown versions sitting indefinitely without an owner.

Quarantine selectors must be designed carefully so they do not steal valid messages from version-specific consumers. When sharing an ANYCAST queue, selectors must be **mutually exclusive**, or use a single dispatcher; integration tests must prove each message goes to exactly one handler.

### 6.3. Converter Exceptions Differ from Validation Exceptions

| Error | Where does it happen? | How it is observed |
|---|---|---|
| Malformed JSON | Converter parsing body | Jackson parsing exception; listener method may not even be invoked |
| Type ID not in mapping | Converter cannot resolve an allowed DTO | Conversion/type mapping exception |
| Valid JSON missing required field | After parsing, caught by validator | Validation exception with event ID if metadata is readable |
| Header/body version mismatch | Boundary validator | Contract violation |
| Business rule failure | Domain handler | Business rejection or compensation; not necessarily a poison message |

Do not retry permanent schema errors infinitely. With Artemis, configure appropriate max-delivery-attempts, delay, and DLQ; poison messages after the retry budget move to the DLQ for investigation. For transient errors (DB timeout, dependency 503), retry/backoff can make sense. Classifying errors prevents one malformed JSON message from occupying consumers and causing a redelivery storm.

**Do not conflate validation failure with business rejection.** A schema-valid event for an already-cancelled order may be a valid business outcome requiring a rejection/compensation event; it should not be sent to the DLQ as a structurally broken message.

## 7. Testing Converters and Selectors Against a Real Broker

### 7.1. Unit Testing Schemas/DTOs

Check JSON fixtures at the Jackson/validator level:

```java
package lab.contract;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderSchemaTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsV2FixtureAndPreservesVersionAndAmount() throws Exception {
        String json = """
            {
              "schemaVersion": 2,
              "eventId": "5ec6f0e8-3e31-4a1c-9d77-9d7f3b8e2a10",
              "orderId": "O-1001",
              "amountMinor": 129900,
              "currency": "VND",
              "region": "apac"
            }
            """;

        OrderCreatedV2 event =
                mapper.readValue(json, OrderCreatedV2.class);

        assertEquals(2, event.schemaVersion());
        assertEquals(129900L, event.amountMinor());
        assertEquals("apac", event.region());
        assertDoesNotThrow(() -> validateV2(event));
    }

    @Test
    void rejectsMissingRequiredBusinessFields() {
        var event = new OrderCreatedV2(
                2, "", "O-1001", -1, "VND", "");
        assertThrows(IllegalArgumentException.class,
                () -> validateV2(event));
    }

    private static void validateV2(OrderCreatedV2 event) {
        if (event.schemaVersion() != 2
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.amountMinor() < 0
                || event.currency() == null || event.currency().isBlank()
                || event.region() == null || event.region().isBlank()) {
            throw new IllegalArgumentException("Invalid V2 contract");
        }
    }
}
```

Unit tests need no broker; they test payload parsing and domain validation. The ObjectMapper in tests should come from the Spring context or match production configuration when custom modules/naming strategies/deserialization settings exist. If a test creates an ObjectMapper with different settings than production, it only tests default Jackson rather than the real converter.

### 7.2. Integration Testing Selectors and Converters via JmsTemplate

The following test must run with a ready Artemis test broker, JmsContractConfig loaded, and destination auto-create enabled **in the test environment only**, or with test queues pre-provisioned.

```java
package lab.contract;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jms.core.JmsTemplate;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class JmsContractIntegrationTest {
    @Autowired
    JmsTemplate jms;

    @Test
    void converterRoundTripsAndSelectorSelectsOnlyV2() {
        String queue = "test.contract." + UUID.randomUUID();
        var v1 = new OrderCreatedV1(
                1, UUID.randomUUID().toString(),
                "O-V1", 1000L, "VND");
        var v2 = new OrderCreatedV2(
                2, UUID.randomUUID().toString(),
                "O-V2", 2000L, "VND", "apac");

        jms.convertAndSend(queue, v1, message -> {
            message.setStringProperty("eventType", "OrderCreated");
            message.setIntProperty("schemaVersion", 1);
            message.setStringProperty("eventId", v1.eventId());
            return message;
        });
        jms.convertAndSend(queue, v2, message -> {
            message.setStringProperty("eventType", "OrderCreated");
            message.setIntProperty("schemaVersion", 2);
            message.setStringProperty("eventId", v2.eventId());
            message.setStringProperty("region", "apac");
            return message;
        });

        jms.setReceiveTimeout(3000L);
        Object selected = jms.receiveSelectedAndConvert(
                queue,
                "eventType = 'OrderCreated' " +
                "AND schemaVersion >= 2 AND region = 'apac'");
        assertInstanceOf(OrderCreatedV2.class, selected);
        assertEquals(v2.eventId(),
                ((OrderCreatedV2) selected).eventId());

        // V1 message did not match the selector and remains in the queue.
        Object remaining = jms.receiveSelectedAndConvert(
                queue,
                "eventType = 'OrderCreated' AND schemaVersion = 1");
        assertInstanceOf(OrderCreatedV1.class, remaining);
        assertEquals(v1.eventId(),
                ((OrderCreatedV1) remaining).eventId());
    }
}
```

This test proves all of the following together:

1. JmsTemplate uses the real configured converter to encode DTOs into JMS messages and decode back to the right class.
2. Headers/properties `eventType`, `schemaVersion`, and `region` are sent with the right types.
3. The selector is genuinely evaluated by the broker: V2 is received first, while V1 does not match and stays in the queue.
4. Type ID mapping `_type` selects the right `OrderCreatedV1`/`OrderCreatedV2`.

JmsTemplate is configured with a receive timeout so the test cannot hang indefinitely. Random queue names prevent leftover data from other tests; if the broker disables auto-create, pre-provision test queues and clean up with controlled management APIs/test fixtures. Never run purge on shared queues.

### 7.3. Testing Mistyped Properties and Header/Body Mismatches

Create a contract-violating message in an integration test:

```java
jms.convertAndSend(queue, v2, message -> {
    message.setStringProperty("eventType", "OrderCreated");
    // Intentionally wrong: selector expects Integer.
    message.setStringProperty("schemaVersion", "2");
    message.setStringProperty("eventId", "different-id");
    return message;
});
```

The test must prove the producer contract violation is rejected. Do not lock the test to a non-portable reaction like "every broker is guaranteed to throw the exact same exception when comparing String >= Integer." Instead:

- Inspect property types when receiving the raw Message without a selector and verify `schemaVersion` is not a numeric property per contract.
- Run the header/body validator and verify the event ID mismatch is rejected.
- Run the numeric selector and verify the mistyped message is not treated as a valid V2 event; if the broker throws a selector/type error, document that specific version's behavior.

For tests asserting exact Artemis or Classic exceptions, write **provider-specific integration tests** and name them clearly; do not bundle them into the portable contract suite.

## 8. Durable Topic Selectors: Testing Subscription Identity and Backlog

A durable topic subscription's selector is bound to the logical subscription. Therefore you need to test all three phases: subscription creation, publisher sending while subscriber is offline, and subscriber returning with the same identity.

With Artemis, JMS topics require a multicast address. If the test broker disables auto-create, provision this fragment inside the existing `addresses` block of `broker.xml`:

```xml
<address name="orders.events">
    <multicast/>
</address>
```

Durable subscription queues are managed by the broker; verify the subscription queue/binding is created and the test principal has the required permissions.

Example test using the Jakarta JMS API:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DurableSelectorIntegrationTest {
    @org.springframework.beans.factory.annotation.Autowired
    private ConnectionFactory connectionFactory;

    // Run with @SpringBootTest and an Artemis test broker with the topic provisioned.

    @Test
    void durableSubscriptionKeepsOnlyMessagesMatchingItsSelector()
            throws Exception {
        String clientId = "contract-test-" + UUID.randomUUID();
        String subscription = "orders-v2-only";

        // Step 1: create the durable subscription, then go offline.
        try (Connection connection = connectionFactory.createConnection()) {
            connection.setClientID(clientId);
            try (Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE)) {
                Topic topic = session.createTopic("orders.events");
                try (MessageConsumer ignored =
                        session.createDurableConsumer(
                            topic, subscription,
                            "eventType = 'OrderCreated' " +
                            "AND schemaVersion = 2",
                            false)) {
                    // Closing the consumer leaves the durable subscription.
                }
            }
        }

        // Step 2: publish while that durable subscriber is offline.
        try (Connection connection = connectionFactory.createConnection();
             Session session = connection.createSession(
                     false, Session.AUTO_ACKNOWLEDGE)) {
            Topic topic = session.createTopic("orders.events");
            try (MessageProducer producer = session.createProducer(topic)) {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage v1 = session.createTextMessage("v1");
                v1.setStringProperty("eventType", "OrderCreated");
                v1.setIntProperty("schemaVersion", 1);
                producer.send(v1);

                TextMessage v2 = session.createTextMessage("v2");
                v2.setStringProperty("eventType", "OrderCreated");
                v2.setIntProperty("schemaVersion", 2);
                producer.send(v2);
            }
        }

        // Step 3: reconnect with exactly the same client ID and name.
        try (Connection connection = connectionFactory.createConnection()) {
            connection.setClientID(clientId);
            try (Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE)) {
                Topic topic = session.createTopic("orders.events");
                MessageConsumer consumer = session.createDurableConsumer(
                        topic, subscription,
                        "eventType = 'OrderCreated' " +
                        "AND schemaVersion = 2",
                        false);
                try {
                    connection.start();
                    Message received = consumer.receive(3000L);
                    assertNotNull(received);
                    assertEquals("v2",
                            ((TextMessage) received).getText());
                    assertNull(consumer.receive(500L));
                } finally {
                    try {
                        consumer.close();
                    } finally {
                        session.unsubscribe(subscription);
                    }
                }
            }
        }
    }
}
```

This test requires the test broker to have a multicast address/topic and allow durable subscriptions. The consumer creates the subscription first and closes the consumer while keeping the subscription; the publisher sends V1/V2 while the subscriber is offline; upon reopening with the same client ID/name, only V2 matches the selector. At the end, the test unsubscribes to delete the lab subscription and remaining backlog.

**Control point:** if the test fails before cleanup, the subscription can linger on the broker. Use client IDs with unique UUIDs and have a teardown that cleans up abandoned test subscriptions via a management fixture. Never use production client IDs or unsubscribe subscriptions holding business backlog.

### 8.1. Changing a Selector Is a Migration, Not an In-Place Parameter Edit

If the current selector is `schemaVersion = 2` and you now want both V1 and V2, do not open a new consumer with the same durable identity and a different selector expecting the broker to swap rules while keeping the backlog intact. Safe approach:

1. Create a new subscription with a new name/version and the new selector.
2. Verify permissions, backlog, retention, and producer publication windows.
3. Run controlled dual-run or replay/backfill, deduplicating by `eventId`.
4. Reconcile event counts received by the old and new subscriptions.
5. Cut over consumer ownership; unsubscribe the old subscription only after its backlog is processed and the owner confirms.

## 9. Testing Converter Errors and Quarantine

### 9.1. Sending Unparseable Payloads

Malformed JSON or a type ID missing from the allowlist will fail in the converter before the listener method is ever invoked. With a transacted listener, conversion errors typically cause delivery rollback; if the broker retries forever, a single poison message can consume resources.

Example Artemis test address setting for test destinations:

```xml
<address-setting match="test.contract.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>250</redelivery-delay>
    <max-redelivery-delay>1000</max-redelivery-delay>
</address-setting>
```

This fragment inserts into the existing `address-settings` block. The DLQ address/queue must be provisioned and properly bound. Small retry values are for testing only; production needs delays/budgets matching SLAs and downstream capacity.

### 9.2. Failure Cases That Must Have Dedicated Tests

| Case | Input | Expected |
|---|---|---|
| Malformed JSON | TextMessage body missing brace/quote | Converter fails; message rolls back and goes to DLQ after retry budget |
| Non-allowlisted type ID | `_type=java.lang.Runtime` or unknown ID | Converter rejects; never deserializes arbitrary classes |
| Missing type ID | No `_type` in a message requiring typed mapping | Explicit conversion failure |
| Unknown schema version | Body/header version 99 | Not routed to V1/V2 handlers; quarantine or unsupported-version handler |
| Header/body mismatch | Header `schemaVersion=2`, body `schemaVersion=1` | Validator rejects, logs event ID |
| Mistyped property | `schemaVersion` is String | Contract test fails; numeric selector does not treat it as a number |
| Business rejection | Valid payload but order already cancelled | Domain handles rejection/compensation; not treated as a poison message |

Not every error belongs in the same DLQ. You can separate quarantine for contract/schema violations from DLQ for exhausted delivery attempts; any split should record event ID, source address, reason code, and retention.

### 9.3. Replaying After Fixing a Schema

When updating consumers to support a new schema:

- Keep the original logical `eventId` when replaying the same event.
- Check the inbox/business database before applying side effects.
- Replay in small, rate-limited batches and write audit records.
- Verify the DLQ message count decreases **and** valid business effects increase correspondingly.
- Never make converters unconditionally permissive to force unknown payloads into DTOs; validate versions and required fields after deserialization.

## 10. ActiveMQ Classic: Portable Contracts, Separate Broker Tests

JMS selectors are part of the Jakarta/JMS contract, so basic expressions such as `eventType` equality, numeric version comparison, and `IN`/`LIKE`/`IS NULL` are portable. However, converters, client namespaces, destination topology, and broker management must be tested per provider.

| Aspect | Artemis | ActiveMQ Classic |
|---|---|---|
| Client in main examples | Artemis Jakarta client / Spring Artemis starter | Classic client compatible with Jakarta JMS and Spring Boot 3 |
| Queue/topic | Address + ANYCAST/MULTICAST | Classic queue/topic destinations |
| DLQ config | `address-settings`, `dead-letter-address` | Dead-letter strategy in `activemq.xml` |
| Expiry | `expiry-address` and queue bindings | Expiry/dead-letter behavior per Classic policy |
| Selector | JMS selector enforced by broker | JMS selector enforced by broker |
| Management | Artemis `QueueControl`/JMX | Classic destination MBeans/JMX |

Do not copy Artemis `broker.xml` into `activemq.xml`. When testing Classic, use the starter/client matching the Jakarta namespace of your chosen version; never mix legacy `javax.jms` clients with Spring Boot 3. Run the same contract test suite against **each broker profile** to catch parser/selector/provider behavioral differences.

## 11. Contract Test Suite Design Checklist

### Unit tests

- [ ] Deserialize JSON fixtures for every supported schema version.
- [ ] Check required fields, numeric ranges, enum values, timestamps, and business invariants.
- [ ] Check converter type ID allowlist and unknown type IDs.
- [ ] Verify serialization does not accidentally rename fields, stringify numbers, or drop critical fields.
- [ ] Verify consistency of `eventId`, `eventType`, and `schemaVersion` across body and headers.

### Broker integration tests

- [ ] Producer sends the right JMS Message type (`TextMessage`/`BytesMessage`) and converter round-trips to the right DTO.
- [ ] Headers/properties are stored with exact names, casing, and primitive types.
- [ ] Selector equality, numeric comparisons, and `IN`/`LIKE`/`IS NULL` work on a real broker.
- [ ] Messages not matching selectors remain in the proper queue or subscription backlog.
- [ ] Durable topic subscribers preserve selector, client ID, and subscription name across offline/reconnect.
- [ ] Unsupported version selectors do not make messages vanish; quarantine/unsupported-version path exists.
- [ ] Malformed payloads and unknown type IDs roll back / route to DLQ per retry budget.
- [ ] Test queues/DLQs/subscriptions are cleaned up cleanly after reconciliation.

### Release checks

- [ ] Concurrently running producer and consumer versions have a contract compatibility matrix.
- [ ] Breaking schema changes have a new version or migration plan.
- [ ] Selectors do not rely on provider-specific properties if portability is required.
- [ ] Event IDs/PII are not used as metric labels or unnecessary selectors.
- [ ] DLQ/quarantine have owners, retention, replay procedures, and auditing.
- [ ] Suites run separately for Artemis and Classic if the module supports both.

**Conclusion:** Testing schemas, converters, headers, and selectors must cover the entire path of a message. Schemas protect versioned payload meaning; converters ensure bodies map to the right DTOs; headers/properties provide accurately typed metadata for routing; and selectors are enforced by the broker to determine which consumer/subscription receives each message. Combining unit tests with broker integration tests catches "send succeeded but nobody received," misparsed payloads, misfiltering durable subscriptions, and infinite poison-message loops early.
