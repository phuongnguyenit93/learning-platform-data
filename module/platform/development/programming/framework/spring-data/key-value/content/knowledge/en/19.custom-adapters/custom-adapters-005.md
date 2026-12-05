# Iterating Entries with `CloseableIterator` and Closing Resources

A custom KeyValue adapter may read data from an in-memory Map, a database cursor, a remote key-value server, or another storage source. When sequential iteration over key–value pairs is needed, the `KeyValueAdapter.entries(String keyspace)` contract returns a `CloseableIterator<Map.Entry<Object, Object>>`. This iterator provides both `hasNext()` and `next()` operations as well as `close()` to release resources held by the backend during iteration.

The key point is that the lifecycle of the iterator is separate from the lifecycle of the adapter. A single iteration may open a dedicated cursor, result set, or connection; the caller must close the iterator even when reading only part of the data or encountering an exception. `try-with-resources` is the clearest way to guarantee this.

## 1. Why Is `CloseableIterator` Needed?

A plain `Iterator<T>` only describes how to walk a sequence of elements. It has no resource-closing contract. That is sufficient for an in-memory collection, but insufficient for results streamed incrementally from a resource-backed source.

For example, an adapter connected to a backend might perform:

1. Open a cursor or result set for the keyspace.
2. Read each entry as requested by the caller.
3. Hold a socket, cursor, session, or buffer throughout iteration.
4. Release those resources when the caller finishes.

`CloseableIterator<T>` in `org.springframework.data.util` extends `Iterator<T>` and `Closeable`, thereby providing both iteration capabilities and a `close()` method.

| Type | Capability | Lifecycle responsibility |
|---|---|---|
| `Iterator<T>` | Iterate elements using `hasNext()` and `next()` | No resource-closing API |
| `CloseableIterator<T>` | Iterate elements and call `close()` | Caller closes when finished using it |
| `Stream<T>` created from `CloseableIterator` | Process sequentially with Stream API | Close the Stream to forward the close call to the iterator |

## 2. What Does `KeyValueAdapter.entries(keyspace)` Return?

`KeyValueAdapter` is the abstraction hiding how a key-value backend is accessed. The `entries` method retrieves both the key and the value of every entry in a keyspace:

```java
CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace);
```

Each element provides:

- `Map.Entry.getKey()`: the entity's ID/key in the keyspace.
- `Map.Entry.getValue()`: the value stored under that ID.

Data example:

```text
keyspace: people

"p-101" -> Person(id="p-101", name="An")
"p-102" -> Person(id="p-102", name="Binh")
```

The iterator yields the corresponding entries sequentially. Iterating `entries` is useful when an adapter needs to supply both ID and value, such as for exporting data, syncing to another system, or batch processing.

Since Spring Data KeyValue 2.5, `KeyValueAdapter` also provides the default overload `entries(String keyspace, Class<T> type)` to obtain an iterator with typed values:

```java
CloseableIterator<Map.Entry<Object, Person>> entries =
    adapter.entries("people", Person.class);
```

If your project uses an older version, use the `entries(keyspace)` overload and convert values in a way appropriate for the adapter. Always verify the API against the Spring Data version managed in your project.

Entity used in the examples:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;
    private String name;
    private boolean active;

    protected Person() {
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public boolean isActive() { return active; }
}
```

## 3. Iterating with `try-with-resources`

Once you obtain a `CloseableIterator`, declare it as a resource:

```java
import java.util.Map;

import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("people")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();

        Object id = entry.getKey();
        Object value = entry.getValue();

        process(id, value);
    }
}
```

Upon exiting the `try` block, Java automatically invokes `entries.close()`. This happens in all three cases:

- The loop reads all data.
- The caller exits early with `break` or `return`.
- `process(...)`, `hasNext()`, or `next()` throws an exception.

You do not need to exhaust the iterator before closing it. Even if you only read the first entry, the iterator must still be closed:

```java
try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("people")) {

    if (entries.hasNext()) {
        Map.Entry<Object, Object> first = entries.next();
        process(first.getKey(), first.getValue());
    }
}
```

Do not write a loop and omit `close()`. Reaching the end of the iterator does not replace the caller's responsibility to close the resource.

## 4. Accessing the Adapter via `KeyValueTemplate.execute`

In a Spring Data KeyValue application, services typically interact with `KeyValueTemplate` or `KeyValueOperations`. When low-level access to the adapter SPI is needed, `KeyValueTemplate.execute(KeyValueCallback<T>)` provides the adapter inside the callback.

Example using the entity-typed overload:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.util.CloseableIterator;
import org.springframework.stereotype.Service;

public record PersonEntry(Object id, Person person) {
}

@Service
public class PersonExportService {

    private final KeyValueTemplate template;

    public PersonExportService(KeyValueTemplate template) {
        this.template = template;
    }

    public List<PersonEntry> loadEntries() {
        return template.execute(adapter -> {
            List<PersonEntry> result = new ArrayList<>();

            try (CloseableIterator<Map.Entry<Object, Person>> entries =
                    adapter.entries("people", Person.class)) {

                while (entries.hasNext()) {
                    Map.Entry<Object, Person> entry = entries.next();
                    result.add(new PersonEntry(entry.getKey(), entry.getValue()));
                }
            }

            return result;
        });
    }
}
```

