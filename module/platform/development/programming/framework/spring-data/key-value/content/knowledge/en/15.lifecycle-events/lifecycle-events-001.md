# `KeyValueEvent` and Event Publishing via Spring

Spring Data KeyValue publishes lifecycle events so applications can observe certain read, write, and delete operations through `KeyValueTemplate`. These events are named `Before...Event` and `After...Event` and extend Spring's `ApplicationEvent`. `KeyValueTemplate` uses `ApplicationEventPublisher` to dispatch events into the `ApplicationContext`; listening beans can receive events using `@EventListener` or `ApplicationListener`.

Events are useful for logging, auditing, metrics, and triggering side effects that depend on storage operations. It is important to understand precisely which operations publish events, what data an event contains, and when listeners are invoked. `KeyValueEvent` is an in-process notification mechanism; it is not a durable queue and does not replace dedicated callback mechanisms for modifying entities before saving.

## 1. What Is `KeyValueEvent`?

`KeyValueEvent<T>` resides in the `org.springframework.data.keyvalue.core.event` package and extends `org.springframework.context.ApplicationEvent`. Each event describes a KeyValue operation along with related information such as the keyspace, key, entity type, and payload if provided by that event type.

Commonly used information:

- `getKeyspace()` returns the affected keyspace.
- `getKey()` returns the entity key for key-based events.
- `getType()` returns the related entity type.
- `getPayload()` returns the entity referenced by the event if the event type supports a payload.
- `before()` and `after()` on `AfterUpdateEvent` provide the pre-update and post-update values, respectively.

Key-based events are built from subclasses of `KeyValueEvent`. The class name indicates the timing and operation that occurred, such as `BeforeInsertEvent` or `AfterDeleteEvent`. Using distinct event classes allows listeners to subscribe to the exact event types they care about rather than parsing an event name string.

## 2. Supported Lifecycle Events

Spring Data KeyValue defines before-and-after event pairs for the following operations:

| Operation | Before Event | After Event | Primary Data |
| --- | --- | --- | --- |
| Read by ID | `BeforeGetEvent` | `AfterGetEvent` | Key, keyspace, entity type; the after event has the retrieved payload, which may be null if not found. |
| Insert entity | `BeforeInsertEvent` | `AfterInsertEvent` | Key, keyspace, entity type, and inserted entity. |
| Update entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Key, keyspace, entity type; the after event contains the pre-update and post-update values. |
| Delete by ID | `BeforeDeleteEvent` | `AfterDeleteEvent` | Before event contains key and type; after event contains the payload of the deleted entity, which may be null if no matching entity existed. |
| Delete all entities in keyspace | `BeforeDropKeySpaceEvent` | `AfterDropKeySpaceEvent` | Keyspace and related entity type. |

Key points to note:

- `BeforeGetEvent` and `AfterGetEvent` are tied to fetching an entity by ID, i.e., `findById`/`KeyValueOperations.findById`.
- `delete(Class<?>)` deletes all entries belonging to the corresponding keyspace and publishes the `BeforeDropKeySpaceEvent`/`AfterDropKeySpaceEvent` pair.
- `BeforeDeleteEvent` only describes the key and entity type; it does not contain the entity about to be deleted. `AfterDeleteEvent` is the one that contains the payload returned by the delete operation.
- `AfterUpdateEvent.before()` may be null if the adapter does not have the old value; `after()` is the current value after the update.

## 3. Event Publishing Flow in `KeyValueTemplate`

`KeyValueTemplate` implements `ApplicationEventPublisherAware`. When Spring creates the template as a bean, the container calls `setApplicationEventPublisher(...)` and supplies the `ApplicationContext` publisher.

For an insert operation, the high-level processing flow is:

