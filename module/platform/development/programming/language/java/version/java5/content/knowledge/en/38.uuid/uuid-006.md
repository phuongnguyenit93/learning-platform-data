# Comparison, equals, and hashCode in UUID

## 1. UUIDs are compared by their 128-bit value

`UUID` is an immutable data type representing a 128-bit identifier. In Java, each UUID consists of two 64-bit `long` parts:

- `mostSignificantBits`: the high 64 bits.
- `leastSignificantBits`: the low 64 bits.

A UUID can be created from a canonical string, from two bit parts, or using `UUID.randomUUID()`. Regardless of how it was created, determining whether two UUIDs are equal relies on the entire 128-bit value.

Three common methods have different goals:

- `equals(Object)` checks whether two UUIDs have the same value.
- `hashCode()` produces a hash code to support hash-based data structures.
- `compareTo(UUID)` defines the natural ordering between two UUIDs.

Do not use a hash code as an identifier, do not use the `==` operator to compare UUID values, and do not assume the natural ordering of UUIDs is creation-time order.

This lesson belongs to the **UUID** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on equality contracts, hash codes, natural ordering, using UUIDs in collections, and considerations when storing or transmitting identifiers. `UUID`, `Comparable`, `equals`, and `hashCode` are all foundational APIs available since Java 5 and still used in modern Java.

## 2. UUID structure and the two long parts

A UUID has 128 bits, usually displayed as 36 characters in hexadecimal groups:

```text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

Example:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

System.out.println(id);
System.out.println(id.getMostSignificantBits());
System.out.println(id.getLeastSignificantBits());
```

The two methods `getMostSignificantBits()` and `getLeastSignificantBits()` return the two 64-bit halves of the same UUID. These are two components used to represent the complete value, not two separate identifiers.

### 2.1. Version and variant also reside in the 128 bits

A UUID has bits reserved for version and variant. This information is encoded inside the two 64-bit parts:

- `version()` reports the version encoded in the UUID.
- `variant()` reports the layout variant of the UUID.

`equals` does not compare only version or variant. It compares the entire UUID value; if a single bit out of the 128 bits differs, the two UUIDs are not equal.

For example, two UUIDs with the same version but different time or random parts are still two distinct values. Conversely, if two UUIDs have all 128 bits identical, they are equal regardless of whether they were created from strings or constructors.

### 2.2. UUID is immutable

`UUID` is immutable. After creation, the 128-bit value does not change. This makes UUID suitable as a key in `HashMap`, an element in `HashSet`, or a sort key in `TreeMap` and `TreeSet`.

If an application needs a different identifier, create a different UUID instead of trying to mutate an existing UUID. Immutability also keeps the hash code of the same object stable throughout its lifetime.

## 3. equals: checking if two UUIDs have the same value

`equals(Object)` returns `true` when the passed object is a UUID with the same 128-bit value as the current object.

Example:

```java
UUID first = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID second = new UUID(
        first.getMostSignificantBits(),
        first.getLeastSignificantBits()
);

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // true
```

The two variables point to two different objects, so `==` returns `false`. However, the constructor received the exact two bit parts from the first UUID, so `equals` returns `true`.

### 3.1. equals compares both 64-bit halves

The equality contract can be understood as follows:

```text
UUID a equals UUID b
khi và chỉ khi:
a.mostSignificantBits == b.mostSignificantBits
và
a.leastSignificantBits == b.leastSignificantBits
```

Do not compare only one half of a UUID. If only `mostSignificantBits` is compared, two UUIDs that differ in the remaining 64 bits could be mistaken for the same identifier.

### 3.2. equals handles null and objects of different types

`equals` follows the general contract of `Object`:

- A UUID equals itself.
- A UUID does not equal `null`.
- A UUID does not equal an object of an incompatible type.
- Equality must be symmetric, transitive, and consistent.

Example:

```java
UUID id = UUID.randomUUID();

System.out.println(id.equals(id));       // true
System.out.println(id.equals(null));     // false
System.out.println(id.equals("text"));   // false
```

If variables can be null, check safely:

```java
static boolean sameUuid(UUID left, UUID right) {
    return left == right
            || (left != null && left.equals(right));
}
```

This snippet is Java 5 compatible and does not depend on the `Objects.equals` utility added in a later Java version.

### 3.3. Do not use == to check equality

The `==` operator on objects checks whether two references point to the same object. It does not invoke `equals` and does not compare UUID contents.

