# The `equals()` and `hashCode()` Contract of `Map.Entry<K, V>`

## 1. Understanding a `Map.Entry` Correctly

`Map.Entry<K, V>` represents **a key → value mapping pair**. An entry can be obtained from `map.entrySet()` or created standalone via `Map.entry(k, v)`, `AbstractMap.SimpleEntry`, or `AbstractMap.SimpleImmutableEntry`. These approaches remain supported in modern Java.

Two entries originating from different maps or different implementation classes can still be equal. Java defines `equals` and `hashCode` **by the contents of the key/value pair**, not by object identity, class name, or the owning map. This is the active contract in Java today. Examples run on **Java 17+**.

## 2. The `equals(Object)` Contract

Two entries `a` and `b` are equal when the compared object is also a `Map.Entry` and **both key and value** are equal according to `equals`:

~~~java
Objects.equals(a.getKey(), b.getKey())
        && Objects.equals(a.getValue(), b.getValue())
~~~

This is an expression **illustrating a context where `a`/`b` are already declared**, not a standalone program. `Objects.equals(x, y)` returns `true` when both are `null` or when `x != null` and `x.equals(y)`. It prevents `NullPointerException` when either component can be `null`.

| Entry A | Entry B | Equal? | Explanation |
| --- | --- | --- | --- |
| `("k", 10)` | `("k", 10)` | Yes | Both components are equal |
| `("k", 10)` | `("k", 11)` | No | Values differ |
| `("k", 10)` | `("z", 10)` | No | Keys differ |
| `(null, 10)` | `(null, 10)` | Yes | Both keys are `null` |
| `("k", null)` | `("k", null)` | Yes | Both values are `null` |

Note: the table illustrates the **equality rules**, while whether an entry containing `null` can be created depends on the implementation. `Map.entry(null, 10)` is invalid; some other classes accept `null`.

Because `equals` uses both components, checking only `getKey()` misses a condition. `==` compares **whether two references point to the same object**, so it cannot replace `equals`. Entries must adhere to the `Object.equals` contract (reflexive, symmetric, transitive, consistent while state is unchanged). In particular, a custom entry implementation you write must compare compatibly with any valid `Map.Entry` implementation, not only instances of the same class.

## 3. The `hashCode()` Contract

The hash of an entry is **precisely** specified by Java:

~~~java
(key == null ? 0 : key.hashCode())
        ^ (value == null ? 0 : value.hashCode())
~~~

The `^` operator is **bitwise XOR**, not exponentiation. The equivalent expression when writing the method in an implementation class:

~~~java
@Override
public int hashCode() {
    return Objects.hashCode(getKey()) ^ Objects.hashCode(getValue());
}
~~~

The code above is a **method to place inside a class**, not runnable standalone; `Objects` is in `java.util`. `Objects.hashCode(null)` returns `0`.

Important consequences:

- If `a.equals(b) == true`, then `a.hashCode() == b.hashCode()` **is mandatory**.
- Equal hashes do **not** imply `equals` returns true. For example, `("A", "B")` and `("B", "A")` have the same hash because `x ^ y == y ^ x`, yet differ in key and value when positions matter.
- Do not replace XOR with `Objects.hash(key, value)`: that helper combines hashes like an array, **not** following `Map.Entry`'s mandatory formula.
- `Map.hashCode()` for an **entire map** is the sum of the hash codes of the entries in `entrySet()`. Do not confuse it with the hash code of a **single entry**.

Consistency between `equals` and `hashCode` is essential when placing `Map.Entry` into a `HashSet`, using it as a key in a `HashMap`, or calling `map.entrySet().contains(candidate)`.

## 4. Runnable Example on Java 17+

Create file **`MapEntryContractDemo.java`** containing the full code below:

~~~java
import java.util.AbstractMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class MapEntryContractDemo {
    // Implements a standalone entry that disallows changing value.
    static final class ReadOnlyEntry<K, V> implements Map.Entry<K, V> {
        private final K key;
        private final V value;

        ReadOnlyEntry(K key, V value) {
            this.key = key;
            this.value = value;
        }

        @Override
        public K getKey() {
            return key;
        }

        @Override
        public V getValue() {
            return value;
        }

        @Override
        public V setValue(V newValue) {
            throw new UnsupportedOperationException("Entry is read-only");
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Map.Entry<?, ?> e
                    && Objects.equals(key, e.getKey())
                    && Objects.equals(value, e.getValue());
        }

        @Override
        public int hashCode() {
            return Objects.hashCode(key) ^ Objects.hashCode(value);
        }
    }

    public static void main(String[] args) {
        Map.Entry<String, Integer> a = Map.entry("lan", 10);
        Map.Entry<String, Integer> b =
                new AbstractMap.SimpleEntry<>("lan", 10);
        Map.Entry<String, Integer> c = Map.entry("lan", 11);

        System.out.println("same mapping: " + a.equals(b));
        System.out.println("symmetry: " + b.equals(a));
        System.out.println("same hash: " + (a.hashCode() == b.hashCode()));
        System.out.println("different value: " + a.equals(c));

        Map.Entry<String, Integer> nullableA =
                new AbstractMap.SimpleImmutableEntry<>(null, 10);
        Map.Entry<String, Integer> nullableB =
                new AbstractMap.SimpleEntry<>(null, 10);
        System.out.println("null key: " + nullableA.equals(nullableB));
        System.out.println("null hash: "
                + (nullableA.hashCode() == nullableB.hashCode()));

        Map.Entry<String, Integer> custom = new ReadOnlyEntry<>("lan", 10);
        System.out.println("custom vs standard: " + custom.equals(a));
        System.out.println("standard vs custom: " + a.equals(custom));
        System.out.println("custom hash: "
                + (custom.hashCode() == a.hashCode()));

        Set<Map.Entry<String, Integer>> set = new HashSet<>();
        set.add(a);
        System.out.println("HashSet contains: " + set.contains(b));

        Map<String, Integer> map = new HashMap<>();
        map.put("lan", 10);
        System.out.println("entrySet contains: " + map.entrySet().contains(b));

        Map.Entry<String, String> ab = Map.entry("A", "B");
        Map.Entry<String, String> ba = Map.entry("B", "A");
        System.out.println("hash collision: "
                + (ab.hashCode() == ba.hashCode()));
        System.out.println("but not equals: " + ab.equals(ba));

        Map.Entry<String, Integer> snapshot =
                Map.Entry.copyOf(map.entrySet().iterator().next());
        map.put("lan", 20);
        System.out.println("snapshot unchanged: " + snapshot.getValue());
    }
}
~~~

In the directory containing the file, run:

~~~bash
javac MapEntryContractDemo.java
java MapEntryContractDemo
~~~

Stdout output:

~~~text
same mapping: true
symmetry: true
same hash: true
different value: false
null key: true
null hash: true
custom vs standard: true
standard vs custom: true
custom hash: true
HashSet contains: true
entrySet contains: true
hash collision: true
but not equals: false
snapshot unchanged: 10
~~~

**Result analysis:**

1. `a` is created via `Map.entry`, `b` via `SimpleEntry`, and `custom` via our custom class. These three entries share the same mapping `("lan", 10)`, so all are equal and have the same hash.
2. `c` has the same key but value `11`, so `a.equals(c)` is `false`.
3. Two entries with a `null` key created by null-permitting implementations prove `equals/hashCode` handle `null` safely.
4. `HashSet.contains(b)` finds the inserted entry `a`; `map.entrySet().contains(b)` recognizes the equivalent mapping pair inside the map.
5. `ab` and `ba` have colliding hashes without being equal, because XOR collides.
6. `Map.Entry.copyOf` creates a copy detached from the map; changing the value in `map` does not change `snapshot`.

## 5. Creating Entries and the `null` Issue