The callback receives the `KeyValueAdapter`, so it can call `entries` without creating another adapter. The iterator is closed directly inside the callback before the callback returns. The example materializes the result into a `List`; for large keyspaces, consider processing entries one by one and writing to the destination in batches to avoid holding the entire dataset in heap.

`execute` is suited for specialized operations that need to work close to the adapter. For standard CRUD, continue using high-level APIs such as `findById`, `insert`, `update`, `delete`, or repositories.

## 5. Using a Stream from `CloseableIterator`

`CloseableIterator` provides a `stream()` method that creates a sequential Stream. When the Stream is closed, it forwards the close call to the iterator:

```java
import java.util.Map;
import java.util.stream.Stream;

try (Stream<Map.Entry<Object, Person>> stream =
        adapter.entries("people", Person.class).stream()) {

    stream.filter(entry -> entry.getValue().isActive())
        .forEach(entry -> process(entry.getKey(), entry.getValue()));
}
```

The Stream is declared as the sole resource because `CloseableIterator.stream()` already registers `Stream.close()` to forward to the iterator. When the `try` block finishes, the Stream closes the underlying iterator. There is no need to declare both resources in the same block, which avoids calling `close()` twice on the same cursor. If the use case requires interacting with the iterator directly, use the `try-with-resources` example from the previous section.

You can also use the Stream directly inside the callback:

```java
template.execute(adapter -> {
    try (Stream<Map.Entry<Object, Person>> stream =
            adapter.entries("people", Person.class).stream()) {

        stream.filter(entry -> entry.getValue().isActive())
            .forEach(entry -> process(entry.getKey(), entry.getValue()));
    }

    return null;
});
```

Do not call `stream().forEach(...)` and forget `close()`. Terminal operations such as `forEach`, `count`, `findFirst`, or `collect` do not close the Stream automatically. For resource-backed Streams, closing the Stream is a mandatory part of its usage lifecycle.

## 6. Implementing `entries` in a Custom Adapter

A custom adapter must return a `CloseableIterator` per the `KeyValueAdapter` contract. If the backend has its own cursor, the adapter must wire the cursor's lifecycle to the iterator's `close()`.

Suppose a client returns a cursor that can be iterated and closed:

```java
import java.util.Iterator;
import java.util.Map;

interface RemoteCursor<T> extends Iterator<T> {
    void close();
}
```

The `entries` implementation can use `ForwardingCloseableIterator`:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.data.keyvalue.core.ForwardingCloseableIterator;
import org.springframework.data.util.CloseableIterator;

