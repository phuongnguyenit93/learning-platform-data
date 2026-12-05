# Designing Events Safely with Sensitive Data in Spring Modulith

## 1. Why is sensitive data an event design concern?

In an **application events** communication model, one module publishes information about a business occurrence and other modules listen and react. This design reduces the publisher's coupling to consuming modules, yet also creates a **data propagation path**: information inside an event can be read by multiple listeners, persisted for failure recovery, and appear in logs, traces, or backups.

Consequently, an event that is semantically accurate can still be an **unsafe event design** if it carries excessive sensitive data. For instance, `OrderPlaced` might only need `orderId` and the order placement timestamp; if the publisher also sends email addresses, phone numbers, shipping addresses, payment details, and access tokens, every consumer gains access to data most of them do not need.

Within **SPRING_MODULITH_APPLICATION_EVENTS**, this lesson explains how to protect data when designing publishers, listeners, event contracts, post-commit processing, the Event Publication Registry, retries, tests, and observability across event delivery flows. The goal is to preserve clear module boundaries **and** reduce data-leakage risks across the entire event lifecycle.

After this lesson, you will be able to:

- Identify personal data, authentication secrets, payment details, and confidential business data that must be restricted.
- Define the **purpose of use**, recipients, and minimal data level for each event.
- Choose among **ID-only**, **controlled snapshots**, and **querying data via a public API**.
- Understand why post-commit processing, a persistent registry, and replay affect where data can reside.
- Protect payloads across logging, tracing, persistence, testing, and external integration flows.
- Write tests that detect accidental inclusion of sensitive fields in event contracts.

> **Principle:** Just because a module is entitled to know that `OrderPlaced` happened does not mean it needs to know full customer details, payment card specifics, or private data associated with the order.

## 2. What counts as “sensitive data”?

Sensitivity depends on the nature of the data, its purpose of use, its potential to be combined with other sources, and the policies governing the system. Passwords and card numbers are not the only data requiring protection.

| Data category | Examples | Risk if placed in events unchecked |
|---|---|---|
| Personally identifiable data | Full name, email, phone number, shipping address, national ID | Identity exposure, unauthorized contact, profiling purchasing behavior |
| Authentication data and secrets | Passwords, session cookies, OAuth access/refresh tokens, API keys, private keys | Unauthorized access takeover or impersonation |
| Financial/payment info | Full card numbers, CVV codes, bank accounts, detailed transactions | Fraud and violation of payment data protection requirements |
| Health, biometric, or precise location data | Diagnoses, health records, location tracking, biometric traits | Severe impact on privacy and personal safety |
| Confidential business data | Negotiated prices, unpublished contracts, pricing algorithms, enterprise customer info | Exposure of trade secrets or business strategy |
| Linkable identifiers and metadata | `userId`, `orderId`, IP, correlation ID, device ID | Can be traced back or correlated to identify an individual |

**An ID is not harmless by default.** `customerId` or `orderId` can become personal data once linked to a customer profile. Hashing an email does not automatically make data anonymous; if dictionary matching or cross-source correlation remains possible, identification risk persists.

When reviewing an event, evaluate the **sensitivity of the combined dataset as a whole**. A city and a delivery timestamp may seem relatively generic in isolation, yet combined with a customer code and product description they can reveal private information.

### 2.1. What data should never appear in ordinary application events?

Authentication secrets (plaintext passwords, session tokens, refresh tokens, API keys, and private keys) **are not business facts to broadcast**. Keep them in dedicated secret/authentication management mechanisms; never add them to events just so a consumer can “avoid calling a service.”

For payment data, prefer **transaction reference codes** or tokens issued by the payment provider for authorized purposes, rather than placing full card numbers or security codes into Java objects, messages, or logs. Even a payment token can be sensitive if it can be used to execute valuable actions, so access to it must be controlled.

## 3. Where can an event expose data along its path?

An event in Spring Modulith can show up in far more layers than the `publishEvent(...)` call visible in source code.

