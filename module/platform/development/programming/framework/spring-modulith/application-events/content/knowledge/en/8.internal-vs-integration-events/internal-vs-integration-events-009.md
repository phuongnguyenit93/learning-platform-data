# Trust Boundaries Between Internal Events and Integration Events in Spring Modulith

A Spring Boot application may contain multiple business modules such as `ordering`, `notification`, `shipping`, and `billing`. Modules can communicate via Spring application events. When data must be sent to a shipping carrier, an accounting system, or a standalone microservice, events can also be translated into messages sent via a broker or integration API.

Right at the point where **information leaves an environment controlled by the application into an environment with different control, identity, and policies**, we must recognize a **trust boundary**. Treating internal events and outbound events as having the same trust level risks leaking data, allowing spoofed actors, processing invalid payloads, misapplying access controls, or re-executing operations when messages arrive twice.

Within the **Internal and Integration Events** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` module, this lesson explains how to design trust boundaries when organizing Spring Modulith communication via application events. The overarching context is reducing coupling, protecting business boundaries, and ensuring publishing, post-commit listeners, the Event Publication Registry, retries, testing, and observability are implemented with proper ownership.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **module boundaries**, **process boundaries**, and **trust boundaries**.
- Determine when an event is merely a Java object in the same JVM versus when a governed integration message contract is needed.
- Map producers/consumers, data in transit, and security decisions required at each boundary.
- Design outbound event adapters with an **allowlist of fields**, avoiding leaks of JPA entities, personal data, and internal state.
- Explain the roles of authentication, authorization, TLS, broker routing, schema validation, integrity verification, and replay protection.
- Distinguish **business reliability** from **source and authorization trust** (security/trust).
- Plan tests covering spoofed senders, invalid data, duplicate messages, failing consumers, and transaction boundaries.

## 2. What Is a Trust Boundary?

A **trust boundary** is a point where data, commands, or requests cross from one domain of control to another, requiring assumptions about **identity, permissions, integrity, and data handling** to be re-evaluated.

For example, an `OrderPlaced` event published in a Spring `ApplicationContext` can be received immediately by an `analytics` listener in the same JVM. When that event is mapped to JSON and sent to a message broker, the payload crosses another boundary: producers, brokers, consumers, and administrators may belong to separate accounts, processes, or organizations.

| Boundary | Meaning | Does it automatically guarantee security? |
| --- | --- | --- |
| **Application module** | Governs which module may depend on which module's API | No. It is primarily an architectural and business-ownership boundary |
| **Same JVM / Spring ApplicationContext** | Components run together inside one application process | No. Sharing a process does not isolate beans securely |
| **Separate process or container** | Has distinct network addresses, runtime configs, and service accounts | Not by default. Requires configuring auth, connectivity, and permissions |
| **Message broker** | Transport intermediary with topics/queues, producers, and consumers | Depends on TLS, identities, ACLs, storage, admin roles, and config |
| **External organization/partner** | Separate governance domain, data policies, and deployment versions | Requires explicit contracts, data-sharing rights, and incident procedures |

Key takeaway: **a module boundary is not a security boundary**. `@ApplicationModule(allowedDependencies = ...)` and `ApplicationModules.verify()` prevent unwanted Java code dependencies, but they do not replace business-level authorization or broker/API authentication.

### Distinguishing Three Kinds of "Trust"

| Concept | Practical question |
| --- | --- |
| **Sender trust** | Which component sent this message? Is that component authorized to assert this event? |
| **Data trust** | Has the payload been tampered with, does it violate the schema, hold invalid values, or breach data-access rules? |
| **Delivery trust** | Can publications be lost, duplicated, reordered, or stalled during failures? |

A message can arrive on **the right broker and topic** yet still carry business-invalid data. Conversely, an event with a valid payload might still be sent by an unauthorized producer. Therefore, identity authentication, contract validation, and reliability mechanisms are **complementary controls**.

## 3. A Business Flow Crossing Multiple Boundaries

Suppose the storefront emits `OrderReadyToShip` once an order passes shipping eligibility checks. The `notification` module needs this status for internal notifications, while a shipping carrier is a separate system needing a shipment request.

~~~mermaid
flowchart LR
    subgraph JVM["Spring Boot Application Domain / Single JVM"]
      ORD["ordering<br/>OrderReadyToShip"]
      EVT["Spring ApplicationEventPublisher"]
      NOTI["notification<br/>Internal listener"]
      ADP["shipping integration<br/>Adapter + mapping"]
      ORD --> EVT
      EVT --> NOTI
      EVT --> ADP
    end
    subgraph PLATFORM["Messaging Infrastructure Domain"]
      MQ[("Broker / queue / topic")]
    end
    subgraph PARTNER["Partner Domain"]
      EXT["Shipping consumer"]
    end
    ADP -->|"Boundary A: export contract"| MQ
    MQ -->|"Boundary B: deliver to partner"| EXT
~~~

The boundaries in this example include:

1. **Inside the application:** `ordering` publishes an event to `notification` and the adapter. This is a module-ownership and API boundary within the same Spring environment.
2. **From application to broker:** the Java object is filtered, converted into a wire contract, and sent using the producer's identity.
3. **From broker to partner consumer:** the message is authorized for reading, source-verified per the integration model, and re-validated before mutating state.

At each boundary, ask: *Who can send? Who is allowed to read? Which data is disclosed? Who is authorized to act upon receipt? What if a message is altered, duplicated, or delayed?*

## 4. What Trust Level Do Internal Events Have?

A typical Spring application event is a **Java object** published via `ApplicationEventPublisher`. Consumers in the same application listen using `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` according to their implementation and configuration.

~~~java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.UUID;

public record OrderReadyToShip(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

~~~java
// Example in the ordering module.
events.publishEvent(
        new OrderReadyToShip(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        )
);
~~~

`OrderReadyToShip` does not need to extend `ApplicationEvent`. This event can travel entirely via Spring's event infrastructure inside the same JVM without Kafka, RabbitMQ, or JSON.

### Why "Internal" Should Not Be Mistaken for "Already Safe"

- **Business inputs often arrive from outside.** If an HTTP request contains `orderId`, `customerId`, or user-supplied state, the service must verify permissions and business preconditions before emitting events.
- **Code in the same JVM carries broad privileges.** An application module is an organizational and dependency-constraint unit, not a security sandbox isolating malicious libraries or compromised beans.
- **Internal payloads still need clear contracts.** Events carrying JPA entities or mutable objects risk consumers reading inconsistent data or exposing unnecessary fields.
- **Listeners can trigger severe side effects.** A buggy listener can send data to the wrong recipient, corrupt state, or invoke external services even when triggered internally.

**Rule:** enforce authorization at the **business decision point**, before persisting state and publishing the event. Events are never a way to bypass authorization; the publisher must guarantee that an authorized, meaningful fact actually occurred.

## 5. Protecting Module Boundaries Before Leaving the App

Spring Modulith routes dependencies through public contracts. With default module detection, the root `ordering` package is the public API; subpackages become APIs only when explicitly declared, e.g.:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

Consumer `notification` can restrict its dependencies:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

This lets the listener use `ordering.events.OrderReadyToShip` without importing `ordering.internal.OrderRepository`. An architecture test verifies this boundary:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void verifiesModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check evaluates module structure and code dependencies; it **does not check producer identity on a broker** and does not prove external consumers are authorized to access payloads. Business authorization and authentication at integration boundaries are separate responsibilities.

## 6. Risks of Reusing Raw Internal Events as Integration Messages

Suppose an order entity holds the following data:

~~~java
// Example internal storage type, not an integration contract.
class OrderEntity {
    UUID id;
    UUID customerId;
    String customerEmail;
    String shippingAddress;
    String internalFraudScore;
    String staffNote;
}
~~~

If you place this entity directly into an event and serialize the whole object to JSON, partners may receive emails, staff notes, fraud scores, or JPA relations unrelated to shipping. The consequence is not just a data leak: consumers become coupled to the application's persistence model, and entity refactors break the wire schema.

### Internal and Integration Contracts Should Have Separate Responsibilities

| Aspect | Internal event | Integration event |
| --- | --- | --- |
| Primary audience | Application modules in the same app | Consumers in other processes or organizations |
| Representation | Typically Java records/objects | JSON, Avro, Protobuf, or agreed transport format |
| Schema evolution | Usually upgraded in the same build | May need concurrent support for multiple consumer versions |
| Data | Sufficient data for in-app business logic | Only fields required and permitted across the boundary |
| Recipient identity | Java listeners per Spring config | Network/broker identities, ACLs, consumption rights |
| Required controls | Module API, business permissions, transactions | Adds authn/authz, TLS, schemas, sensitive-data controls, replay, rate limits |

One business fact can be expressed by both contracts without **having to share the same class and serializer**. The adapter actively maps between the two sides.

## 7. Defining an Allowlist of Data Permitted Across Boundaries

**Data minimization** means passing only the data required for the stated purpose across a boundary. Never assume "present in an internal event" means "every external consumer may receive it."

Example with a shipping partner:

| Field | Internal event | Send to partner? | Reason |
| --- | --- | --- | --- |
| `eventId` | Yes | Yes | Supports tracing and idempotency |
| Internal `orderId` | Yes | Evaluate carefully | May reveal internal system structure; prefer external reference codes |
| `externalShipmentRef` | From adapter | Yes | Valid business identifier for the partner |
| `occurredAt` | Yes | Yes if needed | Supports timing rules and latency checks |
| `customerEmail` | Possibly in another module | Not by default | Send only if strictly required with lawful basis and access rights |
| `shippingAddress` | Stored in domain | Only over controlled channels if needed | Personal data; avoid broad broadcast on shared topics |
| `internalFraudScore` | Internal only | No | Outside shipping purpose |
| `staffNote` | Internal only | No | Risks exposing sensitive and irrelevant remarks |

If the partner needs the shipping address, provide it via a **separate authenticated and authorized API** keyed by reference code, or include an approved field subset on a tightly permissioned channel. The choice depends on purpose, retention, and system data policies.

Especially in multi-tenant systems, **a `tenantId` inside a message does not prove access rights**. Consumers must cross-check the authenticated identity, resource permissions, and tenant relationship before displaying or mutating data. Never trust a `tenantId` merely because it appears in JSON.

## 8. The Adapter: Where Contracts Are Translated and Controls Applied

An architecture may place the outbound event adapter in a dedicated integration module. The `ordering` module still publishes internal events; the adapter filters fields, maps to the external contract, and invokes the message sender.

~~~text
ordering.internal
    -> publish OrderReadyToShip (internal event)
    -> shippingintegration.internal.ShippingEventBridge
    -> map to ShipmentRequestedV1 (external contract)
    -> ShippingMessageSender
    -> partner broker/queue/topic
~~~

### 8.1. Defining a Dedicated Integration Contract

~~~java
package com.example.shop.shippingintegration.contract;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record ShipmentRequestedV1(
        UUID eventId,
        String eventType,
        int schemaVersion,
        String shipmentReference,
        Instant occurredAt
) {
    public ShipmentRequestedV1 {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(eventType, "eventType");
        Objects.requireNonNull(shipmentReference, "shipmentReference");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (schemaVersion != 1
                || !"shipment.requested".equals(eventType)
                || shipmentReference.isBlank()) {
            throw new IllegalArgumentException("Invalid integration contract");
        }
    }
}
~~~

`ShipmentRequestedV1` is an **illustrative application-designed contract**, not a default format generated by Spring Modulith. `shipmentReference` is a partner-facing reference code decoupled from internal database IDs. Never put addresses, emails, or notes directly into the contract unless the partner has authorization and need for them.

### 8.2. Mapping from Internal Event to External Contract

~~~java
package com.example.shop.shippingintegration.internal;

import com.example.shop.ordering.events.OrderReadyToShip;
import com.example.shop.shippingintegration.contract.ShipmentRequestedV1;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingEventBridge {

    private final ShipmentReferenceService references;
    private final ShippingMessageSender sender;

    ShippingEventBridge(
            ShipmentReferenceService references,
            ShippingMessageSender sender
    ) {
        this.references = references;
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderReadyToShip event) {
        String externalRef =
                references.requireAuthorizedReference(event.orderId());

        ShipmentRequestedV1 message = new ShipmentRequestedV1(
                event.eventId(),
                "shipment.requested",
                1,
                externalRef,
                event.occurredAt()
        );

        sender.send(message);
    }
}
~~~

`ShipmentReferenceService` and `ShippingMessageSender` are **example abstractions to be implemented by the application**. `requireAuthorizedReference(...)` must use valid APIs, verify shipment eligibility, and map the reference code for the right partner; a method name alone does not confer security. `sender.send(...)` handles sending over a securely configured connection and reporting errors properly.

`@ApplicationModuleListener` provides post-commit, asynchronous, separate-transaction processing per Spring Modulith's configuration. **Using a post-commit listener does not make sending the message and recording completion an atomic operation**; address failure windows, the registry, and retry mechanisms explicitly.

### 8.3. What Will the Outbound Payload Look Like?

~~~json
{
  "eventId": "e45a822e-57a1-4cf5-8d4b-879dafb01c51",
  "eventType": "shipment.requested",
  "schemaVersion": 1,
  "shipmentReference": "SHP-8A13F2",
  "occurredAt": "2026-11-25T08:15:00Z"
}
~~~

This is an **example JSON serialized by the adapter**. In practice, you may also need partition keys, identity/issuer fields, correlation IDs, and transport metadata. Those fields must have clear semantics; **never treat self-declared payload headers as proof of authentication**.

## 9. Authentication and Authorization at the Broker Boundary

Once a message leaves the JVM, integration infrastructure must enforce **who can publish, who can read, and who can administer**. Typical controls:

| Control | Purpose | Common mistake |
| --- | --- | --- |
| **TLS in transit** | Protects connections from eavesdropping and tampering per endpoint verification config | Using unencrypted connections or skipping certificate verification |
| **Producer/consumer authentication** | Identifies connecting apps via broker mechanisms like SASL, mTLS, OAuth | Sharing one account across all services |
| **Per-topic/queue ACLs** | Allows producers and consumers access only to their designated resources | Granting wildcard permissions across the entire broker |
| **Environment identity isolation** | Prevents dev/staging/prod or partners from misusing credentials | Sharing credentials and namespaces across environments |
| **Secrets management** | Protects and rotates keys, certificates, and tokens | Hardcoding credentials in code or printing them to logs |
| **Broker storage controls** | Restricts who can read stored logs, backups, and DLQs | Securing only transport while ignoring stored messages |
| **Permission change auditing** | Detects unintended expansion of read/write rights | Failing to audit privilege grants and admin actions |

Technologies configure differently: Kafka, RabbitMQ, and cloud queues do not share identical ACL and auth models. Naming a technology is no substitute for **verifying actual permission configs**.

### Broker Authentication Is Not Automatically End-to-End Authentication

A broker may authenticate a producer at publish time, yet consumers often see only **the topic and payload** without per-message cryptographic proof. If your threat model includes untrusted intermediate brokers, multiple producers sharing a topic, or non-repudiation for partners, you may need **message signatures/MACs and key-managed verification rules** in addition to TLS.

Never casually treat a header `producerName = "ordering"` as proof of identity. Self-asserted sender values can be spoofed unless bound to verified credentials or cryptographic checks.

## 10. External Consumers Must Re-Validate Inbound Data

When a message enters another application, the consumer must treat the payload as **data from outside its process**, even if the expected producer is an internal company service.

Processing steps should follow this order:

1. **Verify channel and identity:** the connection/message arrived via an authenticated source authorized to publish this event type.
2. **Bounded decoding:** enforce max message size, nesting depth, and parser resource limits to prevent resource exhaustion.
3. **Validate schema/version:** confirm supported event type and version, with required fields matching expected types and structure.
4. **Validate semantics:** confirm referenced entities exist, tenant/partner relationships are valid, and the state transition is permitted.
5. **Check duplicates and order:** apply idempotency keys, aggregate versions, or business ordering rules as needed.
6. **Execute side effects in an appropriate transaction:** mark completed only after business processing succeeds per operational rules.

Example contract for receiving a carrier callback:

~~~java
package com.example.shop.shippingintegration.contract;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record ShipmentAcceptedV1(
        UUID eventId,
        String shipmentReference,
        Instant acceptedAt
) {
    public ShipmentAcceptedV1 {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(shipmentReference);
        Objects.requireNonNull(acceptedAt);

        if (shipmentReference.isBlank()) {
            throw new IllegalArgumentException("Missing shipment reference");
        }
    }
}
~~~

The record constructor guards basic data invariants, **not who sent it**. In particular, never treat `shipmentReference` directly as "permission to mutate state":

~~~java
// Pseudocode for a boundary consumer, not a built-in Spring Modulith API.
void handle(AuthenticatedPartner identity, ShipmentAcceptedV1 message) {
    authorization.requireCanUpdateShipment(
            identity,
            message.shipmentReference()
    );
    deduplication.processOnce(
            identity.partnerId(),
            message.eventId(),
            () -> shipments.accept(
                    message.shipmentReference(),
                    message.acceptedAt()
            )
    );
}
~~~

`AuthenticatedPartner` must come from a **trusted authentication mechanism** on the connection or message—never constructed from an unverified `partnerId` field inside the payload. The interfaces in this pseudocode are application responsibilities to be implemented with proper transactions and data constraints.

## 11. Integrity, Anti-Spoofing, and Anti-Replay

A message with valid JSON structure can still be dangerous if an unauthorized actor can craft it, tamper with values, or replay it repeatedly.

### 11.1. Authenticated Sender

- Grant publish rights for an event type only to the **service identity** that truly owns the event.
- Log the authenticated producer identity from infrastructure rather than relying on a self-reported `source` field.
- For high-assurance cross-organization flows, consider signatures/MACs over canonicalized payloads with key rotation policies.
- Separate read, write, and admin permissions; never grant customer-data consumption rights to consumers without need.

### 11.2. Anti-Replay and Duplicate Handling

Suppose `ShipmentAcceptedV1(eventId=E-5)` is redelivered:

~~~text
Message E-5 -> consumer -> updates status to ACCEPTED
Message E-5 -> consumer -> detects already processed -> skips duplicate update
~~~

Consumers can key by `(authenticatedProducer, eventId)` or `(consumerName, eventId)` depending on how sources are identified. Combining a **unique constraint and a business update transaction** prevents two competing consumer workers from applying the same event concurrently.

If an action may validly occur multiple times at distinct milestones (for instance, a shipment receiving multiple valid status updates), deduplicating purely by `shipmentReference` is wrong: distinguish **event ID**, **entity identifier**, and **version/state**.

### 11.3. Anti-Replay Is More Than "Already Processed?"

For messages triggering sensitive actions, you may also need to validate **acceptance windows, event timestamps, nonces, or business versions** alongside authenticated identity. However:

- Timestamps alone do not prove validity; system clocks can drift.
- Older events may legitimately need reprocessing during incident recovery; anti-replay rules must not inadvertently block valid operational retries.
- Deduplication storage needs a retention window long enough to cover the system's replay horizon.

Tailor rules to event type: a "execute payment" callback requires stricter controls than a "status changed" reporting event.

## 12. Delivery Reliability Differs from Data-Source Trust

Spring Modulith can use the **Event Publication Registry** to track whether publications are completed or pending when compatible dependencies and storage are configured. This serves **reliability**, surfacing failed listener runs and supporting recovery strategies.

However, the following problems require different controls:

| Problem | Primary control |
| --- | --- |
| Listener missed processing due to app shutdown | Publication persistence/recovery, policy-based retries |
| Producer lacks permission to publish to topic | Producer identity + broker ACLs |
| Payload contains unapproved customer data | Adapter field filtering + data authorization |
| Message was tampered with or forged | Trusted channel, authentication, integrity checks/signatures as needed |
| Retry sends two shipping requests | Idempotency in adapter, broker/consumer, and partner API |
| Consumer applies event in invalid business state | Validation, authorization, and state machine checks |
| Malformed message retries endlessly | Error classification, DLQ/quarantine, alerts, and triage workflow |

`@Async` and post-commit processing **are not security boundaries** and do not automatically make messages durable. Retries do not fix bad data or unauthenticated senders; unbounded retries can even amplify the impact of malicious messages.

### 12.1. The Post-Commit Failure Window

Consider this sequence:

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Local database
    participant B as Shipping adapter
    participant MQ as Broker
    O->>DB: Save order
    O->>O: Publish OrderReadyToShip
    O->>DB: Commit transaction
    DB-->>B: AFTER_COMMIT listener
    B->>MQ: Send ShipmentRequestedV1
    MQ-->>B: Confirm receipt
    Note over B,MQ: Crash may occur before marking completion
~~~

If the broker received the message but the adapter crashed before marking the publication complete, the next retry can send the message again. If the adapter never succeeds in sending, publication recovery is needed. **A local database transaction does not automatically span a broker commit**.

When high durability is required, evaluate a properly configured Event Publication Registry, transactional outbox, or broker-specific mechanism, paired with idempotent consumers. Never claim exactly-once simply because a registry or post-commit listener exists.

### 12.2. Classifying Retries by Root Cause

| Error category | Example | Typically suitable action |
| --- | --- | --- |
| **Transient** | Broker timeout, partner overloaded | Bounded retries, exponential backoff, jitter |
| **Incompatible contract** | Unsupported `schemaVersion = 99` | Do not retry indefinitely; route to quarantine/DLQ for investigation |
| **Unauthorized** | Producer fails ACL, consumer lacks resource rights | Reject, audit; fix config/permissions after verification |
| **Business invalid** | Transitioning from DELIVERED back to CREATED | Reject or handle via state machine; never apply blindly |
| **Duplicate message** | `eventId` already completed | Ignore safely and acknowledge per policy |

A DLQ is not an uncontrolled dumping ground: restrict read access, enforce retention, encryption, and manual review workflows because failed messages may still contain sensitive data.

## 13. Trust Boundaries and Sensitive Data

Routing events through a broker multiplies **data copies**: producer logs, broker memory, topic storage, DLQs, consumer logs, traces, and monitoring systems. Each copy is a surface requiring access and retention controls.

### Practical Design Guidelines

1. **Field allowlisting:** build external contracts from an approved list of fields rather than serializing an internal object and trying to strip fields out.
2. **Separate identifiers from business details:** pass partner reference codes when sufficient, and serve detailed data over protected APIs only when genuinely needed.
3. **Never put secrets in events:** passwords, API keys, access tokens, and private keys do not belong in event payloads. If a workflow needs a token, evaluate issuance, expiration, audience, and protection separately.
4. **Restrict logging:** log safe IDs, event types, error codes, and processing status; avoid logging raw payloads containing personal data.
5. **Protect stored copies:** ACLs, encryption at rest where appropriate, retention, and backup/DLQ access must align with data classification.
6. **Deletion/revocation procedures:** partners and infrastructure may retain messages longer than the application; factor retention and deletion obligations into design early.

### Multi-Tenant Data

If one topic carries messages for multiple tenants, any consumer granted read access to that topic can **see every tenant's data on that topic** unless additional isolation exists. Checking `tenantId` in application code is necessary, yet cannot compensate for overly broad topic read access when strict tenant isolation is required.

Options include per-trust-domain topics/queues, fine-grained ACLs, recipient-targeted payload encryption, or changing distribution topology. Choose based on tenant count, operational cost, and actual isolation requirements.

## 14. Inbound Integration Boundaries

It is not only **outbound** events that need protection. When your system receives events from a carrier, bank, or external app, that is an **inbound** flow from another trust domain.

An inbound message adapter should follow these steps:

~~~mermaid
flowchart TD
    A["Receive external message"] --> B["Authenticate source / channel"]
    B --> C{"Authorized to send event type?"}
    C -->|No| X["Reject + audit"]
    C -->|Yes| D["Bounded parse + validate schema"]
    D --> E{"Payload valid?"}
    E -->|No| Q["Controlled quarantine / DLQ"]
    E -->|Yes| F["Check tenant, resource, state"]
    F --> G{"State transition allowed?"}
    G -->|No| X
    G -->|Yes| H["Deduplicate and execute business logic"]
    H --> I["Persist outcome / acknowledge"]
~~~

Crucially, **a message arriving on the right topic does not grant the consumer permission to write directly into a business module's database**. The adapter should translate validated data into valid API/command calls on the owning module; the target module continues enforcing invariants and authorization.

If internal business logic subsequently needs to emit an event such as `ShipmentAccepted`, the state-owning module publishes it after validating the transition. Never let an external callback forge a confirmed domain event directly.

## 15. Event Contracts and Cross-Boundary Compatibility

Internal events are typically built and deployed alongside the same application version. Integration messages may be read by older consumers while the producer has already upgraded.

| Change | Inside one Spring Modulith build | Across broker / independent partner |
| --- | --- | --- |
| Adding a new field | May require updating constructors and callers | Needs optional/default rules and older-consumer tolerance |
| Renaming a field | Can trigger compile errors | Can break older consumers' parsers |
| Changing semantics while keeping type | May compile yet corrupt logic | Especially dangerous due to silent cross-system bugs |
| Renaming an event/topic | Update internal listeners | Requires migration, routing, and parallel support window |
| Changing serializer | In-JVM events may be unaffected | Can break all integrated consumers |

For integration events, define **event type**, **schema version**, field sets, and compatibility rules. Use a schema registry or formal data contracts depending on your stack, backed by consumer contract tests.

### Warning About Default Values

Never supply silent defaults for sensitive or business-critical fields. For example, a missing `customerConsent` must never default to `true`; a missing tenant ID must never default to a shared tenant. For older versions lacking fields, consumers need explicit rejection rules, business-approved fallbacks, or schema upcasters.

## 16. Threat and Control Matrix

| Scenario | Consequence | Key control |
| --- | --- | --- |
| Unrelated service publishes fake `ShipmentAccepted` | Shipments transition illegitimately | Producer identity, ACLs, authorization, state-machine checks |
| Adapter serializes raw `OrderEntity` | Leaks emails, addresses, notes | External DTO with allowlist; tests verifying no field leaks |
| Message tampered with in transit | Consumer acts on forged data | Authenticated TLS, integrity checks; signatures/MACs when end-to-end required |
| Forged self-declared `tenantId` header | Cross-tenant data leak or corruption | Bind tenant to authenticated identity and resource permissions |
| Event resent after crash | Creates two shipments / double-records | Stable event ID, idempotency, unique constraints |
| Malformed or oversized message | Parser crashes, resource exhaustion | Size limits, schema validation, quarantine |
| Unprocessable message retried endlessly | Backlog and system saturation | Error classification, backoff, DLQ, alerts |
| Old consumer reads new schema message | Data loss or misinterpretation | Versioning, compatibility tests, phased rollout |
| Logging raw payloads in production | Data exposure via logs/traces | Redaction, field allowlists, retention |
| Overly broad broker/topic read ACLs | Unauthorized data copying | Least privilege, trust-domain isolation, ACL audits |

This matrix grounds design in **concrete threats** rather than assuming one technology solves everything. For example, TLS protects transport without replacing business checks; the registry supports recovery without authenticating message origins.

## 17. Testing Trust Boundaries

Organize test suites around where controls live and what evidence must be gathered.

### 17.1. Architecture Tests in Spring Modulith

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test verifies static dependencies—for example, confirming `shippingintegration` does not import classes from `ordering.internal` when unexposed. It **does not** verify TLS, broker ACLs, or payload encryption.

### 17.2. Adapter Mapping Tests

Given an input `OrderReadyToShip`, verify:

- `ShipmentRequestedV1` carries the expected event ID, schema version, and partner reference code.
- The external contract **excludes** `customerEmail`, `internalFraudScore`, and `staffNote`.
- The mapper rejects orders ineligible for shipping or lacking a valid reference.
- Reprocessing an event preserves the same event ID; reference codes do not mutate per attempt if business rules forbid it.

Example Jackson assertions on a serialized message:

~~~java
// Illustrative assertion; "json" comes from the integration serializer in the test.
JsonNode payload = objectMapper.readTree(json);

assertThat(payload.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(payload.path("eventType").asText())
        .isEqualTo("shipment.requested");
assertThat(payload.has("customerEmail")).isFalse();
assertThat(payload.has("internalFraudScore")).isFalse();
assertThat(payload.has("staffNote")).isFalse();
~~~

This test checks only the named fields. In real projects, combine schema validation and field allowlists so a newly added sensitive field cannot slip into payloads unnoticed by older tests.

### 17.3. Security Tests at the Broker/API Boundary

High-value scenarios:

1. Credentials of an **unauthorized** service cannot publish to the shipping topic.
2. Unauthorized consumers cannot read the topic or call the order-details API.
3. Invalid certificates/credentials are rejected; connections enforce the expected TLS config.
4. Schema-invalid or business-invalid messages are rejected with zero side effects.
5. Partner A cannot use Partner B's reference code to alter a shipment.
6. Stale, duplicate, and out-of-order messages follow published policies.
7. DLQs and dashboards prevent unrelated accounts from reading sensitive data.

### 17.4. Reliable Delivery Tests

Simulate the producer committing an order while the adapter fails to reach the broker; prove the incomplete publication is detected and reprocessed per configured mechanics. Simulate the broker receiving the message while the adapter crashes before recording completion; prove the consumer avoids creating duplicate shipments.

For `AFTER_COMMIT` listeners, test source transaction rollback too: an event lacking business validity must **not be emitted to partners**. A test annotated with `@Transactional` that rolls back at the end may never trigger post-commit listeners; when testing real commits, explicitly manage transaction boundaries and async wait mechanisms.

## 18. Observability, Auditing, and Incident Handling Across Boundaries

An event crossing three systems may succeed at the publisher yet fail at the broker or consumer. Each hop must record enough metadata to answer **which boundary was crossed**, **under which identity**, and **where it failed**.

| Hop | Useful observability data |
| --- | --- |
| Publisher | Event ID, event type, aggregate ID, business timestamp, transaction outcome |
| Adapter | External contract version, event ID, route/target, mapping outcome, attempt timestamp |
| Broker | Producer/consumer identity, topic/queue, authn/authz errors, latency, retries, DLQ |
| External consumer | Event ID, authenticated source, validation status, idempotency, business outcome |
| Registry/recovery | Pending, completed, failed publications, attempt count, backlog age |

Suggested metrics: auth-rejected message rate, schema-validation failure count, deduplicated message count, incomplete publication count, commit-to-partner-ack latency, and DLQ depth.

Avoid turning observability into a data leak channel. Never log raw credentials, secret keys, full addresses, or unsanitized payloads. Logging correlation IDs helps link incidents; it is **not proof of identity**.

### During an Incident

If an invalid or forged message is detected:

1. Identify the actual identity and channel that sent the message from trusted infrastructure logs.
2. Isolate compromised credentials or routes per operational runbooks.
3. Determine which events consumers already applied, which remain pending, and which sit in the DLQ.
4. Replay only messages verified as valid; guard replay operations with authorization and audit trails.
5. Restore business state via defined workflows rather than patching databases directly from untrusted payloads.

## 19. Practice Exercise: Marking and Controlling Three Trust Boundaries

**Context:** An application contains `ordering`, `notification`, and `shippingintegration`. `ordering` emits `OrderReadyToShip` when an order qualifies. An adapter forwards details to a broker for a shipping partner to receive and reply with `ShipmentAcceptedV1`.

### Part A — Diagram and Identify Assumptions

Draw three domains: internal JVM, messaging platform, and partner system. Specify who owns each component; which identities publish/consume; what data crosses each boundary; and which organization manages credentials and retention.

Ask: is `@NamedInterface("events")` sufficient to protect the broker topic? Explain why checking architectural boundaries and broker authentication are two separate responsibilities.

### Part B — Design Two Contracts

1. Write `OrderReadyToShip(UUID eventId, UUID orderId, Instant occurredAt)` in `ordering`'s event API.
2. Write `ShipmentRequestedV1` with event ID, schema version, event type, shipment reference code, and timestamp.
3. Design an adapter translating the internal event into the external contract without accessing `ordering`'s internal repository from another module.
4. List which fields of `OrderEntity` **must not be sent** and why.
5. If the partner needs the address, describe an authenticated, shipment-reference-authorized retrieval API and retention policy.

### Part C — Create Attack and Failure Scenarios

1. Use unauthorized credentials to publish to the shipping topic; expect broker rejection.
2. Swap `shipmentReference` for another partner's reference; the consumer must reject unauthorized updates.
3. Send a message with `schemaVersion = 99` or missing event ID; the consumer must treat it as a contract error.
4. Resend a valid message with the same event ID twice; only one business change applies.
5. Simulate broker timeout after commit followed by adapter retry; inspect publication status and idempotency.
6. Verify logs/DLQs contain no sensitive fields outside approved policy.

### Part D — Acceptance Criteria

| Criterion | Required evidence |
| --- | --- |
| Modules do not depend on each other's internals | `ApplicationModules.verify()` PASS |
| Outbound data is filtered per contract | Schema/mapping tests PASS, no sensitive field leaks |
| Producers/consumers hold proper permissions | Negative authn/authz tests PASS |
| Inbound payloads are validated | Invalid schema/tenant/state rejected |
| Delivery recovers from transient errors | Publication/retry states and outcomes observable |
| Duplicate handling is safe | Same event ID test produces no second side effect |
| Incidents can be investigated without leaking data | Audits/logs use safe identifiers; retention/DLQ controlled |

## 20. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Two modules in the same JVM are separate security domains." | Module boundaries are architectural rules; sharing a JVM creates no sandbox between modules |
| "`allowedDependencies` eliminates the need for authorization." | Import rules do not verify user permissions or producer/consumer rights |
| "Internal events are safe, so serialize the whole object to the broker." | Data must be classified, filtered, and mapped into a recipient-appropriate contract |
| "TLS makes every message trustworthy." | TLS protects transport; schemas, business permissions, and idempotency still require checks |
| "A `source` header proves who sent the event." | Self-declared headers are just data; bind identity to real authentication |
| "Event Publication Registry prevents spoofing." | The registry tracks publications/reliability; it does not replace authn/authz |
| "`@Async` makes event delivery durable." | Async does not automatically persist events or retry after crashes |
| "Once a consumer receives a message, it may update any shipment." | Authenticate the source, authorize per resource, and enforce valid state transitions |
| "One successful run means a message will never arrive again." | Retries and failure windows cause duplicates; consumers need idempotency |
| "DLQs only hold bad messages, so they need no protection." | DLQs can still hold sensitive data and malicious payloads |

## 21. Knowledge Self-Check

**Q1. Why is a Spring Modulith module boundary not equivalent to a trust boundary?**

Because module boundaries govern architectural dependencies and API visibility; they provide no security isolation inside a shared JVM, do not authenticate network senders, and do not replace business authorization.

**Q2. Does `ApplicationEventPublisher.publishEvent(...)` automatically send messages to Kafka/RabbitMQ?**

No. Spring application events can remain completely inside the `ApplicationContext`. Sending externally requires externalization or a dedicated adapter/producer with transport configuration.

**Q3. Why shouldn't raw JPA entities be sent to partners?**

Because entities contain persistence details and potentially unshareable fields, coupling external contracts tightly to internals. Create an integration DTO with an explicit allowlist of fields.

**Q4. Can we trust `tenantId` and `producerName` inside a payload to authorize data updates?**

No. Those fields can be forged by senders. Rely on authenticated identities and verify permissions against the tenant/resource before mutating state.

**Q5. Why can a post-commit listener paired with the registry still result in sending duplicate messages?**

Because a failure can occur after the broker accepts the message but before the producer/registry records completion. Upon recovery, the message may be replayed, requiring consumer idempotency and retry policies.

**Q6. Should a schema-invalid message be retried indefinitely?**

No. That is typically an error unresolvable by immediate retries. Classify it, route it to controlled quarantine/DLQ, and handle it operationally.

## 22. Summary

**A trust boundary is where assumptions about identity, permissions, and data must be re-verified.** In Spring Modulith, internal events reduce coupling among application modules via published Java contracts, yet module boundaries do not automatically create security boundaries. When events are externalized via a broker or received from partners, enforce integration contracts, data classification and minimization, authentication/authorization, transport security, validation, replay protection, and auditing.

A reliable design combines accurate **event semantics**, **post-commit transaction boundaries**, **Event Publication Registry and recovery where needed**, **consumer idempotency**, and **per-boundary testing and observability**. Together, these controls let your system scale communication with application events while safeguarding business and data boundaries once information leaves its original domain of control.
