# Separating Business Events from Data Mapping Events

In a **Spring Data Cassandra** application, two operations can occur milliseconds apart yet carry completely different meanings:

- **Data mapping event (*mapping/persistence lifecycle event*):** The framework prepares an entity for CQL conversion, saves the entity, or converts a Cassandra row into a Java object.
- **Business event (*domain/business event*):** An event meaningful to the business, such as "Order Paid," "Enrollment Approved," or "Balance Reconciled."

For instance, `AfterSave` simply reports that saving an entity passed a specific milestone in the **persistence lifecycle**. It does **not** mean "the order was just paid," nor does it mean an event was durably persisted for Kafka, an email service, or an accounting system to process.

Conflating these two event types causes many hard-to-reproduce bugs: duplicate emails on retries, emitting `OrderPaid` when only a description field was edited, callbacks executing blocking HTTP calls on data-access paths, or returning errors to users even though the Cassandra row actually persisted.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module. We connect entity mapping, repositories, `CassandraTemplate`, CQL, auditing, and distributed data modeling to draw a clean boundary between **persisting data** and **what actually happened in the business domain**.

> **Core message:** **Mapping events are technical framework signals; domain events are application-verified business facts.** Never treat a callback like `AfterSave` as the default place to publish integration events, write financial ledgers, or call external services.

## 1. Opening Scenario: Sending Duplicate Emails Because of AfterSave

Suppose `orders_by_id` stores order status. One developer decides to send an email whenever an entity finishes saving:

```java
// Pseudocode illustrating a design to avoid:
onAfterSave(OrderEntity order) {
    if ("PAID".equals(order.getStatus())) {
        emailClient.sendPaymentReceipt(order.getId());
    }
}
```

The problem is that `AfterSave` can fire in many scenarios:

1. The order transitions from `PENDING` to `PAID`.
2. An already-`PAID` order has its `delivery_note` updated.
3. A backfill job loads and re-saves the entity.
4. A retry runs after an earlier write applied while the response was lost.
5. A read model is rewritten from an old event.
6. Tests or maintenance jobs invoke the same repository.

All six trigger a save operation, yet only the case that **actually transitioned state to PAID under business rules** should produce an "order paid" business event.

Even if the callback checks `status == "PAID"`, it knows nothing about the **prior state**, holds no proof the payment gateway confirmed anything, and has no deduplication mechanism against sending duplicate emails.

### Seeing the True Sequence of Actions

```mermaid
flowchart LR
    A["HTTP / payment workflow"]
    B["Validate state and domain rules"]
    C["Cassandra mutation"]
    D["Mapping lifecycle"]
    E["Domain fact: OrderPaid"]
    F["Integration event / notification"]
    A --> B --> C
    C -.-> D
    B --> E
    E --> F
```

This diagram is **conceptual** and does not prescribe exact callback order across every step. Domain events must stem from **authoritative business decisions**; mapping callbacks know only that mapping or saving took place.

## 2. Two Event Groups with Different Contracts

| Criterion | Mapping / Lifecycle Event | Domain / Business Event |
| --- | --- | --- |
| Origin | Spring Data persistence infrastructure | Domain model / application service / business rules |
| Examples | Before convert, before save, after save, after convert | `OrderPaid`, `SubscriptionCancelled`, `InventoryReserved` |
| Meaning | Entity is about to be or was just processed in mapping lifecycle | A well-defined business event occurred |
| Timing | Depends on API and phase of persistence operation | When a domain state transition is established |
| Repeatable? | Yes, on every save, read, or retry | Single business occurrence requiring clear identity/idempotency |
| Durability | Not a durable event log by default | Depends on app persistence; may require a durable journal/outbox |
| External broadcast? | Not its default purpose | May require an integration event backed by an authoritative source |
| Consistency | Scoped to Cassandra request and framework mapping | Governed by business invariants, operation ID, reconciliation |
| History replay support | No; callbacks are not an automatic audit trail | Yes, when persisted in an event log |
| Tenant/user correlation | Usually pulled from operation context | Must be authoritative, authorized domain data |

**Naming a class `SomethingEvent` does not make it a domain event.** Semantics are defined by name, payload, emission conditions, and authoritative data sources.

## 3. An Entity Can Be Saved Many Times While Business Happens Once

Let's design a table looking up orders by key:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    updated_at timestamp,
    last_operation_id uuid,
    PRIMARY KEY ((tenant_id, order_id))
);
```

In this table:

- `(tenant_id, order_id)` is the **composite partition key**.
- `status` is a regular column storing one current status.
- `created_at` and `updated_at` are application/auditing metadata, not keys.
- `last_operation_id` aids business correlation, yet **does not enforce cluster-wide operation-ID uniqueness**.
- Cassandra replicates partitions per RF; it does not turn every `UPDATE` into a domain event.

Example for one order:

```text
T1: status = PENDING
T2: payment gateway confirms, transition to PAID
T3: service saves PAID
T4: support edits shipping address
T5: backfill job rewrites metadata
```

An `OrderPaid` event is valid at T2/T3 under durable guarantees, **never at T4/T5** simply because `AfterSave` still sees `PAID`.

### State vs. Event

| State | Event |
| --- | --- |
| "Order is currently PAID" | "Order transitioned from PENDING to PAID by operation X" |
| Current value | Fact that already happened |
| Can be overwritten | Needs identity, timestamp, cause, and deduplication rules |
| Typically queried by key | May require a journal, ordering, or subscriptions |
| Fits projections / read models | Fits workflows, business audits, and integrations |

**A Cassandra entity is a persistence representation**, not automatically an entire domain aggregate or event history.

## 4. The Spring Data Cassandra Mapping Lifecycle

Spring Data Cassandra provides **mapping events** and **entity callbacks**, depending on version and data-access path. Common phases:

1. **BeforeConvert:** Before converting the Java entity into a representation for CQL writes.
2. **BeforeSave:** Before dispatching/persisting the mutation to Cassandra at the corresponding persistence checkpoint.
3. **AfterSave:** After the Spring Data save completes on the matching call path.
4. **AfterLoad / AfterConvert:** Phases tied to loading rows and converting them to Java entities.

Class names, method signatures, imperative/reactive support, and relative order among listeners, callbacks, and auditing components vary by release. Verify your **Spring Data Cassandra version** before copying callback code directly.

```mermaid
flowchart TB
    A["repository.save / CassandraTemplate insert/update"]
    B["Mapping event/callback before convert"]
    C["Map entity -> values/CQL statement"]
    D["Mapping event/callback before save"]
    E["Java Driver sends mutation"]
    F["Response per CL/timeout"]
    G["Mapping event/callback after save"]
    H["Service returns result"]
    A --> B --> C --> D --> E --> F --> G --> H