```mermaid
flowchart TD
    A["Publisher: constructs event"] --> B["ApplicationEventPublisher"]
    B --> C["Spring event infrastructure"]
    C --> D["Listener module A"]
    C --> E["Listener module B"]
    B -.->|"When persistence is configured"| F["Event publication registry"]
    F -.->|"Recovery / resubmission"| C
    D --> G["Logs, traces, metrics"]
    E --> G
    F --> H["Database, backups, snapshots"]
    D --> I["External API / email / broker"]
```

Depending on configuration and library version, an event may be stored in the registry to track incomplete publications. In that case, **the payload can outlive the originating request and transaction**. Technical copies may also exist in database backups, diagnostic dumps, test fixtures, logs, and observability systems.

Mandatory design questions:

1. **Who publishes?** Which module truly owns the data and the event?
2. **Who receives?** Which listeners need this fact, and which exact fields do they need?
3. **Who stores?** Do an event publication registry, outbox, broker, or logs store the payload?
4. **How long is it kept?** How long does data remain in publications, backups, and logs after processing finishes?
5. **Who can read it?** Are database permissions, log aggregation, dashboards, and backup access overly broad?
6. **How does replay work?** Is replaying an old event still valid under current permissions and data state?

Spring Modulith helps govern architectural dependencies across packages/modules, but **does not automatically make every consumer authorized to read every field in an event**. Data protection must be addressed in contract design and infrastructure configuration.

## 4. Design principle: carry only what consumers genuinely need

A useful workflow is **purpose → consumers → fields → storage → retention**:

- **Purpose:** Which business occurrence does the event report? `OrderPlaced` is not a full copy of `Order`.
- **Consumers:** Does Inventory need `orderId` or line items? Does Notifications truly need the email immediately upon receipt?
- **Fields:** Which concrete action does each field enable for a consumer? Remove any field without a clear justification.
- **Storage:** If publications are persisted, is it acceptable to store those exact fields in the database and backups?
- **Retention:** After processing or replay, where does the data still need to live and under what policy?

This combines **data minimization** with Spring Modulith's business boundaries. The publishing module should announce **facts**, rather than dumping an entire database entity for every consumer's convenience.

### 4.1. Example of an event carrying too much data

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

// Illustrative example of a design that should not be used.
public record OrderPlacedUnsafe(
        UUID orderId,
        String customerName,
        String email,
        String phone,
        String shippingAddress,
        String accessToken,
        String fullCardNumber,
        BigDecimal negotiatedPrice
) {
}
```

The issue is not just `notifications` receiving the email. `analytics`, `inventory`, or future listeners can also receive the full payload; many default libraries and loggers print `record.toString()`, exposing all those fields. If the registry serializes the event, those fields may be persisted durably.

Keeping `accessToken` and `fullCardNumber` inside an event is especially dangerous and rarely has any valid business reason. Other fields might be genuinely needed in a specific flow, yet you must document **which consumer**, **which purpose**, and **which retention conditions** apply before accepting them.

### 4.2. A minimal public event

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Required event fields are missing");
        }
    }
}
```

This event announces that a specific order was placed and supplies identifiers for tracing. It contains no email, address, token, or card information.

However, **minimizing fields does not eliminate protection requirements**: `orderId` can still be a personally linkable identifier and must be handled under the system's data policies.

### 4.3. An event contract is an API, not an entity dump

```java
// Approach to avoid: passing an entire persistence entity to other modules.
public record OrderPlaced(OrderJpaEntity order) {
}
```

If consumers receive `OrderJpaEntity` directly, they may rely on internal fields, trigger lazy loading outside the transaction, or inadvertently serialize associations containing sensitive data. Whenever the entity changes, the event contract also changes unintentionally.

Define events using public records/DTOs, reviewing field lists and compatibility like an API. **Every new field must be reviewed for purpose, sensitivity level, and storage location.**

## 5. Three strategies for delivering data to consumers

