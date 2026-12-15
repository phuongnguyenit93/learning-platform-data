# TreeSet, TreeMap, Comparable, and Comparator in Java 27

In **Java 27**, when you need to store a set of **unique and always ordered** values, you can use `TreeSet`. When you need a **key → value** mapping and want to iterate keys in order, you can use `TreeMap`. Both rely on an **ordering comparison** rule provided by:

- `Comparable<T>`: the data type defines its own **natural ordering**.
- `Comparator<T>`: an external object/function defines a **custom ordering**.

Crucially, these structures do not use comparison only to display elements in order. **A comparison result of `0` also decides whether two elements/keys are considered duplicates.** Therefore, a flawed ordering design can cause `TreeSet` to drop an element, or `TreeMap` to replace a value under a key that the developer considered distinct.

This lesson belongs to the **Modern Collections** chapter and uses only current, stable Java Collections Framework APIs in Java SE 27.

## 1. Big picture

### 1.1. What is `TreeSet`?

`TreeSet<E>` is an implementation of `NavigableSet<E>` with the following characteristics:

- Stores a **set of unique elements according to comparison rules**.
- Iterates in **ascending order** of the comparison rule, not insertion order.
- Supports nearest-element queries such as the greatest element less than or least element greater than a threshold.
- Supports retrieving a **range view**, such as codes from "B" up to (before) "M".
- Basic operations `add`, `remove`, and `contains` have a guaranteed cost of `O(log n)`.

```java
import java.util.TreeSet;

var numbers = new TreeSet<Integer>();
numbers.add(30);
numbers.add(10);
numbers.add(20);
numbers.add(10);

System.out.println(numbers); // [10, 20, 30]
```

Adding `10` a second time does not increase the set's size; elements are iterated in ascending order regardless of `add` order.

### 1.2. What is `TreeMap`?

`TreeMap<K,V>` is an implementation of `NavigableMap<K,V>` with the following characteristics:

- Each **key** maps to one value; keys are organized in comparison order.
- When iterating `entrySet()` or `keySet()`, keys appear in ascending order.
- Supports querying keys or entries near a threshold, retrieving key ranges, and reverse iteration.
- Basic operations `containsKey`, `get`, `put`, and `remove` have a guaranteed cost of `O(log n)`.
- The **values** do not need to implement `Comparable`; only the keys need a suitable ordering.

```java
import java.util.TreeMap;

var prices = new TreeMap<String, Integer>();
prices.put("orange", 25);
prices.put("apple", 15);
prices.put("banana", 20);

System.out.println(prices); // {apple=15, banana=20, orange=25}
```

Under `String`'s natural ordering, keys are sorted lexicographically by UTF-16 code units. This is not automatically a natural-language collation suitable for every user or every locale.

### 1.3. Quick comparison with common collections

| Structure | Stored Data | Iteration Order | Typical Lookup/Insert/Remove |
| --- | --- | --- | --- |
| `HashSet` | Unique elements by `equals`/`hashCode` | No order guaranteed | Near `O(1)` average with good hash distribution |
| `TreeSet` | Unique elements by comparison | **Ascending** by comparison order | `O(log n)` |
| `HashMap` | Key → value, based on `equals`/`hashCode` | No key order guaranteed | Near `O(1)` average with good hashing |
| `TreeMap` | Key → value, based on comparison | **Ascending** by key order | `O(log n)` |
| `LinkedHashMap` | Key → value | Can maintain insertion/access order as configured | Typically near `O(1)` for basic ops |

**Choose a tree structure only when you genuinely need ordering or range/neighbor queries.** If you only need unordered key lookup, `HashMap` is usually more appropriate.

## 2. How ordering is determined: natural or supplied by `Comparator`

When creating a `TreeSet` or `TreeMap`, there are two main approaches:

1. **Do not pass a comparator to the constructor:** uses *natural ordering* from `Comparable.compareTo`.
2. **Pass a `Comparator`:** uses `Comparator.compare` to determine order.

```java
import java.util.Comparator;
import java.util.TreeSet;

TreeSet<Integer> ascending = new TreeSet<>();
TreeSet<Integer> descending =
        new TreeSet<>(Comparator.reverseOrder());

ascending.addAll(java.util.List.of(3, 1, 2));
descending.addAll(java.util.List.of(3, 1, 2));

System.out.println(ascending);  // [1, 2, 3]
System.out.println(descending); // [3, 2, 1]
```

