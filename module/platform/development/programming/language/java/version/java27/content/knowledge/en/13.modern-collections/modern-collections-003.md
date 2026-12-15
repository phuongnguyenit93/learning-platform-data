# HashSet, HashMap, and the Impact of equals and hashCode

In Java 27, `HashSet` and `HashMap` remain two cornerstone data structures of the Java Collections Framework when you need **fast lookup by identifying value**: checking whether an element has appeared, deduplicating, finding an object by key, or counting occurrences of each value.

However, these two structures do not rely solely on `equals()` comparisons. They also rely on `hashCode()` to organize and locate data. A class that implements the contract between these two methods incorrectly can cause `HashSet` to contain elements that should have been considered duplicates, or cause `HashMap` to fail to retrieve a value with an equivalent key.

This lesson focuses on the behavior guaranteed by the Java SE 27 API, the difference between `equals` and `hashCode`, how to choose stable keys, and situations to avoid in business code.

## 1. What problems do HashSet and HashMap solve?

### HashSet: a set containing no two equal elements

`HashSet<E>` is an implementation of the `Set<E>` interface. Under the `Set` contract, two elements are considered duplicates if they are equal according to `equals`.

```java
import java.util.HashSet;
import java.util.Set;

Set<String> codes = new HashSet<>();

System.out.println(codes.add("A-001")); // true
System.out.println(codes.add("B-002")); // true
System.out.println(codes.add("A-001")); // false

System.out.println(codes.size());           // 2
System.out.println(codes.contains("A-001")); // true
```

`add` returns `false` when the set already contains an element considered equal to the one being added. That does not mean the exact same **object reference** was encountered; two distinct objects can still be treated as one element in terms of value.

`HashSet` is implemented on top of an internal `HashMap`. Therefore, both are subject to hashing rules and key stability.

### HashMap: mapping from keys to values

`HashMap<K,V>` stores **key–value** pairs. Each key appears as at most one mapping in the map, whereas values may repeat across keys:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();

stock.put("A-001", 12);
stock.put("B-002", 8);
stock.put("A-001", 15); // Updates the value of the existing key

System.out.println(stock.size());           // 2
System.out.println(stock.get("A-001"));     // 15
System.out.println(stock.containsKey("C-003")); // false
```

`put` uses a new key to create a mapping, or if an equivalent key already exists, it replaces the **value** associated with that key. Do not assume that calling `put` necessarily replaces the key object stored inside the map as well.

| Question | `HashSet<E>` | `HashMap<K,V>` |
|---|---|---|
| What does it store? | Unique elements | One value per key |
| Core operations | `add`, `contains`, `remove` | `put`, `get`, `containsKey`, `remove` |
| Duplicate definition | Equal elements | Equal keys |
| `equals`/`hashCode` applies directly to | Element | Key |
| Guarantees iteration order? | No | No |
| Accepts `null`? | Yes, at most one `null` element | Yes, one `null` key and multiple `null` values |

Both provide near-`O(1)` average/expected time for basic lookup or update operations **if hash codes are well-distributed**. This is not a constant-time guarantee for every input or all collision scenarios.

## 2. equals and hashCode: two distinct roles

Every Java object inherits `equals(Object)` and `hashCode()` from `java.lang.Object`, unless the class overrides them according to language rules.

- `equals(other)` answers: **Are two objects considered the same value according to the type's rules?**
- `hashCode()` returns an integer `int` used for organizing objects inside hashing structures.

If not overridden, `Object.equals` performs reference comparison. When you create two distinct objects with the same business content, they are not automatically equal.

```java
class Customer {
    private final String id;

    Customer(String id) {
        this.id = id;
    }
}

