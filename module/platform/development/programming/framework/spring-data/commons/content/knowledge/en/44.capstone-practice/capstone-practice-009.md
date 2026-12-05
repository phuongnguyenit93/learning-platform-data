# Adding Callbacks, Auditing, and Post-Commit Events

## 1. Practice Objectives

A repository that merely persists new data satisfies only part of an application's requirements. In practice, confirming an order also requires normalizing data, recording who modified the object, and triggering follow-up work after the transaction succeeds.

This practice belongs to the **Capstone Practice** chapter of **SPRING_DATA_COMMONS**. We combine repository abstractions, callbacks, auditing, and domain events to answer three questions:

- When should data be normalized?
- Who created or modified an aggregate, and when?
- When can data be considered committed so downstream tasks can proceed?

Spring Data Commons supplies shared abstractions across stores, but callback and auditing integration depends on each storage module. The primary example in this lesson chooses **Spring Data JDBC, an imperative flow, and Spring-managed transactions**. Do not extrapolate JDBC callback signatures directly to JPA, MongoDB, or R2DBC.

The desired outcome is an order confirmation flow whose behavior can be explained on commit, rollback, and listener failure. The lesson also distinguishes in-process post-commit listener invocation from durable event delivery using an outbox.

## 2. Scenario and Invariants to Preserve

Suppose an application manages `PurchaseOrder` with two statuses:

```text
DRAFT --confirm()--> CONFIRMED
```

We establish these rules:

1. The reference code is trimmed of leading/trailing whitespace and uppercased before converting the aggregate into storage data.
2. On creation, record the creator and creation timestamp.
3. On update, preserve creation metadata and update modification metadata.
4. Only a valid state transition emits an `OrderConfirmed` event.
5. A post-commit event receiver must not record a confirmed order if the transaction rolls back.
6. External tasks requiring reliable delivery must have their own durable mechanism.

In this lesson, callbacks handle representation normalization; the aggregate guards state transitions; auditing manages metadata; transactions decide commit; listeners react to events. Each mechanism has a specific responsibility.

| Mechanism | Responsibility in this lesson | What cannot be inferred from it |
| --- | --- | --- |
| Pre-conversion callback | Normalize reference code | That data has committed |
| Auditing | Record creator/modifier and timestamps | Full history of every data version |
| Domain method | Enforce state transitions | That all changes have been persisted |
| Domain event | Represent a business-significant occurrence | That the event reached a broker |
| `AFTER_COMMIT` listener | Runs after the publishing transaction commits | Retries, durable storage, or exactly-once delivery |
| Outbox | Records event-publishing intent in the data transaction | That consumers will never receive duplicates |

## 3. Minimal Architecture and Store Scope

Primary flow of this lesson:

```text
OrderCommandService.confirm(id)
    |
    | open or join transaction
    v
Repository.findById(id)
    |
    v
PurchaseOrder.confirm(clock) -> register OrderConfirmed
    |
    v
Repository.save(order)
    |
    +--> normalization callback + auditing via JDBC pipeline
    +--> persist data
    +--> repository publishes domain events within current transaction
    |
    v
Transaction commit
    |
    v
@TransactionalEventListener(AFTER_COMMIT)
    |
    v
In-memory recorder used for the practice exercise
```

This diagram does not define a universal ordering across all callbacks, all auditing modules, and all events across every store. Detailed ordering follows the specific module's pipeline and configuration. The example is designed so the normalization callback and auditing do not depend on their relative ordering.

Key differences to know when applying to other stores:

| Store | Callbacks and auditing to check |
| --- | --- |
| Spring Data JDBC | Spring Data Relational/JDBC callbacks and `@EnableJdbcAuditing` |
| Spring Data MongoDB | MongoDB callbacks with store context (e.g., collection); enable MongoDB auditing accordingly |
| Spring Data JPA | JPA lifecycle callbacks, `AuditingEntityListener`, and `@EnableJpaAuditing`; do not attach JDBC callbacks to JPA entities |
| Spring Data R2DBC | Reactive pipeline, reactive callbacks, and corresponding reactive auditor mechanism |

`EntityCallback` is a shared abstraction; it does not mean every callback interface is automatically invoked by every repository. Similarly, merely placing `@CreatedDate` on a field is insufficient if auditing is not integrated and enabled for that store.

## 4. Aggregate Model and Domain Event

### 4.1. Events Hold Immutable Data

