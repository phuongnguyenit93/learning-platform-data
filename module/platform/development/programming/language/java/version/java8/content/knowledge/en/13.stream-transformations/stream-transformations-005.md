# `distinct` and the `equals`/`hashCode` Contract in Java Streams

## 1. Goal and Problem to Solve

In Java Streams, `distinct()` is an **intermediate operation** used to remove elements considered **equal** according to `Object.equals(Object)`. On the surface, the operation looks very short:

~~~java
List<String> result = List.of("A", "B", "A", "C", "B")
        .stream()
        .distinct()
        .toList();

// [A, B, C]
~~~

However, the actual outcome with **custom objects** depends directly on how that class implements **`equals(Object)` and `hashCode()`**, whether state is mutated while the Stream is running, and whether the stream has an **encounter order**. These details determine the correctness of business deduplication, data quality, memory cost, parallel execution capability, and program stability.

This lesson belongs to **Stream Transformations** in the Java 8 module. `distinct()` has existed since Java 8 and remains supported in modern Java; the main runnable example uses Java 17+ to concisely and clearly demonstrate `record` and `Stream.toList()`.

After this lesson, you will be able to:

1. Explain precisely how `Stream.distinct()` determines "duplicates."
2. Distinguish **value equality** (`equals`) from **reference identity** (`==`), **hash collisions**, **sort order**, and **duplication by business key**.
3. State the full contract of `equals` and `hashCode`, and understand why both methods must be overridden **consistently**.
4. Apply `distinct()` to `String`, value objects, `record`, arrays, `BigDecimal`, `null` elements, and primitive streams.
5. Understand the **stability** of `distinct()` on ordered streams, and how **unordered/parallel** changes representative-selection guarantees.
6. Avoid mutating fields participating in `equals`/`hashCode` while a pipeline is processing.
7. Design **key-based deduplication** when an object should not define its equality solely by that key.
8. Choose `distinct`, `Set`, `toMap`, `groupingBy`, or data queries fitting the requirement rather than using one code pattern for every case.
9. Test results and contracts with a standalone Java 17+ program and reliable stdout.

**Key takeaway up front:** `distinct()` has no `Comparator` or key-extractor parameter. If you want to change the rule for "whether two objects count as duplicates," you must rely on **the element's own equality semantics** or design a different transformation/collector.

## 2. What Kind of Operation Is `distinct()`?

API signature:

~~~java
Stream<T> distinct()
~~~

According to the Java Stream Javadoc, it returns a Stream consisting of the **distinct elements according to `Object.equals(Object)`**. It is a **stateful intermediate operation**.

- **Intermediate**: calling `distinct()` alone does not create a result List and does not guarantee the source has been traversed. It needs a terminal operation such as `toList()`, `count()`, or `forEach(...)`.
- **Stateful**: to know whether an element has already appeared, the implementation must maintain information about seen values, or use an equivalent strategy complying with the specification.
- **Equality-based**: "duplicate" depends on the element's `equals`, **not** automatically on matching business ID, display name, or having identical `toString()` strings.
- **Ordered stream**: if the source has an encounter order, deduplication is stable: **keeps the first element in encounter order** of each equality group.
- **Unordered stream**: there is no guarantee which element in an equality group is kept.

Example:

~~~java
List<String> source =
        List.of("java", "stream", "java", "Java", "stream");

List<String> unique = source.stream()
        .distinct()
        .toList();

System.out.println(unique);
~~~

Result:

~~~text
[java, stream, Java]
~~~

`String.equals` is case-sensitive. Therefore `"java"` and `"Java"` are not equal; both are kept. Do not assume that "two strings saying the same word" means Java deduplicates case-insensitively on its own.

## 3. `equals` Is an Object Equivalence Relation

`Object.equals(Object)` describes when two objects are considered semantically equal. It is commonly overridden in **value objects** such as `String`, `Integer`, `BigDecimal`, `LocalDate`, or application classes.

The `equals` contract on non-null references includes:

| Property | Rule |
| --- | --- |
| Reflexive | `x.equals(x)` must return `true` |
| Symmetric | `x.equals(y)` and `y.equals(x)` must return the same result |
| Transitive | If `x.equals(y)` and `y.equals(z)`, then `x.equals(z)` |
| Consistent | Given unchanged relevant state, repeated calls must return the same result |
| Null | `x.equals(null)` must return `false` when `x` is non-null |

These requirements matter because `distinct()` relies on a coherent notion of "elements belonging to the same equivalence class." If `equals` is not symmetric or transitive, deduplication logic loses any reliable foundation.

### `==` Differs From `equals`

~~~java
String a = new String("Java");
String b = new String("Java");

System.out.println(a == b);      // false: two separate objects
System.out.println(a.equals(b)); // true: same content
~~~

For reference types, `==` compares **identity** (whether two references point to the exact same object); `equals` compares **equality per the class contract**. If a class does not override `equals`, the default implementation inherited from `Object` uses identity, so two different instances even with identical fields generally **will not** be dropped by `distinct` as duplicates.

Do not use `System.identityHashCode` as a value-based deduplication key. It has different semantics from a value object's `hashCode`, and identity hashes are not guaranteed unique across all objects either.

## 4. `hashCode` Is the Companion Contract to `equals`

`hashCode()` returns an `int` integer designed to support hash-based structures such as `HashMap` and `HashSet`.

Key contract:

> If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` **must** be `true`.

The converse is **not true**: two objects with the same hash code **are not necessarily equal**.

In addition, `hashCode` must remain consistent across calls as long as information used by `equals` is not modified during the application's execution.

### Why Does `distinct` Involve `hashCode` if the Javadoc Mentions `equals`?

The Javadoc defines **correctness in terms of `equals`**. Meanwhile, an implementation may use structures like hash tables to efficiently look up seen elements. If a class breaks the `equals`/`hashCode` contract, actual results from hashing-dependent algorithms and collections can be wrong, even for objects that should have been considered duplicates.

Therefore, **always override `hashCode` alongside `equals`** when defining value equality. Never rely on a particular JDK version accidentally behaving as expected on a class with a broken hash contract.

### Hash Collisions Are Valid

The two Strings `"Aa"` and `"BB"` share the same `hashCode` in Java, yet:

~~~java
"Aa".equals("BB") // false
~~~

So:

~~~java
long count = Stream.of("Aa", "BB")
        .distinct()
        .count();

// count == 2
~~~

This is an important illustration: `distinct()` does not simply "keep one object per hash value." When collisions occur, **unequal** values must still be kept.

## 5. Custom Objects: The Bug When Overriding Only One Method

Suppose we have the class:

~~~java
final class Customer {
    private final long id;
    private final String name;

    Customer(long id, String name) {
        this.id = id;
        this.name = name;
    }
}
~~~

If you create:

~~~java
Customer a = new Customer(7, "Lan");
Customer b = new Customer(7, "Lan");
~~~

and `Customer` does not override `equals`, the two instances are unequal because only default identity equality exists. `Stream.of(a,b).distinct()` will keep both, even if business rules consider the same `id` to be the same customer.

### Overriding `equals` While Forgetting `hashCode`

~~~java
@Override
public boolean equals(Object other) {
    return other instanceof Customer c && id == c.id;
}

// Missing hashCode()
~~~

This **snippet illustrates a broken design**: two customers with the same `id` have `equals == true`, yet can still receive different hash codes from `Object.hashCode()`. Violating the contract can prevent hash-based algorithms from recognizing duplicate data.

### Correct Way When Business Identity Is `id`

~~~java
@Override
public boolean equals(Object other) {
    return this == other
            || (other instanceof Customer c && id == c.id);
}

@Override
public int hashCode() {
    return Long.hashCode(id);
}
~~~

Then:
- Two customers with the same `id` are equal.
- Two customers with the same `id` have the same hash code.
- `name` is a display attribute excluded from identity by **an explicit design decision**.

**Warning:** There is no universal rule that "every entity must use only `id` in `equals`." That depends on whether IDs are assigned before persistence, uniqueness, lifecycle, subtypes/proxies, persistence frameworks, and domain contracts. If multiple instances have a default `id` of `0`, treating them as equal can be a severe business bug. Determine true identity before choosing fields participating in equality.

## 6. Java 17+ Program Demonstrating `Customer` With a Proper Contract

The standalone compiled/run example in a later section defines:

~~~java
static final class Customer {
    private final long id;
    private final String name;

    Customer(long id, String name) {
        this.id = id;
        this.name = name;
    }

    @Override
    public boolean equals(Object other) {
        return this == other
                || (other instanceof Customer c && id == c.id);
    }

    @Override
    public int hashCode() {
        return Long.hashCode(id);
    }

    @Override
    public String toString() {
        return name + "#" + id;
    }
}
~~~

On an ordered source:

~~~java
List<Customer> customers = List.of(
        new Customer(7, "Lan"),
        new Customer(2, "Minh"),
        new Customer(7, "Lan-new"),
        new Customer(3, "Hoa"),
        new Customer(2, "Minh-new"));

List<Customer> unique = customers.stream()
        .distinct()
        .toList();
~~~

Printed result:

~~~text
[Lan#7, Minh#2, Hoa#3]
~~~

Both `Lan` and `Lan-new` share `id == 7`, so they are considered duplicates. Ordered `distinct` **keeps the first-appearing object**: `Lan#7`.

**This is a crucial distinction between equality and representative selection.** If business rules want to "keep the newest update," `distinct()` on an oldest-first List will **not** know that automatically. You must sort by timestamp with an explicit contract, or use a collector selecting the latest record via a merge function.

## 7. Immutable Classes: Advantages With `distinct` and Hashing

The hashing contract requires equality-related values to stay stable while an object is used inside hash-based structures. If an object changes `id` after being hashed, collections/algorithms may fail to find it as expected.

**Prefer making fields participating in `equals/hashCode` immutable** for value objects used in sets, maps, stream deduplication, or caching.

Risk example:

~~~java
class MutableKey {
    int id;

    MutableKey(int id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object o) {
        return o instanceof MutableKey k && id == k.id;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(id);
    }
}
~~~

Modifying `id` while the object is inside a `HashSet`, `HashMap`, or an active `distinct` pipeline can produce unexpected behavior. You don't even need a race condition for trouble: even on one thread, mutating a key after inserting it into a hash table breaks lookups.

### Do Not Mutate Keys Inside `map`/`peek` Preceding `distinct`

~~~java
// Semantically unsafe design:
source.stream()
        .peek(item -> item.setId(computeNewId(item)))
        .distinct()
        .toList();
~~~

Even if this code runs, it mixes mutating source state with determining equality. And if executed in parallel, the risk of data races and inconsistency grows even larger.

A safer approach is to **create a new value object with stable identity**:

~~~java
List<KeySnapshot> keys = source.stream()
        .map(item -> new KeySnapshot(item.getId()))
        .distinct()
        .toList();
~~~

With:

~~~java
record KeySnapshot(long id) {
}
~~~

These are illustrative snippets requiring `source` and the corresponding classes. Note that `record` was standardized in Java 16. It helps with value semantics, though it does not turn a mutable reference field inside a record deeply immutable.

## 8. Java `record`: `equals`/`hashCode` Generated From Components

Given a record:

~~~java
record Point(int x, int y) {
}
~~~

Java generates `equals` and `hashCode` based on the **record components** per the record contract. Therefore:

~~~java
List<Point> points = List.of(
        new Point(1, 2),
        new Point(1, 2),
        new Point(1, 3));

List<Point> unique = points.stream()
        .distinct()
        .toList();
~~~

Result:

~~~text
[Point[x=1, y=2], Point[x=1, y=3]]
~~~

The two `Point(1,2)` instances have identical component values so one is dropped. `Point(1,3)` differs in `y`, so it is kept.

### Records Do Not Automatically Define Business Equality

Suppose:

~~~java
record CustomerSnapshot(long id, String name) {
}
~~~

Two snapshots with the same `id` but different `name` **are not equal by default**, because default record equality inspects **both components**.