No single strategy fits every case. Choose based on business requirements, consistency needs, and security.

| Strategy | Example | Pros | Trade-offs |
|---|---|---|---|
| **ID/reference only** | `OrderPlaced(orderId)` | Small payload, reduces spread of sensitive data | Consumers must read data via another API; data may have changed |
| **Purpose-scoped minimal snapshot** | `InvoiceIssued(invoiceId, currency, total)` | Consumers get exact data at fact occurrence time | Creates a data copy; requires protection, versioning, and retention policy |
| **Reference to access-controlled data** | `DocumentReady(documentId)` | Payload carries no sensitive content directly | Consumers must be authorized; data may expire/be deleted before retry |

### 5.1. ID-only with consumer lookup via a controlled API

For order confirmation emails, the `notifications` module can receive `OrderPlaced` and then call a **purpose-limited public read API** from the data-owning module to obtain needed contact info.

```java
// OrderNotificationQuery.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

// Public contract designed specifically for order notification purposes.
public interface OrderNotificationQuery {

    Optional<OrderNotificationContact> findContactForConfirmation(UUID orderId);
}
```

```java
// OrderNotificationContact.java
package com.example.shop.orders;

public record OrderNotificationContact(String email) {
}
```

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderNotificationQuery;
import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationListener {

    private final OrderNotificationQuery contacts;
    private final ConfirmationSender sender;

    ConfirmationListener(OrderNotificationQuery contacts, ConfirmationSender sender) {
        this.contacts = contacts;
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        contacts.findContactForConfirmation(event.orderId())
                .ifPresent(contact ->
                        sender.sendOnce(event.orderId(), contact.email()));
    }
}
```

This is **contract-illustrative code**; implementations for `OrderNotificationQuery` and `ConfirmationSender`, along with real access-control policies, must be provided.

The key insight: only the module sending confirmations needs the email address; the public event does not have to share emails with every subscriber. Still, **a public Java interface does not enforce authorization by itself**. Control which consumers are allowed to call it, limit query capabilities, audit accesses, and protect responses when sensitive data is returned.

This approach has a trade-off: the email may be updated or personal data erased after `OrderPlaced` occurs but before the listener runs. If emails must go to the address **confirmed at order placement time**, model a snapshot or a dedicated notification work-item record stored and protected strictly for that purpose, rather than assuming a live query will always match.

### 5.2. Minimal snapshot when “value at occurrence time” is mandatory

For example, an issued invoice may need to record `currency` and `total` at issuance time to guarantee historical accuracy. For a transaction-time recipient email, the data-owning module can create a **notification work item** holding that recipient address in a controlled store rather than putting full customer info into a general-purpose event.

Snapshots may be necessary provided that:

1. The purpose and consumers are clearly identified.
2. Only data needed for that purpose is copied.
3. Only authorized actors can access the copy.
4. Rules exist for encryption, retention period, and replay/erasure handling.
5. Schema or purpose changes are re-evaluated.

**Encrypting a payload** does not justify broadcasting arbitrary data: who holds decryption keys, where keys are managed, and where decrypted data appears afterward remain mandatory questions.

### 5.3. Controlled reference instead of URLs containing secrets

For sensitive documents, an event can carry `documentId`. An authorized consumer calls a service to fetch the document when needed. Avoid putting **long-lived pre-signed URLs**, bearer tokens, or access keys directly into events, since those values themselves act as credentials.

Access design must handle cases where a document is revoked, a user withdraws permission, or delayed processing causes the document to expire. A “document ready” event does not mean every listener has perpetual permission to access its contents.

## 6. Publisher and transaction boundaries: announce only valid facts

The publisher should emit events for business changes established within a transaction. Listeners performing side effects involving sensitive data should generally run **only after the originating transaction commits successfully**.

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order saved = orders.save(Order.from(command));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                saved.id(),
                clock.instant()
        ));

        return saved.id();
    }
}
```

