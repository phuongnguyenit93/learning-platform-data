# Duplicate Keys, Null IDs, and Differences Between Primitive and Wrapper Types

In Spring Data KeyValue, an entity's ID serves as the key to locate a value inside a keyspace. Therefore, two entities with the same ID in the same keyspace compete for the same storage slot. Null IDs also cause issues because the system lacks a stable identifier value to construct a key. When choosing an ID type, you also need to understand the difference between primitive types like `long` and wrapper types like `Long`: primitives always carry a default value, whereas wrapper types can represent an unassigned state.

In the `SPRING_DATA_KEY_VALUE` module, these rules directly affect how a Repository determines whether an entity is new or existing, how `save` chooses the write operation, and how `KeyValueTemplate` and adapters handle duplicate keys. `MapKeyValueAdapter` stores data in memory, yet identity rules around keyspace and ID still require clear design.

## 1. IDs Identify an Entity Within a Keyspace

Spring Data recognizes the ID property via `@Id`. The keyspace identifies the data group, while the ID identifies a value within that group. You can picture an entity's address as the pair `(keyspace, id)`:

```text
customers
  C-100 -> Customer(id=C-100, name=Linh)
  C-101 -> Customer(id=C-101, name=Minh)

orders
  C-100 -> Order(id=C-100, total=1250000)
```

The ID `C-100` appearing in both `customers` and `orders` is not necessarily a conflict because the two entities belong to different keyspaces. However, two `Customer` instances sharing ID `C-100` in the `customers` keyspace point to the same logical slot.

Entity example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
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
```

`@KeySpace("customers")` defines the keyspace for the entity; `@Id` marks the property used as the identifier. If no explicit keyspace is specified, the mapping context/adapter's default rules determine the keyspace. Do not infer keyspaces from SQL table names or repository names.

## 2. Two Entities with the Same ID Can Overwrite the Same Value

Consider two objects:

```java
Customer first = new Customer("C-100", "Linh");
Customer second = new Customer("C-100", "Minh");
```

Both share the `customers` keyspace and the ID `C-100`. If the write operation updates or puts a value by key, the second write can replace the previous value. The system does not automatically create a second record just because there are two distinct Java objects.

This is especially important when using `save`. With a typical KeyValue repository, `save` relies on entity information to determine whether an entity is new or existing: new entities go through an insert operation; entities that already have an ID go through an update operation. Consequently, two objects sharing the same non-null ID are generally treated as the same identity, and a subsequent `save` may update the value sitting at that key.

### Distinguishing `insert`, `update`, and `save`

| Operation | Meaning | Behavior on an Existing Key |
|---|---|---|
| `insert` | Adds a new entity with an unused identifier | Per `KeyValueTemplate`'s insert contract, an existing key is treated as a duplicate and may throw `DuplicateKeyException` |
| `update` | Writes new content for a known identifier | The value at the corresponding key is replaced with the updated entity |
| Repository `save` | Chooses insert or update based on the entity's new/existing state | If the entity is recognized as existing, `save` takes the update branch; it is not a mechanism for detecting two Java objects with the same ID |

Therefore, distinguish two scenarios: calling `insert` on a key that already holds data violates insert semantics; calling `save` with an entity that already has an assigned ID is typically a request to store/update the value at that ID. If the business requires rejecting every duplicate write, use the appropriate insert operation and verify that the adapter/backend enforces uniqueness as required.

Running `exists` or `findById` before writing can help display a friendly error message, but check-then-write consists of two separate operations. Under concurrent writes, both threads may observe that the key does not exist yet. Preventing duplicates under concurrency requires atomic operations or backend-enforced constraints; do not treat a service-layer check as an absolute uniqueness guarantee.

## 3. A Null ID Is Not an Identity Strategy

A null ID means the entity does not yet carry an identifier value. When a Repository needs to decide whether an entity is new or existing, `null` is commonly used to detect a new entity. However, that does not mean every adapter automatically generates IDs.

For an entity insert operation, Spring Data needs an ID to combine with the keyspace and determine the write location. If the ID remains `null`, the operation may be rejected because a valid key cannot be formed under the storage contract. `MapKeyValueAdapter` should not be assumed to act as a universal ID generator for all entities.

A simple approach is for the application to assign the ID before calling `save`:

```java
import java.util.UUID;

Customer customer = new Customer(
        UUID.randomUUID().toString(),
        "Linh"
);

customerRepository.save(customer);
```

With this approach, the ID already exists on the entity before the Repository chooses between insert and update. If the application uses another ID generator, ensure the ID is assigned at the right time and does not collide within the keyspace.

### Do Not Confuse a Null ID with an Empty String or Zero

`null`, `""`, `0`, and `"0"` are different values. If the ID is a string, an empty string is still an assigned value; if the ID is numeric, `0` is still a numeric value. Whether a value is treated as "new" depends on the ID type and Spring Data's new-entity detection strategy.

Do not use an empty string or `0` as an unassigned-ID marker unless the application explicitly defines and controls that convention. Use `null` with wrapper types when representing an unassigned ID, then assign a valid ID before saving.

## 4. Primitive and Wrapper Types Have Different Default States

In Java, primitive types cannot hold `null`. An unassigned `long` property defaults to `0`. The wrapper type `Long` can remain `null` until the application assigns a value.

| ID Declaration | Default Field Value | Can Represent Unassigned with `null`? |
|---|---:|---|
| `long id` | `0L` | No |
| `Long id` | `null` | Yes |
| `int id` | `0` | No |
| `Integer id` | `null` | Yes |
| `String id` | `null` | Yes |
| `UUID id` | `null` | Yes |

Example with a primitive type:

```java
@KeySpace("legacy-customers")
public class LegacyCustomer {

