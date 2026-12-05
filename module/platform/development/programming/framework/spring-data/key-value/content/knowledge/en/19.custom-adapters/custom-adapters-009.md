# Exception Translation, Resource Cleanup, and Documenting Concurrency Limits

## Context

A custom Spring Data KeyValue adapter sits between `KeyValueTemplate` and a specific key–value store. The adapter may invoke a remote client, use a connection pool, open a cursor, or operate on a Map structure. Therefore, beyond implementing read/write operations, the adapter must define how errors are represented, how resources are released, and what concurrency guarantees it actually provides.

`KeyValueAdapter` defines a common abstraction, but does not automatically enforce transactions, locking, or a uniform consistency model across all backends. `AbstractKeyValueAdapter` supports query execution and counting via `QueryEngine`; storage, client management, and concurrency remain the responsibility of the concrete adapter.

The `SPRING_DATA_KEY_VALUE` module provides hands-on practice with entities, keyspaces, `KeyValueTemplate`, repositories, and custom adapters. This lesson explains how to translate backend exceptions into Spring's exception hierarchy, close cursors and resources when the application stops, and accurately document concurrency limits so services can use the adapter safely.

## 1. Responsibility Boundaries of a Custom Adapter

`KeyValueAdapter` unifies basic operations such as `put`, `get`, `delete`, `contains`, `count`, `entries`, `getAllOf`, `deleteAllOf`, and `clear`. `KeyValueTemplate` uses the adapter to carry out `KeyValueOperations`.

A custom adapter typically addresses four areas of responsibility:

| Responsibility | What the adapter must do |
| --- | --- |
| Store access | Map IDs and keyspaces to the backend's native API |
| Error translation | Identify backend errors, preserve the root cause, and translate to appropriate exceptions |
| Resource lifecycle | Close clients/cursors/pools owned by the adapter when no longer in use |
| Concurrent access | Define which operations are safe across multiple threads, keys, or instances |

Do not assume these responsibilities are solved automatically merely because the adapter implements `KeyValueAdapter`. The interface primarily describes data operations; concurrency and resource ownership depend on the implementation.

## 2. Distinguishing Backend Exceptions from Spring Exceptions

Backend clients may throw their own exceptions, such as:

- Duplicate key errors.
- Timeouts when sending commands or waiting for responses.
- Failure to connect to the server.
- Authentication or access permission errors.
- Data or serialization errors.
- Version conflicts during conditional updates.

If all native exceptions leak up to the service layer, business code becomes coupled to the backend library. Spring provides the `org.springframework.dao.DataAccessException` hierarchy to standardize data access errors.

Commonly appropriate exception types:

| Backend scenario | Spring exception to use | Meaning |
| --- | --- | --- |
| Key already exists on insert-only | `DuplicateKeyException` | Cannot create record because key is duplicated |
| Query timeout | `QueryTimeoutException` | Operation exceeded the allowed time |
| Store or connection unavailable | `DataAccessResourceFailureException` | Unable to reach the data resource |
| Data constraint violation | `DataIntegrityViolationException` | Data violates store constraints |
| Optimistic locking/version conflict | `OptimisticLockingFailureException` | Record changed since it was read |

Map only to the exception type that reflects the actual cause. Do not convert every error into `DuplicateKeyException` or `DataAccessResourceFailureException` just to have a single uniform exception type.

## 3. PersistenceExceptionTranslator and KeyValueTemplate

`KeyValueTemplate` provides `setExceptionTranslator(PersistenceExceptionTranslator)` to configure the translator used for converting `RuntimeException`s. Spring Data KeyValue also ships `KeyValuePersistenceExceptionTranslator`, a basic implementation that translates runtime exceptions into exceptions under `org.springframework.dao`.

`PersistenceExceptionTranslator.translateExceptionIfPossible(...)` receives a runtime exception and returns a `DataAccessException` if recognized. If the translator does not handle that exception type, it may return `null` to indicate it cannot translate it.

