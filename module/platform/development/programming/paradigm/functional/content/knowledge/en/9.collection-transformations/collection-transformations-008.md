# Deduplication, Sorting, and the Impact of Equality Rules

In collection processing, two seemingly simple requirements — **removing duplicate elements** and **sorting elements** — depend on a fundamental question: **"When are two elements considered the same?"** For a product catalog, "same product code" may count as a duplicate; for orders, two orders with the same amount are certainly not the same order; for two Unicode strings, sequences that look identical visually may not have the same character sequence; for decimal numbers, `1.0` and `1.00` may be numerically equal yet differ in representation.

Java provides many tools: `Stream.distinct()`, `HashSet`, `LinkedHashSet`, `TreeSet`, `List.sort`, `Stream.sorted`, `Comparator`, `Collectors.toMap`, and `groupingBy`. They **do not necessarily apply the same rule for identifying duplicates**, nor do they share the same guarantees regarding **ordering** or **immutability**. Without understanding their contracts, a pipeline can compile and run while silently dropping records, merging unrelated customers, or returning nondeterministic output.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. We approach collection transformations as operations over **values**, favoring pure functions and immutable data in the functional core, while analyzing the `equals`/`hashCode` contract, comparator compatibility, sort stability, and trade-offs around memory, performance, lazy evaluation, and parallel execution.

> **Scope:** Examples use Java 17 or later. The customer code, SKU, and priority ordering rules in the case study are **explicitly specified illustrative rules**, not universal standards for every system. Several snippets are shown in isolation to explain a single idea; the integrated practice section provides a standalone Java 17 class. Dedicated domain Content QA under STEP 4 has not yet been performed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **value equality**, **reference identity**, **domain-key equality**, and **comparator equivalence**.
2. Predict the results of `distinct()`, `HashSet`, `LinkedHashSet`, and `TreeSet` on identical input data.
3. Explain `equals`/`hashCode` requirements and the consequences of using mutable keys.
4. Write contract-consistent comparators: sign antisymmetry, transitivity, and zero-equivalence rules.
5. Recognize when a comparator is **inconsistent with equals** and why that is dangerous for sorted sets/maps.
6. Distinguish **whole-object deduplication** from **deduplication by ID or projected key**.
7. Understand the roles of **encounter order**, stable sorting, and first-seen ordering.
8. Produce immutable results when needed, without confusing `Stream.toList()` with every other collector.
9. Organize data pipelines as `filter → normalize → deduplicate → sort` under clear contracts.
10. Handle duplicate keys in `Collectors.toMap` with explicit merge policies.
11. Distinguish `groupingBy` (preserving groups) from `distinct` (discarding extra records).
12. Evaluate how Unicode normalization, locale, case folding, `BigDecimal`, and `double` affect equality.
13. Spot how side effects, mutable data, and parallel streams can break reproducibility.
14. Test laws, edge cases, and business correctness of deduplication and sorting rules.

## 2. "Duplicate" Is Not a Single Natural Property

Suppose we have three transactions:

~~~text
Transaction A: txId=T-001, customer=C-07, amount=100
Transaction B: txId=T-002, customer=C-07, amount=100
Transaction C: txId=T-001, customer=C-07, amount=100
~~~

Depending on intent:

- **Duplicate transaction ID:** A and C match; B differs.
- **Same customer ID:** A, B, and C belong to the same customer group.
- **Same amount:** all three share the same amount, yet they should not be deleted when computing revenue.
- **Identical full snapshot:** A and C are equal if all components match; A and B differ in `txId`.

The single word `distinct` does not express **domain-level duplication**. You must choose the desired **equivalence relation** first, then pick the matching API.

## 3. Four Relations Commonly Confused

| Relation | Expression | When to Use |
|---|---|---|
| **Reference identity** | `a == b` on objects | Checking whether two references point to the same object instance |
| **Object value equality** | `a.equals(b)` | Comparing content according to the type's contract |
| **Domain-key equality** | `key(a).equals(key(b))` | Same ID/business key, even if snapshots differ |
| **Comparator equivalence** | `compare(a,b) == 0` | Same ordering equivalence class under the comparator |

Example:

~~~java
record Order(String id, long totalCents) {}

Order first = new Order("ORD-7", 100);
Order sameState = new Order("ORD-7", 100);
Order nextRevision = new Order("ORD-7", 200);

System.out.println(first == sameState);       // false
System.out.println(first.equals(sameState));   // true
System.out.println(first.equals(nextRevision)); // false
System.out.println(first.id().equals(nextRevision.id())); // true
~~~

**Conclusion:** two snapshots with different state may belong to **the same entity by ID**. Removing "duplicate records" by `equals` and removing by `Order.id` are **two different operations**.

## 4. Java `equals` Must Be an Equivalence Relation

By the general contract of `Object.equals`, for non-null objects in the valid domain, comparison must be:

- **Reflexive:** `x.equals(x)` is true.
- **Symmetric:** `x.equals(y) == y.equals(x)`.
- **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
- **Consistent:** repeated calls return the same result unless information used in equality changes.
- **Null comparison:** `x.equals(null)` returns false.

This is not mere theory: `HashSet`, `HashMap`, and `Stream.distinct()` rely on consistent equality semantics.

~~~java
record Point(int x, int y) {}

Point a = new Point(1, 2);
Point b = new Point(1, 2);

System.out.println(a.equals(b)); // true
~~~

A `record` generates `equals` and `hashCode` from its components. However, if a component is a mutable reference, **values participating in equality can change after inserting the record into a collection**, causing failures.

## 5. `hashCode` Must Be Compatible with `equals`

An unbreakable rule:

\[
a.equals(b)\Rightarrow a.hashCode()=b.hashCode().
\]

**The converse is false:** two unequal values may share the **same hash code**. Hash collisions are normal; hash-based structures rely on `equals` to distinguish elements within the same bucket.

~~~java
record UserId(String value) {}

UserId x = new UserId("U-1");
UserId y = new UserId("U-1");
UserId z = new UserId("U-2");

System.out.println(x.equals(y)); // true
System.out.println(x.hashCode() == y.hashCode()); // true
System.out.println(x.equals(z)); // false
~~~

Overriding `equals` in a regular class without a compatible `hashCode` override causes `HashSet` or `HashMap` insertions and lookups to misbehave.

## 6. `HashSet`: A Set Disallowing Equal Elements

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> names = new HashSet<>();
names.add("An");
names.add("Bình");
names.add("An");

System.out.println(names.size()); // 2
~~~

`HashSet` uses hashing and equality to avoid storing two elements considered equal. **Do not infer iteration order from insertion order**:

~~~java
// No contract guarantees that:
// new HashSet<>(List.of("B","A")).iterator()
// will always yield "B" then "A".
~~~

Iteration order can vary with hash codes, capacity, implementation, and updates. **Never rely on `HashSet` order as an output protocol.**

## 7. `LinkedHashSet`: Deduplicating While Preserving First-Seen Order

~~~java
import java.util.LinkedHashSet;
import java.util.List;

List<String> input =
    List.of("B", "A", "B", "C", "A");

List<String> uniqueInOrder =
    List.copyOf(new LinkedHashSet<>(input));

System.out.println(uniqueInOrder); // [B, A, C]
~~~

When constructing a fresh `LinkedHashSet` from input without removing and re-inserting items, we preserve the **first-seen order of each value**. This is useful in pipelines:

~~~text
Input: B, A, B, C, A
        |  |     |
        v  v     v
Unique: B, A, C
~~~

**Note:** a `LinkedHashSet` preserves insertion order by default, but "keeping the first element" *when distinct objects share the same domain key* requires a dedicated policy — `LinkedHashSet` only inspects object `equals`, not `CustomerId` inside a snapshot.

## 8. `Stream.distinct`: Rules Governed by Element `equals`

~~~java
import java.util.List;

List<String> input =
    List.of("B", "A", "B", "C", "A");

List<String> unique = input.stream()
    .distinct()
    .toList();

System.out.println(unique); // [B, A, C]
~~~

`Stream.distinct()` is a **stateful intermediate operation** using element `Object.equals` (alongside hashing in the implementation).

On a stream with **encounter order**, `distinct` retains the **first appearing element** in each equal group. On an **unordered** stream, you cannot expect a particular representative to win or the output to match "first seen."

~~~java
List<Order> orders = List.of(
    new Order("ORD-7", 100),
    new Order("ORD-7", 200)
);

System.out.println(
    orders.stream().distinct().count()
); // 2, because the two records differ in totalCents.
~~~

**To deduplicate by `Order.id`, make the business key explicit** rather than assuming `distinct()` on the snapshot record will do it.

## 9. Why Does `distinct` Lack a `keyExtractor` Parameter?

Java's standard Stream API has no `distinct(Function<T,K>)` overload on `Stream.distinct()`.

~~~java
// DOES NOT COMPILE:
// orders.stream().distinct(Order::id)
~~~

Proper approaches usually include:

1. Building a `Map<K,T>` with an explicit merge policy.
2. Grouping with `groupingBy(key)` and processing each group.
3. Using a `Set<K> seen` to filter by key, carefully accounting for mutation, parallelism, and encounter order.
4. Mapping to a domain type whose `equals` genuinely represents that equivalence, **only when that matches the type's true semantics**—never arbitrarily override `equals` just for one report.

**Do not alter `Order.equals` to compare only IDs merely to make one `distinct` call convenient**, if other code relies on whole-record value equality.

## 10. Sorting Is a Separate Problem from Deduplication

~~~java
List<Integer> numbers = List.of(9, 3, 3, 1);

List<Integer> sorted = numbers.stream()
    .sorted()
    .toList();

System.out.println(sorted); // [1, 3, 3, 9]
~~~

`sorted()` keeps both `3`s because **sorting does not deduplicate**.

Conversely:

~~~java
List<Integer> unique = numbers.stream()
    .distinct()
    .toList();

System.out.println(unique); // [9, 3, 1]
~~~

`distinct()` does not sort ascending; on an ordered `List`, it preserves first-seen order.

If you need both:

~~~java
List<Integer> uniqueSorted = numbers.stream()
    .distinct()
    .sorted()
    .toList(); // [1, 3, 9]
~~~

Both goals must be **combined intentionally**, rather than assuming one API solves both.

## 11. A `Comparator` Defines an Ordering

`Comparator<T>` defines:

~~~java
int compare(T left, T right);
~~~

Only the **sign** of the return value is significant:

- **Negative:** `left` comes before `right`.
- **0:** both values belong to the same **ordering equivalence class** under this comparator.
- **Positive:** `left` comes after `right`.

It is **not required** to return strictly `-1`, `0`, or `1`.

~~~java
import java.util.Comparator;

Comparator<String> byLength =
    Comparator.comparingInt(String::length);

System.out.println(byLength.compare("AB", "CD")); // 0
System.out.println("AB".equals("CD"));            // false
~~~

A length comparator treats `"AB"` and `"CD"` as **order-equivalent**, yet the two strings are **not equal** under `String.equals`. This is a classic trap with `TreeSet`.

