# Execution Order, Listener Errors, and Impact on Data Operations

In a Spring Data KeyValue application, saving, updating, or deleting an entity can trigger additional work such as writing audit logs, sending notifications, or updating a read model. Spring Application Events let you decouple those reactions from the service executing the data operation. However, event publishing order and how listeners handle errors can directly affect the outcome observed by the caller.

The essential point is that events do not create transactions for key-value operations. With synchronous listeners, a pre-write error can prevent the write command from being called; a post-write listener error can cause the caller to receive an exception even though the data has already changed. With asynchronous listeners, errors typically happen outside the original call flow and cannot roll back an already completed operation.

## 1. Lifecycle of a Data Operation

An entity save use case can be organized into three phases:

1. **Before**: check preconditions, prepare data, or record intent to perform the operation.
2. **Operation**: invoke `KeyValueTemplate` or a repository to write/delete the entity via the adapter.
3. **After**: publish an event announcing that the operation completed and run post-processing reactions.

```mermaid
sequenceDiagram
    participant S as Service
    participant P as ApplicationEventPublisher
    participant L as Before listener
    participant T as KeyValueTemplate
    participant A as KeyValueAdapter
    participant H as After listener
    S->>P: publish PersonSavingEvent
    P->>L: invoke listener
    L-->>P: return
    S->>T: insert/update/delete
    T->>A: execute storage operation
    A-->>T: result
    T-->>S: return
    S->>P: publish PersonSavedEvent
    P->>H: invoke listener
    H-->>P: return
```

This is a sequence explicitly organized by the service layer using the example application events. It clearly illustrates the boundaries before and after the operation. Internal events emitted by Spring Data or a specific adapter (if any) are separate contracts depending on version and implementation; do not infer their event names or ordering solely from using `KeyValueTemplate`.

## 2. Creating Application Events for the Entity Lifecycle

You can use records to carry immutable data needed by listeners:

```java
public record PersonSavingEvent(
    String personId,
    String email
) {
}

public record PersonSavedEvent(
    String personId,
    String email
) {
}

public record PersonDeletingEvent(String personId) {
}

public record PersonDeletedEvent(String personId) {
}
```

These events are application-defined types. They are not default event names guaranteed by every KeyValue adapter. Include only the data listeners truly need; using IDs and immutable values prevents listeners from holding a mutable entity and observing state mutated later.

Entity used in the examples:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;
    private String name;
    private String email;

    protected Person() {
    }

    public Person(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() { return id; }
    public String getEmail() { return email; }
}
```

The service publishes events and invokes the template in an explicit order:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final KeyValueTemplate template;
    private final ApplicationEventPublisher events;

    public PersonService(
            KeyValueTemplate template,
            ApplicationEventPublisher events) {
        this.template = template;
        this.events = events;
    }

    public void create(Person person) {
        events.publishEvent(new PersonSavingEvent(
            person.getId(), person.getEmail()
        ));

        template.insert(person);

        events.publishEvent(new PersonSavedEvent(
            person.getId(), person.getEmail()
        ));
    }
}
```

Only if `PersonSavingEvent` publishes successfully does the service proceed to `template.insert`. Only after insert returns normally does the service publish `PersonSavedEvent`. Thus, `PersonSavedEvent` in this example means the insert call has returned—it does not assert that data was durably flushed to disk or replicated on the backend.

## 3. Synchronous Listeners and Execution Order

Listeners can be declared with `@EventListener`:

```java
import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
public class PersonAuditListener {

    @EventListener
    @Order(10)
    public void recordSaving(PersonSavingEvent event) {
        System.out.println("Preparing to save " + event.personId());
    }

    @EventListener
    @Order(10)
    public void recordSaved(PersonSavedEvent event) {
        System.out.println("Saved " + event.personId());
    }
}
```

Under Spring's default configuration, the event multicaster invokes listeners synchronously on the publishing thread. `publishEvent(...)` completes only after matching synchronous listeners have been invoked. Consequently, listeners are part of the execution path the caller waits on.

`@Order` defines the relative ordering among listeners receiving the same event: smaller order values have higher priority. If listener A must prepare data before listener B, assign explicit orders. Do not rely on bean initialization order or method declaration order in source code.

The ordering across phases in the example is determined by the service's publish calls:

```text
PersonSavingEvent
    -> synchronous listeners for this event
    -> template.insert(person)
    -> PersonSavedEvent
    -> synchronous listeners for this event
```

`@Order` orders listeners within a single dispatch; it does not reorder the service's `publishEvent` calls. If events are published asynchronously or the multicaster is configured with an executor, you cannot rely on listeners completing before the calling flow continues.

## 4. Errors in Pre-Write Listeners

Suppose a listener checks a policy before creating a Person:

```java
@Component
public class PersonPolicyListener {

    @EventListener
    public void validate(PersonSavingEvent event) {
        if (event.email().endsWith("@blocked.example")) {
            throw new IllegalArgumentException("Email domain is blocked");
        }
    }
}
```

Under the default synchronous listener configuration, if the listener throws an exception when handling `PersonSavingEvent`:

1. `publishEvent` does not complete normally.
2. The service flow exits the `publishEvent` call via the exception.
3. The subsequent `template.insert(person)` line is not executed.
4. `PersonSavedEvent` is not published either.

This allows a pre-operation listener to prevent the write command in that specific service flow. However, do not make event listeners the sole place enforcing critical validation if callers expect clear business errors. Data checks and core domain rules should be executed explicitly in the service/domain before publishing events or calling the adapter.

A pre-operation listener can also produce an external side effect before the main write command subsequently fails. That side effect is not automatically undone. For example, if a listener sends an alert email before insert and the adapter insert fails, the sent email still exists.

## 5. Errors in Post-Write Listeners

Consider this sequence:

```java
template.insert(person);
events.publishEvent(new PersonSavedEvent(person.getId(), person.getEmail()));
```

If insert succeeds but the `PersonSavedEvent` listener throws an exception, the observable state can be:

- The value has already been written to the store.
- `publishEvent` throws the exception back to the service/caller.
- The caller sees the request fail even though the data has changed.
- Caller retries may duplicate side effects or hit ID conflicts.

This is why storage errors must be distinguished from post-processing errors. An exception thrown by a service does not prove the save operation did not happen.

Post-operation listeners should be designed to be idempotent whenever possible. If handling notifications or updating another system, use an event ID or business key to identify and deduplicate repeated processing. Do not let a failing notification listener mislead the caller into assuming data was definitely not written.

## 6. Impact Table by Listener Position

| Error Location | Primary Data Operation | Typical Caller Outcome with Synchronous Listeners |
|---|---|---|
| Listener before insert/update/delete | Not yet called | Exception; subsequent template call is skipped |
| Adapter during insert/update/delete | Called but reported failure | Exception from operation; backend state depends on adapter contract |
| Listener after successful operation | Already returned successfully | Exception may propagate even though data already changed |
| Asynchronous listener | Primary operation may already be finished | Listener errors are detached from caller flow; async error handling is needed |

This table describes a service flow publishing before/after events as in the example. If the adapter or framework publishes events internally during an operation, check the exact publishing point to determine whether listeners run before or after mutation.

## 7. Asynchronous Events with `@Async`

If a listener performs slow work such as calling an external service or sending notifications, you can configure asynchronous handling:

```java
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class PersonNotificationListener {

    @Async
    @EventListener
    public void notifyAfterSave(PersonSavedEvent event) {
        // Call notification service or process slow task.
    }
}
```

The application must enable async processing, for instance with `@EnableAsync` on an appropriate configuration class. When a listener runs via an executor, `publishEvent` does not wait for the listener body to finish as it does for synchronous listeners. Therefore:

- Errors in async listeners are not thrown back to the original caller.
- You must configure and monitor `AsyncUncaughtExceptionHandler` or an error-handling mechanism suited to the method signature.
- There is no completion-order guarantee across async tasks if the executor allows parallel execution.
- Event payloads should be immutable and carry all necessary data; do not rely on a mutable entity that may be altered after publishing.

Async reduces request thread waiting time, but does not turn events into durable messages. If the process stops before the executor finishes, in-memory tasks may be lost.

## 8. Listeners and Transactions

Spring events and transactions are two separate mechanisms. A standard `@EventListener` does not guarantee that listener actions and key-value operations commit or roll back together.

With a backend that has a suitable transaction manager, `@TransactionalEventListener` can bind event handling to a transaction phase such as `AFTER_COMMIT`. However, this mechanism only works when an active transaction exists and the event is published within that transaction's scope. If no transaction is active, the listener will not be invoked by default unless `fallbackExecution` is enabled.

Do not assume an in-memory Map adapter automatically provides transactions just because the application can use Spring events. Map operations and listener side effects can still happen independently. If atomic guarantees between writing data and publishing messages are needed, use an appropriate backend/transactional messaging setup; an in-memory Map does not provide a durable outbox.

## 9. Applying to Insert, Update, and Delete

Operations can use dedicated event pairs to express intent clearly:

```java
public void update(Person person) {
    events.publishEvent(new PersonSavingEvent(
        person.getId(), person.getEmail()
    ));

    template.update(person);

    events.publishEvent(new PersonSavedEvent(
        person.getId(), person.getEmail()
    ));
}

public void delete(String personId) {
    events.publishEvent(new PersonDeletingEvent(personId));

    template.delete(personId, Person.class);

    events.publishEvent(new PersonDeletedEvent(personId));
}
```

