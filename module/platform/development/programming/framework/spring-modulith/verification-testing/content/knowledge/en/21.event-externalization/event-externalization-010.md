# Preventing internal data from leaking into public events

In a Spring Modulith application, a domain event may carry rich data useful for internal processing: order status, customer email, shipping address, staff notes, risk scoring codes, or references to JPA entities. When the event is **externalized** to Kafka, RabbitMQ, or another messaging system, those fields can cross the application's trust boundary and become data that external consumers inspect, store, or forward.

For example, the `orders` module only intends to announce that an order has shipped, yet serializes `OrderShippedInternal` as-is. The analytics service receives not only `orderId` and `occurredAt`, but also `recipientEmail`, `streetAddress`, and `fraudReviewFlag`. Consumers do not need those fields; once data enters a broker, logs, retry topics, or backups, revoking it is very difficult. This is a **public contract design flaw**, not merely a serializer glitch.

**Preventing internal data from leaking into public events** means intentionally governing **which events are allowed out**, **which fields are permitted in public contracts**, **metadata/headers**, **data retained temporarily for retries**, and **which destinations have access permissions**. Valid JSON formatting or successful compilation does not prove the system leaks no information.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module aims at verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event, database, and integration testing, combined with CI quality gates to block invalid dependencies and regressions. Here, the focus is on **data boundaries and negative tests for what must never be externalized**.

## 1. What counts as "internal data"?

Do not think of internal data solely as a field named `password`. The scope is wider:

| Data category | Examples in `orders` | Why not auto-include in public events? |
| --- | --- | --- |
| **PII / personal info** | Email, phone number, address, full name | Consumers are not necessarily authorized to receive or store it |
| **Secrets / tokens** | API keys, access tokens, payment tokens, credentials | Can enable unauthorized access |
| **Internal decisions** | `fraudReviewFlag`, risk score, internal rule IDs | Exposes control mechanisms or proprietary logic |
| **Operational notes** | Customer support text, staff notes | May hold sensitive data or unverified claims |
| **Persistence models** | JPA entities, repository keys, Hibernate proxies | Creates coupling, may serialize entire object graphs |
| **Internal infrastructure** | Hostnames, private IPs, trace baggage, exception stacks | Not part of business contracts, may expose topology |
| **Indirect identifiers** | Internal user IDs, tracking codes, raw session IDs | Can be linked back to individuals or sessions |

**Principle:** "Not a secret" **does not mean** "safe to publish." An `orderId` or `shipmentId` may seem less sensitive than a full street address, yet can still become identifying data when joined with other datasets. Every field must have a **purpose, authorized consumer, and retention policy**.

## 2. The leak surface does not stop at the JSON payload

An event passes through many points of exposure:

```mermaid
flowchart LR
    O["orders domain"] --> P["Spring event"]
    P --> R["Publication registry<br/>event/payload stored pending send"]
    R --> S["Mapper + serializer"]
    S --> B["Broker value + headers + key"]
    B --> C["Consumer"]
    B --> D["Retry / DLT / replay"]
    P -.-> L["Logs / traces / errors"]
    S -.-> L
    B -.-> M["Retention / backups / monitoring"]
```

To evaluate data safety, examine the **entire path**:

1. Event object published inside the Spring context.
2. Which events the selection policy chooses for externalization.
3. Whether the source event or mapped payload is persisted in the publication registry.
4. Whether the serializer adds fields, type metadata, or nested objects.
5. Whether headers, broker keys, and destinations carry sensitive data.
6. Whether error logs, traces, retries, DLTs, and backups keep copies.
7. Which fields consumers are authorized to receive and store per contract.

A test `assertFalse(json.has("customerEmail"))` on the payload is useful, **yet insufficient** if the adapter puts the email into a Kafka header instead.

## 3. Distinguishing private domain events from integration events

Suppose the `orders` module has two needs:

- Inside the JVM, a business listener needs details to complete operational order handling.
- Outside the JVM, analytics only needs to know **which order shipped, via which carrier code, and when**.

Do not force both groups onto one bloated object.

```mermaid
flowchart TD
    D["orders: OrderShippedInternal<br/>restricted data"] --> M["OrderShippedMapper<br/>selects fields & validates"]
    M --> I["OrderShippedV1<br/>minimal public contract"]
    I --> X["Spring Modulith<br/>externalization adapter"]
    X --> B["Broker orders.shipped.v1"]
    B --> A["Analytics consumer"]
    D -.->|"must not externalize raw object"| Z["Private data"]
```

**Internal domain events** follow the lifecycle of logic changes inside the module. **Integration events** follow the lifecycle of a contract with other consumers; changing fields, types, or semantics may require versioning.

Not every domain event contains PII; ideally **even internal events carry only necessary data**. However, when an event source holds rich data for practical reasons, **separating a public DTO** and using an allowlist mapper remains an essential defensive boundary.

## 4. Anti-example: externalizing a raw JPA entity

A dangerous way to write it:

```java
// ANTI-EXAMPLE: never use as an integration contract.
@Externalized("orders.shipped.v1")
public record OrderShippedBad(
        UUID eventId,
        OrderEntity order
) {}
```

`OrderEntity` might carry:

```text
OrderEntity
  id
  customer.email
  customer.phone
  shippingAddress.street
  shippingAddress.postalCode
  fraudReviewFlag
  internalOperatorNote
  paymentMethod.token
  orderLines[*]
```

Depending on the serializer, a JPA entity can expose object graphs, trigger lazy-relation reads outside transactions, serialize newly added fields unexpectedly, or fail on proxies. Even if the current serializer skips some fields, adding a new getter on the entity in the next refactoring can silently expand the JSON without anyone noticing.

**Never rely on serializer luck or scattered `@JsonIgnore` annotations on entities** to protect external event contracts. Entities are persistence/domain models; public events must be purposefully designed types with an **explicit field allowlist**.

## 5. Setting module boundaries before writing the mapper

With Spring Modulith, you can organize:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderShippedV1.java                # public integration contract
│   ├── package-info.java
│   └── internal
│       ├── OrderShippedInternal.java      # internal event
│       ├── OrderShippedMapper.java        # allowlist mapper
│       ├── OrderShippingService.java      # business transaction
│       └── ShipmentRepository.java        # persistence port
└── reporting
    └── internal
        └── ShipmentReportListener.java
```

Under the default closed module model, `orders` is an application module, the root package `orders` is the default API, and `orders.internal` is not an API for other modules to import freely.

**Ownership rule:** `orders` decides which order events may be published and which information may be disclosed. Neither `reporting` nor a Kafka adapter **should read `orders.internal.OrderEntity`** to assemble external events itself.

If other modules need a dedicated API, design an appropriate `@NamedInterface`; do not make the entire internal model public just because it is "easy to import."

## 6. Illustrative internal event

The following event exists only within `orders.internal`:

```java
// orders/internal/OrderShippedInternal.java
package com.example.shop.orders.internal;