var left = new Customer("C-100");
var right = new Customer("C-100");

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // false: defaults to reference comparison
```

Therefore, before using an object as a `HashSet` element or `HashMap` key, clearly decide what the type's **identity/business equality** is.

### The equals() contract

When overriding `equals`, the general rules include:

1. **Reflexive:** `x.equals(x)` is `true` for non-null `x`.
2. **Symmetric:** `x.equals(y)` and `y.equals(x)` produce the same result.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
4. **Consistent:** repeated comparisons return consistent results as long as the information used in `equals` does not change.
5. **Non-null:** `x.equals(null)` is always `false` for non-null `x`.

Do not use the `==` operator in place of `equals` when the goal is comparing object values such as `String`.

### The hashCode() contract

The most critical rule for hash collections is:

> If `a.equals(b)` returns `true`, then `a.hashCode() == b.hashCode()` **must** hold.

The converse is **not true**: two objects with the same hash code may still not be equal.

| Relationship | Conclusion |
|---|---|
| `a.equals(b) == true` | Hash codes of `a` and `b` must be equal |
| `a.hashCode() == b.hashCode()` | Not sufficient to conclude the two objects are equal |
| `a.hashCode() != b.hashCode()` | The two objects must not be equal if the contract is properly implemented |
| Data participating in `equals` is unchanged | `hashCode` must remain consistent within the same Java execution per the contract |

Hash values are not required to remain identical across separate application runs. Nor is `hashCode` a unique identifier, secure checksum, or cryptographic hash; do not use it as a durable database key or security signature.

## 3. How do HashSet and HashMap use these two methods?

You can visualize the lookup process in steps:

```mermaid
flowchart TD
    A["Receive key / element"] --> B["Compute hashCode"]
    B --> C["Determine matching storage region"]
    C --> D{"Any candidates with same hash value?"}
    D -- "No" --> E["Not found"]
    D -- "Yes" --> F["Check with equals"]
    F --> G{"Equal?"}
    G -- "Yes" --> H["Found element / mapping"]
    G -- "No" --> I["Continue checking candidates"]
```

This is a **conceptual model**, not an exact specification of bucket layouts, bit-mixing, or internal algorithms across all JDK versions. Implementations may change for performance optimization. What matters is that hashing relies on compatibility between the hash code and equality comparison.

### Hash collisions are normal

Two objects can have the same `hashCode` yet differ under `equals`. A valid hash structure must handle that case.

```java
record PoorHash(String code) {
    @Override
    public int hashCode() {
        return 1; // Contract-compliant but distributes extremely poorly
    }
}

var a = new PoorHash("A");
var b = new PoorHash("B");

System.out.println(a.hashCode() == b.hashCode()); // true
System.out.println(a.equals(b));                  // false

var values = new java.util.HashSet<PoorHash>();
values.add(a);
values.add(b);
System.out.println(values.size());                // 2
```

Note: `PoorHash` here only illustrates collisions; it is **not** a recommended design. Every element hashes to 1, so a large set distributes data very poorly and can slow down lookups. Never use a constant `hashCode` for key types in real applications.

## 4. Critical bug: overriding equals without consistent hashCode

Suppose two keys with the same product code must be considered equal. If `equals` compares only the code while `hashCode` uses other data, the contract is broken.

```java
final class BrokenKey {
    private final String code;
    private final int salt;

    BrokenKey(String code, int salt) {
        this.code = code;
        this.salt = salt;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BrokenKey key
                && code.equals(key.code);
    }

    @Override
    public int hashCode() {
        return salt; // WRONG: two equal keys can return different hashes
    }
}

var first = new BrokenKey("SKU-1", 1);
var second = new BrokenKey("SKU-1", 2);

System.out.println(first.equals(second));             // true
System.out.println(first.hashCode() == second.hashCode()); // false
```

`first` and `second` are considered equal yet have two different hash codes. When placed in a `HashSet` or `HashMap`, you **cannot rely on lookup or deduplication results** as you would with a properly implemented key. Depending on state and bucket layout, the collection might store both or fail to find an equivalent key.

You do not need to exploit this broken behavior to test a program: just those two lines showing `equals == true` while `hashCode` differs are enough to prove a contract violation.

### The right way with a regular class

```java
import java.util.Objects;

final class ProductKey {
    private final String code;

