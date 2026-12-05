# Callback, auditing, or events not firing on the current operation

## Goals and scope

A successful data operation does not mean every callback, auditing field, and event listener must run. These mechanisms trigger at different points and do not cover every write path.

For example:

- Direct updates via a query do not necessarily pass through each entity's lifecycle.
- Creating a reactive publisher does not mean the operation has executed.
- JPA dirty checking can write changes without going through a repository `save` call.
- A published domain event does not mean the transaction has committed.
- An `AFTER_COMMIT` listener will not run if the test transaction rolls back.

Within the scope of Spring Data Commons, this lesson helps you identify the expected mechanism, trace the actual execution path, and fix the exact missing link.

The JPA and MongoDB examples illustrate separate integrations. Do not apply callback names or behaviors from one module to every store.

## 1. Distinguish mechanisms before diagnosing

| Mechanism | Primary integration point | Examples |
|---|---|---|
| Store-specific entity callback | Mapping/save pipeline provided by the module | `BeforeConvertCallback` in MongoDB |
| JPA entity listener | JPA provider entity lifecycle | `PrePersist`, `PreUpdate` |
| Auditing | Metadata-population infrastructure per store integration | `CreatedDate`, `LastModifiedBy` |
| Mapping event | Lifecycle event emitted by the module on supported operation paths | `BeforeConvertEvent` in MongoDB |
| Aggregate domain event | Business event supplied by the aggregate via supported repository mechanisms | `DomainEvents` |
| Application event listener | Receives events from Spring `ApplicationEventPublisher` | `EventListener` |
| Transactional event listener | Receives and handles events per transaction phase | `TransactionalEventListener` |

A custom method named `onBeforeSave` does not automatically become a callback. It must implement the right interface or be registered through the mechanism the module actually invokes.

Similarly, a field named `createdAt` does not automatically receive auditing, and an event class is not automatically published just because a listener accepts it.

## 2. Four questions to determine the actual execution path

Before adding annotations, answer:

1. **Who invokes the operation?** A Spring repository proxy, configured template, `EntityManager`, or direct driver?
2. **What operation is it?** Saving an entity, conditional direct update, bulk update, delete by ID, or dirty checking?
3. **Which mechanism is expected?** `EntityCallback`, JPA listener, auditing, or domain event?
4. **When is observation happening?** Before subscription, after `save`, after `flush`, or after `commit`?

A conceptual write path might be:

```text
Repository proxy
    |
Store module infrastructure
    |
Mapping / callback / auditing per supported operation
    |
Driver or provider
    |
Flush / operation completion / commit per transaction model
```

Aggregate domain events and application listeners have their own trigger paths. Do not collapse every mechanism into one chain of "once `save` finishes, everything runs."

## 3. Operation matrix: what must not be assumed automatically?

| Operation | What to check |
|---|---|
| Repository `save(entity)` | Which callbacks does the module have, is auditing enabled, what events does the aggregate hold? |
| Template `save(entity)` | How are template callbacks/mapping events configured; do not equate with repository domain events |
| JPA mutating a managed entity then flushing | JPA lifecycle may run; there is no automatic repository call publishing domain events |
| Direct query update | Does it materialize each entity, or bypass per-entity listeners or auditing? |
| Direct driver/SQL | Does the write path pass through the expected Spring Data infrastructure? |
| `deleteById(id)` | Is there an aggregate instance to read domain events from? |
| Reactive `save` returning a publisher | Has an actual subscription occurred and were errors observed? |
| `AFTER_COMMIT` listener | Was the event published inside a suitable transaction and did the transaction commit? |

This table is for asking the right questions. Detailed behavior of callbacks, bulk operations, and mapping events must follow the specific module and operation.

Do not conclude either that "every template operation skips callbacks" or that "every repository method publishes the same events." Both generalizations are too broad.

## 4. Store-specific callbacks must register with the right infrastructure