## 12. The Comparator Contract Matters More Than Lambda Syntax

A comparator serving as a total order must satisfy requirements including:

1. **Sign antisymmetry:** the sign of `compare(a,b)` is the opposite of `compare(b,a)`.
2. **Transitivity:** if `a>b` and `b>c`, then `a>c`.
3. **Congruence for `compare == 0`:** if `compare(a,b)==0`, then `a` and `b` must compare with the same sign against any `c`.
4. **Stability while stored in a structure:** keys used in comparison must not silently mutate.

A comparator can be inconsistent with `equals` and still be a **valid ordering** mathematically. Yet once placed into sorted sets/maps, **the `compare == 0` equivalence class** generally governs uniqueness, so you must understand the consequence.

### Example: Subtraction Can Break a Comparator

~~~java
Comparator<Integer> unsafe =
    (a, b) -> a - b; // Can overflow.

Comparator<Integer> safe = Integer::compare;
~~~

When `a=Integer.MAX_VALUE` and `b=-1`, `a-b` overflows `int`, flipping the sign. Using `Integer.compare` or `Comparator.comparingInt` preserves the contract.

## 13. Multi-Key Sorting with `thenComparing`

~~~java
record Employee(String name, int age, String team) {}

Comparator<Employee> byTeamAgeName =
    Comparator.comparing(Employee::team)
        .thenComparingInt(Employee::age)
        .thenComparing(Employee::name);
~~~

Ordering rules:

1. Compare `team`.
2. If tied by team comparator, compare `age`.
3. If still tied, compare `name`.

~~~java
List<Employee> employees = List.of(
    new Employee("Chi", 30, "Platform"),
    new Employee("An", 25, "Data"),
    new Employee("Bình", 25, "Platform")
);

List<Employee> sorted = employees.stream()
    .sorted(byTeamAgeName)
    .toList();
~~~

This defines **tie-breakers**. Not every comparator needs a tie-breaker: if a requirement intentionally groups by age, a comparator solely on age works well for **stable sorting**, yet is **unsuitable as a uniqueness rule** inside a `TreeSet`.

## 14. Stable Sorting and Determinism

A **stable** sort preserves the relative order of elements considered equal by the comparator.

Java's `Stream.sorted` guarantees stability for **ordered streams**. `List.sort` likewise carries a stable sort contract.

~~~java
record Event(String id, int priority) {}

List<Event> events = List.of(
    new Event("A", 2),
    new Event("B", 1),
    new Event("C", 2)
);

List<Event> sorted = events.stream()
    .sorted(Comparator.comparingInt(Event::priority))
    .toList();

System.out.println(sorted);
// [Event[id=B, priority=1],
//  Event[id=A, priority=2],
//  Event[id=C, priority=2]]
~~~

Because A and C have the same priority, **A precedes C** just as in the input list. This does not mean the comparator says A and C are **equal**; it only treats them as order-tied.

On an **unordered stream**, `Stream.sorted` does not promise preserving any "original order" among elements with `compare == 0`, because there is no encounter order to preserve.

## 15. `TreeSet` Deduplicates Using `compare == 0`

`TreeSet` is a **sorted set**. It uses natural ordering or a comparator both to order elements and to determine **whether two elements occupy the same logical slot in the set**.

~~~java
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

Set<String> values =
    new TreeSet<>(Comparator.comparingInt(String::length));

values.add("AB");
values.add("CD");
values.add("XYZ");

System.out.println(values.size()); // 2
~~~

`"AB"` and `"CD"` differ under `equals`, yet the length comparator returns 0. Thus `TreeSet` retains **only one representative** for length 2.

When handling customer records:

~~~java
record Customer(String id, String name) {}

Comparator<Customer> onlyByName =
    Comparator.comparing(Customer::name);
~~~

Two customers with **different IDs but the same name** will be treated as duplicates in `TreeSet<>(onlyByName)`. This can cause **silent loss of business records**.

**Warning:** `TreeSet` is not a way to "sort and keep all elements" if the comparator yields `compare == 0` for distinct records. If every element must be preserved, use a `List` + `sorted`, or add an appropriate tie-breaker.

## 16. What Does "Comparator Consistent with Equals" Mean?

A comparator is **consistent with equals** when:

\[
compare(a,b)=0\quad\Longleftrightarrow\quad a.equals(b)
\]

for all relevant values.

For `record Customer(String id, String name)`, default equality checks both `id` and `name`. A comparator on `name` alone is inconsistent with equality.

~~~java
record Customer(String id, String name) {}

Customer a = new Customer("C-1", "An");
Customer b = new Customer("C-2", "An");

Comparator<Customer> byName =
    Comparator.comparing(Customer::name);

System.out.println(a.equals(b)); // false
System.out.println(byName.compare(a, b) == 0); // true
~~~

The `SortedSet`/`SortedMap` contract obeys the `Comparator`, so **set/map behavior may diverge from general `Set`/`Map` intuition when the comparator is inconsistent with equals**.

### Do Not Assume Adding `id` Always Guarantees Consistency with Equals

~~~java
Comparator<Customer> byNameThenId =
    Comparator.comparing(Customer::name)
        .thenComparing(Customer::id);
~~~

For the current record containing exactly two non-null fields `id` and `name`, this comparator covers both components, so `compare == 0` matches record state equality. However, if a `region` field is later added to the record without updating the comparator, consistency breaks again.

**Keep comparators synchronized with the equality definition the API requires**, rather than treating a tie-breaker as a universal cure.

## 17. `TreeMap` Also Merges Keys Using Its Comparator

~~~java
import java.util.Comparator;
import java.util.Map;
import java.util.TreeMap;

Map<String, Integer> quantities =
    new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

quantities.put("sku-a", 1);
quantities.put("SKU-A", 2);

System.out.println(quantities.size()); // 1
System.out.println(quantities.get("sku-a")); // 2
~~~

`TreeMap` treats `"sku-a"` and `"SKU-A"` as the same key under its comparator (even though `String.equals` is case-sensitive), so the second `put` replaces the value of the matching entry.

**Keep in mind:** the retained key object may remain the first key inserted rather than automatically switching to the canonical casing of the newer key. When canonical `"SKU-A"` is required, **normalize before inserting into the map** instead of expecting the comparator to change representation.

## 18. `TreeSet` and `HashSet` Can Produce Different Sizes

~~~java
import java.util.HashSet;
import java.util.TreeSet;

record Ticket(String id, int priority) {}

Ticket a = new Ticket("T-1", 5);
Ticket b = new Ticket("T-2", 5);

HashSet<Ticket> hash = new HashSet<>();
hash.add(a);
hash.add(b);

TreeSet<Ticket> tree = new TreeSet<>(
    Comparator.comparingInt(Ticket::priority)
);
tree.add(a);
tree.add(b);

System.out.println(hash.size()); // 2
System.out.println(tree.size()); // 1
~~~

There is no runtime error here: both structures are faithfully honoring **their own contracts for equivalence**.

**The bug lies in design if callers assume both structures share the same semantics for "duplicate ticket."** In real systems, priority is often mutable and should not define ticket uniqueness.

## 19. A Sorted Set Is Not a Sorted List

| API | Keeps Equal/Tied Duplicates? | Ordering Rule | Use When |
|---|---|---|---|
| `List.sort(c)` | Yes, keeps element count | Comparator | Sorting a mutable list |
| `Stream.sorted(c)` | Yes | Comparator, stable if ordered | Non-mutating pipeline |
| `TreeSet(c)` | No, merges `compare == 0` | Comparator | Unique elements maintained in that order |
| `HashSet` | No, merges `equals` | No order guarantee | Membership by equality |
| `LinkedHashSet` | No, merges `equals` | Insertion order | Unique elements in first-seen order |

A report table displaying 5 rows with the same priority requires **5 rows after sorting**, not a `TreeSet` retaining one representative per priority.

~~~java
List<Ticket> sortedTickets =
    List.of(a, b).stream()
        .sorted(Comparator.comparingInt(Ticket::priority))
        .toList();

System.out.println(sortedTickets.size()); // 2
~~~

## 20. Deduplicating by Business Key Is a Different Transformation

Suppose:

~~~java
record OrderVersion(
    String orderId,
    long revision,
    String status
) {}
~~~

Input list:

~~~text
ORD-7 / rev=1 / DRAFT
ORD-8 / rev=1 / DRAFT
ORD-7 / rev=2 / APPROVED
~~~

These are **three snapshots**, representing **two order entities** when `orderId` is the domain key.

~~~java
List<OrderVersion> versions = List.of(
    new OrderVersion("ORD-7", 1, "DRAFT"),
    new OrderVersion("ORD-8", 1, "DRAFT"),
    new OrderVersion("ORD-7", 2, "APPROVED")
);

System.out.println(
    versions.stream().distinct().count()
); // 3
~~~

To retain a single snapshot for `ORD-7`, we must first decide: **keep the first, keep the last, keep the highest revision, or report a duplicate error?**

## 21. Deduplicating by Key: Keeping the First Element

A loop-based helper:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;

static <T, K> List<T> distinctByKeyFirst(
    List<T> input,
    Function<? super T, ? extends K> keyOf
) {
    Set<K> seen = new HashSet<>();
    List<T> output = new ArrayList<>();

    for (T item : input) {
        K key = keyOf.apply(item);
        if (seen.add(key)) {
            output.add(item);
        }
    }
    return List.copyOf(output);
}
~~~

~~~java
List<OrderVersion> firstSnapshots =
    distinctByKeyFirst(versions, OrderVersion::orderId);

System.out.println(firstSnapshots);
// ORD-7 rev1; ORD-8 rev1.
~~~

**Helper contract:**

- Traverses `List` from start to end.
- Each newly encountered key adds one item.
- Keeps the **first object** per key.
- Output preserves encounter order of first-seen keys.
- In this example helper, `HashSet` permits null keys whereas `List.copyOf` rejects null elements; production code should specify non-null inputs clearly.

**Key point:** mutable `seen` and `output` are **local state** confined to each helper invocation, not static/shared state.

## 22. Why Avoid a Stateful Predicate in `parallelStream`?

A trick often seen online:

~~~java
// Anti-pattern in parallel pipelines:
// Set<String> seen = new HashSet<>();
// versions.parallelStream()
//     .filter(v -> seen.add(v.orderId()))
//     .toList();
~~~

Problems:

1. `HashSet` is **not thread-safe** for concurrent writes.
2. Even with a concurrent set, **which representative wins** depends on execution scheduling, not guaranteed encounter order.
3. Stateful `filter` introduces side effects that make pipelines hard to reason about and test.
4. Optimizations like short-circuiting, reordering, or parallelism can change callback order/count.

**Correct approach:** when *first by encounter order* is required, use a straightforward sequential loop or a `LinkedHashMap` with a merge policy. For parallel reduction, design a collector with proper combining semantics and a representative selection policy independent of thread scheduling.

## 23. `LinkedHashMap` and a Keep-First Merge Policy

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, OrderVersion> firstById =
    new LinkedHashMap<>();