Events should carry a small snapshot sufficient for consumers rather than holding a reference to an aggregate that may continue mutating.

```java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        Long orderId,
        String reference,
        Instant occurredAt) {
}
```

`eventId` identifies a specific event; `orderId` identifies the aggregate. `occurredAt` is the business timestamp when the event was registered, not the database-confirmed commit timestamp.

The event carries no full entity, security context, or live persistence object. This makes listeners easy to test and reduces coupling to how the store materializes data.

### 4.2. Aggregate Using AbstractAggregateRoot

The following snippets belong to the same example; place each public type in its corresponding Java file during implementation. Datasource configuration, dependencies, and schema initialization belong to the practice project.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.relational.core.mapping.Table;

@Table("purchase_order")
public class PurchaseOrder
        extends AbstractAggregateRoot<PurchaseOrder> {

    @Id
    private Long id;

    @Version
    private Long version;

    private String reference;
    private OrderStatus status;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    protected PurchaseOrder() {
        // Constructor for mapping to instantiate the object and populate fields.
    }

    public static PurchaseOrder draft(String reference) {
        PurchaseOrder order = new PurchaseOrder();
        order.reference = reference;
        order.status = OrderStatus.DRAFT;
        return order;
    }

    public void confirm(Clock clock) {
        if (id == null) {
            throw new IllegalStateException(
                    "Draft order must be saved before confirming");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders can be confirmed");
        }

        status = OrderStatus.CONFIRMED;

        registerEvent(new OrderConfirmed(
                UUID.randomUUID(),
                id,
                reference,
                clock.instant()));
    }

    void normalizeReference(String normalizedReference) {
        this.reference = normalizedReference;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getReference() { return reference; }
    public OrderStatus getStatus() { return status; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
}
```

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED
}
```

Here, `AbstractAggregateRoot` helps hold a list of domain events and provides hooks for the repository to publish and clear that list. It does not persist the aggregate itself or create transactions.

This lesson separates creating a draft order from confirming it so `orderId` already exists when creating the event. If a system emits events immediately upon creating an aggregate with a database-generated ID, explicitly design when the ID becomes available or use a pre-assigned business identifier. Do not assume an ID captured in an event created before `save` will be updated automatically after insert.

`@Version` supports optimistic locking in the corresponding store. When two transactions read the same draft order concurrently, it helps catch updates based on a stale version. This is part of concurrency protection; listeners cannot replace this control.

### 4.3. Illustrative Schema

Example schema for H2 using default snake_case column naming:

```sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT,
    reference VARCHAR(80) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL,
    created_by VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    last_modified_by VARCHAR(100) NOT NULL,
    last_modified_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Actual DDL must match your application's SQL dialect and naming strategy. The `UNIQUE` constraint remains necessary: a normalization callback cannot prevent two concurrent transactions from creating the same reference code.

## 5. Adding a Normalization Callback Before Saving

With Spring Data JDBC, you can use `BeforeConvertCallback` to process the aggregate prior to conversion into the storage representation:

```java
import java.util.Locale;

import org.springframework.data.relational.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class NormalizeOrderReference
        implements BeforeConvertCallback<PurchaseOrder> {

    @Override
    public PurchaseOrder onBeforeConvert(PurchaseOrder order) {
        String raw = order.getReference();

        if (raw == null) {
            throw new IllegalArgumentException(
                    "Reference code must not be null");
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty() || normalized.length() > 80) {
            throw new IllegalArgumentException(
                    "Reference code must be 1 to 80 characters");
        }

        order.normalizeReference(normalized);
        return order;
    }
}
```

With input `"  po-2026-001  "`, the stored code becomes `"PO-2026-001"`. Using `Locale.ROOT` ensures uppercasing does not depend on the host's default locale.

This normalization is idempotent: applying it multiple times yields the exact same result. That property suits a callback that may execute across multiple saves.

### 5.1. Limits of Callback Responsibility

The callback returns the aggregate so the pipeline continues. If the callback throws an exception within an active transaction flow, the save does not complete normally; let the exception propagate so the transaction handles rollback per its rules.

Never call `repository.save(order)` inside this callback. Doing so can cause recursion, run auditing multiple times, or trigger an uncontrollable save flow. Nor should you call external services here, because the transaction may still roll back after the callback runs.

If multiple callbacks modify the same property, design and test their ordering using the supported ordering mechanism. Do not assume bean declaration order equals execution order.

### 5.2. Callbacks Do Not Cover All Write Paths

Spring Data JDBC callbacks participate only in operations going through its supported pipeline. Direct SQL statements, database admin tools, or custom update paths may bypass callbacks.

Therefore:

- Critical business invariants still belong in the appropriate domain/service layer.
- Critical structural constraints must still be enforced in the database.
- Any write path outside repositories must be evaluated separately.

In this lesson, the callback handles canonical code formatting; the aggregate enforces valid state transitions. Do not dump all business logic into a persistence hook.

## 6. Enabling Testable Auditing

### 6.1. Configuration for Spring Data JDBC

```java
import java.time.Clock;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jdbc.repository.config.EnableJdbcAuditing;

@Configuration
@EnableJdbcAuditing(
        auditorAwareRef = "orderAuditor",
        dateTimeProviderRef = "orderDateTimeProvider",
        modifyOnCreate = true)
public class OrderAuditConfiguration {

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }

    @Bean
    AuditorAware<String> orderAuditor() {
        // Fixed identity so the practice exercise has deterministic data.
        return () -> Optional.of("capstone-user");
    }

    @Bean
    DateTimeProvider orderDateTimeProvider(Clock orderClock) {
        return () -> Optional.of(orderClock.instant());
    }
}
```

A fixed identity is solely for the example. In an application with users, `AuditorAware<String>` must read the authenticated identity from a trusted context. Never take the modifier directly from a client-submitted field.

Background jobs can use a clearly defined system identity. Missing auditors require a consistent policy: reject the command, allow missing metadata, or assign a system identity in the right context. Never arbitrarily treat every unauthenticated request as a system job.

With the illustrative schema's `NOT NULL` columns, valid writes must supply an auditor. Returning `Optional.empty()` does not automatically supply a default identity.

### 6.2. Meaning of the Four Audit Fields

| Field | On creation | On update |
| --- | --- | --- |
| `createdBy` | Records creating auditor | Preserved |
| `createdAt` | Records creation timestamp | Preserved |
| `lastModifiedBy` | Populated in example because `modifyOnCreate = true` | Records modifying auditor |
| `lastModifiedAt` | Populated in example because `modifyOnCreate = true` | Records modification timestamp |

Distinguish "new vs. existing" from whether an ID field merely holds a value in all situations. Spring Data uses a newness-detection mechanism that may examine `version` or `Persistable` depending on model and store. The example uses `Long id` and `Long version` to follow standard JDBC mapping/versioning.

Do not let clients overwrite `createdBy` or `createdAt` on updates. Command DTOs should carry only fields callers are permitted to change; the service loads the current aggregate and invokes the command.

### 6.3. Auditing Is Not Full Change History

The four audit fields only tell you creation metadata and the most recent modification of the current state. They do not record every historical value, every state transition, or complete proof of an approval workflow.

If immutable history is required, design a history table, change log, or dedicated mechanism. Domain events likewise become durable history only when persisted intentionally.

The timestamp supplied by `DateTimeProvider` is when auditing runs. It is not a guarantee that the database committed at that exact instant. Two transactions can receive audit timestamps in one order yet commit in the opposite order.

## 7. Repository and Transactions at the Service Layer

```java
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {
}
```

Service defining transaction boundaries:

```java
import java.time.Clock;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    private final PurchaseOrderRepository orders;
    private final Clock clock;

    public OrderCommandService(
            PurchaseOrderRepository orders,
            Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public PurchaseOrder createDraft(String reference) {
        return orders.save(PurchaseOrder.draft(reference));
    }

    @Transactional
    public PurchaseOrder confirm(Long orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));

        order.confirm(clock);
        return orders.save(order);
    }
}
```

With JDBC, do not assume loading an object and mutating fields updates the database automatically via dirty checking. Calling `save` at the end is an explicit part of the persistence flow.

Always use the return value of `save` when you need the post-save state. Depending on mappings and callbacks, the returned instance may contain updated ID, version, or metadata.

In the example, the service is invoked through a Spring proxy using a transaction manager matching the JDBC datasource. Calling a `@Transactional` method from another method on the same instance (`self-invocation`) does not create a new transaction boundary under standard proxy mechanics.

### 7.1. Who Publishes Domain Events?

`registerEvent` only registers events inside the aggregate. When a supported repository method such as `save` or `saveAll` processes the aggregate, the repository infrastructure detects domain event hooks and publishes them via Spring's application event mechanism.

You can define hooks manually with `@DomainEvents` and `@AfterDomainEventPublication`; the example extends `AbstractAggregateRoot` to get registration and list clearing out of the box.

Keep these limits in mind:

- Mutating an object in memory does not publish events.
- Calling a domain method without `save` does not trigger the repository mechanism in this example.
- Custom SQL paths do not automatically read an aggregate's event list.
- Do not treat `deleteById` as a guarantee of publishing an aggregate's domain events; that method does not receive the aggregate carrying pending events.
- When writing custom repository implementations or other write methods, verify the actual event integration point.

Service-level transaction boundaries ensure events from `save` are published within the active business transaction. Do not guess interceptor ordering around isolated repository calls expecting listeners to automatically bind to an appropriate transaction.

### 7.2. Event Publication and Commit Are Two Distinct Moments

In this flow, the repository publishes `OrderConfirmed` before the service transaction finishes. A regular `@EventListener`, under default synchronous processing, can run right at that moment.

Therefore, receiving an application event does not prove the transaction committed. An exception in a subsequent step can still roll the transaction back.

To defer reactions until after a successful commit, use a transactional event listener with the appropriate phase.

## 8. Listener Recording Only After Commit

To observe exact execution timing, this lesson uses an in-memory recorder. It does not send emails or call a broker:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderCommitProbe {

    private final List<OrderConfirmed> observed =
            new CopyOnWriteArrayList<>();

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(OrderConfirmed event) {
        observed.add(event);
    }

    public List<OrderConfirmed> snapshot() {
        return List.copyOf(observed);
    }

    public void clear() {
        observed.clear();
    }
}
```