import java.time.Instant;
import java.util.UUID;

record OrderShippedInternal(
        UUID eventId,
        UUID orderId,
        UUID shipmentId,
        Instant occurredAt,
        String carrierCode,
        String recipientEmail,
        String streetAddress,
        String fraudReviewFlag,
        String internalOperatorNote
) {}
```

A `package-private` record cannot be imported by other modules as an API. However, **Java visibility is not a security guarantee**: if a serializer or listener accesses the event object and sends it outward, data can still leak. Spring events are an in-JVM mechanism, **not a confidential vault**.

This example deliberately holds many fields to illustrate when mapping is needed. In real products, also question whether `recipientEmail` or `streetAddress` **even belong inside an internal event**, or whether keeping only a reference and letting authorized listeners look up via a controlled service/port is cleaner.

Especially, **never put payment tokens, API keys, or passwords into events even if intended only for internal use**, whenever avoidable; logs, debuggers, registries, or other listeners can widen exposure.

## 7. Integration events following the allowlist principle

The public DTO declares only approved fields:

```java
// orders/OrderShippedV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.shipped.v1")
public record OrderShippedV1(
        UUID eventId,
        UUID orderId,
        UUID shipmentId,
        String carrierCode,
        Instant occurredAt
) {}
```

There is no `recipientEmail`, `streetAddress`, `fraudReviewFlag`, or `internalOperatorNote`. There is no `OrderEntity`, `CustomerEntity`, `Map<String,Object> internalData`, or vague `extra` field.

`@Externalized` marks the event type selected for externalization per configuration. The value `"orders.shipped.v1"` in the example is the desired route/destination; how it maps to a Kafka topic, AMQP exchange/routing, or JMS destination **depends on the adapter and version**.

**Once v1 is published, this record is a contract.** Every field addition must go through reviews for purpose, data authorization, schema compatibility, and payload testing; never treat adding a getter as harmless.

## 8. Pure Java mapper: copy only what is permitted

```java
// orders/internal/OrderShippedMapper.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderShippedV1;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

final class OrderShippedMapper {

    private static final Set<String> ALLOWED_CARRIERS =
            Set.of("POST", "EXPRESS");

    OrderShippedV1 toPublicEvent(OrderShippedInternal source) {
        Objects.requireNonNull(source, "source");

        var eventId = Objects.requireNonNull(
                source.eventId(), "eventId");
        var orderId = Objects.requireNonNull(
                source.orderId(), "orderId");
        var shipmentId = Objects.requireNonNull(
                source.shipmentId(), "shipmentId");
        var occurredAt = Objects.requireNonNull(
                source.occurredAt(), "occurredAt");

        String carrierCode = Objects.requireNonNull(
                source.carrierCode(), "carrierCode")
                .trim()
                .toUpperCase(Locale.ROOT);

        if (!ALLOWED_CARRIERS.contains(carrierCode)) {
            throw new IllegalArgumentException(
                    "Unsupported public carrier code");
        }

        return new OrderShippedV1(
                eventId,
                orderId,
                shipmentId,
                carrierCode,
                occurredAt
        );
    }
}
```

Key properties:

1. **Reads only the five contracted fields.** No `BeanUtils.copyProperties(source, target)` or converting the whole object to a `Map` and deleting a few keys.
2. **Never references** `source.recipientEmail()`, `source.streetAddress()`, `source.fraudReviewFlag()`, or `source.internalOperatorNote()`.
3. **Normalizes carrier code** into a valid public set. In the example, `POST` and `EXPRESS` are placeholders; real products need codes agreed upon with consumers.
4. **Never mints new IDs or timestamps** during mapping. Retries of the same event must keep `eventId` and `occurredAt` stable.
5. **Fails closed on invalid required data.** Never substitute `"UNKNOWN"` or fall back to emitting the raw source event when the mapper errors.

Because the mapper touches no database, HTTP, logs, or brokers, unit tests can verify the entire conversion **without a Spring context**.

## 9. How allowlisting beats blacklisting

Two strategies:

```java
// Avoid: copy everything then remove a few known fields.
Map<String, Object> payload = objectMapper.convertValue(
        internalEvent, new TypeReference<>() {});
payload.remove("recipientEmail");
payload.remove("streetAddress");
// What about fraudReviewFlag, internalOperatorNote, or future fields?
```

```java
// Prefer: build the public contract from explicitly approved fields.
return new OrderShippedV1(
        source.eventId(),
        source.orderId(),
        source.shipmentId(),
        publicCarrierCode,
        source.occurredAt()
);
```

A **blacklist** knows only the fields caught today. When the domain model adds `internalDiscountReason` tomorrow, it can slip straight to the broker if copy/serialization is permissive.

An **allowlist** fixes exactly five fields; adding internal fields never expands the public payload automatically. To publish a new field, a developer is forced to **explicitly modify the public contract** and run reviews/tests.

`@JsonIgnore` and `@JsonView` still have uses in JSON systems, yet should never be treated as the **sole boundary** protecting the entire pipeline. Other serializers, mappers, header adapters, or alternate serialization paths can ignore Jackson annotations.

## 10. Be careful with `Map<String,Object>` and open structures

A contract like:

```java
public record UnsafePublicEvent(
        UUID eventId,
        Map<String, Object> attributes
) {}
```

can turn out-of-JVM events into an "arbitrary data bucket":

```json
{
  "eventId": "a1b2c3d4-0000-4000-8000-000000000001",
  "attributes": {
    "carrierCode": "POST",
    "recipientEmail": "example@example.test",
    "fraudReviewFlag": "MANUAL_REVIEW"
  }
}
```

This is an **example of forbidden data**, not a standard payload. Using `Map` is valid when the contract genuinely defines a governed set of extensions with validation/schemas, yet if every feature team can invent arbitrary keys, matching allowlist, classification, and review controls are needed.

**Never use `Object`, `Map`, or `JsonNode` as a shortcut to dodge schema governance.** For public events, an explicit record/DTO is far easier to control.

## 11. Nested DTOs must also be reviewed field by field

Even when the top-level event omits `customerEmail`, a nested DTO can expose it:

```java
// Anti-example:
public record OrderShippedBad(
        UUID eventId,
        ShipmentDetails details
) {}

public record ShipmentDetails(
        UUID shipmentId,
        String carrierCode,
        Address recipientAddress,
        String recipientPhone
) {}
```

If consumers only need shipping status, never send `Address` or phone numbers simply because they sit inside an existing value object.

For allowed nested contracts, tests must inspect the structure **recursively**, not just top-level field names:

```text
OrderShippedV1
  eventId
  orderId
  shipmentId
  carrierCode
  occurredAt