For example, MongoDB has `BeforeConvertCallback`. A callback normalizing email for an immutable document might look like:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public record CustomerDocument(
        @Id String id,
        String email,
        String normalizedEmail) {
}
```

```java
import java.util.Locale;

import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class NormalizeCustomerEmail
        implements BeforeConvertCallback<CustomerDocument> {

    @Override
    public CustomerDocument onBeforeConvert(
            CustomerDocument entity,
            String collection) {

        String normalized = entity.email() == null
                ? null
                : entity.email().strip()
                        .toLowerCase(Locale.ROOT);

        return new CustomerDocument(
                entity.id(),
                entity.email(),
                normalized);
    }
}
```

This example assumes the application has MongoDB infrastructure and callback bean registration wired to the template executing the operation.

Items to check when a callback does not run:

- Is the bean inside component scan?
- Does the callback's generic type match the actual object?
- Which template is the repository using?
- Does that template receive the appropriate `EntityCallbacks` registry?
- Does the test use a real context or merely mock the repository?
- Does the operation pass through entity conversion or send a direct update command?

A template instantiated manually via its constructor in custom code does not automatically contain all components that an infrastructure-configured template bean has.

### Immutable entities must use the callback result

The callback above returns a new object. Pipelines supporting callbacks must continue with that returned object.

Application code should also use the instance returned by `save` when it still needs the persisted state. Do not inspect only the input object and conclude the callback failed to run simply because an immutable object is not mutated in place.

Do not call callbacks manually across multiple services as a default patch. That easily leads to duplicate runs or missed write paths; fix the pipeline wiring first.

## 5. Imperative and reactive callbacks are different contracts

An imperative callback is not automatically applied as a reactive callback on every write path.

For example, MongoDB has corresponding reactive interfaces such as `ReactiveBeforeConvertCallback`. When using `ReactiveMongoTemplate` or a reactive repository, register the callback type belonging to that pipeline.

Also distinguish constructing work from executing it:

```java
Mono<CustomerDocument> result =
        customers.save(document);
```

At the moment only the publisher is created, the application cannot conclude that data was saved or callbacks executed.

In a reactive service, keep the work inside the pipeline that the framework or caller will subscribe to:

```java
public Mono<CustomerDocument> create(
        CustomerDocument document) {

    return customers.save(document)
            .doOnNext(saved ->
                    log.info("Saved customer {}", saved.id()));
}
```

The snippet assumes the reactive repository and logger are injected or declared.

Do not call `subscribe` manually inside the service just to force callbacks to run and then return a different publisher. Doing so can detach work from the request lifecycle, cancellation, and intended transaction.

If a reactive callback returns an error publisher, observe the error upon subscription. Do not misinterpret a swallowed or unobserved error as the callback "not being invoked."

For user metadata, reactive context and imperative `ThreadLocal` are also not automatically equivalent. An auditor reading the wrong context source may fail to find an identity even while `save` is executing.

## 6. Auditing requires multiple conditions to hold together

An auditing field is populated only when auditing integration actually participates in the write path.

Conditions typically worth checking:

- Correct annotation on a mapped property.
- Module auditing infrastructure enabled.
- Auditing listener or callback wired properly.
- Appropriate `AuditorAware` or `ReactiveAuditorAware`.
- Appropriate `DateTimeProvider` and temporal data type.
- Entity recognized as new vs. existing under the store's mechanism.
- Does the active operation pass through the auditing hook?

Do not assume missing `CreatedBy` means all auditing failed to run. Temporal fields may be populated while `AuditorAware` returns `Optional.empty()`.

Conversely, an object that already received `createdAt` from a constructor does not prove auditing is active.

### Creation and modification are not the same case

`CreatedDate` and `CreatedBy` capture creation info. `LastModifiedDate` and `LastModifiedBy` capture modification info according to configuration.

Modification metadata may be populated upon initial creation if the configuration treats creation as a modification as well. Do not write assertions claiming `createdAt` and `modifiedAt` must always differ.

With application-assigned IDs, versions, or `Persistable`, check the store's new-state detection mechanism. Do not merely see a non-null ID and assume every module treats it identically.

## 7. Fully wired JPA auditing example

In JPA, `AuditingEntityListener` integrates with the JPA entity lifecycle. It is not MongoDB's `BeforeConvertCallback`.

Illustrative entity:

```java
import java.time.Instant;

