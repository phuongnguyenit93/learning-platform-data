# Registering ApplicationListener or @EventListener

In the **SPRING_DATA_KEY_VALUE** module, Spring Data KeyValue manages entities through `KeyValueTemplate`, repositories, keyspaces, and adapters. At certain points in the storage lifecycle, the infrastructure can publish events so applications react when entities are saved or deleted. Spring Framework provides two common ways to register listeners: implementing `ApplicationListener` or annotating a method with `@EventListener`.

Listeners help decouple post-operation reactions from the service that performs the storage operation. For example, an application can log, update a counter, invalidate a cache, or emit an internal notification after an entity is saved. Choose the right event type and processing timing; listeners do not substitute for transactions, retry mechanisms, or durable queues.

## 1. Lifecycle Events in Spring

Spring uses the application event mechanism so one component can publish an event and other components can subscribe to receive it. The publishing component typically uses `ApplicationEventPublisher`; listeners receive the event when the publisher sends it into `ApplicationContext`.

With Spring Data, lifecycle events can represent milestones such as before saving, after saving, or after deleting. Exact event names and sets depend on the Spring Data module and version in use. For a KeyValue adapter, verify which events the `KeyValueTemplate`/adapter actually publishes before choosing a listener.

General flow:

```mermaid
flowchart TD
    A[Service calls Repository or KeyValueTemplate] --> B[Spring Data executes operation]
    B --> C[ApplicationEventPublisher publishes event if supported]
    C --> D[ApplicationContext dispatches event]
    D --> E[ApplicationListener]
    D --> F[@EventListener]
    E --> G[Log / cache / metric / internal processing]
    F --> G
```

A listener receives an event only when the actual operation and configuration publish that event, the publisher is wired to the Spring context, and the listener bean is registered.

## 2. Distinguishing ApplicationListener and @EventListener

| Registration Method | How It Works | When Appropriate |
|---|---|---|
| `ApplicationListener<E>` | A bean implements the interface and defines `onApplicationEvent` | Well-structured listeners needing a specific event type or reusable as a standalone bean |
| `@EventListener` | Marks a method in a bean; Spring registers the method as a listener | Concise handlers where a single bean can host multiple event-handling methods |

Both approaches use Spring's event mechanism. Typically, choose only one approach for the same logic. If you register both types of listeners for the same event, the logic may execute twice.

## 3. Registering a Listener via ApplicationListener

An interface-based listener implements `ApplicationListener` and specifies the event type to receive. The example below illustrates receiving an event after saving an entity; exact imports and event types should be verified against the Spring Data KeyValue version in your project:

```java
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.AfterSaveEvent;

@Component
public class CustomerSavedListener
        implements ApplicationListener<AfterSaveEvent> {

    @Override
    public void onApplicationEvent(AfterSaveEvent event) {
        Object savedObject = event.getSource();
        // Log or perform lightweight internal processing
    }
}
```

`@Component` lets component scanning register the listener as a bean. The listener declares the event type it receives; if you need to handle a specific entity type, check the event payload or use an event filtering mechanism compatible with your version's API.

If the listener only cares about a single entity type while the event does not provide a matching generic type, you can check the source object's type:

```java
@Override
public void onApplicationEvent(AfterSaveEvent event) {
    Object source = event.getSource();

    if (source instanceof Customer customer) {
        // Customer-specific handling
    }
}
```

Avoid long-running tasks or external system calls inside synchronous listeners if they increase save latency. When heavy processing is required, offload the work to an executor, message broker, or appropriate background processing mechanism.

## 4. Registering a Listener via @EventListener

`@EventListener` lets you annotate an event-handling method directly. The bean containing the method must still be managed by Spring, usually via `@Component` or `@Service`.

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.AfterSaveEvent;

@Component
public class CustomerEventHandlers {

