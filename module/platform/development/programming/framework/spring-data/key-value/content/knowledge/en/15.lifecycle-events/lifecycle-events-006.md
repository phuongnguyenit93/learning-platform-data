# Reading Keys, Keyspaces, Data Types, and Event Payloads

In Spring Data KeyValue, an entity is typically identified by a keyspace and a key (ID). When a storage operation emits an event, the accompanying metadata tells listeners which data group, which key, which entity type, and which payload the event relates to.

Reading this information accurately is essential when building audit logs, data synchronization, cache invalidation, monitoring, or integration with other components. However, you must separate **identifying metadata** from the **entity payload**, and clearly determine whether the event comes from Spring Data infrastructure, the adapter, or the application itself.

An event can carry the following information:

- **Keyspace:** the logical group containing the record, e.g., customers.
- **Key / ID:** the record identifier within the keyspace, e.g., cus-001.
- **Type:** the related entity type, e.g., Customer.
- **Value / payload:** the entity data or operation-describing data.
- **Source / operation:** the component that published the event or the operation type, if provided by the event contract.

Not every adapter publishes the same event types or provides the same payloads. Verify the event contract of your adapter and Spring Data KeyValue version before relying on any specific accessor.

## 1. Distinguishing Key, Keyspace, Type, and Value

Suppose the application stores a customer:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;
}
```

For an entity with ID cus-001, the logical metadata can be understood as follows:

| Component | Example Value | Meaning |
|---|---|---|
| Keyspace | customers | Logical group of the Customer entity |
| Key / ID | cus-001 | Record identifier within the keyspace |
| Type | Customer.class | Java class of the entity |
| Value | Customer instance | Entity data stored or involved in the operation |

The keyspace and key pair forms the logical identifier:

```text
("customers", "cus-001")
```

An Order entity could have the same key cus-001 while residing in the orders keyspace. Therefore, logging only the key and omitting the keyspace can prevent logs or downstream systems from distinguishing the two records.

Type and value also differ. Type identifies the data class; value is the instance holding the actual data. The payload may be an entity, a projection, a data structure, or even absent if the event only describes a deletion.

## 2. Events in Spring and Spring Data KeyValue

Spring `ApplicationEvent` is a messaging mechanism scoped to an `ApplicationContext`. Event publishers use `ApplicationEventPublisher`; listeners can receive events via `@EventListener` or by implementing `ApplicationListener`.

In Spring Data, modules and adapters can publish their own events to notify about storage operations. An event from the KeyValue infrastructure can carry keyspace, key/ID, and related data metadata. However, do not infer that every save, insert, update, delete command or every adapter emits the exact same sequence of events.

Distinguish three sources of events:

1. **Store/infrastructure event:** emitted by the module or adapter according to its own contract.
2. **Domain event:** published by an aggregate or domain model, typically via Spring Data's repository domain events mechanism.
3. **Application-published event:** published by a service when a business action completes or reaches a specific milestone.

General flow:

```mermaid
flowchart TD
    A["Service / Repository"]
    B["KeyValueTemplate"]
    C["KeyValueAdapter"]
    D["Storage backend"]
    E["Event publisher"]
    F["ApplicationEvent"]
    G["@EventListener"]
    H["Audit / cache / integration"]

    A --> B --> C --> D
    B -. "if infrastructure publishes event" .-> E
    C -. "if adapter publishes event" .-> E
    A -. "domain/application event" .-> E
    E --> F --> G --> H
```

The diagram shows that events can be published at multiple layers. Where and when an event is published depends on the implementation. Do not assume an event is always published after data is durably committed, especially when the adapter only stores data in memory or lacks transactions.

## 3. Reading Metadata from KeyValueEvent

When the Spring Data KeyValue version or adapter in use provides `KeyValueEvent`, treat that event as a module-specific data contract. The fields to inspect are keyspace, key/ID, type, and value.

A listener can be written like this:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class KeyValueEventLogger {

    @EventListener
    public void onKeyValueEvent(KeyValueEvent event) {

        String keyspace = event.getKeyspace();
        Object key = event.getKey();
        Object value = event.getValue();

        Class<?> valueType =
                value == null ? null : value.getClass();

        System.out.println("Keyspace: " + keyspace);
        System.out.println("Key: " + key);
        System.out.println("Type: "
                + (valueType == null ? "unknown" : valueType.getName()));
        System.out.println("Value: " + value);
    }
}
```

