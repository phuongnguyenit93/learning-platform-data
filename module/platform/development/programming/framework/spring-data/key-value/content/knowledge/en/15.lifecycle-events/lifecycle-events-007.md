# Selecting Published Events with setEventTypesToPublish

## Context

Spring Data KeyValue can publish lifecycle events when an application manipulates data through `KeyValueTemplate`. Events indicate whether an operation such as reading by key, inserting, updating, deleting, or dropping an entire keyspace is about to occur or has completed. Applications can listen to them for logging, metrics collection, cache invalidation, or triggering internal processing.

Not every application needs every event type. Publishing unnecessary events increases the number of listener invocations and adds extra work for the application event multicaster. `KeyValueTemplate.setEventTypesToPublish(...)` lets you select the exact `KeyValueEvent` classes the template is allowed to publish.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, the Map adapter, and data lifecycles. This article explains how to choose event types, how to disable event publishing, how to write listeners, and how to test the configuration.

## 1. What Is KeyValueEvent?

`KeyValueEvent<T>` is a Spring `ApplicationEvent` for operations on a key–value store. `KeyValueTemplate` creates and publishes events via `ApplicationEventPublisher` when performing supported operations.

Events are divided into two groups by timing:

- **Before event:** published before the template invokes the corresponding operation on the adapter.
- **After event:** published after the adapter operation completes successfully and the template proceeds to the post-event step.

Primary event classes:

| Operation | Before Event | After Event | Meaning |
| --- | --- | --- | --- |
| Read entity by key | `BeforeGetEvent` | `AfterGetEvent` | Before and after reading an entity by ID |
| Insert entity | `BeforeInsertEvent` | `AfterInsertEvent` | Before and after inserting a value |
| Update entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Before and after writing an updated value |
| Delete one entity | `BeforeDeleteEvent` | `AfterDeleteEvent` | Before and after deleting a key |
| Drop an entity type's entire keyspace | `BeforeDropKeySpaceEvent` | `AfterDropKeySpaceEvent` | Before and after deleting entries in the keyspace |

All events carry keyspace information. Key-based events also provide information related to the key and entity type; some events carry a value or before/after operation data. For example, `AfterGetEvent` may carry a null value if no record is found, while `AfterUpdateEvent` provides the new value and the pre-update value.

`KeyValueEvent` is an event within Spring's application context. It is not a message written to a broker, does not create an outbox, and does not guarantee events survive after the process stops.

## 2. What Is setEventTypesToPublish For?

`KeyValueTemplate` provides the method:

```java
void setEventTypesToPublish(Set<Class<? extends KeyValueEvent>> eventTypesToPublish)
```

The parameter is the set of event classes that the template is permitted to publish through `ApplicationEventPublisher`. Therefore, the configuration works as an allowlist:

- Include `AfterInsertEvent.class` in the set to enable publishing after-insert events.
- Include `BeforeDeleteEvent.class` in the set to enable publishing before-delete events.
- Omit a class from the set so the template does not publish events of that class.
- Pass `null` or `Collections.emptySet()` to disable KeyValue event publishing.

For example, if the application only needs to track successful inserts and deletes:

```java
template.setEventTypesToPublish(Set.of(
        KeyValueEvent.AfterInsertEvent.class,
        KeyValueEvent.AfterDeleteEvent.class
));
```

In this case, other events such as `BeforeInsertEvent`, `AfterUpdateEvent`, or `AfterGetEvent` are not in the selected list.

Event type selection happens on the `KeyValueTemplate` side before an event is sent to the Spring application event publisher. Listeners can still filter further by keyspace or entity type after receiving the event.

## 3. Configuration in the Spring Application Context

`KeyValueTemplate` implements `ApplicationEventPublisherAware`. When the template is registered as a Spring bean, the container can supply `ApplicationEventPublisher` to it. You can declare the template and event types directly in configuration:

Entity used in the examples:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }
}
```

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        KeyValueTemplate template =
                new KeyValueTemplate(new MapKeyValueAdapter());

        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.AfterInsertEvent.class,
                KeyValueEvent.AfterUpdateEvent.class,
                KeyValueEvent.AfterDeleteEvent.class
        ));

        return template;
    }
}
```

In this example, the template only allows publishing events after inserting, updating, or deleting an entity. Spring manages the bean and invokes the appropriate aware callbacks during the bean lifecycle, including supplying the application event publisher.

If repositories also need to use this template, ensure repository configuration references the exact `KeyValueOperations`/`KeyValueTemplate` bean via `@EnableMapRepositories` configuration attributes. Do not create a second template and assume both share the same adapter or event filter.

## 4. Publishing Only Selected Event Types

Selecting events based on actual requirements ensures listeners only receive notifications they need to process. For example, a service wants to record audits when customers are added or deleted, without receiving read events:

```java
template.setEventTypesToPublish(Set.of(
        KeyValueEvent.AfterInsertEvent.class,
        KeyValueEvent.AfterDeleteEvent.class
));
```

