# Testing Lifecycle Events and Listener Exceptions

Lifecycle events allow applications to observe milestones before and after read or delete operations in a key-value store. Tests must verify the exact event type, the exact keyspace/key, the proper ordering relative to the storage operation, and the behavior when a listener throws an exception. In particular, a failure in a post-operation listener can cause the service call to fail even though the storage operation already completed.

In the `SPRING_DATA_KEY_VALUE` module, repositories and `KeyValueOperations` route through `KeyValueTemplate` to `KeyValueAdapter`. The shared KeyValue contract does not guarantee that every adapter emits the exact same set of lifecycle events. Therefore, this lesson uses application events published by the service at operation boundaries to illustrate a consistent testing approach. If a specific adapter emits its own events, add integration tests tailored to that adapter's API and semantics.

## 1. Identifying What to Test

For a key-based read or delete operation, tests should verify four groups of behaviors:

| Group | Test Question |
|---|---|
| Event payload | Does the event carry the right operation, phase, keyspace, and key? |
| Ordering | Does the `BEFORE` event fire before the storage operation and `AFTER` fire once the operation returns normally? |
| Failure | If the storage operation fails, is `AFTER` skipped or is a `FAILED` event emitted by convention? |
| Listener exception | Does a synchronous listener exception propagate to the caller? Did the storage operation already execute before the exception? |

The data address must be identified by the `(keyspace, key)` pair. Checking only the ID is insufficient if two entity types can use the same ID across two different keyspaces.

## 2. Defining the Event Under Test

The example uses a small application-defined event:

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

`found` is only meaningful for read operations. A `READ/AFTER` event carries `true` if an entity was found and `false` if not found. A `BEFORE` event has no result yet, so `found` is left `null`. For delete operations, the `AFTER` event indicates the delete call returned normally; it does not necessarily prove a value existed beforehand.

This is an application event. If your project uses event classes emitted by an adapter, test that implementation's exact event types and payloads; do not rename illustrative events into framework APIs without basis.

## 3. Service Publishing Events Around KeyValue Operations

The service below publishes events before and after reading or deleting by ID:

```java
import java.util.Optional;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerKeyValueService {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;
    private final ApplicationEventPublisher publisher;

    public CustomerKeyValueService(
            KeyValueOperations operations,
            ApplicationEventPublisher publisher) {
        this.operations = operations;
        this.publisher = publisher;
    }

    public Optional<Customer> findById(String id) {
        publisher.publishEvent(new KeyValueOperationEvent(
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

        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                customer != null
        ));

        return Optional.ofNullable(customer);
    }

    public void deleteById(String id) {
        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.DELETE,
                KeyValueOperationEvent.Phase.BEFORE,
                KEYSPACE,
                id,
                null
        ));

        operations.delete(id, KEYSPACE);

        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.DELETE,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                null
        ));
    }
}
```

`Customer` is an application entity. Event publication points are placed explicitly in the service, allowing tests to verify ordering between the publisher and `KeyValueOperations`. If the application operates solely through a Repository, the same testing pattern applies to a service wrapping the Repository.

## 4. Unit Testing to Verify Events Before and After Reads

Use JUnit 5, Mockito, and AssertJ to mock `KeyValueOperations` and `ApplicationEventPublisher`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;

class CustomerKeyValueServiceTest {

    private KeyValueOperations operations;
    private ApplicationEventPublisher publisher;
    private CustomerKeyValueService service;

    @BeforeEach
    void setUp() {
        operations = mock(KeyValueOperations.class);
        publisher = mock(ApplicationEventPublisher.class);
        service = new CustomerKeyValueService(operations, publisher);
    }