Exact accessor names should be verified against the Javadoc for the release train in use. Some APIs may name the identifier ID rather than key; use the corresponding accessor provided by the event class. If the event includes dedicated type metadata, prefer that metadata over inferring the type from the payload, since the payload may be null or not the original entity.

Do not cast the payload to Customer before checking its type. An event may relate to multiple entities or a delete operation that carries no full entity.

Safe type-checking example:

```java
Object value = event.getValue();

if (value instanceof Customer customer) {
    System.out.println(customer.getEmail());
}
```

If the payload is null or a type other than Customer, the listener can still process metadata without throwing `ClassCastException`.

## 4. Analyzing Payloads and Data Types

The payload is not always a complete entity. Depending on the event type and publishing time, value can be:

- The entity before saving.
- The entity after conversion or update.
- The value read from the backend.
- An ID or minimal data for the event.
- Null for certain operations or payload-free events.

Therefore, listeners should check the payload before reading properties:

```java
if (value == null) {
    // Process metadata only: keyspace, key, and operation type.
    return;
}

if (value instanceof Customer customer) {
    auditCustomer(customer.getId(), customer.getEmail());
}
```

If the event has an explicit type field, use that field to identify the entity type even when the payload is absent. If there is no type metadata, `value.getClass()` only reveals the runtime class of the attached object, which is not necessarily the original persistent entity class if the payload was converted to a DTO or wrapper.

Do not blindly serialize payloads for logging. Entities may contain emails, phone numbers, tokens, or private information. Select an allowlisted set of fields to record and mask sensitive data.

## 5. Registering Listeners with @EventListener

`@EventListener` is a concise way to listen for events in the Spring ApplicationContext:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerLifecycleListener {

    @EventListener
    public void onCustomerEvent(CustomerChangedEvent event) {
        System.out.println(
                event.keyspace() + "/" + event.key()
        );
    }
}
```

Spring detects listener beans when component scanning is active. When a matching event is published in the ApplicationContext, the listener method is invoked.

A listener can accept a specific event rather than every ApplicationEvent. This reduces type-checking branches and makes the listener's contract clearer.

If you need to handle multiple distinct events, declare multiple listener methods or use a method accepting a common interface/base type implemented by those events. Avoid an overly broad generic listener that has to manually parse many unrelated types.

## 6. Defining Custom Events with Full Metadata

If the current adapter does not emit events containing the metadata your application needs, define explicit application events at the service layer. Example using a Java record:

```java
public record CustomerChangedEvent(
        String keyspace,
        Object key,
        Class<?> valueType,
        Customer value,
        ChangeKind changeKind
) {
}
```

Enum describing the change type:

```java
public enum ChangeKind {
    CREATED,
    UPDATED,
    DELETED
}
```

The service publishes the event after the save operation succeeds per the adapter's contract:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;
    private final ApplicationEventPublisher publisher;

    public CustomerService(
            CustomerRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    public Customer save(Customer customer) {
        Customer saved = repository.save(customer);

        publisher.publishEvent(
                new CustomerChangedEvent(
                        "customers",
                        saved.getId(),
                        saved.getClass(),
                        saved,
                        ChangeKind.UPDATED
                )
        );

        return saved;
    }
}
```

The example above illustrates an application event published by a service. In a real application, determine `CREATED` vs. `UPDATED` from business rules or pre-save state; the snippet uses `UPDATED` simply as an illustrative value.

For delete operations, the entity payload may no longer be available afterward. If listeners need data prior to deletion, the service should read the entity first, perform the delete, and then publish an event with an appropriate snapshot payload. If only metadata is required, the event can carry keyspace, key, type, and changeKind without the full entity.

## 7. Distinguishing Domain Events from Store Events

A domain event expresses something meaningful in the business domain, such as `CustomerRegistered` or `OrderCancelled`. A store event describes a storage-layer operation, such as a key being written or deleted.

