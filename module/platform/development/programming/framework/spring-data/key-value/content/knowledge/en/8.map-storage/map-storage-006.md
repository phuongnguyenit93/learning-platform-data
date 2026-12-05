# Storing Object References and Consequences of Mutating Retrieved Objects

When using Spring Data KeyValue's Map adapter, it is important to understand that data in the Map may be held as **references to Java objects**. If an application reads an object and directly mutates fields on that exact object, the change may become visible on subsequent reads even without calling `update` or `save` again. The reason is that the variable holding the read result may point to the exact same object held by the Map.

This behavior differs from how many developers picture a database read: retrieving an independent copy, modifying the copy, and then sending an update command to persist changes. With the Map adapter, you should not assume every read creates a fresh snapshot. This lesson explains references, aliasing, the consequences of mutating retrieved objects, and how to write safer code when migrating to backends that use copying or serialization.

## 1. Objects and References in Java

In Java, a reference-type variable does not contain the entire object; it holds a reference to an object allocated in memory. When assigning one reference variable to another, Java normally copies the reference value rather than cloning the object.

For example:

```java
Product first = new Product("p-42", "Coffee", 5);
Product second = first;

second.setQuantity(8);

System.out.println(first.getQuantity()); // 8
System.out.println(first == second);     // true
```

`first` and `second` reference the same object. Mutating the object through `second` also changes the value observed through `first`. This is the foundation for understanding how a Map stores object references.

A `Map<K, V>` stores keys and values. When the value is a Java object, the Map can hold a reference to that object. Calling `put(key, object)` does not automatically create a deep copy of the object. If another variable continues referencing that object afterward, both sides observe the object's current state.

## 2. The Map Adapter and Aliasing

With `MapKeyValueAdapter`, saving an entity can be visualized using the following model:

```text
Product object P
       ^
       |
       +-------------------- product variable in application
       |
       +-------------------- value at (products, p-42) in Map
```

If the adapter keeps the object reference directly, both reference paths lead to object P. When the application mutates P, the Map still points to P, so subsequent reads can see the new state.

This is called *aliasing*: multiple variables or components referencing the same mutable object. Aliasing is not a bug in Java or in the Map; it is a natural consequence of the reference model. Problems arise when developers assume every read returns an independent copy.

## 3. Entity and Repository Example

Consider a `Product` entity mapped to the `products` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    public Product(String id, String name, int quantity) {
        this.id = id;
        this.name = name;
        this.quantity = quantity;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public int getQuantity() { return quantity; }
    public void setName(String name) { this.name = name; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
}
```

Repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Suppose the repository uses the Map adapter infrastructure. The application saves a product and then reads it back:

```java
Product created = new Product("p-42", "Coffee", 5);
repository.save(created);

Product loaded = repository.findById("p-42").orElseThrow();
```

At this point, `created` and `loaded` may both point to the object held by the Map. With the direct access path of the Map adapter, there is no serialization and deserialization step creating an independent object for each read.

## 4. Mutating a Retrieved Object Without Calling Update

Consider the following code:

```java
Product loaded = repository.findById("p-42").orElseThrow();

loaded.setQuantity(8);

Product loadedAgain = repository.findById("p-42").orElseThrow();
System.out.println(loadedAgain.getQuantity());
```

With a Map adapter keeping the same object reference, reading it back can return `8` even though the snippet did not call `repository.save(loaded)` after mutating it. The reason is that `loaded` references the very object held by the Map; the setter mutates the object in place.

It is important to distinguish:

- **Mutating an object:** a setter modifies the state of an existing object in memory.
- **Writing back via repository/template:** the application calls the storage API so the adapter executes a write operation per its contract.
- **Durable persistence:** data is stored by a backend across process boundaries or to a durable storage system.

These three are not synonymous. With the Map adapter, mutating an object can immediately change the value read back in memory; that neither proves an update command was issued nor means the data was durably persisted.

### 4.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant App as Application
    participant Repo as Repository
    participant Map as Map adapter
    App->>Repo: save(product)
    Repo->>Map: put(keyspace, id, object)
    Map-->>Repo: stored in memory
    App->>Repo: findById(id)
    Repo->>Map: get(keyspace, id)
    Map-->>Repo: object reference
    Repo-->>App: loaded
    App->>App: loaded.setQuantity(8)
    Note over App,Map: Shared referenced object mutated
    App->>Repo: findById(id) again
    Repo->>Map: get(keyspace, id)
    Map-->>Repo: same mutated object
    Repo-->>App: quantity = 8
```

The diagram illustrates the reference behavior of the Map adapter. When using another backend, the adapter may convert or copy data, so the observed outcome can differ.

## 5. Nested References Can Also Be Shared

Aliasing does not occur only on the root object. If an entity contains a collection or another mutable object, references to nested structures can also be shared.

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private java.util.List<String> tags;

    // Constructor, getters, and setters omitted.
}
```

Suppose `loaded.getTags()` returns the exact list inside the object held by the Map:

```java
Product loaded = repository.findById("p-42").orElseThrow();
loaded.getTags().add("featured");
```

Adding a tag mutates the list in place. If that list is still the child object referenced by the entity and the Map holds that entity, the next read may observe the new tag.

This also means a *shallow copy* may not isolate data. Creating a new `Product` object while reusing the same `tags` list still causes both `Product` instances to share the list. To create an independent snapshot, you must copy the mutable components that need isolation, not just copy outer-level references.

## 6. Why You Should Not Rely on This Behavior in Business Logic

Mutating a retrieved object and seeing changes immediately may seem convenient in a tiny example, yet it introduces serious risks as an application grows:

- **Unintended mutations:** one service mutates an object and another service observes the change despite no explicit save call.
- **Hard to roll back:** if a business operation fails after mutating the object, the Map may already reflect the new state; discarding the local variable alone does not restore the old state.
- **Unclear write boundaries:** readers of the code cannot tell where shared data actually gets modified.
- **Order-dependent tests:** one test mutating an object can cause another test to observe mutated state if the same store is reused.
- **Adapter differences:** another backend may return copies or newly deserialized objects, breaking code that relies on aliasing.
- **Concurrency:** multiple threads can mutate the same object simultaneously without synchronization rules or conflict control.

Therefore, treat the Map's retention of object references as a characteristic to understand for predicting behavior, not as an implicit update mechanism for business logic to depend on.

## 7. Calling Save/Update Explicitly

In application code, express the intent to persist changes explicitly via the repository or template:

```java
Product product = repository.findById("p-42").orElseThrow();
product.setQuantity(8);

