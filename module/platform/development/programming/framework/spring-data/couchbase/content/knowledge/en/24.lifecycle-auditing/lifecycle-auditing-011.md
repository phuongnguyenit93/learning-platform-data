# Business Events, Persistence Events, and Post-Commit Reliability in Spring Data Couchbase

In an ordering application, three statements sound similar yet carry completely different meanings:

- **“The order has been confirmed”**: a **business event**—a valid action transitioned the aggregate to a new state.
- **“Spring Data just saved an entity”**: a **persistence lifecycle event**—the framework observed an entity-processing step in the persistence pipeline.
- **“A confirmation message was delivered to another system”**: the outcome of **cross-system communication**—requiring commit, retry, acknowledgment, and deduplication mechanisms.

An `onAfterSave(...)` listener running successfully is **insufficient** to claim a multi-document transaction committed, let alone prove Kafka/RabbitMQ/a webhook received the message. Conversely, if Couchbase committed and the process is killed before sending a notification, data and messages can diverge without a recovery design.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. We will distinguish **domain events**, **Spring Data Couchbase mapping events/entity callbacks**, **Spring application events**, **transaction-bound events**, and **durable outboxes**; connecting them to `CouchbaseRepository`, `CouchbaseTemplate`, bucket/scope/collection, SQL++, CAS, TTL, auditing, SDK transactions, and reactive APIs. The goal is designing **post-commit** behavior that stays verifiable under crashes, timeouts, retries, and concurrency.

## 1. Four kinds of “events” to name accurately

| Kind | Example | Who emits it? | What does it guarantee on its own? |
| --- | --- | --- | --- |
| **Domain/business event** | `OrderConfirmed`, `PaymentAuthorized` | Domain/service after a business transition | Represents a meaningful business occurrence; **not yet durable or committed**. |
| **Persistence mapping event** | `BeforeConvertEvent`, `AfterSaveEvent` | Spring Data Couchbase | Observes a step in the entity lifecycle; **not an outbox**. |
| **Application event** | `ApplicationEventPublisher.publishEvent(...)` | Spring application | Dispatched inside the JVM per configuration; **not a durable message broker**. |
| **Integration event** | `order.confirmed.v1` sent via broker | Publisher/dispatcher | Depends on broker, ack, retry, dedup, and consumer; **not automatically atomic with Couchbase**. |

A single business command can produce all four kinds, but they must never be conflated.

Order confirmation service example:

```text
Command: ConfirmOrder(orderId, actorId, commandId)
    |
    |-- check permissions and domain rules
    |-- change state: NEW -> CONFIRMED
    |-- save order to Couchbase
    |      |-- Spring Data mapping lifecycle
    |      |-- server mutation / transaction commit
    |
    |-- persist intent to publish OrderConfirmed into durable outbox
    |-- dispatcher sends message from outbox
    |-- consumer dedupes and processes
```

Calling `orders.save(order)` **does not automatically generate** a semantically valid `OrderConfirmed`: a save for migration, address update, or metadata repair can touch the same entity without confirming the order.

## 2. Milestones within a write command

```mermaid
sequenceDiagram
    participant A as Application service
    participant SD as Spring Data
    participant CB as Couchbase
    participant MB as Message broker

    A->>SD: save(order)
    SD->>SD: BeforeConvert / auditing
    SD->>SD: Convert + BeforeSave
    SD->>CB: KV mutation / transactional operation
    CB-->>SD: Mutation acknowledged
    SD-->>A: save result / mapping AfterSave
    Note over A,CB: An outer transaction may still be uncommitted
    A->>CB: Transaction commit (if any)
    CB-->>A: Commit result
    A->>MB: Publish integration event (if called directly)
    MB-->>A: Ack or timeout
```

The diagram is **conceptual** and does not enforce a strict callback order across all releases. In Couchbase transactions, operations inside may be **staged**; logical commit and unstaging follow Couchbase's protocol. A callback firing after an entity operation cannot be equated with the **global commit** point of a transaction.

Separate four milestones:

1. **Callback ran:** the handler executed in the JVM.
2. **Mutation acknowledged:** a persistence step was acknowledged per that API.
3. **Transaction committed:** the entire transaction group reached its commit point.
4. **Integration event delivered/processed:** the broker acknowledged and the consumer processed per contract.

Never jump straight from milestone 1 to milestone 4.

## 3. Sample entity, auditing, and CAS

Suppose orders reside at:

```text
bucket: shop
scope: commerce
collection: orders

outbox:
shop.operations.outbox_events
```

Java entity:

```java
package example.shop.order;

import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;

    // Per Couchbase transaction docs: use @Version Long.
    @Version
    private Long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    public OrderDocument() {}

    public OrderDocument(
            String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

Repository:

```java
package example.shop.order;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

**Why choose `Long`?** **Spring Data Couchbase Transactions** docs require entities to have `@Version Long` to hold CAS. Spring Data's state detection uses `null` for a new wrapper version; when using primitive `long` in non-transactional examples, `0L` is typically the sentinel. **Never interpret CAS as revisions 1, 2, 3**.

Auditing can be enabled with:

```java
@Configuration
@EnableCouchbaseAuditing(auditorAwareRef = "securityAuditor")
public class OrderAuditingConfiguration {
}
```

The annotation example assumes matching imports and beans exist. `@Version`, `@CreatedDate`, and `@CreatedBy` do not authorize users or generate business events. Auditing is save metadata; `status=CONFIRMED` requires dedicated domain rules.

## 4. Domain events must be defined from business transitions

A domain event should carry **business meaning**, not merely say “save was called.”

```java
package example.shop.domain;

import java.time.Instant;

public record OrderConfirmed(
    String eventId,
    String commandId,
    String orderId,
    String tenantId,
    String actorId,
    Instant occurredAt,
    String schemaVersion
) {}
```

Fields:

- `eventId`: unique identifier for deduplication.
- `commandId`: command identifier for retry/idempotency handling.
- `orderId`, `tenantId`: business resource and partition.
- `actorId`: authenticated identity or trusted job/service identity.
- `occurredAt`: contract-defined business timestamp; **do not assume it is Couchbase's commit time**.
- `schemaVersion`: event payload version, **not CAS**.

If a client passes `actorId` in the request body and the service trusts it blindly, events can be spoofed. Obtain the actor from security/trusted job context and verify tenant/document permissions **before** transitioning state.

### Emission rule

```java
// Inside a domain service that authenticated and loaded the entity with CAS:
if (!"NEW".equals(order.getStatus())) {
    throw new IllegalStateException(
        "Only NEW orders may be confirmed"
    );
}

order.setStatus("CONFIRMED");

// From here we can construct OrderConfirmed as a business
// intent, though we must not claim it has committed yet.
```

Calling `repository.save(order)` to update a customer name or refresh schema **must not automatically emit `OrderConfirmed`**.

## 5. Spring Data Couchbase persistence events

