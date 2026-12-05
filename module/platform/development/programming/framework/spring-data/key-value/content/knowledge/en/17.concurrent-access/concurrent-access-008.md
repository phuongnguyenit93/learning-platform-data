# Optimistic Locking and Version Checking When Adding Custom Support

When two requests concurrently read and update an entity, the later write can accidentally overwrite the earlier write's changes. Optimistic locking detects this situation using a version number: each update must prove that the stored version still equals the version the caller read.

In Spring Data KeyValue, the `@Version` annotation must be distinguished from a complete optimistic locking mechanism. The KeyValue documentation describes `@Version` in the new-entity detection strategy; meanwhile, the `KeyValueAdapter` contract provides operations such as `get` and `put` without a standard expected-version parameter or compare-and-set operation. Therefore, do not assume that merely adding `@Version` makes the Map adapter automatically check conflicts. If an application needs to protect concurrent updates, you must verify the specific adapter or implement atomic version checking yourself.

## 1. The Lost Update Problem

Suppose a product has a price of 100,000 VND and version 4. Two requests concurrently read that data:

1. Request A reads price 100,000, version 4.
2. Request B also reads price 100,000, version 4.
3. A changes the price to 110,000 and saves.
4. B changes the product name and saves its stale copy, where the price is still 100,000.

If B's write does not check the version, A's price change can be overwritten. This is a *lost update* bug.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Store

    A->>S: Read entity version 4
    S-->>A: Price 100,000, version 4
    B->>S: Read entity version 4
    S-->>B: Price 100,000, version 4
    A->>S: Write price 110,000, expected 4
    S-->>A: Success, version 5
    B->>S: Write new name, expected 4
    S-->>B: Conflict: current version is 5
~~~

Optimistic locking does not hold a lock while the user is editing. It checks for conflicts at write time, allowing reads to proceed without waiting for one another. This mechanism fits when conflicts are rare and processing time between reading and writing can be long.

## 2. Version Checking Rules

A record can store an integer version alongside its data. When newly created, the version starts at a conventional value, typically 0. When updating, the caller sends back the version it read:

- If the version in the store equals the version sent by the caller, the update is accepted and the version increments by 1.
- If the version in the store differs from the version sent by the caller, the data changed after the read; reject the update.
- If the record was already deleted, an update targeting an old version must also be rejected.
- When deletion requires optimistic locking protection, the delete operation must also compare the version before removing the record.

The rules can be expressed as a conditional update:

~~~text
current = store.get(id)

if current does not exist:
    report conflict or not-found according to the use case
else if current.version != expectedVersion:
    reject with OptimisticLockingFailureException
else:
    store[id] = newValue with version = expectedVersion + 1
~~~

The decisive point is that checking and writing must be atomic. If you only read the version, compare it in Java, and call `put` separately, another request can still write between those two operations. That remains a race condition.

## 3. Role of @Version in Spring Data

`@Version` belongs to Spring Data Commons and marks the version property on an entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Spring Data uses the `@Version` property in its new-entity detection strategy: with a wrapper type such as `Long`, a `null` value indicates a new entity; with primitive numeric types, the default value 0 is treated as new. When no version property exists, Spring Data can fall back to checking the ID.

That does not automatically prove the adapter in use performs compare-and-set on update. Spring Data KeyValue documentation describes `@Version` under entity state detection, whereas `KeyValueAdapter` exposes `put(id, item, keyspace)` and `get(id, keyspace)` without a dedicated expected-version parameter. Therefore, check the actual implementation before relying on optimistic locking.

With a Map-backed store, `MapKeyValueAdapter` uses `ConcurrentHashMap` by default. This structure supports concurrent Map operations, but a sequence of reading, comparing version, and writing a new value does not automatically become an atomic operation. The `@Version` annotation and a thread-safe Map alone are insufficient to prevent lost updates.

## 4. Designing a Store with Atomic Compare-and-Set

When adding optimistic locking yourself, the store must provide a conditional update operation. One implementation approach for an in-JVM Map is using `ConcurrentHashMap.compute(key, ...)`, because computation for a given key executes atomically.

The example below illustrates a storage core for `Product`. The store holds an immutable snapshot containing the version and data, separate from the object the caller edits:

~~~java
import java.math.BigDecimal;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.dao.OptimisticLockingFailureException;

record ProductSnapshot(String name, BigDecimal price) {
}

record StoredProduct(long version, ProductSnapshot data) {
}

public class VersionedProductStore {