```

This diagram illustrates a *typical synchronous write path*, not an immutable specification across every API, Spring Data release, or raw CQL path. **Mapping callbacks do not necessarily run if a service calls `CqlSession.execute(...)` directly** instead of going through the mapping infrastructure.

### Before/After Events Do Not Mean Business Commit

- `BeforeSave` can run even if the mutation is later rejected by timeout, schema error, or unavailable replicas.
- `AfterSave` means only that the persistence step managed by Spring Data reached that milestone.
- A write succeeding at `LOCAL_ONE` does not mean every replica across every datacenter has converged.
- Writing `orders_by_id` does not automatically update `orders_by_customer_day`.
- A callback invocation never proves an external consumer received an event.

## 5. Mapping Events and EntityCallbacks Are Not Identical Either

Within Spring Data, distinguish further:

**Mapping ApplicationEvents:** Events published via Spring's application-event mechanism for listeners observing persistence lifecycles. Depending on version, they flow through `ApplicationEventPublisher` and listeners like `AbstractCassandraEventListener`.

**EntityCallbacks:** Specialized interfaces executing logic at a lifecycle phase and, for callbacks returning entities, passing modified instances onward to mapping. This provides a stronger contract for certain data transformations.

| Question | Mapping Event Listener | EntityCallback |
| --- | --- | --- |
| Primary use | Observing / reacting to lifecycle | Controlled interception of entity lifecycle |
| Mutating entity before write | Do not assume listener mutations always reach mapping | Specific before-callbacks contractually return the modified entity |
| Execution order | Depends on event multicaster / ordering | Ordered via callback infrastructure |
| Async execution | Spring event publishers can be async | Follows specific imperative/reactive callback contracts |
| External non-DB side effects | Risky because not durable | Still risky; callbacks never replace business workflows |

**Use callbacks for data-representation concerns**, such as normalizing values prior to saving or framework-supported auditing metadata. **Never place business transitions and integration-event publishing in a listener merely because it is named `AfterSave`.**

### Reasonable Use Cases for Callbacks

Suppose a system requires warehouse codes to be uppercase. Normalization can live in:

- Domain constructors/value objects if the rule is a **business invariant**.
- A before-convert callback if it is strictly a **persistence representation** convention.
- A dedicated converter when translating Java ↔ CQL types.

Choose based on whether "uppercase" is a domain rule or a storage format. Either way, callbacks must be **deterministic, free of network calls, and free of hard-to-recover repeated side effects**.

## 6. Auditing: Technical Metadata, Not Business Events

Spring Data Cassandra supports auditing via Spring Data annotations such as:

- `@CreatedDate`: records creation timestamp per auditing infrastructure.
- `@LastModifiedDate`: records edit timestamp along mapping/auditing paths.
- `@CreatedBy`: records creating actor when an auditor source exists.
- `@LastModifiedBy`: records modifying actor when configured.

Example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderEntity {

    @PrimaryKey
    private OrderKey key;

    @Column("customer_id")
    private UUID customerId;

    private String status;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedDate
    @Column("updated_at")
    private Instant updatedAt;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @LastModifiedBy
    @Column("updated_by")
    private String updatedBy;

    // Constructors/getters/setters and remaining fields.
}
```

**Schema note:** this mapping uses `created_by`/`updated_by`; when using this entity, the Cassandra table must contain matching columns. The schema in section 3 omitted those two columns; add a migration when practicing or use a slimmed-down entity without `*-by` fields.

### Enabling Auditing per Spring Data Cassandra Version

A configuration commonly used in apps supporting Cassandra auditing:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing
public class CassandraAuditingConfig {
}
```

For actor metadata, supply an `AuditorAware<T>` or matching auditor mechanism so the framework resolves actors. Verify exact annotation names and config properties for your release; this snippet does not replace dependency and keyspace setup.

### What Auditing Does Not Do

- Does not auto-record **every historical version** of an entity.
- Does not emit an `OrderUpdated` domain event whenever a field changes.
- Does not provide tamper-proof signatures or regulatory compliance trails.
- Does not guarantee metadata updates via raw `CqlSession` or integration paths bypassing mapping.
- Does not capture real callers if requests lack security contexts/auditors.
- Does not create a cluster-wide clock; timestamps across clients still require careful interpretation.

**`updated_at` is timestamp metadata**, whereas `OrderPaid` is an event with business identity and cause. The two concepts are not interchangeable.

## 7. CreatedBy / LastModifiedBy Auditing and Async Contexts

Suppose the actor is an authenticated user. An `AuditorAware<String>` can read the application-supplied context:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;

public final class RequestAuditorAware
        implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        // Guiding example: retrieve actor from an authenticated security context
        // propagated across application boundaries.
        return Optional.empty();
    }
}
```

This snippet returns empty to avoid assumptions about your security framework or thread/context propagation. In real apps, implement against an **authenticated** context with clear policies for batch jobs/system actors and proper context propagation.

### Thread and Reactive Context Notes

- `ThreadLocal` does not propagate safely across `CompletableFuture` threads or driver callbacks.
- In reactive pipelines, access Reactor Context and security contexts via compatible reactive APIs rather than imperative thread-local `SecurityContextHolder`.
- Never take user IDs from untrusted request bodies when auditing permissions/actors.
- Backfill jobs can use an explicitly named system auditor rather than faking real users.
- When no auditor is present, decide whether null metadata is permitted or the operation must be rejected.

Auditing depends on the trustworthiness of the identity source, not merely an annotation.

## 8. CreatedDate, LastModifiedDate, and CQL WRITETIME Are Different

Systems often deal with three time concepts:

| Time | Source | Meaning |
| --- | --- | --- |
| `created_at` | Application / auditing | Entity creation date per application contract |
| `updated_at` | Application / auditing | Last tracked update along mapping paths |
| `WRITETIME(column)` | Cassandra cell write metadata | CQL write timestamp stored on the cell; not business transition time |

CQL example:

```sql
SELECT status, updated_at,
       WRITETIME(status) AS status_write_time
FROM commerce_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

`WRITETIME` proves neither that a payment gateway transferred funds nor which actor issued the command. CQL timestamps are affected by client-supplied timestamps and clock skew; a write with a larger timestamp was not necessarily the HTTP request that finished last.

### Auditing Does Not Replace Business History

If you must prove who approved a refund, when, under what preconditions, and with which operation ID, **a single `last_modified_by` column is insufficient**. The system needs a **business audit event** carrying identity, action type, references, version, actor, timestamp, reason, and matching integrity/retention policies.

## 9. Repository.save and CassandraTemplate.save Do Not Equal Domain Transitions

A repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderEntity, OrderKey> {
}
```

A service might call:

```java
OrderEntity order = repository.findById(key).orElseThrow();
order.setStatus("PAID");
repository.save(order);
```

This two-step read-then-write lacks atomic compare-and-set. Another writer could change status after our read. **`AfterSave` does not know whether the "PENDING to PAID" transition truly applied under domain rules.**

Similarly, `CassandraTemplate.insert(...)`, `update(...)`, and `select(...)` trigger corresponding mapping lifecycle phases per API/version. Yet **raw CQL via `CqlSession` bypasses framework callbacks/auditing** because it skips entity conversion.

### Conditions Are the Foundation for Emitting Domain Events

If business rules require `PENDING → PAID` strictly once:

1. Obtain a trustworthy operation/payment reference.
2. Validate tenant/order permissions and valid starting state.
3. Use a conditional mutation where needed to prevent races.
4. Inspect the result to confirm whether the condition actually applied.
5. Record the business event using an appropriately durable mechanism.
6. Handle retries/unknown outcomes and emit integration events through a controlled pipeline.

A post-write callback never replaces steps 1–4.

## 10. Conditional State Transitions via LWT

Cassandra provides **lightweight transactions (LWT)** for supported `IF` statements.

```sql
UPDATE commerce_ks.orders_by_id
SET status = 'PAID',
    last_operation_id = 99999999-9999-9999-9999-999999999999
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222
IF status = 'PENDING';
```

LWT returns `[applied]`. If the condition no longer holds, never emit `OrderPaid` for the current request just because an update was attempted.