```mermaid
sequenceDiagram
    participant S as Service / Repository
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event Listener
    participant A as KeyValueAdapter

    S->>T: insert(entity)
    T->>P: BeforeInsertEvent
    P->>L: dispatch event
    T->>A: put(key, entity, keyspace)
    A-->>T: operation completed
    T->>P: AfterInsertEvent
    P->>L: dispatch event
    T-->>S: return entity
```

Update, delete, get by ID, and drop keyspace operations also publish events before and after their corresponding adapter operations. `Before...` events are published before invoking the storage operation; `After...` events are published after the adapter operation completes successfully.

If the template is created manually via `new KeyValueTemplate(...)` outside Spring, no publisher is attached automatically. In that case, to receive events, you must provide an `ApplicationEventPublisher` using `setApplicationEventPublisher(...)`. In a typical Spring application, you should let the container manage the template so its lifecycle and publisher are wired automatically.

## 4. Listening with `@EventListener`

Create a Spring bean with a method annotated with `@EventListener`. Spring registers that method as a listener in the application context.

Example of a listener that only cares about operations on the `Customer` entity:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerKeyValueEventListener {

    private static final Logger log =
            LoggerFactory.getLogger(CustomerKeyValueEventListener.class);

    @EventListener
    public void afterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        log.info("Customer inserted: keyspace={}, key={}",
                event.getKeyspace(), event.getKey());
    }

    @EventListener
    public void afterDelete(KeyValueEvent.AfterDeleteEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        Object deletedCustomer = event.getPayload();
        log.info("Customer deleted: keyspace={}, key={}, payloadPresent={}",
                event.getKeyspace(), event.getKey(), deletedCustomer != null);
    }
}
```

This example uses `<?>` so the listener can receive events for multiple entity types, then checks `getType()` before processing. If a listener is dedicated to a single entity type and generic events are resolved appropriately by Spring in your application configuration, a more specific type can be declared. Checking `getType()` explicitly keeps the code easy to read when a single template serves multiple keyspaces.

## 5. Reading Pre-Update and Post-Update Data

`AfterUpdateEvent` provides both the old value and the new value. You can use this information for auditing or comparing changes:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerUpdateListener {

    @EventListener
    public void afterUpdate(KeyValueEvent.AfterUpdateEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        Object before = event.before();
        Object after = event.after();

        // Record changes according to the application's audit policy.
    }
}
```

`before()` returns the value that existed before the update and may be null; `after()` returns the current value and may also be null per the API contract. `getPayload()` is the payload attached to the event. If you need to compare specific fields, check the entity type before casting and consider how you record audit entries to avoid storing sensitive data unnecessarily.

For `AfterGetEvent`, the payload may be null when the entity is not found. For `AfterDeleteEvent`, the payload may be null if the operation found no matching value or the adapter does not provide the deleted value. Listeners should not assume every event carries a non-null entity.

## 6. Filtering Event Types with `setEventTypesToPublish`

`KeyValueTemplate.setEventTypesToPublish(...)` lets you restrict which `KeyValueEvent` types are sent through `ApplicationEventPublisher`. This is useful when an application only needs to audit write operations and does not need notifications on every read.

