# Rules for `equals`, `hashCode`, and Ordering of `List`, `Set`, and `Map`

In Java, `List`, `Set`, and `Map` have different equality rules. `List` considers element order; `Set` considers the set of elements; `Map` considers key-value pairs. A collection's iteration order can be observed at runtime, yet does not always participate in `equals()` or `hashCode()`.

Understanding these three rules helps avoid bugs when comparing collections, using collections as keys in a `HashMap`, storing elements in a `HashSet`, or working with views that can change with the underlying collection.

## 1. General Contract of `equals()` and `hashCode()`

The `equals()` method determines whether two objects are considered equal according to the meaning of their data type. `hashCode()` returns an `int` value used in hash-table-based structures.

Key `Object` contract rules:

- If two objects are equal according to `equals()`, they must have the same `hashCode()`.
- If two objects have the same `hashCode()`, they are not necessarily equal according to `equals()`; hash collisions are valid.
- When the information used in `equals()` does not change, the `hashCode()` result must remain consistent within the same execution of a program.
- `equals()` must be reflexive, symmetric, transitive, consistent, and return `false` when compared with `null`.

You can remember the required relationship as follows:

~~~text
a.equals(b) == true
        |
        +----> a.hashCode() == b.hashCode()

a.hashCode() == b.hashCode()
        |
        +----> Does not imply a.equals(b)
~~~

When writing a custom class with value equality, you must override `equals()` and `hashCode()` consistently. Overriding only one of the two can make `HashSet`, `HashMap`, or collection APIs behave contrary to intent.

## 2. `List`: Ordering Is Part of Equality

Two `List` instances are equal when they have the same number of elements and the elements at each corresponding position are equal according to `equals()`. Ordering therefore matters:

~~~java
import java.util.List;

List<String> first = List.of("red", "green", "blue");
List<String> second = List.of("red", "green", "blue");
List<String> reversed = List.of("blue", "green", "red");

System.out.println(first.equals(second));   // true
System.out.println(first.equals(reversed)); // false
~~~

The first two lists are equal because their corresponding elements match in order. The third list contains the same values but in a different order, so it is not equal.

Under the `List` contract, `hashCode()` is computed sequentially from start to finish. The equivalent formula is:

~~~java
int hash = 1;
for (E element : list) {
    hash = 31 * hash + (element == null ? 0 : element.hashCode());
}
~~~

Because the formula accounts for order, two equal lists have the same hash code. Changing element order usually changes the hash code, though hash codes must not be used to conclude that two lists differ because collisions can still occur.

`List` allows duplicate elements and, depending on the implementation, may allow `null`. These characteristics do not change the positional equality rule.

## 3. `Set`: Equality Is Independent of Encounter Order

Two `Set` instances are equal when they have the same size and contain the same elements according to element equality. Iteration order does not participate in the comparison:

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

Set<String> first = new LinkedHashSet<>(List.of("red", "green", "blue"));
Set<String> second = new LinkedHashSet<>(List.of("blue", "red", "green"));

System.out.println(first.equals(second)); // true
~~~

Two sets may iterate in different orders yet still be equal because they contain the same set of elements.

A `Set` computes its hash code as the sum of the hash codes of its elements; addition order does not affect the result:

~~~java
int hash = 0;
for (E element : set) {
    hash += (element == null ? 0 : element.hashCode());
}
~~~

Therefore, sets that are equal according to `equals()` will have the same hash code even when their encounter orders differ. A `Set` does not permit two equal elements to coexist under its contract.

## 4. `Map`: Equality Is Based on Key-Value Mappings

Two `Map` instances are equal when they have the same set of keys and each key maps to an equal value according to `equals()`. Entry iteration order does not affect equality:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> first = new LinkedHashMap<>();
first.put("An", 9);
first.put("Binh", 8);

Map<String, Integer> second = new LinkedHashMap<>();
second.put("Binh", 8);
second.put("An", 9);

System.out.println(first.equals(second)); // true
~~~

The two maps have different iteration orders yet are still equal because their mappings are identical.

`Map.hashCode()` equals the sum of the hash codes of its entries. An entry's hash code is defined by the XOR of its key's and value's hash codes:

~~~java
int entryHash = Objects.hashCode(key) ^ Objects.hashCode(value);
int mapHash = 0;
for (Map.Entry<K, V> entry : map.entrySet()) {
    mapHash += entry.hashCode();
}
~~~

This calculation does not depend on entry order. Thus, two maps that are equal according to `equals()` must have the same hash code even if constructed with different `put` orders.

## 5. Comparing the Three Rules

| Type | `equals()` condition | `hashCode()` | Does order affect it? |
|---|---|---|---|
| `List` | Same size and corresponding elements equal at every position | Computed sequentially from first to last element | Yes |
| `Set` | Same size and same elements | Sum of hash codes of the elements | No |
| `Map` | Same keys and corresponding values | Sum of hash codes of the entries | No |

Do not confuse equality with encounter order. A `LinkedHashSet` may iterate in insertion order and a `TreeSet` may iterate by comparator, yet two `Set` instances are still equal if they contain the same elements. Similarly, `LinkedHashMap` and `TreeMap` may have different entry orders yet be equal if they have the same mappings.

## 6. Encounter Order Depends on the Collection Type

Base interfaces do not always promise an iteration order:

| Type | Ordering guarantee |
|---|---|
| `List` | Element order is part of the `List` contract |
| `HashSet` | No iteration order guaranteed |
| `LinkedHashSet` | Maintains encounter order, insertion order by default |
| `TreeSet` | Iterates according to comparator order |
| `HashMap` | No iteration order guaranteed |
| `LinkedHashMap` | Maintains insertion order or access order depending on configuration |
| `TreeMap` | Iterates according to key comparator order |

`HashSet` and `HashMap` might happen to display a consistent order during one run, yet a program must not rely on that order. The order can change depending on data, table size, implementation, or runtime version.

Since Java 21, types with a well-defined encounter order can also be used via `SequencedCollection`, `SequencedSet`, and `SequencedMap`. These interfaces standardize front/back operations and reversed views; they do not alter the `equals()` and `hashCode()` rules of `List`, `Set`, or `Map`.

## 7. `SortedSet` and `SortedMap`: Comparator Must Be Consistent with `equals`

`TreeSet` and `TreeMap` use natural ordering or a `Comparator` to determine positions and identify equivalent elements/keys in the sorted structure. For these types, the comparator should be consistent with `equals()`: the expression `compare(a, b) == 0` should be equivalent to `a.equals(b)`.

If a comparator treats two objects as equivalent while `equals()` treats them as different, the sorted collection can still perform operations according to the comparator, yet it no longer fully obeys the general `Set` or `Map` contract. This can cause surprises when comparing with `HashSet` or `HashMap`, and can even break the symmetry of `equals()`.

For example, a case-insensitive comparator treats `"java"` and `"JAVA"` as the same position:

~~~java
import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;

Set<String> sorted = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
sorted.add("java");

Set<String> hashed = new HashSet<>();
hashed.add("JAVA");

System.out.println(sorted.contains("JAVA")); // true
System.out.println(sorted.equals(hashed));   // true in this example
System.out.println(hashed.equals(sorted));   // false
~~~

This example illustrates a comparator that is inconsistent with `String.equals()`. Avoid such a configuration if the collection must fully obey the `Set` contract. Choose a comparator consistent with `equals()`, or normalize data before placing it into the collection.

## 8. Why Does `hashCode` Matter for `HashSet` and `HashMap`?

Hash-table-based collections use `hashCode()` to locate the search region, and then use `equals()` to distinguish objects within that region. You can visualize the lookup process as follows:

~~~text
Object to look up
       |
       v
   hashCode()
       |
       v
Select region/bucket
       |
       v
Compare equals() with element or key in bucket
       |
       v
Found or not found
~~~

If two objects are equal yet have different hash codes, they can be placed into different buckets and `HashSet`/`HashMap` will fail to find the object as expected. This is why `equals()` and `hashCode()` must be overridden together.

A good hash code distributes data more evenly, reducing collisions and improving average performance. However, there is no requirement that every distinct object must have a distinct hash code.

## 9. Do Not Mutate Equality State While an Element Is in a Hash Collection

