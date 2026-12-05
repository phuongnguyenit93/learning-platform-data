# Recording Data Changes via KeyValueEvent

## Context and Objective

A customer management application needs to record data changes to support auditing, operational monitoring, and incident investigation. When a customer is added, updated, or deleted, the application needs to store the operation, keyspace, ID, and a snapshot of the relevant business fields.

Spring Data KeyValue provides `KeyValueEvent` to notify listeners about operations performed by `KeyValueTemplate`. These events are published through Spring's `ApplicationEventPublisher`; applications can register listeners with `@EventListener`. `KeyValueTemplate.setEventTypesToPublish(...)` lets you choose which event types are published.

This capstone builds a complete flow for the `customers` keyspace:

1. Configure `KeyValueTemplate` with the Map adapter and enable only after-insert, after-update, and after-delete events.
2. Create the `Customer` entity and a service operating through `KeyValueOperations`.
3. Listen for events, filtering by the exact keyspace and entity type.
4. Convert the payload into an immutable snapshot and write it to an audit recorder.
5. Test the create, update, and delete sequence to verify audit entries are created properly.

In the example, the audit recorder uses memory to focus on how events work. This audit data will be lost when the application restarts; the end of the guide explains how to move to durable storage.

## 1. Architecture of the Practice Exercise

```mermaid
flowchart TD
    A[CustomerService] --> B[KeyValueOperations]
    B --> C[KeyValueTemplate]
    C --> D[MapKeyValueAdapter]
    D --> E[Keyspace customers]
    C --> F[ApplicationEventPublisher]
    F --> G[CustomerAuditListener]
    G --> H[CustomerAuditRecorder]
    H --> I[Audit entries in memory]
```

`KeyValueTemplate` both performs data operations through the adapter and publishes configured `KeyValueEvent`s. The listener receives events and writes audit records into a separate component. The audit recorder does not write back through the same template, avoiding a recursive chain of events when saving audit records themselves.

Each class has a distinct responsibility:

| Component | Responsibility |
| --- | --- |
| `Customer` | Entity stored in the `customers` keyspace |
| `CustomerService` | Performs create, update, and delete via `KeyValueOperations` |
| `KeyValueTemplate` | Coordinates operations and publishes allowed events |
| `CustomerAuditListener` | Filters and interprets Customer events |
| `CustomerAuditRecorder` | Stores normalized audit entries |
| `CustomerSnapshot` | Immutable snapshot of data permitted for auditing |

## 2. Configuring KeyValueTemplate and the Event Allowlist

Only successful data changes need to be recorded, so configure these three events:

- `AfterInsertEvent`: after inserting an entity.
- `AfterUpdateEvent`: after updating an entity.
- `AfterDeleteEvent`: after deleting an entity.

Do not enable `AfterGetEvent` because reading data is not a change that requires auditing in this exercise. `Before...` events are also unnecessary because the audit needs to reflect the outcome of the operation.

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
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

Spring manages `KeyValueTemplate` as a bean and supplies `ApplicationEventPublisher` through the template's aware mechanism. The service can inject `KeyValueOperations` because `KeyValueTemplate` implements that interface.

If the application performs CRUD through repositories, the Map repository configuration must reference this exact template bean, for example `@EnableMapRepositories(keyValueTemplateRef = "keyValueTemplate")`. When a repository uses a different template, the event allowlist configured on the bean above will not automatically apply to that repository's operations. In this capstone, the service calls `KeyValueOperations` directly to make the execution path of each operation explicit.

Events are published by operations going through `KeyValueTemplate`. If code calls `KeyValueAdapter` or a native client directly, that path bypasses the template and does not automatically emit template `KeyValueEvent`s.

If you need to record dropping an entire keyspace, you can add `KeyValueEvent.AfterDropKeySpaceEvent.class`. That event represents a drop-keyspace operation; it is not equivalent to an individual delete event for each entity.

## 3. Creating the Customer Entity

The entity has an explicit ID and a fixed keyspace:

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

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

`@KeySpace("customers")` defines the storage namespace; `@Id` marks the property used as the key. In this capstone, the ID is assigned by the service so the examples are easy to follow.

## 4. Creating CustomerService Using KeyValueOperations

