# Counting Equal Elements with Collections.frequency

## 1. Counting elements by equality meaning

When processing data in Java, a collection can contain multiple elements representing the same logical value. For example, a list of product codes might hold multiple distinct objects with the same code; a list of labels might repeat the same string; a result set might need to know how many times a status appears.

`Collections.frequency(collection, target)` is the standard utility of `java.util.Collections` for **counting the number of elements in a collection considered equal to the target object according to `equals`**. The method iterates through the collection and counts each matching element. It does not require the collection to be a `List`, nor does it use the sort order of a `Comparator` to decide which elements are counted.

This API was introduced in Java 5 and still applies in modern Java. In the `JAVA_VERSION_JAVA5` module, the lesson connects `Collections` with the `equals/hashCode` contract, collection implementations, performance, and easily confused cases between “same value”, “same object”, and “standing at the same position in sort order”.

After this lesson, you will be able to:

- Correctly use the signature `Collections.frequency(Collection<?> c, Object o)`.
- Accurately explain how `equals` determines which elements are counted.
- Count `null` elements as well and understand the limits imposed by each collection.
- Distinguish the result of `frequency` from `contains`, `Set`, `Comparator`, and stream operations.
- Estimate complexity and choose an appropriate counting approach when there are many queries.
- Avoid errors caused by contract-breaking `equals`, mutable elements, or concurrently modified collections.

## 2. Syntax and basic behavior

API signature:

~~~java
public static int frequency(Collection<?> c, Object o)
~~~

- `c` is the collection to traverse.
- `o` is the object to count.
- The result is the number of elements in `c` considered equal to `o` according to `equals`.
- The method returns `int`; it does not modify the collection and does not reorder elements.

Example with strings:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class FrequencyStringsDemo {
    public static void main(String[] args) {
        List<String> languages =
                Arrays.asList("Java", "Kotlin", "Java", "Go", "Java");

        int javaCount = Collections.frequency(languages, "Java");
        int goCount = Collections.frequency(languages, "Go");
        int rustCount = Collections.frequency(languages, "Rust");

        System.out.println(javaCount); // 3
        System.out.println(goCount);   // 1
        System.out.println(rustCount); // 0
    }
}
~~~

The method only counts elements equal to the target object. It does not return positions, does not remove elements, and does not merge duplicates.

| Collection | Target object | Result |
| --- | --- | ---: |
| `["Java", "Go", "Java"]` | `"Java"` | 2 |
| `["Java", "Go", "Java"]` | `"Go"` | 1 |
| `["Java", "Go", "Java"]` | `"Rust"` | 0 |
| `[]` | Any value | 0 |

The parameter order to remember is **collection first, object to count second**: `Collections.frequency(languages, "Java")`. This is a static method, so it is not called as `languages.frequency("Java")`.

## 3. `equals` is the deciding criterion

In behavior, the method counts each element `e` according to logic equivalent to:

~~~java
target == null ? element == null : target.equals(element)
~~~

If the target object is non-`null`, the target object's `equals` is used to compare against each element. If the target object is `null`, only `null` elements are counted.

Therefore, the result is not based on:

- Same memory reference (`==`).
- Same position in a list.
- Same result from any comparator.
- Same `hashCode()`.
- Same display string from `toString()`.

### 3.1. Different objects that are equal by value

For a custom class, if you want two distinct object instances with the same code to be counted as equal, implement value-based `equals`:

~~~java
import java.util.Objects;

final class ProductCode {
    private final String value;

    ProductCode(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductCode)) {
            return false;
        }
        ProductCode that = (ProductCode) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

Using this class to count:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class FrequencyObjectDemo {
    public static void main(String[] args) {
        List<ProductCode> codes = new ArrayList<>();
        codes.add(new ProductCode("P-100"));
        codes.add(new ProductCode("P-200"));
        codes.add(new ProductCode("P-100"));

        ProductCode search = new ProductCode("P-100");

        System.out.println(codes.get(0) == search); // false
        System.out.println(codes.get(0).equals(search)); // true
        System.out.println(Collections.frequency(codes, search)); // 2
    }
}
~~~

The two `ProductCode("P-100")` objects are not the same instance, yet `equals` indicates they represent the same code. Therefore both are counted.

### 3.2. What if `equals` is not overridden?

Every Java class inherits `Object.equals`. By default, this method compares object identity (equivalent to checking the same reference). If the `ProductCode` class does not override `equals`, two separately created objects with the same `value` will not be considered equal.

In that case, `Collections.frequency(codes, new ProductCode("P-100"))` may return `0` even though the collection contains objects with the exact same `value` field. This is not a bug in `frequency`; the collection is obeying the `equals` contract provided by the class.