Do not modify fields used in `equals()` or `hashCode()` of an object after inserting it into a `HashSet` or using it as a key in a `HashMap`:

~~~java
import java.util.HashMap;
import java.util.Map;

final class UserKey {
    private String email;

    UserKey(String email) {
        this.email = email;
    }

    void setEmail(String email) {
        this.email = email;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof UserKey key
                && email.equals(key.email);
    }

    @Override
    public int hashCode() {
        return email.hashCode();
    }
}

Map<UserKey, String> sessions = new HashMap<>();
UserKey key = new UserKey("a@example.com");
sessions.put(key, "active");

key.setEmail("b@example.com");
// Looking up by key after mutation may fail to find the stored entry.
~~~

After `email` changes, the key's hash code also changes. The entry still sits in the bucket determined by the old hash code, whereas lookups use the new hash code. As a result, `get()` or `remove()` may fail to find the entry.

A good solution is to use immutable keys: fields participating in `equals()` and `hashCode()` never change during the key's lifetime. Records are often well suited for value-based keys:

~~~java
record UserKey(String email) {}
~~~

A record automatically generates `equals()` and `hashCode()` based on its components. However, a record's immutability is shallow immutability: if a component references a mutable object, the internal state of that object can still change.

## 10. Be Careful with Arrays and Mutable Components

Arrays in Java use identity-based equality: two arrays with the same contents are still not equal via the default array `equals()`. Therefore, a record with an array component also does not automatically compare array contents deeply:

~~~java
record Payload(byte[] data) {}

Payload first = new Payload(new byte[] {1, 2});
Payload second = new Payload(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
~~~

If equality must be based on array contents, explicitly define `equals()` and `hashCode()` using `Arrays.equals()` and `Arrays.hashCode()`, and consider defensively copying the array when receiving or returning data. If a mutable component participates in equality, mutating it can also cause the record's hash code to change.

## 11. Views, Unmodifiable Wrappers, and Copies

A collection view can implement `equals()` and `hashCode()` according to the interface it implements, yet the contents of the view can change when the underlying collection changes. For example, a `Map`'s key set is a `Set`; its equality and hash code are based on the currently present keys.

~~~java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 9);
scores.put("Binh", 8);

Set<String> keys = scores.keySet();
int oldHash = keys.hashCode();

scores.put("Chi", 10);
int newHash = keys.hashCode();
~~~

After the map changes, the key set reflects the new key and its hash code can change. Therefore, do not use a mutable view or backed view as a key in a `HashMap` or an element in a `HashSet` if the underlying contents can change.

Distinguish two common ways of creating unmodifiable collections:

- `Collections.unmodifiableList(list)` creates a read-only wrapper over the underlying list; direct modifications to the underlying list are still reflected through the wrapper.
- `List.copyOf(list)` creates an unmodifiable list containing the elements at call time; subsequent structural changes to the source list are not reflected in the copy.

`Set.copyOf()` and `Map.copyOf()` provide corresponding ways to create unmodifiable copies for `Set` and `Map`. These are all shallow copies: mutable element, key, or value objects can still mutate their internal state. Not modifying the collection does not automatically make its elements immutable.

## 12. Checklist When Implementing `equals()` and `hashCode()`

- [ ] Define equality according to the data type's meaning: positional for `List`, membership for `Set`, mappings for `Map`.
- [ ] Whenever overriding `equals()`, always override `hashCode()` correspondingly.
- [ ] Ensure two equal objects always have the same hash code.
- [ ] Do not assume hash codes are unique or use them as a substitute for an ID.
- [ ] Keep fields participating in equality stable when the object is used as a `Set` element or `Map` key.
- [ ] For `TreeSet` and `TreeMap`, choose a comparator consistent with `equals()`.
- [ ] Do not rely on iteration order of `HashSet` or `HashMap`.
- [ ] Check how arrays and mutable components are handled in records or value classes.
- [ ] Do not use a modifiable backed view as a key or element in a hash collection.

These rules help treat equality, hash-based lookup, and encounter order as three related yet distinct aspects. When designing collections or views, clearly determine what data governs equality, what data governs ordering, and what state may change while objects are stored.