| Expression | Meaning |
| --- | --- |
| `first == second` | Both variables hold the same object reference |
| `first.equals(second)` | Both UUIDs have the same 128-bit value |
| `first.compareTo(second) == 0` | Both UUIDs are equal under natural ordering |

In business code, use `equals` when the question is "do two identifiers have the same value?". Only use `==` when you truly need to check object identity, which is rarely needed with UUIDs.

## 4. hashCode: the hash code of a UUID

`hashCode()` returns an `int` value so hash-based data structures can organize elements. A hash code is not a shortened UUID and not a unique identifier value.

Important contract:

- If two objects are equal according to `equals`, they must have the same `hashCode`.
- Two unequal objects may still have the same `hashCode`.
- Hash codes are not guaranteed to be unique.
- Hash code values should not be treated as stable identifier data to store or transmit across systems.

Because a UUID has 128 bits while `hashCode` has only 32 bits, multiple distinct UUIDs having the same hash code can happen. This is a hash collision, and does not mean the two UUIDs have duplicate values.

### 4.1. equals and hashCode must be consistent

Example:

```java
UUID first = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID second = new UUID(
        first.getMostSignificantBits(),
        first.getLeastSignificantBits()
);

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

Two equal UUIDs must have the same hash code. If a custom wrapper class holds a UUID and overrides `equals`, that class must also override `hashCode` using the same equality data.

### 4.2. Hash collisions do not make HashMap return the wrong key

`HashMap` uses the hash code to find the candidate bucket, then uses equality to distinguish keys. When two different keys share the same hash code, they can still coexist.

```java
Map<UUID, String> names = new HashMap<UUID, String>();

UUID first = UUID.randomUUID();
UUID second = UUID.randomUUID();

names.put(first, "first");
names.put(second, "second");

System.out.println(names.get(first));
System.out.println(names.get(second));
```

There is no need to manually inspect hash codes before calling `put` or `get`. Let the collection perform hashing and equality according to its contract.

### 4.3. Do not store hashCode as an identifier

Do not do the following:

- Store `uuid.hashCode()` instead of the UUID in a database.
- Use a hash code as a URL identifier or API key.
- Use a hash code as an authentication token.
- Assume equal hash codes mean equal UUIDs.
- Create a new UUID from a hash code when trying to preserve an old identifier.

When storing a UUID, store the full 128 bits or the canonical string representation. A hash code is only a tool to support in-memory data structures.

### 4.4. Do not depend on the internal hashCode algorithm

The API publishes the contract of `hashCode`, without requiring applications to depend on the exact formula. The JDK may change the implementation while preserving the contract.

Therefore, tests should verify that two equal UUIDs have equal hash codes, rather than hard-coding a specific hash code number as long-term compatibility data.

## 5. compareTo: natural ordering of UUIDs

`UUID` implements `Comparable<UUID>`, so you can call:

```java
int result = first.compareTo(second);
```

Meaning:

- Negative value: the current UUID precedes the passed UUID.
- Zero: the two UUIDs are equal under natural ordering.
- Positive value: the current UUID follows the passed UUID.

Do not rely on the result being strictly `-1` or `1`. Per the Comparable contract, only check negative, zero, or positive.

### 5.1. Compares most-significant first, least-significant second

The natural ordering of UUID evaluates the two 64-bit parts in order:

1. Compare `mostSignificantBits`.
2. If those parts are equal, compare `leastSignificantBits`.

Values are compared according to Java's signed `long` semantics. Therefore, this ordering must not be misunderstood as UUID creation-time order or lexicographical order of the UUID string.

Example:

```java
UUID a = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID b = UUID.fromString(
        "223e4567-e89b-12d3-a456-426614174000"
);

int order = a.compareTo(b);