Forbidden:
  recipientAddress
  customer
  paymentDetails
  internalMetadata
  entityGraph
```

Likewise, avoid stuffing an entire domain entity into an innocuously named field like `details` or `context`.

## 12. Publishing mapped events: keeping two semantic layers clear

Example service inside `orders.internal`:

```java
// orders/internal/OrderShippingService.java
package com.example.shop.orders.internal;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderShippingService {

    private final ShipmentRepository shipments;
    private final ApplicationEventPublisher events;
    private final Clock clock;
    private final OrderShippedMapper mapper = new OrderShippedMapper();

    OrderShippingService(
            ShipmentRepository shipments,
            ApplicationEventPublisher events,
            Clock clock) {
        this.shipments = shipments;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    UUID markShipped(
            UUID orderId,
            UUID shipmentId,
            String carrierCode,
            String recipientEmail,
            String streetAddress,
            String fraudReviewFlag,
            String internalOperatorNote) {

        // Production: validate transitions/idempotency, check state,
        // save shipment under the right transaction manager.
        shipments.markShipped(orderId, shipmentId);

        var internal = new OrderShippedInternal(
                UUID.randomUUID(),
                orderId,
                shipmentId,
                clock.instant(),
                carrierCode,
                recipientEmail,
                streetAddress,
                fraudReviewFlag,
                internalOperatorNote
        );

        // Only if an internal listener genuinely needs the rich event:
        events.publishEvent(internal);

        // Only the allowlisted public DTO is externalized.
        events.publishEvent(mapper.toPublicEvent(internal));

        return internal.eventId();
    }
}
```

Minimal internal port representing the dependency:

```java
// orders/internal/ShipmentRepository.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface ShipmentRepository {
    void markShipped(UUID orderId, UUID shipmentId);
}
```

A real application needs repository implementations, `Clock`, test data, and state-transition rules. The code above **illustrates the mapping boundary**, not a complete production shipment workflow with transactions/idempotency.

**Pay special attention to the two events:** `OrderShippedInternal` serves only in-JVM listeners if truly needed and **must not be selected for externalization by policy**; `OrderShippedV1` has a public contract and is selected for sending. If no internal listener needs email/address, it is even better **not to publish `OrderShippedInternal` containing those fields at all**; map directly from business data inside the service and publish only the public event.

Never combine a broad selector with `@Externalized` in a way that causes **the internal event to be emitted too**, or sends two representations not explicitly defined as an intentional change.

## 13. An even worse bug: sending before transaction commit

`OrderShippingService.markShipped(...)` carries `@Transactional`, yet `events.publishEvent(...)` runs **inside the transaction**; that does not automatically prove the broker only receives the message after commit.

If a plain `@EventListener` calls the Kafka producer immediately and the database then rolls back, consumers see a "shipped" order that does not exist in committed state:

```text
BEGIN DB transaction
  mark order SHIPPED
  publish Spring event
  listener calls broker immediately
  broker receives OrderShippedV1
  exception -> ROLLBACK
```

Verify the **transaction-aware externalization adapter**, Event Publication Registry, and rollback behavior for your actual stack. `@TransactionalEventListener(AFTER_COMMIT)` is a helpful Spring mechanism for post-commit handling, yet **a standalone post-commit listener does not guarantee durable recovery if the process dies between commit and listener execution**.

For public events, **data correctness and timing correctness** are two separate verification layers:

- Events contain only approved fields.
- Events describe only committed business facts per contract.

## 14. Alternative approach: mapping in externalization configuration

Instead of publishing two Spring event types, you can choose another architecture:

1. Business module publishes one internal domain event.
2. Externalization config **selects the allowed type**.
3. Mapping config transforms **domain event → integration payload**.
4. Adapter routes and serializes the mapped payload.

Spring Modulith versions offer programmatic externalization configuration APIs around `EventExternalizationConfiguration` and selection/mapping/routing options; **consult the exact version's API** before using.

The pseudocode below is **not copy-pasteable Java API**:

```text
externalization selection:
  type = OrderShippedInternal ONLY

mapping:
  OrderShippedInternal -> OrderShippedV1
  allow fields: eventId, orderId, shipmentId, carrierCode, occurredAt

route:
  orders.shipped.v1

do not externalize:
  other internal events