Therefore:
- Use a record when **the values of all components** match the equality semantics you need.
- If business logic only needs deduplication by `id`, consider mapping to a key or using a key-based collector.
- Do not alter a record's `equals`/`hashCode` logic solely to make one arbitrary pipeline produce a desired output if doing so breaks value-type semantics elsewhere.

### Records Containing Arrays

A record like `record Payload(byte[] data) {}` still holds a component referencing an array. By default, array component equality relies on the array's own equality, and Java arrays do not override `Object.equals` for content equality.

Two `byte[]` arrays with identical bytes that are distinct array instances are not equal via `equals`, and two records holding them are not automatically equal by content. If **deep/content equality** is required, design an immutable wrapper using `Arrays.equals` and `Arrays.hashCode`, or create a canonical value representation.

## 9. Arrays and `distinct`: Same Content Does Not Imply Equal

Consider:

~~~java
int[] first = {1, 2};
int[] second = {1, 2};
~~~

`Arrays.equals(first, second)` returns `true` because corresponding primitive elements are equal. However:

~~~java
first.equals(second) // false: two arrays with different identity
~~~

Therefore:

~~~java
long count = Stream.of(first, second)
        .distinct()
        .count();

// count == 2
~~~

**`distinct()` does not call `Arrays.equals` for you**; it uses the equality semantics of the Stream's elements. If the Stream holds `int[]`, each element is **an array reference**, not individual integers inside.

### When You Want to Deduplicate Values Inside a Primitive Array

~~~java
int[] values = {1, 2, 1, 3, 2};

int[] unique = Arrays.stream(values)
        .distinct()
        .toArray();

// [1, 2, 3]
~~~

Here `Arrays.stream(int[])` returns an `IntStream` of **individual integers**, so its semantics differ completely from `Stream.of(intArray)`, which creates a stream with **one element** of type `int[]` when passed a single primitive array.

Do not confuse:
- `Stream.of(first, second)`: two elements, which are two `int[]` objects.
- `Arrays.stream(first)`: elements are the `int` values inside the array.
- `IntStream.of(1,2,1)`: elements are `int` values.

If you need to deduplicate **sub-arrays** by content, use a wrapper key implementing content-based equality/hashCode or convert to an immutable representation with proper semantics, rather than relying on array identity.

## 10. `BigDecimal`: Numeric Equality Differs From `equals`

`java.math.BigDecimal` is a classic example:

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));   // false
System.out.println(a.compareTo(b)); // 0
~~~

`BigDecimal.equals` compares both value and **scale**, whereas `compareTo` compares numerically and returns `0` even when scales differ. Therefore:

~~~java
long count = Stream.of(a, b)
        .distinct()
        .count();

// 2
~~~

**`distinct()` follows `equals`, not `compareTo` or `Comparator`.**

### When Business Logic Wants to Merge Numerically Equal `BigDecimal` Values

You can normalize with `stripTrailingZeros()` in appropriate contexts:

~~~java
List<BigDecimal> normalized = Stream.of(
        new BigDecimal("1.0"),
        new BigDecimal("1.00"),
        new BigDecimal("2.0"))
        .map(BigDecimal::stripTrailingZeros)
        .distinct()
        .toList();
~~~

In this result, `1.0` and `1.00` can become the same canonical form so `equals` recognizes them. However:

- `stripTrailingZeros()` **can change scale and scientific notation representation** for certain values.
- When monetary data must preserve decimal places for display, accounting, or original records, normalization must follow business requirements.
- Do not normalize every `BigDecimal` automatically assuming it is "lossless"; scale can itself be meaningful data.

A `TreeSet<BigDecimal>` ordering via `compareTo` will have different membership semantics from a `HashSet<BigDecimal>` relying on `equals/hashCode`. That is why a sorted collection/structure is not automatically an equivalent drop-in for `Stream.distinct()`.

## 11. `null` in Streams and `distinct`

A `Stream` can contain `null` elements if the source produces them (not all factories permit null).

~~~java
List<String> result = Stream.of(
        "A", null, "A", null, "B")
        .distinct()
        .toList();

// [A, null, B]
~~~

Two `null` occurrences are treated as the same value during deduplication, so only one `null` is kept. This is valid behavior for a Stream of reference elements containing null.

**Do not use `List.of("A", null)` to create the source**, because `List.of(...)` forbids null and throws `NullPointerException`. `Stream.toList()` has different semantics from `List.of()`: it returns an unmodifiable List that **can contain null** when the source contains null.

If business rules want to exclude null:

~~~java
List<String> result = Stream.of(
        "A", null, "A", null, "B")
        .filter(Objects::nonNull)
        .distinct()
        .toList();

// [A, B]
~~~

Make clear whether null means "a value to keep," "invalid data," or "a placeholder to drop." `distinct()` is not validation, so it does not strip null on its own.

## 12. Primitive Streams and `distinct`

All three primitive Stream interfaces provide `distinct()`:

- `IntStream.distinct()`: deduplicates `int` values.
- `LongStream.distinct()`: deduplicates `long` values.
- `DoubleStream.distinct()`: deduplicates `double` values according to the specified `Double.compare`/`Double` equality rules.

Example:

~~~java
int[] indexes = IntStream.of(4, 2, 4, 1, 2)
        .distinct()
        .toArray();

// [4, 2, 1]
~~~

Primitive streams avoid boxing to `Integer`/`Long`/`Double` just to perform numeric computations. When `List<Integer>` is needed, you can call `boxed().toList()` in Java 16+.

### `DoubleStream`: `NaN` and Signed Zero

This is a case where checking the Javadoc beats relying on mathematical intuition:

- `NaN` values are considered equal for `DoubleStream.distinct()`.
- `+0.0` and `-0.0` are considered **distinct** under `Double.compare`, so both can coexist in the distinct result.
- For the same arithmetic domain, `==` on primitive `double` differs from `Double.equals` or `Double.compare` on `NaN` and signed zeros.

Example:

~~~java
double[] result = DoubleStream.of(
        Double.NaN, Double.NaN, +0.0, -0.0)
        .distinct()
        .toArray();
~~~

Do not test by relying only on `==` to compare `NaN` or two signed zeros. When deduplication within an **epsilon tolerance** is needed, that is a domain-specific rule: `distinct()` does not accept an epsilon. Build an explicit bucketing/canonicalization strategy accounting for rounding, overflow, `NaN`, infinity, and bucket boundaries.