Comparison order simultaneously affects **data traversal, neighbor lookups, range boundaries, and whether two keys/elements are considered equivalent**.

A comparator can reverse the order without changing uniqueness; however, a comparator that compares only a single attribute might **merge** objects that the application intended to keep separate. This is a design risk to evaluate upfront.

## 3. `Comparable<T>` — natural ordering defined by the class itself

The `java.lang.Comparable<T>` interface has one method:

```java
int compareTo(T other);
```

Meaning of the return value:

| `a.compareTo(b)` | Interpretation |
| --- | --- |
| Less than `0` | `a` comes **before** `b` |
| Equal to `0` | `a` and `b` are **order-equivalent** |
| Greater than `0` | `a` comes **after** `b` |

You do not have to return exact `-1`, `0`, or `1`. The contract cares about the **sign** of the result, not its magnitude.

### 3.1. Example: immutable key ordered by two fields

Suppose a product key is identified by a category and a code within that category. It can be modeled as an immutable `record`:

```java
import java.util.Objects;

record ProductKey(String category, String code)
        implements Comparable<ProductKey> {

    ProductKey {
        Objects.requireNonNull(category, "category");
        Objects.requireNonNull(code, "code");
    }

    @Override
    public int compareTo(ProductKey other) {
        int byCategory = category.compareTo(other.category());
        if (byCategory != 0) {
            return byCategory;
        }
        return code.compareTo(other.code());
    }
}
```

This defines an ascending order by `category`; when categories match, it compares `code`. For two records, `equals` is generated from **both components**. `compareTo` also returns `0` if and only if both components are equal, so the ordering is consistent with `equals`.

Usage:

```java
var keys = new java.util.TreeSet<ProductKey>();
keys.add(new ProductKey("book", "B02"));
keys.add(new ProductKey("pen", "P01"));
keys.add(new ProductKey("book", "B01"));

for (ProductKey key : keys) {
    System.out.println(key.category() + "/" + key.code());
}
```

Output:

```text
book/B01
book/B02
pen/P01
```

### 3.2. The `compareTo` contract

A valid `Comparable` implementation must satisfy key properties:

- **Sign antisymmetry:** the sign of `x.compareTo(y)` must be the opposite of the sign of `y.compareTo(x)`.
- **Transitivity:** if `x > y` and `y > z`, then `x > z` under the chosen rule.
- **Consistent equivalence classes:** if `x.compareTo(y) == 0`, then for all `z`, `x.compareTo(z)` must have the same sign as `y.compareTo(z)`.
- Comparison must be stable with respect to the state being compared; it must not depend arbitrarily on time, invocation count, or global variables.

The API documentation **strongly recommends** that `x.compareTo(y) == 0` aligns with `x.equals(y)`, although that is not an absolute requirement of `Comparable`. When they differ, pay special attention when using `TreeSet` or `TreeMap`.

**Do not write integer comparisons using subtraction**:

```java
// Bug-prone due to overflow:
// return this.priority - other.priority;
```

Two `int` values near opposite extremes can cause subtraction to overflow and flip the sign. Use:

```java
return Integer.compare(this.priority, other.priority);
```

For `long` use `Long.compare`; for `double` use `Double.compare` when you want semantics matching the wrapper class, including `NaN` and signed zeros.

### 3.3. When should a class implement `Comparable`?

Use it when the type has a single **natural, stable, universally agreed-upon** ordering in the domain, for example:

- Identifiers with a clear ordering rule.
- Date/time values from types like `LocalDate`.
- Integers and strings with natural ordering as defined by their APIs.

If an application needs multiple equally reasonable orderings—sorting by name, score, creation date, or priority—do not cram all cases into one `compareTo`; use separate `Comparator`s.

## 4. `Comparator<T>` — declaring ordering outside the data type

`java.util.Comparator<T>` is a functional interface with the primary method:

```java
int compare(T first, T second);
```

You can create comparators using lambdas, method references, or helper factory methods:

```java
import java.util.Comparator;

record Ticket(String id, int priority) {}

Comparator<Ticket> byPriority =
        Comparator.comparingInt(Ticket::priority);

Comparator<Ticket> byId =
        Comparator.comparing(Ticket::id);
```

`comparingInt` avoids boxing just to extract an `int` sort key. Other current methods include `comparingLong`, `comparingDouble`, `comparing`, `thenComparing`, and `reversed`.

### 4.1. Adding secondary criteria with `thenComparing`