`org.springframework.data.couchbase.core.mapping.event` Javadoc includes:

| Hook/event | Role |
| --- | --- |
| `BeforeConvertEvent<E>` | Before the entity is converted to storage representation. |
| `BeforeSaveEvent<E>` | Before saving the converted data. |
| `AfterSaveEvent<E>` | Follows the entity save step in its lifecycle. |
| `BeforeDeleteEvent<E>` | Before a delete operation via the mapping lifecycle. |
| `AfterDeleteEvent<E>` | Follows a delete operation in its lifecycle. |
| `BeforeConvertCallback<T>` | Synchronous callback before conversion. |
| `AfterConvertCallback<T>` | Synchronous callback after materialization on read. |
| `ReactiveBeforeConvertCallback<T>` | Reactive callback before conversion. |
| `ReactiveAfterConvertCallback<T>` | Reactive callback after read/materialization. |

These are **technical persistence-related events**, lacking sufficient business context on their own: “who was authorized to confirm,” “which command ID,” “before/after state,” or “whether external side effects were delivered.”

### Couchbase listener example

```java
package example.shop.observability;

import org.springframework.stereotype.Component;
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AbstractCouchbaseEventListener;

@Component
public class OrderPersistenceLogger
        extends AbstractCouchbaseEventListener<OrderDocument> {

    @Override
    public void onAfterSave(
            OrderDocument order,
            CouchbaseDocument document) {

        // Technical metrics/logging only; never send emails.
        // Do not treat this as a durable post-commit hook.
    }
}
```

This integrates `AbstractCouchbaseEventListener<E>` matching the Javadoc signature. Import `OrderDocument` from your application's package. Do not place broker publishing, payments, or webhook calls inside this listener when events must not be lost or duplicated.

**Note:** async event multicasters or callback ordering can alter observability/failure behavior. Check your active Spring configuration; never treat `AfterSave` as a transaction commit guarantee.

## 6. Why is AfterSave not AFTER_COMMIT?

A transaction can write multiple documents:

```text
order::1001        status=CONFIRMED
stock::sku-42      reserved=-1
outbox::event-99   PENDING
```

When saving `order` inside a transaction, the entity pipeline may reach `AfterSave` while a subsequent `stock` operation can still fail. **The outer transaction may roll back**.

Code like:

```java
@Override
public void onAfterSave(
        OrderDocument entity, CouchbaseDocument document) {

    // Dangerous:
    mailSender.sendConfirmation(entity.getId());
}
```

has multiple flaws:

1. The transaction may later roll back; an already-sent email cannot roll back.
2. The transaction may retry and invoke the listener again.
3. Network timeouts leave it ambiguous whether the email/broker received it.
4. The listener can fire on a save that was not a business confirmation.
5. Direct SDK or SQL++ DML calls bypass the listener.
6. If the listener throws after DB commit, the caller may see an error even though the document changed.

**Alternative:** separate **event intent** from the mapping lifecycle and persist it durably inside the same transaction as the aggregate change when needed.

## 7. How does EntityCallback differ from ApplicationEvent?

Spring Data Commons supports `EntityCallback`—hooks capable of transforming entities at defined phases. Application events are published via Spring's event infrastructure.

| Property | EntityCallback | ApplicationEvent |
| --- | --- | --- |
| Purpose | Mapping, validation/normalization, auditing | In-JVM event notification/observation |
| Input | Entity/collection/context per callback | Event object published by caller |
| Ordering | Supports `Ordered`/`@Order` | Governed by event multicaster/listeners |
| Reactive | Reactive callbacks return `Publisher` | Spring application events do not preserve Reactor Context on every path |
| Commit | Does not guarantee transaction commit | `@EventListener` is not bound to commit |
| Durability | No | No; emitting an in-JVM event is not an outbox |

Therefore, logic inside `BeforeConvertCallback` should handle persistence preparation: normalization, mapping, policy-compliant audit metadata, and lightweight invariant checks. Never use this callback as a **reliable event bus**.

### Auditing callbacks

`@CreatedDate`/`@LastModifiedDate` and `@CreatedBy`/`@LastModifiedBy` may be populated by Spring Data Couchbase's auditing callback. An auditing callback running **before a mutation succeeds** does not prove the document committed. A CAS failure or rollback can leave the JVM object with new timestamps while server JSON keeps old values.

## 8. Does Spring Data Commons @DomainEvents solve durability?

Spring Data Commons provides **`@DomainEvents` and `@AfterDomainEventPublication`** on repository-managed aggregate roots. It publishes domain events as **Spring application events** when repositories operate on aggregates via supported methods.

Conceptual example:

```java
@DomainEvents
java.util.Collection<Object> domainEvents() {
    return pendingDomainEvents;
}

@AfterDomainEventPublication
void clearDomainEvents() {
    pendingDomainEvents.clear();
}
```

**Limitations to understand:**

- Behavior depends on repository pathways/methods and the actual store/release; test against your active Couchbase version.
- It does not run for direct SDK `collection.upsert` or SQL++ DML.
- “AfterDomainEventPublication” refers to **publishing the Spring event**, **not** broker ack, nor does it prove Couchbase committed.
- If events remain in JVM memory and the process crashes before the broker receives them, no durable record exists to replay unless you design one.
- With immutable/copy aggregates, collection events and lifecycle state require care; do not assume every `deleteById` has an entity instance to emit domain events.

`@DomainEvents` can be used for best-effort internal notifications, but **never replace a durable outbox with it** when cross-system integration cannot lose events.

## 9. Spring @EventListener: convenient but not durable messaging

Example:

```java
@Component
public class OrderAnalyticsListener {

    @EventListener
    public void on(OrderConfirmed event) {
        // Update in-memory metrics/cache hint, best-effort.
    }
}
```

When a service calls:

```java
applicationEventPublisher.publishEvent(event);
```

Spring dispatches the event inside the application. By default, listeners may run synchronously; if the event multicaster or async annotations are configured differently, dispatch differs. In either case:

- The JVM can crash after save but before publishing.
- The event can publish in-JVM yet the broker/network fails.
- If published before commit, consumers can see events whose DB write later rolls back.
- If published after commit, the process can crash between the two steps.

**There is no automatic shared ACID transaction between Couchbase and a broker merely because Spring manages both.**

## 10. @TransactionalEventListener(AFTER_COMMIT): use within the right scope

Spring Framework supports:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
public class PostCommitMetrics {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(OrderConfirmed event) {
        // Best-effort metrics or cache invalidation.
        // DO NOT assume durable external publishing.
    }
}
```

`@TransactionalEventListener` defaults to `AFTER_COMMIT`; other phases are `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

**Two critical prerequisites:**

1. The listener requires an **active Spring-managed transaction when the event is published**. Without an active transaction, the listener **does not run** by default because `fallbackExecution=false`.
2. For reactive transactions, Spring Framework 6.1+ supports transaction-bound events when the **transaction context is propagated into the event source** via `TransactionalEventPublisher`; do not expect ThreadLocal transaction state like in imperative code.

