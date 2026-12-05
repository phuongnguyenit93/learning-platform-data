# Checking Disjoint Collections with Collections.disjoint

## 1. The problem: do two datasets have any common element?

In Java applications, many processing flows need to check whether two groups of data intersect:

- Does the list of registered users contain any blocked user?
- Do a role's permissions overlap with the group of forbidden permissions?
- Do two groups of labels share at least one label?
- Does a set of product codes intersect with the list of discontinued codes?

You could write nested loops manually, but the Java Collections Framework has provided the method **`Collections.disjoint(c1, c2)`** since Java 5. The method returns `true` when two collections **have no elements in common**, and `false` as soon as at least one common element exists according to the collections' element-matching rules.

Example:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> registered = Arrays.asList("an", "binh", "chi");
List<String> blocked = Arrays.asList("dung", "chi");

boolean noConflict = Collections.disjoint(registered, blocked);
System.out.println(noConflict); // false: "chi" xuất hiện ở cả hai
```

`Collections.disjoint` does not modify either collection. It is an **empty-intersection check**, suitable when you only need a conclusion on whether common elements exist or not.

In the Java 5 module, this is a Collections utility that is still maintained and used in modern Java. The lesson moves from semantics, examples, performance, and equality rules to limitations with collections having special comparators, null, and concurrent access.

Some illustrative snippets use `List.of`/`Set.of` (Java 9+) and `record` (Java 16+) for more concise code; they are not prerequisites for using `Collections.disjoint`. If compiling source for Java 5, replace collection factories with `Arrays.asList` or an appropriate mutable implementation, and replace record with a regular class having `equals/hashCode`.

## 2. Definition and API signature

Method signature:

```java
public static boolean disjoint(
        Collection<?> c1,
        Collection<?> c2)
```

Meaning:

- `c1` and `c2` are two objects implementing `Collection<?>`; they can be `List`, `Set`, `Queue`, or another collection.
- The `?` wildcard type allows passing two collections with different element types. The method only needs to check whether an element is considered common according to their membership rules.
- A result of `true` means **no elements in common**.
- A result of `false` means **at least one element in common**.
- The method does not add, remove, or sort elements of the inputs.

Mathematical model:

```text
disjoint(A, B) = true   khi A ∩ B = ∅
disjoint(A, B) = false  khi A ∩ B ≠ ∅
```

With two collections:

```text
A = {red, green, blue}
B = {black, white}

A ∩ B = ∅
Collections.disjoint(A, B) = true

A = {red, green, blue}
C = {yellow, blue}

A ∩ C = {blue}
Collections.disjoint(A, C) = false
```

**Note on the word “set”:** `Collections.disjoint` accepts `Collection`, not necessarily `Set`. Therefore inputs can contain duplicate elements such as a `List`. The boolean result only answers whether there is an intersection, not how many elements intersect, and does not remove duplicates.

## 3. Examples with Set and List

Use `Set` when the problem itself models unique elements; use `List` when preserving order or duplicate elements is needed.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<String> allowedRegions = new HashSet<>(
        Arrays.asList("north", "south", "west"));

List<String> requestedRegions = Arrays.asList(
        "east", "central", "north");

boolean disjoint =
        Collections.disjoint(allowedRegions, requestedRegions);

System.out.println(disjoint); // false: có "north"
```

If there is no common region:

```java
List<String> requested = Arrays.asList("east", "central");
boolean noOverlap = Collections.disjoint(allowedRegions, requested);

System.out.println(noOverlap); // true
```

The same method can work with different collection types. However, **performance and how equality is determined** depend on the actual implementation of each collection; subsequent sections analyze this in detail.

## 4. Distinguishing true and false results

The name `disjoint` can be tricky to remember because the method returns `true` when there is **no** intersection:

| Relationship between two collections | Result | Interpretation |
|---|---:|---|
| No common elements | `true` | Two collections are disjoint |
| At least one common element | `false` | Two collections intersect |
| Both are empty | `true` | The intersection of two empty sets is empty |
| One collection is empty | `true` | Cannot have a common element |
| Passing the same collection to both parameters | `true` when the collection is empty; otherwise `false` | A non-empty collection intersects with itself |