for (OrderVersion item : versions) {
    firstById.putIfAbsent(item.orderId(), item);
}

List<OrderVersion> unique =
    List.copyOf(firstById.values());
~~~

`LinkedHashMap` preserves insertion order by default. `putIfAbsent` keeps the existing value once a key is present (assuming non-null values). Hence `unique` retains the first representative in first-seen key order.

**Streams are not mandatory at all costs.** A five-line loop can express deduplication and ordering policy more clearly than deeply nested generic collectors.

## 24. Keeping the Latest Version by Revision

If the requirement is **keeping the highest-revision snapshot per order**, `putIfAbsent` is business-incorrect. We need a merge rule:

~~~java
static OrderVersion newer(
    OrderVersion a,
    OrderVersion b
) {
    return a.revision() >= b.revision() ? a : b;
}
~~~

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, OrderVersion> latestById =
    new HashMap<>();

for (OrderVersion item : versions) {
    latestById.merge(
        item.orderId(), item, (a, b) -> newer(a, b)
    );
}
~~~

`newer` is the helper from above and must sit in the same class or accessible scope. The lambda `(a,b) -> newer(a,b)` can become a method reference `ClassName::newer` when placed inside an actual utility class.

**Tie policy must be decided:** for equal `orderId` and equal `revision` with differing state, the snippet keeps the existing entry. If sourced from a DB or event log, same revision with different state may indicate **data conflict** and should error rather than arbitrarily picking one copy.

## 25. Defining Clean Merge Algebra Before Parallelizing

When a collector executes in parallel, merges for the same key may happen in varying orders.

For results to be **independent of merge grouping order**, the merge function should satisfy suitable algebraic laws:

- **Associative:** `merge(merge(a,b),c)` equivalent to `merge(a,merge(b,c))`.
- **Commutative** when input order carries no meaning: `merge(a,b)` equivalent to `merge(b,a)`.
- **Idempotent** if duplicates of the exact same record must not alter results: `merge(a,a)=a`.

Selecting the **highest revision** can be associative and commutative if every revision identifies a single snapshot or ties are resolved by a **deterministic total rule** (for instance, a domain-meaningful tie-breaker).

By contrast, `(a,b)->a` (keep first) is **not commutative**, so preserving "first" requires preserving encounter order rather than claiming arbitrary parallel execution will always pick the first representative.

## 26. `Collectors.toMap` Needs a Duplicate-Key Strategy

~~~java
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, OrderVersion> map = versions.stream()
    .collect(Collectors.toMap(
        OrderVersion::orderId,
        Function.identity(),
        (existing, incoming) -> newer(existing, incoming)
    ));
~~~

The three arguments are:

1. **Key** extractor.
2. **Value** extractor.
3. **Merge function** when two elements share a key.

Omitting the merge function:

~~~java
// Throws IllegalStateException since ORD-7 appears twice:
// versions.stream().collect(
//     Collectors.toMap(OrderVersion::orderId,
//                      Function.identity())
// );
~~~

**Do not blindly assume duplicate keys are errors** or **that duplicates can be ignored**: selecting the `toMap` overload must follow the domain contract.

## 27. `toMap` Does Not Guarantee Order Without a Map Supplier

~~~java
Map<String, OrderVersion> latestInKeyOrder =
    versions.stream().collect(Collectors.toMap(
        OrderVersion::orderId,
        Function.identity(),
        (existing, incoming) -> newer(existing, incoming),
        LinkedHashMap::new
    ));
~~~

With an ordered sequential stream, `LinkedHashMap` records keys in first-insertion order. Distinguish:

- **Key ordering** inside the map.
- **Which value representative** wins during merging.
- **Input order** when operations run in parallel or lack encounter order.

`HashMap` makes no output ordering promise; `LinkedHashMap` honors insertion order. When **sorted business-key order** is needed, explicitly sort after merging.

## 28. `groupingBy`: Preserving Data Before Choosing

~~~java
Map<String, List<OrderVersion>> versionsById =
    versions.stream().collect(
        Collectors.groupingBy(OrderVersion::orderId)
    );
~~~

`groupingBy` retains **all records in each group**. It fits situations where you need to:

- Check duplicates for conflicts.
- Compare historical revisions.
- Compute per-group counts, sums, min/max, or percentiles.
- Select the latest snapshot only after checking invariants.

**Unlike `distinct`/`toMap`:** `groupingBy` does not discard records during grouping, avoiding information loss when duplicate handling policies are nuanced.

### Do Not Confuse `groupingBy` and `distinct`

~~~text
Input: ORD-7 rev1, ORD-8 rev1, ORD-7 rev2

groupingBy(orderId):
 ORD-7 -> [rev1, rev2]
 ORD-8 -> [rev1]

distinctByKeyFirst(orderId):
 [ORD-7 rev1, ORD-8 rev1]

latestById(orderId):
 ORD-7 -> rev2
 ORD-8 -> rev1
~~~

These represent **three distinct business outcomes**.

## 29. `BigDecimal`: Numerically Equal Yet Not `equals`

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));        // false
System.out.println(a.compareTo(b) == 0); // true
~~~

`BigDecimal.equals` checks both **value and scale**; `compareTo` compares **numerical value**.

This has direct consequences:

~~~java
List<BigDecimal> values = List.of(a, b);

System.out.println(
    values.stream().distinct().count()
); // 2

System.out.println(
    new java.util.HashSet<>(values).size()
); // 2

System.out.println(
    new java.util.TreeSet<>(values).size()
); // 1
~~~

Because `BigDecimal`'s natural ordering via `compareTo` is **inconsistent with equals**. None of the three APIs is "wrong"; they are applying **two different equivalence relations**.

## 30. Under Which Contract Should `BigDecimal` Be Normalized?

If the domain considers `1.0` and `1.00` the same monetary quantity, you can introduce a domain value object enforcing a canonicalization policy.

~~~java
record DecimalMeasure(BigDecimal value) {
    DecimalMeasure {
        java.util.Objects.requireNonNull(value, "value");
        value = value.stripTrailingZeros();
    }
}
~~~

~~~java
DecimalMeasure m1 =
    new DecimalMeasure(new BigDecimal("1.0"));
DecimalMeasure m2 =
    new DecimalMeasure(new BigDecimal("1.00"));

System.out.println(m1.equals(m2)); // true
~~~

However, `stripTrailingZeros` alters **scale**, scientific notation formatting in `toString`, and representation of zero. Never apply it blindly when **decimal precision carries meaning** (quoted prices, instrument precision, display formatting contracts).

**A monetary system** should choose minor units (cents) or an explicit currency scale policy, rather than redefining `equals` to delegate to `compareTo` while forgetting the `hashCode` contract.

## 31. `Double`: `NaN`, Signed Zero, and Avoiding Epsilon in `equals`

~~~java
double x = 0.1 + 0.2;
double y = 0.3;

System.out.println(x == y); // false
~~~

With `NaN`:

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false
System.out.println(Double.valueOf(nan).equals(nan)); // true
~~~

And signed zero:

~~~java
System.out.println(0.0 == -0.0); // true
System.out.println(
    Double.valueOf(0.0).equals(Double.valueOf(-0.0))
); // false
~~~

**Important distinction:** primitive `==`, boxed `Double.equals`, and natural ordering behave differently on special floating-point values.

A deceptively simple "fix":

~~~java
// Anti-pattern for equals/hashCode:
// boolean equalsApprox(double a, double b) {
//     return Math.abs(a - b) < 0.1;
// }
~~~

An epsilon "approximately equal" relation is **generally non-transitive**. For instance:

~~~text
a = 0.00
b = 0.06
c = 0.12

|a-b| < 0.1 : true
|b-c| < 0.1 : true
|a-c| < 0.1 : false
~~~

It is unsuitable for `equals` on hash keys or equivalence in `distinct`.

**Better:** keep `equals` exact and stable, and provide a separate helper such as `approximatelyEqual(a,b,tolerance)` for numerical calculations.

## 32. Unicode Strings: Looking Identical Does Not Guarantee `equals`

Accented characters can be represented as:

~~~java
String composed = "\u00E9";  // é - single code point.
String decomposed = "e\u0301"; // e + combining acute.

System.out.println(composed.equals(decomposed)); // false
~~~

To human eyes both render as "é," yet their **code unit sequences differ**.

~~~java
import java.text.Normalizer;

String a = Normalizer.normalize(
    composed, Normalizer.Form.NFC
);
String b = Normalizer.normalize(
    decomposed, Normalizer.Form.NFC
);

System.out.println(a.equals(b)); // true
~~~

**NFC** is a common Unicode normalization form, but it must be applied at the **right boundary**:

- For human names, folding canonically equivalent sequences is often helpful.
- For technical identifiers, passwords, cryptographic signatures, URLs, or byte-exact data, unrequested normalization can alter meaning or break verification.
- Do not confuse NFC with stripping accents, removing spaces, or lowercasing; those are **separate rules**, not side effects of NFC.

## 33. Case-Insensitive Equality Is More Than `toLowerCase`

~~~java
String a = "SKU-A";
String b = "sku-a";
System.out.println(a.equals(b)); // false
~~~

If SKU is defined **case-insensitively** over ASCII letters:

~~~java
static String canonicalSku(String raw) {
    String canonical = java.util.Objects.requireNonNull(raw)
        .strip()
        .toUpperCase(java.util.Locale.ROOT);

    if (!canonical.matches("SKU-[A-Z0-9]+")) {
        throw new IllegalArgumentException("invalid SKU");
    }
    return canonical;
}
~~~

`Locale.ROOT` avoids dependence on the host's default locale. Still, general Unicode uppercasing/case folding has edge cases that can alter string length or violate identifier rules.

**Proper rule:** define the *allowed character set, canonicalization, and uniqueness scope* of the **SKU domain itself**, rather than scattering default-locale `toLowerCase()` calls and hoping equality stays consistent.

## 34. `Collator`: Language Ordering Is Not Record Duplication

~~~java
import java.text.Collator;
import java.util.Locale;

Collator collator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

List<String> names = List.of("An", "Ánh", "Ân", "Bình");
List<String> sortedNames = names.stream()
    .sorted(collator::compare)
    .toList();
~~~

`Collator` enables sorting according to locale **collation rules**, configured by strength and decomposition. However:

- Results depend on locale, configuration, and runtime collation data.
- At strengths ignoring accent or case differences, the comparator can return **0 for strings unequal under `String.equals`**.
- `TreeSet<>(collator)` can silently drop distinct names due to `compare == 0`, even when users merely asked to **sort in Vietnamese alphabetical order**.

**Clean layering:** use **IDs/canonical keys** for deduplication, and use **collators** for display sorting. Keep these two policies separate unless the domain explicitly equates collation-equivalent strings as the same entity.

## 35. Normalize Before or After Deduplication/Sorting?

Given:

~~~text
  sku-a
SKU-A
sku-b
~~~

If the domain rule is trim + uppercase for SKU matching, the desired pipeline is:

~~~text
raw input
   |
   v
validate + canonicalize
   |
   v
deduplicate by canonical key
   |
   v
sort by business display order
~~~

Deduplicating **before** normalizing treats `" sku-a "` and `"SKU-A"` as distinct under `String.equals`, failing to merge duplicates. Normalizing **afterwards** into map keys requires deduplicating again.

### Yet Normalization Is Not Always Safe

For externally issued case-sensitive IDs:

~~~text
abc-1
ABC-1
~~~

may be **two completely distinct IDs**. Uppercasing and merging them is a severe business defect.

**Name canonicalization rules after the domain**, such as `canonicalSku`, instead of writing a system-wide `normalizeAllStrings` helper.

## 36. Do Not Lose Audit Context During Normalization

An ingested record:

~~~text
rawSku = " sku-a "
canonicalSku = "SKU-A"
~~~

Depending on the product, preserve both:

~~~java
record ImportedSku(
    String originalText,
    String canonicalSku
) {}
~~~

Each serves a distinct role:

- `originalText` supports troubleshooting input issues, auditing, and parser debugging.
- `canonicalSku` supports membership and deduplication under the domain contract.

When handling sensitive data, retaining raw input must also follow **appropriate retention and security policies**—never store raw input indiscriminately merely for debugging convenience.

## 37. Mutable Keys Make `HashSet`, `TreeSet`, and `Map` Hazardous

~~~java
import java.util.HashSet;
import java.util.Set;

final class MutableCode {
    String code;

    MutableCode(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableCode that
            && java.util.Objects.equals(code, that.code);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}

MutableCode key = new MutableCode("A");
Set<MutableCode> set = new HashSet<>();
set.add(key);
key.code = "B";
~~~

After mutating the field used for hashing/equality, `set.contains(key)` **can return false** even though the object reference remains inside the set: it sits under the old bucket hash while lookup probes the new hash.

In a `TreeSet`, mutating comparison fields after insertion corrupts internal tree ordering, making lookups and removals unpredictable.

**Prevention:** use immutable value objects/records with stable components. Remember that `record` is only **shallowly immutable**, so a mutable `List` component still destabilizes equality and hashing without defensive copying.

## 38. A Record Holding a Mutable `List` Can Still Be an Unstable Key

~~~java
record GroupKey(List<String> labels) {}

List<String> source = new java.util.ArrayList<>(
    List.of("A")
);

GroupKey bad = new GroupKey(source);
source.add("B");
~~~

`GroupKey.hashCode` depends on the list and changes after external mutation.

~~~java
record SafeGroupKey(List<String> labels) {
    SafeGroupKey {
        labels = List.copyOf(labels);
    }
}
~~~

With immutable `String` elements, `SafeGroupKey` maintains stable hash/equality over the snapshotted list. If elements themselves are mutable (e.g., DTOs holding arrays), **deeper defensive copying** is needed.

**Practical rule:** never allow fields contributing to `equals`/`hashCode` or `Comparator` to mutate while an element resides in a set or map.

## 39. Mutable State Inside a Comparator Breaks Ordering

Anti-pattern:

~~~java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

Comparator<String> unstable =
    (a, b) -> {
        int n = calls.incrementAndGet();
        return n % 2 == 0
            ? a.compareTo(b)
            : b.compareTo(a);
    };
~~~

The comparison outcome between the same two values flips depending on **how many times the comparator has been called**. This breaks consistency and can cause sorting to yield garbage ordering or throw contract exceptions.

A comparator should be a **deterministic function** of stable data fields. Never read clocks, randomness, database state, or mutate elements inside a comparator.

## 40. Ordering Stability vs. Output Immutability

~~~java
List<String> mutable = new java.util.ArrayList<>(
    List.of("C", "A", "B")
);

mutable.sort(Comparator.naturalOrder());
System.out.println(mutable); // [A, B, C]
~~~

`List.sort` **mutates the receiver list**. It is a side-effecting operation on that collection, even when the comparator itself is pure.

~~~java
List<String> original = List.of("C", "A", "B");
List<String> sortedCopy = original.stream()
    .sorted()
    .toList();

System.out.println(original);   // [C, A, B]
System.out.println(sortedCopy); // [A, B, C]
~~~

`Stream.toList()` (Java 16+) returns an **unmodifiable** list. However, an "unmodifiable list" does not imply **deep immutability** if the contained elements are mutable objects.

### What About `Collectors.toList()`?

`Collectors.toList()` makes **no guarantee** in its contract regarding exact collection type or mutability. When an immutable result is needed at a boundary, use `Stream.toList()` or `Collectors.toUnmodifiableList()`, while also verifying null policy and element immutability.

## 41. Nulls Change Collection Policies

APIs do not treat `null` uniformly:

~~~java
List<String> mixed =
    new java.util.ArrayList<>();
mixed.add("A");
mixed.add(null);
~~~

Key differences:

- `HashSet` and `LinkedHashSet` can store **one null**.
- `TreeSet` with natural ordering generally rejects `null`, since natural comparison does not define null ordering.
- `Stream.toList()` allows null elements in its result; `List.copyOf` and `Collectors.toUnmodifiableList` reject nulls.
- `Collectors.toMap` requires checking null keys/values according to the collector and map supplier; never rely on implicit behavior if external data may contain nulls.

When sorting nullable values is genuinely required:

~~~java
Comparator<String> nullFirst =
    Comparator.nullsFirst(Comparator.naturalOrder());

List<String> sorted = mixed.stream()
    .sorted(nullFirst)
    .toList();
~~~

**Never treat null as a valid SKU/ID solely so a collection stops throwing.** Missing or invalid IDs should be handled properly during parsing and validation.

## 42. Sorting Strings vs. Sorting Numbers Can Differ

~~~java
List<String> rawIds =
    List.of("2", "10", "1");

System.out.println(
    rawIds.stream().sorted().toList()
); // [1, 10, 2] (lexicographic)
~~~

If the strings actually represent integers:

~~~java
List<String> numericOrder = rawIds.stream()
    .sorted(Comparator.comparingInt(
        (String raw) -> Integer.parseInt(raw)
    ))
    .toList();

System.out.println(numericOrder); // [1, 2, 10]
~~~

**Note:** the comparator above invokes `Integer.parseInt` repeatedly on every comparison and can throw `NumberFormatException` mid-sort. For large inputs or dirty data, **parse and validate once into typed values** and sort by the numeric field rather than re-parsing inside the comparator.

## 43. Expensive Key Extraction Should Use Decorated Values

Suppose computing a sort key requires parsing strings or running an expensive calculation:

~~~java
record Decorated<T, K>(T original, K sortKey) {}
~~~

One pattern:

~~~java
List<Decorated<String, Integer>> decorated =
    rawIds.stream()
        .map(id -> new Decorated<>(
            id, Integer.parseInt(id)
        ))
        .toList();

List<String> result = decorated.stream()
    .sorted(Comparator.comparingInt(
        (Decorated<String, Integer> entry) -> entry.sortKey()
    ))
    .map(Decorated::original)
    .toList();
~~~

This is the **decorate → sort → undecorate** pattern. It:

- Computes each sort key **once**.
- Retains original values when needed for output.
- Enables upfront validation and error reporting prior to sorting.

**Trade-off:** allocates intermediate wrapper objects. For large workloads, benchmark whether saved key-extraction cost outweighs allocation overhead.

## 44. Deduplication and Sorting Do Not Commute in General

Given:

~~~text
A: id=X, score=20
B: id=Y, score=30
C: id=X, score=50
~~~

If we run `distinctByKeyFirst(id)` before `sorted(score descending)`:

~~~text
Dedup first: [A(X,20), B(Y,30)]
Sort desc:   [B(Y,30), A(X,20)]
~~~

If we sort descending **first**, then deduplicate keep-first:

~~~text
Sort desc:   [C(X,50), B(Y,30), A(X,20)]
Dedup first: [C(X,50), B(Y,30)]
~~~

The results differ because **the selected representative for ID X changes**. Collection transformations cannot be arbitrarily reordered when their outcome depends on ordering or selection rules.

### When Can Their Order Be Changed?

If a merge rule selects the **highest revision** independently of encounter order, followed by sorting by name, deduplication and sorting may sometimes be arranged accordingly. Even then, verify:

- Tie-breaking rules.
- Whether the comparator affects representative selection.
- Any side effects, nulls, or exceptions.
- Output encounter-order requirements.

**Never assume higher-order operations automatically commute.**

## 45. Case Study: Canonicalizing a Catalog and Picking Latest Product Snapshots

An import feed supplies product snapshots:

~~~text
SKU-A  revision=1   name="Hammer"      price=1200 priority=2
sku-b  revision=2   name="Pliers"      price= 900 priority=1
sku-a  revision=3   name="New Hammer"  price=1500 priority=2
SKU-C  revision=1   name="Saw"         price=2000 priority=1
SKU-B  revision=1   name="Old Pliers"  price= 850 priority=1
sku-c  revision=1   name="Saw"         price=2000 priority=1
~~~

We need to build the **active catalog**:

1. **Canonicalize `ProductId`**: strip whitespace and uppercase per the illustrative SKU rule.
2. **Do not treat differing revisions of the same ID as identical snapshots**, instead select the **active version** with the highest revision.
3. If **same ID + same revision + different content**, **report a conflict**; do not arbitrarily discard one.
4. If **same ID + same revision + same content**, treat as a valid retransmission and keep one.
5. Sort by **priority ascending**, then by `ProductId` so the output order is deterministic.
6. Do not mutate the source; return an **unmodifiable** list of immutable snapshots.

Expected output:

~~~text
SKU-B revision=2 priority=1
SKU-C revision=1 priority=1
SKU-A revision=3 priority=2
~~~

This is **deduplication by `ProductId` identity**, not by price, name, or priority. Two products with the same priority must both remain.

## 46. Design Value Objects Before Processing Collections

~~~java
import java.util.Locale;
import java.util.Objects;

record ProductId(String value) {
    ProductId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
            throw new IllegalArgumentException(
                "Invalid ProductId: " + value
            );
        }
    }
}
~~~

With this type:

~~~java
new ProductId(" sku-a ")
    .equals(new ProductId("SKU-A")); // true
~~~

`ProductId` is a value object representing the canonicalized business key. Each snapshot carries an ID and a revision:

~~~java
record ProductSnapshot(
    ProductId id,
    long revision,
    String displayName,
    long priceCents,
    int priority
) {}
~~~

**Note:** the snippet above only introduces the shape. The complete program adds constructor checks for nulls, revision, price, and priority. `ProductId` identifies the product; `revision` is a **snapshot version attribute**, not a distinct entity identity.

## 47. Merge Rules Need Explicit Preconditions

~~~java
static ProductSnapshot selectLatest(
    ProductSnapshot left,
    ProductSnapshot right
) {
    if (!left.id().equals(right.id())) {
        throw new IllegalArgumentException("Different IDs");
    }
    if (left.revision() > right.revision()) {
        return left;
    }
    if (left.revision() < right.revision()) {
        return right;
    }
    if (left.equals(right)) {
        return left;
    }
    throw new IllegalStateException(
        "Conflicting snapshots at same revision"
    );
}
~~~

