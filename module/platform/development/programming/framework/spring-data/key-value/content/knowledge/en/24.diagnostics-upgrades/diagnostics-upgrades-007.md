# Changing Results Due to Map Order or Shared Object References

When using Spring Data KeyValue with the Map adapter, some results may vary even when the business data appears unchanged. Two common causes are **unpredictable Map iteration order** and **multiple components holding references to the same mutable object**.

Iteration order can depend on the Map implementation, the order of entry additions/removals, and internal structure sizing. If an application takes the first element, picks the newest record based on returned order, or produces output without sorting, results can differ between runs.

Aliasing happens when multiple variables or multiple entities reference the same object. If the adapter or converter retains that exact instance, mutations made through one reference become visible through another. How often this happens depends on the adapter, conversion, and how objects are constructed; do not assume every save/find always deep-copies or always preserves the same instance.

This article explains how to recognize these two issue groups, test to verify actual behavior, and upgrade code so results are stable and deterministic.

## 1. Two Sources of Non-Deterministic Results

Suppose the application stores `Customer` in the `customers` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Repository used in the example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

If a service reads all `Customer`s and takes the first element:

```java
Customer first = customerRepository.findAll()
        .iterator()
        .next();
```

This code implicitly assumes the order of `findAll()` is meaningful. The repository returns a collection of entities; if the contract specifies no ordering, the first element cannot be treated as the oldest, newest, or most important record.

The second source is shared mutable objects:

```java
import java.util.ArrayList;
import java.util.List;

List<String> permissions = new ArrayList<>();
permissions.add("READ");

UserProfile first = new UserProfile("user-1", permissions);
UserProfile second = new UserProfile("user-2", permissions);
```

Both `UserProfile`s reference the same `List`. Adding a permission to `permissions` causes both profiles to observe the change if there is no defensive copy.

Both issues can occur simultaneously: returned order shifts while data inside entities is also mutated through another reference.

## 2. The Map Interface Does Not Guarantee a Universal Iteration Order

`Map` in Java describes a key-value mapping. The interface does not require every implementation to maintain the same ordering.

| Implementation | Iteration Order | Key Characteristics |
|---|---|---|
| `HashMap` | Not guaranteed | Optimized for hash lookups; order can change when internal structure resizes or mutates |
| `LinkedHashMap` | Insertion order or access order depending on configuration | Can preserve insertion order; incurs extra entry-linking overhead |
| `TreeMap` | By comparator or natural ordering of keys | Maintains key order; lookup/update typically O(log n) |
| `ConcurrentHashMap` | Not guaranteed | Supports concurrent access; iteration has weakly consistent semantics |

Do not infer ordering guarantees from a single run. A `HashMap` may happen to return the same order across multiple tests, but that creates no contract for the application.

`LinkedHashMap` can preserve insertion order, but only when that exact Map is used and data is added in the desired sequence. If the adapter swaps implementations or data is loaded from another source, the application still needs an explicit ordering contract.

`TreeMap` sorts by key, not automatically by an entity property like `createdAt` or `name`.

## 3. Do Not Use Position in findAll as a Business Rule

Operations like the following are error-prone:

```java
Iterable<Customer> customers = customerRepository.findAll();

Customer first = customers.iterator().next();
```

This snippet does not prove `first` is the newest record. Similarly, do not use the last element to infer the oldest record or pick a representative entity by Map order.

If business logic requires ordering, express that ordering using data:

- Creation or update timestamp.
- Priority or rank.
- Application-managed sequence number.
- ID used as a tie-breaker when two primary values are equal.

Example sorting by name descending, then by ID for a deterministic result:

```java
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<Customer> nameDescending =
        StreamSupport.stream(customerRepository.findAll().spliterator(), false)
                .sorted(
                        Comparator.comparing(Customer::getName)
                                .reversed()
                                .thenComparing(Customer::getId)
                )
                .collect(Collectors.toList());
```

The example uses the `name` property already on the entity. If two entities share the same name, the ID acts as a tie-breaker so the overall order is deterministic. For large datasets, sorting all results on the heap can consume significant memory; use a backend with proper sorting/indexing or pagination with a stable order.

## 4. Key Order Differs from Entity Order

A Map can sort by key, which does not mean entities are sorted by a business property.

For example, a `TreeMap` with string IDs as keys sorts lexicographically by ID:

```java
import java.util.Map;
import java.util.TreeMap;

Map<String, Customer> customers = new TreeMap<>();

customers.put("cus-10", customer10);
customers.put("cus-2", customer2);
```