    @Test
    void publishesBeforeAndAfterWhenCustomerIsFound() {
        Customer customer = new Customer("C-100", "Linh");
        when(operations.findById("C-100", Customer.class, "customers"))
                .thenReturn(customer);

        assertThat(service.findById("C-100")).contains(customer);

        ArgumentCaptor<KeyValueOperationEvent> captor =
                ArgumentCaptor.forClass(KeyValueOperationEvent.class);
        verify(publisher, times(2)).publishEvent(captor.capture());

        List<KeyValueOperationEvent> events = captor.getAllValues();
        assertThat(events)
                .extracting(KeyValueOperationEvent::phase)
                .containsExactly(
                        KeyValueOperationEvent.Phase.BEFORE,
                        KeyValueOperationEvent.Phase.AFTER
                );
        assertThat(events).allSatisfy(event -> {
            assertThat(event.operation())
                    .isEqualTo(KeyValueOperationEvent.Operation.READ);
            assertThat(event.keyspace()).isEqualTo("customers");
            assertThat(event.key()).isEqualTo("C-100");
        });
        assertThat(events.get(0).found()).isNull();
        assertThat(events.get(1).found()).isTrue();

        InOrder order = inOrder(publisher, operations);
        order.verify(publisher).publishEvent(events.get(0));
        order.verify(operations).findById("C-100", Customer.class, "customers");
        order.verify(publisher).publishEvent(events.get(1));
    }
}
```

The test verifies both payload and ordering: `BEFORE` is published before `findById`, and `AFTER` is published after the read returns. Mocks let you test the service independently of the backend, though they do not test real Spring listeners or adapter behavior.

## 5. Testing the Entity-Not-Found Case

Not finding data is a valid read outcome, not a listener or backend exception. Tests should confirm the service returns `Optional.empty()` and the post-read event carries `found=false`:

```java
@Test
void publishesReadAfterWithFoundFalseWhenKeyDoesNotExist() {
    when(operations.findById("C-404", Customer.class, "customers"))
            .thenReturn(null);

    assertThat(service.findById("C-404")).isEmpty();

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher, times(2)).publishEvent(captor.capture());

    assertThat(captor.getAllValues().get(1).phase())
            .isEqualTo(KeyValueOperationEvent.Phase.AFTER);
    assertThat(captor.getAllValues().get(1).found()).isFalse();
}
```

This test prevents confusing a cache/data miss with a read failure. If the backend throws an exception, the service must follow the error branch instead.

## 6. Testing When a Storage Operation Fails

If `findById` throws an exception, the service in the example never reaches the line publishing `READ/AFTER`. You can verify that:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void doesNotPublishReadAfterWhenStorageReadFails() {
    when(operations.findById("C-100", Customer.class, "customers"))
            .thenThrow(new IllegalStateException("storage unavailable"));

    assertThatThrownBy(() -> service.findById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("storage unavailable");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher).publishEvent(captor.capture());
    assertThat(captor.getValue().phase())
            .isEqualTo(KeyValueOperationEvent.Phase.BEFORE);
}
```

If the application needs to explicitly record failures, you can extend the event model with a `FAILED` phase and publish it in a `catch` block. In that case, tests must confirm `FAILED` contains the required error type or correlation ID while the original exception is still rethrown to the caller. Do not reuse `AFTER` for both success and failure, as listeners will be unable to distinguish the two states.

## 7. Testing Events Before and After Deletes

For delete operations, verify that the `DELETE/BEFORE` event is published before `operations.delete`, and `DELETE/AFTER` is published only when the delete call returns normally.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

@Test
void publishesDeleteEventsInOrder() {
    service.deleteById("C-100");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher, times(2)).publishEvent(captor.capture());

    assertThat(captor.getAllValues())
            .extracting(KeyValueOperationEvent::phase)
            .containsExactly(
                    KeyValueOperationEvent.Phase.BEFORE,
                    KeyValueOperationEvent.Phase.AFTER
            );

    InOrder order = inOrder(publisher, operations);
    order.verify(publisher).publishEvent(captor.getAllValues().get(0));
    order.verify(operations).delete("C-100", "customers");
    order.verify(publisher).publishEvent(captor.getAllValues().get(1));
}

@Test
void doesNotPublishDeleteAfterWhenStorageDeleteFails() {
    doThrow(new IllegalStateException("delete failed"))
            .when(operations).delete("C-100", "customers");

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("delete failed");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher).publishEvent(captor.capture());
    assertThat(captor.getValue().phase())
            .isEqualTo(KeyValueOperationEvent.Phase.BEFORE);
}
```

In delete tests, do not assert that `DELETE/AFTER` guarantees a record was previously present and deleted. If the adapter API does not return whether the key existed beforehand, the event can only attest that the delete operation returned normally.

## 8. Testing Synchronous Listeners with Spring ApplicationContext

A mock publisher verifies that the service publishes events, but does not test dispatch mechanics to `@EventListener`. You can create a small ApplicationContext in a test to verify the listener actually receives the event:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.context.event.EventListener;

static class RecordingListener {

    private final List<KeyValueOperationEvent> received =
            new CopyOnWriteArrayList<>();

    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        received.add(event);
    }

    List<KeyValueOperationEvent> received() {
        return List.copyOf(received);
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class KeyValueEventListenerIntegrationTest {

    @Test
    void dispatchesEventToRegisteredListener() {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(RecordingListener.class)) {
            RecordingListener listener = context.getBean(RecordingListener.class);
            KeyValueOperationEvent event = new KeyValueOperationEvent(
                    KeyValueOperationEvent.Operation.READ,
                    KeyValueOperationEvent.Phase.AFTER,
                    "customers",
                    "C-100",
                    true
            );

            context.publishEvent(event);

            assertThat(listener.received()).containsExactly(event);
        }
    }
}
```