Example with the same collection:

```java
import java.util.Collections;
import java.util.List;

List<Integer> empty = List.of();
List<Integer> numbers = List.of(1, 2, 3);

System.out.println(Collections.disjoint(empty, empty)); // true
System.out.println(Collections.disjoint(numbers, numbers)); // false
```

`List.of` has existed since Java 9. If needing to run with Java 5, you can replace it with `Collections.emptyList()` and `Arrays.asList(...)`; the semantics of `disjoint` do not change.

A memory tip: `disjoint` means **not intersecting**. If you want to check whether there is an intersection, negate the result:

```java
boolean hasCommonElement =
        !Collections.disjoint(first, second);
```

Variable names should express the logic direction clearly to avoid writing inverted conditions by mistake.

## 5. Duplicate elements do not change the conclusion

`Collections.disjoint` does not count occurrences. As soon as **one common element** is found, the result is `false`.

```java
List<String> first = List.of("A", "A", "B", "C");
List<String> second = List.of("D", "B", "B");

System.out.println(Collections.disjoint(first, second)); // false
```

In the example above:

- `A` appears multiple times in `first` but is not in `second`.
- `B` is in both collections.
- The method neither returns how many times `B` appears nor creates an intersection collection.

If you need occurrence counts, use `Collections.frequency` for each value or design an appropriate counting structure. If you need all intersecting elements, create a result collection; `disjoint` only returns a boolean.

## 6. Basis of equality: what counts as the same element?

For collections following the ordinary Java Collections Framework contract, membership testing is based on the element's `equals` meaning. Therefore, two distinct object instances can still be treated as the same element if `equals` determines them to be equal.

```java
record UserId(String value) {}

Set<UserId> activeUsers = Set.of(new UserId("u-100"));
List<UserId> requestedUsers = List.of(new UserId("u-100"));

System.out.println(
        Collections.disjoint(activeUsers, requestedUsers)); // false
```

Calling `new UserId("u-100")` twice creates two different objects, yet `record` generates `equals` based on the `value` component. Thus they are equal by value.

For custom classes, ensure `equals` and `hashCode` follow the contract when used in `HashSet` or `HashMap`. If `hashCode` changes while the element is inside a hash collection, membership operations may fail to locate the element as expected.

```java
import java.util.Objects;

final class ProductCode {
    private final String value;

    ProductCode(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductCode code)) return false;
        return value.equals(code.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
```

This is a modern Java example using pattern matching in `instanceof`; on Java 5 you can write the traditional type check and cast. The equality principle remains the same.

The `record UserId` example above uses a record, standardized in Java 16. If needing to keep source compatible with Java 5, replace the record with a regular class implementing `equals` and `hashCode`; the `Collections.disjoint` API does not depend on records.

## 7. Complexity analysis: depends on the collection's contains

`Collections.disjoint` is a general algorithm taking two `Collection<?>`. **The API does not guarantee a fixed Big-O complexity or mandate a specific traversal strategy.** Java documentation allows implementations to iterate over one of the two collections and check membership in the other, or use an equivalent computation.

To estimate cost, consider:

- The number of elements that must be traversed.
- The complexity of `contains(Object)` on the checked collection.
- Whether the comparator/equality is expensive.
- Whether it can stop early upon finding a common element or must traverse everything.

A simple model is:

```text
Chi phí ≈ số phần tử được duyệt
         × chi phí contains trên collection còn lại
         + chi phí iterator / comparator / equality
```

Typical estimation table when using the strategy of traversing one collection and calling `contains` on the other:

| Two inputs | Typical contains cost | Estimate when there are no common elements |
|---|---|---|
| `HashSet` and `HashSet` | `O(1)` average | `O(n + m)` expected |
| `List` and `List` | `O(m)` per contains | `O(n × m)` |
| `List` and `HashSet` | `O(1)` average on hash set | `O(n + m)` expected if traversing list and looking up hash set |
| `List` and `TreeSet` | `O(log m)` | `O(n log m)` if traversing list and looking up tree set |
| `TreeSet` and `TreeSet` | `O(log m)` per contains | `O(n log m)` with element-by-element lookup strategy |