| Criterion | Domain event | Store/infrastructure event |
|---|---|---|
| Meaning | Something that occurred in the business domain | An operation or change at the storage layer |
| Source | Aggregate/service/domain layer | Spring Data module or adapter |
| Payload | Business data needed by consumers | Keyspace, key, type, value, or operation metadata |
| Backend coupling | Lower | May depend on the adapter |
| Example | CustomerRegistered | KeyValueEvent |
| Typical consumers | Notifications, workflows, integrations | Technical audits, cache invalidation, monitoring |

Spring Data repositories support domain events via `@DomainEvents` and `@AfterDomainEventPublication` on suitable aggregates. This mechanism lets repositories publish domain events supplied by an aggregate when relevant repository operations are called.

Example:

```java
import java.util.Collection;
import java.util.List;

import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer extends AbstractAggregateRoot<Customer> {

    @Id
    private String id;

    private String email;

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;

        registerEvent(new CustomerRegistered(id, email));
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

In this example, `CustomerRegistered` is a domain event. `AbstractAggregateRoot` holds registered events and exposes them to repository infrastructure per the Spring Data contract. Verify that the repository implementation you use supports the domain events mechanism in your project's version.

Do not use domain events to replace keyspace/key metadata when consumers need storage details. Conversely, do not couple domain consumers to a technical event solely because it is emitted after a write operation.

## 8. Event Timing and Consistency

By default, `ApplicationEventPublisher` publishes events synchronously within the ApplicationContext. Listeners may execute immediately inside the `publishEvent` call flow. This means:

- A slow listener can slow down the calling operation.
- Exceptions from synchronous listeners can affect the execution flow depending on the multicaster and configuration.
- An event published after a save call does not automatically guarantee that data has committed in an outer transaction.
- If the save operation is non-transactional, the event only reflects the point in program execution where the publisher was called.

If the application uses a transaction manager and requires listeners to run only after commit, you can use `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
public class CustomerAfterCommitListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCustomerChanged(CustomerChangedEvent event) {
        // Process only after commit when an appropriate transaction exists.
    }
}
```

This mechanism is meaningful only when the event is published inside a Spring-managed transaction with suitable transaction synchronization. If no transaction is active, a transactional listener may not execute as expected; check the `fallbackExecution` setting if you also want to handle that case.

`MapKeyValueAdapter` stores data in memory and does not provide durable transactions by itself. Do not use `AFTER_COMMIT` to infer that the Map adapter supports rollback or guarantees durability.

## 9. Asynchronous Listeners and Processing Order

You can run listeners asynchronously with `@Async` if the application enables async processing:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.context.event.EventListener;

@Component
public class CustomerAsyncListener {

    @Async
    @EventListener
    public void onCustomerChanged(CustomerChangedEvent event) {
        // Example: send information to a secondary system.
    }
}
```

Async processing must be enabled with `@EnableAsync` in Spring configuration. When a listener runs asynchronously:

- The thread calling the publisher does not wait for the listener to finish.
- Processing order across multiple events is not guaranteed unless the executor is configured accordingly.
- Exceptions in the listener do not propagate back to the caller as with synchronous listeners.
- The application must manage the executor, queue, retries, and shutdown.

If an event is critical and must not be lost when the application stops, in-memory `ApplicationEvent` is insufficient. Consider a transactional outbox, message broker, or durable event store suited to your system architecture.

## 10. Type Checking and Safe Payload Handling

A listener should validate the data type before using the payload:

```java
@EventListener
public void onCustomerChanged(CustomerChangedEvent event) {

    if (!Customer.class.equals(event.valueType())) {
        return;
    }

    Customer customer = event.value();

    if (customer == null) {
        return;
    }

    audit(event.keyspace(), event.key(), customer.getId());
}
```

With self-defined events, type and payload are controlled by the application. If events come from an adapter, read type metadata or check `instanceof` according to the actual contract.

Do not use a class name from an untrusted string to load a class via reflection. If events travel through a message broker, use a schema or an allowlist of defined types, and validate the payload before deserializing.

When multi-version compatibility is needed, avoid coupling consumers to specific implementation class names. Create an application-level event interface to standardize the keyspace, key, type, and payload needed by consumers.

## 11. Testing Event Listeners

