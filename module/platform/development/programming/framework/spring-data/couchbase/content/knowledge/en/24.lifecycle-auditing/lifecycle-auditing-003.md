# Separating Data Normalization from Side Effects in Spring Data Couchbase Callbacks

When Spring Data Couchbase prepares to save a document, `BeforeConvertCallback<T>` is a convenient place to modify an entity: normalizing statuses, trimming excess whitespace, and applying a consistent data format. However, if inside that very callback the application **sends emails**, **calls payment APIs**, **writes audit documents to another collection**, or **publishes messages to a broker**, a failed or retried save operation can leave unintended consequences.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. The goal is to design a clear boundary between **local data transformation** and **side effects**, applying to document mapping, repositories, `CouchbaseTemplate`, and reactive APIs. The examples also connect to auditing, CAS, Couchbase transactions, TTL, SQL++, scope/collection, and operational reliability.

Core principle:

> **Callbacks normalize data so it is written properly; the business layer decides what needs to happen; transaction/outbox mechanisms ensure critical changes and messages are not lost or duplicated without control.**

## 1. Distinguishing data normalization from side effects

### 1.1. What is data normalization?

*Normalization* transforms a representation into a consistent form according to deterministic rules. Examples:

- `" confirmed "` → `"CONFIRMED"`;
- `" new "` → `"NEW"`;
- channel code `" web "` → `"WEB"`;
- trimming leading/trailing whitespace from system-managed identifiers;
- ensuring required fields are non-empty before the converter builds JSON.

Given the same input, a normalization function **should produce the same output** and should not call external services to determine the result.

### 1.2. What is a side effect?

A side effect is any state change or external interaction extending beyond the value returned by a function or the object the pipeline intentionally processes:

| Example | Category | Should it go directly in a normalization callback? |
| --- | --- | --- |
| `status.trim().toUpperCase(Locale.ROOT)` | Deterministic value transformation | Acceptable. |
| Checking `status` belongs to allowed values | Local validation | Acceptable, for simple and stable rules. |
| Updating `normalizedStatus` field on the entity being saved | In-pipeline entity transformation | Acceptable, if independent of other tasks. |
| `emailClient.sendOrderConfirmed(...)` | Sending email | **No**. |
| `paymentGateway.capture(...)` | Calling payment gateway | **No**. |
| `messageBroker.publish(...)` | Publishing messages | **No**. |
| `auditRepository.save(...)` | Writing an extra document | **No** if done as a hidden side effect in a callback. |
| `otherCollection.upsert(...)` | KV write outside the current operation | **No**. |
| `Instant.now()`/`UUID.randomUUID()` on every call to “normalize” | Non-deterministic data generation | Avoid; use intentional metadata/ID generation rules. |
| Logging at an appropriate level without sensitive data | Observational side effect | Can be used selectively, but do not rely on logs for business guarantees. |

A callback may return the same entity or a new copy. **“Pure” in this lesson's design** primarily refers to the *internal normalization logic* being deterministic, performing no I/O, and creating no external business tasks. A callback mutating a property on a mutable entity is still a JVM state change, which is permitted under the mapping contract.

## 2. Why can a callback run multiple times?

Consider an order confirmation endpoint:

```text
POST /orders/order::1001/confirm
   |
   v
service.confirmOrder(...)
   |
   v
repository.save(order)
   |
   +--> BeforeConvertCallback
   |
   +--> Couchbase KV mutation
   |
   +--> result / exception
```

A callback may be triggered repeatedly when:

1. The API is retried by the client due to an HTTP timeout or network retry.
2. The service layer retries the operation after a CAS/optimistic locking failure.
3. A transaction re-executes part of its logic due to contention.
4. A reactive subscriber is re-created or a publisher is resubscribed/retried.
5. A background job picks up the same task from a queue again.
6. The same entity is saved across different operations in its business lifecycle.

There is no contract stating **“one business event equals exactly one invocation of `BeforeConvertCallback`”**.

Dangerous example:

```java
@Component
public class UnsafeOrderCallback
        implements BeforeConvertCallback<OrderDocument> {

    private final EmailSender emailSender;

    public UnsafeOrderCallback(EmailSender emailSender) {
        this.emailSender = emailSender;
    }

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument order, String collection) {

        if ("CONFIRMED".equals(order.getStatus())) {
            // DESIGN BUG: email goes out before KV mutation succeeds.
            emailSender.sendConfirmation(order.getId());
        }
        return order;
    }
}
```

In the example above, `EmailSender` is a hypothetical application interface, not a Spring Data API. If the Couchbase mutation fails due to a CAS conflict, the email may **already have been sent** even though the order status was not updated. If retried, the exact same email may be sent a second time.

## 3. Contract of BeforeConvertCallback in Couchbase

In modern Spring Data Couchbase, the interface looks like:

```java
package org.springframework.data.couchbase.core.mapping.event;

public interface BeforeConvertCallback<T>
        extends EntityCallback<T> {

    T onBeforeConvert(T entity, String collection);
}
```

`T` is the entity type. `collection` is the **collection name**, not the full `bucket.scope.collection` path and not proof that the user is authorized for the corresponding tenant.

**The callback runs before entity conversion for saving**, so it can return the normalized entity. It does not guarantee the subsequent write operation will succeed.

### Key implications