### 3.3. Why is `hashCode` still needed?

`Collections.frequency` iterates through the collection and compares using `equals`; it **does not use `hashCode` for counting**. However, if a class defines equality by value, it must still adhere to the general contract:

> If two objects are equal according to `equals`, they must have the same `hashCode`.

This is required for `HashSet`, `HashMap`, and hash-based structures. Implementing `equals` while ignoring `hashCode` can cause other APIs to mishandle objects, even if a single `frequency` call on a `List` produces the expected result.

A proper `equals` implementation must also be reflexive, symmetric, transitive, consistent, and return `false` when compared to `null`. If this contract is broken, counting results can depend on comparison direction and become unreliable.

## 4. Counting `null` elements

`Collections.frequency` supports a `null` target object. When calling:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> values = Arrays.asList("A", null, "B", null, "A");

int nullCount = Collections.frequency(values, null); // 2
int aCount = Collections.frequency(values, "A");     // 2
~~~

The method counts `null` elements in the collection without calling `equals` on `null`.

However, the ability to **store `null`** depends on the collection:

| Collection | Allows adding `null`? | Consequence when counting |
| --- | --- | --- |
| `ArrayList` | Yes | Can count `null` elements |
| `LinkedList` | Yes | Can count `null` elements |
| `HashSet` | Allows one `null` | Result at most 1 if a null element exists |
| Natural `TreeSet` with types not supporting null | Usually rejects `null` | Cannot add null under ordinary natural ordering |
| `List.of(...)` | Does not allow `null` | Creating a list with null throws `NullPointerException` |

Do not confuse `Collections.frequency(collection, null)` with the collection necessarily being able to hold null. A null target object is supported; the collection still follows its own rules.

If the collection itself is passed as `null`, the method cannot iterate and will throw `NullPointerException`. In application APIs, clearly specify whether the input collection must be non-null.

## 5. Duplicate elements in List, Set, and other collections

`frequency` applies to the `Collection` interface, so it can be used with many implementations. But the number of counted elements depends on **the elements actually retained by the collection**.

### 5.1. A List can contain multiple equal elements

~~~java
List<String> names = Arrays.asList("An", "Bình", "An", "An");
int count = Collections.frequency(names, "An"); // 3
~~~

`List` allows repeated elements, so the result can be greater than 1. `frequency` iterates over every occurrence and adds each matching element.

### 5.2. A Set already deduplicates according to its contract

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

Set<String> roles = new HashSet<>(Arrays.asList(
        "ADMIN", "USER", "ADMIN"));

int count = Collections.frequency(roles, "ADMIN"); // 1
~~~

`HashSet` does not store multiple elements equal under `equals`/`hashCode`. Therefore, a value can appear at most once in a valid set under the `Set` contract. If the goal is only to know presence or absence, `roles.contains("ADMIN")` expresses intent more clearly and is usually more efficient than scanning with `frequency`.

### 5.3. A Comparator may not be equivalent to `equals`

A subtle situation arises with `SortedSet` or `TreeSet`: the sorted structure uses `compareTo`/`Comparator.compare` to determine whether two elements occupy the same ordering position. `Collections.frequency` still counts according to `equals`.

Example with `BigDecimal`:

~~~java
import java.math.BigDecimal;
import java.util.Collections;
import java.util.TreeSet;

TreeSet<BigDecimal> amounts = new TreeSet<>();
amounts.add(new BigDecimal("1.0"));

boolean contains = amounts.contains(new BigDecimal("1.00")); // true
int frequency = Collections.frequency(
        amounts, new BigDecimal("1.00"));                    // 0
~~~

`BigDecimal.compareTo` treats `1.0` and `1.00` as having the same numeric value, so `TreeSet` considers them equivalent in ordering and does not add a second element. However, `BigDecimal.equals` also checks scale, so `new BigDecimal("1.00").equals(new BigDecimal("1.0"))` is `false`. When `frequency` inspects the stored `1.0` element, it uses `equals` against the target object and returns 0.

This is an example of a comparator **inconsistent with equals**. The `TreeSet` documentation recommends that ordering be consistent with `equals` if the set is to fully obey the general `Set` contract. When encountering a collection ordered by a custom comparator, know the exact criterion each API uses; do not deduce `frequency` results from `contains`.

## 6. How does `frequency` differ from `contains` and streams?

The three approaches below solve different needs:

| API | Result | Purpose |
| --- | --- | --- |
| `Collections.frequency(c, o)` | Occurrence count of type `int` | Count all elements equal to `o` according to `equals` |
| `c.contains(o)` | `boolean` | Check whether at least one matching element exists |
| `c.stream().filter(...).count()` | Count of type `long` | Count according to a custom predicate |

