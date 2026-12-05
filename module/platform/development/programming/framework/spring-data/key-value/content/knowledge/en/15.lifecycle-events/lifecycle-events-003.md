# Events Before and After Reading or Deleting by Key

A read or delete operation in a key-value store may need hooks for auditing, timing, access checks, or cache invalidation. An application can publish events before and after the operation, carrying both the **keyspace** and the **key/ID** so listeners know the exact address of the data being processed.

In `SPRING_DATA_KEY_VALUE`, Repositories and `KeyValueOperations` provide the data-access API, while `KeyValueTemplate` coordinates operations down to `KeyValueAdapter`. The general KeyValue contract should not be interpreted as meaning every adapter automatically publishes the exact same set of before/after events for every read or delete. When consistent application-level behavior is needed, you can publish application events in a service wrapping Repository/Template operations; adapter-specific events must be verified against the implementation and version in use.

## 1. Why Emit Events Around Read and Delete Operations?

An operation by ID is typically addressed by a `(keyspace, key)` pair. An ID alone may not be enough to identify a record because multiple keyspaces can use the same ID value.

Example:

```text
customers / C-100 -> Customer
orders    / C-100 -> Order
```

Events should carry both the keyspace and the key so listeners can distinguish the two addresses. Common purposes include:

| Timing | Purpose | Example |
|---|---|---|
| Before read | Permission checks, start timestamps, timing | Record that the service is about to read `customers/C-100` |
| After read | Result auditing, hit/miss statistics, cache population | Record whether the customer was found |
| Before delete | Business rule checks, recording delete intent | Check whether the customer is still referenced |
| After delete | Auditing the completed delete, cache invalidation, or emitting a domain event | Evict the customer cache after the delete operation returns normally |

Events help separate observation and side effects from the main data-access flow. However, listeners do not create transactions, do not guarantee data durability, and do not replace authorization checks in the service.

## 2. Distinguishing Framework/Adapter Events from Application Events

Spring provides `ApplicationEventPublisher` and `@EventListener` so beans can exchange events within the same ApplicationContext. An application can define its own events for read/delete operations and publish them at service boundaries.

Some storage modules or adapters may publish their own events during operations. Those events reflect details exposed by the specific implementation. You should not assume every `KeyValueAdapter` publishes before and after events for every `findById` or `delete` call with the same names, payloads, and ordering.

| Publishing Approach | Who Controls Timing? | Scope of Guarantees |
|---|---|---|
| Application events published by service | The application controls publishing before/after the call | Consistent across services passing through that publishing point |
| Events published by adapter/backend | Controlled by the adapter/backend implementation | Only according to behavior documented by the specific adapter |
| Entity callbacks or mapping callbacks | Invoked by mapping/store infrastructure at supported lifecycle points | Serves the corresponding mapping/conversion step; does not inherently cover every read/delete operation |

If the requirement is "every read/delete through the application must emit an event," place event publishing in the service or a shared data-access layer that all flows pass through. If you need to observe operations at the backend level, check the event API of the specific adapter and add integration tests.

## 3. Designing Events Carrying Keyspace and Key

An event should contain enough information for listeners to understand the operation without carrying the entire entity or sensitive data. The example below uses a Java record to represent an application-defined event:

```java
public record KeyValueOperationEvent(
        Operation operation,
        Phase phase,
        String keyspace,
        String key,
        Boolean found
) {
    public enum Operation {
        READ,
        DELETE
    }

    public enum Phase {
        BEFORE,
        AFTER
    }
}
```

Field meanings:

- `operation`: operation type, `READ` or `DELETE` in this example.
- `phase`: whether the event is published before or after the storage call.
- `keyspace`: namespace containing the data.
- `key`: ID used to locate the value within the keyspace.
- `found`: lookup result on read; `null` for before-read events and delete events.

For entities using `UUID` or other ID types, you can normalize the ID into a stable string representation according to application conventions. Avoid arbitrary `toString()` calls if the format is unstable or non-recoverable. Also avoid putting the entire entity into the event if listeners only need the keyspace and key.

## 4. Publishing Events Before and After Reading by Key

`KeyValueOperations` lets you find an entity by ID, domain type, and keyspace. A service can publish an event before calling the read operation, then publish another event after receiving the result:

```java
import java.util.Optional;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerKeyValueService {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;
    private final ApplicationEventPublisher eventPublisher;

    public CustomerKeyValueService(
            KeyValueOperations operations,
            ApplicationEventPublisher eventPublisher) {
        this.operations = operations;
        this.eventPublisher = eventPublisher;
    }

    public Optional<Customer> findById(String id) {
        eventPublisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.BEFORE,
                KEYSPACE,
                id,
                null
        ));

        Customer customer = operations.findById(
                id,
                Customer.class,
                KEYSPACE
        );

        eventPublisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                customer != null
        ));

        return Optional.ofNullable(customer);
    }
}
```

This flow has clear steps:

1. A `READ/BEFORE` event is published before calling `findById`.
2. The service calls `KeyValueOperations.findById` with the ID, `Customer` type, and `customers` keyspace.
3. When the call returns normally, a `READ/AFTER` event is published; the `found` field indicates whether an entity was returned.
4. The result is returned as `Optional<Customer>`.

If the read operation throws an exception, the snippet above does not publish `READ/AFTER`; the exception continues propagating to the caller. If you want to observe failures, you can add a `FAILED` phase and publish an event in a `catch` block, while ensuring a failing listener does not mask the original exception.

A `READ/AFTER` event means the read operation returned normally. `found = false` indicates there is no value at that key; it is not a backend error.

## 5. Publishing Events Before and After Deleting by Key

Deleting by key can also be wrapped with before/after events:

```java
public void deleteById(String id) {
    eventPublisher.publishEvent(new KeyValueOperationEvent(
            KeyValueOperationEvent.Operation.DELETE,
            KeyValueOperationEvent.Phase.BEFORE,
            KEYSPACE,
            id,
            null
    ));

    operations.delete(id, KEYSPACE);

    eventPublisher.publishEvent(new KeyValueOperationEvent(
            KeyValueOperationEvent.Operation.DELETE,
            KeyValueOperationEvent.Phase.AFTER,
            KEYSPACE,
            id,
            null
    ));
}
```

`DELETE/BEFORE` indicates that the application is about to request deleting `customers/id`. `DELETE/AFTER` indicates that the `operations.delete` call returned normally.

Do not interpret `DELETE/AFTER` as definitive proof that a value previously existed and was removed. Some delete contracts do not return a flag indicating whether the key existed beforehand; the operation can complete normally even when the key did not exist. If business logic must distinguish "deleted" from "record not found," you need an API/backend that provides the appropriate result. Checking `contains` before deleting can help for notifications, though two separate calls can encounter race conditions if another process modifies the key.

## 6. Registering Listeners with `@EventListener`