repository.save(product);
```

With `KeyValueOperations`, you can use the appropriate update operation when the entry already exists:

```java
Product product = operations.findById("p-42", Product.class);
product.setQuantity(8);

operations.update(product);
```

Explicit write calls make code easier to read and easier to port to another adapter. They establish a clear point in the business flow where the application instructs the persistence layer to perform a write.

However, with a Map adapter holding the same reference, calling `save` or `update` after setters have already run may simply write back the object already observed by the Map. This call does not automatically create transactions, snapshots, or durability guarantees. Its value lies in honoring the data-access contract and keeping code decoupled from the Map's aliasing details.

## 8. How to Create Snapshots or Independent Copies

If you need to modify data without altering the object currently held by the Map, create an independent copy before mutating. For example:

```java
Product current = repository.findById("p-42").orElseThrow();

Product candidate = new Product(
        current.getId(),
        current.getName(),
        current.getQuantity()
);

candidate.setQuantity(8);

// Only request saving candidate after business checks pass.
repository.save(candidate);
```

The example above constructs a new `Product` with simple fields. For complex entities, copy nested mutable objects that need isolation as well. You can use copy constructors, factory methods, or controlled mappers; avoid general-purpose serialization merely to clone objects when unnecessary.

Another approach is using immutable objects: instead of mutating fields on the current object, create a new instance representing the new state. Immutable objects reduce the risk of aliasing causing state changes from multiple places, though explicit write workflows and an appropriate backend are still required.

## 9. Comparing the Map Adapter with Backends That Copy or Serialize

Backends do not necessarily share the same object-identity semantics:

| Characteristic | Map adapter keeping object references | Backend converting/serializing data |
|---|---|---|
| Stored value | May be a reference to a Java object | Typically a converted or serialized data representation |
| Re-reading | May return the same object reference | Typically constructs a new object from stored data |
| Mutating retrieved object | Can immediately change state inside the Map | Typically mutates only the application's object copy until written back |
| Isolating changes | Must copy manually if a snapshot is desired | May be provided by the backend/adapter via conversion, but verify |
| Durability | Data resides in process memory | Depends on backend and persistence configuration |

Do not assume that every remote backend always returns deep copies or that every Map adapter behaves identically across all versions. Inspect the specific adapter, converters, and actual data path. This table describes two common semantic models so you know what to verify.

## 10. Object References and Concurrency

Suppose two requests read product `p-42` concurrently. If both receive the same object reference, request A increments `quantity`, while request B concurrently sets `quantity` to another value. The final outcome depends on operation order and how fields are updated.

Even when the Map structure protects key/value access operations, that does not automatically make the value object thread-safe. The Map can protect `get` or `put` calls, while setters on the object and mutations on internal collections are separate operations.

To reduce risk:

- Avoid sharing mutable objects across multiple threads.
- Prefer immutable objects or copy on read when isolation is needed.
- Use synchronization or per-ID locking for concurrent updates when appropriate for the architecture.
- Design update operations with version checks or optimistic locking if supported by the backend.
- Do not treat the Map adapter as proof that a read-modify-write workflow is atomically safe.

With multiple application instances, each instance may also hold its own in-memory Map; in that case, there is no shared state synchronized across processes.

## 11. Testing Reference Behavior

A small test helps observe the difference between sharing the same reference and receiving a copy:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;

class ProductReferenceTest {

    @Test
    void mutationOfLoadedObjectIsVisibleThroughMapAdapter() {
        Product created = new Product("p-42", "Coffee", 5);
        repository.save(created);

        Product loaded = repository.findById("p-42").orElseThrow();
        loaded.setQuantity(8);

        Product reread = repository.findById("p-42").orElseThrow();

        assertSame(loaded, reread);
        assertEquals(8, reread.getQuantity());
    }
}
```