```

**Different risk from publishing the DTO directly:** depending on implementation, the publication registry may store the **source event containing sensitive data before mapping**. Additionally, the mapped payload may not appear as a separate Spring application event in `PublishedEvents`; tests must match the architecture actually used.

If the domain event contains PII or secret notes, determine **when the mapper runs and where the source is persisted**. An event kept clean on Kafka can still leak in the registry database, error logs, or snapshots/test artifacts.

## 15. Avoid selectors that "send every event in a package"

A risky policy:

```text
externalize every event under com.example.shop.orders
```

Today the package holds only `OrderShippedV1`; tomorrow a developer adds:

```java
record FraudReviewCompletedInternal(
        UUID orderId,
        String riskReason,
        String reviewerNote
) {}
```

If a broad selector fails to distinguish intended public events, the new event type can be externalized unintentionally.

Use **type/contract-approved selection** (e.g., `@Externalized` on public DTOs with no selector expanding beyond the marker), or a centrally governed type allowlist backed by negative tests.

**Tests must prove both sides:**

- `OrderShippedV1` is sent properly.
- `OrderShippedInternal` and other sensitive events **are never sent**, even when published in the JVM.

Do not merely assert "the topic has one event," because the sensitive event could have been sent to another topic or secondary route.

## 16. Event types and Java packages are not access control

Making a record `public` in `orders` lets other Java modules reference it as an API, yet **public Java visibility does not mean every external system is permitted to consume it**.

Conversely, a `package-private` record or one inside `orders.internal` **is not automatically shielded from serialization** if infrastructure accesses the object via reflection or custom mappers.

Distinguish three controls:

| Layer | Typical tools | What does it protect? |
| --- | --- | --- |
| Java/module boundaries | Spring Modulith, `ApplicationModules.verify()`, `@NamedInterface` | Which modules import another module's API/implementation |
| Event externalization selection | `@Externalized` or approved selector policy | Which event types leave the JVM |
| Data security | Contract field allowlists, ACLs, encryption, retention, and tests | Who receives which fields, where, and for how long |

**No layer fully replaces the others.** A cycle-free architecture can still leak PII; a clean JSON payload can still be published to a topic accessible to unauthorized consumers.

## 17. Risks from metadata, headers, and broker keys

Even when the payload contains only safe fields:

```json
{
  "eventId": "15312d2d-2f71-42fa-b8bf-1c07b4c0052c",
  "orderId": "1e1cbd25-0e58-4e7a-93aa-fd9a5450fa82",
  "shipmentId": "e23cd7eb-d8b3-49e8-8bed-c51bf0eb4654",
  "carrierCode": "POST",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

an adapter might attach headers that must not be exposed:

```text
# Anti-example of headers FORBIDDEN on the broker:
recipientEmail: customer@example.test
internalFraudFlag: MANUAL_REVIEW
internalOperatorNote: call-before-delivery
```

Message keys, Kafka headers, AMQP properties, CloudEvents extensions, trace baggage, or routing labels are all **data traveling with the message**. Consumers, broker tooling, log collectors, and DLTs can store them.

**Policy:** allow a minimal header set such as `eventType`, `schemaVersion`, `correlationId` where appropriate; verify necessity and sensitivity of each value. Using `orderId` as a key for ordering does not mean it is completely non-sensitive; review topic read permissions and linkability risks.

`@Externalized("orders.shipped.v1")` also **does not automatically set the Kafka key to `orderId`**. Keys and routes must be tested against the real adapter/broker.

## 18. Destinations, topics, and consumer authorization

If an event goes to a topic subscribed by multiple system teams, **every field in payloads or headers must be authorized for sharing with all those consumers** under real policy.

Examples:

| Destination | Intended consumer | Appropriate data |
| --- | --- | --- |
| `orders.shipped.v1` | Analytics/fulfillment reporting | Event ID, order ID, shipment ID, carrier code, occurredAt |
| `delivery.label.requests` | Authorized shipping service | May need address, via a separate contract and ACL |
| `risk.review.internal` | Authorized internal service | Minimal risk info only under dedicated policy |

**Never treat a public analytics event as a shortcut to send street addresses to a label-printing service.** If one consumer legitimately needs PII, create a **separately authorized contract/destination** or an authenticated/authorized API. Data processing permissions must rest on purpose, regulations, and organizational policy—not because a developer team found it "convenient."

Transport encryption and broker ACLs are necessary protections, yet **do not fix publishing excess data**. A consumer authorized on the topic still receives every unnecessary field sent by the producer.

## 19. "Anonymous" and "omitted email" are not the same

Suppose the producer omits `recipientEmail` yet keeps `orderId`. A consumer can join `orderId` against another database and identify the customer. Depending on context, the event may remain **data linkable to an individual**.

Use terminology accurately:

- **Data minimization:** send only truly needed fields.
- **Pseudonymization:** replaces direct identifiers with codes, while linkage keys to re-identify may still exist.
- **Anonymization:** no longer identifiable under applicable evaluation criteria; **never inferred** merely by dropping one field.
- **Encryption:** protects data under specific conditions without erasing purpose or authorization requirements.

Never advertise `OrderShippedV1` as "anonymous" solely because email/address are omitted. Data classification and privacy/security reviews in the deployment context are required.

## 20. The Publication Registry may store events before mapping

Spring Modulith's **Event Publication Registry** can track publications to targets and support resubmission when configured with suitable persistence. For event externalization, ask:

```text
Internal event containing email/address
    |
    v
Does registry persist source event?
    |
    v
Adapter maps public DTO later?
    |
    v
Broker payload has no email
```

**A clean broker payload does not prove the registry database is clean.** How source events, serialization, mapping, and completion are stored **depends on version/adapter/storage**; never assume every implementation stores only the mapped payload.

If you intentionally publish a PII-free `OrderShippedV1` for externalization, the registry entry for the public target reduces sensitive data risk compared to storing `OrderShippedInternal`, **yet you must still inspect internal listeners, other publications, and logging**.

Verify:

1. Which event types the registry actually records.
2. What data representation publication records hold and whether sensitive fields appear.
3. Who has read access to tables/stores, backups, and dumps?
4. How retention and cleanup work for completed/incomplete records?
5. On resubmission, is the event re-mapped or is a stored payload reused? Could data drift?
6. When serialization fails, do exceptions/logs expose the raw source event?

Never write SQL guessing `payload` or `status` columns of the registry; use the official schemas/APIs **for the exact version deployed**.

## 21. Dead-letter queues, retry topics, and backups are also publications

When a consumer fails to process a message, the transport may route it to a **dead-letter topic/queue (DLT/DLQ)**. If the producer sent excess PII in the original message, that data can end up in:

- Original topics/queues and replicas.
- Retry topics/queues or DLTs/DLQs.
- Broker retention and backups.
- Consumer error logs, traces, and alert payloads.
- Operator message replay/export tools.

The goal is not merely "production consumer UI hides the email," but **preventing the email from entering external systems when unnecessary**.

If a destination is authorized to carry sensitive data, apply proper ACLs, encryption, retention, and auditing **across both original topics and retry/DLQs**. Never skip security on DLTs simply because they are "only for errors."

For producer retries, registry/outbox storage also requires access controls, retention limits, and incident procedures matching the data actually stored.

## 22. Logs, traces, and exceptions often leak events without a broker

Java records auto-generate `toString()` displaying all record components:

```java
// Anti-example inside orders:
logger.info("Shipping event: {}", internalEvent);
```

With `OrderShippedInternal`, that log line can print email, address, risk flag, and notes. Those fields flow into centralized logging, APM, trace exports, error monitoring, or incident reports.

Log **minimal approved values** instead:

```java
logger.info(
        "Order shipped eventId={} orderId={} shipmentId={}",
        publicEvent.eventId(),
        publicEvent.orderId(),
        publicEvent.shipmentId()
);
```

Even `orderId`/`shipmentId` require data classification and log access controls. Never log `recipientEmail` just for quick lookup when ID-based lookup tools already exist.

### Mapper errors can leak too

Do not throw:

```java
throw new IllegalArgumentException(
        "Cannot map internal event: " + internalEvent
);
```

because the message can embed the entire `toString()` of the source event. Use **static, classifiable error messages** like `"Unsupported public carrier code"` alongside controlled logging of `eventId`. Exception causes/stacks exported to telemetry must also follow data classification policies.

**Never rely on dumping full serialized events to logs as your only test tool**; logs can leak sensitive data even before a broker is involved.

## 23. Public data types can still be unsafe due to meaning

Adding a field does not become a leak only when its name contains `internal`.

Example:

```json
{
  "orderId": "1e1cbd25-0e58-4e7a-93aa-fd9a5450fa82",
  "recipientRegion": "DISTRICT-7",
  "deliveryInstruction": "Leave at back entrance",
  "riskTier": "HIGH"
}
```

`recipientRegion` may be needed for aggregate statistics, yet `deliveryInstruction` reveals operational location details, and `riskTier` may expose sensitive assessments. Both can leak private information even though their JSON types are plain `string`s.

**Schema validation protects data shape, not usage appropriateness.** A schema-valid field can still violate privacy, security, or data minimization policies.

When reviewing a field, answer at minimum:

1. Which consumer uses the field?
2. Which business purpose requires it?
3. Can the field be linked to an individual or private activity?
4. Is there a less granular representation?
5. How long must it live in brokers/logs/backups?
6. Who approves and owns changes to it?

## 24. Mapper unit tests: verifying content and stability

Because `OrderShippedMapper` is plain Java, test it without Spring:

```java
// src/test/java/com/example/shop/orders/internal/OrderShippedMapperTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.*;

import com.example.shop.orders.OrderShippedV1;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderShippedMapperTests {

    private final OrderShippedMapper mapper =
            new OrderShippedMapper();

    @Test
    void mapsOnlyPublicFieldsAndKeepsIdentity() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID shipmentId = UUID.randomUUID();
        Instant occurredAt =
                Instant.parse("2026-11-26T02:00:00Z");

        var internal = new OrderShippedInternal(
                eventId,
                orderId,
                shipmentId,
                occurredAt,
                " post ",
                "private@example.test",
                "Private delivery street",
                "MANUAL_REVIEW",
                "Operator note: internal only"
        );

        OrderShippedV1 actual = mapper.toPublicEvent(internal);

        assertEquals(eventId, actual.eventId());
        assertEquals(orderId, actual.orderId());
        assertEquals(shipmentId, actual.shipmentId());
        assertEquals(occurredAt, actual.occurredAt());
        assertEquals("POST", actual.carrierCode());
        assertEquals(actual, mapper.toPublicEvent(internal));
    }

    @Test
    void rejectsUnknownCarrierWithoutEchoingInput() {
        var internal = new OrderShippedInternal(
                UUID.randomUUID(),
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-26T02:00:00Z"),
                "secret-unapproved-carrier",
                "private@example.test",
                "Private delivery street",
                "MANUAL_REVIEW",
                "Internal note"
        );

        var error = assertThrows(IllegalArgumentException.class,
                () -> mapper.toPublicEvent(internal));

        assertFalse(error.getMessage().contains("private@example.test"));
        assertFalse(error.getMessage().contains("secret-unapproved"));
    }
}
```

This test verifies **accurate content and determinism**; even if the mapper is invoked again during a retry, it does not mint a new `eventId` or timestamp.

**Note:** validating `carrierCode` alone does not replace data classification. Even a valid carrier code must be authorized for publication by policy.

## 25. Structural tests: the public DTO has exactly five fields

Stronger than asserting a few known sensitive fields are missing is **locking the structural allowlist**:

```java
// Added to OrderShippedMapperTests:
@Test
void publicContractHasOnlyApprovedRecordComponents() {
    java.util.Set<String> actual =
            java.util.Arrays.stream(
                    com.example.shop.orders.OrderShippedV1.class
                            .getRecordComponents())
                    .map(java.lang.reflect.RecordComponent::getName)
                    .collect(java.util.stream.Collectors.toSet());

    assertEquals(
            java.util.Set.of(
                    "eventId",
                    "orderId",
                    "shipmentId",
                    "carrierCode",
                    "occurredAt"),
            actual);
}
```

If a developer adds `recipientEmail` or an unapproved "harmless" field, the test **fails immediately**, forcing the team to review the contract.

This is a **tripwire**, not automatic approval authority. A developer can update the test alongside the new field; therefore combine it with code reviews, schema governance, and real broker representation tests.

Reflection checks cover only **record components**. Custom serializers, Jackson mixins, virtual properties, or message headers can still add data elsewhere; subsequent sections test those paths.

## 26. JSON tests: assert the exact field list, not just forbidden strings

With Jackson, serialization tests can assert **the JSON output contains only the five approved keys**:

```java
// src/test/java/com/example/shop/orders/internal/OrderShippedJsonTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.*;

import com.example.shop.orders.OrderShippedV1;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderShippedJsonTests {

    private final ObjectMapper jsonMapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    @Test
    void serializedEventContainsOnlyApprovedFields() throws Exception {
        var internal = new OrderShippedInternal(
                UUID.randomUUID(),
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-26T02:00:00Z"),
                "POST",
                "private@example.test",
                "Private delivery street",
                "MANUAL_REVIEW",
                "Operator-only note"
        );

        OrderShippedV1 publicEvent =
                new OrderShippedMapper().toPublicEvent(internal);

        String wireJson = jsonMapper.writeValueAsString(publicEvent);
        JsonNode node = jsonMapper.readTree(wireJson);

        Set<String> keys = new HashSet<>();
        node.fieldNames().forEachRemaining(keys::add);

        assertEquals(
                Set.of("eventId", "orderId", "shipmentId",
                       "carrierCode", "occurredAt"),
                keys);
        assertEquals("POST", node.get("carrierCode").asText());
        assertEquals("2026-11-26T02:00:00Z",
                node.get("occurredAt").asText());

        assertFalse(wireJson.contains("private@example.test"));
        assertFalse(wireJson.contains("Private delivery street"));
        assertFalse(wireJson.contains("MANUAL_REVIEW"));
        assertFalse(wireJson.contains("Operator-only note"));
    }
}
```

**Strength:** the test combines both an **exact allowlist** and **sentinel values**. If an unexpected field slips into JSON, the key assertion fails; if data leaks in an unexpected representation, sentinel assertions also help catch it.

**Limitation:** the test's `ObjectMapper` is an illustrative configuration. Spring Boot or the broker adapter may use a **different `ObjectMapper`/message converter**, Avro/Protobuf, or a custom serializer. Test serialization using **actual production configuration** and ultimately **real wire messages on the transport**.

## 27. JSON Schema: locking the public payload to an allowlist

An illustrative JSON Schema for the **flat payload**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.org/shop/order-shipped-v1.json",
  "title": "OrderShippedV1",
  "type": "object",
  "required": [
    "eventId",
    "orderId",
    "shipmentId",
    "carrierCode",
    "occurredAt"
  ],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "orderId": { "type": "string", "format": "uuid" },
    "shipmentId": { "type": "string", "format": "uuid" },
    "carrierCode": {
      "type": "string",
      "enum": ["POST", "EXPRESS"]
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": false
}
```

`additionalProperties: false` expresses a **strict producer schema**: no fields outside the approved set. A producer emitting `customerEmail`, `internalMetadata`, or unfamiliar nested keys fails this schema.

**Compatibility note:** a strict producer schema does not force every consumer to reject unknown fields. A v1 consumer configured to ignore extended fields can upgrade more smoothly, while the producer still reviews new fields before publishing. Changing `additionalProperties` or adding schema fields must go through versioning/approval, never silently widening publication scope.

Depending on the JSON Schema validator, `format: "uuid"`/`"date-time"` may require enabling explicit format checking; test the real validator. A valid schema **does not guarantee** the event goes to the right topic or that headers omit PII.

## 28. Negative tests: internal events must never be externalized

Suppose the code publishes **both Spring events**:

```text
OrderShippedInternal     -> in-JVM only
OrderShippedV1           -> sent to broker
```

Negative tests must verify the internal event **has no outbound path**. A simple structural check:

```java
// Place test in orders.internal package to access the internal type.
@Test
void internalEventIsNotDirectlyMarkedForExternalization() {
    assertNull(
            OrderShippedInternal.class.getAnnotation(
                    org.springframework.modulith.events.Externalized.class)
    );
}
```

**This is only a basic tripwire**, not complete proof: an **overly broad programmatic selector** could still externalize `OrderShippedInternal` even without `@Externalized`. Inspect actual selection configuration for your version and run **broker integration tests**.

Full tests should assert:

1. When the service publishes both events, `OrderShippedV1` appears at the **approved destination**.
2. `OrderShippedInternal` **never appears** on the broker, including any secondary routes an externalization policy could create.
3. JSON/headers/keys **contain none of the forbidden fields or sensitive sentinel values**.
4. Another internal event newly added to `orders.internal` is likewise not selected without an explicit publication policy.
5. When the serializer fails, the system **does not fall back to serializing the raw source event**.

**Never treat "read nothing for 1 ms" as absolute proof.** With asynchronous pipelines, use isolated test consumers, finite timeouts, and selector/adapter configuration verification.

## 29. What scope does `@ApplicationModuleTest` verify?

A module test can prove `orders` publishes the right public event, yet does not prove the broker sent it:

```java
// src/test/java/com/example/shop/orders/internal/OrderShippingEventsTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderShippedV1;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderShippingEventsTests {

    @Autowired
    OrderShippingService service;

    @Test
    void publishesPublicContractWithoutDroppingIdentity(
            PublishedEvents events) {

        service.markShipped(
                UUID.randomUUID(),
                UUID.randomUUID(),
                "POST",
                "private@example.test",
                "Private delivery street",
                "MANUAL_REVIEW",
                "Operator note"
        );

        assertThat(events.ofType(OrderShippedV1.class)).hasSize(1);
        assertThat(events.ofType(OrderShippedInternal.class)).hasSize(1);
    }
}
```

The test needs `ShipmentRepository`, `Clock` beans, and real business data/transactions or valid test fixtures. This snippet only outlines a module test structure; it is not a standalone compilable project.

Set expectations accurately:

- `PublishedEvents` confirms Spring events **were published inside the application context**.
- It does not confirm whether the internal event **was picked up by a selector**.
- It does not prove what payload Kafka received, which headers appeared, or the publication registry state.

If choosing **mapping inside the adapter** and publishing only `OrderShippedInternal`, `OrderShippedV1` may **not exist as a Spring application event**; in that case `PublishedEvents` tests inspect the source event, while mapped outbound payloads are verified in adapter/broker tests.

## 30. Broker integration tests are the strongest barrier

To verify what public data actually crosses the boundary, use Kafka/RabbitMQ Testcontainers or an equivalent test broker with the **real externalization adapter and serializer**:

```text
Given:
  orders module and externalization adapter properly configured
  test broker has destination orders.shipped.v1
  test consumer/queue is isolated with finite timeout
  internal event contains sentinel values:
    recipientEmail = "private@example.test"
    streetAddress = "Private delivery street"
    fraudReviewFlag = "MANUAL_REVIEW"
    internalOperatorNote = "Operator-only note"

