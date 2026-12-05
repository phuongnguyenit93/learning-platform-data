# Events Before and After Dropping a Keyspace

Spring Data KeyValue publishes lifecycle events so applications know which stage a storage operation is currently in. For operations that drop an entire keyspace, the two key events are `KeyValueEvent.BeforeDropKeySpaceEvent` and `KeyValueEvent.AfterDropKeySpaceEvent`.

The before event is published before the adapter deletes the entries in the keyspace. The after event is published once the keyspace drop operation through the adapter has completed. Applications can use them to record activity, update caches, emit notifications, or run post-processing tasks. Distinguish them from single-record delete-by-ID events, and keep in mind that events are solely lifecycle notifications—they do not create transactions or data recovery mechanisms.

## 1. Distinguishing Single-Record Delete from Keyspace Drop

Spring Data KeyValue provides distinct events for the two delete scopes:

| Operation Scope | Before Event | After Event | Primary Information |
|---|---|---|---|
| Delete a single object by ID | `KeyValueEvent.BeforeDeleteEvent` | `KeyValueEvent.AfterDeleteEvent` | ID, keyspace, entity type; the after event may carry the deleted object |
| Drop an entire keyspace | `KeyValueEvent.BeforeDropKeySpaceEvent` | `KeyValueEvent.AfterDropKeySpaceEvent` | Keyspace and entity type |

For example, deleting a single product by ID typically goes through an operation such as:

~~~java
operations.delete("p-100", Product.class);
~~~

This operation targets a single entry in Product's keyspace and relates to the `BeforeDeleteEvent` / `AfterDeleteEvent` pair.

If you want to delete all entries in the keyspace of an entity type, use:

~~~java
operations.delete(Product.class);
~~~

This execution path publishes the `BeforeDropKeySpaceEvent` / `AfterDropKeySpaceEvent` pair. A keyspace drop event is not an individual event published separately for each entity in the keyspace.

In a model where multiple entities share the same `@KeySpace`, deleting by type may affect other objects assignable to that type according to mapping rules. Verify the resolved keyspace and data scope before executing the operation.

## 2. Contents of a Keyspace Drop Event

The two keyspace drop events are nested classes inside `KeyValueEvent`:

- `KeyValueEvent.BeforeDropKeySpaceEvent<T>`
- `KeyValueEvent.AfterDropKeySpaceEvent<T>`

Both extend `KeyValueEvent`, so the keyspace name can be read via `getKeyspace()`. The `getSource()` method returns the entity type associated with the operation.

For example, with Product mapped to the `products` keyspace, the event can indicate:

- Affected keyspace: `products`.
- Entity type used to request deletion: `Product.class`.

Keyspace drop events do not contain a list of all deleted objects. If you need to save a data snapshot before deletion, the application must proactively read the data beforehand and store it in an appropriate location. Do not expect the event itself to carry the entire keyspace's payload.

## 3. Registering Listeners with @EventListener

You can register listeners in the Spring application context using the `@EventListener` annotation:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class ProductKeyspaceListener {

    private static final Logger log =
        LoggerFactory.getLogger(ProductKeyspaceListener.class);

    @EventListener
    public void beforeDrop(
            KeyValueEvent.BeforeDropKeySpaceEvent<?> event) {
        log.info(
            "Preparing to drop keyspace '{}' for type '{}'",
            event.getKeyspace(),
            event.getSource().getName()
        );
    }

    @EventListener
    public void afterDrop(
            KeyValueEvent.AfterDropKeySpaceEvent<?> event) {
        log.info(
            "Completed dropping keyspace '{}' for type '{}'",
            event.getKeyspace(),
            event.getSource().getName()
        );
    }
}
~~~

Spring dispatches events in the application context to matching listeners. Using a specific event type ensures the method only receives notifications for the right stage. The keyspace and entity type information are sufficient for logging, metrics, or identifying caches to invalidate.

If you need to handle multiple keyspaces, the listener can check `event.getKeyspace()` or `event.getSource()` to apply the appropriate policy. Avoid arbitrary casts or assuming every event relates to Product.

## 4. Configuring KeyValueTemplate to Publish Events

`KeyValueTemplate` implements `ApplicationEventPublisherAware` and provides `setEventTypesToPublish` to select which event types are published. In a Spring application, the template should be managed as a bean to receive `ApplicationEventPublisher`; if instantiating the template manually outside the container, supply the publisher explicitly.

Example configuring a template to publish only the two keyspace drop events:

~~~java
import java.util.Set;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Configuration
public class KeyValueEventConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(
            KeyValueAdapter adapter,
            ApplicationEventPublisher publisher) {

        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setApplicationEventPublisher(publisher);

        Set<Class<? extends KeyValueEvent>> eventTypes = Set.of(
            KeyValueEvent.BeforeDropKeySpaceEvent.class,
            KeyValueEvent.AfterDropKeySpaceEvent.class
        );

        template.setEventTypesToPublish(eventTypes);
        return template;
    }
}
~~~

If the application already has a `KeyValueTemplate` created by repository configuration, configure the exact template being used. Do not create an extra separate template and expect repositories to automatically publish events through that new bean.

According to the current API, `setEventTypesToPublish` accepts a set of event classes to publish; passing `null` or an empty set disables event publishing. If you also need to track individual record deletions, add `BeforeDeleteEvent.class` and `AfterDeleteEvent.class` to the configured set.

Do not confuse having a listener with guaranteeing that events are published. A listener may be registered while the template is not wired to a publisher or the event type has been excluded from the publishing configuration.

## 5. Before and After Order When Dropping a Keyspace