Contract:

- Both inputs must share the **same `ProductId`**.
- Higher revision wins.
- Equal revision and equal content: keep one copy.
- Equal revision with differing content: **conflict**.

For **consistent datasets** (where each ID/revision maps to one payload), selecting the latest has deterministic semantics independent of input order. On conflicting data, it throws so the ingestion pipeline or operator can handle it.

### Why Not Silently Pick "Last" on Conflict?

If revisions support optimistic locking or versioned events, two different payloads at the same revision indicate **upstream data corruption**. Picking "last seen" hides the bug. If the business has an authoritative source priority or reliable timestamp to resolve conflicts, make that policy an **explicit named, tested rule**.

## 48. Complete Java 17 Code: `CollectionEqualityLab`

Save into `CollectionEqualityLab.java` for hands-on practice. This standalone Java 17 program implements a pipeline that **never mutates input**, validates inputs, and verifies behavior with built-in checks.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class CollectionEqualityLab {
    private CollectionEqualityLab() {}

    record ProductId(String value) {
        ProductId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
                throw new IllegalArgumentException(
                    "Invalid ProductId: " + value
                );
            }
        }
    }

    record ProductSnapshot(
        ProductId id,
        long revision,
        String displayName,
        long priceCents,
        int priority
    ) {
        ProductSnapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(displayName, "displayName");
            if (displayName.isBlank()
                    || revision < 0
                    || priceCents < 0
                    || priority < 0) {
                throw new IllegalArgumentException(
                    "Invalid ProductSnapshot"
                );
            }
        }
    }

    // This comparator is for SORTING the list, not defining
    // whole-snapshot equality or uniqueness keys in a TreeSet.
    static final Comparator<ProductSnapshot> DISPLAY_ORDER =
        Comparator.comparingInt(ProductSnapshot::priority)
            .thenComparing(p -> p.id().value());

    static ProductSnapshot selectLatest(
        ProductSnapshot a,
        ProductSnapshot b
    ) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (!a.id().equals(b.id())) {
            throw new IllegalArgumentException(
                "Cannot merge different ProductIds"
            );
        }
        if (a.revision() > b.revision()) {
            return a;
        }
        if (a.revision() < b.revision()) {
            return b;
        }
        if (a.equals(b)) {
            return a;
        }
        throw new IllegalStateException(
            "Conflicting snapshots for "
                + a.id() + " revision " + a.revision()
        );
    }

    static List<ProductSnapshot> catalog(
        List<ProductSnapshot> source
    ) {
        Objects.requireNonNull(source, "source");

        Map<ProductId, ProductSnapshot> byId =
            new LinkedHashMap<>();

        for (ProductSnapshot snapshot : source) {
            Objects.requireNonNull(snapshot, "snapshot");
            byId.merge(
                snapshot.id(),
                snapshot,
                CollectionEqualityLab::selectLatest
            );
        }

        // Snapshot into a new list without mutating source.
        List<ProductSnapshot> sorted =
            new ArrayList<>(byId.values());
        sorted.sort(DISPLAY_ORDER);
        return List.copyOf(sorted);
    }

    static void check(
        String context,
        Object expected,
        Object actual
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                    + "; actual=" + actual
            );
        }
    }

    static List<ProductSnapshot> sample() {
        return List.of(
            new ProductSnapshot(
                new ProductId("SKU-A"), 1,
                "Hammer", 1200, 2
            ),
            new ProductSnapshot(
                new ProductId("sku-b"), 2,
                "Pliers", 900, 1
            ),
            new ProductSnapshot(
                new ProductId("sku-a"), 3,
                "New Hammer", 1500, 2
            ),
            new ProductSnapshot(
                new ProductId("SKU-C"), 1,
                "Saw", 2000, 1
            ),
            new ProductSnapshot(
                new ProductId("SKU-B"), 1,
                "Old Pliers", 850, 1
            ),
            new ProductSnapshot(
                new ProductId("sku-c"), 1,
                "Saw", 2000, 1
            )
        );
    }

    static void testCorePipeline() {
        List<ProductSnapshot> input = sample();
        List<ProductSnapshot> result = catalog(input);

        check("output count", 3, result.size());
        check("first ID", new ProductId("SKU-B"),
            result.get(0).id());
        check("first revision", 2L,
            result.get(0).revision());
        check("second ID", new ProductId("SKU-C"),
            result.get(1).id());
        check("third ID", new ProductId("SKU-A"),
            result.get(2).id());
        check("third revision", 3L,
            result.get(2).revision());

        check("source remains unchanged", 6, input.size());
        check("determinism", result, catalog(input));

        try {
            result.add(input.get(0));
            throw new AssertionError(
                "Output must be unmodifiable"
            );
        } catch (UnsupportedOperationException expected) {
            // Expected: List.copyOf produces an unmodifiable list.
        }
    }

    static void testConflictDetection() {
        ProductSnapshot a = new ProductSnapshot(
            new ProductId("SKU-A"), 4, "Name A", 100, 1
        );
        ProductSnapshot b = new ProductSnapshot(
            new ProductId("sku-a"), 4, "Name B", 100, 1
        );

        try {
            catalog(List.of(a, b));
            throw new AssertionError("Conflict was ignored");
        } catch (IllegalStateException expected) {
            // Same ID + same revision + different state is invalid.
        }
    }

    static void testEqualityVsComparator() {
        record Ticket(String id, int priority) {}

        Ticket a = new Ticket("T-1", 5);
        Ticket b = new Ticket("T-2", 5);

        Set<Ticket> hash = new HashSet<>();
        hash.add(a);
        hash.add(b);

        Set<Ticket> tree = new TreeSet<>(
            Comparator.comparingInt(Ticket::priority)
        );
        tree.add(a);
        tree.add(b);

        check("HashSet uses equals", 2, hash.size());
        check("TreeSet uses compare=0", 1, tree.size());
        check("sorted List keeps both", 2,
            List.of(a, b).stream()
                .sorted(Comparator.comparingInt(
                    Ticket::priority
                ))
                .toList().size());
    }

    static void testBigDecimal() {
        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");

        check("BigDecimal equals", false, a.equals(b));
        check("BigDecimal comparison", 0, a.compareTo(b));
        check("distinct by equals", 2,
            List.of(a, b).stream().distinct().toList().size());
        check("TreeSet by compareTo", 1,
            new TreeSet<>(List.of(a, b)).size());
    }

    public static void main(String[] args) {
        testCorePipeline();
        testConflictDetection();
        testEqualityVsComparator();
        testBigDecimal();

        for (ProductSnapshot product : catalog(sample())) {
            System.out.println(
                product.id().value()
                    + " rev=" + product.revision()
                    + " priority=" + product.priority()
            );
        }
        System.out.println("All collection checks passed");
    }
}
~~~

### Expected Key Output

~~~text
SKU-B rev=2 priority=1
SKU-C rev=1 priority=1
SKU-A rev=3 priority=2
All collection checks passed
~~~

**Design properties:**

- `ProductId` canonicalizes input values, so `"sku-a"` and `"SKU-A"` share the same domain identity.
- `ProductSnapshot` is an immutable record; whole-snapshot equality compares **all components**.
- `LinkedHashMap` groups by `ProductId`, independent of price, name, or priority.
- `selectLatest` preserves the newest revision and **never swallows conflicts**.
- `DISPLAY_ORDER` serves **`List.sort`**, never uniqueness filtering in a `TreeSet`.
- `catalog` returns a structurally unmodifiable list; original input is never mutated.

**Limitations:** the source here is assumed already parsed into valid records. A production ingestion pipeline must validate malformed lines, currency handling, transactions, authorization, cross-tenant duplicate IDs, and external failures before reaching the functional core.

## 49. Why Do Sorted Snapshots Still Preserve Identity Information?

In `CollectionEqualityLab`:

~~~java
static final Comparator<ProductSnapshot> DISPLAY_ORDER =
    Comparator.comparingInt(ProductSnapshot::priority)
        .thenComparing(p -> p.id().value());
~~~

This comparator creates a **deterministic display order** for the ID-deduplicated catalog. Two notes apply:

1. After merging, there is **only one snapshot per `ProductId`**, so `priority + ProductId` suffices to produce a deterministic sort.
2. If applied to a **list still holding multiple revisions of the same ID**, two snapshots with identical priority and ID will have `compare == 0` while `record.equals` differs. `List.sort` retains both; `TreeSet` would drop one, losing history.

**Good rule:** define the **unit of output** first. If you need "one row per product," merge by ID first, then sort. If you need "all revisions," do not merge; include `revision` in the comparator to express version order.

## 50. Correctness Proof of `selectLatest` per Group

For a `ProductId` having valid non-conflicting snapshots within each revision, let:

\[
r^\*=\max(r_1,r_2,\ldots,r_n).
\]

`selectLatest` retains the snapshot with the greater revision on each pairwise step. By induction:

- For a single snapshot, it trivially holds the maximum over one element.
- Assume after \(k\) snapshots, the accumulator holds the highest revision seen so far.
- Upon processing the \((k+1)\)-th snapshot, the function keeps the larger revision, so the new accumulator holds the maximum across all \(k+1\) elements.

Thus after scanning the group, the output holds revision \(r^\*\).

**Condition:** if two snapshots share the same ID + revision with differing payloads, our definition treats the data as invalid and **throws a conflict** rather than picking one arbitrarily. If downstream requires **keeping both for investigation**, use `groupingBy`/quarantine instead of forcing `selectLatest` to pick a single winner.

## 51. Stability Does Not Automatically Imply Object Immutability

Example:

~~~java
record RequestRecord(
    String id,
    List<String> tags
) {}
~~~

The `record` stores a final reference to `tags`, yet callers can mutate the underlying list externally, shifting `equals`/`hashCode` and causing `distinct` to behave inconsistently across runs.

~~~java
record StableRequest(
    String id,
    List<String> tags
) {
    StableRequest {
        java.util.Objects.requireNonNull(id, "id");
        tags = List.copyOf(tags);
    }
}
~~~

Because `tag` elements are immutable `String`s, this snapshot has stable equality over both `id` and `tags`. **Declaring an immutable key type** is insufficient if its components are still mutable objects.

## 52. Testing Pipelines with Two Kinds of Oracles

Different tests answer different questions:

**ID-set oracle:**

~~~text
Input IDs: A, B, A, C, B
Unique IDs expected: {A, B, C}
~~~

**Representative oracle:**

~~~text
A rev1, A rev3, B rev2, B rev1
Expected snapshots: A rev3, B rev2
~~~

If you only assert the result count is 2, an algorithm picking `A rev1` instead of `A rev3` still passes. You must verify the **exact chosen representative**, revision, tie policy, and display order.