When:
  markShipped business transaction COMMITs

Then:
  broker holds valid OrderShippedV1 per contract
  eventId/orderId/shipmentId/occurredAt preserved
  payload has exactly the 5 approved fields
  carrierCode normalized per policy
  headers and message key contain no sentinel values
  internal event does not appear on other outbound routes
  serializer/type metadata do not expose internal class or field names

And:
  transaction rollback emits no false "shipped" event
```

**Inspect both real body and metadata.** If using Avro/Protobuf, deserialize with the system's schema and inspect actual fields/headers; never assume Java record values equal the wire bytes the broker receives.

For Kafka, verify topic/key/headers/serialized value. For AMQP, verify exchange/routing/queue/properties/body. Never assume `@Externalized("orders.shipped.v1")` automatically sets message keys, content types, or ACLs.

### Avoiding false negatives

If the test consumer receives no sensitive event, it might be due to **subscribing with the wrong consumer group/offset**, not because the selector is safe. Combine:

- Positive assertions that the public event reached its destination.
- Negative assertions with reasonable timeouts and test isolation.
- Inspection of loaded selector/route policies.
- Checks on which destinations the adapter is authorized to send to.

No single test proves every future production configuration, yet it can block identified leak paths.

## 31. Checking the Event Publication Registry when persistence is required

If the pipeline uses a **persistent Event Publication Registry**, add integration tests checking:

| Scenario | Data protection goal |
| --- | --- |
| Public `OrderShippedV1` registered | Publication record aligns with contract and storage policy |
| Internal `OrderShippedInternal` not selected for externalization | No broker publication created from the sensitive type |
| Broker outage | Retained publication/serialized form contains no disallowed fields outside policy |
| Recovery/resubmission | Event resent with approved public payload |
| Serializer failure | Error records/logs do not dump the full internal event |
| Cleanup/retention | Publications are not retained indefinitely beyond policy |

**Do not conclude the registry is clean just because the broker message is clean.** Especially with mapping during externalization, source events may be stored prior to transformation. If persisting an internal event containing PII is unavoidable, it needs separate access permissions, retention limits, and usage justification.

A common risk-reducing pattern is **creating and publishing the minimal integration event right inside the transaction**, so outbound target publications do not need to retain raw sensitive domain events. Even so, tests must inspect the concrete registry mechanism rather than inferring from diagrams.

## 32. Security must align with rollbacks and retries

Data-leak testing cannot ignore transactions:

```text
BEGIN transaction
  Order -> SHIPPED
  publish OrderShippedV1 (safe payload)
  exception -> ROLLBACK