Common configurations:

| Need | Event Types to Select |
| --- | --- |
| Audit after data changes | `AfterInsertEvent`, `AfterUpdateEvent`, `AfterDeleteEvent` |
| Validate before writing | `BeforeInsertEvent`, `BeforeUpdateEvent` |
| Monitor read operations by ID | `BeforeGetEvent`, `AfterGetEvent` |
| Monitor full keyspace drop operations | `BeforeDropKeySpaceEvent`, `AfterDropKeySpaceEvent` |
| No lifecycle events needed | Empty set or `null` |

You do not need to register both before/after pairs if the application only needs one milestone. For example, auditing write outcomes typically only needs `After...` events; checking data prior to writing may only need `Before...` events.

## 5. Disabling Event Publishing

If the application does not use KeyValue lifecycle events, you can disable them with an empty set:

```java
import java.util.Collections;

template.setEventTypesToPublish(Collections.emptySet());
```

The API also accepts `null` to stop event publishing. Using `Collections.emptySet()` is generally clearer to read because it explicitly indicates no event types are enabled.

Once disabled, insert, update, get, delete, and drop keyspace operations through the template still perform their data functions; the template simply does not send the corresponding `KeyValueEvent` instances through the publisher. This configuration does not disable other Spring application events published by other components in the application.

## 6. Writing Listeners for Selected Events

You can use `@EventListener` to listen to a specific event class:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
class CustomerLifecycleListener {

    @EventListener
    public void afterCustomerInsert(
            KeyValueEvent.AfterInsertEvent<?> event) {

        if (!"customers".equals(event.getKeyspace())) {
            return;
        }

        System.out.println(
                "A customer was inserted into " + event.getKeyspace());
    }
}
```

The listener declares `AfterInsertEvent` so it only handles after-insert events. Checking `getKeyspace()` scopes processing to the `customers` namespace, especially when one template serves multiple entity types.

If a listener only needs logging or metrics, avoid writing entire entities or sensitive data to logs. Events can contain business data; read only the fields actually needed.

You can use a general listener if you want to handle multiple event types in one place:

```java
@EventListener
public void onKeyValueEvent(KeyValueEvent<?> event) {
    System.out.println("Keyspace: " + event.getKeyspace());
}
```

A general listener must distinguish specific events itself if logic differs by operation. For business logic, type-specific listeners are usually easier to read and test.

## 7. Distinguishing Event Filters from Listener Filters

These two filtering layers serve different roles:

| Mechanism | Where It Operates | Effect |
| --- | --- | --- |
| `setEventTypesToPublish` | Inside `KeyValueTemplate` before publishing | Restricts which `KeyValueEvent` classes are sent to the application event publisher |
| `@EventListener` parameter type | In Spring listener registration | Selects which event type a specific listener receives |
| Conditions inside the listener | After the listener is invoked | Filters by keyspace, entity type, key, or business conditions |

For example, the template enables `AfterInsertEvent` and `AfterDeleteEvent`; one listener accepts only `AfterInsertEvent`, while another accepts `KeyValueEvent<?>` and checks the keyspace. An event type disallowed by the template will not reach listeners through the template's event-publishing flow.

Do not replace the template event filter with multiple listeners duplicating the same condition if the goal is to reduce published events. Conversely, do not try to put business logic into `setEventTypesToPublish`; the setter only checks event classes, not IDs or entity properties.

## 8. Choosing Before or After?

Before and after represent two distinct milestones in the operation flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant Template as KeyValueTemplate
    participant Listener as Event listener
    participant Adapter as KeyValueAdapter

    App->>Template: insert/update/delete
    Template->>Listener: Before event (if selected)
    Template->>Adapter: Execute operation
    Adapter-->>Template: Result
    Template->>Listener: After event (if selected)
    Template-->>App: Return result
```

**Before events** are useful when you need to observe or inspect data before the adapter processes it. If a listener performs heavy work or may raise errors, it can affect the calling flow depending on multicaster configuration and exception handling.

**After events** are useful when you need to reflect the result of an operation completed at the adapter, such as updating metrics or requesting cache invalidation. If the adapter operation fails and the template does not reach the after-event step, listeners do not receive the corresponding after notification.

Do not treat an after event as proof that data was committed in a durable transaction. The Map adapter stores data only in memory; events themselves do not provide transactions or durability.

## 9. Event Types Are Scoped to Specific Operation APIs

`KeyValueEvent` subclasses are defined for operations such as get by key, insert, update, delete by key, and drop keyspace. Do not infer that every `KeyValueOperations` method has its own dedicated event.

For example, `BeforeGetEvent`/`AfterGetEvent` describe loading an object by key. The existing event API does not define a separate event pair representing every `findAll`, `find(query)`, or `count` query. If you need to time queries or observe every API call, add instrumentation in the service, a decorator, or an appropriate adapter layer.