Tests should confirm that listeners read metadata and payloads accurately. For service-published application events, you can verify that the publisher was invoked with the expected event:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class CustomerServiceTest {

    @Test
    void publishesCustomerChangedEventAfterSave() {
        Customer saved =
                new Customer("cus-001", "an@example.com");

        when(repository.save(any(Customer.class))).thenReturn(saved);

        service.save(saved);

        verify(publisher).publishEvent(
                argThat(event ->
                        event instanceof CustomerChangedEvent changed
                        && "customers".equals(changed.keyspace())
                        && "cus-001".equals(changed.key())
                        && changed.valueType().equals(Customer.class)
                )
        );
    }
}
```

This is an illustrative example; the test fixture must initialize the repository, publisher, and service with the appropriate mocks. The test also needs to import the Mockito matchers used.

When testing adapter-emitted events, use the module's real `ApplicationContext` and adapter. Explicitly verify which operations emit events, when events are published, what values the payload holds, and how missing keys behave.

Cases to verify:

| Case | What to Confirm |
|---|---|
| Write entity | Correct keyspace, key, and type |
| Read entity | Payload has correct type and data |
| Delete entity | Event includes key and keyspace even if payload may be absent |
| Non-existent key | Whether an event is published per contract |
| Two keyspaces sharing an ID | Listener distinguishes using both keyspace and key |
| Null payload | Listener does not throw NullPointerException |
| Non-Customer event | Listener does not perform an invalid cast |
| Synchronous listener error | Failure behavior of the publishing flow is well understood |
| Async listener error | Errors are logged/monitored/retried as designed |

## 12. Limitations of Events When Using the Map Adapter

`MapKeyValueAdapter` holds data in a Map within the JVM process. Events published in the ApplicationContext are also process-internal messages unless the application forwards them to an external system.

Limitations include:

- Restarting the JVM loses Map data.
- In-memory events are not automatically persisted for replay after restart.
- Multiple instances do not automatically share events or Maps.
- A successful listener does not mean data has been backed up or durably committed.
- Events do not replace cross-instance synchronization mechanisms.

If the application needs durable audits, write audit records to an appropriate persistent store or send events through a message broker. If you need to guarantee events are emitted only when data commits, design a transaction/outbox solution per backend capabilities; the Map adapter provides no such guarantee.

## 13. Common Errors When Reading Events

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Empty keyspace | Event does not carry keyspace or listener uses wrong event type | Check the contract and event source |
| Logging only key fails to distinguish records | Omitting keyspace | Always record the keyspace + key pair |
| Type differs from expected entity | Payload is a DTO/wrapper or event belongs to another type | Use type metadata and check instanceof |
| Null payload | Event only carries metadata or delete operation does not retain entity | Design listeners to accept an absent payload |
| Events not received | Adapter does not publish events or listener is outside the same ApplicationContext | Check publisher, adapter, and component scan |
| Listener runs before commit | Using synchronous ApplicationEvent instead of a transactional listener | Use transaction events when the backend supports transactions |
| Events lost after restart | Events reside only in memory | Use an outbox or broker if durability is required |
| Listener slows down save operations | Listener runs synchronously and performs slow work | Move suitable work to async or a queue |
| Duplicate events | Retries or multiple layers publishing the same action | Design idempotent consumers using an event ID/business key |

## 14. Workflow for Reading and Processing an Event

1. Identify whether the event is emitted by Spring Data infrastructure, the adapter, or a service.
2. Check the event class and accessors in the exact dependency version.
3. Read the keyspace and key/ID to identify the record.
4. Read type metadata if present; otherwise, inspect the payload's runtime type.
5. Check for a null payload before casting or accessing properties.
6. Extract only the fields needed by the listener.
7. Avoid logging sensitive payloads or deserializing arbitrary types.
8. Determine whether the event is emitted synchronously, asynchronously, or after transaction commit.
9. Write idempotent listeners if duplicate events are possible.
10. Test valid events, null payloads, other types, and non-existent keys.
11. If zero event loss must be guaranteed, use a durable event publishing and storage mechanism.
12. Document explicitly which adapter actually emits events; do not infer this from repository save succeeding.

In Spring Data KeyValue, the keyspace and key identify the record, the type indicates the data class, and the payload holds the data associated with the event. Reading all four parts lets listeners handle the right entity and the right data group. By separating infrastructure events from domain events, verifying adapter contracts, and designing safe consumers, applications can use events for auditing, synchronization, and integration without relying on false assumptions about the data lifecycle.