import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@Table(name = "audited_customer")
@EntityListeners(AuditingEntityListener.class)
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String modifiedBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant modifiedAt;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public void rename(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getModifiedAt() {
        return modifiedAt;
    }
}
```

Illustrative configuration:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(
        auditorAwareRef = "currentAuditor",
        dateTimeProviderRef = "auditTimeProvider")
public class JpaAuditConfiguration {

    @Bean
    public AuditorAware<String> currentAuditor() {
        return () -> Optional.of("system");
    }

    @Bean
    public Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    public DateTimeProvider auditTimeProvider(
            Clock auditClock) {

        return () -> Optional.of(Instant.now(auditClock));
    }
}
```

The fixed `"system"` auditor is solely to make the example self-contained. Real applications need a policy to obtain the user or appropriate system task identity; do not silently default to `"system"` whenever user context is missing.

The example also assumes the application already has JPA infrastructure, required auditing components on the classpath, entity scan, and matching schema.

If using MongoDB or R2DBC, enable auditing and use that module's corresponding integration point. Do not copy `EnableJpaAuditing` to a non-JPA pipeline.

## 8. Save, flush, and bulk updates in JPA

### Entity lifecycle is not identical to a `save` call

A JPA-managed entity can be updated via dirty checking:

```java
@Transactional
public void rename(Long id, String name) {
    Customer customer = customers.findById(id)
            .orElseThrow();

    customer.rename(name);
}
```

When the provider flushes changes, JPA update callbacks can execute. A repository `save` statement at that exact line is not required for JPA to persist the change.

Conversely, calling `save` with an object that has no changes to persist does not guarantee an identical SQL `UPDATE` and `PreUpdate` call in every situation.

JPA callback timing also depends on persist, merge, dirty checking, and flush. Observe after the appropriate execution point.

### Bulk updates follow a different path

Direct JPA query example:

```java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Modifying
@Query("""
        update Customer c
        set c.name = :name
        where c.id = :id
        """)
int renameDirectly(
        @Param("id") Long id,
        @Param("name") String name);
```

This is a method declaration inside a suitable JPA repository; calling it requires an appropriate transaction boundary.

Bulk updates do not pass through the same per-entity update lifecycle as mutating a managed entity and flushing. Therefore, do not assume `AuditingEntityListener` will automatically set `modifiedAt` for each record along this path.

If choosing a direct update path, the application must decide:

- Whether to set required audit fields inside the statement itself.
- Which policy supplies the auditor and timestamp.
- Whether bypassing per-entity callbacks is acceptable.
- How to synchronize or refresh the persistence context.

Adding `@Modifying` alone does not make auditing run automatically. That annotation controls JPA write-query execution.

If the database has triggers, triggers may fire according to database rules. That is a different mechanism from Spring Data auditing and must be distinguished when inspecting results.

## 9. Direct updates in document stores must also be examined separately

For example, a conditional update command may carry only:

```text
Condition:
    _id = customerId

Change:
    set name = newName
```

If the operation does not construct and convert a full `CustomerDocument`, do not assume `BeforeConvertCallback<CustomerDocument>` will run as it does when saving a document.

Likewise, bulk paths, query-based updates, or direct driver calls can vary in callback/auditing support depending on module and version.

How to diagnose:

1. Record the exact template or driver method invoked.
2. Identify which object enters the pipeline.
3. Check whether the operation materializes the entity.
4. Identify which callbacks that operation supports.
5. Inspect where audit metadata is populated.

