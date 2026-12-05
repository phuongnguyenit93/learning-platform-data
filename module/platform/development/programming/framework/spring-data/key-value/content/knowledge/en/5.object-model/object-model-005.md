# Mutable Objects and the Effects of Reference Sharing

In Java, a reference variable holds the address of an object. When assigning one reference variable to another, both variables can point to the same object. If that object is mutable, everywhere holding a reference to it can observe the changes.

This is especially notable when using Spring Data KeyValue with **MapKeyValueAdapter**. The Map adapter stores values in the process's memory and holds Java objects directly as values. When the same object is shared across services, templates, and callers, mutating a property can change the data sitting inside the Map even without a subsequent explicit write operation. This behavior differs from adapters that have a serialization or copying boundary.

## Objectives

After this lesson, you will be able to:

- Distinguish between an object and a reference variable in Java.
- Explain aliasing and why multiple references can observe the same mutable object.
- Recognize the impact of shared references when saving and reading entities through MapKeyValueAdapter.
- Distinguish mutating an in-memory object from writing updates through an adapter with its own storage mechanism.
- Reduce unintended side effects using immutable objects, defensive copies, and clear update rules.
- Recognize the risks when multiple threads concurrently mutate an entity.

## 1. Objects and Reference Variables in Java

An object is created in memory. A reference variable holds the handle used to access that object. For example:

~~~java
Product first = new Product("SKU-01", "Keyboard");
Product second = first;
~~~

The assignment **second = first** does not create a new Product. Both variables point to the same object:

~~~mermaid
flowchart TD
    A["Variable first"] --> C["A single Product object"]
    B["Variable second"] --> C
~~~

If the Product class is mutable:

~~~java
second.setName("Mechanical keyboard");

System.out.println(first.getName()); // Mechanical keyboard
~~~

then reading via **first** also sees the new name because **first** and **second** are two references to the same object.

The situation where multiple variables or components access the same object is called **reference sharing**. When an object can change its state after creation, that object is a **mutable object**.

### Mutable and Immutable

- **Mutable object:** state can change after initialization. For example, a Product with setters for name or price.
- **Immutable object:** state cannot change after initialization. For example, a class with only final fields, no setters, and no exposed mutable internal structures.

A class with final fields is not necessarily immutable. If a final field points to a mutable List, the List's contents can still be modified. Immutability must account for both internal state and any references the class exposes externally.

## 2. Aliasing and the Impact of Reference Sharing

**Aliasing** occurs when multiple variables or components hold references to the same object. This is normal Java behavior, but it can produce subtle effects if mutation rights are not controlled.

For example:

~~~java
Product product = new Product("SKU-01", "Keyboard");
Product selected = product;
Product cached = product;

selected.setName("Mechanical keyboard");

System.out.println(product.getName()); // Mechanical keyboard
System.out.println(cached.getName());  // Mechanical keyboard
~~~

A change made through **selected** affects reads through both **product** and **cached**. No data synchronization takes place among the three variables; they already point to the same object.

### Reference Address vs. Object Copy

| Operation | Result |
|---|---|
| `Product b = a;` | Copies the reference value; both variables point to the same object. |
| `new Product(a.getId(), a.getName())` | Creates a new Product object with the supplied values. |
| `b.setName("New")` when `b == a` | Mutates the state of the object accessed by both variables. |
| Comparing `a == b` | Checks whether the two variables point to the exact same object. |
| Comparing `a.equals(b)` | Checks equality according to how the class defines it. |

Do not use `==` to compare the business content of two entities. `==` answers a question about object identity; `equals` answers a question about equality according to the class contract.

## 3. Reference Sharing When Using MapKeyValueAdapter

MapKeyValueAdapter is an adapter backed by an in-memory Map. Values are held as Java objects; the Map adapter does not automatically serialize objects into durable storage or create deep copies on every read and write. Consequently, under typical Map adapter usage, mutable entities must be treated as objects that may be shared across multiple references.

Entity example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private final String id;

    private String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Using the template:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
    new KeyValueTemplate(new MapKeyValueAdapter());

Product product = new Product("SKU-01", "Keyboard");
operations.insert(product);

product.setName("Mechanical keyboard");

Product loaded = operations.findById("SKU-01", Product.class);
System.out.println(loaded.getName());
~~~

With the Map adapter storing objects directly, mutations on a saved object can be observed on subsequent reads because the Map is holding that exact object. If the template and adapter have no additional conversion or copying layer, the returned reference may also be the same object. Do not generalize this behavior to all KeyValueAdapter implementations: other adapters may serialize, map, or copy values in their own ways.

### Why Does This Matter?

With the Map adapter, the boundary between the object a service uses and the object stored in the Map may not be isolated. For example, a service that receives a Product and changes its name for a preview screen might accidentally mutate the state held in the Map as well.

This can make read results depend on execution order. One component mutating the object earlier will affect another component reading it later.

## 4. Mutating an In-Memory Object vs. Updating Persisted Data

Distinguish between two actions:

1. **Mutating object state:** calling a setter or modifying a collection inside the object.
2. **Writing updates through the storage abstraction:** calling the update/save operation provided or required by the adapter.

With MapKeyValueAdapter storing objects directly, mutating state via the same reference can become immediately visible inside the Map. This can mislead an application into assuming every adapter works the same way.

With adapters that serialize or create copies, mutating an object on the application side does not necessarily alter stored data. The application must call the update operation according to the adapter or repository contract. When migrating from the Map adapter to another adapter, explicitly verify when data is persisted.

A maintainable rule is to treat a read entity as a value that must be updated intentionally:

~~~java
Product product = operations.findById("SKU-01", Product.class);

if (product != null) {
    product.setName("Mechanical keyboard");
    operations.update(product);
}
~~~

This example clarifies the update intent. How a particular adapter handles object references might make the update call unnecessary to see changes in the Map, yet the explicit call makes business code easier to understand and safer when swapping adapters. Check the operation contract of the adapter in use; do not assume update has identical side effects in every implementation.

## 5. Risks of Sharing Mutable Objects

### Unintended Side Effects

A service might mutate an entity for display, normalization, or temporary calculation. If that service holds a reference shared with the Map store, the data seen elsewhere can change along with it.

### Hard-to-Trace Mutation Sources

When multiple components can modify the same object, it becomes difficult to determine which code path altered its state. Bugs often surface during a later read, while the root cause lies in an earlier mutation.

### Inconsistent State

An object with multiple related properties can be observed mid-update while one code path modifies fields one by one. For instance, updating price and discount separately can let another thread read an incomplete combination of values.

### Race Conditions Across Threads

The Map adapter may use a thread-safe Map structure for Map operations, but that does not make mutable objects stored inside the Map automatically thread-safe. Two threads calling setters on the same Product can still overwrite each other's changes or observe inconsistent state.

Do not equate container thread-safety with value thread-safety. If entities are shared across multiple threads, use immutable objects, proper synchronization, or atomic update mechanisms by design.

## 6. How to Reduce Risk

### Prefer Immutable Objects When Appropriate

If an entity does not need to change after creation, design the class without setters and with final fields:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public final class ProductSnapshot {

    @Id
    private final String id;

    private final String name;

    public ProductSnapshot(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

This example illustrates immutable design. Ensure the mapping and entity instantiation mechanisms of your Spring Data version support the corresponding constructor. For objects containing Lists, Maps, or other mutable objects, protect nested internal structures as well.

### Create Defensive Copies at Boundaries

If a service needs to modify data temporarily, create a separate object rather than mutating a shared one directly:

~~~java
Product stored = operations.findById("SKU-01", Product.class);

if (stored != null) {
    Product draft = new Product(stored.getId(), stored.getName());
    draft.setName("Preview name");

    // Use draft only for temporary processing.
    System.out.println(draft.getName());
}
~~~

A **defensive copy** is a copy created to protect the original object from external modifications. The example above copies simple fields; if an object has collections or nested objects, deep-copy any mutable components that the service might modify.

### Restrict Mutation Access

Do not pass mutable entities to every application layer when the receiving layer only needs to read data. Return DTOs or read-only interfaces to reduce the number of places capable of changing state.

~~~java
public record ProductView(String id, String name) {
}

Product product = operations.findById("SKU-01", Product.class);

ProductView view = product == null
    ? null
    : new ProductView(product.getId(), product.getName());
~~~

A DTO is a data representation tailored for a specific purpose. Creating a DTO separates reading data from the ability to mutate the entity.

### Define Clear Update Rules

Designate a single owner responsible for modifying entities. For instance, a business service receives a rename request, checks invariants, and performs the update operation. Avoid letting controllers, mappers, caches, and multiple services mutate the same object without rules.

### Control Concurrent Access

If multiple threads operate on the same entity, design a synchronization policy. You can use immutable snapshots, appropriately scoped locks, or updates that create a new object. Choose the solution based on your application's consistency requirements and concurrency level.

## 7. Distinguishing Identity, Equality, and Copies

These three concepts are frequently confused:

| Concept | Question | How It Is Checked or Expressed |
|---|---|---|
| Identity | Do two variables point to the same object? | The `==` operator |
| Equality | Are two objects considered equal in business logic? | `equals()` and `hashCode()` |
| Copy | Is there a new object with copied state? | Constructor, factory, or mapper creating a new object |

Two objects with different identities can still be equal under equality if they share the same ID and the class defines `equals` that way. Conversely, two variables with the same identity always access the exact same object state.

Avoid implementing `equals` and `hashCode` using mutable fields if the object is used as a key in a HashMap or HashSet. When a field involved in hashing changes after the object is inserted into the collection, the collection may fail to locate the element as expected.

For MapKeyValueAdapter, the key storing an entity is typically derived from ID metadata. Therefore, do not mutate the ID after saving. Changing a business property like name is different from changing the key used to locate the record.

## 8. Self-Check

1. When executing `Product second = first;`, how many Product objects are created?
2. Why can calling `second.setName(...)` change the result read through `first`?
3. What surprises can storing mutable objects in a Map via MapKeyValueAdapter cause for another service holding the same reference?
4. Why does a thread-safe container not mean the entities inside it are thread-safe?
5. When switching to an adapter with serialization, why should you not rely on mutating an in-memory object to update persisted data?
6. What extra work must a defensive copy do when an entity contains a List or nested mutable objects?

**Answer hints:** reference assignment does not create a new object; both variables point to the same object; mutations can be seen through aliases; thread safety of a Map does not protect the mutable state of its values; an adapter with serialization requires write operations per its contract; a defensive copy must also copy nested mutable components if they could be modified.

## Conclusion

Mutable objects can be referenced by multiple components simultaneously. With MapKeyValueAdapter, values are kept in memory as Java objects, so reference sharing can alter state observed by other components. This behavior depends on the adapter implementation and data-conversion boundaries; do not apply Map-specific assumptions to every KeyValue store. Immutable design, defensive copies, read-only DTOs, and centralized update rules help reduce unintended mutations while making the application easier to migrate across adapters and safer under concurrent access.