`fallbackExecution=true` makes the listener run without a transaction, **but then no commit boundary exists to guarantee “after commit”**.

### Do not put @Transactional on a service and assume it uses Couchbase

An app with multiple transaction managers (SQL/RDBMS and Couchbase) can pick the wrong one. Identify the `CouchbaseTransactionManager`/transaction operator for your version and which transactional resources the repository joins. If an RDBMS transaction commits without Couchbase participating, an RDBMS `AFTER_COMMIT` **does not prove the Couchbase order committed**.

### Be careful writing to the DB from AFTER_COMMIT

Spring Framework documentation warns: after commit, transaction resources may still be accessible, so new data-access operations inside the callback can bind to the already-completed transaction context and **fail to commit** as expected. If a post-commit DB write is truly needed, start an explicit new transaction with proper propagation, though that still does not guarantee durable external delivery if the process dies. **An outbox is the more reliable choice** for integration events.

## 11. Spring Data Couchbase transactions differ from direct Java SDK transactions

Spring Data Couchbase documents transaction support via:

- `@Transactional` backed by a properly configured `CouchbaseTransactionManager`.
- `CouchbaseTransactionalOperator` for supported reactive paths.
- Supported operations/repositories inside Couchbase SDK transaction lambdas.

These mechanisms have **different semantics and integration details**. Example:

```java
@Service
public class OrderTransactionalService {

    private final OrderRepository orders;

    public OrderTransactionalService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderDocument updateStatus(String id) {
        OrderDocument current =
            orders.findById(id).orElseThrow();
        current.setStatus("CONFIRMED");
        return orders.save(current);
    }
}
```

This is a **skeleton** requiring `@EnableTransactionManagement`, a Spring-managed service proxy, a Couchbase transaction manager, `@Version Long` on the entity, and matching dependencies. Depending on version, some repository/query methods are not supported inside transactions; never equate every query method with transactional support.

### Spring AOP self-invocation

When a method in the same class calls `this.updateStatus(...)`, the transaction interceptor proxy can be bypassed. Hence **seeing the annotation in source does not prove a transaction actually started**. Verify with integration tests and your active transaction manager.

### Transaction retries

Couchbase docs emphasize a transaction body can be **re-executed**. Therefore keep code idempotent, never send HTTP/emails/broker messages inside the body, and never mint a different command/event ID per attempt.

## 12. SDK transactions do not automatically trigger @TransactionalEventListener

Code like:

```java
cluster.transactions().run(ctx -> {
    // ctx.get, ctx.replace, ctx.insert ...
});
```

uses the **Couchbase SDK transaction API**. Without corresponding Spring transaction synchronization, Spring's `@TransactionalEventListener` **is not automatically invoked** simply because the SDK committed.

Even when Spring Data entity operations are supported inside an SDK transaction lambda, **do not assume** a Spring transaction manager was opened. Distinguish SDK transactions from Spring's transaction-bound event lifecycle.

When reliable post-commit processing is needed from an SDK transaction:

1. The transaction creates an **outbox document** alongside the aggregate mutation.
2. After commit, an independent worker scans the outbox and publishes messages.
3. The worker retries, the consumer dedupes, and monitoring/reconciliation runs.

Never expect an in-JVM event published after `transactions().run(...)` to recover if the process crashes right after commit.

## 13. “After commit” still has distinct states

Couchbase distributed transactions have a commit point and a document **unstaging** step. SDK documentation distinguishes outcomes:

| Outcome | Meaning |
| --- | --- |
| Transaction succeeds, `unstagingComplete=true` | Commit point reached and document unstaging has finished. |
| Transaction succeeds, `unstagingComplete=false` | Committed, though cleanup/unstaging may still be in progress; some non-transactional readers may not see all documents immediately. |
| `TransactionFailedException` or `TransactionExpiredException` | Did not reach commit point; protocol handles rollback. |
| `TransactionCommitAmbiguousException` | Client **cannot know for sure** whether the transaction reached its commit point. |

**Important:** do not equate “SDK returned a successful result” with “every non-transactional reader already sees everything,” and never treat `TransactionCommitAmbiguousException` as a guaranteed rollback.

### Implications for event publishers

If a transaction commits and the process crashes before sending to the broker, the event is safe only if **the outbox record also committed**. On ambiguous commits, use a **deterministic `commandId`/`outboxId`** and reconciliation instead of retrying and minting a brand-new event unchecked.

## 14. Reliability goals: distinguishing commonly confused guarantees

| Claim | Can it be inferred from callbacks/auditors alone? |
| --- | --- |
| Handler ran | Yes, via logs or direct tests. |
| Document mutated | Not always; need write outcome. |
| Multiple documents committed atomically | No; requires an appropriate transaction. |
| Broker received message | No; requires broker ack. |
| Consumer applied side effect | No; requires processing ack/idempotency. |
| Event won't be lost on process crash | No; requires durable storage, e.g., outbox. |
| Event will never be processed twice | No; requires end-to-end dedup/idempotency. |
| Actor in event is authorized for tenant | No; requires authentication and authorization before command. |

End-to-end “exactly once” is a very strong claim. A practical standard pattern is **atomic aggregate+outbox** paired with **at-least-once publishing** and **idempotent consumption**. Transport may deliver duplicates while business side effects still apply once per event ID.

## 15. Transactional outbox: design principles

Instead of:

```text
save order -------- OK
send broker ------- crash
=> order confirmed yet message lost
```

use:

```mermaid
flowchart TD
    A["ConfirmOrder command"] --> B["Authenticate + authorize + validate"]
    B --> C["Couchbase transaction"]
    C --> D["Update order"]
    C --> E["Insert outbox event PENDING"]
    D --> F["Atomic transaction commit"]
    E --> F
    F --> G["Independent dispatcher scans outbox"]
    G --> H["Broker publish + ack"]
    H --> I["Mark outbox SENT / delivery progress"]
    I --> J["Idempotent consumer"]
    G -->|Crash / timeout| K["Retry after restart"]
    K --> G
```

**Core point:** order and outbox live inside the same supported transaction, so there is no case where the transaction succeeds having committed only one of the two.

This does **not** automatically guarantee exactly-once external delivery: a worker can publish and crash before marking `SENT`. Therefore stable `eventId`s and consumer deduplication are mandatory when side effects must not repeat.

## 16. Outbox document design

Example outbox JSON:

```json
{
  "eventId": "evt::order-confirmed::cmd-7b32",
  "commandId": "cmd-7b32",
  "aggregateType": "Order",
  "aggregateId": "order::1001",
  "tenantId": "tenant-acme",
  "eventType": "order.confirmed",
  "eventVersion": 1,
  "actorId": "user:7841",
  "occurredAt": "2026-11-25T03:00:00Z",
  "state": "PENDING",
  "attempts": 0,
  "nextAttemptAt": "2026-11-25T03:00:00Z"
}
```