In the table, `n` and `m` are the sizes of the two collections. This is an **analytical model by strategy and implementation**, not a promise that `Collections.disjoint` always performs that exact loop count or order.

For `HashSet`, `O(1)` for `contains` is an average expectation assuming well-distributed hashes; it is not an absolute time guarantee for every dataset. For `TreeSet`, membership operations are typically `O(log n)` by tree height. For `ArrayList`, `contains` may have to scan linearly.

**Practical takeaway:** if both inputs are large lists, an empty-intersection check can be very expensive; if a hash set with proper equality can be used, membership is usually cheaper. Do not treat this Big-O table as an API contract guarantee.

## 8. Why can List/List become O(n × m)?

If an algorithm iterates over each element of `first` and calls `second.contains(element)`, each `contains` on an `ArrayList` may scan up to `m` elements.

```java
List<Integer> first = new ArrayList<>();
List<Integer> second = new ArrayList<>();

// Giả sử mỗi list chứa nhiều phần tử và không có giá trị chung.
boolean noOverlap = Collections.disjoint(first, second);
```

The case with no common elements is the one that must check everything under a simple strategy. With `n` elements in the first collection and `m` elements in the second collection, the total number of comparisons can be proportional to `n × m`.

If a common element is found early in the process, the algorithm can stop early and finish faster. However, **you should not rely on early termination to guarantee performance** if the data often does not intersect.

### 8.1. When to convert one side into a HashSet?

If checking repeatedly against a nearly fixed dataset, creating a `HashSet` once can yield significant savings:

```java
Set<String> blockedCodes = new HashSet<>(largeBlockedList);

for (List<String> requestedCodes : batches) {
    boolean conflict =
            !Collections.disjoint(blockedCodes, requestedCodes);

    if (conflict) {
        System.out.println("Batch có mã bị chặn");
    }
}
```

The initial set creation cost is typically `O(m)` expected; afterward each query can check membership at lower expected cost than scanning the list repeatedly. Overall benefit depends on the number of queries and additional memory cost.

Do not convert to a set mechanically if:

- The data is small and the check happens only once.
- Duplicates or ordering must be preserved for other business logic.
- The collection has special equality incompatible with `HashSet`.
- Elements have unstable `equals`/`hashCode`.
- The cost of building and holding the set exceeds the savings.

## 9. Collections.disjoint does not return the intersection

The method only returns a boolean. If business logic needs the **common elements**, use a separate result structure.

Example creating the intersection set without modifying inputs:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> first = Set.of("red", "green", "blue");
Set<String> second = Set.of("blue", "yellow");

Set<String> intersection = new HashSet<>(first);
intersection.retainAll(second);

System.out.println(intersection); // [blue] (thứ tự in không được bảo đảm)
```

`retainAll` retains in the destination collection those elements that appear in the passed collection. Because `intersection` is a mutable copy, the two original sets are not modified.

Distinguish:

| Need | API |
|---|---|
| Only ask whether two collections are disjoint | `Collections.disjoint(a, b)` |
| Ask whether there is at least one common element | `!Collections.disjoint(a, b)` |
| Obtain an intersection set | Copy one side then use `retainAll` |
| Remove one side's elements from the other | `removeAll` on a mutable destination collection |
| Count occurrences of an element | `Collections.frequency` or a counting structure |

If an input is a collection that does not support modification, calling `retainAll` or `removeAll` directly can throw `UnsupportedOperationException`. Copying to a mutable collection before modifying is clearer.

## 10. Comparison with the Stream API

Since Java 8, an intersection check can be expressed with Stream:

```java
boolean noOverlap =
        first.stream().noneMatch(second::contains);
```

Meaning: there is no element in `first` that `second` contains. This is a readable expression in a pipeline if Stream is already being used.

An equivalent way to check for intersection:

```java
boolean hasOverlap =
        first.stream().anyMatch(second::contains);