Suppose two tickets can share the same `priority` yet have different `id`s. If you use `Comparator.comparingInt(Ticket::priority)` in a `TreeSet`, two tickets with the same priority will be treated as duplicates. To keep them distinct, add `id` as a tie-breaker:

```java
Comparator<Ticket> byPriorityThenId =
        Comparator.comparingInt(Ticket::priority)
                  .thenComparing(Ticket::id);
```

Comparison proceeds in order:

1. Compare `priority`.
2. If equal, compare `id`.
3. Return `0` only if both criteria are equal.

For `record Ticket(String id, int priority)` assuming non-`null` `id`, this comparator is consistent with the record's generated `equals`. If `id` can be `null`, define an explicit `null` comparison policy.

```java
var tickets = new java.util.TreeSet<>(byPriorityThenId);

tickets.add(new Ticket("T-02", 1));
tickets.add(new Ticket("T-01", 1));
tickets.add(new Ticket("T-03", 2));

for (Ticket ticket : tickets) {
    System.out.println(ticket.id());
}
```

Output:

```text
T-01
T-02
T-03
```

### 4.2. Reversing order with `reversed()`

```java
Comparator<Ticket> highFirst = byPriorityThenId.reversed();
```

This reverses the **entire** ordering: higher priority comes first, and IDs are also reversed within the same priority. If you want descending priority while keeping IDs ascending, express it separately:

```java
Comparator<Ticket> highPriorityThenId =
        Comparator.comparingInt(Ticket::priority)
                  .reversed()
                  .thenComparing(Ticket::id);
```

The order of chaining `reversed()` and `thenComparing()` affects the outcome. Do not treat them as freely interchangeable operations.

### 4.3. `nullsFirst` and `nullsLast`

If the data domain **intentionally permits `null`**, you can build a null-aware comparator:

```java
Comparator<String> nullableNames =
        Comparator.nullsLast(Comparator.naturalOrder());

System.out.println(nullableNames.compare("Lan", null) < 0); // true
```

With `TreeSet`/`TreeMap`, whether `null` keys/elements are accepted depends on the comparator. Standard natural ordering **rejects `null`**. In many systems, non-`null` keys are safer and easier to reason about; only add `null` support if business logic genuinely needs it.

## 5. Distinguishing `compare(...) == 0` from `equals(...)`

This is the most critical point when using sorted collections.

`HashSet`/`HashMap` rely on `equals`/`hashCode`. `TreeSet`/`TreeMap` rely on `compareTo` or `Comparator.compare` to decide which elements/keys are order-equivalent.

Consider two strings:

```java
String a = "java";
String b = "JAVA";

System.out.println(a.equals(b)); // false
System.out.println(
        String.CASE_INSENSITIVE_ORDER.compare(a, b) == 0
); // true
```

If you use a case-insensitive comparator in `TreeSet`:

```java
var names = new java.util.TreeSet<String>(
        String.CASE_INSENSITIVE_ORDER
);

System.out.println(names.add("java")); // true
System.out.println(names.add("JAVA")); // false
System.out.println(names.size());      // 1
```

To the tree, the two strings **are treated as a single element** because the comparison returns `0`. This may match a business requirement to merge names case-insensitively; however, if you want to keep both strings, this comparator is unsuitable.

Similarly, with `TreeMap`:

```java
var scores = new java.util.TreeMap<String, Integer>(
        String.CASE_INSENSITIVE_ORDER
);

scores.put("java", 10);
scores.put("JAVA", 20);

System.out.println(scores.size());       // 1
System.out.println(scores.get("java"));   // 20
```

The second `put` **updates the value** of the comparator-equivalent key rather than adding a new key. The key retained in the structure does not necessarily change to the string passed in the second `put`; do not assume the stored key reflects the later write.

> **Contract:** The `TreeSet` and `TreeMap` documentation state that the ordering must be consistent with `equals` **if the collection is to obey the general `Set`/`Map` contract**. When a comparator is inconsistent, tree comparison behavior remains well-defined, but may violate expectations around `equals`-based uniqueness. Document and accept this deliberately if used.

### 5.1. When you want case-insensitive sorting while keeping both keys

Add a secondary criterion that distinguishes exact spelling:

```java
Comparator<String> ignoreCaseThenExact =
        String.CASE_INSENSITIVE_ORDER
                .thenComparing(Comparator.naturalOrder());

var set = new java.util.TreeSet<>(ignoreCaseThenExact);
set.add("java");
set.add("JAVA");

System.out.println(set.size()); // 2
```