Key fields:

- `eventId` and document key remain stable across retries of the **same command**.
- `commandId` serves business idempotency and reconciling ambiguous outcomes.
- `aggregateId/tenantId` support consumer partitioning and authorization.
- `eventVersion` tracks payload schema version; never confuse with CAS.
- `state`, `attempts`, `nextAttemptAt` drive the dispatcher and backoff.
- `actorId` comes from an **authenticated** principal/service identity, never from client request bodies.
- `occurredAt` is the contract-defined domain/event timestamp; **never claim it is exact commit time**.

Some systems embed full event payloads. In that case control size, schema versions, retention, personal data, access permissions, and encryption.

## 17. SDK transaction: committing order and outbox together

Java SDK example, with actor and command ID already verified by the service:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import java.time.Instant;

// Assumes cluster, actorId, and commandId come from a trusted service.
Collection orders = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

Collection outbox = cluster.bucket("shop")
    .scope("operations")
    .collection("outbox_events");

String orderId = "order::1001";
String commandId = "cmd-7b32";
String actorId = "user:7841";
Instant commandAt = Instant.parse("2026-11-25T03:00:00Z");
String eventId = "evt::order-confirmed::" + commandId;

var result = cluster.transactions().run(ctx -> {
    var loaded = ctx.get(orders, orderId);
    JsonObject body = loaded.contentAs(JsonObject.class);

    if (!"tenant-acme".equals(
            body.getString("tenantId"))) {
        throw new SecurityException("Tenant mismatch");
    }
    if (!"NEW".equals(body.getString("status"))) {
        throw new IllegalStateException("Order not NEW");
    }

    body.put("status", "CONFIRMED");
    body.put("lastModifiedBy", actorId);
    body.put("lastModifiedAt", commandAt.toString());

    ctx.replace(loaded, body);

    JsonObject event = JsonObject.create()
        .put("eventId", eventId)
        .put("commandId", commandId)
        .put("aggregateId", orderId)
        .put("tenantId", "tenant-acme")
        .put("eventType", "order.confirmed")
        .put("eventVersion", 1)
        .put("actorId", actorId)
        .put("occurredAt", commandAt.toString())
        .put("state", "PENDING")
        .put("attempts", 0);

    ctx.insert(outbox, "outbox::" + eventId, event);
});
```

This is a **transaction pattern**, not a standalone runnable class: it needs a cluster, credentials, permissions, CAS/concurrency, domain authorization, and error handling. Direct SDK calls **do not run Spring Data auditing**; modified metadata is written explicitly into JSON, while original `createdAt/createdBy` remain intact.

### Idempotency and duplicate commands

If a client submits the same `commandId` twice, the later transaction may find the order already `CONFIRMED` or the outbox key already present. **Never generate a fresh random `eventId` per retry**. The service must define behavior: repeated commands with identical outcomes can return the prior result; different commands against invalid state must be rejected. A dedicated command-result document may be needed to distinguish cases cleanly.

### What must strictly be avoided inside a transaction

```java
cluster.transactions().run(ctx -> {
    // Never send emails/webhooks/broker messages here!
    // The transaction lambda can re-execute.
});
```

If a side effect runs on an attempt that rolls back, nothing automatically recalls it from external systems.

## 18. Outbox dispatcher: at-least-once delivery

A worker reads `PENDING` outbox records, publishes messages, and marks them sent:

```text
scan pending events
    -> claim event (lease token + CAS)
    -> send to broker with eventId as message key
    -> await broker ack
    -> mark SENT using lease/CAS
    -> retry on transient error/backoff
```

**Never mark SENT before broker ack.** Doing so loses messages permanently if a crash happens before sending.

Conversely, marking SENT **after** ack can redeliver events after a crash; that is why consumers must be idempotent.

### Claiming with CAS across multiple workers

Two dispatchers can read the same outbox item. Use CAS claim/lease or equivalent coordination so only one worker holds the lease at a time. When a lease expires, another worker can take over; this **does not completely eliminate duplicates** if the first worker still has an in-flight network call.

In Couchbase, index `state/nextAttemptAt` for SQL++ queries; remember secondary indexes can lag. Never assume an empty query proves zero `PENDING` items remain. Use appropriate scan consistency when needed or design polling/recovery not to depend on a single query snapshot.

### Retries and dead-letter queues

- Network timeouts/5xx: retry with backoff + jitter per policy.
- Invalid payload or unsupported schema: mark `FAILED`/DLQ for operational handling.
- Ambiguous broker ack: retry with the same `eventId` and rely on consumer dedup.
- Poison events: never retry endlessly and starve workers.
- Alert on **`PENDING` outbox age**, attempt counts, and error rates.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: claim lease
    IN_FLIGHT --> SENT: broker ack + mark
    IN_FLIGHT --> PENDING: timeout / lease expiry
    IN_FLIGHT --> FAILED: permanent schema error
    FAILED --> PENDING: controlled replay
    SENT --> [*]
```

## 19. Consumer idempotency: an event can arrive more than once

Suppose the dispatcher sends `evt::order-confirmed::cmd-7b32`; the broker receives and acks it, yet the dispatcher dies before marking the outbox `SENT`. After restart, the same event can be sent again.

Consumers **must not** assume each `eventId` arrives only once. They need a deduplication rule.

### Transactional inbox / processed-event record

If the consumer updates data in Couchbase, it can use a transaction to **mark the event processed and update business state together**:

```text
receive(eventId, payload)
    |
    +-- validate schema/tenant/signature/authorization
    +-- inside transaction:
    |      insert processed::eventId (insert-only)
    |      update projection / inventory / invoice
    +-- commit
    |
    +-- broker ack after commit
```

If `processed::eventId` already exists, handle the duplicate per policy (already processed successfully → ack without reapplying side effects). **Never catch every insert error blindly assuming it means duplicate**: RBAC errors, timeouts, or ambiguous transactions must be classified and reconciled.

### With external services outside Couchbase

If the consumer calls a payment provider or email service, Couchbase transactions **cannot roll back** an HTTP side effect. Consider:

- Provider idempotency keys using the stable `eventId`/`commandId`.
- Storing a state machine `NOT_STARTED → REQUESTED → CONFIRMED`.
- Reconciling provider responses on ambiguous timeouts.
- Designing compensating actions when business rules permit.

**Reasonable guarantee:** *at-least-once transport + idempotent business effects*, rather than casually claiming end-to-end exactly-once.

## 20. Crash matrix: what state remains?