- **Returns entity:** the framework passes the returned entity to the next step. For immutable entities, a new instance can be returned.
- **Can throw exceptions:** validation errors here abort the conversion/save pipeline; this is not a system-wide distributed transaction rollback.
- **No exactly-once guarantee:** callbacks can re-run due to external retries and multiple invocation paths.
- **Not a security boundary:** callbacks do not replace authorization, tenant registries, or RBAC.
- **Registered via Spring context:** typically as `@Component` or `@Bean` beans discovered by the corresponding Template/repository.

Spring Data Commons documentation recommends **EntityCallback** over application events when you need to mutate entities at ordered checkpoints. That does not turn a callback into a commit mechanism or an outbox.

## 4. Domain model used throughout this lesson

Suppose an e-commerce system stores orders at:

```text
shop.commerce.orders
```

Minimal entity:

```java
package example.shop;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

import java.time.Instant;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String status;
    private String channel;
    private String customerId;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant modifiedAt;

    public OrderDocument() {}

    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public String getChannel() { return channel; }
    public void setChannel(String channel) {
        this.channel = channel;
    }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getModifiedAt() { return modifiedAt; }
}
```

`@Version` is used for CAS/optimistic locking and helps distinguish new/existing entities during auditing; it **is not an application-incremented modification counter**. The two `@Scope`/`@Collection` annotations in the example come from `org.springframework.data.couchbase.repository`, not Spring bean scope annotations.

Repository:

```java
package example.shop;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

The code examples below illustrate each responsibility. Some application interfaces like `NotificationPort` or `OutboxStore` are custom-defined to illustrate separation of concerns, not built-in Spring Data APIs.

## 5. Extracting normalization logic into a deterministic function

A clean, controllable approach is writing a **pure normalization function** and having the callback invoke it. Example:

```java
package example.shop;

import java.util.Locale;
import java.util.Set;

public final class OrderStatusNormalizer {

    private static final Set<String> ALLOWED =
        Set.of("NEW", "CONFIRMED", "CANCELLED");

    private OrderStatusNormalizer() {}

    public static String normalize(String input) {
        if (input == null) {
            throw new IllegalArgumentException("status is required");
        }

        String normalized =
            input.trim().toUpperCase(Locale.ROOT);

        if (!ALLOWED.contains(normalized)) {
            throw new IllegalArgumentException(
                "Unsupported order status: " + normalized
            );
        }

        return normalized;
    }
}
```

Characteristics:

- Same input → same output, independent of time or external systems.
- Does not touch network, DB, queue, or filesystem.
- Does not send notifications or modify other documents.
- Does not generate new UUIDs/timestamps that make the output fluctuate.
- Has explicit error conditions for invalid input.

`Locale.ROOT` prevents uppercasing results from depending on the server locale, useful for **enum-like business codes**. Do not mechanically apply this rule to human names, emails, or free-form text; those data types have their own semantics and internationalization requirements.

### Idempotency of normalization

A well-behaved normalization typically satisfies:

```text
normalize(normalize(x)) == normalize(x)
```

Example:

```text
normalize(" confirmed ") = "CONFIRMED"
normalize("CONFIRMED")   = "CONFIRMED"
```

This property ensures retries do not keep altering the value. However, **idempotency of a transformation does not mean idempotency of sending an email or publishing a message**; side effects require dedicated identifiers and deduplication mechanisms.

## 6. Callback acting solely as an “adapter” for normalization

Callback implementation:

```java
package example.shop;