If `normalizedEmail` is a required invariant, putting it only inside a save callback is insufficient when the application also allows updating email via a callback-bypassing path.

You may need to consolidate write paths, update related fields together atomically, or enforce rules at a layer guaranteed to cover all required paths.

Do not fix this by adding random listeners until one write path happens to update the right data.

## 10. Domain events must be provided by the aggregate and published

Spring Data Commons provides `DomainEvents` and `AfterDomainEventPublication` for retrieving events held by an aggregate.

JPA example illustrating an existing order:

```java
public record OrderConfirmed(Long orderId) {
}
```

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Transient;

import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;

@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    private String status;

    @Transient
    private final List<Object> pendingEvents =
            new ArrayList<>();

    protected PurchaseOrder() {
    }

    public void confirm() {
        status = "CONFIRMED";
        pendingEvents.add(new OrderConfirmed(id));
    }

    @DomainEvents
    public Collection<Object> domainEvents() {
        return List.copyOf(pendingEvents);
    }

    @AfterDomainEventPublication
    public void clearDomainEvents() {
        pendingEvents.clear();
    }
}
```

The example assumes `confirm` is called on an aggregate that already has a valid ID. For newly created aggregates, design event IDs and aggregate IDs around when they are actually available.

Points to understand:

- `DomainEvents` does not generate business events automatically.
- The `confirm` method adds the event to the list.
- Supported repository mechanisms retrieve events from the aggregate.
- `AfterDomainEventPublication` cleans up events after publication under that mechanism.
- The cleanup annotation does not mean the transaction has committed.

If `pendingEvents` is empty, listeners have no event to receive even when publishing is configured properly.

## 11. Repository calls and dirty checking differ for domain events

With a repository supporting publication from aggregates:

```java
@Transactional
public void confirm(Long orderId) {
    PurchaseOrder order = orders.findById(orderId)
            .orElseThrow();

    order.confirm();

    orders.save(order);
}
```

This snippet assumes `orders` is a real repository created by appropriate infrastructure, not a mock or custom implementation bypassing publication.

In JPA, a `save` call might not be strictly necessary for dirty checking a managed entity. However, it plays a distinct role when the application relies on a repository invocation to publish domain events.

If you omit `save` and only wait for flush, the entity state may be persisted, yet there is no corresponding repository invocation to read `DomainEvents` from the aggregate.

Similarly:

- Template `save` does not automatically mean `DomainEvents` publication via a repository proxy.
- Native updates do not supply an aggregate instance holding `pendingEvents`.
- Direct driver calls do not automatically participate in this mechanism.
- `deleteById` receiving only an ID does not carry the same aggregate data as `delete(entity)`.

Within repository domain events, do not expect `deleteById` to automatically load the aggregate and read its events. If business logic requires a deletion event, choose a business flow with the aggregate or an explicit recording mechanism.

`saveAll` and `delete` variants must be checked per specific method and module. Do not generalize that every bulk method named `save` or `delete` behaves identically.

### Event cleanup is not a durable queue

In-memory `pendingEvents` and `AfterDomainEventPublication` do not create a durable message queue.

If you need to notify external systems after commit with crash recovery, design a mechanism such as an outbox and idempotent consumers.

An event published in-process does not by itself guarantee at-least-once or exactly-once delivery to an external system.

## 12. `EventListener` and `TransactionalEventListener` observe different moments

Standard listener:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @EventListener
    public void on(OrderConfirmed event) {
        // Handle according to the application's application-event mechanism.
    }
}
```

Application events in standard configurations may be processed synchronously, though an application can configure an asynchronous multicaster or listener. Do not assume every listener runs on the same thread and in the same context.

