# Reproducing Shared Reference Bugs and Designing Control Boundaries

In this capstone, you build a shopping cart store using Spring Data KeyValue and the Map adapter. The goal is to reproduce a subtle bug: a service reads an entity and modifies the received object without calling update; a subsequent read still sees the modified data. The root cause is that the in-memory adapter holds and returns the exact same Java object reference.

After reproducing it, you design a control boundary so callers cannot accidentally mutate stored objects. The practice exercise also distinguishes shared reference bugs from race conditions under concurrent updates, since the two problems require different protections.

## Context and Objective

The application manages shopping carts. A cart has multiple line items; each line contains an SKU and quantity. Both the entity and its line items are mutable to simulate common business code:

- The service creates a cart and saves it using KeyValueTemplate.
- The service reads the cart by ID.
- The caller receives the object and modifies the quantity.
- Another read observes the change even though the caller never called a save operation.

Expected outcomes after completing the capstone:

1. Understand why the Map adapter can return the same object reference that was stored.
2. Write a test reproducing the bug with identity assertions and observe the data changing.
3. Design deep copying at both write and read boundaries.
4. Test that mutating external objects does not alter data inside the store.
5. Distinguish aliasing from lost updates and choose the right synchronization mechanism.

## Data Model

The shopping cart uses a dedicated keyspace and an ID as the key. Each line item is a nested mutable object:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.util.ArrayList;
import java.util.List;

@KeySpace("shopping-carts")
public class ShoppingCart {

    @Id
    private String id;

    private List<CartLine> lines = new ArrayList<>();

    protected ShoppingCart() {
    }

    public ShoppingCart(String id, List<CartLine> lines) {
        this.id = id;
        setLines(lines);
    }

    public ShoppingCart(ShoppingCart source) {
        this(source.id, source.lines);
    }

    public String getId() {
        return id;
    }

    public List<CartLine> getLines() {
        return lines;
    }

    public void setLines(List<CartLine> lines) {
        this.lines = new ArrayList<>();
        for (CartLine line : lines) {
            this.lines.add(new CartLine(line));
        }
    }
}
~~~

Line item class:

~~~java
public class CartLine {

    private String sku;
    private int quantity;

    protected CartLine() {
    }

    public CartLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public CartLine(CartLine source) {
        this(source.sku, source.quantity);
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
~~~

ShoppingCart's copy constructor creates a new list and a new CartLine for each element. This is a deep copy for the current object graph. Writing only new ArrayList<>(source.getLines()) creates a new list, yet each CartLine inside remains the old object; changing quantity would still mutate the shared object.

## Configuring the Map Adapter and KeyValueTemplate

Create the adapter and template:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

ConcurrentHashMap protects the Map structure according to its contract. That does not mean ShoppingCart or CartLine objects are automatically copied, immutable, or thread-safe. The rest of the exercise uses KeyValueOperations to clearly expose the boundary between the store and Java objects.

With ShoppingCart annotated with @Id and @KeySpace, insert(entity) obtains the ID and keyspace from mapping metadata. When reading via findById(id, ShoppingCart.class), the template uses the entity type to resolve the keyspace and delegate to the adapter.

## Reproducing the Shared Reference Bug

The Map adapter holds Java objects in the Map. When put stores a mutable object and get returns that value, variables in the caller and the adapter point to the same instance. Write the following test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

class SharedReferenceTest {

    private KeyValueOperations operations;

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
        operations = new KeyValueTemplate(adapter);
    }

    @Test
    void mutationOfLoadedObjectChangesStoredValueWithoutUpdate() {
        ShoppingCart original = new ShoppingCart(
                "C-100",
                List.of(new CartLine("SKU-1", 2))
        );

        operations.insert(original);

        ShoppingCart loaded =
                operations.findById("C-100", ShoppingCart.class);

        assertSame(original, loaded);

        loaded.getLines().get(0).setQuantity(99);

        ShoppingCart loadedAgain =
                operations.findById("C-100", ShoppingCart.class);

        assertEquals(99, loadedAgain.getLines().get(0).getQuantity());
        assertSame(loaded, loadedAgain);
    }
}
~~~

The test confirms two things:

- assertSame shows that the read returns the exact instance that was inserted.
- Modifying CartLine on the loaded object causes the next read to see the new quantity even without an update call.

This is aliasing (multiple places holding references to the same object). It can happen even with a single thread. You do not need two threads to reproduce the bug.

Run the test and observe that it PASSES when the Map adapter in the active version holds direct object references. If another adapter serializes, deserializes, or copies values, identity assertions may behave differently; in that case, behavior must be verified against that adapter's contract.

## Identifying the Shallow Copy Trap

An insufficient fix is copying only the collection:

~~~java
List<CartLine> copiedLines =
        new ArrayList<>(source.getLines());
~~~

The new list only holds the old references. Both lists still point to the same CartLine instances. The following check demonstrates the issue:

~~~java
CartLine originalLine = source.getLines().get(0);
List<CartLine> copiedLines = new ArrayList<>(source.getLines());

copiedLines.get(0).setQuantity(50);

assertEquals(50, originalLine.getQuantity());
~~~

A deep copy must copy every mutable object inside. If the object graph also includes an address, promotions, or mutable metadata, you must decide to deep-copy those components as well. A copy constructor is only correct when it covers every mutable part accessible to callers.

## Designing Copy Boundaries in the Service

Create a service that never lets stored objects escape directly outside. The service copies when writing to the store and copies when returning data to callers:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ShoppingCartService {

    private final KeyValueOperations operations;

    public ShoppingCartService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void create(ShoppingCart cart) {
        operations.insert(new ShoppingCart(cart));
    }

    public ShoppingCart findById(String id) {
        ShoppingCart stored =
                operations.findById(id, ShoppingCart.class);

        return stored == null ? null : new ShoppingCart(stored);
    }

    public void update(ShoppingCart cart) {
        operations.update(new ShoppingCart(cart));
    }
}
~~~

Copying in both directions is necessary:

- On write: if the input is stored directly, the caller still holds a reference to the object in the Map and can mutate the data after create/update completes.
- On read: if the object fetched from the Map is returned directly, the caller can mutate stored data without going through the service.
- With nested objects: the copy must go deep into every accessible mutable component.

In this design, all business access must go through ShoppingCartService. If other code injects KeyValueOperations and mutates entities directly, it can bypass the copy boundary.

## Testing the Control Measure

The test below confirms that neither mutating the input after writing nor mutating the object after reading affects the value stored in the Map:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

class DefensiveCopyTest {