`Order`, `OrderRepository`, `PlaceOrderCommand`, and the `Clock` bean must be defined per the real application. The example shows the publisher using a minimal public event to announce an order was recorded.

**Calling `publishEvent(...)` does not mean the database has committed at that instant.** For consumers sending emails or querying private details to dispatch confirmations, use `@TransactionalEventListener` with phase `AFTER_COMMIT` or an appropriate `@ApplicationModuleListener`. If the transaction rolls back, post-commit listeners must not send confirmation messages.

`@ApplicationModuleListener` combines transaction-bound event handling with asynchronous execution and a separate listener transaction in supported Spring Modulith versions. Appropriate async infrastructure (`@EnableAsync` or equivalent configuration), transaction manager, and executor must be configured; the annotation **does not automatically guarantee** data safety or consumer authorization.

### 6.1. Do not log payloads on error

A common mistake is logging the entire event inside a catch block:

```java
// Avoid when the event may contain sensitive data.
log.error("Failed to handle event {}", event, exception);
```

With Java `record`s, `toString()` exposes component values; a single careless log statement creates a copy of sensitive data inside log aggregation.

Instead, log **event type**, **permitted correlation identifiers**, **listener name**, **categorized error code**, and **processing status**. If an identifier is personally linkable, apply the appropriate logging policy to it as well.

## 7. Event Publication Registry: payloads can become persisted data

Spring Modulith tracks event delivery to listeners via the **Event Publication Registry**. When durable persistence is enabled (such as JDBC/JPA depending on the release in use), publication metadata and data needed for recovery can be persisted in the database.

This has two consequences:

- **Consumer failures are no longer purely in-memory.** Incomplete publications can persist for investigation and reprocessing.
- **Event payloads may live longer than anticipated.** Any sensitive field placed in an event risks ending up in publication storage, backups, diagnostic snapshots, and replay data.

Treat the registry and any corresponding outbox/inbox tables as **protected data stores**, not “unclassified” technical buffers. Exact stored contents and retention depend on the integration, version, serializer, and operational setup.

### 7.1. Review before enabling persistence

| Area | Review question |
|---|---|
| Stored contents | Does the registry serialize the entire event or only a reference? Do any personal fields appear? |
| Access control | Which DB accounts, admin tools, backup readers, and dashboards can read publications? |
| Encryption | How are the database, disks, backups, and transport protected? Where are keys managed? |
| Serialization | Can legacy events still be decrypted/deserialized after schema or key rotation? |
| Retention period | How long are completed, failed, and abandoned publications kept? |
| Deletion/anonymization | Is there a mechanism to handle expiration, revocation, or policy-mandated erasure requests? |
| Recovery | Upon replay, does the consumer still hold valid permission and legitimate purpose to use the data? |
| Audit | Who viewed, extracted, or replayed publications containing sensitive data? |

Do not assume Spring Modulith enforces infinite retries, automatically purges all publications, encrypts payloads out of the box, or handles erasure requests automatically. Those behaviors depend on configuration and release capabilities; **verify them in the running system**.

### 7.2. Forgotten backups and copies

Even after deleting publications from the primary table, data may persist in:

- Database backups or snapshots.
- Dumps exported for debugging or reproducing bugs.
- Logs containing serialized event parameters.
- Data warehouses or separately synced audit systems.
- Test fixtures copied from production data.

Maintain a **data flow inventory**, documenting purpose and retention periods at each location. “Deleted from the publication table” is insufficient proof that data no longer exists across the ecosystem.

## 8. Retries, idempotency, and the risk of using stale or revoked data

A post-commit consumer may fail and be resubmitted. The same fact can be reprocessed; meanwhile, personal data may have been updated, consent revoked, or records erased in the interim.

Example:

1. `OrderPlaced` is recorded at T1.
2. The email-sending listener fails; the publication remains incomplete.
3. The customer changes their email or notification preferences at T2.
4. A recovery mechanism replays the publication at T3.