The service uses the explicit operations of the KeyValue API. This makes it clear exactly which operation triggers each event:

```java
import java.util.UUID;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer create(String fullName, String email) {
        String id = UUID.randomUUID().toString();
        Customer customer = new Customer(id, fullName, email);

        return operations.insert(id, customer);
    }

    public Customer updateEmail(String id, String newEmail) {
        Customer current = operations.findById(id, Customer.class)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        Customer updated = new Customer(
                current.getId(), current.getFullName(), newEmail);

        return operations.update(id, updated);
    }

    public void delete(String id) {
        Customer deleted = operations.delete(id, Customer.class);

        if (deleted == null) {
            throw new CustomerNotFoundException(id);
        }
    }
}
```

`CustomerNotFoundException` is an application-defined runtime exception, for example:

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found: " + id);
    }
}
```

`insert(id, customer)` creates a new entry; `update(id, customer)` replaces the value at the key; `delete(id, Customer.class)` deletes an entity and returns the deleted value or `null` if not found.

When updating, the service creates a new object rather than mutating the object just read. This allows update events to carry clearer before and after values, avoiding mutating the old object via the same reference before the template writes the new value.

## 5. Defining the Audit Snapshot and Audit Entry

Do not store the entire entity directly in the audit log. An entity may contain sensitive fields or mutable objects. Instead, select the fields permitted to be recorded and copy them into an immutable record:

```java
public record CustomerSnapshot(
        String id,
        String fullName,
        String email) {
}
```

The audit entry records the action, keyspace, key, timestamp, and before/after snapshots:

```java
import java.time.Instant;

public record CustomerAuditEntry(
        String action,
        String keyspace,
        String key,
        Instant occurredAt,
        CustomerSnapshot before,
        CustomerSnapshot after) {
}
```

Exercise conventions:

| Event | `action` | `before` | `after` |
| --- | --- | --- | --- |
| `AfterInsertEvent` | `INSERT` | `null` | Newly inserted snapshot |
| `AfterUpdateEvent` | `UPDATE` | Snapshot before update | Current snapshot |
| `AfterDeleteEvent` | `DELETE` | Newly deleted snapshot | `null` |

`before` or `after` may be null if the adapter/event does not supply the corresponding payload. The listener must handle that case instead of assuming every event always includes complete objects.

## 6. Creating the Audit Recorder

The recorder uses `ConcurrentLinkedQueue` to receive events from multiple threads. `CustomerAuditEntry` and `CustomerSnapshot` are immutable records, so once added to the queue, the listener does not share mutable entities with other consumers.

Separate the sink contract from its implementation so the queue can later be replaced with a database or message sink:

```java
public interface CustomerAuditSink {
    void append(CustomerAuditEntry entry);
}
```

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.stereotype.Component;

@Component
public class CustomerAuditRecorder implements CustomerAuditSink {

    private final ConcurrentLinkedQueue<CustomerAuditEntry> entries =
            new ConcurrentLinkedQueue<>();

    @Override
    public void append(CustomerAuditEntry entry) {
        entries.add(entry);
    }

    public List<CustomerAuditEntry> findAll() {
        return List.copyOf(entries);
    }

    public void clear() {
        entries.clear();
    }
}
```

The queue is thread-safe for concurrent appends and reads at the collection level. It does not create transactions, guarantee global business ordering across multiple threads, or persist data across restarts. This exercise uses it as a simple audit sink for the practice environment.

## 7. Writing CustomerAuditListener

The listener handles only events belonging to the `customers` keyspace and the `Customer` entity type. It snapshots the payload as soon as it receives the event:

```java
import java.time.Instant;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerAuditListener {

    private static final String CUSTOMER_KEYSPACE = "customers";

    private final CustomerAuditSink recorder;

    public CustomerAuditListener(CustomerAuditSink recorder) {
        this.recorder = recorder;
    }

    @EventListener
    public void afterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot after = snapshot(event.getPayload());

        append("INSERT", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), null, after);
    }

    @EventListener
    public void afterUpdate(KeyValueEvent.AfterUpdateEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot before = snapshot(event.before());
        CustomerSnapshot after = snapshot(event.after());

        append("UPDATE", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), before, after);
    }

    @EventListener
    public void afterDelete(KeyValueEvent.AfterDeleteEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot before = snapshot(event.getPayload());

        append("DELETE", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), before, null);
    }

    private boolean isCustomerEvent(String keyspace, Class<?> type) {
        return CUSTOMER_KEYSPACE.equals(keyspace)
                && Customer.class.isAssignableFrom(type);
    }

    private CustomerSnapshot snapshot(Object value) {
        if (!(value instanceof Customer customer)) {
            return null;
        }

        return new CustomerSnapshot(
                customer.getId(),
                customer.getFullName(),
                customer.getEmail());
    }

    private void append(
            String action,
            String keyspace,
            Object key,
            long timestamp,
            CustomerSnapshot before,
            CustomerSnapshot after) {

        recorder.append(new CustomerAuditEntry(
                action,
                keyspace,
                String.valueOf(key),
                Instant.ofEpochMilli(timestamp),
                before,
                after));
    }
}
```

APIs used in the listener:

- `getKeyspace()` retrieves the affected keyspace.
- `getType()` retrieves the entity type associated with the event.
- `getKey()` retrieves the operation's key.
- `getPayload()` retrieves the value referenced by insert/delete events.
- `before()` and `after()` on `AfterUpdateEvent` return the values before and after the update, respectively.
- `getTimestamp()` is inherited from `ApplicationEvent`.

`getPayload()` on some events and `before()`/`after()` on update may return null. The `snapshot` method handles this by returning null when the payload is not a `Customer`.

## 8. Why Filter by Keyspace and Entity Type?

A single `KeyValueTemplate` can serve multiple entity types and multiple keyspaces. If a listener simply accepts `AfterInsertEvent<?>` and audits every payload, it could record data that does not belong to the customer domain.

The following condition narrows the scope properly:

```java
return "customers".equals(keyspace)
        && Customer.class.isAssignableFrom(type);
```

Keyspace distinguishes the namespace; type distinguishes the entity class. Combining both clarifies the listener's intent and reduces reliance on class names or arbitrary payload casts.

Do not check only `event.getKeyspace().contains("customer")`; compare against the exact configured keyspace to avoid matching similarly named namespaces by mistake.

## 9. Event Flow for Create, Update, and Delete

With the current allowlist, operations are processed as follows:

```mermaid
sequenceDiagram
    participant S as CustomerService
    participant T as KeyValueTemplate
    participant A as MapKeyValueAdapter
    participant P as ApplicationEventPublisher
    participant L as CustomerAuditListener
    participant R as CustomerAuditRecorder

    S->>T: insert(id, customer)
    T->>A: put customer
    A-->>T: insert completed
    T->>P: AfterInsertEvent
    P->>L: afterInsert(event)
    L->>R: append INSERT snapshot
    T-->>S: inserted customer

    S->>T: update(id, updatedCustomer)
    T->>A: update value
    A-->>T: update completed
    T->>P: AfterUpdateEvent(before, after)
    P->>L: afterUpdate(event)
    L->>R: append UPDATE snapshots
    T-->>S: updated customer

    S->>T: delete(id, Customer.class)
    T->>A: remove key
    A-->>T: delete completed
    T->>P: AfterDeleteEvent
    P->>L: afterDelete(event)
    L->>R: append DELETE snapshot
    T-->>S: deleted customer
```

Before events are not enabled in the current configuration. After events are published once the corresponding adapter operation finishes; the listener records the state observed at that point.

## 10. Integration Testing the Full Flow