## 13. Encounter Order: Which Element Is Kept?

For an **ordered stream**, the Javadoc specifies stable distinct: if multiple elements are equal, **the element appearing first in encounter order is retained**.

Example:

~~~java
List<Customer> customers = List.of(
        new Customer(7, "Lan"),
        new Customer(7, "Lan-new"));

List<Customer> unique = customers.stream()
        .distinct()
        .toList();
~~~

The result has one `Customer` with `name == "Lan"` under `id` equality. Because the input is an ordered `List` and the pipeline did not drop ordering constraints, the first representative is kept.

### Distinguish Encounter Order From Callback Execution Order

Even when an ordered parallel stream produces ordered output, upstream operations may execute on multiple threads and out of chronological log order. Never use `peek(System.out::println)` to assert that an element "processed first" in wall-clock time is the element first in encounter order.

**`distinct`'s guarantee is about representative selection/output**, not the execution schedule of individual lambdas.

### Unordered Sources

With a `HashSet` or a stream after `unordered()`, there is no encounter order guarantee comparable to a `List`. Therefore, if you call `distinct`, you cannot demand a specific first representative per equality group.

`Set` sources already contain no duplicates under the set's equality contract, so calling `distinct()` on them usually adds little semantic value. Still, always check the set implementation, ordering, and equality type before assuming results.

## 14. Parallel `distinct` and the Cost of Stability

`distinct()` is stateful. The Javadoc explicitly notes that **preserving stability on ordered parallel streams** can be relatively expensive due to significant barrier/buffering overhead.

~~~java
List<Customer> result = customers.parallelStream()
        .distinct()
        .toList();
~~~

When the source is an ordered `List` with a valid equality contract, the output must still respect ordered stable distinct. However, the trade-offs may include:
- Higher intermediate memory usage.
- Higher coordination/synchronization overhead.
- Higher latency on large datasets or mostly distinct elements.
- No speedup over sequential despite calling `parallelStream()`.

### When Can `unordered()` Help?

If business logic **does not require the first representative or a specific result order**, you can consider:

~~~java
List<Customer> result = customers.parallelStream()
        .unordered()
        .distinct()
        .toList();
~~~

This relaxes the encounter-order constraint, potentially enabling more efficient implementation paths. However:
- The output **is not guaranteed to keep the first `Customer`** in an equality group.
- Output order is not guaranteed to match the source `List`.
- You must genuinely accept those semantics.
- There is no guarantee `unordered()` is always faster; benchmark on actual workloads.

When stability is required, the Javadoc also suggests considering `sequential()` if ordered parallel distinct causes performance/memory issues. Never add `parallel()` merely because an element count looks large; consider stage costs and source characteristics.

## 15. `distinct` Does Not Sort Data

`distinct()` and `sorted()` are different:

~~~java
List<Integer> values = List.of(5, 1, 5, 3, 1);

List<Integer> unique = values.stream()
        .distinct()
        .toList();

// [5, 1, 3]
~~~

If sorted output is desired:

~~~java
List<Integer> sortedUnique = values.stream()
        .distinct()
        .sorted()
        .toList();

// [1, 3, 5]
~~~

`distinct` only removes duplicates. `sorted` imposes or changes order. On an ordered stream:
- `distinct` is stable in selecting representatives.
- `sorted()` uses natural order (or `sorted(comparator)` when needed).
- Placing them side-by-side does not automatically mean "sort by comparator and then distinct using that comparator."

If you write `sorted(comparator).distinct()`, **comparator equality does not replace `Object.equals`**. Two elements for which the comparator returns `0` while `equals` is `false` can still both remain after `distinct`.

## 16. Deduplication by Business Key: Why There Is No Standard `distinctByKey`

Consider two events:

~~~java
record Event(String eventId, String type, long timestamp) {
}
~~~

Suppose you want to keep only **one event per `eventId`**, regardless of `type` and `timestamp`. Default record equality uses all components, so:

~~~java
new Event("e1", "created", 100)
new Event("e1", "updated", 200)
~~~

are two **unequal** records, and `distinct()` will not drop either one.

**The Java Stream API has no standard overload `distinct(keyExtractor)` or `distinct(comparator)`.** You must treat key-based deduplication as a distinct requirement from whole-object equality.

### Approach 1: Only the List of Unique Keys Is Needed

~~~java
List<String> ids = events.stream()
        .map(Event::eventId)
        .distinct()
        .toList();
~~~

This maps elements to String keys, so `String.equals/hashCode` applies. Drawback: **you lose the full `Event` objects**, keeping only keys.

### Approach 2: Keep One Object per Key With `toMap`

To keep the full event and **the first occurrence in encounter order** on a sequential ordered stream:

~~~java
Map<String, Event> firstById = events.stream()
        .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new));

List<Event> firstEvents =
        new ArrayList<>(firstById.values());
~~~

Elements are collected into a `LinkedHashMap` in insertion order of unique keys during sequential processing, while the merge function keeps the first value per key. This is clean when the source is **ordered**, the collector runs **sequentially**, keys are non-null, and "first per key" semantics are wanted.

**Do not extrapolate this automatically to every parallel collector** if deterministic encounter-order representative selection is required: verify collector semantics, ordering, and workload tests; if guaranteeing the first representative is essential, sequential processing or an explicitly ordered selection algorithm is easier to reason about.

### Approach 3: Keep the Latest Update

You can use a merge function comparing timestamps:

~~~java
Map<String, Event> latestById = events.stream()
        .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (a, b) -> a.timestamp() >= b.timestamp() ? a : b));
~~~

Here `>=` establishes a tie policy of "keep `a` on equal timestamp," though **associativity/determinism** must be evaluated when inputs share identical timestamps and run in parallel. For records with equal timestamps yet different contents, an underspecified tie-breaker may behave inconsistently across different merge orders. If business rules require exactness, add a secondary key to establish a total order.

Lesson: **key-based deduplication is an aggregation/selection operation with its own contract**, not merely a syntactic substitute for `distinct()`.