Example configuring a custom translator for a remote store client:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public final class RemoteStoreExceptionTranslator
        implements PersistenceExceptionTranslator {

    @Override
    public DataAccessException translateExceptionIfPossible(RuntimeException ex) {
        if (ex instanceof RemoteDuplicateKeyException) {
            return new DuplicateKeyException("Key already exists", ex);
        }

        if (ex instanceof RemoteQueryTimeoutException) {
            return new QueryTimeoutException("Key-value operation timed out", ex);
        }

        if (ex instanceof RemoteUnavailableException) {
            return new DataAccessResourceFailureException(
                    "Key-value store is unavailable", ex);
        }

        return null;
    }
}
```

`RemoteDuplicateKeyException`, `RemoteQueryTimeoutException`, and `RemoteUnavailableException` are hypothetical exceptions defined by the adapter/client. In a real project, replace them with the backend library's exception types.

Registering the translator with the template:

```java
KeyValueTemplate template = new KeyValueTemplate(adapter);
template.setExceptionTranslator(new RemoteStoreExceptionTranslator());
```

When using Spring bean configuration, configure the translator where the template is created so every service shares the same error-translation policy.

## 4. Translating Errors at the Adapter Boundary

The adapter should recognize native exceptions right where the client is invoked. Example:

```java
public Object put(Object id, Object value, String keyspace) {
    try {
        return client.put(keyspace, id, value);
    } catch (RemoteDuplicateKeyException
            | RemoteQueryTimeoutException
            | RemoteUnavailableException ex) {
        throw ex;
    } catch (RemoteClientException ex) {
        throw new RemoteStoreOperationException(
                "Could not write key-value entry", ex);
    }
}
```

This snippet keeps duplicate errors distinct so the translator can map them accurately, while wrapping general client errors in an adapter exception and preserving the original cause. `RemoteStoreOperationException` is an adapter-defined runtime exception type.

Key principles when translating errors:

1. **Preserve the cause:** always pass the original exception to the new exception's constructor so logs and diagnostics keep the full stack trace.
2. **Preserve semantics:** distinguish duplicate keys, timeouts, unavailability, conflicts, and invalid data.
3. **Do not mask programming bugs:** `NullPointerException`, cast errors, or invariant violations inside adapter code should not be mechanically turned into network errors.
4. **Do not leak secrets:** avoid placing passwords, tokens, sensitive payloads, or entire values into exception messages.
5. **Do not swallow errors:** do not catch, log, and return `null` when the operation contract requires signaling failure.

If the translator returns `null`, let the original exception continue through `KeyValueTemplate`'s handling mechanism. Install a translator only when the adapter has specific translation rules; there is no need to create a translator just to rename every exception.

## 5. Retries Must Be Based on Error Type and Idempotency

Not every data access error can be retried safely. A timeout can occur after the server has already written the data but before the client receives the response. Resending the command could execute the operation a second time.

| Operation | Risk of blind retries |
| --- | --- |
| `get` | Usually safe to retry, though data may change between reads |
| `put` overwriting the same value at the same key | Can be idempotent if payload and backend semantics do not change |
| `insert` creating a new key | Retry may encounter a duplicate if the first attempt succeeded |
| Counter increment or accumulation | May apply twice and corrupt the result |
| `delete` on the same key | Usually idempotent regarding final state, though return values differ between calls |
| Multi-key batch | May have partially succeeded before timing out |

Retry only errors classified as transient and operations with clear retry semantics. For non-idempotent writes, consider idempotency keys, compare-and-set, operation IDs, or backend-supported deduplication mechanisms.

## 6. Distinguishing clear, deleteAllOf, and destroy

The adapter lifecycle must distinguish data deletion from resource cleanup:

| Method | Contract | Purpose |
| --- | --- | --- |
| `delete(id, keyspace)` | Delete one entry and return the removed value if present | Delete a single key |
| `deleteAllOf(keyspace)` | Delete objects belonging to the keyspace | Clean up data of one entity type/namespace |
| `clear()` | Delete all objects in the adapter | Wipe the entire store |
| `destroy()` | Lifecycle callback from `DisposableBean` | Release resources owned by the adapter |

`clear()` is a high-impact data operation; do not use it in place of `destroy()` when the goal is only to close a client or connection pool. Conversely, `destroy()` should not silently delete persistent data when the adapter contract only calls for releasing connections.

`KeyValueAdapter` extends `DisposableBean`, so a custom adapter can implement `destroy()` to close resources. `AbstractKeyValueAdapter` lies in the same inheritance hierarchy. `KeyValueTemplate` also implements `DisposableBean`; when integrating a custom adapter, check the lifecycle implementation of your exact Spring Data KeyValue version and verify which component owns cleanup. In particular, verify that closing the application context does not inadvertently invoke a full-store wipe on a persistent backend.

## 7. Managing Resource Ownership

An adapter may follow one of the following ownership models:

- **Adapter creates its own client:** the adapter owns the client and must close it in `destroy()`.
- **Client injected from another bean:** the bean providing the client is responsible for closing it; the adapter must not close shared resources itself.
- **Connection pool injected:** the pool owner manages pool lifecycle; the adapter borrows a connection per operation and returns it to the pool.
- **Per-query cursor/iterator:** whatever opens the cursor must close it after iteration, even if the loop encounters an exception.

Example of an adapter owning an `AutoCloseable` client:

```java
import java.util.concurrent.atomic.AtomicBoolean;