Under default configuration, Spring application event listeners are invoked synchronously on the publishing thread. This context test verifies listener registration and dispatch. It does not verify `KeyValueAdapter` operations; repository/template integration tests must be run separately.

## 9. Testing Synchronous Listener Exceptions

If a synchronous listener throws an unchecked exception and the event multicaster has no custom `ErrorHandler` configured, the exception propagates back from `publishEvent` to the caller.

```java
import org.springframework.context.event.EventListener;

static class ThrowingListener {

    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        throw new IllegalStateException("audit listener failed");
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class ListenerExceptionTest {

    @Test
    void propagatesSynchronousListenerExceptionWithDefaultMulticaster() {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(ThrowingListener.class)) {
            KeyValueOperationEvent event = new KeyValueOperationEvent(
                    KeyValueOperationEvent.Operation.DELETE,
                    KeyValueOperationEvent.Phase.AFTER,
                    "customers",
                    "C-100",
                    null
            );

            assertThatThrownBy(() -> context.publishEvent(event))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("audit listener failed");
        }
    }
}
```

This test describes behavior with the default multicaster and a synchronous listener. If the application configures a custom `ErrorHandler`, executor, or event multicaster, re-test because exceptions may be logged, redirected, or prevented from propagating to the caller.

## 10. Post-Operation Listener Failures Do Not Roll Back Data

This is the most critical scenario to test explicitly. Suppose the service already called `operations.delete` successfully and then publishes `DELETE/AFTER`. A listener throwing an exception can cause `service.deleteById` to throw an error to the caller, yet the delete call already happened.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;

@Test
void afterListenerFailureDoesNotUndoCompletedDelete() {
    doAnswer(invocation -> {
        KeyValueOperationEvent event = invocation.getArgument(0);
        if (event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            throw new IllegalStateException("after listener failed");
        }
        return null;
    }).when(publisher).publishEvent(any(KeyValueOperationEvent.class));

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("after listener failed");

    verify(operations).delete("C-100", "customers");
}
```

The mock test verifies the call sequence: deletion was invoked before the publisher threw an error on the `AFTER` event. With a real backend, an integration test should read the key back after the call to verify that the state changed as expected.

Similarly, if a listener throws an exception on `BEFORE` and the publisher runs synchronously, the service halts before invoking the adapter:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void beforeListenerFailurePreventsStorageOperation() {
    doAnswer(invocation -> {
        KeyValueOperationEvent event = invocation.getArgument(0);
        if (event.phase() == KeyValueOperationEvent.Phase.BEFORE) {
            throw new IllegalStateException("before listener failed");
        }
        return null;
    }).when(publisher).publishEvent(any(KeyValueOperationEvent.class));

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("before listener failed");

    verifyNoInteractions(operations);
}
```

This is a consequence of synchronous listeners and exception propagation. Do not rely on event listeners as a primary authorization mechanism; access checks belong explicitly in the service/security layer.

Do not interpret a post-delete listener exception as "delete failed." You may need to separate storage errors from post-event processing errors into two distinct outcomes, or use an outbox/durable broker if post-processing delivery is mandatory.

## 11. Testing Asynchronous Listeners

When a listener uses `@Async`, it runs on an executor instead of the event-publishing thread. Calling `publishEvent` usually does not wait for the listener to finish; exceptions from the listener cannot propagate back to the caller synchronously.