```

However, Stream **does not automatically make contains faster**. If `second` is an `ArrayList`, each `contains` call can still be linear; the entire pipeline can be `O(n × m)` in the worst case. If `second` is a `HashSet`, membership usually has lower expected cost.

Choose `Collections.disjoint` when the simple goal is to check whether two collections are disjoint. Choose Stream when the check is part of a larger filtering/transformation pipeline and the notation expresses the business logic clearly.

There is no need to create a Stream merely to replace a concise `Collections.disjoint` call.

## 11. Non-standard equality: SortedSet and IdentityHashMap

The Java documentation gives an important warning: if a collection uses **non-standard equality rules**, for example:

- `SortedSet` using a comparator inconsistent with `equals`.
- The key set of `IdentityHashMap` using identity comparison (`==`) instead of value equality.

then **both collections must use the same non-standard equality rule**, otherwise the result of `Collections.disjoint` is **undefined under the API contract**.

### 11.1. TreeSet using a case-insensitive comparator

```java
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

Set<String> upper = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
Set<String> lower = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

upper.add("JAVA");
lower.add("java");

System.out.println(Collections.disjoint(upper, lower)); // false
```

Both `TreeSet` instances use the same case-insensitive comparator, so `"JAVA"` and `"java"` are considered duplicates under their membership rules, even though `String.equals` returns `false`.

If you combine a `TreeSet` like this with a `HashSet` using regular equality, **do not rely on the result** of `Collections.disjoint`; Javadoc specifies that the result is undefined when two collections use different non-standard equality tests.

### 11.2. IdentityHashMap uses identity instead of equals

`IdentityHashMap` is a specialized map that compares keys by identity. Its key set therefore has semantics different from a regular `HashSet`.

```java
import java.util.IdentityHashMap;
import java.util.Set;

IdentityHashMap<String, Integer> identityMap = new IdentityHashMap<>();
String first = new String("java");
String second = new String("java");

identityMap.put(first, 1);

Set<String> identityKeys = identityMap.keySet();

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
System.out.println(identityKeys.contains(second)); // false
```

If business logic requires identity-based comparison, ensure both inputs to `disjoint` have matching semantics as required by the documentation. Do not mix an identity key set with an `equals`-based collection and expect a consistent intersection check.

## 12. Null elements and invalid elements

Neither collection parameter may be `null`:

```java
Collections.disjoint(null, List.of("A")); // NullPointerException
```

For **null elements inside a collection**, behavior also depends on whether the other collection allows checking null. The API documentation permits `NullPointerException` when one collection contains null yet the other collection does not consider null a valid element.

Similarly, if a collection has element type restrictions, checking an incompatible element may cause `ClassCastException` according to that collection's specification.

For example, some modern factory collections do not accept null:

```java
Set<String> strict = Set.of("A", "B");
// strict.contains(null) có thể ném NullPointerException.
```

Because `Collections.disjoint` is allowed to choose the direction of traversal and containment checking, do not assume a null element will always simply make the result `true` or `false`.

**Safe approach:** normalize inputs according to the business contract before comparing; clearly specify whether null is valid and ensure both collections accept the elements to be checked.

## 13. Collections.disjoint does not create a concurrent snapshot

`Collections.disjoint` is a read operation over two collections. It does not lock the two inputs, does not create a consistent snapshot, and does not make collections thread-safe.

If one thread modifies a collection while another thread is running `disjoint`, the result may not reflect a single logical point in time; some implementations may detect the modification and throw `ConcurrentModificationException`, while concurrent collections have their own semantics.

For synchronized wrappers, iterator traversal must follow the wrapper's synchronization instructions. If business logic requires a result corresponding to **the same state at one point in time**, protect both sources with a shared locking mechanism or create a consistent snapshot before checking.

Do not interpret `Collections.disjoint` as an atomic operation merely because it returns a boolean.

## 14. Practical application: checking conflicting permissions

An example in an authorization system: a role is granted a set of permissions, and a set of permissions is forbidden by policy. If there is at least one forbidden permission, reject the configuration.

```java
import java.util.Set;
import java.util.Collections;

Set<String> grantedPermissions = Set.of(
        "REPORT_READ",
        "USER_VIEW",
        "BILLING_EXPORT");