    @EventListener
    public void onCustomerSaved(AfterSaveEvent event) {
        Object source = event.getSource();

        if (source instanceof Customer customer) {
            // Log, update metrics, or perform internal processing
        }
    }
}
```

Spring detects `@EventListener` methods on the bean and registers them with the application context's event multicaster. You do not need to manually build an `ApplicationListener` for this method.

If the event type is well-defined, you can declare the parameter directly with that event type. This makes handlers easier to read and avoids filtering multiple event types in the same method.

## 5. Choosing Events by Lifecycle Timing

Event names reflect when the listener is invoked. For store-supported lifecycle events, common groups have the following meanings:

| Timing | Processing Purpose | Notes |
|---|---|---|
| Before conversion/save | Normalize or inspect data before writing | Do not use listeners to replace primary business validation |
| Before adapter write | Observe data about to be saved | Do not assume every store publishes this event |
| After successful save | Logging, metrics, or cache invalidation requests | Verify the save completed according to the event contract |
| After delete | Cache cleanup or secondary state updates | Check whether the event carries an entity, ID, or keyspace |

Some Spring Data modules use events like `BeforeSaveEvent` and `AfterSaveEvent`; other modules or adapters may have different names and payloads. Do not copy event names from Spring Data MongoDB, Redis, or JDBC into KeyValue without checking the API of the exact dependency.

## 6. Registering Handlers for Multiple Events

A single bean can contain multiple `@EventListener` methods, each accepting one event type:

```java
@Component
public class CustomerLifecycleHandlers {

    @EventListener
    public void afterCustomerSaved(AfterSaveEvent event) {
        if (event.getSource() instanceof Customer customer) {
            // Post-save handling
        }
    }

    @EventListener
    public void afterCustomerDeleted(AfterDeleteEvent event) {
        Object source = event.getSource();
        // Post-delete handling based on the payload provided by the event
    }
}
```

This snippet illustrates how to organize handlers when the version in use provides the corresponding events. Confirm the package, class names, generic types, and `source` contents of the event before compiling. If the adapter does not publish delete events, the corresponding handler will not be invoked.

Avoid combining every event into one large method with multiple `instanceof` branches when behaviors serve different purposes. Small handlers are easier to test and trace.

## 7. Ensuring the Publisher Is Connected to ApplicationContext

A listener may be properly registered yet still receive no events if the publishing site does not use Spring's publisher. In Spring-managed beans, `ApplicationEventPublisher` can be injected:

```java
@Component
public class CustomerEventPublisher {

    private final ApplicationEventPublisher publisher;

    public CustomerEventPublisher(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void publishCustomerSaved(Customer customer) {
        publisher.publishEvent(new CustomerSavedApplicationEvent(customer));
    }
}
```

The example above uses an application-defined custom application event. It illustrates Spring's event publishing mechanism and does not imply Spring Data KeyValue automatically emits `CustomerSavedApplicationEvent`.

For events emitted by Spring Data KeyValue, the template/adapter must be configured to publish events into the application context according to the version's API. When using Spring Boot configuration or manually created template beans, check how `ApplicationEventPublisher` is attached to the template and adapter. Do not assume events will automatically appear solely because a listener has `@Component`.

## 8. Distinguishing Spring Data Events from Custom Application Events

The two types of events serve different goals:

| Event Type | Published By | Example Purpose |
|---|---|---|
| Spring Data lifecycle event | Spring Data/template/adapter infrastructure when a storage operation reaches a milestone | Observing before/after save or delete |
| Custom application event | Application code proactively publishing via `ApplicationEventPublisher` | Signaling business milestones such as customer registration, order approval, or config change |

Do not use persistence lifecycle events to represent every business event. A `save` operation may just be saving a draft or performing a technical update, not necessarily meaning a business process has completed.

If you need to signal "customer activated" or "order approved," the business service should publish an event whose name and payload accurately express that event after business rules succeed.

## 9. Processing Order and Synchronicity

Under Spring's default configuration, the event multicaster typically invokes listeners synchronously on the publishing thread unless configured otherwise. In that case, listener execution time can directly affect the completion time of the save operation.

For example, if `AfterSaveEvent` is published within a repository call flow, a listener sending emails or making slow HTTP calls can slow down the entity save request. If a listener throws an exception, that exception may propagate back to the publisher depending on the event multicaster and how the framework invokes listeners.

Principles to apply:

1. Keep synchronous listeners short and low-risk.
2. Do not place critical business validation exclusively inside a post-save listener.
3. Do not assume ordering across multiple listeners unless the application explicitly configures ordering.
4. When using `@Order`, use it only when an actual ordering dependency exists and is tested.
5. For asynchronous processing, define context propagation, exception handling, and retry strategies.

You can annotate an `@EventListener` method with `@Async` if the application has enabled async processing and configured an executor:

```java
@Async
@EventListener
public void onCustomerSaved(AfterSaveEvent event) {
    // Background processing; does not block the event-publishing thread
}
```

`@Async` changes execution timing and how exceptions are observed. It does not guarantee events are durably stored or automatically retried if the application stops abruptly.

## 10. Listeners Do Not Replace Transactions or Outboxes

In-process application events are normally only an internal notification mechanism. If the application stores data in a Map adapter, both data and events depend on the process lifecycle; they are not durably persisted.

Even when the backend has transactions, publishing events before/after a transaction requires careful consideration. A listener running before commit may observe uncommitted data; a listener running after a repository method returns does not inherently mean an outer transaction has committed.

For business workflows that must reliably emit notifications to other systems, consider transaction-bound events or a transactional outbox when the backend supports the required transactions and durability. With an in-memory Map adapter, you cannot rely on it to provide durable outbox guarantees across restarts.

## 11. Testing ApplicationListener and @EventListener

Listener tests should verify that the expected event type is received and the intended behavior executes. You can test a listener directly by constructing an event matching the API:

```java
@Test
void listenerHandlesCustomerSavedEvent() {
    CustomerSavedListener listener = new CustomerSavedListener();
    Customer customer = new Customer("cus-1001", "Lan", "ACTIVE");

    AfterSaveEvent event = createAfterSaveEventForTest(customer);

    listener.onApplicationEvent(event);

    // Assert observable listener behavior
}
```

Here `createAfterSaveEventForTest` represents creating the event using the real constructor of the version in use; do not guess the constructor because the payload may include the entity, keyspace, or ID.

For `@EventListener`, use a Spring test context to confirm the bean is detected and the method is invoked:

```java
@SpringBootTest
class CustomerEventHandlerTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void publishesApplicationEvent() {
        publisher.publishEvent(new CustomerSavedApplicationEvent(
                new Customer("cus-1001", "Lan", "ACTIVE")
        ));