`OrderCommitProbe` is an observation tool for the lab exercise, not a store for business history. Its list is lost when the process stops.

In this synchronous imperative setup:

1. The aggregate registers the event.
2. The repository saves and publishes the event while the transaction is active.
3. Spring binds the transactional listener execution to that transaction.
4. Once the transaction commits successfully, `afterCommit` records the event.
5. On rollback, `afterCommit` does not run.

### 8.1. Distinguishing the Phases

| Phase | Timing and meaning |
| --- | --- |
| `BEFORE_COMMIT` | Runs before commit; transaction can still fail |
| `AFTER_COMMIT` | Runs after the transaction has committed successfully |
| `AFTER_ROLLBACK` | Runs after the transaction has rolled back |
| `AFTER_COMPLETION` | Runs after the transaction finishes regardless of outcome |

Never use `AFTER_COMPLETION` to infer the business operation succeeded. Nor should you treat a callback named "after save" as proof of commit: finishing a save step can still lie inside an unfinished transaction.

### 8.2. What If There Is No Transaction?

By default, `@TransactionalEventListener` does not process events published when no suitable transaction exists to bind to. The `fallbackExecution` attribute can change that behavior, but enabling it neither creates a new transaction nor provides "wait for commit" semantics for an event lacking a transaction.

Therefore, this lesson keeps the default and controls transaction boundaries at the service. When you see a domain event published yet the probe receives nothing, check the active transaction before altering listener configuration.

