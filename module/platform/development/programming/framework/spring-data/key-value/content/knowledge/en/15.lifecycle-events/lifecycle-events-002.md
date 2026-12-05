# Events Before and After Inserting or Updating Objects

Spring Data KeyValue can publish application events around data write operations. For insert operations, the event pair consists of `BeforeInsertEvent` and `AfterInsertEvent`; for update operations, the event pair consists of `BeforeUpdateEvent` and `AfterUpdateEvent`. Listeners can use these events to observe or perform auxiliary processing when an entity is inserted into or modified in the key-value store.

The key is understanding precisely when events are published. `Before...` events are published before the adapter write operation; `After...` events are published after the corresponding operation completes in the template flow. That does not automatically create a transaction, does not guarantee Map data is durably persisted, and does not mean a post-write listener is a commit hook for every backend.

## 1. Insert and Update Events

Spring Data KeyValue provides before/after event pairs:

| Operation | Before Event | After Event | When to Use |
|---|---|---|---|
| Insert entity | `BeforeInsertEvent` | `AfterInsertEvent` | Observe or process around the insert operation. |
| Update entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Observe or process around the update operation. |

The event classes belong to the `org.springframework.data.keyvalue.core.event` package. They are Spring application events published while `KeyValueTemplate` executes an operation. Events carry context about the operation and entity; specific accessors should be checked against the Javadoc for the Spring Data version in use.

Do not confuse this group of events with events from other Spring Data modules. For example, MongoDB has its own events related to conversion/saving, while JPA has entity-manager lifecycle callbacks. Event names and timing depend on the data module.

## 2. Event Publishing Sequence on Insert

When the application invokes an insert operation via `KeyValueOperations` or `KeyValueTemplate`, the conceptual flow is as follows:

```mermaid
sequenceDiagram
    participant App as Service
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event listener
    participant A as KeyValueAdapter
    App->>T: insert(entity)
    T->>P: BeforeInsertEvent
    P->>L: dispatch event
    L-->>P: listener completed
    T->>A: write entry to keyspace
    A-->>T: insert operation completed
    T->>P: AfterInsertEvent
    P->>L: dispatch event
    L-->>P: listener completed
    T-->>App: return result
```

This sequence distinguishes two purposes:

- `BeforeInsertEvent` allows a listener to observe data before the adapter performs the write operation.
- `AfterInsertEvent` allows a listener to react after the insert operation has completed in the template flow.

If the adapter operation fails, the after-insert event is normally not published because the write flow does not reach the post-operation step. You should inspect exceptions and actual adapter behavior; do not treat a before event as proof that the data was definitely saved.

## 3. Event Publishing Sequence on Update

For an update operation, the corresponding event pair is `BeforeUpdateEvent` and `AfterUpdateEvent`:

```mermaid
sequenceDiagram
    participant App as Service
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event listener
    participant A as KeyValueAdapter
    App->>T: update(entity)
    T->>P: BeforeUpdateEvent
    P->>L: dispatch event
    L-->>P: listener completed
    T->>A: update entry
    A-->>T: update operation completed
    T->>P: AfterUpdateEvent
    P->>L: dispatch event
    L-->>P: listener completed
    T-->>App: return result
```

`BeforeUpdateEvent` is suitable for observation or preparation logic before writing. `AfterUpdateEvent` is suitable for reactions after the adapter finishes updating, such as logging, emitting internal signals, or updating a secondary read model if the architecture allows.

Do not use an update event to assume the backend has committed a distributed transaction or synchronized data to all replicas. The exact meaning of "after" is after the operation the template just performed; durability and consistency are properties of the adapter/backend.

## 4. Registering Listeners with @EventListener

In a Spring application, you can register a listener bean using `@Component` and `@EventListener` methods:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import org.springframework.data.keyvalue.core.event.AfterInsertEvent;
import org.springframework.data.keyvalue.core.event.AfterUpdateEvent;
import org.springframework.data.keyvalue.core.event.BeforeInsertEvent;
import org.springframework.data.keyvalue.core.event.BeforeUpdateEvent;

@Component
public class PersonKeyValueEventListener {

    @EventListener
    public void beforeInsert(BeforeInsertEvent event) {
        // Observe the operation before insert.
    }

    @EventListener
    public void afterInsert(AfterInsertEvent event) {
        // React after insert completes.
    }

    @EventListener
    public void beforeUpdate(BeforeUpdateEvent event) {
        // Observe the operation before update.
    }