private final RemoteClient client;
private final AtomicBoolean closed = new AtomicBoolean();

@Override
public void destroy() throws Exception {
    if (closed.compareAndSet(false, true)) {
        client.close();
    }
}
```

This shows the field and method placed inside the adapter class, not a complete `KeyValueAdapter` implementation. Using `AtomicBoolean` prevents repeated calls from invoking `close()` multiple times. If `RemoteClient` is shared and managed by another Spring bean, omit client closing from the adapter and let the owning bean perform cleanup.

Do not hold a connection borrowed from a pool in a field of a singleton adapter. Each operation should acquire a connection, use it, and return it to the pool via `try/finally` or the client's resource-management API.

## 8. Closing CloseableIterator Properly

`KeyValueAdapter.entries(keyspace)` returns `CloseableIterator<Map.Entry<Object, Object>>`. For backends using cursors or server-side iterators, the iterator may hold a connection or snapshot resources until closed.

Use try-with-resources:

```java
import java.util.Map;
import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("customers")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();
        process(entry.getKey(), entry.getValue());
    }
}
```

Even when `process(...)` throws an exception, try-with-resources still closes the iterator. Avoid obtaining an iterator and closing it only when the loop finishes normally; error paths or `break` statements can leak cursors.

If a custom adapter creates an iterator from a native cursor, the `CloseableIterator` wrapper must forward `close()` to the cursor at most once. Define whether the iterator remains usable after the adapter begins shutting down, and reject new operations once the adapter is closed.

## 9. Registering the Adapter in Spring

When the adapter is a Spring bean, the container manages its bean lifecycle and invokes destruction callbacks on beans implementing `DisposableBean`.

Example when the adapter owns its own client:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;

@Configuration
class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        RemoteClient client = RemoteClient.connect();
        return new RemoteKeyValueAdapter(client);
    }
}
```

Spring recognizes `KeyValueAdapter` as a `DisposableBean` and calls `destroy()` when the bean factory closes. If declaring additional `KeyValueTemplate` or `KeyValueOperations` beans, inspect the entire lifecycle graph to avoid closing the same client multiple times or unintentionally deleting data.

Do not call `adapter.destroy()` manually in a service when the adapter is a Spring-managed singleton. Services should only use `KeyValueOperations`; the lifecycle owner is responsible for cleanup.

## 10. Documenting the Adapter's Concurrency Limits

`KeyValueAdapter` does not define a universal concurrency guarantee across all implementations. A custom adapter must document the guarantees that the actual backend and client provide.

At a minimum, adapter documentation should answer:

| Aspect | Question to document |
| --- | --- |
| Thread safety | Can one adapter instance be invoked concurrently by multiple threads? |
| Per-key atomicity | Are `put`, `delete`, or compare-and-set atomic on the same key? |
| Multi-key | Does an operation across multiple keys execute as a transaction? |
| Read-after-write | Do other threads/clients immediately see newly written data? |
| Isolation | Can concurrent reads during writes see snapshots, stale data, or intermediate states? |
| Bulk operations | Are batches all-or-nothing or can they partially succeed? |
| Iterator | Is `entries` a snapshot or live cursor; what happens under concurrent writes/deletes? |
| Multi-instance | Do guarantees hold across threads in one JVM or across multiple processes/replicas? |
| Ordering | Is processing order or iteration order guaranteed? |