A listener is a Spring bean with a method that accepts the event. Example:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerKeyValueListener {

    @EventListener
    public void onKeyValueOperation(KeyValueOperationEvent event) {
        if (event.operation() == KeyValueOperationEvent.Operation.READ
                && event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            if (Boolean.TRUE.equals(event.found())) {
                // Record a successful read.
            } else {
                // Record a cache/data miss.
            }
        }

        if (event.operation() == KeyValueOperationEvent.Operation.DELETE
                && event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            // Refresh cache or audit the completed delete operation.
        }
    }
}
```

`ApplicationEventPublisher` dispatches the event in the ApplicationContext and matching listeners receive it. Under default configuration, listeners typically run synchronously in the publishing thread. If a synchronous listener throws an exception, the exception can propagate back to the caller. Therefore, audit or metrics listeners should be kept concise, include proper error handling, and avoid breaking storage operations just because an observation step failed.

If you switch listeners to asynchronous processing, the read/delete operation may finish before the listener runs. In that case, the event is no longer a blocking checkpoint before the operation, and processing order across events may differ from publishing order. Redesign if business requirements depend on listener ordering or results.

## 7. Meaning and Limitations of Each Phase

| Phase | What Is Known | What Cannot Be Concluded |
|---|---|---|
| `READ/BEFORE` | The application is about to invoke a read for the specified key | Whether the key exists or the backend read will succeed |
| `READ/AFTER`, `found=true` | The read call returned an entity | Does not prove the entity was not modified immediately afterward |
| `READ/AFTER`, `found=false` | The read call returned no entity | Does not mean the backend failed |
| `DELETE/BEFORE` | The application is about to request deleting the key | Whether the key exists or the delete will succeed |
| `DELETE/AFTER` | The delete call returned normally | Does not necessarily prove a value existed beforehand and was removed |

If you need a `FAILED` phase, define clearly when the event is published: error before calling the adapter, error from the adapter, or error caused by a listener. These three cases mean different things. Do not conflate a post-operation listener failure with a storage operation failure.

## 8. Pre-Operation Events Do Not Replace Authorization

A listener receiving `READ/BEFORE` can log read intent or check an additional condition. However, unless listeners have a deliberately designed veto mechanism, publishing an event does not automatically prevent the read operation. With synchronous listeners, an exception can halt the call flow, but using listener exceptions as a general authorization mechanism makes control flow hard to follow.

Permission checks should be performed explicitly in the service or security layer before publishing events and calling the Repository/Template. Events are suited for observing or signaling a lifecycle milestone; they do not replace security rules, validation, or referential integrity checks.

Similarly, `DELETE/BEFORE` can help record a delete request or check a business condition, but rules such as "do not delete a customer who still has open orders" should be expressed explicitly in service/domain logic and kept consistent with the backend.

## 9. Events and Transactions: No Default Rollback

Synchronous application events only mean the listener is invoked within the event-publishing flow. They do not create a transaction for KeyValue operations. If `DELETE/AFTER` is published after the adapter has already deleted the value, a failing listener does not automatically restore the deleted value.

If the backend and transaction manager support transactions and the operation actually participates in that transaction, you can consider `@TransactionalEventListener` to bind event handling to transaction phases such as `AFTER_COMMIT`. However, this only makes sense when a transaction exists and the adapter/backend properly participates in it. Do not assume `MapKeyValueAdapter` is transactional just because a service is annotated with `@Transactional`.

For high-reliability side effects such as sending notifications or synchronizing external systems, in-memory events do not guarantee delivery after a process stops. Consider an outbox or a durable messaging mechanism suited to your backend and business requirements.

## 10. Designing Safe and Operable Listeners

Listeners should perform small, bounded work:

- Auditing: record operation, phase, keyspace, normalized key, and timestamp.
- Metrics: increment read hit/miss counters or delete counts by entity type.
- Cache invalidation: evict cache entries by keyspace and key after the delete operation finishes.
- Error observation: record error type and correlation ID if provided by the application.

Avoid the following:

- Sending entire entities or sensitive data in events when listeners do not need them.
- Calling the same Repository inside a listener without guards, causing event loops.
- Performing long network calls inside synchronous listeners, increasing request latency.
- Assuming asynchronous listeners finish before the service returns its result.
- Treating post-delete events as proof of durability or transaction commit when the backend provides no such guarantee.

Keys or IDs can also be sensitive data. When using events for auditing/metrics, consider hashing, truncating, or replacing them with a correlation token according to the application's logging policy.

## 11. Testing Before- and After-Operation Events

Tests should verify both publishing order and data state:

1. Call the service to read an existing key and verify `READ/BEFORE` appears before `READ/AFTER` with `found=true`.
2. Read a non-existent key and verify `READ/AFTER` has `found=false`, without treating this as a backend failure.
3. Induce a read error and verify `READ/AFTER` is not published as designed; if `FAILED` exists, verify that phase is published.
4. Invoke delete and verify `DELETE/BEFORE` precedes the delete call, and `DELETE/AFTER` only appears when the call returns normally.
5. Induce a delete error and verify `DELETE/AFTER` is not published.
6. Verify whether a synchronous listener throwing an exception affects the caller as designed.
7. If listeners run asynchronously or use transaction events, verify actual ordering and phases with integration tests.

Unit tests can use an event collector or mock `ApplicationEventPublisher` to verify that the service publishes the right events. Integration tests with `KeyValueTemplate` and a real adapter should verify that read/delete operations behave as expected. Tests with a Map adapter only verify the in-memory state of that adapter.

## 12. Takeaways

- Data addresses should be identified by the `(keyspace, key)` pair; a standalone ID can collide across keyspaces.
- Service-published application events give clear control over timing before and after read or delete operations.
- Do not assume every `KeyValueAdapter` publishes the same set of framework events for each read/delete; built-in events depend on the implementation and version.
- `READ/AFTER` can record hit/miss; `DELETE/AFTER` indicates the delete call completed normally, not necessarily proving that a value existed and was removed.
- Synchronous listeners can directly affect the caller if they throw exceptions; async listeners are not guaranteed to finish before the operation returns.
- Events do not inherently provide authorization, transactions, rollback, or durability. `@TransactionalEventListener` is meaningful only when the transaction manager and backend actually support it.
- Keep event payloads minimal, avoid leaking sensitive data, and test event ordering alongside actual adapter behavior.