Set<String> forbiddenPermissions = Set.of(
        "ROOT_ADMIN",
        "BILLING_EXPORT");

boolean valid =
        Collections.disjoint(
                grantedPermissions,
                forbiddenPermissions);

if (!valid) {
    throw new IllegalArgumentException(
            "Role contains a forbidden permission");
}
```

Interpretation:

- `true`: no forbidden permissions in the granted list.
- `false`: at least one forbidden permission.

In real systems, permissions should be modeled as enums or domain types if the catalog is controlled at compile time. `Set<String>` here keeps the example concise; normalize permission codes and avoid unchecked free-form string comparisons.

## 15. Practical application: detecting overlapping resource groups

Suppose two tasks are scheduled to run in parallel, each using a set of resources. If there is a shared resource, they may conflict.

```java
import java.util.Collections;
import java.util.Set;

Set<String> taskAResources = Set.of("db:orders", "cache:users");
Set<String> taskBResources = Set.of("db:billing", "queue:email");

if (Collections.disjoint(taskAResources, taskBResources)) {
    System.out.println("No shared resource");
} else {
    System.out.println("Potential resource conflict");
}
```

This example only checks whether **resources have overlapping names**. It does not by itself guarantee the two tasks are safe to run in parallel: there are also access permissions, dependency relationships, locks, transactions, and data dependency side effects.

If each resource has multiple attributes, define equality strictly according to resource identity. If only short names are compared while two resources belong to different tenants, the result may not reflect business logic accurately.

## 16. Choosing data structures for repeated queries

Suppose a system checks thousands of batches, each containing a list of codes, against a set of blocked codes that rarely changes.

**Direct approach:**

```java
for (List<String> batch : batches) {
    if (!Collections.disjoint(batch, blockedCodes)) {
        reject(batch);
    }
}
```

If `blockedCodes` is a large list, every membership check can be expensive.

**Indexed preparation approach:**

```java
Set<String> blockedIndex = new HashSet<>(blockedCodes);

for (List<String> batch : batches) {
    if (!Collections.disjoint(batch, blockedIndex)) {
        reject(batch);
    }
}
```

Building a `HashSet` adds `O(m)` expected memory, in return for which many queries can reduce membership cost. If there are `q` batches, overall cost can shift from a repeated scanning model around `O(q × n × m)` with list/list to an indexing model of `O(m)` followed by queries around `O(q × n)` expected with a hash set, assuming the set's `contains` operates in `O(1)` average time and there are no special equality restrictions.

This is a comparison model, not a real-time guarantee. Measure actual data, query count, common-element ratio, and index construction cost before optimizing.

## 17. When should Collections.disjoint not be used?

Not every collection comparison fits this method:

| Requirement | Why not use disjoint alone? | Appropriate direction |
|---|---|---|
| Need to know the specific common elements | Result is only boolean | Build intersection using a copy + `retainAll` |
| Need to count common elements | Method does not return count | Traverse/count or use a frequency structure |
| Need to compare by a key other than `equals` | Standard equality may not match business logic | Build sets of normalized keys |
| Need repeated lookups with large collections | `contains` can be expensive | Use an appropriate `HashSet`/`Map` index |
| Need comparison at a concurrent snapshot | Method does not lock both collections | Synchronize or create a consistent snapshot |
| Two collections use different special equality | Result may be undefined per API | Normalize semantics or use custom domain algorithm |

Example comparing by normalized ID instead of the entire object:

```java
Set<String> idsA = usersA.stream()
        .map(User::id)
        .collect(java.util.stream.Collectors.toSet());

Set<String> idsB = usersB.stream()
        .map(User::id)
        .collect(java.util.stream.Collectors.toSet());

boolean noSharedUser =
        Collections.disjoint(idsA, idsB);