Java Driver 4 example:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderStateWriter {
    private final CqlSession session;
    private final PreparedStatement markPaid;

    public OrderStateWriter(CqlSession session) {
        this.session = session;
        this.markPaid = session.prepare("""
            UPDATE commerce_ks.orders_by_id
            SET status = 'PAID',
                last_operation_id = ?
            WHERE tenant_id = ? AND order_id = ?
            IF status = 'PENDING'
            """);
    }

    public boolean markPaid(
            UUID tenantId, UUID orderId, UUID operationId) {

        BoundStatement statement = markPaid
            .bind(operationId, tenantId, orderId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            )
            .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL
            );

        Row row = session.execute(statement).one();
        return row != null && row.getBoolean("[applied]");
    }
}
```

**Important:** `LOCAL_SERIAL` here simply illustrates setting serial CL. Multi-datacenter architectures with concurrent writers must choose and verify a serial-consistency policy aligned with topology. Schema must be sound, RF appropriate, and `operationId` generated/controlled by the business layer.

### LWT Does Not Auto-Publish Durable Events

Even when `[applied] = true`, if the service next publishes a Spring application event and the process crashes before reaching the broker, **the event can be lost**. Adding an `INSERT` into another event table still leaves **two operations** with a failure window to handle. Durable solutions must bridge this boundary—not merely move the publisher call from a callback into a service.

## 11. Defining Meaningful Domain Events

An event should represent a **fact that already happened**, phrased in the past tense with enough identity for safe reprocessing.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
    UUID eventId,
    UUID operationId,
    UUID tenantId,
    UUID orderId,
    BigDecimal paidAmount,
    Instant occurredAt,
    String paymentReference
) {
}
```

Field roles:

- `eventId`: event identity, supporting deduplication and tracing.
- `operationId`: stable identity of the business operation / HTTP request / payment operation.
- `tenantId` and `orderId`: aggregate/tenant scope.
- `paidAmount`: confirmed payment amount from a trusted source.
- `occurredAt`: business timestamp under an explicit clock policy.
- `paymentReference`: payment gateway reference; protect sensitive details.

**Never let a mapping callback generate a fresh `eventId` on every save.** A retry would yield a different event ID, preventing downstream consumers from deduplicating the same occurrence.

### Events Should Not Carry Raw Entity Objects

Avoid publishing an entire `OrderEntity` as a default integration event:

- Entities can contain internal fields disallowed outside the service.
- Java/Cassandra schema changes unexpectedly break event contracts.
- Mutable entities can be modified after publication.
- Consumers cannot tell which transition the event represents.
- It lacks explicit event IDs/versions and clear semantics.

Build dedicated domain payloads, versioned when backward compatibility is needed. Entity mappings and event schemas are two models that must evolve independently.

## 12. Domain Events vs. Integration Events

A **domain event** expresses what happened inside one service's domain model. An **integration event** is a message sent to external systems requiring a data contract and delivery/consumption reliability.

Example:

```text
Domain:
  OrderPaid(orderId, operationId, paidAmount, ...)

Integration:
  commerce.order.paid.v1
  {
    "event_id": "...",
    "tenant_id": "...",
    "order_id": "...",
    "payment_reference": "...",
    "schema_version": 1,
    "occurred_at": "..."
  }
```

This payload is illustrative, not a JSON artifact to copy verbatim into code. Apply environment-appropriate versioning, masking, authorization, tracing, and retention policies.

### Why Not Send Directly from AfterSave?

If a mapping callback calls a broker:

```text
Cassandra mutation -> AfterSave -> broker.publish(...)
```

at least two failure windows exist:

1. Cassandra wrote data yet the app crashed before the broker received the message → **lost event**.
2. Broker received the message yet the app lost the response and retried → **possible duplicate broadcast**.

`AfterSave` is not a distributed transaction across Cassandra and a broker. Separating domain events from mapping events is step one; **durable delivery, deduplication, and reconciliation** are step two.

## 13. Spring ApplicationEventPublisher Is Not a Durable Message Broker

Spring Framework provides `ApplicationEventPublisher` and `@EventListener`:

```java
import org.springframework.context.ApplicationEventPublisher;

public final class DomainEventDispatcher {
    private final ApplicationEventPublisher publisher;

    public DomainEventDispatcher(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void publish(OrderPaid event) {
        publisher.publishEvent(event);
    }
}
```

This is an **in-process application events** mechanism. It is useful for decoupling modules inside a single process, writing auxiliary listeners, or organizing code. However:

- Events are lost if the process crashes.
- There are no durable consumer offsets, acknowledgments, or replay by default.
- Dispatch may be synchronous or asynchronous depending on multicaster configuration.
- Exceptions from synchronous listeners can affect the caller even though the Cassandra mutation already applied.
- Asynchronous listeners can run after the HTTP request finishes or be dropped on shutdown.
- `publishEvent(...)` provides neither exactly-once delivery nor transactions with Cassandra.

### Can @TransactionalEventListener Replace an Outbox?

Do not assume so. `@TransactionalEventListener(phase = AFTER_COMMIT)` relies on an active **transaction synchronization** managed for a real transaction. Cassandra **does not provide multi-partition SQL transactions through repository CRUD** like an RDBMS. Never assume this annotation gives a reliable "after Cassandra commit" hook across arbitrary calls.

Verify your transaction manager, APIs, and actual semantics; for integration events requiring durable delivery, use a proper architecture instead of assuming a callback is a commit hook.

## 14. CQL BATCH Does Not Make Domain Events Automatically Atomic

A team might try saving status and event together:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_events_by_operation (
    tenant_id uuid,
    operation_id uuid,
    order_id uuid,
    event_type text,
    occurred_at timestamp,
    payload text,
    PRIMARY KEY ((tenant_id, operation_id))
);
```

and consider a logged batch:

```sql
BEGIN LOGGED BATCH
    UPDATE commerce_ks.orders_by_id
    SET status = 'PAID'
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND order_id = 22222222-2222-2222-2222-222222222222;

    INSERT INTO commerce_ks.order_events_by_operation (
        tenant_id, operation_id, order_id,
        event_type, occurred_at, payload
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        99999999-9999-9999-9999-999999999999,
        22222222-2222-2222-2222-222222222222,
        'OrderPaid',
        '2026-11-25T03:00:00Z',
        '{"schema_version":1}'
    );
APPLY BATCH;
```

**Warning:** this is an **example for analyzing boundaries**, not a production-ready safe payment workflow. Across different tables/partitions, a logged batch uses a batchlog for eventual application yet offers **no cross-partition isolation**, does not replace compare-and-set `IF status = 'PENDING'`, and forms no transaction with payment gateways or Kafka.

You cannot simply combine a conditional update in partition A with a conditional uniqueness insert in partition B assuming a system-wide Paxos transaction.

### Three Remaining Risks

- **Race:** Two payment operations may attempt conflicting state transitions.
- **Observation gap:** Readers may temporarily observe new status with old events, or vice versa.
- **Unknown outcome:** A batch timeout does not confirm that all mutations rolled back.

If the business wants a **durable event source of truth**, design the data/event ledger so a single commit unit can be cleanly identified and safely replayed, respecting Cassandra's limits.

## 15. Recommended Architecture: Authoritative Fact and Projectors

One effective approach is **event-first with a durable event ledger as the source of truth**, followed by asynchronous read-model projectors:

```mermaid
flowchart LR
    A["Request with operationId"]
    B["Validate command/domain rules"]
    C["Durable event ledger / authoritative fact"]
    D["Projector with checkpoints"]
    E["orders_by_id read model"]
    F["orders_by_customer_day"]
    G["Integration publisher"]
    H["External consumers"]
    A --> B --> C --> D
    D --> E
    D --> F
    C --> G --> H