Case-insensitive comparison is only the primary criterion. On ties, natural `String` order distinguishes exact characters. Thus, two strings are equivalent (result `0`) only when they have identical content under `String.equals`.

If **business logic requires** case-insensitive codes to represent *the same key*, an alternative is normalizing keys to a controlled canonical form upfront and using that canonical form everywhere. Specify the locale/Unicode rules for normalization explicitly instead of assuming `toLowerCase()` works for every language.

### 5.2. Well-known exception: `BigDecimal`

`BigDecimal.compareTo` and `BigDecimal.equals` have different semantics:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.compareTo(y)); // 0
System.out.println(x.equals(y));    // false
```

`BigDecimal`'s natural ordering compares **numeric value**, whereas `equals` also checks *scale*. Consequently, two objects can be considered duplicates by `TreeSet<BigDecimal>` even though a `HashSet<BigDecimal>` can retain both.

This exception is **explicitly documented in the current API**, not a bug in the tree. Decide whether your domain wants equality by numeric value or by both value and `scale`, and choose storage/normalization accordingly.

## 6. `TreeSet` — order-based element lookup operations

Because `TreeSet` implements `NavigableSet`, you get more operations than `add`, `contains`, and `remove`.

```java
import java.util.List;
import java.util.TreeSet;

var points = new TreeSet<>(List.of(10, 20, 30, 40));
```

| Method | Meaning | Result with Example |
| --- | --- | --- |
| `first()` | Least element | `10` |
| `last()` | Greatest element | `40` |
| `lower(20)` | Greatest element **strictly less than** 20 | `10` |
| `floor(20)` | Greatest element **less than or equal to** 20 | `20` |
| `ceiling(25)` | Least element **greater than or equal to** 25 | `30` |
| `higher(20)` | Least element **strictly greater than** 20 | `30` |
| `pollFirst()` | Retrieve and **remove** least element | `10`; set is modified |
| `pollLast()` | Retrieve and **remove** greatest element | `40`; set is modified |

```java
System.out.println(points.lower(20));   // 10
System.out.println(points.floor(20));   // 20
System.out.println(points.ceiling(25)); // 30
System.out.println(points.higher(20));  // 30
```

`lower`, `floor`, `ceiling`, and `higher` return `null` if no matching element exists. Conversely, `first()` and `last()` throw `NoSuchElementException` if the set is empty. `pollFirst()`/`pollLast()` return `null` when empty.

With a comparator that allows storing `null`, do not assume `null` returned from neighbor-lookup methods always means "no element found". A `null`-free design makes the interface much cleaner to use.

### 6.1. Subsets and inclusive/exclusive bounds

```java
var set = new TreeSet<>(List.of(10, 20, 30, 40, 50));

var range = set.subSet(20, true, 40, false);
System.out.println(range); // [20, 30]
```

The `true`/`false` parameters specify whether the lower and upper bounds are **inclusive**, respectively. Besides `subSet`, there are:

- `headSet(to, inclusive)`: portion strictly or inclusively before an upper bound.
- `tailSet(from, inclusive)`: portion from a lower bound onward.
- `descendingSet()`: reverse-ordered view.

```java
System.out.println(set.headSet(30, false)); // [10, 20]
System.out.println(set.tailSet(30, true));  // [30, 40, 50]
System.out.println(set.descendingSet());    // [50, 40, 30, 20, 10]
```

**Important:** `subSet`, `headSet`, `tailSet`, and `descendingSet` are **views backed by the original collection**, not independent copies by default.

```java
var set = new TreeSet<>(List.of(10, 20, 30, 40));
var middle = set.subSet(10, true, 40, false);

middle.remove(20);

System.out.println(set);    // [10, 30, 40]
System.out.println(middle); // [10, 30]
```

Removing from the view removes the element from the original set. Conversely, changes to the original set are reflected in the view within its range bounds. Attempting to add an out-of-range element through the view throws `IllegalArgumentException`.

If you need an independent collection, copy it explicitly:

```java
var independent = new TreeSet<>(middle);
```

This copy does not share set structure with `middle`, though it only copies element references; if elements are mutable, they remain shared objects.

### 6.2. Note on the `SequencedSet` API

Since Java 21, `TreeSet` also belongs to the *sequenced collections* API family. It can retrieve first/last elements in order and create a reverse view. However, you **cannot explicitly choose an insertion position** in a comparison-ordered tree: `TreeSet.addFirst(...)` and `TreeSet.addLast(...)` throw `UnsupportedOperationException`.

Do not confuse "having a defined traversal order" with "being allowed to pick insertion positions like `List` or an insertion-ordered collection". `TreeSet`'s order is governed by its comparator or natural ordering.

## 7. `TreeMap` — key-ordered map and neighbor lookups

Creating a `TreeMap` with natural ordering:

```java
import java.util.TreeMap;