    private KeyValueOperations operations;
    private ShoppingCartService service;

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
        operations = new KeyValueTemplate(adapter);
        service = new ShoppingCartService(operations);
    }

    @Test
    void callerCannotMutateStoredValueThroughInputOrReadResult() {
        ShoppingCart input = new ShoppingCart(
                "C-200",
                List.of(new CartLine("SKU-2", 2))
        );

        service.create(input);
        input.getLines().get(0).setQuantity(70);

        ShoppingCart firstRead = service.findById("C-200");
        assertEquals(2, firstRead.getLines().get(0).getQuantity());

        ShoppingCart secondRead = service.findById("C-200");
        assertNotSame(firstRead, secondRead);
        assertNotSame(firstRead.getLines().get(0), secondRead.getLines().get(0));

        firstRead.getLines().get(0).setQuantity(80);

        ShoppingCart thirdRead = service.findById("C-200");
        assertEquals(2, thirdRead.getLines().get(0).getQuantity());
    }

    @Test
    void explicitUpdatePersistsCopiedValue() {
        service.create(new ShoppingCart(
                "C-201",
                List.of(new CartLine("SKU-3", 1))
        ));

        ShoppingCart changed = service.findById("C-201");
        changed.getLines().get(0).setQuantity(5);
        service.update(changed);

        assertEquals(
                5,
                service.findById("C-201").getLines().get(0).getQuantity()
        );
    }
}
~~~

Expected results:

| Action | Value in store |
|---|---:|
| Create cart with quantity = 2 | 2 |
| Mutate caller input to 70 after create | 2 |
| Read cart, mutate result to 80 | 2 |
| Call service.update with quantity = 5 | 5 |

Changes are persisted only when the caller invokes an explicit write API. This is a far more predictable contract for a mutable domain.

## Alternative Approach: Using Immutable Objects

When the domain fits, immutable objects drastically reduce aliasing risks. For example, CartLine can be a record:

~~~java
public record CartLine(String sku, int quantity) {

    public CartLine {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
    }
}
~~~

Records are only shallowly immutable. If a record contains a mutable List or mutable object, callers can still mutate the inner object. Use List.copyOf to protect the list structure, while ensuring elements are also immutable or deep-copied before storing.

With immutable objects, updates create a new instance instead of mutating fields. This lets multiple components share the same instance more safely, yet does not automatically solve lost updates if two threads read the same version and write two new instances.

## Distinguishing Shared References from Lost Updates

The two bugs can occur together but have different natures:

| Issue | How to reproduce | Primary mitigation |
|---|---|---|
| Shared reference (aliasing) | One caller mutates a read object; next read sees the change without an update | Immutable values or deep copy at read/write boundaries |
| Lost update | Two threads read the same snapshot and write two new results; later write overwrites earlier write | Locks, atomic updates, or backend-supported optimistic concurrency |
| Data race on field | Multiple threads mutate a mutable field on the same instance | Do not share mutable objects; synchronize or make immutable |
| Writes across multiple instances | Two JVMs update the same key using separate local locks | Distributed lock, compare-and-set, or backend transactions |

ConcurrentHashMap protects operations on the Map structure. It does not automatically protect the quantity field inside CartLine and does not make the sequence findById, mutate object, update atomic.

## Controlling Concurrent Updates in a Single JVM

Even after adding a copy boundary, if multiple requests can still update the same cart concurrently, you must synchronize read-modify-write. For example, use striped locks to lock by ID within a single process:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;
import java.util.stream.IntStream;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class LockedShoppingCartService {

    private final KeyValueOperations operations;

    private final Lock[] locks = IntStream.range(0, 64)
            .mapToObj(index -> new ReentrantLock())
            .toArray(Lock[]::new);

    public LockedShoppingCartService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void changeFirstLineQuantity(String cartId, int quantity) {
        Lock lock = locks[Math.floorMod(cartId.hashCode(), locks.length)];
        lock.lock();

        try {
            ShoppingCart stored =
                    operations.findById(cartId, ShoppingCart.class);

            if (stored == null) {
                throw new IllegalArgumentException("Cart not found: " + cartId);
            }

            ShoppingCart changed = new ShoppingCart(stored);
            changed.getLines().get(0).setQuantity(quantity);
            operations.update(changed);
        } finally {
            lock.unlock();
        }
    }
}
~~~

The lock spans the entire read, copy, modify, and write sequence. Striped locks let different carts run in parallel most of the time, though some IDs may share a stripe. Every writer in the process must follow the same mechanism; a direct write path through a repository or operations will bypass the lock.

In-JVM locks do not coordinate across multiple replicas. When running multiple instances, the backend must provide conditional writes/CAS, transactions, or an appropriate distributed lock. Adding @Version to an entity alone is insufficient if the adapter does not enforce optimistic locking atomically.

## Designing an Adapter with a Copy Boundary

If you want all callers of KeyValueOperations to receive copy semantics, you can place a copy/serialization boundary inside a custom adapter:

- put: store a representation independent of the input object.
- get: return a new object or deserialize the value into a new object.
- getAllOf/entries: do not expose internal mutable references.
- update: replace the value with a new representation according to the concurrency policy.

This kind of adapter must apply consistently across all read and write paths. Copying only in get without copying in put still lets callers mutate the input after saving. Copying only in put while returning internal references on reads still exposes aliasing.

Serialization/deserialization creates a clear reference boundary, but increases CPU and allocation overhead. Verify supported data types, schema/versioning, error handling, and performance before choosing that approach.

## Extension Exercises

Once the two main tests pass, make the following changes:

1. Add a second nested mutable object, such as Discount, and prove that a shallow copy still leaks aliasing.
2. Write a deep copy constructor for Discount and add identity assertions for every nested object.
3. Try replacing CartLine with a record and verify whether the list and its elements are truly immutable.
4. Spawn two threads updating the same cart concurrently and use CountDownLatch to force both to read the same state before writing.
5. Compare results without locks versus when all writers share the same striped lock.
6. Try calling operations directly from another service to confirm it can bypass the copy boundary or lock.
7. Measure allocations when deep-copying a cart with many lines; compare against serialization/deserialization if an experimental adapter is available.

## Acceptance Criteria

The capstone meets requirements when:

- The first test proves the Map adapter returns the same object reference under the current configuration.
- Mutating an object retrieved from the adapter changes the value read back without calling update.
- Copy-boundary tests prove mutating the input after create does not alter stored data.
- Copy-boundary tests prove mutating a read object does not alter stored data.
- The copy constructor produces a deep copy for all exposed mutable parts.
- Calling explicit update persists the new state.
- The write-up distinguishes aliasing, data races, and lost updates.
- The locking mechanism clearly states its single-JVM scope and multi-instance limitations.
- ConcurrentHashMap or @Version is not treated as an atomicity guarantee for arbitrary adapters.

## Conclusion

The Map adapter can store object references directly, so callers and the store may share a view of the same mutable instance. Mutating through that reference alters data even without calling update. This capstone reproduces the behavior with assertSame, then enforces control through deep copying at both write and read time or truly immutable objects. Under concurrency, address lost updates with locks or backend-supported atomic primitives; object copying solves aliasing only, and does not serialize competing updates.