import org.springframework.core.annotation.Order;
import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200)
public class NormalizeOrderBeforeConvert
        implements BeforeConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        entity.setStatus(
            OrderStatusNormalizer.normalize(entity.getStatus())
        );

        if (entity.getChannel() != null) {
            entity.setChannel(
                entity.getChannel().trim()
                    .toUpperCase(java.util.Locale.ROOT)
            );
        }

        return entity;
    }
}
```

The callback performs a targeted local transformation. It does not know and does not need to know:

- Who is sending the HTTP request.
- Whether the order has been paid yet.
- Whether an email was sent to the customer.
- Whether an audit event is required.
- Whether another document needs to be written to a different collection.
- When the message broker can accept messages.

**Do not use the collection name parameter in the callback to infer which tenant is allowed to operate.** Tenant-based routing must be checked in the service before saving; callbacks can run from internal jobs or other access paths.

### For immutable entities

If the entity is a record or immutable aggregate, the callback can return a normalized copy:

```java
// Pseudocode: for an entity with a withStatus(...) method
return entity.withStatus(
    OrderStatusNormalizer.normalize(entity.status())
);
```

This is a design pattern, not an existing method on the mutable `OrderDocument`. The key point is that mutating the incoming instance is not mandatory, but you **must return the exact instance** the pipeline should use next.

## 7. Validation differs from business state transition decisions

Normalizing `" confirmed "` to `"CONFIRMED"` does **not** answer whether the order is allowed to transition from its current state to `CONFIRMED`.

Separation of responsibilities:

| Question | Appropriate place to handle |
| --- | --- |
| Can `" confirmed "` be normalized to a valid code? | Normalizer/callback. |
| Is `"UNKNOWN"` in the allowed enum? | Normalizer/local validation. |
| Can a `CANCELLED` order transition back to `CONFIRMED`? | Domain service/aggregate with current state. |
| Does the caller have permission to confirm this order? | Authentication/authorization in the service. |
| Is the tenant ACTIVE and is the keyspace right? | Tenant registry/routing with verified permissions. |
| Are funds/inventory sufficient to confirm? | Business workflow, transaction, or saga. |
| Should an email be sent after confirmation? | Workflow/outbox/notification worker. |

Do not place the entire business flow inside a callback just because it “always runs on save.” An entity may be saved for many reasons: updating notes, technical synchronization, data migration, or error correction. If a callback sees `status=CONFIRMED` and sends an email, every auxiliary save could trigger unexpected emails.

## 8. Anti-pattern: callback both normalizes and sends notifications

Example to avoid:

```java
@Component
public class BadMixedResponsibilities
        implements BeforeConvertCallback<OrderDocument> {

    private final NotificationPort notifications;
    private final AuditEventRepository auditRepository;

    public BadMixedResponsibilities(
            NotificationPort notifications,
            AuditEventRepository auditRepository) {
        this.notifications = notifications;
        this.auditRepository = auditRepository;
    }

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        entity.setStatus(
            OrderStatusNormalizer.normalize(entity.getStatus())
        );

        if ("CONFIRMED".equals(entity.getStatus())) {
            notifications.sendOrderConfirmed(entity.getId());
            auditRepository.save(
                AuditEvent.forOrderConfirmed(entity.getId())
            );
        }

        return entity;
    }
}
```

`NotificationPort`, `AuditEventRepository`, and `AuditEvent.forOrderConfirmed` in this example are hypothetical application types. They illustrate a **design** flaw, not a standalone snippet that compiles without declaring those dependencies.

There are at least six risks:

1. **Side effect precedes commit:** the callback runs, but the save operation fails with a CAS error.
2. **Duplicate sends:** the client or service retries the same operation; the email goes out again.
3. **Half-written audit:** the audit document is saved, while the order save fails.
4. **Unintended recursion:** writing another entity that has a similar callback can trigger a chain of further writes.
5. **Latency:** slow email/API calls delay the document save request.
6. **Hard to test:** a mapping step requires running network calls, a broker, and another repository.

Even when a callback “only emits an event after save,” there is no guarantee the event is atomic with a transaction or delivered exactly once.

## 9. Mapping events are not a substitute for an outbox

Spring Data Couchbase provides mapping events such as:

- `BeforeConvertEvent<E>`;
- `BeforeSaveEvent<E>`;
- `AfterSaveEvent<E>`;
- `BeforeDeleteEvent<E>`;
- `AfterDeleteEvent<E>`.

A listener like `AbstractCouchbaseEventListener<E>` can receive events to observe the mapping process. However, these are **Spring application events**, not a distributed commit log.

Comparison:

| Desired action | `BeforeConvertCallback` | `AfterSaveEvent` | Outbox/worker |
| --- | --- | --- | --- |
| Normalize fields before writing | **Appropriate** | Too late | Not recommended. |
| Minimal technical logging | Possible, not preferred | Appropriate if aware of event limits | Possible in worker. |
| Send business notifications | No | No reliability guarantee | **Much better fit**. |
| Keep DB write and intent to publish consistent | No | No | Transactional outbox when transactions are supported. |
| Retry sending during temporary broker outage | No | No built-in durable mechanism | Worker + retry/backoff. |
| Prevent duplicate delivery to external systems | No | No | Idempotency/deduplication by event ID. |

Spring Data Commons documentation notes that application events depend on `ApplicationEventMulticaster`; with an asynchronous executor, listener execution timing can differ from expected ordering. Therefore, **do not use `BeforeConvertEvent` to perform mandatory entity mutations**, and **do not use `AfterSaveEvent` as a reliable message delivery protocol**.

## 10. Designing the service layer before discussing outbox

A well-structured service makes boundaries explicit:

```mermaid
flowchart TD
    A["Order confirmation request"] --> B["AuthN/AuthZ + tenant routing"]
    B --> C["Load current entity"]
    C --> D["Validate business state transition"]
    D --> E["Set status = CONFIRMED"]
    E --> F["Repository.save -> BeforeConvertCallback normalizes"]
    F --> G{"Couchbase mutation succeeded?"}
    G -->|No| H["Report error / controlled CAS retry"]
    G -->|Yes| I["Appropriate notification strategy"]
    I --> J["Best-effort or outbox depending on requirements"]
```

### 10.1. Simple best-effort, without pretending to be atomic

For non-critical notifications where occasional loss is acceptable, you can save first and then call the publisher:

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final NotificationPort notifications;

    public ConfirmOrderService(
            OrderRepository orders,
            NotificationPort notifications) {
        this.orders = orders;
        this.notifications = notifications;
    }

    public void confirm(String id) {
        OrderDocument order = orders.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found")
            );

        if (!"NEW".equals(order.getStatus())) {
            throw new IllegalStateException(
                "Only NEW orders can be confirmed"
            );
        }

        order.setStatus("CONFIRMED");
        orders.save(order);

        // Best-effort only: DB may succeed while
        // publisher fails; retrying the whole method may duplicate.
        notifications.sendOrderConfirmed(id);
    }
}
```

Both interfaces used by the service must be declared in your project; `NotificationPort` is not part of Spring Data. The example intentionally demonstrates that **even when sending after save**, you cannot claim two systems were updated atomically.

If notification is a mandatory guarantee, use a more reliable approach.

## 11. Transactional outbox: persisting event intent alongside business data

The **transactional outbox** idea is to store a document representing the “event to be published” in Couchbase **within the same transaction unit** as the order update. A separate worker reads the outbox and dispatches it to the broker/email service.

```mermaid
flowchart LR
    A["Command Service"] --> B["Couchbase Transaction"]
    B --> C["orders: status CONFIRMED"]
    B --> D["outbox: event PENDING"]
    D --> E["Dispatcher / Worker"]
    E --> F["Broker / Email Service"]
    F --> G["Idempotent Consumer"]
    E --> H["Update outbox status / retry"]
```