Example:

~~~java
List<String> states = List.of("READY", "RUNNING", "READY");

boolean exists = states.contains("READY"); // true
int count = Collections.frequency(states, "READY"); // 2

long longCount = states.stream()
        .filter("READY"::equals)
        .count(); // 2
~~~

Use `contains` when only a yes/no answer is needed; use `frequency` when you want the count by `equals`; use a stream when the counting criterion is more complex, such as counting strings case-insensitively or objects satisfying multiple conditions.

For a potentially null target object, the predicate should handle it explicitly:

~~~java
long countIncludingNull = states.stream()
        .filter(value -> java.util.Objects.equals(null, value))
        .count();
~~~

Stream `count()` returns `long`, whereas `frequency` returns `int`. For a regular collection, the number of elements is also represented via `size()` of type `int`; if very large data streams or non-collection sources need processing, the stream API may be more appropriate.

## 7. Complexity and when to use it

`Collections.frequency` must traverse elements to find the occurrence count, so its typical time complexity is **`O(n)`**, where `n` is the number of elements traversed. It uses negligible auxiliary memory, essentially **`O(1)`** aside from the iterator and collection details.

| Need | Appropriate approach |
| --- | --- |
| Counting one value in a moderately sized collection | `Collections.frequency` |
| Only checking whether it exists | `contains` |
| Counting by a custom condition | `stream().filter(...).count()` |
| Counting many distinct values on the same data | Build a frequency table using `Map<E, Long>` or an appropriate collector |
| Counting in large/continuously flowing data | Process in batches/streaming and store counters by key |

Do not call `Collections.frequency` repeatedly for thousands of distinct values on the same large collection if you can traverse once to build a frequency table. Example:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> events = List.of("LOGIN", "READ", "LOGIN", "WRITE", "READ", "LOGIN");
Map<String, Long> counts = new HashMap<>();

for (String event : events) {
    counts.merge(event, 1L, Long::sum);
}

System.out.println(counts.get("LOGIN")); // 3
System.out.println(counts.get("READ"));  // 2
~~~

This approach traverses the data once in `O(n)` average time, and then looks up each count in `O(1)` average time with `HashMap` when hashes are well distributed. In return, it requires memory for the distinct values. `Map` also relies on the key's `equals`/`hashCode`; with mutable keys or faulty equality implementations, the frequency table will be unreliable.

If only one or a few values need to be counted, `frequency` is simpler and more readable. Choose according to actual scale and query volume, without optimizing prematurely.

## 8. Collection views and wrappers: which data is counted?

The parameter of `frequency` is a `Collection`, so you can pass views provided by collections or maps:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, String> owners = new HashMap<>();
owners.put("service-a", "team-x");
owners.put("service-b", "team-y");
owners.put("service-c", "team-x");

int teamXCount = Collections.frequency(owners.values(), "team-x"); // 2
int keyCount = Collections.frequency(owners.keySet(), "service-a"); // 1
~~~

`Map.values()` is a collection view of the values; multiple keys can map to the same value so the count can be greater than 1. `Map.keySet()` is a view of the keys, where each key appears only once per the map contract.

Some other collection views:

- `list.subList(from, to)` allows counting within a slice of a list, rather than the entire list.
- `Collections.unmodifiableCollection(c)` gives an unmodifiable view; `frequency` can still read and count.
- `Collections.synchronizedCollection(c)` provides a synchronized wrapper for individual operations, yet iteration must follow the wrapper's synchronization guidelines.

Example counting in a synchronized collection:

~~~java
List<String> synchronizedNames =
        Collections.synchronizedList(new java.util.ArrayList<>());

synchronized (synchronizedNames) {
    int count = Collections.frequency(synchronizedNames, "alice");
    System.out.println(count);
}
~~~

You must hold the lock on the wrapper itself throughout the traversal. Calling `frequency` alone without external synchronization does not turn a multi-step traversal into an atomic operation.

## 9. Mutable objects and modifying the collection while counting

`frequency` compares `equals` state at the moment each element is visited. If fields participating in `equals` change while counting, the result may no longer represent a single logical state.

For example, a `CustomerKey` object has `equals` based on a `code` field. If the code is modified between two comparisons, the same collection can produce different results even though no elements were added or removed. Therefore:

- Prefer immutable objects for keys or values used in collections.
- Do not modify an element's equality fields while traversing/counting.
- For hash-based or ordered collections, changing fields participating in `hashCode`/`compareTo` while the element is inside can also break other operations.
- Do not rely on the `frequency` result as a transactional snapshot if data can change concurrently.