Example publishing events only after insert, update, and delete:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Configuration
public class KeyValueEventConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);

        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.AfterInsertEvent.class,
                KeyValueEvent.AfterUpdateEvent.class,
                KeyValueEvent.AfterDeleteEvent.class
        ));

        return template;
    }
}
```

Because `KeyValueTemplate` is a Spring bean and implements `ApplicationEventPublisherAware`, Spring injects the context's publisher into the template. If repositories need to use this exact template, the repository configuration must reference the declared `KeyValueOperations`/`KeyValueTemplate` bean.

According to the Javadoc, passing `null` or `Collections.emptySet()` to `setEventTypesToPublish` disables event publishing. If filtering is desired, pass a specific set of event classes as shown in the example. Filtering events at the template level avoids creating extra work for listeners on unrelated operation types.

## 7. Operations You Should Not Assume Emit `KeyValueEvent`

`KeyValueEvent` is not an exhaustive log covering every `KeyValueOperations` call. In the standard `KeyValueTemplate` flow, lifecycle events are published for `findById`, `insert`, `update`, `delete` by ID, and `delete(Class<?>)` to drop a keyspace.

Operations such as `findAll`, `find(query, type)`, `findInRange`, `count`, and `exists` do not have corresponding `Before...`/`After...` event pairs in the standard template flow. If an application needs to measure queries, result counts, or query execution times, instrument at the service/repository layer, use AOP/metrics, or extend the adapter/query engine as needed. Do not rely on `AfterGetEvent` to capture all read queries.

## 8. How Do `KeyValueEvent` and `EntityCallback` Differ?

Both mechanisms are tied to the entity lifecycle, but they serve different purposes:

| Criterion | `KeyValueEvent` | `EntityCallback` |
| --- | --- | --- |
| Nature | Spring `ApplicationEvent` published through the application context | Callback hook invoked by Spring Data at a defined checkpoint during entity processing |
| Registration | `@EventListener` or `ApplicationListener` | Bean implementing the appropriate callback interface |
| Primary purpose | Notifications for observation, auditing, metrics, or triggering side effects | Inspecting or modifying an entity and returning the instance that continues through processing |
| Execution order | Depends on `ApplicationEventMulticaster` and executor configuration | Spring Data manages callbacks according to the configured callback order |
| Modifying entity before saving | Not the appropriate mechanism for mutating the entity being saved | Suitable; the callback can return a modified entity |

If you need to normalize data or assign values to an entity before saving, prefer the appropriate `EntityCallback`, such as a pre-save callback if provided by the module. If you need to send information to an audit listener after a storage operation, `KeyValueEvent` is the right choice.

The Spring Data Commons documentation recommends Entity Callbacks for operations that need to modify entities because callbacks run at defined checkpoints and return the potentially modified instance. Configuring `ApplicationEventMulticaster` with an asynchronous `TaskExecutor` can cause event listeners to run on another thread and produce unpredictable processing order.

## 9. Synchronous, Asynchronous, and Errors in Listeners

Under Spring's default configuration, the event multicaster typically invokes listeners synchronously on the thread that published the event. In that case, the listener runs in the execution flow calling `KeyValueTemplate`. If the application configures the multicaster with a `TaskExecutor`, events can be processed asynchronously.

This has several consequences:

- Synchronous listeners can increase the duration of storage operations if they perform heavy work.
- Asynchronous listeners may execute after the repository/template method has already returned; you should not rely on them to complete a step required before the operation proceeds.
- With asynchronous listeners, completion order across events does not necessarily match publishing order if the executor processes tasks in parallel.
- Errors in synchronous listeners can affect the flow calling the event publisher. For `Before...` events, a listener error can prevent the adapter operation from proceeding; for `After...` events, the adapter operation may have already completed before the listener fails.
- Asynchronous listeners require their own error handling, retry, and observability mechanisms; do not assume exceptions automatically propagate back to the original request.

Avoid placing long-running work such as external API calls or synchronous notifications directly in a listener if it slows down the storage flow. You can offload work to a dedicated executor or queue, but you must design appropriate retry, idempotency, and error handling.

## 10. In-Process Events Are Not Durable Messages

`KeyValueEvent` is published through the Spring application context of a single process. It is not automatically persisted to a database, is not sent to other instances, and is not guaranteed to be replayed after an abrupt JVM shutdown.

Therefore:

- Do not use in-memory events as the sole proof that a business action has been durably recorded.
- Do not assume listeners on other instances will receive events published in the current instance.
- Do not rely on event listeners to guarantee email delivery, webhook calls, or updates to external systems without a retry/durable delivery mechanism.
- If reliable cross-system integration is required, use an outbox, message broker, or durable event-publishing mechanism suited to your backend.
- When using a Map adapter, the data itself exists only in the process's memory; events do not make the data or notifications any more durable.

## 11. Testing Listeners

You can test listeners with a Spring integration test: start the context, perform operations via `KeyValueTemplate` or a repository using that template, and verify that the listener receives the expected events. A simple approach is for a listener to record keys/events in a test recorder, or to use Spring Test's `ApplicationEvents` to inspect published events.

Example of a listener using a simple recorder in tests:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class TestKeyValueEventRecorder {

    private final AtomicInteger insertedCustomers = new AtomicInteger();

    @EventListener
    public void onAfterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (Customer.class.isAssignableFrom(event.getType())) {
            insertedCustomers.incrementAndGet();
        }
    }

    public int insertedCustomerCount() {
        return insertedCustomers.get();
    }
}
```