If the email lived inside the T1 event, the consumer may send the notice to the old address. If the consumer queries the email at T3, it may retrieve the new address—which can also **be wrong** if business rules require sending to the placement-time address.

Therefore, design must decide between **snapshot vs. current state**, and record the appropriate *purpose of use* and *validity rules*. When data has been deleted or the user no longer permits processing, consumers must have an explicit handling path (controlled skip, job cancellation, business completion marker, or investigation), rather than resurrecting old data from the payload.

### 8.1. Idempotency is no excuse for carrying secrets

You can use `(consumerId, eventId)` as the fact-processing key or `(orderId, notificationType)` for “one confirmation email per order,” backed by an appropriate unique constraint or atomic transaction.

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Identifiers are inputs to the idempotency mechanism,
    // not a reason to put the entire customer profile into the event.
    notificationJobs.enqueueOnce(
            event.orderId(),
            "ORDER_RECEIVED",
            event.eventId()
    );
}
```

`notificationJobs.enqueueOnce(...)` is an illustrative application-implemented API. It needs an atomic/unique mechanism to prevent race conditions when the same event is processed concurrently.

If an external worker subsequently sends the email, “sent” and “marked complete” happen in two separate systems. Still account for recipient-side idempotency keys, delivery status, and recovery. Spring Modulith's registry does not automatically provide **exactly-once side effects** with external systems.

### 8.2. Do not “resurrect” deleted data from events

If an event carries a full address or profile, replaying an old publication can cause a consumer to recreate a record the system recently deleted. In systems with erasure/anonymization policies, verify **current validity status** before recreating or exporting data, and ensure cleanup and replay mechanisms coordinate properly.

This is a strong reason to prefer payloads carrying **controlled references** over personal snapshots in broadcast events whenever business correctness permits.

## 9. Module permissions: architectural boundaries vs. security boundaries

Spring Modulith defines modules by packages/APIs and can verify invalid dependencies via `ApplicationModules.verify()`. This is useful for preventing one module from directly accessing another module's internal classes.

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

However, **module boundaries are not security boundaries**. Beans still run inside the same process and typically share the same system identity. An architecturally valid public API or event listener can still expose sensitive data to an unintended consumer.

When designing a public API for listeners to read data:

1. Scope permissions by **business task and purpose** (such as `findContactForConfirmation`), avoiding broad APIs like `findAnyCustomerData`.
2. Return only permitted fields via dedicated DTOs instead of full entities.
3. Identify caller identity/context when real access control is required.
4. Restrict bulk querying, mass export, or cross-account access.
5. Audit access thoroughly enough for investigations without exposing the protected data itself.

When multiple modules within the same process require **strong privilege separation**, Java interfaces and package conventions may not suffice. Evaluate access controls at the database/API layer or execution architecture appropriate to the threat model.

## 10. Protecting data when integrating over networks or brokers

Spring Modulith's internal application events are published within the application process. Forwarding events to an external message broker or remote service introduces **a new data boundary** that must be designed explicitly.

For example, an internal `OrderPlaced` can be translated by an adapter into a partner integration event:

```text
Internal fact: OrderPlaced(eventId, orderId, occurredAt)
         |
         v
Integration adapter: determines recipients and permitted data
         |
         v