### 8.3. Audit Data in Events May Not Reflect Final Saved State

In the example, `OrderConfirmed` is constructed before `save`, so it does not copy `lastModifiedAt` updated by auditing during save. The event contains only data known when the domain method ran.

If consumers need post-save metadata, design an appropriate snapshot capture point. Do not attach a mutable entity inside the event "so the listener can read updated values when it runs"; that introduces hidden coupling to object lifecycles.

For an order loaded from the database during confirmation, the reference code was already normalized during draft creation. The example does not support changing the code simultaneously during confirmation. If adding that capability, normalize before snapshotting or redesign event data to avoid divergence between the event and persisted data.

## 9. Integration Testing: Observing Inside and After Transactions

The following tests require Spring Boot, Spring Data JDBC, a test datasource such as H2, the schema from section 4, and the beans presented above. They serve as reference code to implement in the practice project.

Crucially, **do not place `@Transactional` on the entire test class** in this example. Many transactional tests roll back by default at test end, preventing `AFTER_COMMIT` listeners from running or firing before assertions execute.

We use `TransactionTemplate` to know precisely when a transaction finishes, and a controllable `Clock` to avoid depending on host wall-clock time.

### 9.1. Test Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

final class MutableTestClock extends Clock {

    private Instant current;

    MutableTestClock(Instant initial) {
        this.current = initial;
    }