Expected:
  DB does not commit SHIPPED state
  broker receives no "shipped" as a successful business fact
  registry holds no publication capable of falsely retrying
```

With Spring's test-managed transactions, `@Transactional` tests normally roll back by default. Hence tests using only `PublishedEvents` can pass while `AFTER_COMMIT` listeners/adapters never execute. Use `TestTransaction.flagForCommit()/end()` and `flagForRollback()/end()` to drive transactions when needed.

**Two properties must be tested separately:**

1. No false event emitted on rollback.
2. No internal data leaked on real commit and externalization.

A test with a clean payload sent **before commit** still fails consistency; a test with proper after-commit timing yet carrying an email in the payload still fails security.

## 33. Architectural rules with `ApplicationModules.verify()`

Spring Modulith enforces type dependencies between application modules. For example, `reporting` must not import `orders.internal.OrderShippedInternal` just to read an address if that is not part of `orders`'s public API.

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void architectureIsValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable architectural rules such as **no dependency cycles**, **no access to internal implementations outside published APIs**, and **compliance with `allowedDependencies` if declared**.

It guards **Java-level module boundaries**, yet **does not replace payload privacy tests**:

- A Java API exposing only `OrderShippedV1` can still have a custom serializer attach sensitive headers.
- `ApplicationModules.verify()` passing does not prove topic ACLs are right.
- Kafka broker tests passing do not prove `reporting` isn't illegally importing `orders.internal`.

To prevent dependency cycles, let `orders` own integration contracts while in-JVM adapters/consumers depend unidirectionally on the `orders` API. Never let `orders` import `reporting.internal` to assemble analytics payloads tailored to consumer internals.

## 34. Named interfaces and `allowedDependencies`

If an in-JVM consumer module should only access an event API, design a named interface instead of opening too broadly:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

When using this layout, place **public event contracts** in `orders.events` and declare the module dependency:

```java
// reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.reporting;
```

**This is an alternative layout** to placing `orders.OrderShippedV1` in the root package; to adopt it, **move the DTO's package/imports consistently in the real project**. Do not assume a record still living in `orders` automatically belongs to `orders::events`.

Architectural goal: `reporting` can read the `orders.events.OrderShippedV1` contract without arbitrarily using `orders.internal.ShipmentRepository` or `OrderShippedInternal`.

**Limitation:** named interfaces are Java module rules, not broker authorization policies or PII classifiers. Separate security layers and data tests remain necessary.

## 35. Governing schema evolution and leak-prone changes

Suppose a developer wants to add `deliveryZone` to `OrderShippedV1` for delivery-region analytics. Technically, it may be a plain JSON string field. Privacy-wise, `deliveryZone` might be granular enough to identify an address or tiny group.

**Before merging**, require:

1. Consumer owner explains why `deliveryZone` is needed.
2. Data owner assesses allowed granularity (district/region rather than street address).
3. Review API/schema version and compatibility with older consumers.
4. Update unit-test allowlists and approved JSON Schemas.
5. Test real broker payloads, headers, DLTs, and registry where applicable.
6. Update data catalog, access rights, and retention.

**Adding an optional field** may be wire-schema compatible yet **incompatible with data publication permissions**. CI schema compatibility passing does not mean privacy/security review passed.

Conversely, changing `carrierCode` from `POST` to an internal code embedding confidential vendor info is a semantic change needing review, even if the JSON field name stays unchanged.

## 36. Checking access permissions and infrastructure configuration

Keeping payloads minimal is the first line of defense, yet transport configuration is still required:

- **Authentication/authorization:** which producers may publish and which consumers may subscribe to topics/queues?
- **Least privilege:** never grant read access to every topic just because a service uses Kafka.
- **Encryption in transit:** appropriate TLS/transport protection.
- **Encryption at rest:** broker storage, registry DB, backups, and DLTs as required.
- **Retention:** event/publication/log retention aligned with purpose and regulations.
- **Data catalog/ownership:** who owns event schemas and consumer lists?
- **Audit:** can ACL changes, schema changes, and resubmissions/replays be audited per process?

Never use encryption as an excuse to shove an entire `OrderEntity` into an event; once decrypted, consumers still receive unneeded data.

Avoid putting credentials, tokens, or personal data directly into **topic names, partition keys, error messages, or tracing baggage**, since metadata gets recorded in many places outside payloads.

## 37. Intentional regression test scenarios

To verify quality gates actually catch leaks, try simulating changes in a test branch:

| Simulated change | Which test must fail? |
| --- | --- |
| Add `recipientEmail` to `OrderShippedV1` | Record component allowlist + JSON field allowlist |
| Use `OrderEntity` instead of DTO | Schema/serialization + architecture review |
| Add email to Kafka header | Broker metadata negative test |
| Selector picks all of `orders.internal` | Broker/selector negative test |
| Log `internalEvent.toString()` | Log/data-leak policy test or static analysis |
| Externalize before DB commit | Rollback/broker integration test |
| Mapper falls back to raw event on exception | Mapping failure negative test |
| DLT lacks ACL | Infrastructure security configuration check |
| Add unknown carrier code | Mapper validation test |
| Replay event through new serializer exposing fields | Registry/replay contract test |

Not every check runs in JUnit: broker permissions and retention may live in IaC/policy-as-code, and log/PII scans may combine automation with human review. What matters is **clear ownership and verifiable evidence**.

## 38. CI quality gate: protecting both modules and data

A pipeline fitting the module:

```text
Pull request
    |
    v