Example:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncAuditListener {

    @Async
    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        // Process audit on a separate executor.
    }
}
```

The application must enable async processing with `@EnableAsync` and configure an appropriate executor. For listeners returning `void`, async exceptions are typically routed to `AsyncUncaughtExceptionHandler` (whose default handler logs them). Do not expect `ApplicationEventPublisher` to return a `Future` from an `@EventListener` method; an event listener's return value is not a mechanism for the publisher to await or collect async exceptions.

Async tests should use `CountDownLatch`, futures, or an equivalent test synchronization primitive to wait for the listener to run; do not use `Thread.sleep` with arbitrary durations. If you need to assert errors, configure `AsyncUncaughtExceptionHandler` to record exceptions into a thread-safe collector and await completion. Also test behavior when the executor is full, shut down, or rejects tasks.

Async listeners are unsuitable for blocking operations before reading/deleting because the publisher does not wait for the listener's check to finish. If you need to allow or deny an operation, perform synchronous validation/authorization inside the service.

## 12. Testing `@TransactionalEventListener` with Transactions

If the backend and transaction manager genuinely support transactions for KeyValue operations, you can use `@TransactionalEventListener` to run listeners at an appropriate transaction phase, such as `AFTER_COMMIT`.

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class CustomerAfterCommitListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(KeyValueOperationEvent event) {
        // Runs after the transaction containing the event commits successfully.
    }
}
```

Key points to test:

- The event is published within an active transaction.
- An `AFTER_COMMIT` listener runs after a successful commit.
- If the transaction rolls back, the `AFTER_COMMIT` listener does not run.
- If no transaction is active, a transactional listener does not run by default unless `fallbackExecution` is enabled.
- Both the transaction manager and adapter must genuinely participate in the same transaction; merely adding `@Transactional` does not create transactions for the Map adapter.

Tests for transaction phases must use the real transaction manager of the configuration under test and verify backend state after commit/rollback. Do not use a mock publisher to draw conclusions about transaction semantics.

## 13. Testing Listeners for Data Exposure and Infinite Loops

Listeners typically serve auditing, metrics, or cache invalidation. Tests should verify payloads only contain necessary data:

- Contains the required operation, phase, keyspace, and key/correlation ID.
- Does not ship the entire entity or sensitive fields if the listener does not need them.
- The listener does not call back into the same service in a way that triggers infinite event recursion.
- The listener handles unrelated events or ignores out-of-scope event types.
- The listener does not retain references to mutable entities if it only needs data at the moment of publication.

If a listener must call back into a Repository, emit a distinct event for post-processing results or tag the source to prevent recursion. For cache invalidation, usually only keyspace/key is needed; reloading the entire entity is unnecessary.

## 14. Minimum Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Read existing key | `READ/BEFORE` → read operation → `READ/AFTER(found=true)` |
| Read missing key | `READ/BEFORE` → read operation → `READ/AFTER(found=false)` |
| Read throws error | `BEFORE` fires; no `AFTER` if `FAILED` is not defined |
| Successful delete | `DELETE/BEFORE` → delete operation → `DELETE/AFTER` |
| Delete throws error | `BEFORE` fires; no `AFTER` |
| Synchronous listener fails in `BEFORE` | Storage operation is never called if exception propagates |
| Synchronous listener fails in `AFTER` | Storage operation already ran; listener exception may propagate to caller |
| Async listener fails | Publisher does not receive synchronous exception; error goes via async handler/future |
| Transactional listener | Runs in the right commit/rollback phase when transactions are supported |
| Adapter with its own events | Payload and ordering match the specific adapter implementation |

## 15. Takeaways

- Event testing must verify payload, ordering, operation outcome, and error behavior.
- For application events, placing the publisher at service boundaries lets tests clearly verify the relationship between `BEFORE`, `KeyValueOperations` calls, and `AFTER`.
- Key not found is a valid read result; distinguish `found=false` from backend exceptions.
- If the storage operation throws an exception, `AFTER` does not appear automatically unless the service defines and emits a separate failure phase.
- Synchronous listeners can cause `publishEvent` to throw exceptions; a failing `AFTER` listener does not automatically roll back an already completed operation.
- `@Async` listeners run off the publisher thread; test using latches/futures and observe exceptions via an async handler.
- `@TransactionalEventListener` requires an active transaction and a genuinely transaction-enlisted resource; test with a real transaction configuration.
- Mock publisher tests verify service logic; ApplicationContext tests verify listener dispatch; adapter integration tests verify storage state.
- Do not assume all KeyValue adapters emit the same lifecycle events. Test adapter-specific events against the exact API and version.