| Way of obtaining entry | `setValue` | Allows `null` key/value | Relationship with map |
| --- | --- | --- | --- |
| `Map.entry(k, v)` (Java 9+) | No | No | Standalone |
| `new AbstractMap.SimpleEntry<>(k, v)` | Yes | Yes | Standalone if created directly |
| `new AbstractMap.SimpleImmutableEntry<>(k, v)` | No | Yes | Standalone if created directly |
| `Map.Entry.copyOf(e)` (Java 17+) | No | No | Independent copy |
| Entry from `map.entrySet()` iterator | Depends on implementation | Depends on map | Linked to map during iteration |

`Map.entry` throws `NullPointerException` when key or value is `null`. `Map.Entry.copyOf(e)` likewise throws it when `e`, its key, or its value is `null`. When you need to copy an entry containing `null`, you can use `new AbstractMap.SimpleImmutableEntry<>(e)`.

**Do not retain an entry obtained from `map.entrySet()`'s iterator and assume it keeps working after iteration finishes or the map changes.** Per the API, the map link is guaranteed only during iteration; behavior outside that scope, or after the map is modified other than via the entry's `setValue`, is undefined. When you need to store an independent mapping pair, copy it.

An entry forbidding `setValue` only prevents **replacing the value reference via that method**; the internal key/value objects can still be mutable objects. Copying an entry is not deep-copying objects.

## 6. Do Not Change the Hash While Stored in a `HashSet`

`SimpleEntry.setValue` can change the value and alter the entry's hash. If you add an entry to a `HashSet` and then modify its key/value or the state of an object that `equals/hashCode` depends on, lookups via `contains` or removals via `remove` may fail. Keep components determining equality/hash **stable for as long as the entry is an element of a hash structure**.

`setValue` is an **optional** operation: `Map.entry` and `SimpleImmutableEntry` disallow editing; entries from a map may or may not allow it depending on the map/implementation. Never assume every entry writes back to a map.

## 7. Common Mistakes When Implementing `Map.Entry` Yourself

- **Comparing only keys** in `equals`, ignoring values.
- **Requiring the exact same runtime class** before comparing; this breaks interoperability with `Map.entry`, `SimpleEntry`, `HashMap` entries, and other implementations.
- **Using `Objects.hash(key, value)`** instead of XOR as specified by the official `Map.Entry.hashCode` contract.
- **Calling `key.equals(...)` when keys may be `null`**, causing `NullPointerException`; use `Objects.equals`.
- **Assuming two entries with matching hashes must be equal**, overlooking collisions.
- **Storing entries with mutable data in a `HashSet`** and later mutating data that affects the hash.
- **Using a `record` implementing `Map.Entry` with the record's default `equals/hashCode`**. By default, a `record` checks the record class and uses its own contract; it does not automatically satisfy cross-implementation comparison or `Map.Entry`'s XOR formula. If using a record, override those two methods and implement `getKey`, `getValue`, and `setValue`.

Practical checklist: a compliant implementation must compare cross-class with `Map.entry`/`SimpleEntry` symmetrically; support `null` semantics properly; compute `hashCode` using exact XOR; and reject `setValue` with `UnsupportedOperationException` if it is an unmodifiable entry.

## 8. Self-Check

1. Are `("id", 3)` and `("id", 4)` equal? **No**, because their values differ.
2. Are two entries of different classes with the same mapping equal? **Yes**, if both follow the `Map.Entry` contract.
3. Are two entries with the same hash guaranteed to be equal? **No**, e.g. `("A", "B")` and `("B", "A")`.
4. What is the hash of entry `(null, 7)`? **`0 ^ Integer.hashCode(7)`**, which is `7`, if the implementation permits `null` keys.
5. Can `Map.entry(null, 7)` be used as a `null` example? **No**: this factory rejects `null`; `SimpleImmutableEntry` can be used instead.

**Official API Sources:** [Java SE 25 — `Map.Entry`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.Entry.html) and [Java SE 25 — `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html).