Lexicographical key order can put `cus-10` before `cus-2`, rather than the numeric order humans expect. If you need sorting by timestamp or priority, use a comparator on the corresponding property.

Do not repurpose IDs as a time sequence unless the ID format has explicitly designed ordering semantics and comparison rules.

## 5. Query Engine and Adapter Can Affect Returned Order

Spring Data KeyValue uses a query engine to evaluate conditions and an adapter to access data. Returned results depend on how the implementation retrieves and iterates over entries.

A property query may iterate over values in a keyspace and add matching entities to a result collection. If the underlying Map does not guarantee order, scan results should not be treated as having a stable order either.

```mermaid
flowchart TD
    A["Repository / KeyValueTemplate"]
    B["QueryEngine"]
    C["KeyValueAdapter"]
    D["Keyspace Map"]
    E["Iteration over entries/values"]
    F["Matching entity set"]
    G["Explicit sort if requested"]

    A --> B --> C --> D --> E --> F --> G
```

Even if the current adapter uses `LinkedHashMap`, business logic should not depend on insertion order when the repository API does not guarantee it. A different adapter or a change in how data is loaded can alter the order.

## 6. Aliasing: Multiple References Pointing to One Object

Java always passes parameters by value; for objects, the value passed is a copy of the reference. Assigning the same reference to another variable or putting the object into multiple collections causes variables to point to the same instance:

```java
Customer original = new Customer("cus-001", "An", "ACTIVE");
Customer alias = original;

System.out.println(original == alias); // true
```

Mutating the object through `alias` is also visible through `original`, because both point to the same instance.

This differs from creating a new object with the same data:

```java
Customer copy = new Customer(
        original.getId(),
        original.getName(),
        original.getStatus()
);

System.out.println(original == copy); // false
```

Two objects can have identical field values without having the same identity. When investigating issues, distinguish value equality from reference identity.

## 7. Shared Mutable Objects Inside Entities

An entity may hold a mutable collection:

```java
import java.util.List;

public class UserProfile {

    private String id;
    private List<String> permissions;

    public UserProfile(String id, List<String> permissions) {
        this.id = id;
        this.permissions = permissions;
    }

    public List<String> getPermissions() {
        return permissions;
    }
}
```

If multiple entities share the same `List`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> sharedPermissions = new ArrayList<>();
sharedPermissions.add("READ");

UserProfile alice =
        new UserProfile("alice", sharedPermissions);

UserProfile bob =
        new UserProfile("bob", sharedPermissions);

sharedPermissions.add("WRITE");
```

Both `alice` and `bob` see `WRITE`. If entities are saved to the Map adapter while their object graphs still share the `List`, mutations can appear when reading back another entity.

To prevent unintended aliasing, create a separate collection per entity or copy at the constructor/accessor boundary.

## 8. Defensive Copy When Accepting Collections

A simple approach is to copy collections when receiving them:

```java
import java.util.ArrayList;
import java.util.List;

public class UserProfile {

    private String id;
    private List<String> permissions;

    public UserProfile(String id, List<String> permissions) {
        this.id = id;
        this.permissions = new ArrayList<>(permissions);
    }

    public List<String> getPermissions() {
        return List.copyOf(permissions);
    }
}
```

The constructor creates its own `List` so external objects no longer hold the same mutable collection. The getter returns an immutable snapshot so callers cannot mutate internal state directly.

`List.copyOf` creates a collection that cannot be modified via the returned reference, but it is a **shallow copy**. If the elements inside are mutable objects, those elements can still be shared. For nested object graphs, you need deep copies or immutable value objects.

Another option is to use immutable collections throughout the entity's lifecycle, updating by creating new instances instead of mutating old collections.

## 9. Defensive Copy on Save and on Read

Even when constructors copy collections, you still need to check the adapter or converter to see whether data is copied during save/find.

A simple test:

```java
Customer customer = new Customer("cus-001", "An", "ACTIVE");

customerRepository.save(customer);

customer.setName("Changed outside");

Customer loaded = customerRepository.findById("cus-001")
        .orElseThrow();

System.out.println(loaded.getName());
```

The outcome depends on how the adapter and conversion handle objects:

- If the adapter keeps the exact same instance directly, mutations after `save` can appear on `find`.
- If the converter builds another representation or copy, mutating the external instance may not affect stored data.
- If `find` returns the same stored instance, mutating the returned object can alter state inside the Map.
- If `find` creates a new object, mutating the returned object may not affect the stored entry.

Do not rely on either behavior unless the adapter's contract guarantees it. Verify via tests on the exact adapter, converter, and version in use.

## 10. Shallow Copy vs. Deep Copy

A shallow copy creates only a new container/outer object while still sharing child objects:

```java
import java.util.ArrayList;
import java.util.List;