| Failure point | Order | Outbox | Broker/consumer | Recovery path |
| --- | --- | --- | --- | --- |
| Before transaction starts | Unchanged | No event yet | Not received | Retry command with same ID. |
| Operation inside transaction fails before commit | Rolled back per protocol | Rolled back per protocol | Must not be sent | Fix root cause, controlled retry. |
| Process dies after writing order **inside transaction**, before commit | Not considered committed | Not considered committed | Not sent | Transaction recovery; inspect state. |
| Transaction reaches commit point, process dies before dispatcher | Committed | `PENDING` committed | Not sent yet | Dispatcher scans outbox on restart. |
| Dispatcher publish fails before broker ack | Committed | `PENDING/IN_FLIGHT` | May not be received | Retry/backoff. |
| Broker receives, ack is lost | Committed | Not marked `SENT` yet | May be received | Retry **same `eventId`**; consumer dedupes. |
| Broker acks, worker dies before marking `SENT` | Committed | Still pending/leased | Message reached broker | Retry, possible duplicate. |
| Marked `SENT` **before** broker send | Committed | Wrong `SENT` state | Message can be lost | **Broken design**; avoid completely. |
| Consumer finishes processing, ack back to broker fails | Committed | `SENT` or retrying | Event may be redelivered | Consumer dedupes by `eventId`. |
| Commit throws ambiguous exception | **Unknown from client view** | **Unknown** | Do not send blindly | Reconcile by `commandId`/`outboxId`. |

This matrix addresses **business impact and observability**, not claiming every non-transactional reader immediately sees all documents at the commit point. Couchbase also has an **unstaging** step; review transaction documentation on `unstagingComplete()`.

## 21. TransactionCommitAmbiguousException: do not treat as rollback

In distributed systems, networks can drop right at commit time. Couchbase SDK provides `TransactionCommitAmbiguousException` to signal the client lacks enough information to tell whether the transaction reached its commit point.

Handle it differently:

```java
try {
    var outcome = cluster.transactions().run(ctx -> {
        // update order + insert deterministic outbox event
    });

    // Transaction reached commit point.
    // If immediate non-transactional visibility is strictly needed,
    // check outcome.unstagingComplete().
} catch (com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException ambiguous) {
    // Do not assume rollback!
    // Reconcile orderId, commandId, and outboxId;
    // retry according to idempotency policy.
    throw ambiguous;
}
```

Verify exact exception class names against your Couchbase Java SDK version; the snippet illustrates **error classification**, not a full recovery policy.

If `commandId` is randomized on **each retry**, two outbox events can be born for one request. Therefore idempotency identifiers must be created/reused **outside** transaction attempts and remain stable across retries of the same command.

### After commit, must you wait for unstagingComplete?

Most applications do not need to block for every non-transactional reader at the commit point; transaction-aware readers follow the protocol. If your pipeline uses direct KV/SQL++ reads to fetch outbox records immediately after commit, account for the possibility of not seeing documents during unstaging and implement polling/retries. Never treat one empty read as “the message was lost.”

## 22. Where is Spring @TransactionalEventListener still useful?

It fits **best-effort internal reactions when a Spring-managed transaction commits**:

- Emitting metrics/observability signals.
- Triggering cache refreshes that the system can rebuild on its own.
- Sending a signal waking up the dispatcher—**while the outbox remains the source of truth**.
- Cleaning up recoverable in-app temporary state.

Example:

```java
@Component
public class OutboxWakeupListener {

    private final OutboxPoller poller;

    public OutboxWakeupListener(OutboxPoller poller) {
        this.poller = poller;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(OrderConfirmed event) {
        poller.wakeUpBestEffort();
    }
}
```

`OutboxPoller` is an **application-defined** interface/service; `wakeUpBestEffort()` merely nudges the worker and is not the sole dispatch trigger. If the listener does not run, scheduled polling must still continue.

When no Spring transaction exists (such as direct SDK transactions or non-proxied calls), the listener does not fire by default. Never enable `fallbackExecution=true` and call it an after-commit guarantee.

## 23. Reactive: context, subscription, and transaction-bound events

Reactive Spring Data Couchbase uses publishers:

```java
Mono<OrderDocument> saved =
    reactiveOrders.save(order);
```

Without a subscription above, there is no proof mutations/callbacks/transactions ran. Use `StepVerifier` in tests or return publishers to WebFlux/workers so the runtime consumes them.

### Reactive auditing differs from event publication

- `@EnableReactiveCouchbaseAuditing` and `ReactiveAuditorAware<T>` supply actor metadata.
- `ReactiveBeforeConvertCallback<T>`/`ReactiveAfterConvertCallback<T>` run in the reactive entity lifecycle.
- `ReactiveSecurityContextHolder` uses Reactor context to provide identity.
- **None** of those three guarantees broker publishing after commit.

### Transaction-bound listeners from Spring Framework 6.1+

With `ReactiveTransactionManager`, transaction context lives in **Reactor Context**, not imperative thread-locals. Spring Framework 6.1+ offers `TransactionalEventPublisher` to carry transaction context into event sources for transaction-bound listeners.

Do not write:

```java
return reactiveOrders.save(order)
    .doOnNext(saved -> {
        // Wrong choice when durable integration events are required:
        broker.send("order.confirmed", saved.getId());
    });
```

`doOnNext` can execute before an outer reactive transaction's commit boundary, can re-run on resubscription, and provides no broker ack or durable replay.

**Recommendation:** in reactive workflows where order + event must commit together, use a supported transaction operator/reactive SDK transaction and **write the outbox inside the same transaction**. Then an independent worker dispatches. Test subscription, rollback, ambiguous commits, and duplicates.

## 24. Java SDK reactive transactions: no automatic Spring event synchronization

A reactive SDK transaction also returns `Mono<TransactionResult>`. Do not assume a Spring `@TransactionalEventListener` knows about SDK transaction contexts. Conceptual design flow:

```text
Reactive SDK transaction publisher
  -> transaction context GET order
  -> validate tenant and business transition
  -> transaction context REPLACE order with modified audit fields
  -> transaction context INSERT deterministic outbox event
  -> commit as one transaction when publisher is subscribed
```

When implementing, use exact Couchbase Reactive Transactions signatures for your SDK version and chain `Mono`/`Flux` inside the lambda; never call `block()` from the event loop. This is a **design flow**, not standalone compilable Java.

### Reactor retry does not make transactions exactly-once

`retryWhen(...)` can resubscribe the entire command; if `commandId`/`eventId` are minted randomly inside a `Mono.defer(...)` on each run, retries can create **different business events**. Mint identifiers at the trusted command boundary and reuse them across retries. Never store actors in global mutable singletons.

## 25. Delete lifecycle: AfterDelete is also not a durable “deleted successfully” event

Spring Data Couchbase provides `BeforeDeleteEvent`/`AfterDeleteEvent`. A delete can:

- Execute inside a transaction that later rolls back.
- Be re-invoked due to retries.
- Execute directly via SDK/SQL++ without Spring listeners.
- Happen via server-side TTL without touching the JVM.

Therefore, if the business needs an `OrderCancelled` or `OrderDeleted` notification, the service must construct the domain event and persist an outbox record inside an appropriate transaction.

One option is **soft delete**:

```json
{
  "status": "DELETED",
  "deletedAt": "2026-11-25T03:30:00Z",
  "deletedBy": "user:7841"
}
```

Both `deletedAt/By` fields are **custom domain metadata**, not populated automatically by Spring Data Couchbase merely because `AfterDeleteEvent` exists. With hard deletes, maintain tombstones/event records if history must survive.

## 26. CAS, transactions, and event idempotency solve three different failures

| Mechanism | Prevents what failure? | Does not solve |
| --- | --- | --- |
| **CAS / `@Version`** | Lost updates on a single document when using conditional mutations. | Durable messaging; multi-document transactions. |
| **Couchbase transaction** | Atomic commit/rollback of a group of transactional mutations per protocol. | Exactly-once broker delivery; external side effects. |
| **Outbox** | Losing publish intent after aggregate transaction commits. | Duplicate consumer deliveries; actor authorization. |
| **Consumer dedup/inbox** | Applying business effects multiple times for the same event ID. | Events that were never created/committed. |
| **Auditing `@CreatedBy/@LastModifiedBy`** | Recording actor and time in the entity pipeline. | Domain event history or transaction commit proof. |
| **Idempotent command ID** | Controlling duplicate request/transaction retries. | Document concurrency without CAS/transactions. |

Suppose A and B both read CAS=X and try to confirm the order:

- CAS rejects the stale writer.
- Transactions prevent half-committing `order + outbox`.
- A stable `commandId` prevents retries from generating different events.
- Consumer dedup ensures two broker deliveries do not trigger two email/payment actions.

Each layer requires independent testing.

## 27. Using SQL++ to query the outbox: consistency and indexes

A dispatcher can use SQL++:

```sql
SELECT META(e).id AS documentId,
       e.eventId,
       e.aggregateId,
       e.tenantId,
       e.state,
       e.nextAttemptAt
FROM `shop`.`operations`.`outbox_events` AS e
WHERE e.state = "PENDING"
  AND e.nextAttemptAt <= $cutoff
LIMIT 100;
```

This is a **read** query, not something that produces broker events. It requires an index covering `state/nextAttemptAt` on the right keyspace. In Couchbase, Query Service secondary-index consistency differs from KV; pollers must tolerate index lag.

### Claiming with CAS before sending

```java
var get = outboxCollection.get(outboxKey);
var state = get.contentAsObject();

if (!"PENDING".equals(state.getString("state"))) {
    return; // another worker already claimed/processed
}

state.put("state", "IN_FLIGHT");
state.put("leaseOwner", workerId);
state.put("leaseExpiresAt", leaseUntilIso);

outboxCollection.replace(
    outboxKey, state,
    com.couchbase.client.java.kv.ReplaceOptions
        .replaceOptions().cas(get.cas())
);
```

This is an **illustrative method body**, needing `outboxCollection`/key/`workerId`/`leaseUntilIso` and lease validation policy. In practice you may use `mutateIn`, inspect state/lease after CAS conflicts, bound retries, and encode job ownership. Never publish the message unless claiming succeeded.

**Race note:** a lease timeout does not stop an old worker still waiting on a broker ack; duplicates can still happen. Idempotent delivery design is mandatory.

### Once the outbox record is SENT

Apply TTL/retention only to `SENT` records per policy. **Never auto-expire unsent `PENDING` events** just because they aged; that permanently deletes publish intent. For permanently failed events, route to a DLQ or archive separately per retention/compliance rules.

## 28. Security: actor, tenant, and event payload

Auditing actors `createdBy`/`lastModifiedBy` do not replace:

- Authentication of the command caller.
- Authorization to modify orders of that tenant.
- Document scope/bucket/collection checks.
- Publisher authorization to send to topics/queues.
- Consumer authorization to apply side effects.

A message containing:

```json
{
  "eventId": "evt::order-confirmed::cmd-7b32",
  "tenantId": "tenant-acme",
  "actorId": "user:7841",
  "aggregateId": "order::1001"
}
```

is just data. Consumers must authenticate message origin and verify schema/tenant contracts; **never trust `actorId` from an unauthenticated message as an authorization bearer token**.

### Do not dump the entire entity into the event payload

A message carrying full addresses, tokens, payment cards, and personal data creates security and retention risks. Emit only the fields consumers need. Use schema versions and authorized lookups when extra data is required.

### Multiple tenants sharing a collection name

`shop.tenant_acme.orders` and `shop.tenant_globex.orders` can both hold key `order::1001`. Event IDs/aggregate references must distinguish tenant/keyspace by contract. Never use raw `orderId` alone as a system-wide idempotency key if IDs can collide across tenants.

## 29. Observability: monitoring commits, outbox, and broker

Valuable metrics:

| Metric | Meaning |
| --- | --- |
| `order_command_total{result}` | Count of succeeded/conflicted/invalid domain commands. |
| `couchbase_transaction_ambiguous_total` | Ambiguous commits requiring reconciliation. |
| `outbox_pending_total` | Count of undispatched events. |
| `outbox_oldest_pending_age_seconds` | Age of the oldest pending event intent. |
| `outbox_publish_attempts_total{result}` | Attempts, broker acks, timeouts. |
| `outbox_duplicate_dispatch_total` | Signal of retries/lease takeovers. |
| `consumer_duplicate_event_total` | Count of duplicate events received. |
| `consumer_processing_lag_seconds` | Processing lag from event timestamp. |
| `cas_conflict_total{operation}` | Business command contention. |
| `audit_event_schema_errors_total` | Format/validation errors preventing dispatch. |

Tag metrics by tenant/operation only at bounded cardinality. Put `eventId`/`orderId` in structured logs/traces with retention policies, **never** as per-event metric labels.

### Cross-system correlation

Command paths should propagate:

```text
requestId
commandId
eventId
tenantId
actorId
aggregateId
traceId
transaction attempt/result
broker message key
consumer processing state
```

Never log JWTs, passwords, secrets, or full payloads containing PII.

## 30. Integration test: callback vs. commit

The purpose of this test is **proving a post-save callback is insufficient to guarantee transaction success**.

Setup:

- Spring Data Couchbase and a real Couchbase test server/collection.
- Properly configured Spring transaction manager.
- An `AbstractCouchbaseEventListener<OrderDocument>` recording events to an in-memory test recorder.
- A transactional command that writes the order and then intentionally fails the transaction.
- SDK KV client to read final state.

Assertions:

1. Some lifecycle callbacks may fire mid-processing even when the transaction rolls back (depending on path/version); **never** use callback counts as commit proof.
2. Server document does not reflect the rolled-back mutation.
3. No **durable outbox event** exists for the failed command.
4. No broker message was emitted from the outbox.
5. A notification placed in `AfterSave` exposes the bug when tests inject a fake broker and observe a call before rollback.

**Do not hardcode exact `onAfterSave` invocation counts across versions**: that is not a domain contract. Tests should assert final business state and outbox state per transaction semantics.

## 31. Integration test: @TransactionalEventListener with and without a transaction