    @EventListener
    public void afterUpdate(AfterUpdateEvent event) {
        // React after update completes.
    }
}
```

Spring registers listener methods on the bean and dispatches events based on parameter type. The example only illustrates how to register listeners; the method bodies should be replaced with actual logic and event accessors appropriate for the library version you are using.

You can use one listener for a specific event or a method accepting a parent type if the event API permits. Keep handlers small, give them names that clearly reflect the stage, and avoid bundling unrelated business operations into the same listener.

## 5. Ensuring the Template Is Managed by Spring

Events are published through `ApplicationEventPublisher`. In a Spring application, the template must be created and managed as a bean in the `ApplicationContext` so the publisher mechanism is wired.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

When Spring creates the `KeyValueTemplate` bean, the container can apply the application-context/publisher-aware callbacks supported by the template. `@Component` listeners are also registered in the same context.

If you instantiate the template manually with `new KeyValueTemplate(...)` in a service or test without wiring a publisher, you should not assume application events will be published to context listeners. Inject the template bean configured in the context or configure the publisher according to your version's API.

## 6. Calling Insert and Update Directly

When you need to show explicitly which operation is taking place, you can call the `KeyValueOperations` API:

```java
operations.insert(person);

person.setLastname("Stark");
operations.update(person);
```

The first call publishes the insert event pair; the second call publishes the update event pair according to the template operation. This is the clearest way to demonstrate the difference between the two event groups.

In an application using repositories, `save(entity)` may be implemented by the repository as either insert or update depending on how new vs. existing entities are determined and on the module's implementation. Therefore, do not infer the event solely from the `save` method name. If you need to guarantee a specific event branch, understand the new-entity detection rules in your Spring Data version or invoke the template operation explicitly.

## 7. What Should a Listener Do?

Lifecycle events are suitable for auxiliary tasks with clear boundaries:

- Logging insert/update operations with the required details.
- Collecting metrics on write counts or processing duration.
- Observing changes to update a secondary read model within the same application.
- Checking technical rules before writing if the event and API permit appropriate handling.
- Emitting internal signals to other components after an operation completes.

However, do not put entire business workflows into listeners. A listener hidden from the service flow can make side effects hard to trace. Mandatory rules that decide whether an operation is permitted should usually live in the service/domain layer or in an explicit validation mechanism.

### 7.1. Avoid Calling the Same Template Again and Causing Loops

If a listener receives `AfterInsertEvent` and calls `insert` on the same entity type, the new operation may publish another `BeforeInsertEvent` and `AfterInsertEvent`, leading to a loop or unintended extra data.

Example of what not to do:

```java
@EventListener
public void afterInsert(AfterInsertEvent event) {
    // Do not unconditionally call insert for the same entity here.
    // May trigger a repeating chain of events.
}
```

If you need to create secondary data, define clear conditions, an idempotency key, and limits on which events are processed. Even better, orchestrate secondary operations in a service or a dedicated handler with loop control.

### 7.2. Keep Listeners Short and Idempotent

An event may be re-emitted in certain architectures or application-level retry flows. If a listener produces external side effects such as sending notifications or calling another service, design it to handle repeated processing safely.

You should:

- Use the entity ID and operation type as event-identifying data.
- Avoid sending irreversible notifications solely from a tentative write operation.
- Offload heavy work to a queue/worker when needed, with clear retry and deduplication mechanisms.
- Log listener errors along with the operation ID so they can be investigated.

## 8. Synchronous, Asynchronous, and Listener Exceptions

`ApplicationEventPublisher` forwards events to Spring's event multicaster. With the default `SimpleApplicationEventMulticaster` without a configured executor, listeners are normally invoked synchronously on the thread that published the event. If the application configures an executor or uses `@Async`, listener completion timing and exception propagation can change.

This creates two points to note:

1. **Synchronous listeners:** listener execution time can be included in the insert/update call duration. If the listener throws an exception, the exception may propagate back through the publishing flow; for post-write events, data may already have been updated by the adapter before the listener fails.
2. **Asynchronous listeners:** the write operation may return before the listener finishes. Errors in the listener are not necessarily returned to the original caller; separate error handling, retry, and observability mechanisms are needed.

Do not assume all listeners run asynchronously just because they are events. Check the application's multicaster and `@Async` configuration. If a listener performs important side effects, define clearly what happens when the listener fails and who is responsible for retrying.

## 9. Events Do Not Replace Transactions or Durability

`AfterInsertEvent` and `AfterUpdateEvent` only indicate that the corresponding template operation passed through the adapter write step. They do not automatically guarantee:

- That data was committed in a transaction.
- That data was flushed to disk.
- That data was replicated to all nodes.
- That an external side effect was executed exactly once.
- That the operation can roll back if a subsequent listener fails.

With `MapKeyValueAdapter`, writing data usually only modifies an in-memory structure within the process. Publishing `AfterInsertEvent` does not make the Map a durable store; data can still be lost when the process terminates.

If the application needs to publish a message only when a database transaction commits, use Spring's appropriate transaction event and a transaction manager that actually supports that transaction. If you need to guarantee synchronization between writing data and publishing a message, consider a transactional outbox or an equivalent mechanism supported by the backend. Do not use KeyValue lifecycle events as an atomic commitment between two systems.

## 10. Testing Event Ordering

A test can record event names to verify publishing order:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class EventRecorder {

    private final List<String> events = new ArrayList<>();

    @EventListener
    public void beforeInsert(BeforeInsertEvent event) {
        events.add("before-insert");
    }

    @EventListener
    public void afterInsert(AfterInsertEvent event) {
        events.add("after-insert");
    }

    @EventListener
    public void beforeUpdate(BeforeUpdateEvent event) {
        events.add("before-update");
    }

    @EventListener
    public void afterUpdate(AfterUpdateEvent event) {
        events.add("after-update");
    }

    List<String> recordedEvents() {
        return List.copyOf(events);
    }
}
```