List<Address> copied = new ArrayList<>(addresses);
```

If `Address` is mutable, modifying an `Address` in `copied` can be seen in the original collection.

A deep copy creates independent copies for nested mutable objects:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Address> copied = addresses.stream()
        .map(address -> new Address(
                address.getStreet(),
                address.getCity()
        ))
        .collect(Collectors.toCollection(ArrayList::new));
```

This example requires `Address` to have a matching constructor. For complex object graphs, use copy constructors, dedicated factories, or an explicit mapping layer. Avoid casually serializing and deserializing to deep-copy because the cost and semantics can be hard to control.

If all nested value objects are immutable, a shallow copy of the collection is usually sufficient because elements cannot be mutated through references.

## 11. Shared References Across Reads and Writes

| Situation | Risk | Control |
|---|---|---|
| Same entity instance stored in multiple places | Mutating in one place causes changes to show elsewhere | Use immutable entities or copy at boundaries |
| Multiple entities share one `List` | Mutating the collection affects multiple entities | Create separate collections or copy |
| `find` returns the same stored instance | Caller mutation changes data inside the adapter | Return snapshots/copies or forbid mutation |
| Cache holds the same entity as repository | Cache and store mutate together unexpectedly | Cache immutable DTOs or copies |
| Event contains mutable entity | Later listener sees state mutated after publish | Publish immutable snapshots |
| Async task holds entity reference | Task runs late and reads mutated state | Pass IDs or immutable payloads |

Events are an easy case to overlook. If a service publishes an event containing a mutable entity and then keeps mutating the entity before an async listener processes it, the listener can see the newer state rather than a snapshot at publish time.

## 12. Maps and Concurrent Access

`HashMap` and `LinkedHashMap` are not safe for concurrent structural modifications if multiple threads access and modify them without proper synchronization.

`ConcurrentHashMap` supports concurrent access better for individual operations, but does not turn a sequence of multiple operations into a transaction. Its iteration is weakly consistent: iterators may reflect partial concurrent modifications and do not represent an atomic snapshot of the entire Map.

Therefore:

- Do not share a `HashMap` across multiple threads without synchronization.
- Do not treat `ConcurrentHashMap` as a transaction manager.
- Do not assume iteration sees all changes at a single point in time.
- Avoid mutating entities while the query engine is iterating over data.
- Use immutable snapshots or appropriate locks/transactions when consistent reads are required.

If the adapter manages concurrency itself, follow that adapter's contract and implementation. Do not mutate the backing Map while the adapter is active unless the API permits it.

## 13. Diagnosing Unstable Map Ordering

When query results change order, check in sequence:

1. Identify whether the method returns `Iterable`, `List`, or `Page`, and whether the contract specifies sorting.
2. Locate where the code relies on first/last/index of the collection.
3. Identify the actual backing Map implementation if observable from adapter configuration.
4. Compare results after loading the same dataset in different orders.
5. Check whether an explicit sort exists or if you only accidentally observed one iteration order.
6. Check whether the query engine materializes an intermediate collection.
7. Verify whether tests depend on order without declaring a comparator.

Do not simply re-run tests multiple times and conclude ordering is stable. Tests must intentionally vary insertion order or use datasets with different key distributions to uncover hidden assumptions.

## 14. Diagnosing Object Aliasing

When data changes without a corresponding save command, inspect identity and the object graph:

- Compare two references with `==` when determining whether they are the exact same instance.
- Use `System.identityHashCode()` as a supplementary diagnostic signal, without treating it as a unique identifier.
- Mutate the object after `save` and read it back to see whether the adapter/converter keeps the reference or copies it.
- Mutate the object returned from `find` and read it back again.
- Construct two entities with the same input collection and mutate that collection.
- Check whether getters directly return internal mutable collections.
- Check whether events/caches/async tasks retain the original entity or a snapshot.

Example identity logging:

```java
System.out.println(
        "same instance: " + (saved == loaded)
);

System.out.println(
        "saved identity: " + System.identityHashCode(saved)
);

System.out.println(
        "loaded identity: " + System.identityHashCode(loaded)
);
```

Do not log the entire entity if it contains personal data or confidential information. Log only synthetic IDs, types, identity signals, and the details needed for diagnosis.