External message contract: minimal payload scoped to partner purpose
```

Do not automatically serialize entire domain events to a broker because:

- External partners have different contracts and trust levels from internal modules.
- Brokers, DLQs, replay topics, and data lakes have their own retention periods.
- Event schemas/versions may persist for years.
- Encryption in transit (such as TLS), authentication, topic/queue authorization, and proper auditing are required.
- A secret can linger inside a dead-letter queue even after the originating application deleted the event.

TLS protects data **in transit**, not at rest, not topic read permissions, not retention limits, and not data handling after a consumer decrypts it.

## 11. Logging, tracing, metrics, and exception handling

Sensitive data can leak during operations even when the initial event contract was well designed. Watch for places that produce copies:

| Location | Risk | Mitigation |
|---|---|---|
| `record.toString()` or logging `event` | Prints the entire payload automatically | Log only allowlisted fields |
| Exception messages | Embeds emails, card numbers, SQL parameters, or external responses | Use stable error codes; sanitize exception text and stack traces |
| HTTP request/response debugging | Logs full bodies on endpoints returning sensitive data | Disable or mask body logging on sensitive endpoints |
| Distributed tracing | Puts emails, tokens, or addresses into span attributes/baggage | Use safe metadata only; avoid sensitive user input |
| Metric labels | Uses `orderId`, email, or token as labels | Use low-cardinality labels without identifying data |
| Test logs and CI artifacts | Real data snapshots or secret fixtures | Use synthetic data; restrict artifacts and retention |
| Registry admin dashboards | Displays raw payloads verbatim | Mask fields, restrict permissions, audit access |

Example of selective logging:

```java
private static final Logger log =
        LoggerFactory.getLogger(ConfirmationListener.class);

@ApplicationModuleListener
void on(OrderPlaced event) {
    log.info(
            "Consuming event type={} eventId={}",
            "OrderPlaced",
            event.eventId()
    );

    // Internal handling; do not log contact.email() or tokens.
    process(event);
}
```

This is an **illustrative snippet inside a listener class** assuming a `process` method and SLF4J imports. `eventId` is a correlation identifier; it still needs classification and governance if linkable to a personal profile. Depending on policy, a dedicated observability correlation ID can be used instead, without blindly claiming every ID is “completely safe.”

### 11.1. Redaction must happen wherever data appears

Masking only in a dashboard UI is insufficient if the log pipeline still stores raw payloads. Combine:

- Minimal payload design right at the publisher.
- Avoiding logs containing whole events or requests.
- Redaction filters at log emission points and centralized pipelines where appropriate.
- Access controls, retention, and auditing for logs/traces.
- Regression tests covering especially high-risk fields.

A regex masking emails in logs can miss alternate formats, encoded payloads, or combined attributes. Consequently, **allowlisting logged fields** is usually more reliable than blocklisting things that “look like” sensitive data.

## 12. Encryption and key management

If an event must carry sensitive data, encryption can add a layer of defense. However, distinguish:

| Mechanism | Primarily protects | Does not solve |
|---|---|---|
| TLS between services/brokers | Content in transit over the network | Content in DBs, logs, or consumers after decryption |
| Disk/DB/backup encryption | Data at rest on storage media | Access via authorized DB accounts |
| Field/payload encryption | Specific fields from parties lacking decryption keys | Misuse by authorized parties, compromised keys, or post-decryption logs |
| Tokenization | Reduces storage/transmission of raw data | Access to token vault, or misuse of the token itself |
| Masking/redaction | Limits info shown in logs/UIs | Original payload residing in other stores |

Questions when implementing encryption:

1. Who is authorized to decrypt?
2. How are keys provisioned, stored, rotated, and revoked?
3. Can legacy events still be deserialized and replayed after key rotation?
4. Does decryption drop data needed for valid processing or cause logs to print plaintext?
5. Are decryption failures detected and backlogged publications handled?

Never hardcode encryption keys in Java source code, event payloads, or configurations committed to a repository. When designing registries/replay, **readability of legacy events** must be balanced against key revocation, erasure, and data retention limits.

## 13. Schema evolution and inspecting every new field

Event contracts evolve over time. A small change like adding `customerEmail` to `OrderPlaced` can be a **major expansion of data processing scope**, even without breaking compilation.

During pull-request reviews, every new field should answer:

- Is it necessary for this fact, or is a single consumer merely trying to save an API call?
- Which sensitivity classification does it fall under?
- Who will receive it, including future listeners and replay tools?
- If serialized in the registry, where will it be stored and for how long?
- Does it require encryption, masking, authorization, or retention changes?
- How will old events lacking this field be handled during replay?
- Could data consumers misinterpret its semantics or use it beyond its original purpose?

For durably persisted events, changing serializers, class names, field types, or encryption schemes also requires evaluating readability of old publications. Never resolve errors by filling in sensitive defaults or silently skipping legacy records without assessing business impact.

### 13.1. Should you create multiple events for different consumer groups?

Sometimes it is better to keep **one minimal public fact** (`OrderPlaced`) and a **purpose-scoped task** inside the consumer module (e.g., a `NotificationJob` persisted in a controlled store). When a consumer needs a sensitive snapshot, that copy can be managed independently under the job's access controls and retention rules.

Avoid splitting events merely to disguise modules improperly sharing an entity, or to route data over a “secret” topic that every consumer still has permission to read. Splitting contracts must be backed by real access controls.

## 14. Testing sensitive data in events

Alongside tests for publishers, listeners, commit/rollback, and retries, test the **data protection contract**.

### 14.1. Testing the public event's field set

With `OrderPlaced` as a Java `record`, a small test can lock down permitted fields:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Arrays;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTests {

    @Test
    void eventContainsOnlyApprovedFields() {
        var fields = Arrays.stream(OrderPlaced.class.getRecordComponents())
                .map(component -> component.getName())
                .toList();

        assertThat(fields).containsExactlyInAnyOrder(
                "eventId",
                "orderId",
                "occurredAt"
        );
    }
}
```