Tests should verify:

1. An insert operation produces `AfterInsertEvent` when the event type is enabled.
2. An update publishes `AfterUpdateEvent` and provides pre/post values according to the adapter's capabilities.
3. Deleting by ID publishes the corresponding event pair.
4. Deleting by type publishes the drop keyspace events.
5. Events for other entities are properly filtered out by the listener.
6. Passing an empty event set to `setEventTypesToPublish` disables event publishing.
7. Operations like `findAll`, `find(query)`, and `count` are not mistakenly assumed to emit events if the template does not publish them.

If tests use a Map adapter, create separate stores or clean up data between tests. If event listeners are configured asynchronously, tests should use bounded waiting or test synchronization mechanisms; do not use fixed sleeps to assume an event has finished.

## 12. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Listener does not receive events | Template has no `ApplicationEventPublisher` or template is not a Spring bean | Let Spring manage `KeyValueTemplate` or attach a publisher when creating the template manually. |
| Only some events are received | `setEventTypesToPublish` restricts the event types | Check the event classes included in the configured set. |
| No events received after configuring an empty set | `null`/empty set disables event publishing | Explicitly pass the event classes to publish. |
| Listener not invoked when calling `findAll()` | `KeyValueEvent` does not cover all read operations | Instrument at the service/query layer if you need to track those queries. |
| Null payload | The event type permits a null payload or no entity was found | Check for null before using the payload. |
| Slow save operations | Synchronous listener performing heavy work | Reduce work inside the listener or offload secondary tasks to controlled asynchronous processing. |
| Event order differs from expectations | Multicaster uses an asynchronous executor | Clarify ordering requirements and configure synchronous or sequential execution accordingly. |
| External notifications lost when app stops | Application events exist only in-process | Use an outbox or message broker when durable delivery is needed. |

## 13. Checklist for Using `KeyValueEvent`

- Use the event class matching the operation you want to observe.
- Retrieve the keyspace, key, and type from the event rather than inferring them from class names.
- Check for null payloads, especially for `AfterGetEvent`, `AfterDeleteEvent`, and `AfterUpdateEvent`.
- Register listeners as Spring beans using `@EventListener` or `ApplicationListener`.
- Ensure `KeyValueTemplate` has a publisher; let Spring inject it when the template is a bean.
- Enable only the necessary event types using `setEventTypesToPublish`.
- Do not assume `findAll`, `find(query)`, `count`, or `exists` publish events.
- Use `EntityCallback` if you need to modify entities at pre/post-persistence checkpoints.
- Evaluate the impact of synchronous listeners and asynchronous multicaster configurations.
- Use an outbox/message broker if durable event delivery across systems is required.

`KeyValueEvent` connects `KeyValueTemplate` lifecycle operations with Spring's event system. By choosing the right event types, reading the right metadata, and designing listeners appropriately for synchronous or asynchronous execution, applications can add auditing and observability without cluttering repository logic. Requirements involving entity modification or durable message delivery should use mechanisms better suited to those goals.

## References

- [Spring Data KeyValue — `KeyValueEvent` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/entity-callbacks.html)