## 15. Upgrading Code for Deterministic Results

Several changes commonly yield immediate improvements:

1. Never use position in `findAll` results as a business ordering rule.
2. Sort explicitly using a comparator on properties with a stable tie-breaker.
3. Use immutable value objects for nested data where appropriate.
4. Copy collections in constructors and avoid exposing mutable state.
5. Create event snapshots instead of publishing mutable entities.
6. Pass only IDs or small DTOs to async tasks when the full entity is not needed.
7. Verify with tests whether the adapter/converter copies or retains references.
8. Avoid mutating the backing Map while the adapter is running.
9. Use synchronization or a transaction-capable backend when concurrent updates occur.
10. If durable ordering and large queries are required, move to a backend with explicit sorting/indexing semantics.

Example of a stable comparator:

```java
import java.util.Comparator;

Comparator<Customer> byStatusThenId =
        Comparator.comparing(Customer::getStatus)
                .thenComparing(Customer::getId);
```

The comparator must handle nulls according to business rules if properties can be null. When multiple entities share the same status, the ID provides a deterministic secondary ordering.

## 16. Testing Ordering and Aliasing

Tests should not assume return order unless the repository guarantees it. For unordered data, compare result sets rather than positions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

Set<String> actualIds = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .map(Customer::getId)
        .collect(Collectors.toSet());

assertEquals(Set.of("cus-001", "cus-002"), actualIds);
```

If business logic requires order, sort before asserting:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<String> actualIds = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .sorted(Comparator.comparing(Customer::getId))
        .map(Customer::getId)
        .collect(Collectors.toList());

assertEquals(List.of("cus-001", "cus-002"), actualIds);
```

For aliasing, test both directions: mutating the input object after `save` and mutating the object returned after `find`. Verify whether the entity inside the adapter changes along with it; expected behavior should match the contract chosen by the application.

Useful tests:

| Test | What to Verify |
|---|---|
| Insert same dataset in different orders | Logic does not rely on Map iteration order |
| Call `findAll` multiple times | No order assumptions if contract specifies none |
| Sort by property + ID | Results have deterministic order |
| Mutate entity after `save` | Know whether adapter retains the same reference |
| Mutate entity after `find` | Know whether returned object aliases stored value |
| Two entities receive the same input `List` | No accidental sharing of mutable collections |
| Event processed asynchronously | Payload reflects the intended snapshot |
| Concurrent updates from multiple threads | No races from Map structure or mutable entities |

## 17. When Should You Change the Adapter or Backend?

If the application needs any of the following capabilities, the Map adapter may no longer be suitable:

- Persisting and querying result order stably.
- Sorting, range queries, or pagination over large datasets.
- Concurrent updates with transactions or optimistic locking.
- Secondary indexes managed by the backend.
- Data requiring persistence, backup, and recovery.
- Multiple instances needing to share the same state.

A unified repository API does not mean all adapters share the same semantics for ordering, concurrency, durability, or indexing. When upgrading the backend, re-verify these assumptions and run integration tests against the new adapter.

With `MapKeyValueAdapter`, verify the backing Map implementation and conversion path configured in the application. Do not deduce Map type or copy semantics merely from the adapter name; constructors, converters, and versions can affect those details.

If only ordered output is needed, explicit sorting in queries/services may suffice. If efficient indexing and sorting at scale are needed, use a backend with suitable native query/index support rather than keeping all data in a Map.

## 18. Investigation and Upgrade Workflow

1. Document the unstable results and identify the query method producing them.
2. Check whether code uses first/last or collection positions as a business rule.
3. Identify the actual Map implementation and query path.
4. Load the same dataset in multiple orders to reproduce ordering issues.
5. Inspect entity and collection identities before and after save/find.
6. Determine whether the adapter/converter keeps references or creates copies.
7. Add comparators and tie-breakers if business logic requires order.
8. Use immutable objects or defensive copies to prevent unwanted aliasing.
9. Review concurrency and backing Map semantics.
10. Write regression tests for ordering, mutation, and shared references.
11. Evaluate another backend if transactions, sorting, indexes, or durability are needed.
12. Run integration tests against the actual adapter after upgrading.

Changing results due to Map order usually stem from assuming an ordering contract the API does not provide; unintended entity mutations usually involve mutable objects shared across multiple references. Express ordering via explicit comparators, control object graphs with immutability or defensive copies, and verify adapter/converter semantics with tests. That keeps Spring Data KeyValue behavior stable as data, concurrency load, or storage implementations evolve.