### 9.1. Non-thread-safe collections

`ArrayList` and `HashSet` do not support arbitrary concurrent structural modifications. If another thread adds or removes elements while `frequency` is iterating, `ConcurrentModificationException` or unexpected behavior may occur. Fail-fast is only a best-effort detection mechanism, not a synchronization lock.

Use a shared lock or an appropriate concurrent structure if reading during writes is needed. For `Collections.synchronizedList`, synchronize externally around the entire iteration as shown in the previous section.

### 9.2. Concurrent collections do not promise an atomic snapshot

For concurrent collections, iterators can have weakly consistent or snapshot semantics depending on the implementation. `Collections.frequency` simply iterates via the provided iterator; it adds no snapshot guarantee or whole-collection lock. For example, the `ConcurrentHashMap.values()` view has a weakly consistent iterator: the result may reflect partial modifications occurring during traversal.

If business logic requires an exact count at a fixed point in time, a snapshot mechanism, locking, or synchronization protocol appropriate to the data source is required. Do not treat a `frequency` call as a point-in-time consistent read just because the collection supports concurrency.

## 10. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `frequency` compares using `==` | It counts according to `equals`, with the `null` case handled separately |
| Two objects with the same data fields are guaranteed to be counted together | Only if the class's `equals` defines them as equal |
| `hashCode` determines the count | `frequency` does not use hashes to count; `hashCode` still needs to be consistent with `equals` for hash collections |
| If a Comparator returns `0`, `frequency` also treats them as equal | No; `frequency` uses `equals`, not the comparator |
| A `Set` can always return a frequency greater than 1 | A valid Set does not retain multiple equal elements under its contract |
| `contains` and `frequency` are equivalent | One returns a boolean, the other counts all elements |
| A PriorityQueue iterator is in priority order | The iterator does not guarantee priority order; `frequency` only counts so no ordering assumption is needed |
| `frequency` is as fast as `HashSet.contains` | `frequency` must traverse the whole collection, typically `O(n)` |
| Elements can be modified freely while counting | Mutable equality can cause inconsistent results; collection structure can also be affected |
| Using a concurrent collection guarantees the result is always a snapshot | Concurrent iterators have their own semantics; `frequency` does not create an atomic snapshot |

## 11. Practice exercise

A permission management system uses a list:

~~~java
List<String> permissions = Arrays.asList(
        "READ", "WRITE", "READ", "ADMIN", null, "READ", null);
~~~

Predict the results:

1. `Collections.frequency(permissions, "READ")`
2. `Collections.frequency(permissions, "ADMIN")`
3. `Collections.frequency(permissions, "DELETE")`
4. `Collections.frequency(permissions, null)`

Next, consider the `ProductCode` class in section 3.1. Create two objects `p1` and `p2` with the same value, and put both into an `ArrayList`. Count using a third object `p3` with the same value. Then try removing `equals` and `hashCode` to observe the difference.

### Guided answers

- `READ` appears 3 times.
- `ADMIN` appears 1 time.
- `DELETE` does not appear so the result is 0.
- `null` appears 2 times.
- With `ProductCode` implementing value-based `equals`, the third object still counts both elements even without the same reference.
- When `equals` is removed, default `Object.equals` compares identity; the third object is not equal to the two stored instances so the result is 0. When using `HashSet`/`HashMap`, omitting or misimplementing `hashCode` also causes issues for hash-based structures.

## 12. Checklist for project use

Before using `Collections.frequency`, determine:

1. **Which collection needs counting?** The entire collection, a subList, a map view, or a wrapper?
2. **How is the target object compared?** Check the class's `equals` and the comparison direction on the target object.
3. **Are there null elements?** Does the collection allow null, and what meaning does null carry?
4. **Does the collection have duplicate elements?** A List can have many; a Set typically has only one per its equality contract.
5. **Does the Comparator differ from equals?** Especially with SortedSet/TreeSet and types like BigDecimal.
6. **Do you only need presence/absence or a count?** Use `contains` if only a boolean is needed.
7. **Are there many counting queries?** Consider building a frequency table once with a Map.
8. **Does data change concurrently?** Choose appropriate locking or snapshots; do not assume frequency is atomic.
9. **Do objects have mutable equality?** Prefer immutable keys and obey equals/hashCode.
10. **Is a count type larger than int required?** `frequency` returns int; consider data streams and type `long` when the contract requires it.

`Collections.frequency` is a small API that expresses intent clearly: counting all elements equal to a target object according to `equals`. When you properly understand the equality contract, how collections store elements, comparator limitations, and linear traversal cost, you can use it safely for statistics and data verification problems in modern Java.