        // Assert listener handles the custom event
    }
}
```

For Spring Data lifecycle events, test through real operations on the configured template/repository and adapter. This verifies both publisher wiring and when events are published. You can use a spy or a collector bean to observe events without relying on logs.

Scenarios to verify:

- The listener bean is registered in the application context.
- The right event is published when executing the corresponding operation.
- The event carries the payload matching your version's API.
- Events are not processed twice due to duplicate listener registrations.
- Listener exceptions have the designed effect.
- Async listeners are tested with an appropriate wait mechanism rather than arbitrary sleeps.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Listener is not invoked | Bean is outside component scan or method is not registered | Check application context and package scanning |
| Listener is registered but receives no events | Template/adapter does not publish events or publisher is not attached | Check event publisher configuration and actual operations |
| Wrong event type | Using an event from another Spring Data module | Cross-check the package and API of the Spring Data KeyValue version in use |
| Handler receives event but cannot extract expected entity | Event payload/source differs from assumptions | Inspect constructor, getters, and event contents |
| Logic executes twice | Same logic registered via both ApplicationListener and @EventListener | Remove duplicate registration or separate responsibilities clearly |
| Data save request is slow | Synchronous listener performs heavy work | Shorten the handler or move work to background processing |
| Listener exception causes caller operation to fail | Exception propagates back from listener | Define exception policy and transaction boundaries |
| Events lost on restart | Using in-memory application events as a durable messaging mechanism | Use a suitable broker/outbox if durability guarantees are needed |

## 13. Listener Registration Workflow

When integrating a listener into a Spring Data KeyValue application, follow this sequence:

1. Identify which lifecycle events are actually published by the template/adapter in your version.
2. Choose `ApplicationListener` for interface-based listeners or `@EventListener` for method-based handlers.
3. Register the listener bean via component scanning or explicit bean configuration.
4. Verify that `ApplicationEventPublisher` is wired to the event-publishing infrastructure.
5. Process only payloads that the event actually provides; check entity, ID, or keyspace per the API.
6. Keep handlers short; use async/executors if work may be long-running.
7. Separate custom business events from persistence lifecycle events.
8. Test with real operations to confirm events are published once and at the expected time.
9. If durable notifications across systems are needed, choose a broker/outbox and backend with appropriate guarantees.

`ApplicationListener` and `@EventListener` are two ways to subscribe to events in Spring. They help applications react to lifecycle milestones emitted by Spring Data KeyValue/adapters, while also allowing business code to publish custom events. Verify the exact event types and publisher for your version, keep listeners concise, and design separate transaction or durable messaging mechanisms when business requirements demand them.