    private final ConcurrentHashMap<String, StoredProduct> records =
        new ConcurrentHashMap<>();

    public Product insert(Product product) {
        StoredProduct initial = new StoredProduct(
            0L,
            snapshot(product)
        );

        StoredProduct previous =
            records.putIfAbsent(product.getId(), initial);

        if (previous != null) {
            throw new IllegalStateException(
                "Product already exists: " + product.getId()
            );
        }

        product.setVersion(initial.version());
        return product;
    }

    public Product update(Product product) {
        Long expectedVersion = product.getVersion();

        if (expectedVersion == null) {
            throw new IllegalArgumentException(
                "Updated entity must have a version"
            );
        }

        AtomicReference<StoredProduct> saved = new AtomicReference<>();

        records.compute(product.getId(), (id, current) -> {
            if (current == null) {
                throw new OptimisticLockingFailureException(
                    "Product no longer exists for update: " + id
                );
            }

            if (current.version() != expectedVersion) {
                throw new OptimisticLockingFailureException(
                    "Version changed for product " + id
                );
            }

            StoredProduct next = new StoredProduct(
                current.version() + 1,
                snapshot(product)
            );

            saved.set(next);
            return next;
        });

        product.setVersion(saved.get().version());
        return product;
    }

    public Optional<Product> findById(String id) {
        StoredProduct stored = records.get(id);

        if (stored == null) {
            return Optional.empty();
        }

        Product copy = new Product(
            id,
            stored.data().name(),
            stored.data().price()
        );
        copy.setVersion(stored.version());

        return Optional.of(copy);
    }

    private ProductSnapshot snapshot(Product product) {
        return new ProductSnapshot(
            product.getName(),
            product.getPrice()
        );
    }
}
~~~

In this example:

- `insert` uses `putIfAbsent` so an existing record is not overwritten.
- `update` obtains the version read by the caller, then checks and replaces the snapshot inside a single `compute` call.
- If the record is missing or the version mismatches, the store throws `OptimisticLockingFailureException`.
- On a successful update, the store increments the version and sets the new version on the entity.
- `findById` constructs a new object from the snapshot so callers do not directly mutate the stored object.

This is the algorithmic core illustrating the logic, not yet a complete `KeyValueAdapter` implementation. When integrating into Spring Data KeyValue, a custom adapter needs to extract the expected version from `@Version` metadata, route writes of the relevant entity through compare-and-set, and ensure every update path goes through that logic. Do not leave a regular `put` path that bypasses version checking.

## 5. Why Is a Snapshot or Copy Needed on Read?

The Map adapter stores Java objects inside a Map. If `findById` returns the exact reference residing in the Map, a caller mutating object properties can alter data in the store before `save` is called.

When that happens, a custom version check can lose its meaning:

1. The store holds object P with version 4.
2. The caller receives the same reference P.
3. The caller mutates P and increments version to 5.
4. The object in the Map already carries version 5 because it is the same reference.
5. A subsequent write no longer sees the version 4 snapshot to compare against.

There are two ways to handle this:

- **Copy on read and write:** the store holds a snapshot or copy; callers operate on a separate object.
- **Use immutable entities:** every change creates a new object; the store replaces the reference only after compare-and-set succeeds.

Do not rely on `ConcurrentHashMap` to solve mutable object aliasing. Thread safety of the Map structure does not protect internal state of stored objects.

## 6. Distinguishing Optimistic Updates from Pre-Write Checks

The following snippet is insufficient to protect updates:

~~~java
Product current = repository.findById(id).orElseThrow();

if (current.getVersion().equals(command.version())) {
    repository.save(command.toProduct());
}
~~~

Between the comparison step and `save`, another request can write a new version. Both requests can pass the condition before one request overwrites the other.

This is a *check-then-act* bug. To avoid it, the store must combine version checking with updating in an atomic operation such as `compute`, `replace(key, oldValue, newValue)`, a conditional update statement, or a backend compare-and-set transaction.

Simply placing `synchronized` around a service only coordinates threads passing through the same monitor within the same JVM. It does not protect when there are multiple service instances or another write path bypassing the monitor.

## 7. Multiple Instances Require Backend Atomic Mechanisms

`ConcurrentHashMap.compute` guarantees atomicity only within a single process. If an application runs multiple instances, each instance has its own Map and cannot see versions on other instances.

With a custom adapter connecting to an external store, updates must use an atomic mechanism provided by the backend, such as:

- A conditional update like `WHERE id = ? AND version = ?`, simultaneously incrementing the version and checking the affected row count.
- A compare-and-set command or atomic script on a key-value server.
- A conditional transaction if supported by the backend and actually used by the adapter.

If the backend reports zero records updated, the custom adapter should distinguish a non-existent record from a version mismatch per the application's contract. Stale versions are typically represented by `OptimisticLockingFailureException`, which belongs to `ConcurrencyFailureException` in Spring DAO.

## 8. Handling Conflicts at the Service Layer

When versions do not match, do not automatically re-save the same stale object. The caller must read the latest data and decide how to handle it:

- Report a conflict and ask the user to reload.
- Compare modified fields and merge if business rules permit.
- Retry with a bounded limit after reloading and reapplying the update intent onto the new version.
- Log identifying details, expected version, and conflict outcome; avoid logging full sensitive data.

Example handling in a service:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final VersionedProductStore store;

    public ProductCommandService(VersionedProductStore store) {
        this.store = store;
    }

    public Product rename(String id, String newName, long expectedVersion) {
        Product product = store.findById(id).orElseThrow();

        if (!product.getVersion().equals(expectedVersion)) {
            throw new OptimisticLockingFailureException(
                "Product has already been updated by another request"
            );
        }

        // Create updated instance from the snapshot just read.
        Product changed = new Product(
            product.getId(),
            newName,
            product.getPrice()
        );
        changed.setVersion(expectedVersion);

        return store.update(changed);
    }
}
~~~

Checking the version in the service enables early feedback, yet compare-and-set inside the store remains the decisive step because data can change after the read. When conflicts are translated into HTTP responses, applications typically return HTTP 409 Conflict with a stable error code so clients know to reload data.

Do not retry indefinitely. Under continuous contention, infinite retries can amplify load and mask a design issue. Set retry limits, appropriate backoff, and automatically retry only when the operation can be safely reapplied onto a new version.

## 9. Testing Two Competing Updates

An important test is simulating two callers reading the same version and then writing sequentially:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class VersionedProductStoreTest {

    @Test
    void rejectsUpdateFromStaleVersion() {
        VersionedProductStore store = new VersionedProductStore();
        store.insert(new Product(
            "p-1",
            "Keyboard",
            new java.math.BigDecimal("1000000")
        ));

        Product requestA = store.findById("p-1").orElseThrow();
        Product requestB = store.findById("p-1").orElseThrow();

        requestA.setName("Keyboard A");
        store.update(requestA);

        requestB.setName("Keyboard B");

        assertThatThrownBy(() -> store.update(requestB))
            .isInstanceOf(OptimisticLockingFailureException.class);

        Product latest = store.findById("p-1").orElseThrow();
        assertThat(latest.getName()).isEqualTo("Keyboard A");
        assertThat(latest.getVersion()).isEqualTo(1L);
    }
}
~~~

The test confirms request A updates version 0 to 1; request B still holds version 0 and is rejected. Stored data remains A's change.

Beyond sequential tests simulating a stale version, write genuine concurrency tests with multiple threads updating the same ID simultaneously. Results must ensure only one update using the same expected version succeeds. When testing a custom adapter, also verify that `repository.save`, `KeyValueTemplate.update`, and versioned deletes all go through the checking mechanism provided by the adapter.

## 10. Limitations and Implementation Checklist

- [ ] Determine whether the current adapter truly supports optimistic locking or only maps the `@Version` property.
- [ ] Do not treat `@Version` alone as proof that compare-and-set is active.
- [ ] Preserve the expected version read by the caller and increment the version after every successful update.
- [ ] Combine version checking and writing the new value in a single atomic operation.
- [ ] Use snapshots/copies or immutable entities to prevent callers from directly mutating objects inside the Map.
- [ ] Ensure all write and delete paths needing protection check the version.
- [ ] With multiple instances, use atomic operations on a shared backend.
- [ ] Throw `OptimisticLockingFailureException` when a stale version is detected.
- [ ] Handle conflicts in the service; do not retry indefinitely or re-save the stale object.
- [ ] Test stale versions, two competing updates, and different write paths.

Optimistic locking is only trustworthy when version comparison and data updating execute atomically on the authoritative store. In Spring Data KeyValue, verify the adapter's capabilities first; if adding custom support, place compare-and-set inside the custom adapter/store and keep stored data copies isolated from caller objects.

## References

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data @Version API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/annotation/Version.html)
- [OptimisticLockingFailureException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)