**Cross-checking algorithms:** a group-based reference model and a merge-based implementation can be compared over controlled small inputs, though if both share a flawed merge policy, hand-worked independent examples are still essential.

## 53. Testing `equals` and `hashCode` Laws

For a value object like `ProductId`, you can verify:

~~~java
static void verifyProductIdLaws() {
    ProductId a = new ProductId("sku-a");
    ProductId b = new ProductId("SKU-A");
    ProductId c = new ProductId(" sku-a ");
    ProductId d = new ProductId("SKU-B");

    if (!a.equals(a)) {
        throw new AssertionError("reflexivity");
    }
    if (!a.equals(b) || !b.equals(a)) {
        throw new AssertionError("symmetry");
    }
    if (!(a.equals(b) && b.equals(c) && a.equals(c))) {
        throw new AssertionError("transitivity");
    }
    if (a.hashCode() != b.hashCode()) {
        throw new AssertionError("hash consistency");
    }
    if (a.equals(d) || a.equals(null)) {
        throw new AssertionError("wrong identity equality");
    }
}
~~~

This snippet is intended to live **inside `CollectionEqualityLab`**, where `ProductId` is a nested record. Testing a handful of values does not **prove** the contract for every input; property-based testing across diverse valid and invalid strings builds stronger confidence.

### Do Not Assert Invalid Laws

Never assert:

~~~java
// WRONG: There is no law saying unequal objects must have different hashes.
// assert !a.equals(b) => a.hashCode() != b.hashCode();
~~~

Hash collisions are permitted. Only the implication **equals ⇒ equal hash** is mandatory.

## 54. Testing a Comparator Across Triples

For a comparator `c`, minimally check:

~~~java
static <T> void verifyComparator(
    Comparator<? super T> comparator,
    List<T> values
) {
    for (T a : values) {
        for (T b : values) {
            int ab = Integer.signum(comparator.compare(a, b));
            int ba = Integer.signum(comparator.compare(b, a));
            if (ab != -ba) {
                throw new AssertionError("sign symmetry");
            }

            for (T c : values) {
                int bc = comparator.compare(b, c);
                int ac = comparator.compare(a, c);
                if (ab > 0 && bc > 0 && ac <= 0) {
                    throw new AssertionError("transitivity");
                }
                if (ab == 0) {
                    int s1 = Integer.signum(ac);
                    int s2 = Integer.signum(
                        comparator.compare(b, c)
                    );
                    if (s1 != s2) {
                        throw new AssertionError(
                            "zero-equivalence consistency"
                        );
                    }
                }
            }
        }
    }
}
~~~

This check takes \(O(n^3)\) time, suitable for **a small test dataset**. For a comparator performing I/O or mutating state, it can also expose inconsistency across calls, though it cannot guarantee catching every stateful bug.

### Comparison Sign Rather Than `-1`/`0`/`1`

A comparator may legitimately return `-200`, `0`, `100`. When verifying, check `Integer.signum` rather than demanding `-1` or `1` verbatim.

## 55. Property-Based Testing for Deduplication

For `distinctByKeyFirst` over a list with encounter order, key properties are:

1. **No two output elements share the same key.**
2. **Every input key** is represented in the output.
3. **The representative** for each key is its first occurrence in input.
4. **Key order** in output matches first-appearance order.
5. **Input is never mutated** and no shared static `seen` set exists.
6. **Idempotence** under a stable key extractor: deduplicating again leaves output unchanged.

Notation:

\[
D_k(D_k(xs))=D_k(xs)
\]

where \(D_k\) denotes keep-first deduplication by key \(k\).

### Test Example

~~~java
record Row(String id, int score) {}

List<Row> input = List.of(
    new Row("X", 2),
    new Row("Y", 3),
    new Row("X", 9)
);

List<Row> once = distinctByKeyFirst(input, Row::id);
List<Row> twice = distinctByKeyFirst(once, Row::id);

System.out.println(once.equals(twice)); // true
System.out.println(once);
// [Row[id=X, score=2], Row[id=Y, score=3]]
~~~

This requires keys to stay **stable** across evaluation. If the key extractor reads a clock or mutable state, idempotence can fail.

## 56. Testing Stable Sorting and Comparator-Equal Elements

~~~java
record WorkItem(String id, int priority) {}

List<WorkItem> input = List.of(
    new WorkItem("A", 2),
    new WorkItem("B", 1),
    new WorkItem("C", 2),
    new WorkItem("D", 1)
);

List<WorkItem> output = input.stream()
    .sorted(Comparator.comparingInt(WorkItem::priority))
    .toList();
~~~

Result:

~~~text
B(priority=1), D(priority=1),
A(priority=2), C(priority=2)
~~~

Because `input` is an ordered `List`, stable sorting keeps **B before D** and **A before C**.

A separate test should feed these items into a `TreeSet` with a `priority`-only comparator and verify it retains **only one representative per priority** — not to promote using `TreeSet` by priority, but to prove **a sorted set differs from stable list sorting**.

## 57. Testing Input Permutations with Deterministic Merging

With `selectLatest` on **consistent** data, the sorted catalog output should remain unchanged when the input list is permuted:

~~~text
Input A:
  SKU-A rev1, SKU-B rev2, SKU-A rev3

Input B:
  SKU-A rev3, SKU-A rev1, SKU-B rev2

Expected catalog:
  SKU-B rev2, SKU-A rev3
  (per test data display priority/id)
~~~

When choosing highest revision and sorting with a deterministic tie-breaker comparator, **input ordering no longer alters representative selection**.

### Critical Caveat

If **two snapshots share the same revision with differing content**, `catalog` must fail with a conflict under every permutation containing both, never outputting an arbitrary catalog depending on "which arrived first."

With a **keep-first** merge rule, permutation invariance **does not hold**; that is a different semantic choice. Never assert properties stronger than the contract.

## 58. Testing Duplication Across Multiple Levels

At minimum, distinguish five scenarios:

| Scenario | Expected Outcome in Case Study |
|---|---|
| Distinct IDs, identical price and priority | Keep **both products** |
| Same ID, different revisions | Keep **highest revision** |
| Same ID, same revision, same state | Collapse valid retransmission |
| Same ID, same revision, different state | Report **conflict** |
| Differing case that canonicalizes to same SKU | Same `ProductId` |

Additionally:

- Empty input list → empty output.
- Singleton → keeps that exact item.
- Malformed ID failing regex → constructor rejects.
- Negative price or negative revision → constructor rejects.
- Nulls in input → explicit validation policy.
- Different tenants if multi-tenant → **never** merge across tenants.

**The job of tests is to distinguish "duplicate record" from "duplicate identity,"** not just verify element counts after filtering.

## 59. Sorting and Deduplication at Scale

For \(n\) elements, typical costs are:

| Transformation | Typical/Expected Time | Extra Memory |
|---|---|---|
| `HashSet` membership/dedup | ~\(O(n)\) average with good hash | \(O(u)\) for \(u\) unique keys |
| `LinkedHashMap` representative selection | ~\(O(n)\) average | \(O(u)\) |
| `TreeSet` repeated inserts | ~\(O(n\log u)\) | \(O(u)\) |
| `List.sort`/`Stream.sorted` | Typically \(O(n\log n)\), implementation/input dependent | Depends on sort algorithm/buffer |
| `groupingBy` | ~\(O(n)\) average with hash | Can hold \(O(n)\) elements across groups |
| Expensive comparator | Multiplied by comparison count | Key decoration may pay off |

Avoid misunderstandings:

- Hash-based complexity **depends on hash/equality and collision distribution**; there is no guarantee of \(O(1)\) per operation on arbitrary adversarial inputs.
- Sorted streams require attention to dataset size and buffering; `sorted` is a **stateful intermediate operation** that cannot immediately stream items downstream.
- A list of millions of objects incurs significant GC and reference overhead.
- Parallel streams **do not automatically reduce total memory**; stateful operations often coordinate partial buffers across worker branches.

**Measure real workloads** with profiling or JMH once correctness is established; never change `equals` or retention policies merely for speed without honoring domain semantics.

## 60. `Stream.distinct` and Parallel Streams

`distinct` on **ordered parallel streams** must preserve **stability**: keeping the first element in encounter order per equality group. Maintaining that order across threads can impose substantial buffering and coordination overhead.

When source and domain semantics allow dropping encounter order:

~~~java
List<String> unique = input.parallelStream()
    .unordered()
    .distinct()
    .toList();
~~~

this relaxes ordering constraints in the pipeline, though you **must not rely on getting the "first" representative or a predictable output order**. Actual speedups vary with data sources and runtime behavior.

**Never insert `unordered()` just to go faster** if ordering carries business meaning (such as audit logs, event history, or "keep first per request").

## 61. When Does Parallel Deduplication Actually Fit?

Example: collecting the **set of unique `ProductId`s**:

~~~java
Set<ProductId> distinctIds = snapshots.parallelStream()
    .map(ProductSnapshot::id)
    .collect(java.util.stream.Collectors.toSet());
~~~

If only **membership/count** matters, without caring about order or first-seen representative, a parallel collector can be appropriate (subject to input size and overhead).

However, for picking **latest snapshots and detecting conflicts** across distributed batches:

- The merge function must have proper associative/combining semantics on consistent data.
- Identical revisions with differing payloads must raise a clear error.
- Behavior must be defined when one branch detects a conflict while peers are still executing.
- Memory must accommodate partial maps and combiner steps.
- Never write into an unsynchronized shared `HashMap` inside callbacks.

**Core trade-off:** performance optimizations must never alter equivalence relations, representative selection, or detection of corrupted data.

## 62. Common Anti-Patterns

| Anti-Pattern | Problem | Fix |
|---|---|---|
| Using `TreeSet` ordered only by score to keep all records | Drops `compare == 0` elements | Stable list sort or complete tie-breaker |
| Calling `distinct()` assuming it uses domain ID | Records may differ in other state | Key-based dedup with explicit policy |
| Overriding `Order.equals` by ID solely for a report | Breaks other value equality uses | Deduplicate in the pipeline |
| Overriding `equals` without `hashCode` | Breaks hash collections | Uphold both contracts |
| Using `a-b` in a comparator | Integer overflow flips signs | `Integer.compare` |
| Comparator calling random/clock | Inconsistent across comparisons | Pure function over stable data |
| Inserting mutable object into `HashSet` then mutating key | Hash changes, lookups fail | Immutable keys, defensive copies |
| Storing mutable sort-key objects in `TreeSet` | Corrupts tree invariant | Keep keys immutable while in set |
| Merging `BigDecimal` like primitives ignoring scale | `HashSet` vs. `TreeSet` diverge | Pick canonical semantics |
| Using epsilon inside `equals` | Breaks transitivity | Separate approximate comparison helper |
| Deduplicating Unicode before NFC when domain expects canonical | Misses canonical duplicates | Normalize at the boundary |
| Uppercasing every ID blindly | Merges distinct case-sensitive IDs | Choose canonicalization per domain |
| Calling `toLowerCase()` with default locale | Depends on machine locale | Use `Locale.ROOT` when rule warrants |
| Sorting by collation via `TreeSet` expecting all names kept | `compare == 0` drops distinct strings | Stable sort `List` |
| Using `toMap` without merge on duplicate keys | Throws duplicate-key exception | Explicitly choose conflict/first/latest |
| Using `(a,b)->a` merge and claiming "keep latest" | Actually keeps first | Compare revisions and handle ties |
| Filtering via mutable `seen` in parallel Stream | Races and nondeterministic choice | Sequential local loop or proper collector |
| Assuming sort-then-dedup equals dedup-then-sort | Representative selection can differ | Order operations according to policy |
| Calling `List.sort` thinking it is pure | Mutates the receiver list | Copy or use `Stream.sorted` |
| Assuming `Collectors.toList()` guarantees immutability | Mutability is unspecified | Use `Stream.toList` or `List.copyOf` |
| Assuming unequal hash codes imply distinct uniqueness | Hash collisions exist | Rely on `equals`, not hash alone |
| Testing only unique element count | May keep wrong revision/ID | Assert representatives and ties |
| Dropping duplicates before payload validation | Masks conflicting data | Validate/merge under clear policy |