```

Requirements for this model to hold:

1. **The ledger is the true source of truth**, not an auxiliary table written after an untied state update.
2. Every operation carries a **stable ID** across all retries.
3. Cassandra enforces deduplication/ID claiming, e.g., conditional insert on **one key**.
4. Event ordering and business invariants are enforced by aggregate design; event-ID uniqueness **does not automatically serialize all commands on one order**.
5. Projectors handle **at-least-once delivery**, checkpoints, and safe retries.
6. Read models have defined **convergence-latency** SLAs and rebuildability.
7. Integration-event publishing also needs **durable progress/acks/dedup**, not an in-memory callback.

### Example Claiming an Event ID in Cassandra

```sql
INSERT INTO commerce_ks.order_events_by_operation (
    tenant_id, operation_id, order_id,
    event_type, occurred_at, payload
) VALUES (
    11111111-1111-1111-1111-111111111111,
    99999999-9999-9999-9999-999999999999,
    22222222-2222-2222-2222-222222222222,
    'OrderPaid',
    '2026-11-25T03:00:00Z',
    '{"schema_version":1}'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` is a conditional insert/LWT on `(tenant_id, operation_id)`. Callers must check `[applied]`; when false, load the existing event and compare payloads rather than assuming every duplicate ID is valid.

**Important:** this LWT deduplicates by **operation ID**, yet by itself **does not prove** the order transitioned from `PENDING` to `PAID` per business invariants. If different operation IDs compete on the same order, you still need versioning, serialization, or aggregate-state checks. Event-first is an architecture, not magical exactly-once semantics.

## 16. @DomainEvents in Spring Data Commons: Not Synonymous with Mapping Events

Some **Spring Data** modules support Spring Data Commons annotations like `@DomainEvents` and `@AfterDomainEventPublication` to collect and publish domain events from aggregates during supported repository operations.

**Never assume** simply adding these annotations to a Cassandra entity makes every `CassandraRepository.save(...)` across every version persist or emit events identically—especially with batches, reactive APIs, custom repositories, or raw CQL. Verify support on your **exact Spring Data Cassandra release**, repository call path, and integration tests.

### Three Concepts That Must Stay Separate

1. **Mapping event:** Infrastructure knows an entity is about to be or was just mapped/saved.
2. **Domain event collection:** Aggregate recognizes a transition and records a meaningful event.
3. **Durable event publishing:** System ensures events are durably stored, re-deliverable, and deduplicated.

`@DomainEvents` (where supported) pertains to item 2 and in-process dispatch; it **does not automatically provide transactions with message brokers or durable outboxes**.

### Example Usage Rule

When an aggregate records `OrderPaid`, the event must be created by a domain method like `markPaid(...)` after validating the transition—**not** by an event callback observing `status=PAID`.

Even when a domain event publisher runs after a successful repository operation, the service must analyze crash windows and retries involving systems outside Cassandra.

## 17. Placing Business Transitions at the Service/Domain Boundary

A clean separation of responsibilities:

| Component | Responsibility |
| --- | --- |
| Controller | Receives commands, validates input and authentication |
| Application service | Orchestrates use case, holds operation ID, coordinates domain/store |
| Domain policy / aggregate | Checks business invariants, decides transitions |
| Cassandra writer | Executes CQL with partition keys and consistency policy |
| Entity callback / auditing | Normalizes and populates persistence-representation metadata |
| Event ledger / producer | Persists events with identity and delivery state |
| Projector | Projects events into read models, handles retries and reconciliation |
| Integration consumer | Processes events idempotently by event ID |

Never turn repositories into places that send emails or call payment gateways. Repositories should focus solely on saving and querying data per persistence contracts.

### Domain Policies Need No Knowledge of Cassandra Callbacks

Example domain types:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public enum OrderStatus {
    PENDING, PAID, CANCELLED
}

public record PaymentConfirmation(
    UUID operationId,
    UUID orderId,
    BigDecimal amount,
    String paymentReference
) {
}

public record OrderTransition(
    OrderStatus nextStatus,
    OrderPaid event
) {
}

public final class OrderPaymentPolicy {

    public OrderTransition decide(
            OrderStatus current,
            UUID tenantId,
            PaymentConfirmation confirmation,
            Instant occurredAt) {

        if (current != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Only a pending order can become paid"
            );
        }

        // Event identity must remain stable across retries.
        UUID eventId = confirmation.operationId();

        OrderPaid event = new OrderPaid(
            eventId,
            confirmation.operationId(),
            tenantId,
            confirmation.orderId(),
            confirmation.amount(),
            occurredAt,
            confirmation.paymentReference()
        );

        return new OrderTransition(OrderStatus.PAID, event);
    }
}
```

This illustrates a pure domain decision. Real systems must validate amounts, order ownership, payment references, and transition rules rather than trusting raw request values.

**Limitation:** this pure Java logic **is not atomic** under two concurrent requests. The storage writer needs CAS/LWT or another serialization mechanism, and the service may assert the event valid only once the outcome is accepted per contract.

### Never Use Entity Callbacks to Compare Old vs. New State

A `BeforeSave` callback normally sees only the current entity and mapping context, lacking a locked immutable snapshot of prior state. It cannot safely implement:

```text
if oldStatus == PENDING and newStatus == PAID:
    emit OrderPaid
```

unless a domain/storage mechanism outside the callback already guarantees that comparison/transition. Having the callback query Cassandra before saving introduces race conditions and extra round trips.

## 18. From Domain Decision to Durable Event: The Danger Boundary

A seemingly reasonable piece of code:

```java
boolean applied = orderStateWriter.markPaid(
    tenantId, orderId, operationId
);

if (applied) {
    applicationEventPublisher.publishEvent(orderPaid);
}
```

It has one merit: it avoids publishing when CAS did not apply. Still, a failure window remains:

```text
T0: Cassandra CAS status=PAID succeeds
T1: Process crashes before publishing OrderPaid
T2: After restart, CAS retry sees status != PENDING
T3: If code publishes only when applied=true,
    OrderPaid may never be emitted.
```

Separating business events from mapping callbacks is therefore **not enough on its own**. You need durable event persistence or **reconstruction/reconciliation** from an authoritative source.

### Commonly Evaluated Solutions

- **Event ledger as source of truth:** persist the domain fact first; projectors update read models afterward.
- **Outbox with a true commit boundary:** store state and event in one valid atomic storage unit, then have workers dispatch events.
- **CDC (*change data capture*):** read mutation streams from Cassandra where supported by version/infrastructure; enrich and govern into events.
- **State + reconciliation:** without atomic appends, use operation IDs, state markers, and reconciliation workers to catch transitions missing events, with explicit SLAs and replay paths.
- **Workflow orchestration / saga:** coordinate side effects across payment gateways, inventory, and email.

**Never call a second event table a "transactional outbox" if writing both tables lacks the atomic boundary the pattern requires.** Calling it "outbox" adds zero new guarantees in Cassandra.

## 19. Outboxes in Cassandra: You Must Identify the Atomic Unit

In an RDBMS, a transactional outbox relies on one SQL transaction writing both **state** and **outbox row**. However, **Cassandra has no free-form SQL transactions spanning multiple partitions**.

Suppose:

```text
orders_by_id(tenant_id, order_id)
outbox_by_event_id(tenant_id, event_id)
```

These two tables have different partition keys; two independent repository calls cannot be assumed atomic or isolated together.

### Can Logged Batches Help?

A multi-partition logged batch uses a batchlog to help eventually apply a group of mutations under normal conditions. It **does not** make readers see state and outbox change simultaneously, provides no cross-partition CAS, and does not cover side effects outside Cassandra.

If a workflow tolerates **eventual completion without strict isolation** and already has idempotency/reconciliation, a logged batch may be evaluated. It cannot blindly replace an RDBMS transactional outbox in all contexts.

### A More Verifiable Design

Pick one **durable authoritative fact** as the workflow's single decision point—for example, an event ledger with a stable `operation_id` and conditional insert. Then:

1. An accepted event becomes valid input to projectors.
2. Projectors update `orders_by_id` and other views idempotently.
3. Event-delivery workers read unsent events by checkpoint.
4. Consumers deduplicate by `event_id`.
5. Metrics track unprojected/unpublished event age.
6. A rebuild mechanism can reconstruct read models from the authoritative source.

The trade-off is that UX may need to wait or show a processing state while projections catch up. This model works only when **domain invariants** are enforced on the authoritative source, not solely on projections.

## 20. Projectors Must Be Idempotent, Not Just Event Publishers

Suppose a worker reads `OrderPaid(eventId = E)` and updates two read models:

```text
1. Update orders_by_id
2. Insert orders_by_customer_day
3. Mark event E processed
```

If the worker crashes after step 1, recovery may reprocess event E. Therefore projection updates must be **safe to repeat**, or guarded by per-key versions/checkpoints.

### Example Versioned Projection State

Table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_projection_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    last_event_version bigint,
    last_event_id uuid,
    PRIMARY KEY ((tenant_id, order_id))
);
```

With an event stream carrying a **strictly sequential per-order version** from the authoritative source, the projector can issue a conditional update:

```sql
UPDATE commerce_ks.orders_projection_by_id
SET status = 'PAID',
    last_event_version = 12,
    last_event_id = 99999999-9999-9999-9999-999999999999
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222
IF last_event_version = 11;
```

This is a **version-condition pattern illustration**. It requires proper row initialization, a genuinely sequential version source, an explicit concurrency policy, and handling for `[applied] = false`. **Never treat random UUIDs or wall-clock timestamps as linearized versions.**

### Cross-Partition Read Models

Projecting event E into `orders_by_customer_day` cannot share one CAS transaction across both tables. Design for:

- Deterministic key-based upserts minimizing retry side effects.
- Event IDs/sequences as watermarks when reading and reconciling.
- Reconciliation jobs spotting events lacking matching projections.
- Advancing consumer checkpoints only after appropriate steps, with replay support.
- Buffering/reordering by key or conditional version checks if out-of-order delivery occurs.
- Making strong business-invariant decisions on the authoritative store rather than potentially stale projections.

**Never treat a projection's `AfterSave` as a trigger for a new domain event**, which easily creates infinite loops or duplicate events.

## 21. CDC Differs from Mapping Events and Domain Events

Cassandra **CDC (change data capture)** (where supported by version/distribution and configuration) reflects **storage-layer data mutations** under its own operational mechanics.

| Type | Core Information | What It Lacks Automatically |
| --- | --- | --- |
| Mapping event | Framework is about to / just mapped/saved an entity | Business intent, durability, CDC offsets |
| CDC record | Storage mutation/data change via CDC | Business reason, unique business event, full domain context |
| Domain event | Business fact with identity and invariants | Durable delivery guarantees if only in-memory |
| Integration event | Message contract for external systems | Automatic exactly-once delivery/processing |

For example, CDC sees `status` written as `PAID`. It does not know whether that came from a newly accepted payment, a backfill, or a retry of an old operation. Turning CDC into `OrderPaid` requires **business metadata and verified inference rules**, not just comparing new cell values.

### CDC in Cassandra Is Not Identical to Every Other Database's CDC

CDC capabilities, retention, resource caps, export formats, and ordering depend on your Cassandra version/distribution and pipeline. When using it:

1. Verify table and cluster CDC settings.
2. Define durable offsets/checkpoints and retention when consumers go down.
3. Evaluate event ordering, duplicates, and replayability.
4. Persist `operationId`/actor/tenant in state if business facts must be reconstructed.
5. Monitor lag, disk usage, and backpressure.
6. Avoid exposing raw CDC records containing sensitive fields as public APIs.

## 22. Reactive and Asynchronous Access: Callbacks Must Match the Execution Model

Spring Data Cassandra offers synchronous, asynchronous, and reactive access depending on framework version. **Lifecycle semantics must not be assumed identical between synchronous and reactive code.**

### What to Avoid in Reactive Pipelines

```java
// Anti-pattern pseudocode:
reactiveRepository.save(entity)
    .doOnSuccess(saved -> {
        emailClient.sendReceiptBlocking(saved.getKey());
    });