    @Id
    private long id;

    private String name;
}
```

A newly constructed object using the default constructor has `id == 0L`, even though the application has not actively assigned an ID. Under Spring Data's default new-entity detection strategy, a value of `0` on a primitive ID property is typically treated as indicating a new entity.

With a wrapper type:

```java
@KeySpace("customers")
public class CustomerRecord {

    @Id
    private Long id;

    private String name;
}
```

A new object has `id == null`, so the unassigned state can be represented directly. Once `id = 0L` is assigned, that is a populated ID; it is no longer equivalent to `null`.

### Consequences When ID Equals 0

With a primitive ID, `0` is the default value and is typically treated by Spring Data as indicating a new entity under the default strategy. If the business domain allows numeric ID `0` as a valid identifier, this can cause confusion: the entity may repeatedly be classified as new rather than existing.

The wrapper type `Long` clearly distinguishes `null` (unassigned) from `0L` (valid ID). This is a practical reason to prefer wrapper types when IDs may be generated after object construction or when `0` carries business meaning.

Note: Spring Data can use `@Version` or an entity implementing `Persistable` to determine newness via a different strategy. When these mechanisms are present, check the active strategy rather than looking solely at the ID. The null/primitive-zero ID rule describes the common default detection behavior.

## 5. Repository Example and How IDs Affect `save`

A repository can be declared as follows:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRecordRepository
        extends CrudRepository<CustomerRecord, Long> {
}
```

With an entity using `Long`:

```java
CustomerRecord customer = new CustomerRecord();
customer.setName("Linh");

// id is currently null: the entity is typically recognized as new.
// The application needs to assign an ID before the insert operation if no ID generator is configured.
customer.setId(100L);
customerRecordRepository.save(customer);
```

When loading the entity and changing a property:

```java
CustomerRecord existing = customerRecordRepository.findById(100L)
        .orElseThrow();

existing.setName("Linh Nguyen");
customerRecordRepository.save(existing);
```

The ID remains `100L`, so the Repository sees this as an entity that already has an identifier and takes the update branch. If a different object is created with ID `100L` and passed to `save`, it also targets the same keyspace/key. If the goal is to add a new record, a new ID must be allocated.

The snippets above illustrate the conceptual flow; constructors, getters/setters, and repository configuration should be filled in according to your actual application structure.

## 6. Rules for Safe ID Design

When designing a KeyValue entity, clearly define the following rules:

1. **Uniqueness scope:** Is the ID unique within a single keyspace or across the entire application? KeyValue typically locates records by keyspace and ID; if a broader scope is needed, design namespaces or ID rules accordingly.
2. **ID generation timing:** Is the ID created in the application, in an ID service, or by the backend? Rely only on mechanisms that are configured and tested.
3. **Unassigned values:** Choose wrapper types if you need to represent an unassigned ID; avoid relying on primitive defaults as an unmanaged sentinel.
4. **Duplicate behavior:** Decide whether duplicates should be rejected or updated; choose `insert` or `save` according to business semantics.
5. **Concurrency:** If multiple processes can allocate or write the same ID, use a low-collision ID generation mechanism and atomic uniqueness enforcement in the backend if required by the business.
6. **Stability:** After saving, do not arbitrarily change an entity's ID. Changing an ID effectively moves the value from an old key to a new key and may require updating related references.

UUIDs are usually suitable when you want to generate IDs in the application without a centralized counter. Incrementing numeric IDs can be convenient when ordering or short display values are needed, but safe allocation across multiple instances requires a coordination mechanism. Regardless of the type chosen, always define the uniqueness scope and collision handling.

## 7. Testing Duplicate Keys, Nulls, and ID Types

Test cases that align closely with your application's identity rules:

| Case | What to Verify |
|---|---|
| Two entities with the same ID, same keyspace | Second insert is handled per duplicate semantics; save/update may replace the current value |
| Two entities with the same ID, different keyspaces | Not confused as the same storage slot if the adapter isolates keyspaces properly |
| Entity with a null ID | Repository detects the new state; insert does not silently fabricate an unintended identifier |
| Entity with `Long` ID equal to `0L` | Value `0` is handled as an assigned ID under the default strategy |
| Entity with unassigned `long` ID | Default value `0` is accounted for in the new-entity detection strategy |
| Two threads allocating the same ID | Whether the backend enforces atomic duplicate-write protection as required |
| Changing ID after saving | How the application handles the old key, new key, and related references |

With `MapKeyValueAdapter`, tests confirm the in-memory behavior of the adapter in use. They do not prove that another adapter handles duplicates, transactions, or multi-instance synchronization the same way. Re-test against the actual backend before relying on those guarantees.

## 8. Key Takeaways

- An entity's logical address is the `(keyspace, id)` pair; duplicate IDs within the same keyspace can write to the same slot.
- `insert` carries insert semantics and may throw `DuplicateKeyException` when a key already exists; `update` replaces the value; Repository `save` selects a branch based on new/existing state.
- A null ID typically denotes a new entity, but that does not mean every adapter auto-generates IDs. Assign an ID before saving if no ID generation mechanism is configured.
- `long` and `int` cannot be null and default to `0`; `Long` and `Integer` can be null. Under the default strategy, a primitive numeric ID of `0` is typically treated as new.
- Wrapper types clearly distinguish an unassigned ID from a valid ID of `0`. Consider `Long`, `Integer`, `String`, or `UUID` when an unassigned state is needed.
- `@Version` or `Persistable` can change how new entities are detected; verify which strategy is in effect.
- Checking existence before writing is not a substitute for atomic duplicate protection in the backend under concurrent writes.