In an integration test, retrieve `EventRecorder` and the template from the same application context, clear the event history before each scenario, and then invoke insert or update. Under the default synchronous listener configuration, you can verify the before/after ordering within the same call.

This snippet is an illustrative skeleton. In parallel tests or with async listeners, `ArrayList` is not suitable as a shared recorder; use a thread-safe structure, synchronization, or wait for a completion condition. Also ensure the test actually goes through the event-publishing `KeyValueTemplate`, rather than interacting directly with the adapter.

Scenarios worth testing:

1. Successful insert publishes `BeforeInsertEvent` before `AfterInsertEvent`.
2. Successful update publishes `BeforeUpdateEvent` before `AfterUpdateEvent`.
3. Adapter throws an error during the write operation: verify the before event was published and the after event does not appear according to the actual flow.
4. Post-write listener throws an error: verify data state and the exception received by the caller.
5. Async listener: verify waiting, retry, and error observability.

## 11. Common Pitfalls

| Issue | Cause | Resolution |
|---|---|---|
| Events not observed | Template is not wired with a publisher or operation bypasses template | Use a Spring-managed bean and inspect the call flow. |
| Confusing insert and update events | Not distinguishing the actual template operation or how the repository detects new entities | Inspect the insert/update branch in the version being used. |
| After event does not appear | Adapter write failed or flow did not reach the post-event step | Read the exception and check the adapter outcome. |
| Listener slows down write operations | Synchronous listener performing heavy work | Keep listeners short or offload heavy work to controlled async processing. |
| Listener causes a loop | Listener calls insert/update again, triggering new events | Use guards, idempotency, and avoid infinite re-entry. |
| Caller receives an error after data changed | Synchronous post-write listener throws an exception | Design side effects and error handling separately; do not assume rollback. |
| Confusing after event with commit | Post-operation event does not mean transaction commit/durable write | Use a transaction-aware mechanism or outbox when required. |

## 12. Exercises and Checklist

**Exercise 1 — Observe insert:** create listeners for `BeforeInsertEvent` and `AfterInsertEvent`; save a Person via the template and record the event order.

**Exercise 2 — Observe update:** update an existing Person; verify that the `BeforeUpdateEvent` and `AfterUpdateEvent` pair is published.

**Exercise 3 — Compare repository save:** call `repository.save` with a new entity and an existing entity; observe which events appear in the current version/configuration.

**Exercise 4 — Failing listener:** create a post-insert listener that intentionally throws an exception in a test environment; verify whether the write operation already modified data and how the caller receives the error.

**Exercise 5 — Async listener:** configure an asynchronous listener, measure the return time of insert/update, and design a way to observe listener errors.

**Exercise 6 — Durability:** run with the Map adapter, receive `AfterInsertEvent`, then close and create a new context. Verify that events do not make data in the Map durable.

- [ ] I can distinguish between `BeforeInsertEvent` and `AfterInsertEvent`.
- [ ] I can distinguish between `BeforeUpdateEvent` and `AfterUpdateEvent`.
- [ ] I know events are published around the template's adapter operations.
- [ ] I can register listeners using `@EventListener`.
- [ ] I understand repository `save` may choose insert/update depending on entity state.
- [ ] I can test both synchronous and asynchronous listeners.
- [ ] I do not use lifecycle events as a substitute for transaction commits or durability.
- [ ] I design listeners to be short, with error control and idempotency.

Lifecycle events help observe and extend Spring Data KeyValue's write flow. Use before events to handle tasks that must occur prior to the adapter operation, use after events to react once the template operation completes, and always verify behavior on your actual version and adapter. Transactions, data durability, and cross-system side effects require dedicated mechanisms; the before/after event pair by itself does not provide those guarantees.