```

Even when `doOnSuccess` runs, there is no guarantee the email sent durably; calling blocking network I/O inside a reactive callback can also stall non-blocking threads and degrade latency.

- A reactive `Publisher` **does not execute until subscribed** per Reactor semantics.
- Multiple subscriptions or retries can cause multiple executions.
- Auditing/security contexts must propagate through matching reactive mechanisms.
- Never call `block()` inside non-blocking pipelines just to run a callback.
- Reactor `doOnNext` is a side-effect observer, not a transaction commit hook.
- Never fire-and-forget `subscribe()` manually to publish integration events requiring durability.

### Better Organization

Have the reactive service call a **durable event recorder** component with an explicit contract, then let projectors/dispatchers publish by checkpoint. Analyze rollback and uncertain outcomes just as in synchronous code: **Reactor changes the execution model; it does not add cross-partition Cassandra transactions.**

### Imperative Callbacks and Reactive Callbacks Can Differ

In versions exposing dedicated reactive callback interfaces, method signatures and context/ordering behavior can differ from imperative callbacks. Check version-specific documentation; never register a synchronous callback assuming it runs like `Mono<T>` or stays non-blocking.

## 23. Callbacks Must Be Small, Pure, and Safe to Repeat

A "good" callback generally follows these rules:

- **Deterministic:** identical inputs yield consistent mapping outputs per contract.
- **No remote I/O:** never call HTTP services, gateways, or Kafka inside callbacks.
- **No non-idempotent side effects:** never charge payments, increment counters, or send emails.
- **No reliance on unspecified event-listener ordering.**
- **Handles null/empty properly** on converter/mapper reads and writes.
- **Never saves entities recursively** from inside a callback.
- **Never serves as the sole business authorization layer.**
- **Never relies on `BeforeSave` to replace DB constraints or LWT.**

### Examples of Logic Appropriate at the Mapping Boundary

- Normalizing a technical identifier prior to CQL mapping.
- Mapping enums/value objects to Cassandra-supported types.
- Adding framework-permitted mapping metadata per explicit policy.
- Recomputing application-only derived fields after entity load where appropriate.
- Validating a **representation invariant** to avoid serializing malformed types.

Even those tasks often fit better in **converters or value objects**. Choose the least-magical solution your team can easily test.

### Examples of Logic That Should Not Live at the Mapping Boundary

- "If status is PAID, emit `OrderPaid`."
- "After save, increment total-orders counter" — counter increments are not idempotent.
- "After save, send confirmation email."
- "If entity has `createdAt`, conclude this is a business update."
- "After convert, query another Cassandra table and update a read model."
- "Inside a callback, use thread-local security context to approve a financial transaction."
- "After save, write to Kafka assuming Cassandra+Kafka are exactly-once."

These are domain/integration decisions or side effects with dedicated retry and consistency requirements.

## 24. Auditing and Event Identities Must Not Be Arbitrarily Coupled

Another design mistake: setting `updatedAt = Instant.now()` during auditing and using that timestamp as the event ID.

Problems:

- Retries change `updatedAt` → can mint **new event identities** for the same operation.
- Clock skew across nodes → timestamp order no longer reflects real business transition order.
- A metadata-only update advances `updatedAt` without any matching domain event.
- Cassandra `WRITETIME` has per-cell timestamp semantics, not unique operation IDs.

### Metadata Roles to Separate

| Attribute | Role |
| --- | --- |
| `created_at` / `updated_at` | Entity audit metadata |
| `created_by` / `updated_by` | Actor of persistence operation |
| `operation_id` | Identity of a retryable request/command |
| `event_id` | Identity of an emitted/recorded business fact |
| `aggregate_version` | Transition sequence issued by authoritative source |
| `occurred_at` | Meaningful business timestamp per contract |
| `published_at` | Timestamp when integration message was sent/acked by broker |
| `processed_at` | Timestamp when consumer/projector recorded completion per policy |

**Never overload one field to serve all roles**; simple auditing does not require an event ledger, while reliable workflows cannot rely on audit timestamps alone.

## 25. A More Complete Example of Composite Key and Auditing Schema

To tie the lesson's examples into a Spring Data Cassandra app, map the **composite primary key** explicitly. `OrderKey` can be written as:

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public final class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orderId;

    public OrderKey() {
    }

    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() {
        return tenantId;
    }

    public UUID getOrderId() {
        return orderId;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderKey other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

This Java 17+ example uses pattern matching in `instanceof`. Constructors and key read/write access must be tested against your Spring Data Cassandra release's converter/instantiation strategy. You can use immutable keys with `@PersistenceCreator` when constructor binding is configured.

To align the audited entity from section 6 with the schema, add columns:

```sql
ALTER TABLE commerce_ks.orders_by_id
ADD created_by text;

