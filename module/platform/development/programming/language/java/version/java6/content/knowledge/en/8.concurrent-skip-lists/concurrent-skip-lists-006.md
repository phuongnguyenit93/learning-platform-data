# Null restrictions and comparator contract in concurrent skip lists

## 1. Two foundational conditions of ordered data

`ConcurrentSkipListMap` and `ConcurrentSkipListSet` support concurrent access, but that capability does not replace the rules for input data.

There are two questions to answer before using them:

1. Can null be stored, and what does null returned from an API mean?
2. Does the comparison establish a valid, stable order consistent with key/element uniqueness?

If null is misunderstood, the program may confuse "no result" with a stored value. If the comparator is wrong, searching, duplicate detection, and range queries no longer express the right requirements.

The rules in this lesson apply to modern Java; examples run on Java 17+.

## 2. Do not store null keys, values, or elements

| Structure | Data that cannot be null |
| --- | --- |
| `ConcurrentSkipListMap<K,V>` | Key K and value V |
| `ConcurrentSkipListSet<E>` | Element E |

For example, a map from numbers to strings cannot store `null -> "A"` or `10 -> null`. A string set also cannot add a null element.

One purpose of this restriction is to keep the meaning of null results clear when indicating there is no mapping or no matching element in a concurrent access context. See [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html) and [ConcurrentSkipListSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html).

### Comparator.nullsFirst does not lift the collection's restriction

`Comparator.nullsFirst(...)` creates a comparison function that knows how to handle null. However, **ability to compare null** and **the structure's permission to store null** are two different contracts.

A `ConcurrentSkipListMap` using such a comparator still rejects null keys; `ConcurrentSkipListSet` still rejects null elements. Do not infer from another collection's comparator configuration that concurrent skip lists have the same data storage permissions.

### comparator() returning null has a different meaning

If natural ordering is used, `map.comparator()` or `set.comparator()` returns null to indicate **no custom comparator**. This does not mean the structure contains null or allows null.

Natural ordering is provided by the data type through `Comparable`, such as numeric order for `Integer` and lexicographical order for `String`. See [Comparable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Comparable.html).

## 3. Returning null does not mean null is stored

For a map that does not store null values, `get(key)` returning null means there is no mapping for the key at that read. `floorKey/ceilingKey` returns null when no key satisfies the condition.

Some APIs use null as a **control signal** rather than data to store:

- `computeIfAbsent(k, function)`: if the function returns null, no new mapping is established for that call.
- `computeIfPresent(k, function)`: if the remapping function returns null, the existing mapping is removed per contract.
- `putIfAbsent(k, v)`: returns null when no prior mapping existed and the call inserted v.