**Key distinction:** the outbox document is not automatically saved by a callback. The service or transaction handler **explicitly** writes both business data and outbox data using the appropriate transaction API.

### 11.1. Outbox document model

Example at `shop.operations.outbox_events`:

```json
{
  "eventId": "event::confirm::cmd-9d71",
  "eventType": "ORDER_CONFIRMED",
  "aggregateId": "order::1001",
  "tenantId": "tenant-42",
  "payload": {
    "orderId": "order::1001"
  },
  "deliveryState": "PENDING",
  "attempts": 0
}
```

A production design typically adds `createdAt`, `nextAttemptAt`, `traceId`, `schemaVersion`, lease/lock fields, and error classification, while avoiding storing secrets or unnecessary full payment details.

**The event ID should be stable for the same business command**. If each retry generates a random new event ID, consumers struggle to recognize two messages as representing the same business action.

### 11.2. Atomicity requires a real transaction

Two calls:

```java
orders.save(order);
outboxRepository.save(event);
```

**do not automatically form a transaction** just because they are written consecutively or share a bucket. You must use a **supported Couchbase transaction API** for your version and involved resources, or an equivalent reliability design tailored to your architecture.

Do not assume putting `@Transactional` on any Spring Data Couchbase service automatically turns two arbitrary KV operations or two external systems into an atomic transaction. Verify the transaction manager and API in use.

## 12. Couchbase Java SDK transaction example: writing order and outbox

This example focuses on **transaction boundaries**, rather than trying to nest Spring Data callbacks inside an SDK transaction. The direct Java SDK **bypasses** Spring Data callbacks; therefore, on this path the service must invoke the normalizer **before** entering the transaction.

Existing collections:

```text
shop.commerce.orders
shop.operations.outbox_events
```

Example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

// cluster is an already connected/authenticated SDK Cluster.
// Collections are pre-provisioned with appropriate permissions.
Collection orders = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

Collection outbox = cluster.bucket("shop")
    .scope("operations")
    .collection("outbox_events");

String orderId = "order::1001";
String commandId = "cmd-9d71";
String status = OrderStatusNormalizer.normalize(" confirmed ");

cluster.transactions().run(ctx -> {
    TransactionGetResult current = ctx.get(orders, orderId);
    JsonObject body = current.contentAs(JsonObject.class);

    if (!"NEW".equals(body.getString("status"))) {
        throw new IllegalStateException(
            "Order is not in NEW state"
        );
    }

    body.put("status", status);
    ctx.replace(current, body);

    JsonObject event = JsonObject.create()
        .put("eventId", "event::confirm::" + commandId)
        .put("eventType", "ORDER_CONFIRMED")
        .put("aggregateId", orderId)
        .put("deliveryState", "PENDING")
        .put("attempts", 0);

    ctx.insert(
        outbox,
        "event::confirm::" + commandId,
        event
    );
});
```

This is an SDK 3.3+ example with integrated transactions, based on documented `ctx.get/replace/insert` operations. Verify API details, versions, permissions, and transaction capabilities in your real environment.

### 12.1. What the example guarantees and does not guarantee

- **Intentionally transactional:** updating the order and inserting the outbox event share one transaction; if the transaction fails, the business change is not considered committed.
- **No `email.send` or `broker.publish` inside the lambda.**
- **No `orders.replace(...)` outside `ctx` inside the lambda**, as that operation would not participate in the active transaction.
- **Does not trigger Spring Data entity callbacks:** this is a direct SDK path; normalization is called explicitly.
- **Does not automatically resolve duplicate business commands:** if the same `commandId` is re-submitted after commit, inserting the same outbox ID may fail with “already exists” and the order status is no longer NEW. The service must check idempotency/command status, distinguishing valid duplicate requests from business conflicts.
- **Does not deliver the message immediately:** a worker still needs to read the outbox and dispatch it.

Specifically, **the transaction lambda can be retried**. Only execute operations supported by the transaction API and deterministic, recomputable domain logic. Do not call `UUID.randomUUID()` to generate a new event ID inside the lambda on every attempt; derive or compute a stable ID from the verified command outside the lambda.

### 12.2. Verifying transactions target the right collections

The transaction must read/write strictly `shop.commerce.orders` and `shop.operations.outbox_events`. A callback could be triggered by a repository targeting another collection, so it cannot replace explicit keyspace selection and permission checks in the transaction handler.

## 13. Dispatcher: “at least once” and duplicate prevention

Suppose the transaction has persisted a `PENDING` outbox event. The worker can:

1. Poll due events from `outbox_events` using SQL++ or a supported feed mechanism.
2. Claim events using an appropriate lock/lease and optimistic concurrency mechanism so multiple workers do not process them indefinitely in parallel.
3. Send the message to the broker or notification service with a **fixed event ID**.
4. Only after receiving a confirmed success response, update the state to `SENT`.
5. On send failure, update `attempts` and `nextAttemptAt`, retry with backoff; after a configured limit, route to dead-letter/review.

### Failure window that cannot be eliminated by outbox state alone

```text
Worker sends message successfully
             |
             v
Worker crashes before updating outbox = SENT
             |
             v