ALTER TABLE commerce_ks.orders_by_id
ADD updated_by text;
```

This is a **migration example**—never run blindly in production without checking current schema state. If columns already exist, use idempotent/controlled migrations via your project's migration tool.

### Domain State Mutations Must Still Follow the Right Path

A `@Table("orders_by_id")` entity and `CassandraRepository<OrderEntity, OrderKey>` can read/write by key, yet:

- `save(entity)` **does not automatically add `IF status = 'PENDING'`**.
- Audit callbacks can update `updated_at` per policy without providing optimistic locking.
- Editing `status` via raw CQL does not trigger entity callbacks.
- Recording `updated_by` from a request actor helps only when identity is genuinely authenticated.
- Table audit fields are not an immutable change history.

**When replayable history is needed**, use a separate event ledger following your chosen authoritative architecture.

## 26. Failure Matrix: Mapping Callbacks, Domain Decisions, and Event Delivery

Analyzing a `ConfirmPayment` use case at each failure point:

| Failure Point | Cassandra State | Domain / Integration Event | Remediation |
| --- | --- | --- | --- |
| Request fails domain validation | Unchanged | Must not emit `OrderPaid` | Return validation error |
| `BeforeSave` callback ran, CQL not sent | Not guaranteed written | Never emit durable events from callbacks | Keep callbacks pure with no side effects |
| CQL rejected due to insufficient replicas | Insufficient proof of write | Do not claim event occurred | Handle error type / CL |
| CQL timeout, outcome UNKNOWN | May have partially written / reached another CL | Never decide from timeout alone | Reconcile by `operationId` |
| CQL succeeded, process crashed before publish | State may be updated | In-memory event may be lost | Durable event source / recovery |
| Event published to broker, response lost | State may be updated | Broker may already have it | Retry with fixed event ID and consumer dedup |
| Projector updated view A, crashed before view B | Views temporarily diverge | Fact remains safely in ledger | Replay / idempotent projections |
| Reader in another DC sees stale status | Replicas haven't converged | Domain fact may already be confirmed | Routing / CL and freshness contract |
| Callback triggered by backfill | Entity rewritten | Not a new business transition | Do not emit domain events from lifecycle |
| Client retries with a new `operationId` | Easy to create duplicate events | Dedup cannot recognize same operation | Require stable `operationId` |

### When Is ApplicationEventPublisher Still Useful?

For **non-critical or loss-tolerant** side effects—refreshing a short-TTL local cache, collecting auxiliary telemetry, or triggering in-process logic without major external impact—in-process events fit well when the team shares an **explicit contract** that durability is not guaranteed and never confuses them with durable domain facts.

If a listener serves a mandatory business requirement, handle **exception propagation**, **retries**, and **delivery guarantees**. Never ignore failure windows merely because `publishEvent` throws no exception.

## 27. Testing: Proving Callbacks Are Not Domain Events

Unit tests with mocked repositories verify only Java logic; integration tests against real Cassandra are required to verify mapping, auditing, and CQL boundaries.

### Test A — Callback Runs on Save Without Emitting OrderPaid

1. Create a `PENDING` order via the repository.
2. Edit a regular field unrelated to status and call `save(...)`.
3. Observe mapping listeners/callbacks supported by your version.
4. Assert **no `OrderPaid` business event** is persisted or published.
5. Repeat with a `PAID` order editing only notes; still no new event emitted.

**Goal:** separate "entity saved" from "business transition occurred."

### Test B — Auditing Metadata

1. Enable auditing in Spring Data Cassandra.
2. Supply a valid auditor and controllable clock if supported by the framework.
3. Save a new entity and verify `created_at`/`updated_at` per policy.
4. Update the entity via the mapping path and verify metadata updates properly.
5. Query `WRITETIME(status)` to contrast Cassandra cell timestamps with application audit fields.
6. Avoid asserting exact microsecond timestamps across multiple clocks/schedulers.

**Goal:** accurate audit metadata without inferring business events.

### Test C — Raw CqlSession Bypasses Mapping

1. Save an entity via `CassandraRepository`.
2. Write/update the same table via `CqlSession.execute(...)` with keyed CQL.
3. Compare mapping callback invocation counts.
4. Check whether Spring Data auto-updates auditing fields on raw CQL.
5. Document write paths required to manage metadata explicitly.

**Goal:** avoid relying on callbacks to enforce mandatory rules across all storage mutations.

### Test D — Two Competing Writers

1. Seed `status=PENDING`.
2. Have two requests with distinct operation IDs attempt the state transition concurrently.
3. Use LWT `IF status='PENDING'`.
4. Verify only one request receives `[applied]=true` in steady state.
5. Verify domain policy emits at most one business fact for the transition.
6. Review policy when retries after `WriteTimeout` face uncertain outcomes.

**Goal:** domain transitions must be enforced by concurrency controls, not `AfterSave` callbacks.

### Test E — Crash After Database Write, Before Publish

1. Simulate a process crash/exception right after Cassandra confirms the mutation.
2. Skip calling the Integration Publisher after that point.
3. Restart the worker.
4. Verify a path exists from the **durable source/ledger** to publish the missed event.
5. Verify consumers use the fixed event ID to process safely.

**Goal:** expose the lost-event window of "save then call broker."

### Test F — Duplicate Event Delivery

1. Deliver the same event ID to a consumer twice.
2. Simulate a lost broker ack or retry.
3. Verify the consumer applies exactly one business effect per deduplication policy.
4. Never rely on `ApplicationEventPublisher` for consumer offsets/acks.
5. Test an event ID arriving with a different payload: must alert or reject.

**Goal:** idempotency and integrity contracts.

### Test G — Projector Crash Between Two Read Models

1. Ledger holds an accepted `OrderPaid`.
2. Projector updates `orders_by_id`.
3. Simulate a crash before updating `orders_by_customer_day`.
4. Restart and replay the event.
5. Verify both views converge without emitting another `OrderPaid`.
6. Monitor lag and reconciliation.

**Goal:** projection retries are not new business transitions.

### Test H — Cross-Datacenter Consistency

1. Use a test keyspace spanning two DCs with sufficient replicas.
2. Write an authoritative fact in DC1 under your chosen policy.
3. Read the projection in DC2 before replication converges.
4. Verify the API has a clear policy for stale reads.
5. Confirm `LOCAL_QUORUM` in two separate DCs has no automatic replica overlap.
6. Never draw failure conclusions from a single-node laptop cluster.

### Test I — Reactive Multiple Subscriptions

1. Build a reactive save pipeline without subscribing yet.
2. Verify no operation ran per Reactor semantics.
3. Subscribe twice in a controlled test.
4. Observe the risk of re-running persistence/mapping hooks.
5. Assert no remote side effects occur inside reactive callbacks.
6. Verify actor/auditing context propagation for your framework version.

### Test J — Actor Changes and Audit Metadata

1. Save an order as authenticated user A.
2. Have a system job update metadata per policy.
3. Verify `last_modified_by` reflects the system actor if required.
4. Verify security context does not drop across async threads.
5. Verify audit actors never come from spoofable request fields.

**Important:** run fault-injection tests in authorized test clusters—never shut down nodes or induce errors in production just to complete exercises.

## 28. Troubleshooting: Problems and Where to Fix Them

| Symptom | Possible Cause | Where to Fix |
| --- | --- | --- |
| Duplicate emails sent for one payment | Sent from `AfterSave`; retries/backfills re-triggered it | Move to event IDs + durable delivery and consumer dedup |
| Email missed even though status is PAID | Crash between save and in-memory publish | Event ledger/outbox with recovery |
| Callbacks skipped on raw CQL | `CqlSession` bypasses Spring Data mapping | Manage metadata in writer/workflow or use mapping APIs |
| `created_at` overwritten unexpectedly | Mapper/upsert treats entity as new or rewrites fields | Check auditing newness strategy and generated CQL |
| `updated_by` empty in async jobs | Auditor/security context not propagated | Supply system actor or reactive context-aware auditor |
| `OrderPaid` emitted when editing only notes | Checked `status=PAID` inside `AfterSave` | Emit only on verified domain transitions |
| Infinite callback recursion | Callback saves entity recursively | Keep callbacks pure; extract workflows |
| API returns 500 yet Cassandra persisted | Listener/remote I/O failed after save | Decouple side effects; handle UNKNOWN/reconciliation |
| Quorum save succeeds yet another read model is stale | No cross-table/partition synchronization | Projectors/lag/versions and authoritative reads |
| Multiple events with same meaning, different IDs | Retries mint new event IDs | Stable operation/event IDs and deduplication |
| LWT `[applied]=false` yet publisher still fires | Ignored CAS result | Domain workflow must handle conflicts before events |
| `@DomainEvents` does not fire as expected | Module/version/repository path differs | Verify support; never treat annotation as durable outbox |
| `@TransactionalEventListener` never runs | No matching transaction synchronization | Never assume Cassandra CRUD has RDBMS after-commit hooks |
| CDC records lack business context | CDC captures mutations without payment ref/actor | Record needed metadata at authoritative source |
| Projector writes duplicate view updates | At-least-once replay without version/checkpoint | Idempotent writes, replay, and reconciliation |
| Out-of-order events | Multiple partitions/consumers without aggregate ordering | Per-aggregate versioning, reordering/gap handling |
| `updated_at` differs from `WRITETIME` | Different clock sources | Align timestamp semantics and clock monitoring |
| Blocking callback slows reactive API | I/O inside callback/`doOnSuccess` | Move I/O to proper reactive pipelines or durable workers |
| Event exists without read-model state | Ledger is authoritative; projector lags or failed | Monitor lag, retry/rebuild, pending UX state |
| Event payload leaks PII | Serializing entire entity | Minimal event schemas, classification, access control |

### Repeatable Investigation Chain

When spotting a "wrong event," trace in order:

1. **Meaning:** What is the event named, and which business rule makes it valid?
2. **Identity:** Are `eventId` and `operationId` stable across retries?
3. **Origin:** Was it produced by a domain service, mapping callback, or CDC?
4. **Storage:** Did writes succeed under the right CL, CAS, and partition key?
5. **Delivery:** Does the event have a durable journal/checkpoint or live only in memory?
6. **Consumer:** Are deduplication, replay, and idempotent side effects enforced?
7. **Views:** Are read models lagging or stale due to DC/cache?
8. **Auditing:** Did created/updated metadata come from mapping or raw CQL?
9. **Observability:** Is correlation traced by `operationId` without exposing sensitive data?
10. **Recovery:** Can state/events be rebuilt after crashes instead of assuming success?

Never patch the symptom by adding a second `@EventListener` before understanding what emitted the first event.

## 29. Case Study: Fixing a System Emitting OrderPaid from AfterSave

### Initial Context

A service has pseudocode:

```text
OrderRepository.save(order)
    -> AfterSave(OrderEntity)
        -> if status == PAID
            -> kafka.publish(OrderPaid)
            -> email.sendReceipt