@Override
public CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace) {
    RemoteCursor<Map.Entry<Object, Object>> cursor = client.scanEntries(keyspace);
    AtomicBoolean closed = new AtomicBoolean();

    return new ForwardingCloseableIterator<>(cursor, () -> {
        if (closed.compareAndSet(false, true)) {
            cursor.close();
        }
    });
}
```

`ForwardingCloseableIterator` delegates `hasNext()` and `next()` to the delegate iterator, and runs `closeHandler` when the caller invokes `close()`. `AtomicBoolean` ensures the handler closes the cursor only once if multiple code paths trigger closing.

This snippet illustrates implementing `entries`; a complete custom adapter must also implement the other SPI operations such as `put`, `get`, `contains`, `delete`, `getAllOf`, `count`, `clear`, and any methods required by the API version. `client.scanEntries(...)` is a hypothetical backend API, not a Spring Data method.

If the cursor's `close()` throws a checked exception, translate that error according to the adapter's contract, typically into an appropriate runtime exception. Do not silently swallow close failures when failing to release resources has operational impact.

## 7. Responsibilities of a Custom Adapter When Returning an Iterator

An `entries(keyspace)` implementation should clearly define the following behaviors:

| Scenario | Required behavior |
|---|---|
| Valid keyspace with data | Return an iterator traversing entries in the keyspace |
| Empty or non-existent keyspace | Return an empty iterator that can be closed safely |
| Caller reads everything | Caller can call `close()` to release resources |
| Caller stops early | `close()` immediately releases the cursor/connection |
| `hasNext()` or `next()` fails | Caller can still close the iterator; resources are released |
| Repeated calls to `close()` | Should be handled safely, avoiding closing backend resources multiple times |
| Multiple iterators on the same keyspace | Each iterator properly manages its own resources |

The adapter should not hold a single shared cursor across all callers. Each call to `entries` generally needs its own iteration context, because multiple requests may traverse the same keyspace concurrently.

The iterator must also specify how to handle backend cursor expiration, connection loss, or data mutations during iteration. The `CloseableIterator` contract only provides traversal and closing mechanics; it does not prescribe snapshot isolation, stable ordering, or backend consistency on its own.

## 8. Distinguishing Iterator Close from Adapter Destruction

`KeyValueAdapter` extends `DisposableBean`, so the adapter has its own bean lifecycle and Spring can invoke `destroy()` when the context closes. That is an adapter-level responsibility, distinct from `CloseableIterator.close()` at the single-iteration level.

| Lifecycle | Target | Purpose |
|---|---|---|
| Single iteration | `CloseableIterator.close()` | Close the cursor/result set/stream of that specific iteration |
| Adapter bean | `KeyValueAdapter.destroy()` | Release shared resources owned by the adapter/client |
| Application context | Spring container shutdown | Destroy beans according to container lifecycle |

Do not use `adapter.destroy()` as a substitute for closing the iterator after each traversal. Conversely, closing an iterator does not mean the adapter or shared client has been destroyed.

If the adapter owns a shared client and multiple iterators open cursors from that client, `destroy()` must handle stopping new work and closing the client per the lifecycle policy. Open cursors must also be closed or allowed to complete according to the backend contract.

## 9. Common Mistakes When Iterating Entries

**Using `Iterator` instead of `CloseableIterator`.** The plain type cannot express cursor closing. Preserve the closeable type returned by the adapter.

**Closing only after reading to completion.** The caller may exit early or encounter an error. Use `try-with-resources` to close on every exit path.

**Using a Stream without closing it.** Terminal operations do not close Streams automatically. Declare the Stream inside `try-with-resources`.

**Assuming `hasNext()` returning false automatically frees resources.** The caller contract still requires calling `close()`; do not rely on auto-closing if the implementation does not guarantee it.

**Destroying the adapter after every traversal.** `destroy()` belongs to the adapter bean lifecycle, not to individual cursors.

**Returning an iterator wrapping a cursor without forwarding close.** A custom adapter must wire `close()` to the actual backend resource.

**Sharing a single cursor across multiple callers.** Each traversal needs independent iterator state and resource lifecycle.

**Materializing all entries into a List.** Doing so can consume large amounts of heap and defeat the purpose of sequential streaming. Collect into a collection only when data sizes are appropriate.

## 10. Testing Resource Closing

Do not test only that entries are read properly; also verify that the close handler is invoked on normal completion, early exit, and error.

Example wrapper test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.ForwardingCloseableIterator;
import org.springframework.data.util.CloseableIterator;

class CloseableIteratorTest {

    @Test
    void closesDelegateAfterEarlyExit() {
        AtomicBoolean closed = new AtomicBoolean();

        CloseableIterator<Integer> iterator =
            new ForwardingCloseableIterator<>(
                List.of(1, 2, 3).iterator(),
                () -> closed.set(true)
            );

        try (CloseableIterator<Integer> entries = iterator) {
            assertThat(entries.next()).isEqualTo(1);
            // Caller stops before reading all entries.
        }

        assertThat(closed).isTrue();
    }
}
```

For a real custom adapter, add integration tests using a fake cursor or test backend to confirm:

1. `entries(keyspace)` returns the right keys and values.
2. An empty iterator closes safely.
3. Reading to completion and closing releases the cursor.
4. Exiting early and closing releases the cursor.
5. An exception while processing an entry still closes the cursor.
6. Two concurrent iterators do not accidentally close each other's resources.
7. Closing an iterator does not invoke `destroy()` on the adapter or shared client.
8. Adapter `destroy()` releases shared resources exactly once per the bean lifecycle.

## 11. Pre-Release Checklist for Custom Adapters

- `entries(String keyspace)` returns `CloseableIterator<Map.Entry<Object, Object>>` per contract.
- Keyspaces are validated and mapped to the right data region.
- Each iterator manages its own per-traversal resources.
- `close()` forwards to the real backend cursor/connection.
- Calling close multiple times does not fail or prematurely close shared resources.
- Callers use `try-with-resources` or explicitly close Streams.
- Early exit and exceptions still release resources.
- `CloseableIterator.close()` is not confused with `KeyValueAdapter.destroy()`.
- Output, ordering, and consistency are tested against the backend contract.
- Full datasets are not materialized if the use case requires streaming large collections.

`CloseableIterator` is the bridge between Java's iteration APIs and backend resource lifecycles. A custom adapter must return an iterator capable of closing its underlying resources, and callers must close the iterator or Stream after use. When both sides uphold their responsibilities, entry traversal can stop early, handle errors safely, and avoid leaking cursors or connections.

## References

- [KeyValueAdapter API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [KeyValueTemplate API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueCallback API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueCallback.html)
- [CloseableIterator API — Spring Data Commons](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/CloseableIterator.html)
- [ForwardingCloseableIterator API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/ForwardingCloseableIterator.html)