Event remains PENDING and is sent again
```

Hence an outbox normally provides **at-least-once delivery**, not automatic end-to-end exactly-once. Consumers must handle messages idempotently by `eventId`, e.g., persisting a processed-event key or applying a command with an idempotency key on the receiving system.

### Distinguishing two meanings of idempotency

| Operation | How is “repeating” interpreted? |
| --- | --- |
| `normalize(" confirmed ")` | Repeating yields the exact same result `CONFIRMED`. |
| `order.status = CONFIRMED` | Reassigning the same value may not alter business meaning, though saving again can change CAS/audit. |
| Sending email | Two sends produce two emails unless the provider supports deduplication. |
| Payment | Two captures can charge twice unless an idempotency key is used. |
| Writing outbox with the same event ID | Duplicates can be detected via key/unique constraint and reconciled. |
| Consumer processing the same event | Must check whether the effect was already applied before reapplying. |

Design **business command IDs, event IDs, and consumer dedupe keys** with a clear relationship rather than minting arbitrary new IDs on every callback or retry execution.

## 14. Do not use AfterSaveEvent to pretend to be a transaction commit hook

A frequently suggested alternative is moving `email.send(...)` from `BeforeConvertCallback` to `AfterSaveEvent`. That avoids sending **before** a normal mutation completes, yet fails to solve key issues:

- App crashes after DB write but before the event handler sends.
- Event handler sends successfully but fails before recording delivery state.
- `ApplicationEventMulticaster` uses an async executor, so the listener has not finished when the request returns success.
- Retries at the HTTP/service layer emit another `AfterSaveEvent`.
- A multi-document transaction or workflow can fail at another step.
- Direct SDK or SQL++ DML does not emit Spring Data mapping events.

Therefore:

- `AfterSaveEvent` can be used for **logs/metrics/local observation**.
- Use an outbox, CDC, or a reliable workflow when **business events must not be lost**.
- Never treat `AfterSaveEvent` as the single source of truth for transaction commit or external delivery.

## 15. CAS: why a callback “already ran” yet save still failed

Couchbase uses CAS (*Compare-And-Swap*) as document version metadata. Spring Data Couchbase supports `@Version` for optimistic locking when saving entities.

Scenario:

```text
T1 reads order::1001, CAS=A, status=NEW
T2 reads order::1001, CAS=A, status=NEW
T1 changes to CONFIRMED, save succeeds, CAS=B
T2 changes to CANCELLED, save uses CAS=A -> conflict
```

If T2's callback already sent an “order cancelled” email before the mutation, the email could arrive even though the cancellation **failed**.

### Controlled retries

Instead of infinitely retrying the exact same stale entity:

1. Catch the optimistic locking exception in the service.
2. Reload the current document and new version.
3. Re-validate business state transition preconditions.
4. Apply the command deterministically.
5. Retry within bounds, with proper backoff and metrics.
6. If no longer applicable, return a conflict/validation error.

During retries, a normalizer is safe because it produces the same output. Email/payment calls in a callback are **unsafe** because retrying means duplicating external actions.

Note that Couchbase's `@Version` maps to an opaque CAS value, not an app-managed `version++` integer. Two documents with the same ID in two different collections have different CAS values.

## 16. Auditing: metadata is a separate responsibility from business side effects

Spring Data auditing supports:

- `@CreatedDate`, `@LastModifiedDate`;
- `@CreatedBy`, `@LastModifiedBy`;
- `@EnableCouchbaseAuditing`;
- `AuditorAware<T>` / corresponding reactive auditor mechanisms.

Auditing can run within the entity callback system. It is a mechanism for **populating metadata on the document being saved**, not automatically generating full audit trails or external messages.

### Clear distinctions

| Responsibility | Example | Recommended handling |
| --- | --- | --- |
| When entity was created | `createdAt` | Spring Data auditing. |
| Last modifier | `modifiedBy` | Auditing from a trusted security context. |
| Status normalization | `"confirmed" → "CONFIRMED"` | Normalizer and `BeforeConvertCallback`. |
| Unmissable log of every transition | `ORDER_CONFIRMED` event | Domain workflow + outbox/CDC. |
| Sending notifications | Email/SMS/webhook | Post-commit dispatcher with retry/dedup. |

If a callback manually sets `createdAt = Instant.now()` on every save, retries can overwrite the original creation time. Use standard auditing with an appropriate clock/`DateTimeProvider` configuration, or explicit timestamp creation rules in the service.

In Couchbase, `@Version` plays an important role when auditing detects new vs. existing entities. When upgrading Spring Data, verify the ordering of auditing callbacks and custom callbacks rather than assuming all versions behave identically.

## 17. TTL, keyspace, and indexes are not the concern of normalization callbacks

### 17.1. TTL

TTL/expiry is a document lifecycle policy on Couchbase Server, not equivalent to `createdAt`/`modifiedAt` timestamps. For example, a session may need to expire after 30 minutes, while an order should not auto-expire under the same rule.

Set expiry on the write operation or bucket/collection configuration as needed. **Do not send a “session expired” email inside a save callback** and treat it as real expiry notification: the document can expire later on the server without ever passing through your Java application callback.

### 17.2. Scope and collection

`BeforeConvertCallback<T>` receives the collection name, but does not verify the full bucket, scope, tenant, or permissions. If an application has:

```text
shop.tenant_acme.orders
shop.tenant_globex.orders
```

the callback may receive the name `orders` for both. Therefore, do not rely on the `collection` parameter to determine which tenant the caller is allowed to read/write.

### 17.3. SQL++ and indexes

Finders like `findByStatus` typically use SQL++ and require appropriate index/scan consistency choices; `findById` typically uses KV. A pre-write normalization callback can produce `status=CONFIRMED`, yet a SQL++ query immediately after writing might temporarily miss the document due to secondary index lag.

Do not fix this by putting `Thread.sleep(...)`, `cluster.query(...)`, or `indexManager.createIndex(...)` inside a callback. Design queries and indexes at the data access and operations layers; select scan consistency when business needs require read-your-writes.

## 18. In reactive flows: side effects can repeat due to subscription/retry

Reactive Spring Data Couchbase provides `ReactiveBeforeConvertCallback<T>` returning `Publisher<T>`:

```java
package example.shop;