var inventory = new TreeMap<Integer, String>();

inventory.put(100, "Pen");
inventory.put(300, "Notebook");
inventory.put(200, "Ruler");

System.out.println(inventory);
// {100=Pen, 200=Ruler, 300=Notebook}
```

Calling `inventory.put(200, "New Ruler")` replaces the value associated with key `200` without increasing the entry count.

In `TreeMap`, values can be equal or distinct arbitrarily; comparisons apply to **keys**, not to the `String` values in the example.

### 7.1. Key and entry queries

| API | Result or Meaning |
| --- | --- |
| `firstKey()` / `lastKey()` | First/last key; throws `NoSuchElementException` if map is empty |
| `firstEntry()` / `lastEntry()` | Entry with first/last key; returns `null` if empty |
| `lowerKey(k)` / `higherKey(k)` | Key immediately before/after `k` in order |
| `floorKey(k)` / `ceilingKey(k)` | Nearest key ≤ `k` / ≥ `k` |
| `lowerEntry(k)` / `higherEntry(k)` | Entry of the preceding/succeeding key |
| `floorEntry(k)` / `ceilingEntry(k)` | Entry nearest ≤ `k` / ≥ `k` |
| `pollFirstEntry()` / `pollLastEntry()` | Retrieve and **remove** first/last entry |
| `descendingMap()` | View iterating the map in descending key order |
| `navigableKeySet()` | Navigable key set view |

```java
var map = new TreeMap<Integer, String>();
map.put(10, "basic");
map.put(20, "standard");
map.put(30, "premium");

System.out.println(map.floorKey(25));   // 20
System.out.println(map.ceilingKey(25)); // 30
System.out.println(map.lowerEntry(20)); // 10=basic
System.out.println(map.higherEntry(20)); // 30=premium
```

When you only need keys, use the `...Key` variants; when you need both key and value, use `...Entry`. An entry result can be `null` when no candidate exists. If the map stores `null` values, do not deduce from `get(key) == null` that the key is absent: use `containsKey(key)` to check.

### 7.2. `subMap`, `headMap`, `tailMap`, and live views

```java
var map = new TreeMap<Integer, String>();
map.put(10, "A");
map.put(20, "B");
map.put(30, "C");
map.put(40, "D");

var middle = map.subMap(10, true, 30, false);
System.out.println(middle); // {10=A, 20=B}