Test two scenarios:

| Scenario | Default `AFTER_COMMIT, fallbackExecution=false` |
| --- | --- |
| Published inside a Spring-managed transaction that commits | Listener fires after commit. |
| Published inside a Spring-managed transaction that rolls back | `AFTER_COMMIT` does not run. |
| Published without a Spring transaction | Listener **does not run**. |
| Published inside a raw SDK transaction without Spring synchronization | Does not attach to SDK commit point automatically. |
| `fallbackExecution=true` without a transaction | Runs via fallback, **not after a commit**. |

Ensure tests actually invoke through the Spring AOP proxy rather than calling a `@Transactional` method via `this.method()` and mistaking it for an active transaction.

With multiple transaction managers, confirm the active manager is Couchbase rather than an RDBMS manager. An RDBMS `AFTER_COMMIT` listener **does not prove** a Couchbase mutation committed.

## 32. Integration test: order + outbox atomicity

With SDK transactions or supported Spring Data Couchbase transaction APIs:

1. Seed a `NEW` order.
2. Run transaction confirming the order + inserting an outbox record with a deterministic `eventId`.
3. Assert commit succeeded: `CONFIRMED` order and `PENDING` outbox both exist.
4. Run another transaction intentionally failing after the order write but before outbox insert.
5. Assert order does not reflect the failed mutation and outbox contains no event for the failed command.
6. Read via SDK KV in the **exact scope/collection**, not only through the same repository.
7. For `unstagingComplete=false` or ambiguous errors, follow recovery/timeout strategies instead of asserting instant visibility like single-document KV writes.

### SDK oracle test skeleton

```java
String outboxKey =
    "outbox::evt::order-confirmed::cmd-test-123";

var storedOrder = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(orderId)
    .contentAsObject();

var storedEvent = sdkCluster.bucket("shop")
    .scope("operations")
    .collection("outbox_events")
    .get(outboxKey)
    .contentAsObject();

assertEquals(
    "CONFIRMED",
    storedOrder.getString("status")
);
assertEquals(
    "PENDING",
    storedEvent.getString("state")
);
```

This is a **test fragment** needing fixtures, a Couchbase test instance, JUnit static imports, transaction config, and cleanup. After commit, account for unstaging timing when the oracle uses non-transactional SDK reads.

## 33. Failure injection test: crash after commit before publish

A high-value test:

1. Confirm+outbox transaction commits.
2. Simulate process restart by **not running the dispatcher**.
3. Verify the outbox record remains `PENDING` in Couchbase.
4. Start the dispatcher with a fake broker.
5. Verify the event is published with the original `eventId` and outbox transitions to `SENT` after ack.
6. Repeat with broker ack succeeding and worker crashing before marking `SENT`.
7. Restart the worker; it may send again, yet the idempotent consumer applies the business effect only once.

You do not need to kill real OS processes in every CI test; inject fault hooks before/after broker ack. For extended system/integration tests, use Testcontainers + a real message broker to verify full recovery.

### Negative test: marking SENT before sending

Make the fake broker fail every send. If the implementation marks `SENT` before sending, the test exposes the lost event. The test must fail and prevent regressions.

## 34. Testing CAS, duplicate commands, and ambiguous commits

| Test | What to prove |
| --- | --- |
| Two writers on same CAS | Stale writer cannot overwrite committed state. |
| Retry same `commandId` | Never generates a new `eventId` for the same business action. |
| Repeated request after commit | Returns idempotent outcome or explicit domain error without emitting a second unauthorized event. |
| Lost broker ack | Retries same `eventId`; consumer dedupes. |
| Consumer crashes after business commit, before ack | Event redelivered; side effect not reapplied. |
| Transaction rollback | No partial order/outbox commit. |
| Ambiguous transaction | Reconciled by document/event/command IDs rather than treated as failed. |
| Lease CAS conflict | Only the lease-holding worker dispatches during the lease. |
| Lease expires mid-send | Duplicate delivery tolerated and handled cleanly by consumer. |
| Duplicate processed record | Non-duplicate errors are not swallowed. |

**Never mock the repository to always succeed and call it an integration test.** CAS and transaction recovery scenarios must run against a Couchbase test environment or dedicated component/system tests.

## 35. Common failure diagnostic table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Email sent despite order rollback | Sent inside `AfterSave` or transaction lambda. | Use outbox + post-commit dispatch. |
| Order `CONFIRMED` yet broker lacks event | Crash between DB save and publish. | Atomic order+outbox with retrying dispatcher. |
| Broker receives duplicate messages | Lost ack or dispatcher crashed before marking `SENT`. | Stable `eventId`, idempotent consumer. |
| `@TransactionalEventListener` does not run | Missing Spring transaction, self-invocation, or wrong manager. | Inspect active transaction, proxy, and config. |
| `AFTER_COMMIT` ran yet message still lost | In-JVM best-effort listener is not durable. | Use outbox rather than relying solely on listeners. |
| SDK transaction commits yet Spring listener skips | SDK transaction does not create Spring event sync. | Write outbox inside the SDK transaction. |
| Ambiguous commit treated as rollback | Misunderstood exception protocol. | Reconcile by `commandId`/`eventId`. |
| Callback runs twice | Transaction retry, resubscription, or app config. | Keep callbacks side-effect-free/idempotent. |
| Migration events trigger business consumer actions | Mapping events mistaken for domain events. | Emit domain events strictly from valid business transitions. |
| `PENDING` outbox backlog grows | Dispatcher failing, index lag, missing backoff/alerts. | Add metrics, indexes, retry/DLQ. |
| One event sent by 2 workers | Race/lease expiration without CAS claim. | CAS claiming + consumer idempotency. |
| Consumer double-charges payment | Missing provider idempotency key/effect state. | Provider idempotency and reconciliation. |
| Event contains spoofed actor | Trusted unverified user input/headers. | Use authenticated principal/service identity + authorization. |
| Order and outbox land in wrong tenant | Wrong keyspace resolution or missing tenant predicate. | Allowlisted registry, RBAC, negative tests. |
| Raw SDK read misses committed doc | Transaction committed but unstaging not yet complete. | Check protocol/result; retry read if needed. |
| SQL++ poll misses new event | Secondary index consistency lag. | Design recovery polling and suitable indexes/consistency. |
| Outbox event vanishes before dispatch | TTL applied to `PENDING` or buggy cleanup. | Apply retention only after `SENT`/DLQ. |

## 36. Code review and production readiness checklist