Tests must run inside a Spring application context so the template receives the publisher and the listener is registered as a bean:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerAuditIntegrationTest {

    @Autowired
    private CustomerService customerService;

    @Autowired
    private CustomerAuditRecorder auditRecorder;

    @BeforeEach
    void clearAuditEntries() {
        auditRecorder.clear();
    }

    @Test
    void recordsInsertUpdateAndDelete() {
        Customer created = customerService.create(
                "An Nguyen", "an@example.com");
        String id = created.getId();

        customerService.updateEmail(id, "new@example.com");
        customerService.delete(id);

        List<CustomerAuditEntry> entries = auditRecorder.findAll().stream()
                .filter(entry -> id.equals(entry.key()))
                .toList();

        assertThat(entries)
                .extracting(CustomerAuditEntry::action)
                .containsExactly("INSERT", "UPDATE", "DELETE");

        assertThat(entries.get(0).before()).isNull();
        assertThat(entries.get(0).after().email())
                .isEqualTo("an@example.com");
        assertThat(entries.get(1).before().email())
                .isEqualTo("an@example.com");
        assertThat(entries.get(1).after().email())
                .isEqualTo("new@example.com");
        assertThat(entries.get(2).before().email())
                .isEqualTo("new@example.com");
    }
}
```

The test uses the ID returned from `create`, so update and delete affect the exact entity just created. If you want tests to control the ID directly, you can add an overload accepting the ID:

```java
public Customer create(String id, String fullName, String email) {
    Customer customer = new Customer(id, fullName, email);
    return operations.insert(id, customer);
}
```

Then the test calls `customerService.create(id, "An Nguyen", "an@example.com")` before updating and deleting. This makes it convenient for tests to pinpoint the exact entity being tracked.

The test assumes the application event multicaster runs synchronously under the default configuration. If the application enables async listeners or uses an asynchronous multicaster, synchronize the test using a latch or Awaitility instead of reading the recorder immediately after the service call.

## 11. Testing the Event Filter

In addition to testing the CRUD flow, verify that only the selected event types are published:

| Operation | Event type | Published? |
| --- | --- | --- |
| Insert Customer | `AfterInsertEvent` | Yes |
| Update Customer | `AfterUpdateEvent` | Yes |
| Delete Customer | `AfterDeleteEvent` | Yes |
| Find Customer by ID | `AfterGetEvent` | No |
| Before insert | `BeforeInsertEvent` | No |
| Drop entire keyspace | `AfterDropKeySpaceEvent` | No in current config |

You can add a test with a mock publisher to verify the allowlist or check that the audit recorder contains no `GET` entry after the service reads an entity. Remember that the update service method calls `findById`, yet because the get event is not in the allowlist, the audit recorder receives no read event.

## 12. Avoiding Infinite Loops When Saving Audit Records

A common mistake is having a listener receive `AfterInsertEvent` and then write the audit record using the same `KeyValueTemplate` that is publishing events:

```text
AfterInsert(Customer)
  -> listener writes AuditEntry using template
      -> AfterInsert(AuditEntry)
          -> listener writes AuditEntry again
              -> ...