```

The system suffers two symptoms:

- Duplicate emails send whenever customers update shipping details after paying.
- Occasionally orders are `PAID` while fulfillment never receives the event due to process crashes.

### Step 1 — Define the Real Event

Agree that `OrderPaid` is valid only when a trusted payment confirmation successfully applies **a state transition** under domain rules.

`OrderPaid` must include:

- Stable `eventId`.
- System-controlled `operationId` / payment reference.
- Tenant/order IDs and schema contract version.
- Business timestamp and only permitted shared details.
- Never the entire mutable entity or meaningless internal metadata.

### Step 2 — Remove Side Effects from Mapping Callbacks

Keep only responsibilities like auditing/normalization at the mapping boundary. Never send Kafka messages, send emails, or generate business events from `AfterSave`.

### Step 3 — Establish the Authoritative Operation

Choose an architecture fitting requirements:

**Option A — Event-first:** The event ledger is the source of truth; operations deduplicate on a stable key; projectors update order state and outbox/integration messages. Serialize business transitions per aggregate if commands compete.

**Option B — Authoritative state + durable event mechanism:** Use a mechanism with well-analyzed commit and recovery boundaries; never treat two repository saves or a cross-partition logged batch as an isolated multi-table SQL transaction.

### Step 4 — Handle Delivery

Workers read durable events, publish `commerce.order.paid.v1`, checkpoint on broker ack, and support retries. Fulfillment and email consumers use `eventId` to **avoid repeating business effects** on redelivery.

### Step 5 — Reconcile and Roll Out Safely

- Backfill/reconcile `PAID` orders missing events against trusted payment records.
- Do not re-send emails for all historical `PAID` orders.
- Roll out behind feature flags or per tenant while measuring duplicate rates.
- Monitor p95/p99 mutations, LWT contention, event lag, and outbox backlogs.
- Maintain dead-letter and manual reconciliation policies for permanently failing events.
- Audit access control when consumers live in different environments.

**Expected outcome:** Mapping events serve only storage infrastructure; `OrderPaid` reflects verified transitions with stable identities; event delivery relies on retries, dedup, and reconciliation rather than in-memory callbacks.

## 30. Self-Check Exercises

### Exercise 1 — AfterSave and Business Logic

An order already has `status=PAID`. A job updates `delivery_note` and calls `repository.save(entity)`. Should `OrderPaid` be emitted inside the `AfterSave` mapping callback?

<details>
<summary>Answer hint</summary>

No. `AfterSave` signals an entity-save lifecycle event, not that a PENDING→PAID transition just occurred. Business events must depend on verified operation conditions and identities.

</details>

### Exercise 2 — Is @CreatedDate a Business Audit Trail?

A table has `@CreatedDate` and `@LastModifiedDate`. A team claims they can reconstruct every status change from those two columns. Are they right?

<details>
<summary>Answer hint</summary>

No. Those columns record only creation and latest modification timestamps on supported auditing paths. They retain neither full state history, transition actors/reasons, nor event identities.

</details>

### Exercise 3 — Raw CQL

A service calls `CqlSession.execute(...)` instead of a repository to set `status=PAID`. Can you assume entity callbacks and Spring Data auditing run automatically?

<details>
<summary>Answer hint</summary>

No. Raw CQL via the driver bypasses entity mapping and callbacks. Metadata must be handled by the writer or routed through an appropriate mapping path and tested.

</details>

### Exercise 4 — LWT Applied Then Crash

`UPDATE ... IF status='PENDING'` returns `applied=true`. The process crashes before `publishEvent(OrderPaid)`. Can the event be lost?

<details>
<summary>Answer hint</summary>

Yes. Cassandra may have persisted state while the event still existed only in memory. You need a durable source/outbox/CDC and recovery workflow rather than publishing solely after save.

</details>

### Exercise 5 — Two Tables in a Logged Batch

A team updates `orders_by_id` and inserts an event into `order_events_by_operation` via a multi-partition logged batch. They expect all readers to see both changes atomically together. Is that expectation accurate?

<details>
<summary>Answer hint</summary>

No. Logged batches use a batchlog to help eventually apply mutations, yet provide neither cross-partition isolation nor SQL transactions with brokers. Readers can observe the two tables at different moments.

</details>

### Exercise 6 — @TransactionalEventListener

An app uses Spring Data Cassandra repositories with no matching transaction manager supporting those transactions. Can you rely on `AFTER_COMMIT` as a hook meaning "Cassandra committed across all tables"?

<details>
<summary>Answer hint</summary>

No. That annotation relies on real transaction synchronization and does not create cross-table Cassandra transactions. Inspect your concrete transaction manager/API and design proper durable events.

</details>

### Exercise 7 — Operation IDs

A client retries `ConfirmPayment` yet generates a new `eventId` each time. Can downstream consumers automatically recognize them as one business occurrence?

<details>
<summary>Answer hint</summary>

Unlikely. Without stable event/operation IDs, identity-based deduplication cannot treat both attempts as the same operation. Use stable IDs plus payload/reconciliation rules.

</details>

### Exercise 8 — Is CDC Equal to OrderPaid?

A CDC record shows Cassandra wrote `status=PAID`. Can you emit `OrderPaid` immediately without checking business metadata?

<details>
<summary>Answer hint</summary>

Not by default. The mutation could stem from a backfill, retry, or maintenance script rather than a fresh payment confirmation. You need trustworthy operation origin, transition checks, and metadata.

</details>

### Exercise 9 — Projector Replay

Event E updated read model A, then the worker crashed before updating B. Upon restart, E is replayed. What is the proper design?

<details>
<summary>Answer hint</summary>

Projectors need idempotent upserts/version guards, clean checkpoints, no emission of new domain events when updating projections, and reconciliation/rebuild paths. Event E keeps its original identity on replay.

</details>

### Exercise 10 — Actors in Reactive Contexts

An auditing callback reads the actor from `ThreadLocal`, while execution spans multiple threads and reactive operators. Can you assume the actor always stays intact?

<details>
<summary>Answer hint</summary>

No. Async/reactive execution does not guarantee thread-local propagation. Use your version's reactive/context-aware auditor integration or pass verified actors explicitly through the workflow.

</details>

## 31. Checklist for Separating Business Events from the Mapping Lifecycle

- [ ] Distinguished **lifecycle hook**, **domain event**, **integration event**, and **CDC record**.
- [ ] Never equate `BeforeSave`/`AfterSave` with "business transition occurred."
- [ ] Never use mapping callbacks to call payment gateways, send emails, or publish critical messages.
- [ ] Callbacks handle only persistence-representation tasks and stay idempotent.
- [ ] Verified callback/listener APIs against your exact Spring Data Cassandra version.
- [ ] Recognized raw `CqlSession` paths bypass mapping callbacks by default.
- [ ] Separated business decisions into domain/application services.
- [ ] Guarded competing state transitions with LWT/CAS or authoritative serialization.
- [ ] Emitted domain events based on **business conditions**, never current state values.
- [ ] All events carry `eventId` and `operationId` stable across retries where needed.
- [ ] Event payloads omit full entities and unnecessary sensitive data.
- [ ] Integration events have schema version and compatibility contracts.
- [ ] Distinguished `@CreatedDate`, `@LastModifiedDate`, and business event history.
- [ ] Configured trusted auditors for `@CreatedBy`/`@LastModifiedBy`, including system jobs.
- [ ] Defined audit context policies for imperative, async, and reactive access.
- [ ] Never treat `WRITETIME(column)` as a business timestamp or proof of payment.
- [ ] Never assume `@DomainEvents` fires automatically across all Cassandra repositories/APIs without testing.
- [ ] Never treat `ApplicationEventPublisher` as a broker with durable replay.
- [ ] Never rely on `@TransactionalEventListener(AFTER_COMMIT)` without genuine transaction synchronization.
- [ ] If using an outbox, defined the true **atomic unit** and recovery contract rather than just naming a table.
- [ ] Understood multi-partition logged batches provide no isolation between state and events.
- [ ] Planned recovery when Cassandra writes succeed yet the app crashes before publishing.
- [ ] Handled **timeouts/UNKNOWN outcomes** by `operationId` rather than blindly retrying side effects.
- [ ] Implemented durable event ledgers, CDC, or reconciliation aligned with SLAs.
- [ ] Projectors and consumers implement dedup/idempotent logic, checkpoints, and replay.
- [ ] Aggregate versioning/ordering enforced when domain transitions require sequencing.
- [ ] Never emit new domain events just because a read-model projection was saved.
- [ ] Accounted for stale reads when replicas/DCs have not yet converged.
- [ ] Tested callbacks vs. raw CQL, auditing, LWT races, and crashed deliveries.
- [ ] Tested duplicate events, projector replays, cross-DC behavior, and context propagation.
- [ ] Collected metrics for event lag, duplicate rates, reconciliation backlogs, timeouts, and invalid transitions.
- [ ] Enforced authorization, tenant scoping, and PII policies across payloads, logs, and audit trails.
- [ ] Never run fault-injection tests in production outside approved procedures.

**Conclusion:** In **Spring Data Cassandra**, **mapping lifecycle events and entity callbacks** help infrastructure convert and persist entities properly, while **auditing** tracks creation and modification metadata. **Business events** like `OrderPaid` must arise from **verified conditional transitions with stable identities and authoritative sources**; **integration events** additionally require durable delivery, idempotency, and reconciliation. Never treat `AfterSave`, `ApplicationEventPublisher`, or logged CQL batches as replicas of RDBMS transactions. Cleanly separating the **mapping – domain – integration** layers, designing partition keys around queries, and handling distributed failures explicitly prevents duplicate emissions, lost events, and read-model divergence.