if (order < 0) {
    System.out.println("a comes before b");
} else if (order > 0) {
    System.out.println("a comes after b");
} else {
    System.out.println("same UUID");
}
```

Use `compareTo` when sorting UUIDs by Java's natural order. If business logic requires a different ordering, such as comparing canonical strings or ordering by a separately stored time field, define an explicit Comparator.

### 5.2. compareTo is consistent with equals

For `UUID`, `compareTo` returns zero when both 64-bit parts are equal; that corresponds to `equals` returning true.

```java
if (first.compareTo(second) == 0) {
    System.out.println(first.equals(second)); // true
}
```

This consistency matters when UUIDs are used in ordered collections such as `TreeSet` and `TreeMap`. Two equal UUIDs will not become two separate keys merely because natural ordering disagrees with equality.

### 5.3. Natural order is not time order

Do not rely on `compareTo` to deduce which UUID was generated earlier. UUID v4 is generated randomly so it carries no time order. Even for UUID types with a time structure, natural ordering still follows the contract of comparing two bit parts, not a substitute guarantee for timestamps or system event order.

If events must be ordered by time, store a timestamp or sequence separately and sort by that field. A UUID should act as an identifier; do not turn it into a business clock.

### 5.4. compareTo is not display-string comparison

UUID strings are displayed in hexadecimal groups. Lexicographical string comparison and UUID natural ordering are two different rules.

If the requirement truly is sorting by canonical string:

```java
Comparator<UUID> byCanonicalText = new Comparator<UUID>() {
    public int compare(UUID left, UUID right) {
        return left.toString().compareTo(right.toString());
    }
};
```

The Comparator above expresses a text comparison policy. Only use it when business requirements explicitly call for lexicographical string order; do not replace the default natural order just because strings look more readable.

## 6. UUIDs in HashMap and HashSet

UUID is suitable as a key or element because it is immutable and has matching `equals`/`hashCode`.

### 6.1. HashMap lookup by UUID

```java
Map<UUID, String> customerNames =
        new HashMap<UUID, String>();

UUID customerId = UUID.randomUUID();

customerNames.put(customerId, "Lan");

UUID sameId = new UUID(
        customerId.getMostSignificantBits(),
        customerId.getLeastSignificantBits()
);

System.out.println(customerNames.get(sameId)); // Lan
```

Even though `sameId` is a different object, HashMap still finds the value because both keys have matching hash codes and are equal under equals.

### 6.2. HashSet deduplicates equal values

```java
Set<UUID> processed = new HashSet<UUID>();

UUID id = UUID.randomUUID();

System.out.println(processed.add(id)); // true
System.out.println(processed.add(id)); // false

UUID copy = new UUID(
        id.getMostSignificantBits(),
        id.getLeastSignificantBits()
);

System.out.println(processed.add(copy)); // false
```

`HashSet` does not require two elements to be the same object. It uses hash code and equality to determine whether a value already exists.

### 6.3. Keys must keep equality stable

UUID is immutable, making it well suited as a key. For custom wrappers, do not modify fields participating in `equals`/`hashCode` after the object has been inserted into a HashMap or HashSet. If equality changes, the collection may fail to find the element in its original bucket.

## 7. UUIDs in TreeSet and TreeMap

Ordered collections use the supplied Comparator or the element's natural order. When no Comparator is passed, `TreeSet<UUID>` and `TreeMap<UUID, V>` use `UUID.compareTo`.

Example:

```java
Set<UUID> sortedIds = new TreeSet<UUID>();

UUID first = UUID.randomUUID();
UUID second = UUID.randomUUID();

sortedIds.add(first);
sortedIds.add(second);

for (UUID id : sortedIds) {
    System.out.println(id);
}
```

If another UUID object with the same value as an existing element is added, TreeSet does not add the second element because `compareTo` returns zero.

### 7.1. Comparator determines uniqueness in ordered collections

TreeSet and TreeMap treat two elements as the same key position if the comparator returns zero. If a comparator compares only part of a UUID, it can cause two distinct UUIDs to be treated as the same key.

Example to avoid:

```java
Comparator<UUID> byVersionOnly = new Comparator<UUID>() {
    public int compare(UUID left, UUID right) {
        if (left.version() < right.version()) {
            return -1;
        }
        if (left.version() > right.version()) {
            return 1;
        }
        return 0;
    }
};
```

This Comparator only distinguishes version. Two different UUIDs with the same version will be treated as equal in a TreeSet or TreeMap using that comparator. If the goal is to store all UUIDs, use natural ordering or a comparator with a complete tie-breaker.

### 7.2. Sorting a list of UUIDs

```java
List<UUID> ids = new ArrayList<UUID>();

ids.add(UUID.randomUUID());
ids.add(UUID.randomUUID());
ids.add(UUID.randomUUID());

Collections.sort(ids);