    void setInstant(Instant value) {
        this.current = value;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return Clock.fixed(current, zone);
    }

    @Override
    public Instant instant() {
        return current;
    }
}
```

This clock supports sequential tests. `withZone` returns a fixed snapshot; the test below uses only `instant()`. Do not use this as a shared mutable clock in production.

### 9.2. Successful Commit and Rollback

```java
import java.time.Instant;
import java.util.Locale;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(OrderLifecycleIntegrationTest.TestTimeConfiguration.class)
class OrderLifecycleIntegrationTest {

    private static final Instant T0 =
            Instant.parse("2026-01-10T08:00:00Z");
    private static final Instant T1 =
            Instant.parse("2026-01-10T09:00:00Z");

    @Autowired OrderCommandService commands;
    @Autowired PurchaseOrderRepository orders;
    @Autowired OrderCommitProbe probe;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired MutableTestClock clock;

    @BeforeEach
    void resetObservation() {
        clock.setInstant(T0);
        probe.clear();
    }

    @Test
    void confirmsOnlyAfterCommitAndPreservesCreationMetadata() {
        String raw = "  po-" + UUID.randomUUID() + "  ";
        PurchaseOrder draft = commands.createDraft(raw);
        Long id = draft.getId();

        assertThat(draft.getReference())
                .isEqualTo(raw.trim().toUpperCase(Locale.ROOT));
        assertThat(draft.getCreatedBy()).isEqualTo("capstone-user");
        assertThat(draft.getCreatedAt()).isEqualTo(T0);
        assertThat(draft.getLastModifiedAt()).isEqualTo(T0);
        assertThat(probe.snapshot()).isEmpty();

        clock.setInstant(T1);
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            commands.confirm(id);

            // save has returned, but the outer transaction has not committed yet.
            assertThat(probe.snapshot()).isEmpty();
        });

        PurchaseOrder saved = orders.findById(id).orElseThrow();

        assertThat(saved.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
        assertThat(saved.getCreatedBy()).isEqualTo("capstone-user");
        assertThat(saved.getCreatedAt()).isEqualTo(T0);
        assertThat(saved.getLastModifiedBy()).isEqualTo("capstone-user");
        assertThat(saved.getLastModifiedAt()).isEqualTo(T1);
        assertThat(saved.getVersion()).isNotEqualTo(draft.getVersion());

        assertThat(probe.snapshot()).hasSize(1);
        OrderConfirmed event = probe.snapshot().get(0);
        assertThat(event.eventId()).isNotNull();
        assertThat(event.orderId()).isEqualTo(id);
        assertThat(event.reference()).isEqualTo(saved.getReference());
        assertThat(event.occurredAt()).isEqualTo(T1);
    }

    @Test
    void rollbackKeepsDraftAndDoesNotNotifyAfterCommit() {
        PurchaseOrder draft =
                commands.createDraft("po-" + UUID.randomUUID());
        Long id = draft.getId();
        Long originalVersion = draft.getVersion();

        clock.setInstant(T1);
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            commands.confirm(id);
            assertThat(probe.snapshot()).isEmpty();
            status.setRollbackOnly();
        });

        PurchaseOrder reloaded = orders.findById(id).orElseThrow();

        assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.DRAFT);
        assertThat(reloaded.getVersion()).isEqualTo(originalVersion);
        assertThat(reloaded.getCreatedAt()).isEqualTo(T0);
        assertThat(reloaded.getLastModifiedAt()).isEqualTo(T0);
        assertThat(probe.snapshot()).isEmpty();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestTimeConfiguration {

        @Bean
        @Primary
        MutableTestClock controlledClock() {
            return new MutableTestClock(T0);
        }
    }
}
```

`commands.createDraft` runs through the proxy and finishes the draft-creation transaction before confirmation begins. Inside `TransactionTemplate`, `confirm` joins the active transaction per default propagation. Only after the block completes normally do we inspect post-commit results.

Two clock beans exist in the test, and `@Primary` selects the controllable clock for `Clock` injections. This practice context assumes a single matching transaction manager; multi-datasource projects must select the right manager explicitly rather than relying on ambiguous injection.

Do not inspect stale Java objects to determine whether a rollback succeeded. The test reloads data from the repository after the transaction to observe actual database state.

### 9.3. Cases to Add When Extending the Exercise

| Case | Outcome to verify |
| --- | --- |
| Whitespace-only reference code | Save fails, no valid row created |
| Two codes differing before normalization but matching after | Unique constraint detects collision |
| Second confirmation | Domain rejects, no second confirmation event emitted |
| Two transactions confirming the same version concurrently | Optimistic locking prevents stale-version update |
| Auditor changes between creation and update | Preserves creator, updates modifier |
| Direct SQL write | Does not automatically run repository callbacks and auditing |
| Publishing events outside a transaction | Default listener does not run |
| Listener fails after commit | Business data remains committed |
| Process restart | Probe data is gone; must not be treated as durable history |

Do not use `sleep` to wait for listeners in this synchronous setup. Control transaction boundaries instead. If deliberately switching to async, tests must use bounded waiting mechanisms suited to that model.

## 10. Rollback Does Not Rewind Java Objects

An easily overlooked detail: transactions manage resources like database connections, not rewind every field of Java objects in memory.

In the confirm-then-rollback flow:

- The database returns to draft status.
- The in-memory instance may still hold `CONFIRMED` status.
- The domain event list may already have been cleared after publication.
- The `AFTER_COMMIT` listener is not invoked because the transaction rolled back.

`@AfterDomainEventPublication` refers to event publication, not commit. Never use that hook to mark an external message as "successfully delivered".

If retrying after rollback, start a new transaction, reload the aggregate, and re-execute the command against current state. Never re-save the stale in-memory instance assuming the database will re-sync everything or that the event list will magically reappear.

Retries must also separate retryable errors—such as transient conflicts—from business errors—such as an order already confirmed. Retries must never turn an invalid command into duplicate side effects.

## 11. Post-Commit Failures and Operational Limits

### 11.1. Listener Failure Does Not Undo Commit

Suppose after commit, a listener calls a notification service that is down. The data transaction has already finished; an exception in the listener cannot revert the order back to draft.

How that exception is logged or surfaced to callers depends on the specific execution path and configuration. Do not design APIs assuming "if a listener fails, all prior changes roll back automatically".

This also affects client retries. If a client receives an error at the response boundary and resends the command, the order may already be confirmed. The system must define idempotent behavior for repeated commands and provide a way to query current outcomes.

### 11.2. Writing to the Database Inside `AFTER_COMMIT`

When a post-commit callback executes, some transaction resources may still remain bound to the thread until cleanup finishes. Do not rely on "still seeing a connection" to assume a new write command will commit as a fresh transaction.

If a post-commit task must perform an independent database write, one option is calling a separate bean method annotated with `@Transactional(propagation = Propagation.REQUIRES_NEW)` through a Spring proxy using the right transaction manager.

That is an independent transaction:

- Its success or failure does not alter the prior commit.
- It can fail after the order was already confirmed.
- It cannot close the crash window if the process stops between order commit and the follow-up write.

Therefore, writing an outbox record inside `AFTER_COMMIT` in a new transaction does not achieve atomicity with the preceding order update.

### 11.3. Async Changes Only Execution Mode

Adding `@Async` can offload work to an executor when properly configured. It does not automatically supply an event store, durable retries, global ordering, or deduplication.

Transaction context and thread-local data do not automatically transfer to worker threads. Events should carry the needed data instead of having listeners read the auditor from an ended request or security context.

Do not assume listener registration order determines completion order for async tasks. If ordering is required by business rules, design a dedicated ordering mechanism.

### 11.4. Gap When the Process Stops

A possible timeline:

```text
T1: update order
T2: database commit succeeds
T3: process stops before listener sends notification
T4: application restarts
```

The database holds the confirmed order, while the in-memory application event is gone. In-process post-commit listeners do not replay events automatically after restart.

This is why you must distinguish "run after commit if the process stays alive" from "event must eventually be delivered".

## 12. Upgrading the Practice with a Transactional Outbox

If business requirements demand reliable message delivery, persist the intent to publish the event inside the same transaction that updates the aggregate.

Simple model:

```text
Business transaction using the same database and transaction manager:
    UPDATE purchase_order ...
    INSERT INTO order_outbox(event_id, aggregate_id, payload, ...)
    COMMIT