    ProductKey(String code) {
        this.code = Objects.requireNonNull(code, "code").strip();
        if (this.code.isEmpty()) {
            throw new IllegalArgumentException("Product code must not be empty");
        }
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ProductKey that
                && code.equals(that.code);
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}
```

Both methods rely on the `code` field. Making the field `final` and using immutable `String` keeps the key stable after initialization. `ProductKey` is `final` to avoid symmetry or transitivity pitfalls if a subclass redefines equality rules.

With multiple fields, `Objects.equals(a, b)` handles null-safe comparison; `Objects.hash(field1, field2)` provides a convenient way to combine hash codes. Base the hash calculation on immutable fields participating in equality. The contract does not strictly require `hashCode` to use every field in `equals`, but it **must never** assign different hashes to two equal objects; omitting many fields can also increase collisions and hurt performance.

## 5. Using record for consistent equals/hashCode

For **value objects** with a clear set of components, `record` is the modern, concise choice in Java 27:

```java
import java.util.Objects;

record ProductId(String code) {
    ProductId {
        code = Objects.requireNonNull(code, "code").strip();
        if (code.isEmpty()) {
            throw new IllegalArgumentException("Product code must not be empty");
        }
    }
}

var left = new ProductId(" SKU-01 ");
var right = new ProductId("SKU-01");

System.out.println(left.equals(right));                  // true
System.out.println(left.hashCode() == right.hashCode());  // true
```

The compiler automatically provides `equals`, `hashCode`, and `toString` based on the record components. The compact constructor normalizes the product code before writing it to the component, so two inputs differing only in leading/trailing whitespace become the exact same value.

`record` does not infer "business identity" from field names. For example:

```java
record CustomerSnapshot(String customerId, String displayName) {}

var a = new CustomerSnapshot("C-1", "Lan");
var b = new CustomerSnapshot("C-1", "Lan Nguyen");

System.out.println(a.equals(b)); // false
```

These two records share the same `customerId` but differ in `displayName`, so they are not equal. If business logic requires lookup **by ID only**, use a dedicated key type:

```java
record CustomerId(String value) {}
```

Then `Map<CustomerId, CustomerSnapshot>` distinguishes keys by `CustomerId`, and changes to `displayName` do not affect lookup.

### A record can still contain mutable components

A `record` is only **shallowly** immutable. For an array component, default `equals` uses array equality—which compares references rather than contents:

```java
record BinaryKey(byte[] bytes) {}

var first = new BinaryKey(new byte[] {1, 2});
var second = new BinaryKey(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
```

Arrays can also be mutated after the record is created. Therefore, avoid defaulting to a `record` with array or mutable collection components as a hash key. If content-based array equality is required, implement defensive copying along with appropriate `equals`/`hashCode`, or switch to an immutable value object with value-based equality.

`List.copyOf` can snapshot a list, yet it still guarantees only shallow immutability if the elements inside are mutable objects.

## 6. Do not mutate data participating in equality/hash while it is a key

This is one of the hardest bugs to track down when using `HashMap` and `HashSet`: mutating an object after inserting it when the mutated fields affect `hashCode` or `equals`.

```java
final class MutableKey {
    private String code;

    MutableKey(String code) {
        this.code = code;
    }

    void rename(String newCode) {
        code = newCode;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey key
                && code.equals(key.code);
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}

var key = new MutableKey("A-01");
var cache = new java.util.HashMap<MutableKey, String>();

cache.put(key, "Saved");
key.rename("B-02"); // Very dangerous while key is inside the map

// Lookups after mutating the key cannot be trusted:
System.out.println(cache.get(key));
```

Upon insertion, the map placed the key based on its hash value at that time. After `code` changes, the hash code or equality relationship may change. The map does not automatically reorganize its internal structure when a key object is mutated; lookup results are no longer reliable.

**Recommended approach:** use a `record` or immutable class as the key. If an identifier genuinely needs to change, **remove the old mapping using the still-valid key before changing it**, then insert a new mapping with a new key object. In a simple example:

```java
record Id(String code) {}

var data = new java.util.HashMap<Id, String>();
var oldId = new Id("A-01");
data.put(oldId, "Saved");

var storedValue = data.remove(oldId);
data.put(new Id("B-02"), storedValue);
```

Do not expect `final` on a reference to a mutable field to suffice: it does not prevent modifying the internal state of the referenced object.

## 7. HashMap: modern update operations

`Map` APIs reduce boilerplate for checking keys before manually updating. They still rely on the key's `equals`/`hashCode`.

### get, containsKey, and null values

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> ages = new HashMap<>();
ages.put("Lan", 24);
ages.put("An", null);

System.out.println(ages.get("Lan"));          // 24
System.out.println(ages.get("An"));           // null
System.out.println(ages.get("Unknown"));      // null
System.out.println(ages.containsKey("An"));   // true
System.out.println(ages.containsKey("Unknown")); // false
```

`get(key) == null` **does not** prove the key is absent from `HashMap`: it might exist and be mapped to `null`. Use `containsKey` if you need to distinguish those two states.

### merge: accumulating counts by key

```java
var counts = new HashMap<String, Integer>();

counts.merge("java", 1, Integer::sum);
counts.merge("java", 1, Integer::sum);
counts.merge("kotlin", 1, Integer::sum);

System.out.println(counts.get("java")); // 2
```

`merge(key, value, remappingFunction)` associates `value` if the key does not already have a non-null value; otherwise, `remappingFunction` combines the old value with the new value. The `value` parameter must not be null. If the remapping function returns `null`, the mapping is removed per the API contract.

### computeIfAbsent: grouping data into a set

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

Map<String, Set<String>> usersByTeam = new HashMap<>();

usersByTeam.computeIfAbsent("backend", key -> new HashSet<>())
           .add("Lan");
usersByTeam.computeIfAbsent("backend", key -> new HashSet<>())
           .add("An");
usersByTeam.computeIfAbsent("frontend", key -> new HashSet<>())
           .add("Binh");

System.out.println(usersByTeam.get("backend").size()); // 2
```

`computeIfAbsent` invokes the mapping function only when the key has no mapping or is mapped to `null`. If the function returns `null`, no new mapping is added. Avoid modifying the same map from inside the mapping function, as the API contract imposes restrictions and modification-check behavior depends on the implementation.

When a read-only mapping is needed, you can use `Map.copyOf(map)` or `Map.of(...)` if the input qualifies. They create maps that cannot be modified via the API and **reject `null` keys or values**; these are not deep copies if values are mutable objects.

### putIfAbsent, replace, and getOrDefault

```java
var config = new HashMap<String, String>();
config.putIfAbsent("mode", "safe");
config.putIfAbsent("mode", "fast"); // "safe" is retained
config.replace("mode", "strict");   // updates if key is present
System.out.println(config.getOrDefault("missing", "default")); // default
```

`getOrDefault` still returns `null` when the key exists and is mapped to `null`; it does not treat every null value as a "missing key". In `HashMap`, `putIfAbsent` treats an existing mapping to `null` as eligible to be overwritten with the new value.

## 8. Complete example: deduplicating and aggregating inventory

The following example illustrates using a normalized immutable record as a key; the same key may appear multiple times in the input data, yet `HashSet` keeps one equivalent element while `HashMap` accumulates quantities.

Save the whole file as `HashCollectionsDemo.java`:

```java
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public class HashCollectionsDemo {

    record ProductId(String code) {
        ProductId {
            code = Objects.requireNonNull(code, "code").strip();
            if (code.isEmpty()) {
                throw new IllegalArgumentException("Product code must not be empty");
            }
        }
    }

    record StockEvent(String productCode, int quantity) {
        StockEvent {
            Objects.requireNonNull(productCode, "productCode");
            if (productCode.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid stock intake line");
            }
        }
    }

    public static void main(String[] args) {
        var events = List.of(
            new StockEvent("A-01", 2),
            new StockEvent("B-02", 4),
            new StockEvent(" A-01 ", 3)
        );

        var distinctProducts = new HashSet<ProductId>();
        var quantities = new HashMap<ProductId, Integer>();

        for (var event : events) {
            var id = new ProductId(event.productCode());

            distinctProducts.add(id);
            quantities.merge(id, event.quantity(), Integer::sum);
        }

        var queriedId = new ProductId("A-01");
        System.out.println(distinctProducts.size());        // 2
        System.out.println(distinctProducts.contains(queriedId)); // true
        System.out.println(quantities.get(queriedId));      // 5
        System.out.println(quantities.get(new ProductId("B-02"))); // 4

        var orderedIds = distinctProducts.stream()
            .map(ProductId::code)
            .sorted()
            .toList();

        System.out.println(orderedIds); // [A-01, B-02]
    }
}
```

Compile and run with JDK 27:

```shell
javac HashCollectionsDemo.java
java HashCollectionsDemo
```

Expected output:

```text
2
true
5
4
[A-01, B-02]
```

Notice: we **explicitly call `sorted()`** before displaying the list of codes. When iterating directly over `HashSet` or `HashMap`, Java makes no promise about display order. Source code should never assume the order observed on a specific JDK version is a long-term contract.

`ProductId` only trims leading/trailing whitespace; it does **not** automatically treat `a-01` and `A-01` as equal. If the system requires case-insensitive codes, define and enforce a normalization policy in the constructor (such as `toUpperCase(Locale.ROOT)` when appropriate for the domain), rather than tweaking `equals` ad hoc.

## 9. HashMap and HashSet do not guarantee order

There is no contract guaranteeing the iteration order of `HashSet` and `HashMap`. Even on the same dataset, iteration order is not guaranteed to follow insertion order, sorted order, or hash code order. Do not use `HashSet` as an ordered presentation list if ordering is part of the business requirement.

If insertion order is needed, use `LinkedHashSet` or `LinkedHashMap`:

```java
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;

var set = new LinkedHashSet<String>();
set.add("B");
set.add("A");
set.add("B");
System.out.println(set); // [B, A]

var map = new LinkedHashMap<String, Integer>();
map.put("second", 2);
map.put("first", 1);
System.out.println(map.keySet()); // [second, first]
```

By default, `LinkedHashMap` maintains insertion order, though it also supports an *access-order* mode if configured accordingly. In Java 27, `LinkedHashMap` implements `SequencedMap` and `LinkedHashSet` implements `SequencedSet`, fitting APIs that need encounter-order operations.

If you want sorting by a comparator or the key's natural order, consider `TreeSet`/`TreeMap`. Note that sorted structures rely on order comparison (`compareTo` or `Comparator`) to distinguish elements, so a comparator inconsistent with `equals` can behave differently from hash collections.

## 10. Performance: collisions, capacity, and load factor

`HashMap` and `HashSet` provide expected near-constant lookup performance when `hashCode` distributes reasonably well.

- **Collision:** two distinct keys sharing the same hash; this is valid, though excessive collisions can slow operations down.
- **Capacity:** the number of buckets available to the hash structure.
- **Load factor:** the load ratio threshold influencing when the structure increases capacity.
- **Resize/rehash:** when the threshold is exceeded, the hash table may redistribute entries, incurring a cost.

`HashMap` uses a default load factor of `0.75`; the default configuration is usually a good choice. Avoid setting an excessively large capacity for a small collection because iterating over `HashMap` or `HashSet` can depend on **capacity plus size**.

If the expected element count is known upfront, Java 27 offers factory methods more convenient than manually calculating capacity:

```java
var map = java.util.HashMap.<String, Integer>newHashMap(1_000);
var set = java.util.HashSet.<String>newHashSet(1_000);
```

`newHashMap(numMappings)` and `newHashSet(numElements)` take the **expected number of mappings/elements**, not the raw bucket count. Both have been available since Java 19 and remain supported in Java 27. Use this optimization only when data volume justifies it; manual sizing is unnecessary for typical small collections.

`hashCode` is designed for hash tables, not for secure data hashing. With untrusted input or very large element counts, collision risk and resource limits still need consideration.

## 11. Null, factory methods, and unmodifiable collections

`HashSet` accepts one `null` element. `HashMap` allows one `null` key and multiple mappings with `null` values.

```java
var set = new java.util.HashSet<String>();
set.add(null);
set.add(null);
System.out.println(set.size()); // 1

var map = new java.util.HashMap<String, String>();
map.put(null, "default");
map.put("A", null);
System.out.println(map.containsKey(null)); // true
```

However, factory methods for unmodifiable collections have a different contract:

```java
var permissions = java.util.Set.of("READ", "WRITE");
var limits = java.util.Map.of("READ", 10, "WRITE", 5);

// Set.of(null)                 -> NullPointerException
// Set.of("READ", "READ")      -> IllegalArgumentException
// Map.of("READ", null)        -> NullPointerException
// Map.of("READ", 1, "READ", 2) -> IllegalArgumentException
```

`Set.of` does not silently deduplicate equal arguments; it rejects duplicates when creating the set. That differs from adding sequentially to a `HashSet`, where adding a duplicate returns `false`.

Do not confuse an **unmodifiable collection** with a **deep immutable object graph**. `Map.copyOf` or `Set.copyOf` does not turn contained objects into deeply immutable ones.

## 12. Iterating and modifying collections during iteration

`HashMap` provides views:

- `keySet()`: set of keys.
- `values()`: collection of values.
- `entrySet()`: set of key–value pairs, convenient when both are needed.

```java
var prices = new java.util.HashMap<String, Integer>();
prices.put("A", 10);
prices.put("B", 20);

for (var entry : prices.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

These views are normally **backed** by the underlying map: changes to the map affect the views, and supported removals on the views affect the map. For example, `prices.keySet().remove("A")` removes the corresponding mapping from the map.

Do not arbitrarily mutate a collection's structure while using an iterator or enhanced `for` loop on that same collection:

```java
var codes = new java.util.HashSet<String>();
codes.add("A");
codes.add("B");

for (var iterator = codes.iterator(); iterator.hasNext();) {
    if (iterator.next().equals("A")) {
        iterator.remove(); // Valid: removing via the iterator itself
    }
}
```

Iterators of `HashSet` and `HashMap` views implement a **best-effort** *fail-fast* mechanism to detect improper structural modification. Never rely on `ConcurrentModificationException` for synchronization guarantees, correctness checks, or state recovery. To remove elements conditionally, you can also use `removeIf` on collections that support it.

## 13. Multithreading: HashMap/HashSet are not self-synchronizing

`HashMap` and `HashSet` are not designed as thread-safe collections for unsynchronized concurrent updates. When multiple threads can read and write or concurrently modify a collection, design explicit synchronization or use an appropriate concurrent structure.

For example, `ConcurrentHashMap<K,V>` is designed for concurrent lookups and updates, and `ConcurrentHashMap.newKeySet()` creates a set backed by a concurrent hash map:

```java
import java.util.concurrent.ConcurrentHashMap;

var visits = new ConcurrentHashMap<String, Integer>();

visits.merge("home", 1, Integer::sum);
visits.merge("home", 1, Integer::sum);

var activeIds = ConcurrentHashMap.<String>newKeySet();
activeIds.add("U-001");
```

`ConcurrentHashMap` does not accept `null` keys or values. Methods like `merge` and `compute` carry specific concurrency guarantees documented in the API; do not extrapolate those guarantees to `HashMap`.

If you only need a fixed dataset for multiple threads to read concurrently, consider creating an unmodifiable snapshot with immutable keys/values. This is often easier to reason about than sharing a mutable map across threads.

## 14. Checklist for designing reliable keys

Before putting a custom type into a `HashSet` or using it as a key in a `HashMap`, check:

1. **Clear equality definition:** same ID, same domain code, or all attributes?
2. **Contract-compliant `equals`:** reflexive, symmetric, transitive, consistent, non-null.
3. **Consistent `hashCode`:** any equal pair must have equal hash codes.
4. **Never mutate data affecting equality/hash while the object is a key.**
5. **Consider a `record` or `final` immutable class** for value keys.
6. **Define input normalization clearly:** whitespace, case sensitivity, Unicode, domain rules.
7. **Avoid mutable elements or arrays** in keys unless explicit equality/copy policies exist.
8. **Never depend on iteration order** of hash collections.
9. **Control `null` per the API contract**, especially when converting between `HashMap` and `Map.of`.
10. **Evaluate concurrency** if the collection can be modified by multiple threads.

Common mistakes: overriding only `equals`; computing `hashCode` from fields not used in `equals`; putting mutable entities in `HashSet`; assuming equal hashes mean equal objects; or using `HashMap` as an ordered display source.

## 15. Practice exercises

**Exercise 1 — Customer code filter.** Input contains codes `" C-01 "`, `"C-02"`, `"C-01"`. Write a `CustomerId` record that trims leading/trailing whitespace; use `HashSet<CustomerId>` to count unique customers.

**Exercise 2 — Status frequency.** From the list `["NEW", "PAID", "NEW", "FAILED", "PAID", "NEW"]`, use `HashMap<String,Integer>` and `merge` to count elements per status. Do not rely on order when iterating the map.

**Exercise 3 — Mutable key.** Create a `SessionKey` class with a `String token` field having a setter and `equals`/`hashCode` based on `token`. Put the object into a `HashMap`, change `token`, and try looking it up. Explain why the result is unreliable and replace it with an immutable record.

**Exercise 4 — Collision.** Create two distinct objects with the same hash code but `equals == false`. Verify why a valid `HashSet` can still hold both.

### Reference solution for exercises 1 and 2

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;

record CustomerId(String value) {
    CustomerId {
        value = Objects.requireNonNull(value).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Empty ID");
        }
    }
}

var customerIds = List.of(" C-01 ", "C-02", "C-01");
var unique = new HashSet<CustomerId>();

for (var raw : customerIds) {
    unique.add(new CustomerId(raw));
}
System.out.println(unique.size()); // 2

var statuses = List.of(
    "NEW", "PAID", "NEW", "FAILED", "PAID", "NEW"
);
var counts = new HashMap<String, Integer>();

for (var status : statuses) {
    counts.merge(status, 1, Integer::sum);
}

System.out.println(counts.get("NEW"));    // 3
System.out.println(counts.get("PAID"));   // 2
System.out.println(counts.get("FAILED")); // 1
```

### Self-check questions

**1.** If `a.equals(b)` is `true`, is `a.hashCode() == b.hashCode()` mandatory?

**2.** If two objects have the same hash, must they be equal?

**3.** Does `map.get(key) == null` prove that the key does not exist in `HashMap`?

**4.** What bug can occur when overriding `equals` on a class while leaving `Object.hashCode` unchanged?

**5.** Should `record Customer(String id, String displayName)` be used as a key if business logic only wants to compare `id`?

**6.** How do you iterate a `HashSet` in insertion order in a system that requires preserving order?

**7.** Does `HashMap.newHashMap(1000)` use `1000` as the exact bucket capacity or the expected number of mappings?

**8.** When should you use `ConcurrentHashMap` instead of `HashMap`?

**Suggested answers:**

1. Yes, this is a mandatory requirement of the `hashCode` contract.
2. No. Hash collisions are valid; `equals` determines value equality.
3. No. The key may exist with a `null` value; use `containsKey`.
4. Two objects with `equals == true` may have different hash codes, causing sets/maps to behave unexpectedly.
5. Not ideal: that record compares both `id` and `displayName` by default. Use a separate `CustomerId` key.
6. Choose `LinkedHashSet` if you want to store and iterate in insertion order; `HashSet` guarantees no order.
7. It is the **expected** number of mappings; the factory computes an appropriate capacity according to implementation rules.
8. When there are concurrent read/update operations requiring corresponding concurrency guarantees, after evaluating its `null` and atomic-update contracts.

## 16. Summary

`HashSet` deduplicates elements, while `HashMap` associates a value with each key. Both rely on `hashCode` to organize data and `equals` to determine equivalence; thus the quality of the **key type** matters just as much as choosing the collection.

The most important rule is: **equal objects must have equal hash codes, and properties used to compare keys must stay stable while the key resides in the hash collection**. Use records or final immutable value objects where appropriate; prefer modern update APIs such as `merge` and `computeIfAbsent`, and never depend on iteration order or thread-safety guarantees that `HashSet`/`HashMap` do not provide.

## References

- [Java SE 27 API — HashSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashSet.html): set contract, hash table, performance, ordering, and `newHashSet`.
- [Java SE 27 API — HashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashMap.html): hashing, collisions, capacity, null, `newHashMap`, `computeIfAbsent`, `merge`.
- [Java SE 27 API — Object](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): Java object `equals` and `hashCode` contracts.
- [Java SE 27 API — Record](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): equality and hashing methods provided for records.
- [Java SE 27 API — Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): uniqueness, `Set.of`, `Set.copyOf`, and `equals` semantics.
- [Java SE 27 API — Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): key contracts, `containsKey`, `getOrDefault`, `merge`, `Map.of`, and `Map.copyOf`.
- [Java SE 27 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashMap.html): encounter order and `SequencedMap`.
- [Java SE 27 API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent access, update operations, and null restrictions.