Event names in the example describe the application's business domain. `PersonSavedEvent` can be used after insert or update if the application does not need to distinguish the two operations; if separate auditing is needed, define `PersonCreatedEvent` and `PersonUpdatedEvent`.

For delete, the pre-operation event can record delete intent; the post-operation event should be published only after the template returns normally. However, a delete method may return a result indicating whether an entry was deleted depending on the API called; the service should use that result to accurately determine post-processing event contents.

## 10. Designing Safe Listeners

A good listener should have a small scope of responsibility and predictable error behavior:

- **Keep listeners short:** avoid placing large queries or long network work inside synchronous request listeners.
- **Classify errors:** distinguish pre-operation validation errors, adapter errors, and post-processing errors.
- **Idempotency:** ensure repeated processing of the same event does not cause unintended duplicate side effects.
- **Immutable payloads:** pass IDs, timestamps, operation types, and required snapshot data instead of sharing mutable objects.
- **Observability:** log event ID, entity ID, operation, and errors for tracing.
- **Do not swallow errors arbitrarily:** if a listener catches an exception and only logs it, the caller may think the entire workflow succeeded. Only do this when it is an explicitly designed policy.
- **Bound retries:** retrying external tasks requires backoff and deduplication; retrying the entire request can repeat an already successful write.

## 11. Testing Listener Order and Errors

Test critical scenarios rather than merely asserting that a listener was invoked:

1. Before listener runs prior to the template operation.
2. When the before listener throws an exception, the subsequent template operation is not invoked in a synchronous flow.
3. When the adapter fails, the after event is not published in the described service sequence.
4. When the after listener fails, the caller receives the exception, and the already changed data state is verified.
5. Multiple listeners for the same event execute according to their declared `@Order`.
6. Async listeners have dedicated error observability and are not assumed to finish before the service returns.
7. Event payloads retain the exact data snapshot needed for processing.

Unit test example for publish and operation ordering:

```java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

class PersonServiceTest {

    @Test
    void publishesBeforeAndAfterAroundInsert() {
        KeyValueTemplate template = mock(KeyValueTemplate.class);
        ApplicationEventPublisher events = mock(ApplicationEventPublisher.class);
        PersonService service = new PersonService(template, events);
        Person person = new Person("p-101", "An", "an@example.test");

        service.create(person);

        InOrder order = inOrder(events, template);
        order.verify(events).publishEvent(new PersonSavingEvent(
            "p-101", "an@example.test"
        ));
        order.verify(template).insert(person);
        order.verify(events).publishEvent(new PersonSavedEvent(
            "p-101", "an@example.test"
        ));
    }
}
```

This example requires the corresponding Mockito imports (`mock`) and a `Person` entity/constructor matching the earlier section. This test verifies call order within the service; it does not test Spring's actual event dispatch mechanism or adapter behavior.

To test exceptions from synchronous listeners, use a Spring test context with real listeners and verify that the exception exits `publishEvent`. To test after-listener errors, separately verify that the template performed the operation before the event listener threw the exception.

## 12. Common Misconceptions

**Assuming all event listeners run after data is written.** The publishing site is determined by your code or the adapter. Before and after events have different meanings.

**Assuming listener errors always roll back data.** Synchronous listeners simply propagate exceptions in the call flow; they do not automatically undo completed mutations.

**Assuming `@Async` preserves synchronous ordering.** Async listeners can run in parallel and complete in a different order from publishing order.

**Assuming Spring events are durable messages.** Application events are an in-process mechanism by default; they are not automatically saved to a broker or recovered after restart.

**Using listeners for sole core validation.** Critical validation should be placed explicitly in the use case/domain for a clear error contract.

**Retrying the entire request when an after listener fails.** Data may already be written; retries require idempotency or state checks before repeating side effects.

**Assuming the Map adapter has transactions.** An in-memory Map structure does not provide transactions spanning data and listeners.

## 13. Lifecycle Listener Design Checklist

- Identify whether an event is published before or after the data operation.
- Distinguish application-defined events from adapter/framework-emitted events.
- Determine whether listeners run synchronously or asynchronously.
- Use `@Order` when execution order among listeners for the same event matters.
- Define whether listener exceptions are allowed to block the operation or fail the caller.
- Do not assume after-listener exceptions roll back data.
- Make listeners idempotent if retries or async processing exist.
- Use immutable payloads with enough data for independent processing.
- Provide logs/metrics to track listener errors and async tasks.
- Use transaction-bound events only when an actual transaction manager and transaction exist.
- Evaluate durability of both events and adapter; an in-JVM Map is not a durable message store.

Event lifecycles are safe only when the application clearly understands publishing order, how listeners are invoked, and where errors can occur. Design explicit before/operation/after boundaries, categorize errors by timing, and never confuse event notifications with transactions or durable message storage.