- [ ] Clearly separated domain events, persistence events, application events, and integration messages.
- [ ] No broker/webhook/email sends inside `BeforeConvert/AfterSave/AfterDelete` when durability is required.
- [ ] Callbacks running are never treated as proof a transaction committed.
- [ ] `@TransactionalEventListener(AFTER_COMMIT)` is not treated as a durable message bus.
- [ ] Tested with and without Spring-managed transactions; avoided self-invocation.
- [ ] Verified the right Couchbase transaction manager when multiple databases exist.
- [ ] For Spring Data Couchbase transactions, entities have `@Version Long` per documentation.
- [ ] SDK transactions and Spring transactions clearly distinguished.
- [ ] Transaction bodies are idempotent with zero external side effects.
- [ ] Order and outbox belong to the same supported transaction.
- [ ] Outbox `eventId`/`commandId` stay stable across retries.
- [ ] Actor/time originate from trusted sources; tenant/document authorization precedes commands.
- [ ] Domain `occurredAt` is not confused with exact server commit timestamp.
- [ ] Dispatcher marks `SENT` only after broker ack.
- [ ] Dispatcher implements CAS claim/lease, backoff, DLQ, retries, and restart recovery.
- [ ] Consumer is idempotent by `eventId` via processed-event state or provider idempotency keys.
- [ ] `TransactionCommitAmbiguousException` handled as unknown outcome rather than rollback.
- [ ] Understood commit point vs. `unstagingComplete` for non-transactional readers.
- [ ] SQL++ pollers have indexes, consistency settings, and recovery from index lag.
- [ ] TTL never deletes unprocessed `PENDING` outbox records.
- [ ] Unnecessary raw tokens/PII omitted from events/outbox.
- [ ] Event schema version kept separate from entity CAS/schema version.
- [ ] Tests cover callback vs. rollback, transaction success, and outbox atomicity.
- [ ] Fault injection tests cover crash post-commit/pre-publish and post-ack/pre-`SENT`.
- [ ] Negative tests cover duplicate commands, stale CAS, missing actors, and wrong tenants.
- [ ] Metrics track `PENDING` age, publish lag, failures, and consumer duplicates.
- [ ] SDK KV oracle verifies the exact `bucket.scope.collection`.
- [ ] Never labeled as “exactly once” if only at-least-once + dedup is implemented.
- [ ] APIs and transaction protocols verified against resolved Spring Data Couchbase/SDK versions.

## 37. Applied questions

**Question 1.** `AfterSaveEvent` fired—can you conclude the outer Couchbase transaction committed?

**Answer:** No. It belongs to the entity lifecycle; a broader transaction may still continue or roll back. Never use this callback as a durable after-commit signal.

**Question 2.** Why shouldn't `OrderConfirmed` be emitted on every `repository.save(order)`?

**Answer:** Saves can happen for migrations, address updates, normalization, or other technical operations; business events must correspond to valid domain transitions.

**Question 3.** When does `@TransactionalEventListener(AFTER_COMMIT)` not run?

**Answer:** By default when no Spring transaction is active (if `fallbackExecution=false`), or when the transaction rolls back without entering `AFTER_COMMIT`. Raw SDK transactions do not automatically register Spring synchronizations.

**Question 4.** Does setting `fallbackExecution=true` guarantee after-commit execution without a transaction?

**Answer:** No. Without a transaction, there is no commit boundary to guarantee.

**Question 5.** Why can sending to Kafka right after `orders.save(order)` still lose events?

**Answer:** The process can crash after DB commit and before broker publish; without a durable outbox, there is no persisted record to replay.

**Question 6.** Does an outbox guarantee exactly-once broker delivery?

**Answer:** Not by itself. A worker can publish and crash before marking `SENT`, causing redelivery. Stable `eventId`s and consumer deduplication are needed.

**Question 7.** Why must event IDs remain stable across transaction retries?

**Answer:** If every attempt generates a new ID, a single business command can create multiple distinct events when an earlier outcome was ambiguous.

**Question 8.** Should you send emails inside an SDK transaction lambda?

**Answer:** No. The lambda can re-execute, and rollbacks cannot unsend emails. Write an outbox record inside the transaction and dispatch after commit.

**Question 9.** Does `TransactionCommitAmbiguousException` mean the transaction definitely rolled back?

**Answer:** No. The client cannot tell for sure whether the commit point was reached; reconcile via `commandId`, order, and outbox.

**Question 10.** What does `unstagingComplete=false` indicate?

**Answer:** The transaction reached its commit point, but document unstaging may not have finished yet; some non-transactional readers might not immediately see all documents.

**Question 11.** Can `createdBy` serve as authorization for a consumer to process an event?

**Answer:** No. The actor is metadata; consumers must authenticate the origin and check authorization/tenant per contract.

**Question 12.** Why shouldn't tests assert only that a listener was invoked?

**Answer:** A listener invocation proves neither DB commit nor broker delivery. Raw SDK reads, outbox state, and fault injection are required.

## 38. Summary

In Spring Data Couchbase, **business events** describe domain transitions; **persistence events/entity callbacks** describe steps in the mapping pipeline; **Spring application events** carry signals inside the JVM; and **integration events** are messages to external systems. Never treat `AfterSaveEvent` as proof an outer transaction committed or a broker received a message.

`@TransactionalEventListener(AFTER_COMMIT)` binds only to matching Spring-managed transactions and **does not eliminate** the crash window between commit and publish. For workflows that cannot lose events, build a **transactional outbox**: commit the order and outbox together, dispatch at least once, consume idempotently by `eventId`, and reconcile timeouts/ambiguous commits. Use CAS to prevent lost updates, transactions to protect multi-document mutations, and fault-injection tests to prove recovery.

For reactive flows and direct SDK paths, verify **actual transaction contexts** rather than inferring them from `Mono` or `@Transactional`; auditing metadata never replaces authorization or event durability. A design is trustworthy when it **recovers cleanly after crashes**, **avoids duplicate business side effects**, and **is verified on the server in the exact `bucket.scope.collection`**.

## References

1. [Spring Data Couchbase — Mapping Event Javadoc](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/core/mapping/event/package-summary.html): `BeforeConvertEvent`, `BeforeSaveEvent`, `AfterSaveEvent`, `AfterDeleteEvent`, and callbacks.
2. [Spring Data Couchbase — AbstractCouchbaseEventListener](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/core/mapping/event/AbstractCouchbaseEventListener.html): `onAfterSave(E,CouchbaseDocument)` signature and lifecycle hooks.
3. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): callbacks, ordering, and differences from application events.
4. [Spring Data Commons — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html): `@DomainEvents` and `@AfterDomainEventPublication`.
5. [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, phases, fallback, and reactive transactions.
6. [Spring Framework — TransactionalEventListener Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html): notes on post-completion resources and reactive context differences.
7. [Spring Data Couchbase — Couchbase Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): `CouchbaseTransactionManager`, `@Version Long`, `@Transactional`, and transaction operators.
8. [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): commit point, retries, unstaging, and rollback.
9. [Couchbase Java SDK — Transactions Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): `TransactionCommitAmbiguousException`, `unstagingComplete()`, and recovery.
10. [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction lambdas and KV operations.
11. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, mutation results, and direct SDK usage.
12. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): actor/time metadata and auditing boundaries.
13. [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): per-subscriber context in reactive pipelines.