```

The listener in this capstone writes to `CustomerAuditRecorder`, a separate component that does not use the template. If you need to store audits in a KeyValue store, use a separate template with event publishing disabled or use an independent sink. Additionally, the listener must filter by keyspace and entity type so it does not process events from the audit entity itself.

Do not rely solely on a keyspace check to prevent loops if additional event types are configured or keyspaces change later. Separating the audit sink and filtering by entity type is a cleaner approach.

## 13. Before Events and After Events

Spring Data KeyValue defines before and after events for get, insert, update, delete, and drop keyspace.

| Group | Examples | When to use |
| --- | --- | --- |
| Before | `BeforeInsertEvent`, `BeforeUpdateEvent`, `BeforeDeleteEvent` | Observe intended operations or perform checks before the adapter runs |
| After | `AfterInsertEvent`, `AfterUpdateEvent`, `AfterDeleteEvent` | Record the outcome after the adapter operation |

Before events do not inherently provide an operation-cancellation mechanism like a validation interceptor. If a listener throws an exception in a synchronous flow, the exception can propagate to the caller, but this should not be used in place of explicitly designed validation or service policies.

After events are better suited for auditing outcomes, though they do not mean the event was committed inside a durable transaction. A Spring Data KeyValue event is an in-process application event; it does not provide transactions, an outbox, or message delivery guarantees on its own.

## 14. Listener Errors and Data Write Outcomes

With the default synchronous application event multicaster, listeners typically execute on the thread calling `publishEvent`. If a listener throws an exception, that exception can propagate back to the caller. Because after events are emitted after the adapter operation, the data may already have been written even though the service receives an exception from the listener.

Therefore:

- Keep listeners short, with minimal dependencies, and do not make slow HTTP calls on the write thread.
- Do not assume an exception from a listener means the adapter operation failed.
- If auditing is mandatory, design clear audit-write error handling and reconciliation.
- If listeners run asynchronously, accept that events arrive with delay and processing order may differ from the original operation order.

## 15. Limitations of In-Memory Auditing

`CustomerAuditRecorder` uses `ConcurrentLinkedQueue` for demonstration purposes only. Its limitations include:

- Audit entries are lost when the JVM stops or the application restarts.
- There is no shared transaction between Customer data and audit entries.
- There is no exactly-once event delivery guarantee.
- Audits are not automatically synchronized across multiple application instances.
- Entry ordering across multiple threads may reflect listener receipt order rather than global business order.
- If a listener fails or the process stops at an unfortunate moment, audit entries may be missing.

Do not use an in-memory event log as legal audit evidence or the sole source of truth for critical business workflows.

## 16. Upgrading to Durable Auditing

If long-term audit storage is needed, replace `CustomerAuditRecorder` with a `CustomerAuditSink` backed by durable storage. Depending on requirements, this can be a dedicated database, a message broker, or an outbox.

`CustomerAuditListener` depends only on `CustomerAuditSink`; `CustomerAuditRecorder` is the in-memory implementation for this exercise. You can swap in a database or message sink in production without changing the event interpretation logic.

If primary data and audit records must be written atomically, application events alone are not enough. Use a transaction/outbox in a transaction-capable backend or an equivalent atomic mechanism. If the KeyValue backend lacks transactions, explicitly document the possibility of losing one of the two writes and design retries/reconciliation.

If using a separate `KeyValueTemplate` to store audits, configure empty event publishing on that template so audit inserts do not generate `AfterInsertEvent`s. Also ensure the audit keyspace has retention policies and access controls, and avoid storing unnecessary sensitive data.

## 17. Bulk Operations and Dropping a Keyspace

This capstone only audits operations on individual customers. When an operation deletes an entire entity type, the template may publish `AfterDropKeySpaceEvent` instead of publishing an individual `AfterDeleteEvent` per key.

If business rules require auditing each deleted entity individually, design a flow that reads IDs/payloads before deletion or use the backend's native change-stream/audit features. Do not assume a bulk delete always emits one event per record.

## 18. Protecting Data in Audits

Audit records may contain personal information or sensitive data. Before writing, decide:

- Which fields are required to investigate changes.
- Which fields must be omitted or masked, such as tokens, passwords, secrets, or payment details.
- Who is authorized to read audit records.
- Retention duration and policy-based deletion rules.
- How to protect the integrity and traceability of the audit store.

The capstone snapshots only `id`, `fullName`, and `email` for illustration. Real applications must adapt this according to data minimization principles.

## 19. Extension Exercises

1. Add `AfterDropKeySpaceEvent` and record a `DROP_KEYSPACE` audit entry.
2. Add a `status` field to Customer and verify that update events record both before and after snapshots.
3. Add a filter for another keyspace to prove the listener ignores events not belonging to Customer.
4. Replace the in-memory recorder with a durable audit store.
5. Configure disabled event publishing on a dedicated audit template.
6. Add a test where the listener throws an error and determine what outcome the caller observes.
7. Try enabling an async event listener and examine how to handle test synchronization, ordering, and retries.

## Conclusion

`KeyValueEvent` allows an application to observe operations executed by `KeyValueTemplate`. By configuring `setEventTypesToPublish` with `AfterInsertEvent`, `AfterUpdateEvent`, and `AfterDeleteEvent`, a listener can record Customer changes without scattering audit logic across every service method.

A solid audit flow filters by exact keyspace and entity type, snapshots payloads upon receiving events, handles nulls safely, and avoids writing audits back through the same event-publishing template. After events reflect completed adapter operations, yet in-memory application events do not guarantee transactions, exactly-once delivery, or durability. When auditing becomes a critical business requirement, replace the in-memory recorder with a durable sink and use an outbox/transaction or atomic mechanism suited to the backend.

## References

- [KeyValueEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [KeyValueEvent.AfterInsertEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterInsertEvent.html)
- [KeyValueEvent.AfterUpdateEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterUpdateEvent.html)
- [KeyValueEvent.AfterDeleteEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterDeleteEvent.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