For `KeyValueTemplate.delete(Product.class)`, the conceptual processing sequence is as follows:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Template as KeyValueTemplate
    participant Events as ApplicationEventPublisher
    participant Adapter as KeyValueAdapter

    App->>Template: delete(Product.class)
    Template->>Template: Resolve keyspace
    Template->>Events: BeforeDropKeySpaceEvent
    Template->>Adapter: deleteAllOf(keyspace)
    Adapter-->>Template: Operation completed
    Template->>Events: AfterDropKeySpaceEvent
    Template-->>App: Call finished
~~~

The before event is published before the adapter keyspace deletion call. The after event is published after the adapter call returns. If the adapter throws an exception during deletion, the execution flow may not reach the after-event publishing step.

Event publishing order inside the template call does not equate to completion order of all listeners if the application configures an asynchronous event multicaster. With default synchronous listeners, listener execution runs within the event-publishing flow; when adding an executor or async mechanism, listeners may finish after the storage operation has already continued. If you need guaranteed ordering for a business workflow, design a dedicated coordination mechanism instead of relying on listener timing.

## 6. What Should BeforeDrop and AfterDrop Be Used For?

**BeforeDropKeySpaceEvent** is suitable for tasks that need to run as the drop operation is about to begin:

- Recording the keyspace and entity type about to be deleted.
- Sending operational alerts or incrementing metrics on drop requests.
- Preparing a snapshot if the application has its own data read and storage mechanism.
- Recording the user requesting the drop if user context is passed through an appropriate business mechanism.

**AfterDropKeySpaceEvent** is suitable for tasks after the adapter has completed the operation:

- Clearing or refreshing related caches.
- Recording metrics on keyspace drop counts.
- Sending notifications to other components.
- Updating coordination state for a data cleanup job.

Events only carry the keyspace and entity type; they do not automatically know which user requested the operation or the business reason. If you need that information, record it in the service before calling the template or pass context through a separate audit mechanism.

## 7. Limitations: Events Are Neither Transactions Nor a Veto Mechanism

Lifecycle events are useful for observing and coordinating work, but they do not replace data-integrity mechanisms:

- **Do not create transactions:** the before/after pair does not turn the delete operation into a rollback-capable transaction.
- **Do not restore data:** AfterDrop does not contain a copy of the deleted entities.
- **Not a business blocking mechanism:** do not use listeners as a reliable veto contract to reject a drop operation. If you must check permissions or preconditions before dropping, perform them in the service before calling the template.
- **Do not guarantee listeners finish before subsequent operations when running async:** design synchronously or confirm completion separately if post-processing is mandatory.
- **Do not guarantee durable delivery:** in-memory application events are not equivalent to a message broker or durable outbox.

With a Map-backed adapter, dropping a keyspace affects the in-memory Map of the process. Events do not make that operation durable, do not automatically retain history, and do not share notifications to other instances if they do not share the same application event context.

If audit records must not be lost, write audits to a durable store or use an appropriate outbox/message broker. If a backup is needed before dropping, take the snapshot prior to the operation and verify that the snapshot completed.

## 8. Testing Lifecycle Events

You can test events using `ApplicationEvents` in Spring Test or a test listener that records received events. Example with a simple listener:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class TestKeyspaceEventRecorder {

    private final List<String> received = new ArrayList<>();

    @EventListener
    public void onBeforeDrop(
            KeyValueEvent.BeforeDropKeySpaceEvent<?> event) {
        received.add("before:" + event.getKeyspace());
    }

    @EventListener
    public void onAfterDrop(
            KeyValueEvent.AfterDropKeySpaceEvent<?> event) {
        received.add("after:" + event.getKeyspace());
    }

    public List<String> getReceived() {
        return List.copyOf(received);
    }

    public void clear() {
        received.clear();
    }
}
~~~

In tests, seed data first, call `operations.delete(Product.class)`, and then verify:

1. The listener receives the before event with the expected keyspace.
2. The listener receives the after event with the same keyspace.
3. Data in the keyspace has been deleted after the operation.
4. Deleting a single ID only publishes the ID-based delete event pair, not a keyspace drop event.
5. When an event type is disabled in template configuration, the listener does not receive that event type.

If using asynchronous listeners, synchronize tests with a latch or bounded wait mechanism; do not use fixed sleeps, which easily lead to flaky tests.

## 9. Implementation Checklist

- [ ] Determine whether the operation deletes a single ID or drops the entire keyspace.
- [ ] Use `BeforeDropKeySpaceEvent` and `AfterDropKeySpaceEvent` for keyspace drop operations.
- [ ] Read the keyspace via `getKeyspace()` and the entity type via `getSource()`.
- [ ] Ensure `KeyValueTemplate` is wired with `ApplicationEventPublisher`.
- [ ] Check whether `setEventTypesToPublish` enables both required events.
- [ ] Do not expect drop events to contain all deleted entities.
- [ ] Enforce authorization and business preconditions before calling delete.
- [ ] Do not treat events as transactions, vetoes, or durable audits.
- [ ] Test both event ordering and post-operation data state.
- [ ] If using async listeners, define how to wait for or confirm completion.

When using the right before/after event pair around keyspace drops, applications can observe the storage operation lifecycle and coordinate related tasks. Keep the decision of whether deletion is allowed in the business layer, while letting listeners focus on recording and handling appropriate side effects.

## References

- [KeyValueEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [BeforeDropKeySpaceEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.BeforeDropKeySpaceEvent.html)
- [AfterDropKeySpaceEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterDropKeySpaceEvent.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