Commit-scoped listener:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class CommittedOrderListener {

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT,
            fallbackExecution = false)
    public void on(OrderConfirmed event) {
        // React once the matching transaction has committed.
    }
}
```

Conditions to check:

- Was the event published?
- Is the listener a Spring bean?
- Does the event type match?
- Was the event published inside an active compatible transaction?
- Did the transaction reach the requested phase?

With `fallbackExecution` set to `false`, having no active transaction can prevent the listener from executing. That is contract-compliant behavior, not necessarily a bean registration failure.

If the transaction rolls back, an `AFTER_COMMIT` listener is not expected to run as if the transaction succeeded.

### After commit does not mean subsequent writes commit automatically

Do not assume new data writes inside an `AFTER_COMMIT` listener automatically belong to a new active transaction. If the listener needs to write, design an explicit transaction boundary or hand off work to a process with durable state tracking.

Likewise, an in-memory post-commit callback does not replace durable delivery mechanisms when processes can crash.

## 13. Test transactions can prevent listeners from running

An integration test often wraps execution in an outer transaction that rolls back at the end.

In that case:

```text
Test starts transaction
    |
Service publishes OrderConfirmed
    |
AFTER_COMMIT listener waits for commit
    |
Test ends with rollback
    |
No AFTER_COMMIT for a successful commit
```

If an assertion expects the `AFTER_COMMIT` listener to have run immediately after `save`, the test is checking the wrong point in time.

To test a real commit, control transaction boundaries using the test environment's mechanisms, such as `TestTransaction` where appropriate or invoking the service outside an outer test transaction.

That also changes cleanup: committed data is not automatically removed by an outer rollback.

Separate tests should verify:

| Test | Expectation |
|---|---|
| Event registered on aggregate | Pending events contain the right payload |
| Repository publication | Application listener receives the event as configured |
| Transaction commit | `AFTER_COMMIT` listener executes |
| Transaction rollback | `AFTER_COMMIT` listener does not execute |
| No transaction, `fallbackExecution = false` | Do not expect the listener to run |
| Unsubscribed reactive operation | Do not conclude save and callbacks completed |

For asynchronous listeners, use bounded condition-based waiting. Do not use a fixed sleep and treat every slow run as a non-firing listener.

## 14. Verify auditing with real persisted data, not just the input object

Repository example:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

Illustrative test:

```java
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("repository-test")
@Transactional
class CustomerAuditingTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    EntityManager entityManager;

    @Test
    void auditMetadataIsPersistedOnCreation() {
        Customer saved = customers.save(
                new Customer("Example"));

        entityManager.flush();
        Long id = saved.getId();
        entityManager.clear();

        Customer loaded = customers.findById(id)
                .orElseThrow();

        assertThat(loaded.getCreatedAt()).isNotNull();
        assertThat(loaded.getCreatedBy()).isEqualTo("system");
    }
}
```

Test assumptions:

- The `repository-test` profile points to an isolated test database.
- `JpaAuditConfiguration` is loaded into the context.
- Entity and repository scanning are configured properly.
- The sample auditor returns `"system"` as shown in the configuration.

Flushing and then clearing verifies re-loaded data rather than inspecting only a managed in-memory object.

To verify `modifiedAt` changes accurately, use a controllable time source. Do not rely on `sleep` or assume two closely spaced calls always yield distinct timestamps after hitting the database.

Also test direct update paths if the application uses them. A passing `save` test does not prove auditing covers every operation.

## 15. Bean registration, generic types, and execution order

If the operation path is right yet the callback still does not run, check registration:

- Is the callback or listener instantiated as a bean in the active context?
- Does it lie outside scan scope or only exist under another profile?
- Does the generic type match the actual domain?
- Are there multiple templates or multiple application contexts?
- Did application code `new` an object bypassing intended infrastructure?
- Did a test replace the real bean with a mock?

For `EntityCallback` types supporting ordering, configure order via the module's mechanism. Do not assume callbacks run in file declaration order.

JPA entity listeners, mapping events, and `EntityCallback` do not form one unified list sorted by a single `Order` annotation.

If one step returns a new object while a subsequent step keeps using the old object, trace how the pipeline passes results. If multiple callbacks edit the same field, decide which one owns the final value.

Do not add more listeners to work around an unclear ordering contract.

## 16. Observe to know what "did not run" actually means

Useful observability should capture:

- The operation type executed.
- The repository or template involved.
- The domain type.
- The callback or event stage name.
- Event ID or correlation ID where available.
- Whether a transaction is active under the active mechanism.
- Pipeline completion outcome or error.

Distinguish at least these scenarios:

```text
A. Callback is not registered.
B. Callback is registered, but the operation bypasses that point.
C. Callback ran, yet returned a new object.
D. Callback ran, yet the auditor had no value.
E. Callback or listener ran and threw an error.
F. Event was published, yet the transaction did not commit.
G. Reactive work was never subscribed to.
H. Data was written, yet read back from a stale source.
```

A missed breakpoint or an unchanged field at one observation moment is not enough to separate these cases.

If an error occurs inside a reactive callback or listener, preserve the cause chain and error signal. Do not swallow exceptions and return success, because that turns an execution failure into a much harder symptom to diagnose.

## 17. Common incorrect fixes

| Approach | Issue |
|---|---|
| Adding `CreatedDate` without enabling auditing | Metadata-population infrastructure is not wired |
| Using a MongoDB callback for JPA | Wrong integration point |
| Using imperative callbacks for all reactive pipelines | Not guaranteed to be called under reactive contracts |
| Calling `subscribe` manually in a service | Can detach work lifecycle and transaction |
| Expecting bulk updates to trigger per-entity listeners | Different execution path from saving entities |
| Expecting dirty checking to publish `DomainEvents` | May lack a repository invocation reading events |
| Expecting `deleteById` to read events from the aggregate | Only receives an ID, no aggregate instance holding events |
| Treating `AfterDomainEventPublication` as post-commit | Confuses publication with transaction completion |
| Testing `AFTER_COMMIT` inside an always-rolled-back transaction | No successful commit triggers the phase |
| Inspecting only the immutable input object | May overlook the new instance returned by callback/`save` |
| Using in-memory events as a durable queue | No recovery guarantee after process crash |
| Returning `"system"` when auditor is empty without a policy | May mask lost user context |

Fixes must match the verified cause: register the right bean, use the right pipeline, change the write path, or redesign event and transaction contracts.

## 18. Diagnostic workflow and practice exercises

You can investigate in this sequence:

1. Record the actual operation and store module.
2. Identify the exact expected mechanism.
3. Confirm infrastructure and beans are registered.
4. Confirm domain/generic types match.
5. Check whether the operation passes through that lifecycle.
6. For reactive, confirm subscription and completion outcome.
7. For JPA, inspect flush and managed state.
8. For domain events, verify the aggregate holds events and the repository has a publication path.
9. For transactional listeners, verify phase and commit.
10. Re-read data from the proper source after the relevant boundary.

Practice exercises:

- Create a JPA entity with auditing and verify saving then re-reading.
- Compare mutating a managed entity with a direct update query.
- Create a MongoDB callback in an isolated MongoDB setup and compare saving a document with a query update.
- Create an aggregate with `DomainEvents` and compare repository `save` against dirty checking alone.
- Test regular listeners and `AFTER_COMMIT` listeners across commit, rollback, and no-transaction scenarios.
- With a reactive repository, compare publisher creation time against pipeline execution time.

Each experiment should document the trigger point, observed data, and conditions under which the mechanism is not expected to run.

## 19. Things to master

Callbacks, auditing, and events belong to distinct contracts. They execute only when the right bean, pipeline, operation, and lifecycle moment align.

A direct write, a dirty-checked entity, or an unsubscribed reactive publisher cannot be interpreted the same way as a `save` call through a fully configured repository.

When diagnosing, trace the operation path and transaction boundaries. Distinguishing registered, invoked, completed, published, and committed points directly to the root cause instead of guessing with extra annotations.