import org.springframework.data.couchbase.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveNormalizeOrder
        implements ReactiveBeforeConvertCallback<OrderDocument> {

    @Override
    public Mono<OrderDocument> onBeforeConvert(
            OrderDocument entity, String collection) {

        try {
            entity.setStatus(
                OrderStatusNormalizer.normalize(entity.getStatus())
            );
            return Mono.just(entity);
        } catch (IllegalArgumentException error) {
            return Mono.error(error);
        }
    }
}
```

Do not use a reactive callback to execute:

```java
// Do not do this:
return Mono.fromRunnable(() -> emailSender.sendConfirmation(id))
    .thenReturn(entity);
```

Because a publisher can be resubscribed, retried, or cancelled. Calling external services here easily loses control and cannot guarantee atomicity with the save operation.

### Do not confuse doOnNext and doOnSuccess with an outbox

The following **does not guarantee reliable message delivery**:

```java
return reactiveOrderRepository.save(order)
    .doOnSuccess(saved ->
        notifications.sendOrderConfirmed(saved.getId())
    );
```

Besides the risk of blocking inside the side effect, `doOnSuccess` is a Reactor observation hook, not a transaction commit, and cannot recover if the app crashes between the DB commit and notification.

If you genuinely need to chain an asynchronous task after save, you can use `flatMap` with a `Publisher` from a reactive client; however, that is still only **best-effort sequencing**, not atomic cross-system delivery. For reliability requirements, use an appropriate outbox/worker.

### Reactor retry can re-trigger callbacks

```java
Mono<OrderDocument> result =
    reactiveOrderRepository.save(order)
        .retry(2);
```

On error, `retry(2)` can resubscribe upstream. It cannot tell whether the previous write actually committed if the error was an ambiguous timeout. Do not attach notifications without an idempotency protocol. With `@Version`, retrying with the same stale entity version can still fail; reload and reapply the command at the service layer.

## 19. Defining architecture with small interfaces

A testable design can separate four components:

```java
public interface OrderStatusPolicy {
    void requireCanConfirm(OrderDocument order);
}

public interface OrderCommandStore {
    // Executes the business command; can be implemented
    // using Spring Data repository or Couchbase SDK transaction.
    void confirmOrder(String orderId, String commandId);
}

public interface NotificationPort {
    void sendOrderConfirmed(String orderId, String eventId);
}

public interface OutboxPublisher {
    // Called by the worker after claiming an outbox event.
    void publishPending(OutboxEvent event);
}
```

These are **illustrative application interfaces**, not Spring Data APIs. The separation clarifies:

- `OrderStatusNormalizer`: handles data values only.
- `OrderStatusPolicy`: business state transition rules.
- `OrderCommandStore`: persists state and event intent under a consistent protocol.
- `OutboxPublisher`: dispatches events externally with retry and deduplication.
- `NotificationPort`: adapter to email/broker, kept out of entity callbacks.

This lets you test the normalizer without running Couchbase, while transaction/outbox tests can run with Testcontainers and a fake publisher.

## 20. Unit testing normalizer correctness and idempotency

Pure Java + JUnit tests:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderStatusNormalizerTest {

    @Test
    void trimsAndUppercasesWithoutExternalWork() {
        assertEquals(
            "CONFIRMED",
            OrderStatusNormalizer.normalize(" confirmed ")
        );
    }

    @Test
    void normalizationIsIdempotent() {
        String once =
            OrderStatusNormalizer.normalize(" new ");

        String twice =
            OrderStatusNormalizer.normalize(once);

        assertEquals("NEW", once);
        assertEquals(once, twice);
    }

    @Test
    void rejectsUnsupportedValue() {
        assertThrows(
            IllegalArgumentException.class,
            () -> OrderStatusNormalizer.normalize("PAID_BY_MAGIC")
        );
    }
}
```

These unit tests use no network, require no Couchbase, and give fast feedback. Add a direct callback test to confirm the callback returns the normalized entity:

```java
@Test
void callbackOnlyChangesLocalEntity() {
    OrderDocument input =
        new OrderDocument("order::1", " confirmed ");

    NormalizeOrderBeforeConvert callback =
        new NormalizeOrderBeforeConvert();

    OrderDocument result =
        callback.onBeforeConvert(input, "orders");

    assertEquals("CONFIRMED", result.getStatus());
}
```

This test **does not prove Spring wired the callback into the repository**. A follow-up integration test is needed.

## 21. Integration test: verifying persisted data and absence of hidden side effects

An integration test against a Couchbase test instance should:

1. Create `shop.commerce.orders` in the test environment.
2. Register the `NormalizeOrderBeforeConvert` bean.
3. Save an entity with `status=" confirmed "` via repository/Template.
4. Use the Java SDK to **read JSON directly at the full keyspace**.
5. Assert `status="CONFIRMED"` and that the data sits in the right collection.
6. Use a fake `NotificationPort`/mock broker to assert **no message was sent from the callback**.
7. Trigger a CAS conflict or validation error and verify no notification is emitted.
8. If using an outbox, test transaction rollback and confirm an outbox event exists only when the business change commits.

Pseudo-integration test example:

```java
String id = "it::" + java.util.UUID.randomUUID();

orderRepository.save(
    new OrderDocument(id, " confirmed ")
);

// sdk is a Couchbase Java SDK Cluster configured for the test.
var raw = sdk.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

org.junit.jupiter.api.Assertions.assertEquals(
    "CONFIRMED",
    raw.getString("status")
);
```

This snippet is a **test body**, not a standalone class. It requires an application context, SDK client, credentials, and provisioned scope/collection and bucket. Using the SDK as an oracle avoids the pitfall where `repository.save` and `repository.findById` are both misconfigured yet mutually validate each other.

### Critical failure injection scenarios

| Test case | DB state | Expected side effects |
| --- | --- | --- |
| Normalizer validation fails | Not written | No email/message sent. |
| CAS conflict | Current command not committed | No event sent for the failed attempt. |
| Insufficient collection write permissions | Command fails | No business notification. |
| Transaction updating order + outbox rolls back | Neither committed | Worker has no event to publish. |
| Commit succeeds, worker has not run yet | Order and outbox exist | Not sent yet, but intent to publish is persisted. |
| Worker crashes after publish before acking outbox | Order/outbox still exist | Retries allowed, consumer dedupes by event ID. |
| Retry with same `commandId` | No uncontrolled new side effects | Returns status result or detects duplicate intentionally. |
| Reactive resubscribe | May re-invoke save | Callback normalizes consistently; side effects stay outside callback. |

## 22. Testing callbacks without depending on an email client or clock

If a callback requires mocking an email sender, HTTP client, payment gateway, or broker just to test `status` normalization, that is usually a sign the callback is carrying **too many responsibilities**.

Keep normalizer dependencies minimal:

```java
public final class OrderStatusNormalizer {
    // Do not inject repository, clock, HTTP client, or message broker.
}
```

However, not every normalization is always “dependency-free.” A rule might require a managed configuration set of codes. If the code set changes over time or by tenant, **snapshot/resolve it in the service** and pass the validated data into domain logic, instead of calling Config Service from `BeforeConvertCallback`.

Do not use a callback to read a reference table from the DB on every save: that causes N+1 I/O, unpredictable latency, and concurrency headaches. When relational data is needed, resolve it in the service/aggregate or during pre-validation before starting the write.

## 23. Security and multi-tenancy: callbacks are not access gates

In a tenant-per-scope model:

```text
shop.tenant_acme.orders
shop.tenant_globex.orders
```

a callback typically only knows the collection name `orders` and the entity being saved. If it calls a service to look up the tenant via an unstable request context or mutable singleton, you risk writing data to the wrong place.

Safe workflow:

1. Authenticate the principal at the request or job consumer boundary.
2. Verify tenant membership and operation permissions.
3. Consult the registry to determine the allowed keyspace.
4. Select the repository/Template for the right `bucket.scope.collection`.
5. Apply the business command.
6. Let the callback handle local entity normalization.
7. Persist events/outbox via the chosen transaction/workflow.

If using a shared collection with `tenantId` inside the document, the service must populate `tenantId` from a trusted source; a normalizer does not replace tenant predicates or ownership checks.

## 24. Common design mistakes

| Symptom | Root cause | Remediation |
| --- | --- | --- |
| Email sent before order save succeeds | Sent inside `BeforeConvertCallback`. | Move to workflow/outbox. |
| Email sent twice after timeout | Client retry or transaction lambda re-execution. | Stable event ID/command ID, consumer deduplication. |
| DB updated without an audit event | Two independent document writes, app crashed between them. | Transactional outbox or appropriate recovery design. |
| Callback increments `attempts` on every save | Normalization data coupled to execution count. | Move counter to worker/state machine with CAS. |
| `@CreatedDate` changes on every save | Callback manually sets timestamp or state detection fails. | Use standard auditing, check `@Version`, and test create/update. |
| Callback sends emails during migrations | Every save triggers the same hook. | Keep notifications out of lifecycle; distinguish business commands. |
| `AfterSaveEvent` not received by another worker | `ApplicationEvent` is scoped to a single Spring process. | Use broker/outbox/CDC for cross-service communication. |
| Listener mutates field but DB does not change | Async listener or event has no entity-returning contract. | Use `EntityCallback` for normalization. |
| Callback reads `orders` name and guesses tenant | Collection name lacks full context/authorization. | Authorize and select keyspace upfront. |
| Reactive callback blocks event loop | Synchronous HTTP/DB call inside callback. | Keep I/O out of callbacks; use reactive service/workflow if needed. |
| Direct SDK writes bypass normalization | SDK bypasses Spring Data callbacks. | Invoke normalizer explicitly or normalize in a shared service. |
| SQL++ UPDATE does not fire callbacks | Server executes DML directly. | Enforce data invariants across all write paths, not just callbacks. |
| Callback retried after CAS conflict | Save command was retried. | Idempotent normalization, reload/revalidate retry in service. |
| Outbox worker sends duplicates after crash | Outbox ack and broker publish are not atomic. | At-least-once + consumer dedupe/producer idempotency. |
| Split buckets yet notifications are lost | Transactions do not span external systems/clusters. | Evaluate transaction capabilities and saga/outbox within supported scope. |

## 25. Applied questions

**Question 1.** Why is `normalize(normalize(x)) == normalize(x)` useful in a callback?

**Answer:** a retried save operation will not keep altering an already normalized value, keeping data stable. However, this does not guarantee external notifications won't repeat.

**Question 2.** Is moving `email.send(...)` from `BeforeConvertCallback` to `AfterSaveEvent` safe enough?

