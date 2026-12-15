# Conditions for Using a Record as a `Map` Key or `Set` Element

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records are often a suitable choice for `Map` keys or `Set` elements because the compiler automatically generates `equals(Object)` and `hashCode()` from the components. Two record instances of the same class with equal components are treated as the same value in collections that use standard equality.

However, merely declaring a `record` does not guarantee safe use as a key. The critical conditions are that **equality semantics must match business logic and data participating in `equals`/`hashCode` must remain stable for as long as the record resides in the collection**. Mutable components, arrays, numeric types with special equality rules, or inconsistent comparators can all produce unexpected results.

## 1. Why Are Records Well Suited as Keys or Set Elements?

Standard collections rely on equality:

- `HashMap` uses `hashCode()` to locate candidate key buckets, then uses `equals()` to determine whether keys match.
- `HashSet` uses the same mechanism to avoid adding an element equal to an existing one.
- Ordered collections such as `TreeMap` and `TreeSet` determine equivalent keys/elements from the result of `Comparator` or `compareTo`.

Records provide default value equality out of the box from their components. Example:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record UserKey(String tenantId, String username) {}

UserKey first = new UserKey("acme", "linh");
UserKey second = new UserKey("acme", "linh");

System.out.println(first == second);      // false: two instances
System.out.println(first.equals(second)); // true: same value

Map<UserKey, String> users = new HashMap<>();
users.put(first, "Linh");
users.put(second, "Linh Nguyen");

System.out.println(users.size()); // 1
System.out.println(users.get(first)); // Linh Nguyen

Set<UserKey> uniqueUsers = new HashSet<>();
uniqueUsers.add(first);
uniqueUsers.add(second);
System.out.println(uniqueUsers.size()); // 1
```

The two `UserKey` objects are distinct instances yet value-equal. Hence `HashMap` treats them as the same key; the second `put` updates the mapped value. `HashSet` retains only one equivalent element.

## 2. First Condition: Equality Must Match Business Meaning

Before using a record as a key or element, determine precisely when two values should be considered the same key.

By default, a record compares:

1. Whether the right-hand object belongs to the same runtime record class.
2. Whether corresponding components are equal under each component type's semantics.

For example, a customer ID and an order ID might both be represented as `String` yet should not be merged into one key type:

```java
record CustomerId(String value) {}
record OrderId(String value) {}

CustomerId customerId = new CustomerId("42");
OrderId orderId = new OrderId("42");

System.out.println(customerId.value().equals(orderId.value())); // true
System.out.println(customerId.equals(orderId));                 // false
```

This is an advantage of dedicated record types: identical raw data does not imply identical business meaning. Choose component names and types that reflect the exact factors forming the key's identity.

If usernames are case-insensitive, decide on a normalization policy before constructing keys. You can normalize in the compact constructor, provided that is genuinely the system rule:

```java
import java.util.Locale;
import java.util.Objects;

record UsernameKey(String tenant, String username) {
    UsernameKey {
        tenant = Objects.requireNonNull(tenant, "tenant");
        username = Objects.requireNonNull(username, "username")
            .strip()
            .toLowerCase(Locale.ROOT);
    }
}

System.out.println(
    new UsernameKey("acme", "Linh")
        .equals(new UsernameKey("acme", " linh "))
); // true
```

Normalization ensures business-equivalent representations produce the same key value. Do not arbitrarily lowercase or trim whitespace if the source system treats those characters as distinct.

## 3. Second Condition: `equals` and `hashCode` Must Be Consistent

Every key used in `HashMap` or element used in `HashSet` must obey the general contract:

- If `a.equals(b)` is `true`, then `a.hashCode()` and `b.hashCode()` must be equal.
- If two hash codes are equal, the two objects do not have to be equal. Hash collisions are valid.
- If information participating in `equals` does not change, the object's `hashCode` must remain consistent within the same execution.

For a default record, the compiler generates `equals` and `hashCode` as a consistent pair from its components. If a component is a custom class, that class must obey the corresponding contract as well.

Example of a custom component breaking the contract:

```java
final class BrokenCode {
    private final String value;