## 63. Checklist for Inspecting a Pipeline on a New Dataset

Before choosing `distinct`, `TreeSet`, or `toMap`, write out a worked specification example:

~~~text
Input:
  Row(id=A, revision=1, priority=2)
  Row(id=B, revision=1, priority=1)
  Row(id=A, revision=3, priority=2)
  Row(id=C, revision=1, priority=1)

Identity key:
  id (canonicalized)

Representative selection:
  max revision; tie same content => accept;
  tie different content => conflict

Display order:
  priority ASC; id ASC

Output:
  B rev1 priority1
  C rev1 priority1
  A rev3 priority2
~~~

Then verify step by step:

1. Was raw input properly **parsed, validated, and canonicalized**?
2. What defines "duplicate": **`equals`, comparator equivalence, ID, or compound key**?
3. Which representative stays? **First, last, latest, max score, or duplicate error**?
4. On ties, does conflicting payload exist? Are tie-breakers needed?
5. Must **input order** be kept, or sorted by display key?
6. Must output be **unmodifiable** with immutable element snapshots?
7. Can inputs carry nulls, multiple locales, multiple tenants, or mutable objects?
8. Is parallelism needed; does merging obey suitable algebraic laws?
9. Do tests verify the **exact chosen representatives**, beyond element counts?
10. If sort and dedup trade places, would semantics change?

### Give Pipeline Steps Meaningful Names

Instead of:

~~~java
// Hard to see policies hidden in inline lambdas:
// input.stream().map(...).filter(...).collect(...)
~~~

name the stages:

~~~java
// Illustrative signatures:
// List<RawProduct> raw = readAtBoundary();
// List<ProductSnapshot> validated = parseProducts(raw);
// List<ProductSnapshot> latest = chooseLatestByProductId(validated);
// List<ProductSnapshot> displayed = sortForCatalog(latest);
~~~

Clear names let code review verify the **business policy** at each stage. Higher-order functions and Streams are tools—not substitutes for readable domain contracts.

## 64. Practice Exercises

**Exercise 1 — Four Comparison Relations.** Given `Order(id="A",total=10)` and `Order(id="A",total=20)` as two instances, how do `==`, `record.equals`, comparing `id`, and a `total`-only comparator behave differently?

**Exercise 2 — `equals` Contract.** State reflexivity, symmetry, transitivity, consistency, and null behavior. Why is "within epsilon" generally unsuitable for overriding `equals`?

**Exercise 3 — Hash Code Contract.** State the mandatory relationship between `equals` and `hashCode`. Must unequal objects always have distinct hash codes?

**Exercise 4 — `HashSet`.** Given `["B","A","B","C","A"]`, how many elements does a `HashSet` contain? Can you rely on its iterator order when exporting files?

**Exercise 5 — `LinkedHashSet`.** Use a fresh `LinkedHashSet` to deduplicate `["B","A","B","C","A"]`. What order results?

**Exercise 6 — `Stream.distinct`.** Given `Order("A",10)` and `Order("A",20)`, how many records does `stream.distinct()` retain? Why?

**Exercise 7 — Key-Based `distinct`.** Why doesn't Java `Stream.distinct()` accept a `keyExtractor` like `Order::id`? Write one way to deduplicate by ID keeping the first occurrence.

**Exercise 8 — Sorting Differs from `distinct`.** Given `[9,3,3,1]`, compare `sorted()`, `distinct()`, and `distinct().sorted()`.

**Exercise 9 — Comparator.** With `Comparator.comparingInt(String::length)`, is `compare("AB","CD")` zero or non-zero? What about `"AB".equals("CD")`?

**Exercise 10 — Comparator Overflow.** Why can `(a,b)->a-b` fail on `Integer`? Which API replaces it safely?

**Exercise 11 — Multi-Key Sort.** Write a comparator for `Employee(name,team,age)` sorting by team, then age ascending, then name. How are ties resolved?

**Exercise 12 — Stable Sort.** Given `Event(A,priority=2), Event(B,1), Event(C,2)`, what order does sorting by priority produce on an ordered stream?

**Exercise 13 — `TreeSet`.** Insert `"AB"` and `"CD"` into a `TreeSet` with a length-only comparator. What is the resulting size and why?

**Exercise 14 — `TreeMap`.** On `TreeMap<>(String.CASE_INSENSITIVE_ORDER)`, call `put("sku-a",1)` then `put("SKU-A",2)`. How many entries exist and what does `get("sku-a")` return?

**Exercise 15 — `HashSet` vs. `TreeSet`.** Given `Ticket("T1",5)` and `Ticket("T2",5)`, compare the sizes of `HashSet<Ticket>` and a priority-ordered `TreeSet<Ticket>`.

**Exercise 16 — Consistent with Equals.** State `compare(a,b)==0 ⇔ a.equals(b)`. Explain why a name-only comparator is inconsistent with `record Customer(id,name)`.

**Exercise 17 — Comparator Tie-Breaker.** Given `Comparator.comparing(Employee::team).thenComparing(Employee::name)`, does appending an ID tie-breaker automatically make a comparator consistent with every possible `Employee.equals`?

**Exercise 18 — Domain Keys.** Given `ORD-7 rev1`, `ORD-8 rev1`, and `ORD-7 rev2`, state the outputs for whole-record `distinct`, keep-first by ID, and keep-latest by revision.

**Exercise 19 — Latest vs. Conflict.** Two snapshots share ID and revision 5 with differing prices. Why is "keep last" dangerous? State the safe rule from the case study.

**Exercise 20 — `toMap`.** What happens when `Collectors.toMap(Order::id,Function.identity())` encounters a duplicate key? What must be added to pick a representative?

**Exercise 21 — `groupingBy`.** When is `groupingBy(Order::id)` better than dropping duplicates immediately? Name three analyses possible after grouping.

**Exercise 22 — Merge Algebra.** Distinguish associative, commutative, and idempotent. Why is `(a,b)->a` not commutative?

**Exercise 23 — `BigDecimal`.** For `new BigDecimal("1.0")` and `new BigDecimal("1.00")`, what do `equals` and `compareTo` return? How many elements do `HashSet`, `distinct`, and `TreeSet` keep?

**Exercise 24 — Canonical Decimals.** When can `stripTrailingZeros()` be used to canonicalize? Give one case where scale must not be stripped.

**Exercise 25 — `Double`.** Why is `0.1+0.2==0.3` false? How do `Double.NaN == Double.NaN` and `Double.valueOf(0.0).equals(-0.0)` behave?

**Exercise 26 — Epsilon.** Use `a=0.00`, `b=0.06`, `c=0.12`, and `epsilon=0.1` to show why approximate equality is not transitive.

**Exercise 27 — Unicode.** Given `"\u00E9"` and `"e\u0301"`, what does `String.equals` initially return? How can they match canonically when domain rules permit?

**Exercise 28 — Locale.** Why can uppercasing SKUs with the default locale fail? Does `Locale.ROOT` solve case folding for every domain ID automatically?

**Exercise 29 — `Collator`.** Should `TreeSet<>(Collator)` be used both to sort Vietnamese names and retain all distinct names? Why or why not?

**Exercise 30 — Mutable Keys.** A key object inside a `HashMap` has its hash-contributing field mutated. What happens on `get`, and how do you prevent it?

**Exercise 31 — Record with `List`.** Why might `record GroupKey(List<String> labels)` have an unstable hash code? Write a safe compact constructor assuming immutable `String` elements.

**Exercise 32 — Nulls.** Compare how `HashSet`, `List.copyOf`, and `Stream.toList()` treat null; what comparator wrapper handles nullable strings during sorting?

**Exercise 33 — Numeric String Sort.** Why does sorting `["2","10","1"]` as `String` give `["1","10","2"]`? When should parsing precede sorting?

**Exercise 34 — Decorate Pattern.** When sort keys require expensive parsing or computation, outline `decorate → sort → undecorate` and its benefits/trade-off.

**Exercise 35 — Pipeline Ordering.** With `A(id=X,score=20)`, `B(id=Y,score=30)`, `C(id=X,score=50)`, how does dedup-first then descending sort differ from descending sort then dedup-first?

**Exercise 36 — Case Study.** In the opening catalog, explain why `SKU-B rev2`, `SKU-C rev1`, and `SKU-A rev3` win, and state the final output order.

**Exercise 37 — Snapshot Equality.** Why shouldn't `ProductSnapshot` records sharing an ID with differing revisions be deduplicated via `record.equals`? When should both be kept?

**Exercise 38 — Sorting Comparator in Case Study.** Why does `DISPLAY_ORDER` (priority + `ProductId`) fit `List.sort` on the deduplicated catalog yet misbehave in a `TreeSet` storing multiple revisions?

**Exercise 39 — Idempotence.** State `D(D(xs))=D(xs)` for keep-first deduplication with a stable key extractor. What happens if the key depends on a clock?

**Exercise 40 — Comparator Properties.** List three law groups to check when testing a comparator, and explain why testing just three fixed values does not prove general correctness.

**Exercise 41 — Parallel Streams.** Why does `parallelStream().filter(item -> sharedHashSet.add(key))` fail to guarantee keeping the first element, even with a concurrent set?

**Exercise 42 — Encounter Order.** When is `unordered().distinct()` appropriate? Why avoid it when the first ingested record must win?

**Exercise 43 — Complexity.** Compare typical average complexities of hash dedup, sorting, and `groupingBy`; which retains all items across groups?

**Exercise 44 — Architecture Review.** A multi-tenant order ingestion system receives orders with revision, customer name, and amount. Design a pipeline selecting the latest snapshot per `(TenantId, OrderId)` sorted by display timestamp, naming at least five invariants and tests.

### Suggested Answers