Avoid using the term "thread-safe" without qualifying its scope. An adapter may be safe when multiple threads invoke single operations, yet fail to guarantee that a `get` followed by `put` sequence is atomic.

## 11. Client Thread Safety Does Not Mean Transactions

If a backend client supports multiple threads, the adapter may allow concurrent calls. However, that alone does not guarantee:

- Two commands on two keys commit together.
- A read, condition check, and write sequence cannot be interleaved by another thread.
- A batch leaves no partial state when one command mid-batch fails.
- Reads from multiple replicas always return the same latest value.
- An active iterator is unaffected when underlying data changes.

Example of a service performing read-modify-write:

```java
Counter counter = operations.findById("orders", Counter.class)
        .orElseThrow();

counter.setValue(counter.getValue() + 1);
operations.update(counter);
```

Two threads may both read value 10, both compute 11, and both write 11. The final result is 11 instead of 12. Each individual adapter command may be thread-safe, yet the workflow still loses updates.

If atomic counter increments are required, use native commands such as `INCR`, compare-and-set, atomic updates, or backend-supported transactions. If the adapter lacks such a primitive, document the limitation and coordinate concurrency at an appropriately scoped layer.

## 12. Scope of Locks and Synchronization

`synchronized` blocks or `ReentrantLock` inside an adapter only coordinate threads sharing the same instance/lock inside a single JVM. They cannot lock across:

- Another adapter instance in the same process if using a separate lock.
- Another process on a different machine.
- Another application replica.
- A client writing directly to the backend outside Spring.

If the backend is accessed by multiple instances, use backend-supported atomic mechanisms, transactions, optimistic locking, or distributed locks. Do not advertise a local `synchronized` lock as a distributed synchronization guarantee.

For connection pools, do not share a non-thread-safe connection across all requests. Borrow connections per operation from the pool or follow the sharing model specified in the client documentation. If the client maintains mutable per-request state, create a dedicated context for each operation.

## 13. Concurrency Contract Documentation Template

You can place the description directly on the adapter class or in module documentation:

```java
/**
 * Concurrency contract:
 * - The adapter instance accepts concurrent calls from multiple threads.
 * - Single-key put/get/delete follow the atomicity guarantees of RemoteClient.
 * - Read-modify-write sequences are not atomic.
 * - No transaction spans multiple keys.
 * - Entries iteration is weakly consistent while writes are in progress.
 * - Guarantees apply to one backend cluster, not to local JVM locks.
 */
public final class RemoteKeyValueAdapter extends AbstractKeyValueAdapter {
    // Adapter implementation.
}
```

The statements in this example are a template to fill in according to the real backend, not default guarantees of Spring Data KeyValue. If the backend does not provide atomic put or weakly consistent iterators, update the contract text accordingly.

## 14. Testing Exception Translation and Cleanup

Tests for the exception translator should confirm:

- Duplicate errors translate to `DuplicateKeyException`.
- Timeouts translate to an appropriate timeout exception.
- Connection errors translate to a resource failure exception.
- The original cause is preserved.
- Unrecognized exceptions return `null` to preserve default handling.
- Validation or programming errors are not misclassified as backend errors.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class RemoteStoreExceptionTranslatorTest {

    private final RemoteStoreExceptionTranslator translator =
            new RemoteStoreExceptionTranslator();

    @Test
    void translatesDuplicateKeyAndPreservesCause() {
        RemoteDuplicateKeyException cause =
                new RemoteDuplicateKeyException("duplicate");

        RuntimeException translated =
                translator.translateExceptionIfPossible(cause);

        assertThat(translated).isInstanceOf(DuplicateKeyException.class);
        assertThat(translated).hasCause(cause);
    }
}
```

Cleanup tests must verify that `destroy()` closes adapter-owned clients exactly once, does not close shared clients, and does not invoke `clear()` outside data policy. Iterator tests must verify that cursors are closed upon full traversal, `break`, and exceptions.

## 15. Testing Concurrency Against the Documented Contract

No single concurrency test proves an adapter is safe in all cases. Create tests for each guarantee:

1. Multiple threads writing different keys.
2. Multiple threads writing the same key.
3. Two threads performing read-modify-write concurrently.
4. Reading while another thread deletes a key.
5. Iterating `entries` while updates are in progress.
6. Calling operations after the adapter has closed.
7. Multiple adapter instances connecting to the same backend.
8. Timeouts occurring after the backend may have completed the write.

Use latches/barriers to coordinate concurrent starting points and check final invariants. If the contract claims an operation is atomic, the test must verify no updates are lost. If the contract does not promise atomicity, tests should document that boundary and ensure the application does not rely on stronger guarantees.

## 16. Common Mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Service depends on native exceptions | Adapter lets client exceptions leak directly to business code | Use `PersistenceExceptionTranslator` and appropriate Spring exceptions |
| Every error turns into a connection failure | Translator maps too broadly | Classify duplicate, timeout, unavailable, conflict, and validation errors separately |
| Retries insert duplicate records or double-increment counters | Timeout does not indicate whether the prior command finished | Use idempotency keys or atomic operations and selective retries |
| Open cursors/connections grow over time | Failing to close `CloseableIterator` or pooled connections | Use try-with-resources and finally blocks |
| Client stays open when context stops | Adapter lacks cleanup or is not Spring-managed | Implement `destroy()` and register the adapter as a bean |
| Application shutdown loses data | Cleanup confused with `clear()`, or template lifecycle deletes data | Check `destroy()` for your version and test context shutdown |
| Shared client closed prematurely | Adapter closes a resource it does not own | Establish a single lifecycle owner |
| Lost updates when multiple requests update the same key | Non-atomic read-modify-write | Use atomic primitives, versioning/transactions, or appropriately scoped locks |
| Safe in one JVM but fails across multiple replicas | Relying on local `synchronized` locks | Use backend coordination mechanisms |
| Iterator yields unexpected results during concurrent writes | Snapshot/live/weakly consistent semantics left undocumented | Define and test iterator behavior |

## 17. Pre-Release Checklist for Custom Adapters

- [ ] `KeyValueAdapter` operations map accurately to backend semantics.
- [ ] Native exceptions preserve causes and translate to accurate types.
- [ ] Translator does not turn programming bugs into data access errors.
- [ ] Retries apply only to suitable errors and operations with clear semantics.
- [ ] `entries()` returns a `CloseableIterator` that callers can close properly.
- [ ] `destroy()` releases only resources owned by the adapter.
- [ ] `clear()`, `deleteAllOf()`, and `destroy()` have separate purposes.
- [ ] Lifecycles of `KeyValueTemplate` and the adapter have been checked per version.
- [ ] Shared clients/pools have a single lifecycle owner.
- [ ] Thread safety, atomicity, consistency, iterator, and multi-instance scopes are documented.
- [ ] Tests cover exception translation, cleanup, concurrency, and shutdown.

## Conclusion

A custom adapter must handle errors, resources, and concurrency as part of its integration contract. `KeyValueTemplate.setExceptionTranslator(...)` enables translating runtime exceptions via `PersistenceExceptionTranslator`; `KeyValuePersistenceExceptionTranslator` is Spring Data KeyValue's basic implementation. The adapter should preserve causes, classify errors accurately, and avoid blindly retrying operations that may have already completed.

`KeyValueAdapter` extends `DisposableBean` and returns `CloseableIterator` for entry traversal. Close cursors, release only owned resources, and distinguish `destroy()` from data-deletion operations like `clear()` or `deleteAllOf()`. Finally, clearly document thread safety, atomicity, consistency, bulk semantics, and multi-instance coordination scope. Spring Data KeyValue provides the access abstraction; the concurrency contract must still come from the concrete adapter and backend.

## References

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValuePersistenceExceptionTranslator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [Spring Framework — Bean Lifecycle and Destruction Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