    BrokenCode(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BrokenCode that
            && value.equals(that.value);
    }

    // Bug: inherits Object.hashCode(), not based on value.
}

record BrokenKey(BrokenCode code) {}
```

Two `BrokenCode` instances with the same `value` can be equal under `equals` while having different identity hash codes. A record holding them can likewise be equal yet have different hashes, making hash collection lookups unreliable. When writing a custom class with value equality, implement both `equals` and `hashCode`.

## 4. Third Condition: State Participating in Equality Must Be Stable

A record's component fields are `final`, yet the object referenced by a component may be mutable. If a component is a `List`, `Set`, or a class whose `equals`/`hashCode` depends on mutable state, mutating that state can alter the record's equality result and hash code.

Example of a key with a mutable list:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record SearchKey(List<String> filters) {}

List<String> filters = new ArrayList<>(List.of("active"));
SearchKey key = new SearchKey(filters);

Map<SearchKey, String> cache = new HashMap<>();
cache.put(key, "result");

filters.add("premium");

System.out.println(cache.get(key)); // May fail to find the entry
```

Upon insertion, `HashMap` placed the key according to its hash code when the list only contained `"active"`. Later `List.hashCode` changed with the new contents. On lookup, `HashMap` uses the current hash, which may point to a different bucket from where the entry was stored. The entry might still appear when iterating over the map, yet lookup or removal can fail.

Therefore, never mutate information participating in `equals`/`hashCode` of a key while that key is stored in a `HashMap` or `HashSet`.

## 5. Fourth Condition: Protect Collection Components with a Snapshot

For a list containing immutable elements such as `String`, create a snapshot in the compact constructor:

```java
import java.util.List;
import java.util.Objects;

record SearchKey(List<String> filters) {
    SearchKey {
        filters = List.copyOf(
            Objects.requireNonNull(filters, "filters")
        );
    }
}
```

`List.copyOf` returns a list unmodifiable via the `List` API that does not reflect subsequent structural modifications on the source list. Because `String` is immutable, this snapshot is content-stable:

```java
List<String> source = new java.util.ArrayList<>(List.of("active"));
SearchKey key = new SearchKey(source);

source.add("premium");
System.out.println(key.filters()); // [active]
```

A few points to remember:

- `List.copyOf` does not accept `null` elements.
- It is a shallow snapshot: the list itself is protected, yet inner objects are not automatically deep-copied.
- `Set.copyOf` and `Map.copyOf` also create unmodifiable collections, but do not make mutable elements or keys/values immutable.
- `Collections.unmodifiableList(source)` is only a view unmodifiable via the wrapper; if elsewhere code mutates `source`, the view reflects the changes. It is not an independent snapshot.

If list elements are mutable classes and `equals`/`hashCode` depends on mutable fields, `List.copyOf` is not enough. Convert them to immutable types or deep-copy according to the data model.

## 6. Fifth Condition: Understand Array Components

Java arrays do not override `Object.equals` and `Object.hashCode`. Therefore, a default record holding an array compares the component by array identity:

```java
record ByteKey(byte[] bytes) {}

ByteKey first = new ByteKey(new byte[] {1, 2, 3});
ByteKey second = new ByteKey(new byte[] {1, 2, 3});

System.out.println(first.equals(second)); // false
```

The two arrays have different references, so two default records are unequal despite matching contents. If the array represents a specific buffer, identity may fit the requirement. If the array represents a value such as a byte sequence, content is usually the desired criterion.

When content-based equality is needed, override **both** `equals` and `hashCode` using the matching API pair (`Arrays.equals`/`Arrays.hashCode` or `Arrays.deepEquals`/`Arrays.deepHashCode` for nested structures). Also defensively copy in the constructor and accessor; otherwise array contents can mutate after becoming a key.

## 7. Types Whose Equality Requires Special Attention

Not every component type compares the way readers commonly expect:

| Component type | Semantics to note | Question before using as a key |
| --- | --- | --- |
| `String` | Content comparison, immutable | Does case or whitespace need normalization? |
| `List` | Ordered element comparison | Is order part of the key? |
| `Set` | Membership comparison, independent of iteration order | Do elements have stable equality/hash? |
| `Map` | Key/value mapping comparison | Are both inner keys and values stable? |
| `BigDecimal` | `equals` considers both value and scale | Should `1.0` and `1.00` be the same key by business rules? |
| Array | Identity comparison by default | Is identity or content-based equality needed? |
| Custom mutable class | Depends on class's `equals`/`hashCode` implementation | Can any field participating in equality change? |
| Nested record | Depends on record class and inner components | Are inner components truly stable? |

Example with `BigDecimal`:

```java
import java.math.BigDecimal;

record AmountKey(BigDecimal amount) {}

System.out.println(
    new AmountKey(new BigDecimal("1.0"))
        .equals(new AmountKey(new BigDecimal("1.00")))
); // false
```

If business logic treats two monetary amounts with the same numeric value as one key, normalize scale per currency rules before storing in the record. Do not assume `BigDecimal.equals` behaves like `compareTo`.

## 8. Exceptions: Collections Using a Comparator or Identity

Not every `Map`/`Set` uses the record's `equals` to determine duplicate elements:

| Collection | Criterion for equivalent keys/elements |
| --- | --- |
| `HashMap`, `HashSet` | `hashCode` combined with `equals` |
| `LinkedHashMap`, `LinkedHashSet` | Same equality semantics as corresponding hash collections |
| `TreeMap`, `TreeSet` | Comparator or `compareTo` returns `0` |
| `IdentityHashMap` | Same reference under `==` |

With `TreeMap`/`TreeSet`, if the comparator treats two records as equivalent (returning `0`), the collection considers them the same key/element, even if `equals` returns `false`. Design the comparator to be consistent with `equals` when full adherence to the standard `Set`/`Map` contract is required.

`IdentityHashMap` is a specialized collection: two distinct record instances are kept as two separate keys even when `equals` returns `true`. Use it only when an algorithm genuinely needs to track individual object identity, such as object-graph processing or per-instance metadata.

## 9. A Map Cannot Make Mutable Components Immutable

Even when using an unmodifiable map, the record keys inside must still have stable equality/hash. Likewise, a map wrapped by `Collections.unmodifiableMap` only blocks mutations through the wrapper; it does not freeze key objects.

Distinguish two levels:

- **Structurally unmodifiable collection:** cannot add/remove/replace entries via the collection API.
- **Equality-immutable key:** data used by `equals`/`hashCode` does not change while stored as a key.

An unmodifiable `Map` can hold mutable keys; a record with `final` fields can hold a mutable `List`. Neither automatically guarantees safe keys.

## 10. Checklist Before Using a Record as a Key or Set Element

1. Do the components accurately represent the business identity of the key/element?
2. Should two instances with the same data be treated as one key or one element?
3. Do `equals` and `hashCode` of every component obey the contract and remain stable?
4. Are there mutable components like `List`, `Map`, or custom classes?
5. Are collections snapshotted via `List.copyOf`/`Set.copyOf`/`Map.copyOf`? Do inner elements require deep copying?
6. Are there array components needing content-based comparison?
7. Are there types like `BigDecimal` needing business-rule normalization?
8. Does the collection use equality, a comparator, or identity?
9. Is any data participating in equality mutated while the key/element is stored?
10. Are `hashCode` or `toString` being used as durable identifiers? If so, use a business key or dedicated ID instead.

**Key Takeaway:** Records are a strong choice for `Map` keys and `Set` elements when equality accurately reflects business logic, `equals`/`hashCode` of all components are consistent, and state participating in those methods does not change during storage. Prefer immutable components, snapshot collection data, and choose the right semantics for arrays, decimals, comparators, or identity-based collections.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `equals`, `hashCode`, and copy invariant contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.util.Map`, key and lookup contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html).
- [Java SE 26 API — `java.util.Set`, unique element contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html).
- [Java SE 26 API — `java.util.List.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