1. As two distinct instances, `==` is false; record states differ so `equals` is false; `id` values are equal; a `total`-only comparator returns non-zero because 10 and 20 differ.
2. `x.equals(x)` true; symmetric; transitive; consistent while state is unchanged; `x.equals(null)` false. Epsilon allows `a≈b` and `b≈c` without `a≈c`, violating equivalence.
3. `a.equals(b) ⇒ a.hashCode()==b.hashCode()`. The converse is not required; hash collisions are valid.
4. 3 unique values. `HashSet` gives no iteration-order guarantee, so never rely on iterator order for export formats.
5. `[B,A,C]`: first-seen elements are preserved in insertion order.
6. Keeps 2 because the records differ in `total`, making `equals` false despite identical `id`.
7. Standard `Stream.distinct()` has no key-extractor overload. Use `LinkedHashMap.putIfAbsent(id, row)` or a sequential loop with a local `Set<K> seen`.
8. `sorted: [1,3,3,9]`; `distinct: [9,3,1]`; `distinct().sorted(): [1,3,9]`.
9. `compare==0` since both have length 2; `String.equals` is false due to different characters.
10. Subtraction can overflow and invert the sign. Use `Integer::compare` or `Comparator.comparingInt`.
11. `Comparator.comparing(Employee::team).thenComparingInt(Employee::age).thenComparing(Employee::name)`. Age breaks team ties; name breaks age ties.
12. `B,A,C` because priority sorting on an ordered stream is stable: tied A and C preserve relative input order.
13. Size 1 because `compare==0`, keeping one representative of the length-2 equivalence class.
14. One entry; value `2` because the case-insensitive comparator treats both keys as equivalent and the second `put` updates the value.
15. `HashSet` has size 2 by record `equals`; `TreeSet` has size 1 because priority `compare==0`.
16. When `compare==0` holds iff `equals` is true. Two customers with the same name and different IDs are unequal by record equality, yet a name-only comparator returns 0.
17. Not automatically. It is consistent only if the comparator covers every field participating in the type's equality definition, including as the type evolves.
18. `record.distinct` keeps all 3; keep-first by ID keeps `ORD-7 rev1` and `ORD-8 rev1`; keep-latest keeps `ORD-7 rev2` and `ORD-8 rev1`.
19. Same ID+revision with differing payload is a conflict; "keep last" hides inconsistency. `selectLatest` throws on same-revision differing state.
20. The two-argument overload throws `IllegalStateException` on duplicate keys. Add a merge function implementing **first/latest/conflict**.
21. When you need history, conflict inspection, occurrence counts, min/max revision stats, or group sums before picking a representative.
22. Associative: grouping does not alter result; commutative: swapping operands does not alter result; idempotent: merging a value with itself leaves it unchanged. `(a,b)->a` differs from `(b,a)->b` when `a≠b`.
23. `equals=false`; `compareTo=0`. `HashSet` and `distinct` keep 2; `TreeSet` keeps 1 because natural ordering uses `compareTo`.
24. When the domain treats differing scales with equal numerical value as identical. Never strip scale when trailing digits carry precision or formatting contract meaning.
25. Binary floating-point representation introduces rounding error; `NaN==NaN` is false; `Double.valueOf(0.0).equals(Double.valueOf(-0.0))` is false.
26. `|0.00-0.06|<0.1` and `|0.06-0.12|<0.1`, yet `|0.00-0.12|>=0.1`; relation lacks transitivity.
27. `equals` is false due to differing code points/units. Apply `Normalizer.normalize(value, Normalizer.Form.NFC)` to both sides when canonical equivalence is desired.
28. Default locale can alter case-conversion rules. `Locale.ROOT` removes host-locale dependence, yet does not define domain-specific Unicode/case-folding rules automatically.
29. No if you want to retain all distinct names: under certain collation strengths, `compare==0` can drop strings that differ under `String.equals`. Use `List.sort`/`Stream.sorted` with `Collator`.
30. The new hash differs from insertion hash, causing lookups to miss the key. Keep keys immutable and defensively copy components used in equality/hashing.
31. The list can mutate through external aliases. Use `GroupKey { labels = List.copyOf(labels); }` for immutable `String` elements.
32. `HashSet` allows one null, `List.copyOf` rejects nulls, `Stream.toList()` allows nulls; wrap sorting comparators with `Comparator.nullsFirst(...)` or `nullsLast(...)` per contract.
33. String sorting is lexicographic, placing `"10"` before `"2"`. When data represents numbers, parse/validate into numeric fields before sorting instead of re-parsing inside the comparator.
34. Wrap as `Decorated(original,key)`, sort by `key`, then map back to `original`; each key is computed once, at the cost of wrapper allocations.
35. Dedup-first → `[A(X,20),B(Y,30)]`, then sort desc → `[B,A]`. Sort desc first → `[C(X,50),B(Y,30),A]`, then dedup-first → `[C,B]`; X's representative changes.
36. A's highest revision is 3, B's highest is 2, C has identical rev1 retransmission collapsed to one. Sorting by priority ascending then ID yields `B,C,A`.
37. Record snapshots with differing revisions have different value equality; audit/history requires both. Active catalog generation merges by ID to select the latest.
38. Once each ID has a single entry, priority+ID yields a deterministic sort. With multiple revisions per ID/priority, `compare==0` holds across differing snapshots, causing `TreeSet` to drop history.
39. With stable keys and keep-first, a second dedup leaves output identical. If keys depend on clock/mutable state, equivalence classes shift across calls and idempotence fails.
40. Verify sign antisymmetry, transitivity, and congruence for `compare==0` (plus stability against state). Finite manual samples cannot cover the whole domain; use property-based generators for broader coverage.
41. Shared `HashSet` is not thread-safe; concurrent sets avoid structural races yet do not guarantee the first item in encounter order wins.
42. Only when encounter order and first-seen representative do not matter. If ordering carries business meaning, `unordered` can change outputs/representatives.
43. Hash dedup averages ~\(O(n)\) using \(O(u)\) key space; sorting typically takes \(O(n\log n)\); `groupingBy` can retain all \(n\) items across group lists.
44. Parse/validate `TenantId` and `OrderId`; key by composite `(tenant, id)`; pick max revision; fail on conflicting state at equal revision; sort by timestamp then `(tenant, id)` tie-breaker; test tenant isolation, ID canonicalization, revision selection, same-revision conflicts, timestamp ties, immutable output, nulls, parallel merges, and optimistic locking on writes.

## 65. Design Checklist for Deduplication and Sorting

1. **Goal:** Keep every ordered record or keep one representative per key?
2. **Equivalence relation:** `equals`, ID, compound key, or comparator equivalence?
3. **Domain identity:** Do equal names or amounts really denote the same entity?
4. **Hash contract:** Is `equals ⇒ same hashCode` upheld?
5. **Comparator laws:** Sign antisymmetry, transitivity, and `compare == 0` congruence?
6. **Comparator vs. equals:** Are they consistent whenever used with `TreeSet`/`TreeMap`?
7. **Tie-breakers:** Are enough keys included for deterministic required output?
8. **Sort stability:** Must relative input order be preserved across `compare == 0` ties?
9. **Encounter order:** Is the source ordered or unordered?
10. **`HashSet`:** Are you accidentally depending on iteration order?
11. **`LinkedHashSet`:** Used only when `equals` captures exact duplicate semantics?
12. **`TreeSet`:** Risk of dropping unequal records with `compare == 0`?
13. **`TreeMap`:** Risk of overwriting values when comparator equates distinct keys?
14. **`distinct`:** Clear that `distinct()` checks element `equals`, not an arbitrary key?
15. **Key extractor:** Is the business key explicitly defined and stable?
16. **Representative:** First, last, latest, max, or conflict explicitly specified?
17. **Revisions:** Newest selected accurately and ties handled?
18. **Grouping:** Need to inspect entire groups for errors before discarding duplicates?
19. **`toMap`:** Suitable duplicate-key merge function provided?
20. **Map order:** If order matters, `LinkedHashMap` or post-merge sort chosen?
21. **Canonicalization:** Normalized prior to deduplication per domain rules?
22. **Unicode:** NFC or another canonical equivalence rule required?
23. **Locale:** User-facing collation kept separate from identifier equality?
24. **`BigDecimal`:** Decided whether scale participates in equality?
25. **Floating point:** Avoided non-transitive epsilon `equals`?
26. **Mutable keys:** Key/hash/sort fields immutable while stored in collections?
27. **Defensive copy:** Records containing lists/maps/arrays protected from aliases?
28. **Nulls:** Consistent null handling across source and collectors?
29. **Output:** Unmodifiable list or intentionally mutable list?
30. **Purity:** Avoided shared `seen` state or I/O in comparators/callbacks?
31. **Parallelism:** Representative policy and encounter-order semantics preserved under parallel execution?
32. **Merge algebra:** Does merging satisfy appropriate associativity/commutativity?
33. **Complexity:** Do hashing, sorting, and grouping fit data scale limits?
34. **Testing:** Tested equality laws, comparators, key uniqueness, ties, and representatives?
35. **Oracles:** Independently verified business examples beyond mere item counts?
36. **Pipeline order:** Would swapping sort and dedup change which representative wins?
37. **Security/scope:** Could dedup accidentally merge IDs across tenants or namespaces?
38. **Maintainability:** Do function names like `selectLatestById`/`sortForDisplay` state intent directly?

## 66. Summary

**Deduplication** is more than calling `distinct()`, and **sorting** is more than calling `sorted()`. Each API establishes its own contract for **when two elements count as duplicates**, **how elements are ordered**, and **what gets kept or dropped**. `HashSet`, `LinkedHashSet`, and `Stream.distinct()` rely on element `equals`/`hashCode`; `TreeSet` and `TreeMap` use comparator `compare(a,b)==0` to define key equivalence classes; `List.sort` and `Stream.sorted` impose order without removing duplicates.

**Value equality is not always business identity.** Two snapshots sharing an ID can differ in revision or state; two customers with the same name remain two distinct people; two `BigDecimal` values equal under `compareTo` can differ under `equals`; visually identical Unicode strings may require canonicalization, yet wrong-domain normalization can accidentally merge distinct identifiers. Therefore, choosing keys and **merge policies** (first/latest/conflict) must originate from the data specification rather than Stream tricks.

**Stable sorting** preserves the relative order of `compare == 0` items on ordered sources, whereas **`TreeSet`** drops those extra items. Reordering `sorted` before or after dedup can change the **chosen representative**. Comparators must uphold ordering laws without overflow or shared mutable state; keys stored in hash or sorted collections must remain immutable. When using parallel Streams, relax encounter order only if the business contract permits, and ensure merge functions obey proper algebraic laws.

In the spirit of **FUNCTIONAL_PROGRAMMING**, a sound pipeline features **validated, properly canonicalized inputs**, **named equality relations and sorting criteria**, **an explicit duplicate-handling policy**, and **testable outputs safe from unintended mutation**. The catalog case study demonstrates deduplicating by typed ID, picking the highest revision, detecting conflicts, and sorting for display without losing business data. The goal is not chaining the maximum number of higher-order operations, but **accurately preserving what "same," "duplicate," and "comes before" mean in each data domain**.