for (int i = 0; i < ids.size(); i++) {
    System.out.println(ids.get(i));
}
```

`Collections.sort` uses UUID's natural order because UUID implements Comparable. If a different policy is needed, pass a Comparator to the corresponding overload.

## 8. How do equals, hashCode, and compareTo relate?

These three methods are not interchangeable:

| Method | Question answered | Typical use |
| --- | --- | --- |
| `equals` | Do two UUIDs have the same 128-bit value? | Business comparison, HashMap/HashSet |
| `hashCode` | What is the hash code to locate a bucket? | HashMap/HashSet |
| `compareTo` | Which UUID comes first in natural order? | Sorting, TreeMap, TreeSet |

Important relationships:

- If `a.equals(b)` is true, then `a.hashCode() == b.hashCode()` must be true.
- If `a.compareTo(b) == 0`, then for UUID, `a.equals(b)` is also true.
- If two UUIDs differ, their hash codes may still match.
- `hashCode` does not define sort order.
- `compareTo` does not replace equality in every context.

### 8.1. Behavior matrix

| Scenario | equals | hashCode | compareTo |
| --- | --- | --- | --- |
| Same object | true | Same value | 0 |
| Two different objects with same 128 bits | true | Equal | 0 |
| Different 128 bits | false | May be equal or different | Negative or positive, non-zero |
| One side null | false when calling equals on non-null UUID | Not applicable | Calling compareTo(null) is invalid |

The table shows that hash code cannot be used to conclude two UUIDs are equal. For two different UUIDs, compareTo can be negative or positive depending on bit order; what matters is that it does not return zero.

## 9. Storing and exchanging UUIDs

When storing a UUID, keep the full identifier:

- Use the canonical string produced by `toString()`.
- Or store all 16 bytes according to a documented byte-order convention.
- When using two 64-bit columns, keep both most-significant and least-significant bits.
- Clearly specify parsing and serialization so services use the same format.

Do not store only `hashCode` or half of a UUID if the business requires a full identifier.

### 9.1. Using canonical strings

```java
UUID id = UUID.randomUUID();

String stored = id.toString();
UUID restored = UUID.fromString(stored);

System.out.println(id.equals(restored)); // true
```

Canonical strings are convenient for logs, URLs, JSON, and inter-system exchange. Avoid manually splitting groups or transforming strings without an explicit format contract.

### 9.2. Storing in binary form

A UUID has exactly 128 bits, equivalent to 16 bytes. When storing in binary form, both systems must agree on byte order and how the two 64-bit halves map. If each system uses a different endianness rule, the same byte sequence may be interpreted as a different UUID.

For cross-language interoperability, specify the format in the schema or protocol. Do not assume every library serializes UUIDs in the same byte order simply because they share the name UUID.

## 10. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `==` to compare two UUIDs | Compares references, not values | Use `equals` |
| Comparing only most-significant bits | Can mistake two different UUIDs | Compare the entire UUID with equals |
| Treating hashCode as a unique identifier | Hash collisions give different UUIDs the same hash | Store full 128 bits or canonical string |
| Using hashCode as a database key | Information loss and risk of key collisions | Use the full UUID |
| Thinking equal hash codes mean equals is true | Violates understanding of hash contract | Use equals to conclude equality |
| Overriding equals but forgetting hashCode in wrapper | HashMap/HashSet behave incorrectly | Implement both methods using the same equality fields |
| Comparing UUIDs by hashCode for sorting | Hash code does not represent natural order | Use compareTo or Comparator |
| Thinking compareTo is time order | Misorders events | Use separate timestamp/sequence |
| Thinking compareTo matches string order | Order can differ | Use a Comparator on toString if lexical order is needed |
| Comparator comparing only version | TreeSet/TreeMap can drop distinct UUIDs | Add tie-breakers over the entire value |
| Passing null to compareTo | Throws NullPointerException | Check null or use a null-handling Comparator |
| Storing half of a UUID | Insufficient identifier information | Store both 64-bit halves |
| Serializing binary without specifying byte order | Systems may interpret UUIDs differently | Define an explicit 16-byte format |

## 11. Combined example: equality, hash lookup, and natural order

The following example creates two objects with the same UUID value, uses one object to insert into a map and the other to look it up:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public class UuidEqualityDemo {

    public static void main(String[] args) {
        UUID original = UUID.randomUUID();

        UUID copy = new UUID(
                original.getMostSignificantBits(),
                original.getLeastSignificantBits()
        );

        System.out.println("same reference=" + (original == copy));
        System.out.println("equals=" + original.equals(copy));
        System.out.println(
                "same hash=" + (original.hashCode() == copy.hashCode())
        );
        System.out.println("compareTo=" + original.compareTo(copy));

        Map<UUID, String> values = new HashMap<UUID, String>();
        values.put(original, "record");

        System.out.println("lookup=" + values.get(copy));

        List<UUID> ids = new ArrayList<UUID>();
        ids.add(UUID.randomUUID());
        ids.add(copy);
        ids.add(UUID.randomUUID());

        Collections.sort(ids);

        for (int i = 0; i < ids.size(); i++) {
            System.out.println(ids.get(i));
        }
    }
}
```