**Answer:** no. The DB can commit and the app crash before sending, or the message can be sent while the event handler fails to record delivery. Mapping events are neither an outbox nor an exactly-once mechanism.

**Question 3.** A Couchbase save hits a CAS conflict after the callback runs. Do side effects inside the callback roll back automatically?

**Answer:** no. Emails, HTTP calls, or writes to other systems do not participate in the failing CAS mutation. Therefore, do not place them inside callbacks.

**Question 4.** A transaction lambda can be re-invoked. Should you generate `UUID.randomUUID()` inside the lambda for the event ID?

**Answer:** no, if you need the same business command to share a stable event ID. Compute or accept a trusted command ID outside the transaction and use it to derive the outbox key.

**Question 5.** Can you call `outboxRepository.save(...)` from `BeforeConvertCallback<OrderDocument>` to create an outbox entry?

**Answer:** no. It creates a hidden extra write that is not inherently atomic with the order save, risks recursion/retry issues, and blurs transaction boundaries.

**Question 6.** Are two sequential `save()` calls for order and outbox considered a transactional outbox?

**Answer:** no. You need a real transaction mechanism covering both mutations or an equivalent recovery design, paired with a separate dispatcher.

**Question 7.** Is reactive `Mono.doOnSuccess(...)` a reliable transaction commit point for sending emails?

**Answer:** no. It is just a Reactor operator/hook; resubscription, crashes, and broker errors can still drop or duplicate side effects.

**Question 8.** Why should callbacks not rely on the `collection` parameter to grant tenant access?

**Answer:** that parameter is typically only the collection name, lacking the full bucket/scope, authenticated principal, and verified membership; authorization belongs in the service layer.

**Question 9.** When using a direct SDK transaction, does `BeforeConvertCallback` run automatically?

**Answer:** no. Direct SDK calls bypass Spring Data mapping; invoke the normalizer explicitly in the appropriate processing path.

**Question 10.** An outbox worker successfully sends an event and crashes before setting `SENT`. Can it be sent twice?

**Answer:** yes. That is a classic at-least-once failure window. Consumers/notification providers must handle idempotency using the event ID.

## 26. Code review checklist

- [ ] Callback performs only simple normalization/validation on the entity being processed.
- [ ] Normalization function is deterministic and does not depend unnecessarily on network, system clock, or randomness.
- [ ] Normalization is idempotent per business rules.
- [ ] No `email.send`, `broker.publish`, payment API calls, or writes to other repositories inside callbacks.
- [ ] Callbacks do not perform authentication/authorization or tenant routing.
- [ ] Business state transitions in services are separated from normalization in callbacks.
- [ ] CAS/optimistic locking is handled with reload/revalidate and bounded retries where needed.
- [ ] Auditing uses standard Spring Data mechanisms; `@Version`/CAS is never manually modified.
- [ ] `AfterSaveEvent` is not used as a durable message delivery guarantee.
- [ ] Critical events use transactions/outbox or a recoverable workflow.
- [ ] Outbox keys/event IDs are stable per business command.
- [ ] Dispatcher supports retry/backoff, lease/CAS, and dead-letter handling.
- [ ] Consumers or providers support deduplication/idempotency.
- [ ] Direct SDK paths and SQL++ DML apply required normalization rules outside callbacks.
- [ ] Reactive paths contain no blocking I/O in callbacks and are tested for resubscription.
- [ ] Normalizer unit tests require no DB or mocked email client.
- [ ] Integration tests prove actual JSON persisted in the right collection; verify rollback errors and zero message emissions.
- [ ] TTL/indexes/RBAC on the outbox collection are properly designed so events are not purged before processing finishes.
- [ ] Logs/metrics do not expose sensitive data or tokens when recording errors.
- [ ] Verified Spring Data/Couchbase SDK versions and callback signatures from matching Javadoc.

## Conclusion

**Data normalization and side effects belong to two distinct levels of responsibility.** In Spring Data Couchbase, `BeforeConvertCallback` is suited for producing a consistent entity representation before the converter writes the document. Do not use callbacks or mapping events to authorize business operations, send external messages, or write multiple documents without explicit transaction boundaries.

When a business flow requires side effects, place the decision in the service/domain layer. If side effects cannot afford to be lost or duplicated and require high reliability, design a **transactional outbox + dispatcher + idempotent consumer**, while accounting for CAS, retries, reactive subscriptions, TTL, and actual supported transaction scope. Callbacks should be **safe to re-run, easy to test, and free of unexpected business side effects**.

## References

1. [Spring Data Couchbase — BeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/BeforeConvertCallback.html): `T onBeforeConvert(T, String)` signature and purpose of adjusting entities before saving.
2. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): execution ordering, registration, synchronous/reactive support, and differences from application events.
3. [Spring Data Commons — EntityCallback Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallback.html): generic binding, ordering, and exception propagation.
4. [Spring Data Couchbase — Entity Modeling and Auditing](https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/entity.html): `@Version`, optimistic locking, and auditing on entity save.
5. [Spring Data Couchbase — ReactiveBeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/5.4.7/api/org/springframework/data/couchbase/core/mapping/event/ReactiveBeforeConvertCallback.html): reactive callback returning `Publisher<T>`.
6. [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactional KV methods, transaction lambda retryability, and side-effect notes.
7. [Couchbase — Transaction Concepts](https://docs.couchbase.com/server/current/learn/data/transactions.html): Couchbase transaction scope and semantics.
8. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection scope and how Spring Data selects keyspaces.