## 17. Case-Insensitive `distinct` While Preserving Original Casing

Because `String.equals` is case-sensitive:

~~~java
List<String> values =
        List.of("Java", "java", "Stream", "STREAM", "Map");
~~~

`values.stream().distinct()` does not treat `"Java"` and `"java"` as duplicates. If you **accept losing original casing**, the easiest way is:

~~~java
List<String> normalized = values.stream()
        .map(s -> s.toLowerCase(Locale.ROOT))
        .distinct()
        .toList();

// [java, stream, map]
~~~

If you want to **preserve the first-appearing casing** after lowercase key normalization (on sequential ordered input):

~~~java
Map<String, String> byKey = values.stream()
        .collect(Collectors.toMap(
                s -> s.toLowerCase(Locale.ROOT),
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new));

List<String> originalCase =
        new ArrayList<>(byKey.values());

// [Java, Stream, Map]
~~~

Here:
- `toLowerCase(Locale.ROOT)` generates the key to avoid depending on the machine's default locale for a simple normalization policy.
- `Function.identity()` retains the original string as the Map value.
- `(first, ignored) -> first` keeps the existing value.
- `LinkedHashMap` preserves insertion order of unique keys when the collector executes sequentially.

**Case-insensitive is not completely synonymous with Unicode canonical equivalence or all linguistic comparison rules.** If a system needs complex Unicode comparisons, normalization like NFC/NFKC, proper case folding, or locale-sensitive collation, design and test it separately. `Locale.ROOT` is one concrete choice, not a universal algorithm for identifying "the same person's name."

### Avoid the `distinctByKey` Trick Using a Shared Mutable `Set`

A commonly shared snippet:

~~~java
Set<Object> seen = ConcurrentHashMap.newKeySet();

stream.filter(value -> seen.add(keyExtractor.apply(value)));
~~~

This technique uses a **side-effecting/stateful predicate**. Even with a thread-safe Set, which element gets selected in a parallel pipeline is not guaranteed to match business requirements. It also mixes business selection with external pipeline state.

**Prefer collectors or algorithms explicitly designed for key-based representative selection.** If forced to use a custom stateful mechanism, specify its concurrency, ordering, lifetime, and error semantics explicitly; do not call it standard `Stream.distinct()`.

## 18. Hash Collisions, Performance, and Memory

`distinct()` must remember what it has seen—or an equivalent structure—to avoid emitting duplicates. Because it is a stateful operation, memory consumption grows with **the number of distinct values** processed.

This matters especially when:

- The source is huge and almost all elements are distinct.
- Objects are heavy or reference large object graphs.
- `equals`/`hashCode` are expensive to compute.
- Poorly distributed hash codes increase collisions.
- An ordered parallel pipeline must preserve stability.
- The source is infinite or very long with no bounding/stopping mechanism.

### Do Not Optimize by Breaking the Equality Contract

A trivial `hashCode()` such as:

~~~java
@Override
public int hashCode() {
    return 1;
}
~~~

may remain **contractually valid** because equal objects share the same hash, yet it provides zero key distribution and can severely degrade hashing performance.

Conversely, a well-distributed `hashCode` that is **inconsistent with `equals`** causes logic bugs. **Contract correctness always outweighs collision reduction**, after which hash distribution should be improved.

### Do Not Depend on a Single Implementation Algorithm

The `Stream.distinct()` Javadoc specifies **semantics**, without forcing every JDK to use the exact same Set type, invocation counts of `equals`/`hashCode`, or identical memory profiles. Therefore:
- Do not write tests asserting how many times `equals()` or `hashCode()` was called as a `distinct` requirement.
- Do not log side effects inside `equals` to infer traversal order.
- Do not assume implementations always have a fixed constant complexity in every scenario.
- Profile/benchmark when real data is large enough and time/memory constraints apply.

## 19. Infinite Streams and `distinct`

With an infinite source, `distinct()` can accumulate unbounded state if infinitely many distinct values appear. Even when combined with `limit(n)`, operation order matters greatly.

~~~java
Stream.iterate(0, n -> n + 1)
        .distinct()
        .limit(10)
        .toList();
~~~

The source generates distinct values, so the pipeline can take the first ten values and terminate thanks to `limit`.

However:

~~~java
Stream.generate(() -> 1)
        .distinct()
        .limit(2)
        .toList();
~~~

The source produces only a single unique value `1`, so `distinct()` never supplies **two distinct elements** to downstream `limit(2)`. With this infinite source, the terminal may never terminate.

**Do not include the second snippet in the main runnable demo program**, as it has no finite stopping condition. It is a termination analysis example.

If a source can be infinite, prove the pipeline can produce enough unique values to satisfy the requirement, or enforce bounds/timeouts at the source/algorithm level. `distinct` does not automatically turn an infinite stream finite.

## 20. Common Mistakes When Designing `equals`/`hashCode`

| Issue | Consequence | Recommendation |
| --- | --- | --- |
| Not overriding `equals` for value objects | Separate instances are not deduplicated | Define value equality where appropriate |
| Overriding `equals` while forgetting `hashCode` | Breaks hashing contract, deduplication can fail | Override both consistently |
| `hashCode` uses a field absent from `equals`, causing unequal hashes for equal objects | Contract violation | Compute hash from fields that determine equality |
| Mutating identity fields after placing object in a hash-based structure | Unreliable lookups / deduplication | Use immutable keys |
| Non-symmetric `equals` due to bad superclass/subclass comparison | Equality relation breaks | Design consistent type policies |
| `equals` depends on time, external state, or randomness | Not consistent | Use only stable state |
| Using `toString()` as deduplication key | Display format is not an equality contract | Use explicit ID/key/value semantics |
| Using `==` expecting `distinct` to detect equal content | Identity differs from equality | Understand the type's `equals` |
| Treating `hashCode` as a unique ID | Hash collisions exist | Check `equals` after hashing |
| Using Lombok/code generators without checking included fields | May select wrong business identity | Review generated `equals`/`hashCode` |
| Entity without ID using only default ID in `equals` | Can merge new unsaved entities | Decide identity lifecycle |
| Record holding mutable array expecting deep equals | Default equality may use array identity | Wrapper or explicit content equality |