Key observations:

- `original == copy` is false because the two objects were created separately.
- `original.equals(copy)` is true because they have the same 128 bits.
- Both hash codes are equal per the contract.
- `compareTo` returns zero.
- HashMap lookup with `copy` still finds the value inserted with `original`.
- The list is sorted by UUID's natural order.

The example shows that equality and hash code underpin hash-based collections, while compareTo serves ordering.

## 12. Testing UUID contracts

When testing code that uses UUID, focus on relationships between methods rather than a specific hash value:

1. Create two separate UUID objects with the same two bit parts.
2. Verify equals returns true.
3. Verify hash codes are equal.
4. Verify compareTo returns zero.
5. Change one bit part and verify equals returns false.
6. Verify HashMap lookup succeeds with an equivalent object.
7. Verify HashSet rejects duplicate values.
8. Verify TreeSet rejects two UUIDs with the same value.
9. Verify custom comparators distinguish keys completely.
10. Verify null handling per the called API's contract.

Do not hard-code the hash code of a specific UUID. Tests should verify contracts, not lock the application to JDK implementation details.

## 13. Checklist before using UUID as a key

- Use `equals` to check for the same 128-bit value.
- Use `hashCode` only to support hash-based collections.
- Do not use hash code as an identifier, database key, or token.
- Preserve both 64-bit halves when storing numerically.
- Use `compareTo` when UUID's natural order is the desired order.
- Do not treat natural order as creation-time order or lexicographical string order.
- When using a custom Comparator for TreeSet/TreeMap, ensure two distinct UUIDs do not unintentionally return zero.
- Keep UUID immutable when used as a key; wrappers holding UUIDs must also have stable equality.
- Specify canonical format or byte order when exchanging between systems.
- Test equals/hashCode/compareTo relationships instead of specific hash values.

## 14. Self-check exercises

1. How many bits long is a UUID in Java?
2. What do the two long parts of a UUID represent?
3. What does `equals` check?
4. Why is `==` unsuitable for comparing UUID values?
5. If two UUIDs are equal according to equals, what relationship must their hash codes have?
6. Can two distinct UUIDs have the same hash code?
7. Why can a hash code not replace a UUID as an identifier?
8. What do negative, zero, and positive return values of `compareTo` mean?
9. In what order does UUID.compareTo evaluate the two bit parts?
10. Why is natural order not time order?
11. Why does compareTo returning zero correspond to equals returning true for UUID?
12. How does HashMap use hashCode and equals during lookup?
13. How does HashSet determine whether a UUID already exists?
14. What does TreeSet rely on to determine whether two elements share the same position?
15. Why can a Comparator that only compares version lose UUIDs in a TreeSet?
16. By what principle should you decide between storing UUID as string or binary?

**Suggested answers:**

1. 128 bits.
2. Most-significant 64 bits and least-significant 64 bits.
3. Whether two UUIDs have the same full 128-bit value.
4. Because == compares object references.
5. They must have the same hash code.
6. Yes. Hash collisions are permitted.
7. A hash code is only 32 bits and is not unique.
8. Negative means comes before, zero means equal in order, positive means comes after.
9. Most-significant bits first, then least-significant bits.
10. UUID does not guarantee that natural order reflects creation time.
11. UUID's natural order compares both full 64-bit parts.
12. Uses hash to locate the candidate bucket, then equality to distinguish keys.
13. Based on hash code and equals.
14. The Comparator or natural order returning zero.
15. Because many different UUIDs can have the same version.
16. Keep all 128 bits and clearly specify format/byte order.

## 15. References

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html): UUID structure, equals, hashCode, compareTo, version, variant, and string representation.
- [Java SE API — Comparable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): natural ordering contract and compareTo.
- [Java SE API — Object](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): equals and hashCode contracts.
- [Java SE API — HashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): how hash code and equality are used for keys.
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): ordered collection based on Comparator or natural ordering.

**Key takeaway:** `equals` compares all 128 bits; `hashCode` is only a 32-bit hash and can collide; `compareTo` defines natural ordering across the two UUID halves. Use equals for equality, hashCode for HashMap/HashSet, and compareTo for sorting. Do not use hash codes as identifiers or infer time order from UUIDs.