Dispatcher:
    read unprocessed outbox messages
    deliver to destination
    mark or update processing status
    retry on failure

Consumer:
    receive message
    check if event_id was already processed
    apply business side effect idempotently
```

The crucial property is that the outbox row is written in the **same data transaction** as the order update. Both operations succeed or roll back together within that transaction. Writing to two databases with two separate local transactions does not automatically have this property.

Outbox rows can be created directly in the application service or via a synchronous event handler designed to stay inside the transaction. If using a listener to write the outbox, verify the exact phase, transaction manager, and rollback path. Never move outbox writing to `AFTER_COMMIT` and consider it atomic with business data.

An outbox typically needs these fields:

| Field | Role |
| --- | --- |
| `event_id` | Stable message identifier across retries |
| `aggregate_id` | Related business entity |
| `event_type` | Event type and deserialization contract |
| `payload` | Data snapshot to deliver |
| `occurred_at` | Business event timestamp |
| Status/attempts/next retry | Delivery tracking |

The dispatcher might deliver successfully and crash before marking the row as sent. Upon restart, it resends the same event. Real designs must therefore tolerate duplicate delivery and enforce idempotency rather than adding a `sent` flag and claiming exactly-once delivery.

For consumers owning their own data, recording processed `event_id` values and applying consumer state changes should be coordinated atomically whenever possible. For external side effects like emails or payments, check the target system's idempotency support.

In an outbox setup, a post-commit listener can still wake the dispatcher immediately to reduce latency. Periodic outbox polling remains the recovery mechanism if wake-up signals are lost.

## 13. Reading Results and Diagnosing by Symptom

| Symptom | What to check |
| --- | --- |
| Callback does not run | Right store interface, bean registered, operation passes through repository pipeline |
| Callback runs unexpectedly often | Self-calling `save` inside callback or saving aggregate repeatedly in the same flow |
| Audit fields always null | Auditing enabled for the right store, fields mappable, provider returns values |
| Creator overwritten on update | Accepting audit fields from client, reconstructing aggregate wrongly, or faulty newness detection |
| Audit timestamp and event timestamp differ | Captured at different times with different meanings; check clocks and snapshot timing |
| Event registered but not published | Called a repository method integrated with domain events |
| Event published but probe empty | Active transaction exists, did not roll back, and already finished |
| Listener runs despite later rollback | Used regular `@EventListener` or a pre-commit phase |
| Database rolled back yet object remains `CONFIRMED` | Inspecting in-memory object instead of reloading data |
| Side table lacks record after listener | Check new transaction boundaries and post-commit errors; do not rely on thread-bound resources |
| Notifications lost after restart | Application events lack durable storage; consider an outbox |
| Duplicate notifications received | Check retries, event identity, and consumer idempotency |

When diagnosing, log `orderId`, `eventId`, event type, and processing phase. Never count callback invocations as committed transactions. Never treat listener call counts as proof that an external system completed its business side effect.

## 14. Adapting for Reactive and Other Modules

When adapting this exercise to MongoDB or JPA, keep the separation of responsibilities while swapping callback and auditing integration points to match the store. For instance, JPA has its own lifecycle and auditing listeners; calling domain methods must still align with repository event publication points.

For R2DBC or reactive pipelines:

- Use appropriate reactive callbacks and reactive auditors.
- Never call `block()` just to reuse an imperative callback.
- Reactive pipeline transaction context differs from the thread-bound transaction model of the JDBC example.
- Routing events to transactional listeners must use supported reactive mechanisms and proper context propagation.

Returning a reactive type from a method does not automatically turn imperative code snippets into reactive code. Likewise, callbacks sharing similar conceptual names do not imply identical signatures or execution timing.

## 15. Practice Completion Criteria

When implementing this exercise in a project, verify the following behaviors:

1. Saving a draft normalizes the reference code and populates creation metadata.
2. Confirming an order updates status, version, and modification metadata.
3. Creation metadata remains unchanged after updates.
4. While the transaction is open, the post-commit probe has not recorded the event yet.
5. After commit, the probe records exactly one event for a valid state transition in the test scenario.
6. After rollback, the database remains in draft state and the probe holds no confirmation event.
7. Re-confirming an already confirmed order is rejected by domain rules.
8. Explicit explanations cover post-commit errors, process crashes, and duplicate delivery.
9. If durable delivery is required, the outbox row is written in the business transaction and the dispatcher has retry handling.
10. Every callback/auditing integration point is chosen for the actual store rather than inferred solely from Commons abstractions.

Through this exercise, the repository becomes part of a clearly bounded business flow: callbacks prepare data, auditing adds metadata, the aggregate registers events, and transactions decide persistence outcomes. Post-commit listeners react to committed outcomes; long-term delivery reliability must be designed with durable storage and duplicate-handling logic.