Similarly, `AfterDropKeySpaceEvent` describes removing all entries in a keyspace. It is different from a sequence of per-key `AfterDeleteEvent` events; listeners should not assume they will receive an individual delete event for each entity when dropping an entire keyspace.

## 10. Events Do Not Replace EntityCallback

Spring Data also provides the `EntityCallback` abstraction for before/after hooks at certain points during entity processing. `EntityCallback` and `KeyValueEvent` have related but distinct purposes:

| Criterion | `KeyValueEvent` | `EntityCallback` |
| --- | --- | --- |
| Mechanism | Spring `ApplicationEvent` published via publisher | Callback invoked by Spring Data at a defined checkpoint |
| Type selection config | `setEventTypesToPublish` accepts a set of event classes | Register callbacks implementing the corresponding callback interface |
| Suitable purpose | Notifying listeners about key–value operations | Adjusting or inspecting an entity within a supported processing flow |
| Execution order | Depends on application event multicaster, configurable as async | Callbacks are designed to run in order at API checkpoints |

If you need to transform an entity and return the modified instance to the save flow, consider the corresponding callback rather than assuming an application event listener replaces callbacks. If you need internal notifications to other components, events are more appropriate.

## 11. Testing Event Type Selection

You can test `KeyValueTemplate` directly with a mock `ApplicationEventPublisher`. The example below confirms that only `AfterInsertEvent` is published:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

class KeyValueEventPublishingTest {

    @Test
    void publishesOnlySelectedEventType() {
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);

        KeyValueTemplate template =
                new KeyValueTemplate(new MapKeyValueAdapter());

        template.setApplicationEventPublisher(publisher);
        template.setEventTypesToPublish(
                Set.of(KeyValueEvent.AfterInsertEvent.class));

        template.insert("customer-42", new Customer(
                "customer-42", "An Nguyen", "an@example.com"));

        verify(publisher).publishEvent(
                any(KeyValueEvent.AfterInsertEvent.class));
        verifyNoMoreInteractions(publisher);
    }
}
```

The example assumes `Customer` has `@KeySpace("customers")`, an `@Id` field, and the corresponding constructor. The test attaches the publisher directly to the template to observe events; in a Spring application, the publisher is normally supplied through the container's aware mechanism.

You can test disabling events by calling `setEventTypesToPublish(Collections.emptySet())`, performing an insert, and verifying the publisher receives no calls. You should also test these cases:

- Selecting only before events ensures after events are not published.
- Selecting only after events ensures before events are not published.
- Selecting multiple event classes ensures each operation publishes only the matching types.
- Events from another keyspace are ignored by listeners that filter by namespace.
- Adapter operation errors do not produce a successful after event.

## 12. Performance and Reliability Notes

Event listeners add extra work to the execution flow. A listener that logs, makes HTTP calls, or queries other services can lengthen the caller's operation duration if the event multicaster runs synchronously.

Apply the following principles:

- Select only the event types the application actually needs.
- Keep listeners short and avoid calling slow services directly in synchronous listeners.
- If configuring asynchronous listeners, handle delayed event arrival and altered processing order.
- Do not use in-memory application events as a durable queue or cross-instance communication mechanism.
- If you must guarantee notifications are not lost when the process stops, design an outbox or a durable messaging mechanism at an appropriate backend.
- Avoid writing sensitive payloads into logs and metric labels.

With the Map adapter, events only reflect operations in the running process. When the application restarts, the Map store is recreated and previously published events are not persisted for replay.

## 13. Workflow for Selecting Event Types

When configuring `setEventTypesToPublish`, follow this sequence:

1. Identify the operations to observe: get, insert, update, delete, or drop keyspace.
2. Choose the milestones to handle: before, after, or both.
3. Declare the corresponding set of event classes using `Set.of(...)`.
4. Register listeners by event class and filter further by keyspace/entity when needed.
5. Test that selected events are published and unselected events are not.
6. Evaluate listener duration, exception handling, and whether asynchronous processing is needed.
7. If durable delivery guarantees are required, switch to an appropriate mechanism instead of relying on in-memory application events.

## Conclusion

`KeyValueTemplate.setEventTypesToPublish` lets you restrict which `KeyValueEvent` classes are published via `ApplicationEventPublisher`. Applications can choose before/after events for insert, update, get, delete, or drop keyspace as needed; pass `null` or `Collections.emptySet()` to disable KeyValue event publishing.

Configure an explicit allowlist, register listeners by event type, and filter by keyspace when needed. Before events occur prior to the adapter operation; after events are published once the operation completes. These events are internal notifications within the Spring application context and do not replace `EntityCallback`, transactions, outboxes, or durable message brokers.

## References

- [KeyValueTemplate API — setEventTypesToPublish](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueEvent API — lifecycle event classes](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [Spring Framework — ApplicationEventPublisher](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html)
- [Spring Data KeyValue — Entity Callbacks](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/entity-callbacks.html)