This test does not replace business review and does not prove every serializer is safe. It catches accidental additions of `email`, `token`, or entity references to a widely used record.

When using JSON serialization for publications, add serialization/deserialization tests with **the actual `ObjectMapper`/serializer** configured by the application. Verify no sensitive fields appear in JSON and that old events remain readable for recovery. Do not assume `@JsonIgnore` or UI-layer masking removes data across every serializer.

### 14.2. Testing the publisher with Spring Modulith

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventsTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents published;

    @Test
    void publishesMinimalOrderPlacedEvent() {
        // Project-specific fixture, not a Spring Modulith API.
        PlaceOrderCommand command = OrderFixtures.validCommand();

        var orderId = orders.placeOrder(command);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
```

`OrderFixtures`, repositories, and the test database must be defined in the real application. The test above proves the event is published with valid IDs; it **does not yet prove** the listener ran post-commit or that data does not leak through logging pipelines.

### 14.3. Testing commit, replay, and access control impact

| Scenario | Expectation to verify |
|---|---|
| Order-creation transaction rolls back | `AFTER_COMMIT` listener sends no confirmation and creates no side effects from uncommitted orders |
| Transaction commits | Listener receives only permitted data and processes strictly for its intended purpose |
| Consumer fails | Incomplete publication is detected and recovered per configuration |
| Same event replayed | Does not duplicate emails/jobs; does not write sensitive data into logs |
| Email changes between publish and retry | Behavior adheres to the defined snapshot or current-state policy |
| Data deleted or permission revoked before replay | Consumer follows policy cleanly without resurrecting deleted data |
| Field added to event contract | Allowlist test and data review catch the change |
| Log/trace/registry exports | Contain no policy-prohibited data and are viewable only by authorized roles |

When testing post-commit behavior, note that test methods annotated with `@Transactional` typically roll back at test end. Create transactions that **actually commit** or use appropriate transaction testing utilities, and await asynchronous listeners with a timeout. Avoid fixed `Thread.sleep(...)` calls as proof of listener completion.

## 15. A review process for events with sensitive data

Suppose the team wants to add `customerEmail` to `OrderPlaced` so `notifications` saves one query. Walk through this short review process:

1. **State the purpose:** Is the email for order confirmation or marketing? The two purposes have different permissions and retention periods.
2. **List all consumers:** `notifications`, `inventory`, `analytics`, the registry, and any broker adapters.
3. **Evaluate lower-data alternatives:** `OrderPlaced(orderId)` + restricted read API, or a dedicated notification job.
4. **Evaluate semantics:** Is the email at placement time needed, or the current email when the listener retries?
5. **Check persistence:** Will this field be stored in publications, backups, logs, or dead-letter queues?
6. **Check authorization and retention:** Who may read it, how long is it kept, when is it deleted, and how is replay handled?
7. **Add tests:** Contract allowlist, commit/rollback, idempotency, log redaction, and recovery failures.
8. **Record the decision:** Document rationale, operational ownership, and triggers requiring re-review.

If you cannot answer those questions, adding the sensitive field to the event is an unsubstantiated decision.

## 16. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Publishing a full JPA Entity | Leaks internal fields, lazy loading issues, couples to persistence schema | Use a minimal public event DTO/record |
| Adding email/address “for convenience” | Every listener and the registry can see the info | Use a purpose-specific API or controlled snapshot |
| Putting passwords/tokens in events | Can expose credentials in logs/serialization | Never pass secrets in events; use dedicated auth infrastructure |
| Assuming same-process means safe | Data can spread to listeners, DBs, logs, and integration adapters | Design for the full real-world data lifecycle |
| Relying on `@ApplicationModuleListener` to secure payloads | The annotation coordinates execution, not field-level access control | Enforce contracts and access controls separately |
| Masking only in dashboards | Raw data still lives in log storage | Prevent sensitive logs; use allowlists and pipeline redaction |
| Assuming DB encryption solves everything | Authorized consumers/DB users still read plaintext | Combine access control, encryption, and data minimization |
| Retaining event publications indefinitely | Expands data footprint, complicates erasure requests | Define explicit retention and lifecycles for registries/backups |
| Replaying old events without checking current validity | Uses revoked data or resurrects erased data | Enforce validity, expiry, and controlled skip/cancel policies |
| Testing only that events are published | Misses leaks during serialization, logging, and retries | Add contract tests and operational failure scenarios |

## 17. Practice exercises

### Exercise 1 — Redesigning an over-stuffed event

Given the event:

```java
public record OrderPlaced(
        String email,
        String fullName,
        String streetAddress,
        String accessToken,
        String cardNumber,
        String orderId
) {}
```

Classify each field and identify what `notifications`, `inventory`, and `analytics` listeners actually need. Design a new `OrderPlaced` and explain how an authorized consumer obtains additional details without reading internal entities/repositories directly.

**Hint:** Completely remove tokens and card numbers; consider an event with only `orderId`, `eventId`, and `occurredAt`, paired with purpose-scoped APIs/notification jobs. Recognize `orderId` as a personally linkable identifier.

### Exercise 2 — Email changed before retry

An order was placed with email A; the consumer failed; the customer changed their email to B; the next day the system replays `OrderPlaced`.

Write two valid policies for two different domains: sending to **the placement-time email** vs. **the current email**. For each policy, state the data source, protection measures, expiration rules, and how duplicate sends are prevented. Show why carrying only `orderId` is insufficient to decide without knowing the business requirement.

### Exercise 3 — Auditing publications and observability

A production bug logs `OrderPlacedUnsafe.toString()`. The event was already saved in the registry and the log aggregator. List the places to investigate, permissions to tighten, data to remediate per policy, and tests to add to prevent recurrence.

Evaluate **backups**, **log retention**, **replay**, **schema compatibility**, and future consumers that may subscribe to the event.

## 18. Summary

Designing events with sensitive data starts by **identifying the business fact and the minimum data that must be published**. A public event should never become a copy of an entity holding personal details, authentication secrets, or financial data. When consumers need extra details, make a deliberate choice among controlled references, purpose-scoped read APIs, and protected minimal snapshots.

In **Spring Modulith Application Events**, post-commit transactions prevent side effects on rolled-back data, while the Event Publication Registry supports observability and recovery of failed events. Neither **automatically provides data authorization, encryption, retention, or idempotency**. Govern payloads, listeners, persistence, logging, replay, and tests as parts of one cohesive cross-module data protection design.