Compile + mapper unit tests
    |-- Public DTO has exact field allowlist?
    |-- ID/time preserved, carrier validated?
    '-- Error messages don't leak raw input?
    |
    v
Schema + serialization contract tests
    |-- JSON/Avro/Protobuf payload accurate?
    '-- No forbidden fields/metadata?
    |
    v
ApplicationModules.verify()
    |-- No cycles?
    '-- No illegal imports of orders.internal?
    |
    v
@ApplicationModuleTest + PublishedEvents
    '-- Business service emits right contract event?
    |
    v
Broker integration (positive + negative)
    |-- Public event goes to right route?
    |-- Internal event NOT externalized?
    '-- Body/key/headers hold no forbidden info?
    |
    v
Transaction + registry + replay tests
    |-- Rollback emits no false facts?
    '-- Pending/retry data does not leak per policy?
    |
    v
Security/IaC + human review
    |-- Topic/queue/registry/DLT ACLs and retention?
    '-- New fields approved by data owner?
    |
    v
Merge when required gates PASS
```

If a project uses only Spring Modulith adapters and has no internal events carrying PII, some checks may be simpler. Still, **never drop negative contract tests**: they catch sensitive fields added later.

CI is valuable only when tests actually run. Never bypass `ModularityTests`, JSON schema tests, or broker tests with `skipTests`/filters without an equivalent replacement gate. A "security gate" existing only on a checklist cannot stop leaks.

## 39. Pre-externalization event review checklist

| Question | Required outcome |
| --- | --- |
| **Business purpose** | Which consumer receives the event, and for what purpose? |
| **Public contract** | Name, version, fields, and semantics clearly published |
| **Data minimization** | No fields beyond what the purpose requires |
| **Sensitive fields** | No email, address, tokens, or fraud notes unless needed and authorized |
| **Nested references** | No JPA entities, proxies, or internal object graphs |
| **Field allowlist** | Enforced via public DTO and explicit mapper |
| **Selection policy** | Only public events are externalized |
| **Schema/serializer** | Actual wire payload holds only approved fields |
| **Headers/keys** | No unauthorized private data |
| **Destination/ACL** | Only authorized consumers can subscribe |
| **Registry/retries** | Is pre-/post-mapping data durably persisted? |
| **DLT/logs/backups** | Appropriate retention and access permissions |
| **Transaction** | Event reflects committed business facts |
| **Versioning** | Field additions/changes pass compatibility + privacy reviews |
| **Tests** | Allowlist, negative broker, and architecture tests exist |
| **CI** | Critical gates execute and block merge on failure |

This checklist does not replace organizational data classification rules/laws. Specifically, fields that look harmless alone can still carry risk when combined with other datasets.

## 40. Exercises and answers

### Exercise 1 — Entity inside a public event

A developer writes `@Externalized OrderShippedEvent(UUID eventId, OrderEntity order)`. The entity has `customer.email` and `payment.token`.

**Question:** Can we keep it as-is because Jackson already hides some fields with `@JsonIgnore`?

**Answer:** **No.** Integration events must use an explicit DTO with an approved field allowlist. Entities evolve, other serializers can ignore Jackson annotations, and object graphs can leak unexpected data.

### Exercise 2 — Blacklist mapper

A mapper converts the entire `OrderShippedInternal` to a `Map`, then removes `recipientEmail` and `streetAddress`.

**Question:** When the domain adds `internalOperatorNote`, is the external event safe?

**Answer:** **Not guaranteed.** The new field can slip automatically into the Map. Use an allowlist building `OrderShippedV1` strictly from approved fields, lock the schema, and test exact fields.

### Exercise 3 — Clean broker JSON yet dirty header

JSON contains only `eventId/orderId`, yet a Kafka header carries `recipientEmail`.

**Question:** Can we claim the event leaks no PII?

**Answer:** **No.** Headers, keys, routing metadata, DLTs, and logs are all part of the publication surface. Test real wire messages on the broker, not just record serialization.

### Exercise 4 — `@Externalized` on public DTO, broad selector

`OrderShippedV1` has `@Externalized`; simultaneously the app configures selecting every event in `orders.internal`.

**Question:** Could internal events be sent out?

**Answer:** **Possibly.** Programmatic selection policies can select unannotated types depending on configuration. Maintain a consistent allowlist and run broker/selector negative tests.

### Exercise 5 — Is `package-private` completely safe?

`OrderShippedInternal` is a package-private Java record, yet an infrastructure listener receives the object and serializes it.

**Question:** Does `package-private` stop data leaks?

**Answer:** **No.** Java visibility supports API design, not serialization/transport authorization. Verify actual selection and mapped payloads.

### Exercise 6 — Registry stores the source event

The mapper produces clean 5-field public JSON. The source event contains email and address and is stored in the persistent publication registry before mapping.

**Question:** Does the absence of email in Kafka suffice to conclude safety?

**Answer:** **Not yet.** The registry database, backups, logs, and replays may retain the raw event. Inspect the persistence path and apply data classification, ACLs/retention, or persist only the public DTO when appropriate.

### Exercise 7 — Consumer genuinely needs the address

A shipping service needs the street address to print labels, while `orders.shipped.v1` is also read by analytics.

**Question:** Should `streetAddress` be added to the shared topic?

**Answer:** **Not by default.** Create a separate contract/destination for the authorized consumer or an authorized retrieval mechanism, sharing minimal data under proper ACLs.

### Exercise 8 — New optional field

The producer adds a string `deliveryInstruction`; the schema remains backward-compatible.

**Question:** Is passing compatibility enough to merge?

**Answer:** **No.** `deliveryInstruction` can contain personal/location information. Review purpose, consumer permissions, retention, and data minimization.

### Exercise 9 — Internal event in logs

A developer logs `logger.info("{}", internalEvent)` while the public broker payload remains clean.

**Question:** Is there a leak?

**Answer:** **Possibly**, because record `toString()` prints all components, including PII. Use structured logging with minimal IDs and audit logs/telemetry.

### Exercise 10 — `PublishedEvents` test

`@ApplicationModuleTest` sees `OrderShippedV1` was published.

**Question:** Has it proven `OrderShippedInternal` does not go to Kafka?

**Answer:** **Not yet.** `PublishedEvents` observes Spring events, not selection rules or adapter/broker metadata. Negative broker integration tests and policy checks are required.

### Exercise 11 — `ApplicationModules.verify()` passes

The module graph has no cycles and no illegal internal package imports, yet the event includes `recipientPhone`.

**Question:** Does `verify()` catch PII leaks?

**Answer:** **That is not its purpose.** Separate contract field allowlists, schema/data classification, and broker/log/registry tests are required.

### Exercise 12 — Rollback and public data

The order transaction rolls back after a plain listener sends `OrderShippedV1` to the broker.

**Question:** Since the payload has no PII, is the flow right?

**Answer:** **No.** The event describes an uncommitted business fact, causing a consistency bug. Verify after-commit/transaction-aware externalization and rollback tests.

### Exercise 13 — Is an ID anonymous?

The event contains only `orderId`, no email.

**Question:** Can we declare the event completely anonymized?

**Answer:** **No.** `orderId` may link to an individual in another system. Data minimization/pseudonymization does not automatically equal anonymization.

### Exercise 14 — DLT security

The main topic has proper ACLs, yet the DLT holding failed messages is readable by every developer.

**Question:** Is the system's data control sound?

**Answer:** **No**, if the DLT contains restricted data with overly broad access. Apply classification, ACLs, and retention across main topics, retry/DLTs, and backups.

### Exercise 15 — Effective regression verification

A test asserts only `!wireJson.contains("customerEmail")`.

**Question:** Is that sufficient protection if the field gets renamed to `recipientContact`?

**Answer:** **Not yet.** Lock the **approved field allowlist** and check sentinel values/metadata rather than blacklisting only known sensitive field names.

## 41. Summary

**Preventing internal data from leaking into public events** is a **data boundary design** problem, not a trick of hiding a few JSON properties. Business modules should **own small, clear integration event contracts**, using **allowlist** mappers instead of serializing entities or copying whole objects; selection policies must externalize only approved types.

The real boundary spans **application events, publication registries, mappers/serializers, broker bodies/headers/keys, logs/traces, retries/DLTs, retention/backups, and consumer access**. Clean public JSON does not prove the full path is free of sensitive data; passing `ApplicationModules.verify()` does not prove events do not leak PII.

In `SPRING_MODULITH_VERIFICATION_TESTING`, combine **`ApplicationModules.verify()`** for Java module boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** for producer events, **unit/schema allowlist tests** for payloads, **positive/negative broker integration tests** for event selection and metadata, and **registry/transaction/replay tests** where durability is required. Put them into **CI quality gates** and review purpose and authorization for every new field before merging.

## References

- [Spring Modulith — Application Events and Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
- [JSON Schema — Specification](https://json-schema.org/specification)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Apache Kafka — Security](https://kafka.apache.org/documentation/#security)