```

Here the intersection logic is based on `User.id` rather than `User.equals`. This clarifies the equality contract by projecting onto a stable key before comparing.

## 18. Common mistakes

1. **Reading the boolean backwards:** `true` means no intersection; `false` means there is an intersection. Name variables `hasCommon` and negate properly.
2. **Thinking the method only accepts Set:** the signature takes `Collection<?>`, so lists, queues, and other collections can also be passed.
3. **Expecting to retrieve the intersecting elements:** the API only returns a boolean, not a result collection.
4. **Claiming it is always O(n) or O(n × m):** complexity depends on implementation, iterators, and `contains`; the API does not promise a specific algorithm.
5. **Forgetting comparator semantics:** a `TreeSet` with a comparator inconsistent with `equals` can make equality differ from ordinary collections.
6. **Mixing an IdentityHashMap key set with a HashSet:** the two sides use different equality rules; the `disjoint` result is undefined by contract.
7. **Assuming null is always supported:** a collection might reject null even during membership queries.
8. **Modifying collections concurrently:** the method does not create a snapshot or synchronize automatically.
9. **Using List when many membership queries are needed:** if data is large and stable, consider building a hash index once.
10. **Using `removeAll` instead of checking disjointness:** `removeAll` can modify the destination collection; `disjoint` only reads and returns a boolean.

## 19. Applied exercises

**Context:** A learning platform has groups of learners and groups of course codes. The system needs to check whether two enrollment lists have overlapping courses or learners.

### Exercise A — Basic check

1. Create two `List<String>`, one containing `"JAVA"` and one not containing that code.
2. Call `Collections.disjoint` and explain the boolean value.
3. Add `"JAVA"` to the second list and run again.
4. Test with two empty lists, one empty list, and passing the same list for both parameters.

### Exercise B — Value-based equality

1. Create a `StudentId` class with a `value` field and proper `equals/hashCode` implementations.
2. Create two separate `StudentId` objects with the same value.
3. Put each object into a different set and check `disjoint`.
4. Remove the `equals/hashCode` overrides and explain why the result can change.

### Exercise C — Complexity

1. Create two large `ArrayList` instances with no common elements; estimate the number of comparisons using the `O(n × m)` model.
2. Create a `HashSet` from one side and recheck.
3. Explain the set construction cost, memory cost, and benefit when querying repeatedly.
4. State why one cannot assert that the API always uses the smaller collection for iteration.

### Exercise D — Special comparator

1. Create two `TreeSet<String>` instances using `String.CASE_INSENSITIVE_ORDER`.
2. Add `"JAVA"` to the first set and `"java"` to the second set.
3. Check the `disjoint` result.
4. Try combining one of these `TreeSet` instances with a regular `HashSet`; explain the warning in Javadoc about differing equality semantics.

### Exercise E — Obtaining the intersection

Write a method returning a `Set<String>` containing the common codes without modifying the inputs. Compare using `Collections.disjoint` with copying and calling `retainAll`.

**Completion criteria:** accurately understand the boolean meaning, collection equality, impact of `contains` on complexity, distinguish empty-intersection checking from obtaining the intersection, and recognize collections with non-standard equality.

## 20. Key takeaways

- `Collections.disjoint(c1, c2)` returns `true` when two collections **have no common elements**, and `false` if at least one common element is found.
- The method takes `Collection<?>` so inputs are not required to be `Set` or have the same generic type.
- It does not modify collections, does not count common elements, and does not return an intersection.
- Performance depends on how the implementation iterates and the cost of `contains`; `HashSet` typically provides `O(1)` expected membership, `ArrayList` is `O(n)`, and `TreeSet` is `O(log n)`.
- The Java API **does not guarantee a fixed algorithm or Big-O** for `disjoint`; treat complexity as an estimate based on data structures and implementation.
- If one side uses non-standard equality (for example `TreeSet` with a comparator incompatible with `equals`, or the key set of `IdentityHashMap`), both collections must use the same equality semantics; if they differ, the result is undefined.
- Watch out for null, invalid elements, and concurrent modifications; `disjoint` does not provide snapshots or synchronization itself.
- When common elements are needed, create a result collection; when querying repeatedly many times, consider building an appropriate index.

### Standard references

- [Java SE API — Collections.disjoint](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#disjoint(java.util.Collection,java.util.Collection))
- [Java SE API — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html)
- [Java SE API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html)
- [Java SE API — HashSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashSet.html)
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Java SE API — IdentityHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IdentityHashMap.html)