Thus "does not store null" does not mean every null result or every function returning null causes an error. You need to read the contract of **each method**, not apply one slogan to all parameters. See [ConcurrentSkipListMap update methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

If business data needs to distinguish "not yet mapped" from "determined to have no result", model it with a meaningful non-null value, such as a status type. Do not try to put null into the map to represent both states.

In multi-threaded code, a get result is an observation of that operation; it does not freeze the map for subsequent operations. To update conditionally, use appropriate APIs such as `putIfAbsent` or `replace(expected,...)`.

## 4. Comparator determines ordering and key duplication

A map sorts **keys**, while a set sorts **elements**. Each comparator call returns:

- Negative number: the first argument comes before the second argument.
- 0: the two arguments are equal according to the comparison.
- Positive number: the first argument comes after.

It is not required to return strictly -1, 0, or 1; what matters is that the signs and relations are correct.

In an ordered structure, a result of 0 also determines whether two keys/elements are considered duplicates by order. For example, a comparator that only compares String length treats `"cat"` and `"dog"` as equal even though the two strings are not `equals`.

With a map using such a comparator, putting a value for "dog" may update the mapping in the same equivalence class as "cat", rather than creating a separate key. With a set, adding a second string of the same length will not retain both as a list would.

The comparator should be consistent with `equals` so that the structure fully adheres to the general Map/Set contract. This must be designed intentionally, not treated as a bug that the collection's concurrency capability will fix on its own. See [Comparator: consistency with equals](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Comparator.html).

## 5. Properties a comparator must maintain

Let `c(x,y)` be the comparison result and `sign` be the sign of the result.

### Reversing arguments must reverse the sign

```text
sign(c(x,y)) = -sign(c(y,x))
```

If x comes before y, then y must come after x. Compared with itself, a valid value must compare to 0.

### The relation must be transitive

If x is greater than y according to the comparator and y is greater than z, x must be greater than z. Do not create rules like x before y, y before z, yet z before x.

### Comparison equality must have a consistent relation with a third element

If `c(x,y) == 0`, then the signs of `c(x,z)` and `c(y,z)` must be the same for every valid z. You cannot treat x and y as the same ordering position while placing them on opposite sides of z.

The exact requirements belong to the [Comparator.compare contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Comparator.html). They must hold across the entire allowed data domain, not just a few easy test pairs.

In addition, keys/elements in the same structure must be mutually comparable. Declaring an overly broad generic type does not create a valid rule to arbitrarily compare `Integer`, `String`, and other objects.

## 6. Complete program running on Java 17+

The example checks each contract in a single thread so the results are clear; this is not a performance benchmark or a multi-threaded schedule test.

File `SkipListNullAndComparator.java`:

```java
import java.util.Comparator;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ConcurrentSkipListSet;

public class SkipListNullAndComparator {
    private static void expectNullError(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + ": missing exception");
        } catch (NullPointerException expected) {
            System.out.println(label + "=NullPointerException");
        }
    }

    public static void main(String[] args) {
        ConcurrentSkipListMap<Integer, String> map =
                new ConcurrentSkipListMap<>();
        map.put(10, "A");
        System.out.println("natural comparator=" + map.comparator());
        System.out.println("missing get=" + map.get(99));
        expectNullError("null key", () -> map.put(null, "B"));
        expectNullError("null value", () -> map.put(20, null));
        expectNullError("null search key", () -> map.floorKey(null));

        Comparator<String> nullAware =
                Comparator.nullsFirst(Comparator.naturalOrder());
        ConcurrentSkipListMap<String, Integer> nullAwareMap =
                new ConcurrentSkipListMap<>(nullAware);
        ConcurrentSkipListSet<String> nullAwareSet =
                new ConcurrentSkipListSet<>(nullAware);
        expectNullError("null-aware map key",
                () -> nullAwareMap.put(null, 1));
        expectNullError("null-aware set element",
                () -> nullAwareSet.add(null));

        System.out.println("compute absent null="
                + map.computeIfAbsent(20, key -> null));
        System.out.println("contains 20=" + map.containsKey(20));
        System.out.println("compute present null="
                + map.computeIfPresent(10, (key, oldValue) -> null));
        System.out.println("contains 10=" + map.containsKey(10));

        Comparator<String> byLength = Comparator.comparingInt(String::length);
        ConcurrentSkipListMap<String, Integer> collapsed =
                new ConcurrentSkipListMap<>(byLength);
        collapsed.put("cat", 1);
        System.out.println("equal-length previous=" + collapsed.put("dog", 2));
        System.out.println("equal-length size=" + collapsed.size());
        System.out.println("equal-length get cat=" + collapsed.get("cat"));

        Comparator<String> lengthThenText =
                byLength.thenComparing(Comparator.naturalOrder());
        ConcurrentSkipListSet<String> distinct =
                new ConcurrentSkipListSet<>(lengthThenText);
        distinct.add("dog");
        distinct.add("cat");
        System.out.println("length-and-text set=" + distinct);

        Comparator<Integer> unsafe = (a, b) -> a - b;
        Comparator<Integer> safe = Integer::compare;
        System.out.println("unsafe compare MIN vs 1="
                + unsafe.compare(Integer.MIN_VALUE, 1));
        System.out.println("safe compare MIN vs 1="
                + safe.compare(Integer.MIN_VALUE, 1));
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 SkipListNullAndComparator.java
java SkipListNullAndComparator
```

Exact output:

```text
natural comparator=null
missing get=null
null key=NullPointerException
null value=NullPointerException
null search key=NullPointerException
null-aware map key=NullPointerException
null-aware set element=NullPointerException
compute absent null=null
contains 20=false
compute present null=null
contains 10=false
equal-length previous=1
equal-length size=1
equal-length get cat=2
length-and-text set=[cat, dog]
unsafe compare MIN vs 1=2147483647
safe compare MIN vs 1=-1
```

## 7. Reading the key results

### Null errors are checked by exact type

`expectNullError` accepts only `NullPointerException` for the tested calls. If a call does not fail, the program throws `AssertionError`; it does not treat just any exception as "correct".

A map with a null-handling comparator still cannot insert null keys; a set with the same comparator still cannot add null. That cleanly separates the comparator contract from the storage contract.

### Null from update functions does not become a stored value

`computeIfAbsent(20, key -> null)` returns null, and key 20 is not inserted. `computeIfPresent(10, ... -> null)` causes key 10 to be removed.

These two calls illustrate API signals. Do not infer that callbacks of `ConcurrentSkipListMap` always run only once under contention; the example uses side-effect-free functions and does not rely on invocation counts.

### Comparing only by length causes two Strings to be treated as the same key

After putting "cat" with value 1, putting "dog" with value 2 returns the old value 1. The map has only one mapping under that ordering, and looking up "cat" returns 2.

If the goal is to keep both strings, comparing only by length is not suitable. The example adds natural order when lengths are equal:

```java
Comparator<String> lengthThenText =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

Then "cat" and "dog" are distinguished, and the set keeps both in `[cat, dog]` order. For String in the example, this rule is consistent with equals.

Do not add an arbitrary tie-breaker criterion solely to make all objects with different references unequal: criteria must align with business identity and the data type's `equals`.

## 8. Do not subtract two numbers to write a comparator

The following code looks short but can overflow:

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

In the example, `Integer.MIN_VALUE` is less than 1. However, `MIN_VALUE - 1` overflows to positive 2,147,483,647, so the comparator reports the opposite sign of the intended numeric order.

Use the appropriate comparison API:

```java
Comparator<Integer> safe = Integer::compare;
```

For an int field of an object, you can use `Comparator.comparingInt(...)`; for long, use `Long.compare` or `comparingLong`. If reversing order is needed, use `reversed()` instead of flipping signs with arithmetic that risks overflow.

A test suite using only small numbers may miss overflow bugs. You need boundary values such as MIN_VALUE, MAX_VALUE, 0, and opposite-sign pairs.

Do not pass a contract-violating comparator into a collection and expect a specific exception to always be thrown. Data may produce results that do not reflect the desired order; collections do not promise to detect every comparator flaw.

## 9. Keeping order stable with multiple threads

### Do not mutate fields that determine ordering while an object is in the structure

If a key has a `priority` field and the comparator reads that field, mutating priority directly after insertion does not automatically move the key to its new position.

In multi-threaded code, such mutation also causes comparisons to observe different states. The concurrent collection protects structural operations; it does not re-establish a valid order for keys mutated arbitrarily.

It is usually best to use immutable keys. If business logic needs to change a sort attribute, explicitly design a remove/re-insert step or another data model; that entire sequence still needs to be evaluated for atomicity per requirements.

### A comparator should not depend on mutable external state

Avoid comparisons based on a reversal flag being toggled by another thread, the current time, or random state. The same pair of keys cannot sometimes appear before and sometimes after each other while maintaining a sorted structure.

A comparator can be called by multiple threads. If it holds shared internal state, the comparator itself must also be safe under concurrent use. A stateless comparator that only reads immutable data is usually easier to verify.

### Comparison cost affects operation cost

The comparison function may be called many times during searches or updates. Avoid having the comparator perform slow accesses, external side effects, or rely on unstable data.

This is a design requirement for the comparison function, not a reason to skip correctness checks for premature optimization.

## 10. Confusions to avoid

- `comparator() == null` indicates natural ordering, not permission to store null.
- A null-handling comparator does not make `ConcurrentSkipListMap/Set` accept null.
- A null return value from an API may be a "no result" signal or an update rule; it is not necessarily an error.
- `compare(x,y) == 0` affects key/element uniqueness, not just display order.
- Correct comparison on small data does not prove absence of numeric overflow or valid transitivity.
- Concurrent structures cannot fix a comparator that depends on mutable state or a key whose ordering attributes are mutated directly.

## 11. Testing and practice

1. Write cases verifying that null keys, null values, and null elements are rejected, even when using `nullsFirst`.
2. Separately check null returned from an absent lookup and null returned from an update function; verify whether the key exists after the call.
3. For custom comparators, test sign reversal on swapped arguments, transitivity across triples, and the zero-comparison relation with a third element.
4. Create two objects that are equal under equals and two that are unequal; verify whether the comparator distinguishes them the same way.
5. Insert data sharing the primary criterion but differing on the secondary criterion, and check that the expected number of elements is retained.
6. Test numeric boundary values, not only small consecutive integers.
7. For business types used as keys, ensure the fields participating in comparison are not modified while the key remains in the structure.

Exercise: replace the length-only comparator with "descending length, then ascending alphabetical order". Predict the positions of "ant", "dog", and "horse", then verify floor/ceiling queries under that exact order. Explain why reversing the primary criterion does not allow skipping transitivity and consistency-with-equals requirements.