This is an illustrative test for a Map adapter configuration that directly stores object references. `repository` must be injected or initialized in the test with the same context and the same adapter; do not create a new adapter between saving and reading. When testing against another backend, do not keep `assertSame` as a general expectation; instead, verify the semantics promised by that backend.

Also consider adding cases for:

1. Mutating an object after reading without calling `save`, then reading again.
2. Creating a new copy, mutating the copy without saving, and checking whether the stored object was affected.
3. Copying an entity while intentionally sharing a mutable list, then mutating the list to observe nested aliasing.
4. Calling `save` after mutating and verifying the code clearly marks the write point.
5. Running tests independently with a fresh context to avoid state from prior tests affecting results.

## 12. Common Misconceptions

**Assuming `findById` always returns a copy.** With a Map adapter holding object references, the read result can be the exact stored object. Never assume an independent snapshot.

**Assuming changes take effect only after `save`.** If the object reference is shared, a setter can change state observed on the next read before `save` is called.

**Assuming calling `update` means durable persistence.** `update` is an abstraction operation. With the Map adapter, data still lives in memory and can be lost when the process terminates.

**Assuming a shallow copy isolates all changes.** Nested collections and mutable objects may still be shared between the original and the copy.

**Assuming a thread-safe Map means thread-safe values.** Safety of the Map structure does not automatically protect fields and child objects inside a value.

**Assuming every backend has the same object identity.** Adapters may convert or serialize data; verify actual semantics before relying on reference equality.

## 13. Hands-On Exercises and Checklist

**Exercise 1 — Observing aliasing:** save a `Product`, read it back, change `quantity`, and read it again without calling `save`. Record the result and explain it with a reference diagram.

**Exercise 2 — Comparing copies:** create a new `Product` from the retrieved object's data. Mutate the copy and determine whether the object in the Map is affected.

**Exercise 3 — Nested references:** add `List<String> tags` to `Product`. Compare shallow copy and deep copy by modifying elements in the list.

**Exercise 4 — Write boundary:** write a service that reads a `Product`, constructs a candidate state, checks business conditions, and then calls `save`. Ensure the stored object is not mutated before conditions pass.

**Exercise 5 — Different adapter:** run the same test suite against a backend that performs conversion or serialization. Compare object identity, unsaved mutations, and re-read behavior.

- [ ] I can explain object references and aliasing in Java.
- [ ] I understand that the Map adapter may keep direct references to stored objects.
- [ ] I can predict the consequence of mutating a newly read object without calling `update`.
- [ ] I distinguish object mutation, write operations, and data durability.
- [ ] I know that nested mutable references can also be shared.
- [ ] I can create independent snapshots or use immutable objects when needed.
- [ ] I do not infer value thread safety from Map thread safety.
- [ ] I re-verify semantics when switching to another adapter/backend.

When working with Map storage, always ask yourself whether the variable you hold is a snapshot or a reference to the stored object. With a Map adapter keeping object references, mutating a retrieved object can immediately alter the state seen on the next in-memory read. Creating copies, using immutable objects, and calling explicit write operations clarify mutation boundaries while reducing your application's coupling to adapter implementation details.