middle.put(20, "B2");
System.out.println(map.get(20)); // B2
```

`subMap(from, fromInclusive, to, toInclusive)` returns a view backed by the original map. Like `TreeSet`, changes through the view affect the original map within allowed bounds. `headMap` and `tailMap` also provide range views.

- Through a view, calling `put` with an out-of-range key throws `IllegalArgumentException`.
- Bounds are interpreted according to the **current comparator's order**, not necessarily ascending numeric value if the comparator is reversed.
- If an independent copy is needed, construct a new `TreeMap` from the view. Note that the constructor accepting `SortedMap` preserves the source's comparator order; do not assume the order is always natural.

```java
var copy = new TreeMap<>(middle);
```

### 7.3. Iterating by key instead of `HashMap`'s `entrySet()`

```java
for (var entry : map.entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

With `TreeMap`, `entrySet()` iterates in **ascending key order** per the comparison rule. To iterate in reverse without modifying the original collection:

```java
for (var entry : map.descendingMap().entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

Avoid repeatedly sorting `entrySet()` if the application requires maintaining frequent ordered queries. `TreeMap` directly models that requirement.

## 8. Correct comparisons to protect consistency

### 8.1. The total order rules of `Comparator.compare`

Like `Comparable`, a comparator must satisfy:

1. `sign(compare(x, y)) == -sign(compare(y, x))`.
2. Transitivity of less-than/greater-than relations.
3. If `compare(x, y) == 0`, then `compare(x, z)` and `compare(y, z)` have the same sign for all `z`.
4. Consistent handling of invalid arguments; if `null` is not accepted, let errors surface clearly.

A comparator must never form a cycle such as `A < B`, `B < C`, and `C < A`. Ordered search trees require a consistent ordering relation.

### 8.2. Avoid comparators depending on mutable state

This is an anti-pattern:

```java
// Do not do this: ordering changes with the current time.
// Comparator<Task> byDeadlineDistance =
//         Comparator.comparingLong(t ->
//                 Math.abs(t.deadlineMillis() - System.currentTimeMillis()));
```

If a comparator changes its results while the data in the collection has not changed, the tree structure may no longer match the ordering used during insertion. Likewise, when a field of an object inside `TreeSet` or acting as a key in `TreeMap` is mutated, the internal order can break.

Safe practices:

- Prefer **immutable keys**: `String`, `Integer`, `LocalDate`, or a `record` with immutable components.
- If a value depends on time, compute and store a **stable comparison key** at creation time; when business order changes, remove and reinsert with a new key or rebuild the tree.
- Never let a comparator invoke APIs with side effects or return unstable results.

### 8.3. Do not use numeric subtraction; watch floats and `null`

Potentially buggy:

```java
// Comparator<Integer> unsafe = (a, b) -> a - b;
```

Better:

```java
Comparator<Integer> numeric = Integer::compare;
```

For nullable values, choose `Comparator.nullsFirst(...)` or `nullsLast(...)` per business requirements. For floating-point numbers, decide explicitly how `NaN` and `-0.0`/`+0.0` are handled; use `Double.compare` instead of manually writing `a < b ? -1 : a > b ? 1 : 0` when `Double`-consistent ordering is desired.

### 8.4. Avoid ordering inconsistent with `equals`

A `record` with three components has an `equals` comparing all three components. If a comparator checks only one component, two objects that are distinct under `equals` may be collapsed into a single element in `TreeSet`.

If the goal is to keep **every distinct record**, add tie-breaking criteria covering the remaining identifying fields. If the goal is grouping, choose an appropriate structure—such as `TreeMap<GroupKey, List<Record>>` to retain multiple records per group—rather than relying on `TreeSet` dropping elements.

## 9. Bugs with mutable keys/elements

Suppose an `Employee` object has a mutable `rank` field and a comparator sorts by `rank`:

```java
final class Employee {
    final String id;
    int rank;

    Employee(String id, int rank) {
        this.id = id;
        this.rank = rank;
    }
}
```

If the object is already inside a `TreeSet<Employee>` and `rank` changes, the tree **does not automatically re-sort itself**. `contains`, `remove`, or ordered iteration can yield unexpected results. This is a design error, not the collection's responsibility to detect and relocate nodes after a field mutates.

One solution is **separating data from the ordering key**:

```java
record EmployeeRank(int rank, String employeeId)
        implements Comparable<EmployeeRank> {

    @Override
    public int compareTo(EmployeeRank other) {
        int byRank = Integer.compare(rank, other.rank());
        return byRank != 0
                ? byRank
                : employeeId.compareTo(other.employeeId());
    }
}
```

`EmployeeRank` is an immutable record since its components are `int` and `String`, so its comparison value cannot mutate behind the tree's back. When an employee's rank changes, remove the **old key** and insert the **new key** into the tree.

## 10. `null`, type errors, and common exceptions

| Situation | Expected Outcome |
| --- | --- |
| Adding `null` to a `TreeSet` using natural ordering | Rejected with `NullPointerException` |
| Putting a `null` key in a `TreeMap` using natural ordering | Rejected with `NullPointerException` |
| Using a `null`-accepting comparator | May permit `null` elements/keys; must handle implications for `null`-returning APIs |
| Adding an object incomparable with existing elements/keys | May throw `ClassCastException` |
| Calling `first()` / `last()` on an empty `TreeSet` | `NoSuchElementException` |
| Calling `firstKey()` / `lastKey()` on an empty `TreeMap` | `NoSuchElementException` |
| Using a view to insert an out-of-range element/key | `IllegalArgumentException` |
| Calling `addFirst` / `addLast` on `TreeSet` | `UnsupportedOperationException` because positional insertion is unsupported |

Do not rely on the collection to "auto-fix" mismatched types or duplicate keys. Use generics to express data types clearly; validate and normalize inputs before insertion.

**Note on `null` in maps:** `TreeMap` can allow `null` **values**, unlike the constraint on **keys**. If `get(key)` returns `null`, it could mean either an absent key *or* a key mapped to `null`.

## 11. Complexity, memory, and choosing the right collection

`TreeMap` in Java SE is a balanced binary search tree (**red-black tree**); `TreeSet` is implemented on top of `TreeMap`. Thanks to balancing, basic operations take logarithmic time in the number of elements.

| Operation | `TreeSet` / `TreeMap` | Notes |
| --- | --- | --- |
| Insert, remove, find a key/element | `O(log n)` | Guaranteed for basic operations as documented in the API |
| Neighbor lookups like `floor`/`ceiling` | Follows tree order | Leverages navigable capabilities |
| Full ordered traversal | `O(n)` to traverse elements/entries | No need to call `sort` every time |
| Extra memory | `O(n)` for storage structure | Incurs node and tree-link overhead |
| Average hash lookup | `HashSet`/`HashMap` typically near `O(1)` | No sorted order |

Although a tree keeps data continuously sorted, it does not make everything "faster" than a hash-based collection. For ordinary ID lookup tables, prefer `HashMap` when key ordering is unnecessary.

**When to use a tree:** Problems needing nearest-threshold records, time-range selection, priority-ordered traversal, or maintaining a sorted list while data is continuously inserted/removed.

**When a tree is unnecessary:** Simple membership checks, counting unique elements, or primary-key lookups where order does not matter. In those cases, hash collections are generally more suitable.

## 12. Concurrency: `TreeSet` and `TreeMap` are not self-synchronizing

Neither class provides thread-safety guarantees for concurrent updates without proper coordination.

If multiple threads access a `TreeSet`/`TreeMap` and at least one thread modifies it, a suitable synchronization strategy is required (e.g., guarding the entire workflow with a lock, or using a dedicated concurrent collection).

Current options when you need **concurrent sorted/navigable collections**:

- `ConcurrentSkipListSet`: sorted set supporting concurrent operations.
- `ConcurrentSkipListMap`: sorted map supporting concurrent operations.

These classes have their own semantics regarding iterators, snapshots, consistency, and `null` restrictions; do not swap them in for `TreeSet`/`TreeMap` without reading each class's contract.

`TreeSet`/`TreeMap` iterators are **best-effort** *fail-fast* when structurally modified outside the iterator; **never** rely on `ConcurrentModificationException` as a synchronization mechanism or correctness guarantee.

## 13. Complete Java 27 program

The example below demonstrates a `TreeSet` of tickets ordered by a comparator, alongside a `TreeMap` supporting range and neighbor lookups.

Create the file `SortedCollectionsDemo.java`:

```java
import java.util.Comparator;
import java.util.NavigableMap;
import java.util.NavigableSet;
import java.util.TreeMap;
import java.util.TreeSet;

public class SortedCollectionsDemo {

    record Ticket(String id, int priority) {}

    public static void main(String[] args) {
        Comparator<Ticket> order =
                Comparator.comparingInt(Ticket::priority)
                          .thenComparing(Ticket::id);

        NavigableSet<Ticket> queue = new TreeSet<>(order);
        queue.add(new Ticket("T-02", 1));
        queue.add(new Ticket("T-01", 1));
        queue.add(new Ticket("T-03", 2));
        queue.add(new Ticket("T-01", 1));

        System.out.println("Tickets:");
        for (Ticket ticket : queue) {
            System.out.println(ticket.id() + ": " + ticket.priority());
        }

        NavigableMap<Integer, String> levels = new TreeMap<>();
        levels.put(10, "basic");
        levels.put(20, "standard");
        levels.put(30, "premium");

        System.out.println("Keys: " + levels.navigableKeySet());
        System.out.println("Floor 25: " + levels.floorKey(25));
        System.out.println("Ceiling 25: " + levels.ceilingKey(25));
        System.out.println("Range: " + levels.subMap(10, true, 30, false));

        var descending = levels.descendingMap();
        System.out.println("Descending keys: " + descending.navigableKeySet());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 SortedCollectionsDemo.java
java SortedCollectionsDemo
```

Output:

```text
Tickets:
T-01: 1
T-02: 1
T-03: 2
Keys: [10, 20, 30]
Floor 25: 20
Ceiling 25: 30
Range: {10=basic, 20=standard}
Descending keys: [30, 20, 10]
```

Explanation:

1. `Comparator.comparingInt(...).thenComparing(...)` orders tickets by ascending priority; on priority ties, it uses ID to break the tie.
2. Ticket `T-01` is added twice without increasing the element count because the comparator returns `0` against the existing ticket with the same ID and priority.
3. `TreeMap` organizes levels `10`, `20`, `30` by `Integer`'s natural ordering.
4. `floorKey(25)` finds the nearest level **not exceeding** `25`, while `ceilingKey(25)` finds the nearest level **not less than** `25`.
5. `subMap(10, true, 30, false)` returns a view of levels from `10` up to (before) `30`.
6. `descendingMap()` provides a reverse-ordered view without creating an independent copy or mutating the original data.

## 14. Common mistakes and fixes

| Pattern / Assumption | Problem | Appropriate Approach |
| --- | --- | --- |
| Passing `Comparator.comparingInt(Ticket::priority)` to `TreeSet<Ticket>` | Tickets with equal priority are treated as duplicates | Add `thenComparing(Ticket::id)` if ID distinguishes objects |
| Writing `(a, b) -> a - b` | Can overflow and invert order | Use `Integer.compare` |
| Assuming `compare(a,b)==0` always means `a.equals(b)` | False for arbitrary comparators and some standard types | Define equality contract; document inconsistencies |
| Mutating comparison fields while element is in tree | Tree does not re-organize automatically | Use immutable keys; remove and reinsert |
| Treating `subSet`/`subMap` as snapshots | Changes to view affect original structure | Explicitly construct a new collection when a copy is needed |
| Treating `TreeSet` order as insertion order | Tree traverses by comparison rule | Use an insertion-ordered structure if that is the requirement |
| Assuming `HashMap` and `TreeMap` have equal basic cost | One is hashing, the other is a balanced tree | Choose based on ordering and lookup requirements |
| Adding `null` with natural ordering | Cannot compare `null` | Use non-`null` keys; nullable comparator only when needed |
| Using `TreeSet.addFirst` to force insertion position | Positional placement is unsupported | Choose comparator order or a different structure |
| Reading `TreeMap.get(k)==null` as "absent key" | Key may exist mapped to `null` | Use `containsKey` when distinction is needed |
| Relying on fail-fast iterator for thread safety | Fail-fast is only best effort | Design synchronization or use concurrent sorted collections |
| Assuming natural `String` order follows Vietnamese rules | Natural order does not apply locale collation | Use an appropriate collation strategy for language display, while weighing `equals`-consistency implications |

## 15. Design checklist for real-world problems

Before using `TreeSet` or `TreeMap`, ask yourself:

1. **Does the data truly need to be kept sorted?** If not, hash-based collections are usually simpler and more efficient.
2. **Does a natural order make sense?** If yes, use `Comparable`; if multiple orderings are needed, use `Comparator`.
3. **What criterion defines duplicates?** Remember the tree uses a comparison result of `0`, not just `equals`.
4. **Is a tie-breaker needed to distinguish elements/keys?** Consider `thenComparing` for remaining identifying attributes.
5. **Is the comparison consistent, transitive, and stable?** Avoid subtraction, current wall-clock time, and side effects.
6. **Are elements/keys mutable?** Keep compared components immutable while inside the tree.
7. **Are neighbor or range lookups needed?** Use `lower`, `floor`, `ceiling`, `higher`, and range views.
8. **Could views be mutated unintentionally?** `subSet`/`subMap` and reverse views are backed by the original collection.
9. **Can there be `null` or incomparable data?** Define clear input contracts.
10. **Is there concurrent access?** Choose synchronization or `ConcurrentSkipListSet`/`ConcurrentSkipListMap` when appropriate.

**Remember:** `Comparable` gives a type a natural order; `Comparator` gives a collection an ordering rule; `TreeSet` uses that rule to both **sort** and **deduplicate**; `TreeMap` uses that rule to both **sort keys** and **identify equivalent keys**.

## 16. Official Java SE 27 documentation

- [`TreeSet<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeSet.html): ordering, `Set` contract, complexity, navigation methods, and range views.
- [`TreeMap<K,V>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeMap.html): red-black tree, key comparison, `O(log n)` time, and map operations.
- [`Comparable<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Comparable.html): natural ordering and requirements for `compareTo`.
- [`Comparator<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): `compare`, `comparing`, `thenComparing`, `reversed`, `nullsFirst`/`nullsLast`.
- [`NavigableSet<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/NavigableSet.html): `lower`, `floor`, `ceiling`, `higher`, `subSet`, and `descendingSet`.
- [`NavigableMap<K,V>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/NavigableMap.html): neighbor lookups, ordered views, and `subMap`.
- [`BigDecimal` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): documented difference between `compareTo` and `equals`.
- [`ConcurrentSkipListSet` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html) and [`ConcurrentSkipListMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): modern choices when sorted collections need concurrent operations.