### Inheritance Issues

When designing `equals` for class hierarchies, using `instanceof` vs. `getClass()` creates different semantics. No single answer fits every domain, yet symmetry and transitivity must hold without subclasses "extending" equality in ways that break the superclass contract.

One way to reduce complexity is using **final value classes** or `record` where appropriate, avoiding unpredictable subtype equality scenarios. When using ORM proxies, read the framework's contract rather than applying a generic `equals` template blindly without considering proxies/lifecycle.

## 21. Complete Java 17+ Program With Deterministic Output

Create the file **`DistinctEqualityDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class DistinctEqualityDemo {

    record Point(int x, int y) {
    }

    static final class Customer {
        private final long id;
        private final String name;

        Customer(long id, String name) {
            this.id = id;
            this.name = name;
        }

        @Override
        public boolean equals(Object other) {
            return this == other
                    || (other instanceof Customer c && id == c.id);
        }

        @Override
        public int hashCode() {
            return Long.hashCode(id);
        }

        @Override
        public String toString() {
            return name + "#" + id;
        }
    }

    public static void main(String[] args) {
        List<String> words =
                List.of("java", "java", "stream", "Java", "stream");

        System.out.println("strings=" +
                words.stream().distinct().toList());

        List<Customer> customers = List.of(
                new Customer(7, "Lan"),
                new Customer(2, "Minh"),
                new Customer(7, "Lan-new"),
                new Customer(3, "Hoa"),
                new Customer(2, "Minh-new"));

        System.out.println("customers=" +
                customers.stream().distinct().toList());

        List<Point> points = List.of(
                new Point(1, 2),
                new Point(1, 2),
                new Point(1, 3));

        System.out.println("records=" +
                points.stream().distinct().toList());

        System.out.println("ints=" +
                IntStream.of(4, 2, 4, 1, 2)
                        .distinct()
                        .boxed()
                        .toList());

        System.out.println("with-null=" +
                Stream.of("A", null, "A", null, "B")
                        .distinct()
                        .toList());

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");

        System.out.println("decimal.equals=" + a.equals(b));
        System.out.println("decimal.compareTo=" + a.compareTo(b));
        System.out.println("decimal.distinct=" +
                Stream.of(a, b).distinct().count());

        int[] x = {1, 2};
        int[] y = {1, 2};

        System.out.println("arrays.equals=" +
                Arrays.equals(x, y));

        System.out.println("arrays.distinct=" +
                Stream.of(x, y).distinct().count());

        List<String> input =
                List.of("Java", "java", "Stream", "STREAM", "Map");

        Map<String, String> byKey = input.stream()
                .collect(Collectors.toMap(
                        s -> s.toLowerCase(Locale.ROOT),
                        Function.identity(),
                        (first, ignored) -> first,
                        LinkedHashMap::new));

        List<String> byNormalizedKey =
                new ArrayList<>(byKey.values());

        System.out.println("by-key=" + byNormalizedKey);

        String collisionA = "Aa";
        String collisionB = "BB";

        System.out.println("same-hash=" +
                (collisionA.hashCode() == collisionB.hashCode()));

        System.out.println("collision-distinct=" +
                Stream.of(collisionA, collisionB).distinct().count());
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac --release 17 DistinctEqualityDemo.java
java DistinctEqualityDemo
~~~

**Exact stdout verified by compiling and running:**

~~~text
strings=[java, stream, Java]
customers=[Lan#7, Minh#2, Hoa#3]
records=[Point[x=1, y=2], Point[x=1, y=3]]
ints=[4, 2, 1]
with-null=[A, null, B]
decimal.equals=false
decimal.compareTo=0
decimal.distinct=2
arrays.equals=true
arrays.distinct=2
by-key=[Java, Stream, Map]
same-hash=true
collision-distinct=2
~~~

### Step-by-Step Analysis

1. **strings**: `"java"` matches exactly so the second occurrence is dropped; `"Java"` differs in casing and is kept.
2. **customers**: the class defines equality and hash code by `id`; on an ordered List, the first representative per ID is kept.
3. **records**: `Point` has generated equality on `x` and `y`; the two `(1,2)` points collapse to one.
4. **ints**: `IntStream.distinct()` operates directly on `int` values; source order is preserved.
5. **with-null**: `null` is not automatically filtered out; two occurrences collapse to one `null` in the result.
6. **decimal.equals** and **decimal.compareTo**: `BigDecimal` scale creates a difference between structural/value equality via `equals` and numeric comparison.
7. **decimal.distinct**: because `a.equals(b)` is false, `distinct` keeps both.
8. **arrays.equals**: two arrays with identical values have content equality `true` via `Arrays.equals`.
9. **arrays.distinct**: the stream holds **two array objects**; default array `equals` uses identity so both are kept.
10. **by-key**: the collector uses a lowercase key and `LinkedHashMap`, retaining the first value per duplicate key in a sequential ordered stream.
11. **same-hash**: two Strings with different content share the same `hashCode`; this is a valid hash collision.
12. **collision-distinct**: the two Strings are unequal so both must be kept.

The code uses `record` (Java 16+) and `Stream.toList()` (Java 16+), so Java 17+ is explicitly required. The core principles of `distinct`, `equals`, `hashCode`, `IntStream`, and collectors have existed since Java 8.

## 22. Distinguishing `distinct`, `Set`, `toMap`, and `groupingBy`

Do not treat these four mechanisms as completely interchangeable ways of writing the same thing:

| Tool | Deduplicates By What? | Result and Differences |
| --- | --- | --- |
| `stream.distinct()` | Element's `equals` | Stream of representatives; stable for ordered sources |
| `new HashSet<>(items)` | `equals/hashCode` | Set with no encounter-order guarantee |
| `new LinkedHashSet<>(items)` | `equals/hashCode` | Set preserving insertion order where applicable |
| `Collectors.toMap(key, value, merge, supplier)` | **Key** equality | Can select first/last/aggregated object per key |
| `Collectors.groupingBy(keyFn)` | Key equality | Groups multiple objects into a List/collection instead of discarding data |

Example of two different choices:

~~~java
List<String> source = List.of("B", "A", "B");

// For an ordered List:
List<String> unique = source.stream().distinct().toList();

// When needing a Set preserving insertion order:
Set<String> set = new LinkedHashSet<>(source);
~~~

Both can represent `B` followed by `A`, yet API types, mutability, and intended usage differ. Do not pick a `Set` if an API consumer expects a `List` without an appropriate conversion.

### When You Need to Keep All Records Organized by Key

~~~java
Map<String, List<Event>> groups = events.stream()
        .collect(Collectors.groupingBy(Event::eventId));
~~~

This **does not discard events**; it groups them by `eventId`. If business logic needs to investigate history or versions, grouping can be better than `distinct` because it does not lose records treated as duplicates.

### When You Need to Analyze Input Data Before Deduplicating

You can compute:
- Total number of records.
- Number of unique keys.
- Number of duplicate records and duplicate groups.
- Policy for keeping first/last/latest/priority.
- Audit log of dropped records.

Clarify required outputs before picking a collector. `distinct()` does not directly provide a list of "dropped elements and reasons" for workflows requiring auditing.

## 23. `equals`/`hashCode` in Value Objects and Business Data

Equality design does not only affect `distinct`; it impacts:
- `HashSet.contains` / `HashMap.get`.
- Cache keys.
- Entity identity and ORMs.
- Deduplication across layers.
- Tests using `assertEquals` or comparing collections.
- Many other JVM APIs relying on the equality contract.

### Business-Key Equality vs. Full State

A **value object** (such as a coordinate `Point(x,y)`) usually defines equality across all components that define its value.

An **entity** (such as `Customer(id,name,...)`) might define equality by identity key `id`, provided you address:
- When is the ID assigned?
- Can multiple unsaved objects share the same placeholder ID?
- Can the ID mutate?
- Do proxies/subclasses affect equality?
- Can entities from different database shards share IDs?
- Is the object serialized/deserialized across multiple services?

Do not write `equals` solely on `id` mechanically if doing so violates domain identity.

### Do Not Change `equals` Just to Deduplicate One Report

If `Customer` already has accurate business-semantic equality, yet one report wants to group "same email case-insensitively," create a **canonical key** at the reporting layer. Changing `Customer.equals` can alter the semantics of Sets, Maps, and caches application-wide and introduce bugs far outside the report.

A safer option is a collector keyed by `normalizeEmail(customer.email())` with fully specified and tested normalization rules. Note, however, that real-world email address normalization involves complex domain/local-part rules; never claim all emails can be normalized accurately with `toLowerCase` alone.

## 24. Contract Testing and Recommended Test Cases

### Test `equals` and `hashCode` First

If you write a value class yourself, test at minimum:

~~~java
Customer a = new Customer(7, "Lan");
Customer b = new Customer(7, "Another display");
Customer c = new Customer(8, "Lan");

if (!a.equals(b)) {
    throw new AssertionError("Equal id must be equal");
}
if (a.hashCode() != b.hashCode()) {
    throw new AssertionError("Equal objects need same hash");
}
if (a.equals(c)) {
    throw new AssertionError("Different id should differ");
}
~~~

This is illustrative code using `Customer` from the complete program. If inheritance exists, add symmetry/transitivity tests. If mutable fields exist, add tests proving safe semantics or refactor to immutable keys.

### Test `distinct` Results on Ordered Input

~~~java
List<Customer> unique = customers.stream()
        .distinct()
        .toList();
~~~

You should assert:
- Exact unique count.
- Only one representative per identity key.
- In an **ordered stream**, the first representative is kept.
- The source is not mutated.
- Duplicates at the beginning, middle, and end are handled.
- `null`, if permitted by the source and required by business rules, follows policy.

### Test Case-Insensitive Key Deduplication

Create test cases for:
- `"Java"` and `"java"`.
- Whether leading/trailing whitespace is trimmed.
- Unicode characters and relevant locales.
- Empty or `null` keys.
- Inputs in different orders.
- Records with duplicate keys and different metadata, verifying first/latest policy.

Do not assert a specific output order for **unordered parallel** streams if the contract does not guarantee order.

### Test Performance and Memory

If calling `distinct()` across millions of elements:
- Profile heap usage and execution time.
- Compare sequential vs. ordered parallel on real workloads.
- Consider switching to unordered only when semantics permit.
- Check key hash distribution.
- Check whether a DB query `SELECT DISTINCT` or a unique constraint handles the logic better before pulling all data into the JVM. Note that SQL `DISTINCT` semantics differ from Java object equality; do not substitute one for the other blindly.

## 25. Frequently Asked Questions

**Q:** Does `distinct()` use `equals` or `hashCode`?

**A:** The Javadoc defines uniqueness by **`Object.equals`**. `hashCode` is an essential compatibility contract for hash-based lookup; whenever overriding `equals`, you must override `hashCode` consistently. Never equate "same hash" with "equal objects."

**Q:** If two objects have different references but identical fields, are they merged?

**A:** Only if the class's `equals` evaluates them as equal. `Object.equals` defaults to identity, whereas `record` and value classes typically implement value semantics.

**Q:** Does `distinct(Comparator)` exist?

**A:** No such overload exists in `java.util.stream.Stream`. Use canonicalization or an appropriate collector if different equality/key rules are needed.

**Q:** Does `distinct()` sort automatically?

**A:** No. On ordered input, it keeps the first representative in encounter order. Add `sorted()` when sorting is needed.

**Q:** Does `parallel().distinct()` keep the first occurrence?

**A:** If the stream still has encounter order, `distinct` is stable per Javadoc. However, preserving stability can incur buffering/barrier overhead. If `unordered()` is called, first-representative selection is no longer guaranteed.

**Q:** Can I use `peek` to count how many duplicates were removed?

**A:** Do not rely on intermediate-stage side effects to establish an audit contract. Use an algorithm/collector designed to return both metrics and required data. Pipelines can optimize or short-circuit, especially when terminals vary.

**Q:** Does `record` always solve every equality problem?

**A:** No. Default record equality relies on all components; a domain might want identity by a key subset or content equality for mutable arrays.

**Q:** Do `BigDecimal` `1.0` and `1.00` count as duplicates in `distinct`?

**A:** Not by default: `BigDecimal.equals` distinguishes scale, even though `compareTo` returns 0. Only normalize if business semantics allow it.

**Q:** Are arrays with identical elements removed by `distinct`?

**A:** Not if the stream contains separate **array objects** using default array equality. To deduplicate elements inside an `int[]`, use `Arrays.stream(intArray).distinct()`.

**Q:** Can `distinct` filter out `null`?

**A:** `distinct` keeps at most one `null` if the source contains null. To remove all nulls, add `filter(Objects::nonNull)`.

## 26. Practice Exercises

**Exercise 1 — Strings:** Compute the result of `Stream.of("a","b","a","A","b").distinct().toList()`. Explain the roles of `String.equals` and encounter order.

**Exercise 2 — Customer:** Write a `Customer(id,name)` class with equality based on immutable `id`. Override both `equals` and `hashCode`. Create three customers with two sharing an ID and verify the unique count.

**Exercise 3 — Broken hash contract:** Create a class overriding `equals` by `id` while leaving `hashCode` inherited from `Object`. Write a test detecting the contract violation without relying on any unguaranteed Stream output.

**Exercise 4 — Hash collision:** Use `"Aa"` and `"BB"`. Print hash codes, `equals`, and distinct count. Why doesn't a collision make the two Strings equal?

**Exercise 5 — `BigDecimal`:** Given `new BigDecimal("2.0")` and `new BigDecimal("2.00")`, compare `equals`, `compareTo`, and `distinct()`. Give a business scenario where scale must be preserved.

**Exercise 6 — Arrays:** Compare `Stream.of(new int[]{1,2},new int[]{1,2}).distinct().count()` with `Arrays.stream(new int[]{1,2,1}).distinct().toArray()`.

**Exercise 7 — Record:** Create `record OrderKey(long id, String region)`. Why won't two instances with the same `id` but different `region` be removed by `distinct`?

**Exercise 8 — Null:** Create `Stream.of("x",null,"x",null)`. Compare `distinct` with `filter(Objects::nonNull).distinct`.

**Exercise 9 — By key:** Given events sharing `eventId` with different timestamps, write a collector keeping the first event on a sequential ordered source and a collector choosing the event with the highest timestamp; define an explicit tie policy.

**Exercise 10 — Case-insensitive:** Given `["Java","java","JAVA","Stream"]`, use lowercase keys and `LinkedHashMap` to retain the first-appearing original string.

**Exercise 11 — Parallel:** Compare the semantics of `list.parallelStream().distinct().toList()` and `list.parallelStream().unordered().distinct().toList()`. When is dropping encounter order allowed?

**Exercise 12 — Mutable equality:** Construct a bug caused by mutating `id` after adding an object to a `HashSet`. Explain how to fix it with an immutable identifier.

**Exercise 13 — `DoubleStream`:** Test `Double.NaN`, `+0.0`, and `-0.0` with `DoubleStream.distinct()`. Why can interpreting the result with `==` be misleading?

**Exercise 14 — Performance problem:** When deduplicating one million mostly distinct records, measure heap/time of sequential vs. ordered parallel. What workload and correctness requirements should guide optimization choices?

## 27. Summary

- **`Stream.distinct()` uses element equality**, defined by the Javadoc in terms of `Object.equals(Object)`.
- **`equals` is an equivalence relation**; `hashCode` must be compatible: equal objects must share the same hash, though equal hashes do not imply equal objects.
- **Classes not overriding `equals`** normally use identity equality, so two objects with identical fields may not be deduplicated.
- **`record`** has default value equality over components; **arrays** use identity equality for array objects themselves; **`BigDecimal`** distinguishes scale in `equals`.
- **`null`** is not removed automatically; `distinct` keeps at most one `null` in a Stream containing nulls.
- **Primitive `distinct()`** operates on `int`, `long`, and `double`, with specific rules for `NaN`/signed zero on `double`.
- **Ordered `distinct` is stable**, keeping the first element per group in encounter order; unordered offers no first-representative guarantee.
- **Parallel ordered `distinct` can incur high memory/buffering cost**, because it must preserve stability.
- **Do not mutate fields participating in `equals`/`hashCode` during deduplication**; prefer immutable keys and stateless transformations.
- **Deduplicating by business key differs from `Object.equals`**. Use normalization, `toMap`, grouping, or a selection algorithm with an explicit policy rather than altering `equals` globally for one report.
- **Test equality contracts first**, then verify Stream outputs; do not treat invocation counts of `equals`/`hashCode` or log order as API contracts.
- All concepts above apply to modern Java; the main example uses Java 17+ with `record` and `Stream.toList()`.

## 28. Current Official References

1. Java SE 26 — `Stream.distinct()`, ordering, and API note on ordered parallel buffering: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#distinct()
2. Java SE 26 — `Object.equals(Object)` and `Object.hashCode()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html
3. Java SE 26 — `java.util.stream` package summary (stateful operations, ordering, non-interference): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
4. Java SE 17 — `Stream.distinct()`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#distinct()
5. Java SE 17 — `IntStream.distinct()`, `LongStream.distinct()`, `DoubleStream.distinct()`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html
6. Java SE 17 — `BigDecimal.equals`, `compareTo`, `stripTrailingZeros`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html
7. Java SE 17 — `Arrays.equals` and `Arrays.hashCode`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html
8. Java SE 17 — `Record` and equality rules for record classes: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html
9. Java SE 17 — `Collectors.toMap`, `groupingBy`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html
10. Java SE 17 — `HashSet` and `LinkedHashMap`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashSet.html and https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashMap.html
11. Java SE 17 — `Double.compare` and signed zero/NaN: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Double.html
12. Java Language Specification Java SE 17 — `8.10 Record Classes`: https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10

When using `distinct` in real code, ask three questions before writing the pipeline: **"Under what relation are items equal?", "Which representative must be kept?", and "Do source order and size impact performance?"**. Only when all three answers are clear is calling `distinct()` guaranteed to match the system's semantics.
