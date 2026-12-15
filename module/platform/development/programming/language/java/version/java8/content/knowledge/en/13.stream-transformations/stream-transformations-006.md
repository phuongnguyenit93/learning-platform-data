# `sorted` and Natural Ordering or `Comparator` — Stream Transformations in Java 8

## 1. Goal and Meaning

In Java 8, `Stream.sorted()` and `Stream.sorted(Comparator)` are **intermediate operations** for sorting the elements of a Stream. They return a **new Stream describing the sorted order**, rather than a method that mutates the order of the source `List` in place. Sorting executes when the pipeline is consumed by a **terminal operation** such as `collect`, `toArray`, or `forEachOrdered`.

Two sorting approaches to distinguish:

- **Natural ordering**: `stream.sorted()`. Uses the comparison defined by the elements' `Comparable` implementation, such as `Integer`, `Long`, `String`, or `LocalDate`.
- **Comparator ordering**: `stream.sorted(comparator)`. Defines custom comparison rules for the task, such as name A–Z, score descending, department ascending then score descending, or handling `null` elements.

Short example:

```java
List<Integer> numbers = Arrays.asList(7, 2, 10, 2);

List<Integer> ascending = numbers.stream()
        .sorted()
        .collect(Collectors.toList()); // [2, 2, 7, 10]

List<Integer> descending = numbers.stream()
        .sorted(Comparator.reverseOrder())
        .collect(Collectors.toList()); // [10, 7, 2, 2]
```

This is an illustrative snippet inside a method; it requires importing `java.util.Arrays`, `java.util.List`, `java.util.Comparator`, and `java.util.stream.Collectors`. `numbers` **remains** `[7, 2, 10, 2]`; the two result `List`s are created by the terminal `collect`.

After this lesson, you will be able to:

1. Choose between `sorted()` and `sorted(Comparator)`.
2. Use `Comparable` and `Comparator` for the right kinds of objects.
3. Write multi-criteria sorting using `comparing`, `comparingInt`, `thenComparing`, and `reversed`.
4. Handle `null`, case-sensitive Strings, and locale-aware collation when needed.
5. Explain **stability (stable sort)**, **encounter order**, ordered vs. unordered streams, and parallelism.
6. Understand that `sorted` is a **stateful intermediate operation**, with different time/memory costs from `filter` or `map`.
7. Avoid broken comparator contracts, integer overflow during comparison, confusing `distinct` with sorting, and misconceptions about Streams mutating sources.
8. Test a standalone runnable program and read its stdout accurately.

**Special Note:** only use knowledge that still applies in modern Java; `Stream.sorted` and `Comparator` from Java 8 remain supported, with no basis to treat them as obsolete.

## 2. Two Overloads of `Stream.sorted`

On `java.util.stream.Stream<T>`:

```java
Stream<T> sorted()
Stream<T> sorted(Comparator<? super T> comparator)
```

These are **illustrative API signatures**, not two methods you need to define yourself.

| Method | Comparison Rule | Requirement |
| --- | --- | --- |
| `sorted()` | Natural order via `Comparable` | Elements must be mutually comparable under natural ordering |
| `sorted(comparator)` | Uses the `Comparator<? super T>` you supply | Comparator must be valid, type-compatible, non-interfering, and stateless per the Stream contract |

Both:

- **Are not terminal operations**: calling `sorted(...)` only adds a stage.
- **Are stateful intermediate operations**: to determine the smallest element / sorted order, the sorting implementation usually must **inspect and buffer many or all input elements**.
- **Return a Stream**, not a List or array. To store results, use an appropriate `collect`/`toArray`.
- **Follow stability rules**: for **ordered streams**, the sort is stable; for **unordered streams**, there is no stability guarantee.

Example:

```java
List<String> words = Arrays.asList("pear", "Apple", "banana");

List<String> natural = words.stream()
        .sorted()
        .collect(Collectors.toList());
// [Apple, banana, pear]
```

`String` implements `Comparable<String>`, so `sorted()` can be used directly. String's natural order **is not automatically Vietnamese dictionary order**, nor does it ignore uppercase/lowercase.

## 3. Natural Ordering With `Comparable`

`Comparable<T>` provides the method:

```java
int compareTo(T other);
```

Return value convention:

- **Negative**: the current object comes **before** `other`.
- **Zero (`0`)**: the two values are equal in ordering.
- **Positive**: the current object comes **after** `other`.

There is no requirement that the result be **strictly `-1` or `1`**; programs should only check the **sign**.

Common types like `Integer`, `Long`, `String`, `BigDecimal`, and `LocalDate` define natural ordering. If a domain class has one clear "default" order, it can implement `Comparable<ThatClass>` for use with `sorted()`.

Illustrative class example:

```java
final class Ticket implements Comparable<Ticket> {
    private final int priority;
    private final String id;

    Ticket(int priority, String id) {
        this.priority = priority;
        this.id = id;
    }

    @Override
    public int compareTo(Ticket other) {
        int byPriority = Integer.compare(this.priority, other.priority);
        return byPriority != 0 ? byPriority : this.id.compareTo(other.id);
    }
}
```

This is a **class declaration** usable with `Ticket` in a project. It compares by `priority` ascending, and breaks ties by `id`. Having a tie-breaker produces a clear order even when multiple tickets share the same priority. If `id` could be null, the example would need an explicit null rule; the snippet assumes `id` is non-null.

### When Can `sorted()` Fail?

```java
Stream.of(new Object(), new Object())
        .sorted()
        .toArray();
```

This snippet **intentionally triggers an error**. `Object` does not implement `Comparable`; with those two objects, the terminal `toArray` causes comparison to run and can throw `ClassCastException`. The error occurs **when the terminal operation executes**, not necessarily right when `sorted()` is called.

An improperly declared `Comparable` class or mixing mutually incomparable types can also fail. For instance, do not build a `Stream<Object>` containing both `Integer` and `String` expecting natural sort to figure out type conversions automatically.

**Do not use `sorted()` on business objects lacking a clear natural order**; pass an explicit `Comparator` into the pipeline.

## 4. `Comparator`: Defining Order at the Point of Use

`java.util.Comparator<T>` is a functional interface:

```java
int compare(T left, T right);
```

A `Comparator` can be written with a lambda, method reference, or modern factory methods:

```java
Comparator<String> byLength =
        (a, b) -> Integer.compare(a.length(), b.length());

List<String> result = Stream.of("pear", "kiwi", "a", "banana")
        .sorted(byLength)
        .collect(Collectors.toList());
// [a, pear, kiwi, banana]
```

With the source `Stream.of("pear", "kiwi", "a", "banana")`, `pear` and `kiwi` both have length 4; the result of an **ordered stream** preserves their relative order. This is an illustrative snippet inside a method importing `Comparator`, `List`, `Stream`, and `Collectors`.

More concise API factory approach:

```java
Comparator<String> byLength = Comparator.comparingInt(String::length);
```

There is no need to write a separate class just to compare lengths if the rule is used in one place.

**Advantage:** the same object type can be sorted by many criteria **without modifying the class or its natural `compareTo`**.

## 5. `Comparator.comparing`, `comparingInt`, `thenComparing`, `reversed`

### 5.1. `comparing` — Sorting by Property

Suppose class `Employee` has getters `getName()`, `getTeam()`, and `getScore()`:

```java
Comparator<Employee> byName =
        Comparator.comparing(Employee::getName);
```

If `getName()` returns `String`, this factory uses String's natural ordering for that property. If the key can be null, an explicit null policy is required; `Comparator.comparing` does not automatically handle null keys.

### 5.2. `comparingInt`, `comparingLong`, `comparingDouble`

When the property is a primitive number, you can avoid boxing:

```java
Comparator<Employee> byScore =
        Comparator.comparingInt(Employee::getScore);
```

Similarly, `comparingLong` and `comparingDouble` handle keys of type `long` and `double`. Remember `double` has special rules for `NaN` and signed zero under `Double.compare`; if scientific data requires a specific policy for special values, define it explicitly.

### 5.3. `reversed()` — Reversing Order

```java
Comparator<Employee> scoreDescending =
        Comparator.comparingInt(Employee::getScore).reversed();
```

Employees with higher scores come first.

**Warning about where `reversed` is applied:**

```java
Comparator<Employee> wholeOrderReversed =
        Comparator.comparing(Employee::getTeam)
                .thenComparingInt(Employee::getScore)
                .reversed();
```

This reverses the **entire composed Comparator**, reversing both `team` and `score`. If you want **`team` ascending yet `score` descending**, reverse only the **score Comparator** before chaining it:

```java
Comparator<Employee> teamAscScoreDesc =
        Comparator.comparing(Employee::getTeam)
                .thenComparing(
                        Comparator.comparingInt(Employee::getScore).reversed());
```

Where `reversed` is placed is not merely a style choice—it **changes the result**.

### 5.4. `thenComparing` — Multiple Criteria

```java
Comparator<Employee> order =
        Comparator.comparing(Employee::getTeam)
                .thenComparing(
                        Comparator.comparingInt(Employee::getScore).reversed())
                .thenComparing(Employee::getName);
```

Step-by-step breakdown:

1. Compare `team` ascending.
2. If `team` ties, compare `score` **descending**.
3. If both `team` and `score` tie, compare `name` ascending.

`thenComparing` only inspects the next criterion when the preceding criterion returns **`0`**. Thus a `thenComparing` chain transparently expresses **comparison priority order**.

If you need a tie-breaker unlikely to collide in the data domain, add `thenComparing(Employee::getId)` per the business contract. If a comparator returns 0 for two distinct records, `sorted` still sorts properly, though APIs like `TreeSet` have different semantics worth noting (Section 12).

## 6. Natural Order, Reversing, and Sorting Text

### Numbers

```java
List<Integer> sorted = Stream.of(10, 2, -1, 2)
        .sorted()
        .collect(Collectors.toList());
// [-1, 2, 2, 10]
```

`Integer.compareTo` compares **numeric values**, not digit characters as Strings.

### `String` and Uppercase/Lowercase

```java
List<String> values = Arrays.asList("pear", "Apple", "banana");
List<String> natural = values.stream()
        .sorted()
        .collect(Collectors.toList());
// [Apple, banana, pear]
```

`String`'s natural ordering compares values according to `String.compareTo` (based on UTF-16 code unit order), so uppercase letters can precede lowercase letters. It **does not** provide culturally or linguistically natural collation.

Ignore case differences with the built-in comparator:

```java
List<String> names = Arrays.asList("bob", "Alice", "alice", "BOB", "carol");

List<String> sorted = names.stream()
        .sorted(String.CASE_INSENSITIVE_ORDER)
        .collect(Collectors.toList());
// [Alice, alice, bob, BOB, carol]
```

`Alice` and `alice` compare equal under `CASE_INSENSITIVE_ORDER`; so do `bob` and `BOB`. Because the source is an **ordered List**, stable sorting preserves relative order within each group treated as equal by the comparator.

**This does not mean stripping accents or Vietnamese collation.** If you need locale-aware sorting of names, consider `java.text.Collator` with an appropriate `Locale`, and test how diacritics and casing behave on real data. Example:

```java
Collator collator = Collator.getInstance(Locale.forLanguageTag("vi-VN"));
List<String> ordered = names.stream()
        .sorted(collator)
        .collect(Collectors.toList());
```

This is a snippet inside a method importing `java.text.Collator`, `java.util.Locale`, and the corresponding collection/stream types. The exact ordering depends on collation rules, providers, and runtime; **do not fabricate a fixed Vietnamese stdout** without testing the environment and locale configuration. `Collator` sensitivity can be configured, and a mutable configured instance should not be mutated while in use by a stream.

## 7. Null in `sorted`: Choosing an Explicit Policy

`sorted()` with normal natural ordering **does not support `null` as a comparable element**; when `null` actually needs to be compared against a `String` or `Integer`, it can throw `NullPointerException`.

Counterexample:

```java
Stream.of("a", null, "b")
        .sorted()
        .toArray(); // Fails under natural ordering when comparing null.
```

This snippet is **intentionally invalid in input data**.

If `null` is a valid value in business logic, explicitly specify whether null goes first or last:

```java
Comparator<String> nullLast =
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER);

List<String> result = Stream.of("pear", null, "apple", null, "banana")
        .sorted(nullLast)
        .collect(Collectors.toList());
// [apple, banana, pear, null, null]
```

`Comparator.nullsFirst(otherComparator)` places `null` first, and `nullsLast` places `null` last, ordering non-null elements using the inner comparator.

### If the Object Itself Is Non-Null, but a Key Is Null

For example, `Employee` always exists, yet `employee.getTeam()` may return null:

```java
Comparator<Employee> byTeamNullable =
        Comparator.comparing(
                Employee::getTeam,
                Comparator.nullsLast(Comparator.naturalOrder()));
```

This handles **a null `team` key value**, not **a null `Employee` element**. If the list can contain a `null Employee`, wrap the **outermost comparator** with `Comparator.nullsFirst(...)` or `nullsLast(...)`.

### `reversed()` and Null Placement

If you write `Comparator.nullsLast(byName).reversed()`, you reverse **the null rule as well**, moving nulls to the front. To keep nulls last while reversing non-null objects, write `Comparator.nullsLast(byName.reversed())`. This distinction matters when combining multiple criteria with a null policy.

## 8. Stability and Encounter Order

The `Stream.sorted` Javadoc specifies:

- For an **ordered stream**, `sorted()` or `sorted(comparator)` is **stable**.
- For an **unordered stream**, **stability is not guaranteed**.

**Stable sort** means: if the Comparator treats two elements as equal in order (`compare(a,b) == 0`), then in an **ordered stream**, they preserve their relative order from the source.

Example of an ordered stream from a `List`:

```java
List<Entry> entries = Arrays.asList(
        new Entry("x", 2),
        new Entry("a", 1),
        new Entry("y", 2),
        new Entry("b", 1),
        new Entry("z", 2));

List<String> sorted = entries.stream()
        .sorted(Comparator.comparingInt(e -> e.priority))
        .map(e -> e.id)
        .collect(Collectors.toList());
// [a, b, x, y, z]
```

This illustrative snippet uses an `Entry` class with `String id` and `int priority` (defined in the complete program in Section 15). Elements with priority 1 are `a, b`, and priority 2 are `x, y, z`. The comparator compares only priority, while stable sorting preserves order within each group.

### What if the Source Has No Encounter Order?

A stream from a source like `HashSet` may have **no defined encounter order**. `sorted` still defines order by the Comparator for unequal elements, yet **does not guarantee** order among elements the comparator considers tied. If completely deterministic output is needed:

1. Use an appropriate **source with encounter order**; or
2. Add a **tie-breaker** sufficient to distinguish records under the business contract.

```java
Comparator<Entry> deterministic =
        Comparator.comparingInt((Entry e) -> e.priority)
                .thenComparing(e -> e.id);
```

### Does Parallel Execution Break Stable Sort?

You cannot say "parallel streams always make `sorted` unstable." For an **ordered stream**, `sorted` still guarantees stability **even when the pipeline runs in parallel**. For an **unordered stream**, stability is not guaranteed whether sequential or parallel.

**Do not confuse result order with side-effect order:** `parallelStream().sorted(...).forEach(System.out::println)` does not promise print order. `forEach` does not commit to respecting encounter order in parallel. If ordered output is required, use `collect(Collectors.toList())` or `forEachOrdered` when appropriate for the requirement.

## 9. `sorted` Is a Stateful Intermediate Operation, Not Free

`filter` and `map` are **stateless intermediate operations**: they can process one element at a time without holding the entire input to decide the next element. `sorted` is different: to know which element is smallest, it generally **must observe all input data** (or a pre-bounded subset).

Consequences:

- `sorted` typically costs around **O(n log n)** time for `n` elements with comparison-based sorting algorithms and may require **O(n)** buffer memory. Exact numbers depend on implementation, data, comparator, and parallelism.
- If the comparator is expensive (reading files, querying databases, calling APIs), sorting becomes very slow and can cause unpredictable side effects. A comparator should be **stateless, non-interfering**, and never mutate the stream source.
- With **infinite/unbounded sources**, `sorted()` followed by `limit(k)` generally **cannot produce a result** because sorting requires knowing the entire input. Placing `limit(k)` **before** `sorted()` bounds the set to sort; the order of the two operations changes the meaning.

Example:

```java
List<Integer> firstFiveSorted = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .sorted(Comparator.reverseOrder())
        .collect(Collectors.toList());
// [5, 4, 3, 2, 1]
```

This snippet sits inside a method and does not exhaust an infinite source: `limit(5)` comes **before** `sorted`.

### `sorted` Then `limit` Differs From `limit` Then `sorted`

Given source `[8,3,5,1,7]`:

```java
List<Integer> smallestTwo = Stream.of(8, 3, 5, 1, 7)
        .sorted()
        .limit(2)
        .collect(Collectors.toList());
// [1, 3]

List<Integer> firstTwoSorted = Stream.of(8, 3, 5, 1, 7)
        .limit(2)
        .sorted()
        .collect(Collectors.toList());
// [3, 8]
```

- `sorted().limit(2)`: takes the two smallest elements of **the entire finite source**.
- `limit(2).sorted()`: sorts only **the first two elements** emitted by the source.

Never reorder operations to "optimize" while ignoring business semantics.

### Laziness and Terminal Optimizations

Because `sorted` is intermediate, calling `stream.sorted()` **does not sort immediately**. Moreover, a Stream implementation may optimize away a stage **unnecessary for the terminal result**. For instance, `sorted().count()` is not a reliable way to force a Comparator to be called or force all side effects inside comparators/`peek` to run.

**Do not write comparators that log audits, count items, or update databases** relying on how many times `compare` is invoked: sorting algorithms do not guarantee comparison counts, and optimizations can alter execution.

## 10. Primitive Streams: `IntStream`, `LongStream`, `DoubleStream`

The primitive specializations of Stream in Java 8 provide:

```java
IntStream.sorted()
LongStream.sorted()
DoubleStream.sorted()
```

They sort in **natural numeric order** for each primitive type and **have no overload accepting a `Comparator`** like `Stream<T>.sorted(comparator)`.

Example:

```java
int[] numbers = IntStream.of(9, 4, 2).sorted().toArray();
// [2, 4, 9]
```

To sort an `IntStream` in descending order using a `Comparator`, you can convert to `Stream<Integer>`:

```java
List<Integer> reversed = IntStream.of(9, 4, 2)
        .boxed()
        .sorted(Comparator.reverseOrder())
        .collect(Collectors.toList());
// [9, 4, 2]
```

`boxed()` allocates wrapper objects, incurring boxing/memory cost. For very large datasets, consider practical alternatives: sort ascending as primitives first, then traverse the array in reverse if only descending sequence is needed; avoid boxing every number unnecessarily.

**Note on `DoubleStream.sorted()`:** order is defined by `Double.compare`, including special rules for `NaN`, `-0.0`, and `+0.0`. If the domain requires different `NaN` handling (such as dropping `NaN` before sorting), filter or state the policy explicitly rather than expecting floating-point comparison to match pure mathematical real numbers identically.

## 11. `sorted` Does Not Mutate the Source `List`; Differs From `List.sort`

Compare the two sorting approaches:

```java
List<Integer> source = new ArrayList<>(Arrays.asList(3, 1, 2));

List<Integer> copySorted = source.stream()
        .sorted()
        .collect(Collectors.toList());
// source     = [3, 1, 2]
// copySorted = [1, 2, 3]

source.sort(Comparator.naturalOrder());
// source     = [1, 2, 3]
```

This is a snippet inside a method with appropriate imports.

- `source.stream().sorted()` **does not re-sort `source`**. `collect` creates a separate result collection.
- `source.sort(comparator)` is a `List` method to **sort that `List` itself**, if the `List` supports the operation.
- `Collections.sort(list)` and `Arrays.sort(array)` are options for sorting specific storage structures; do not confuse them with Stream pipeline semantics.

**Shallow semantics:** if the Stream holds mutable objects, `sorted().collect(toList())` usually creates a new List yet **does not deep-copy elements**. Both Lists can reference the same objects. A comparator should never mutate objects during comparison, as doing so can break order consistency.

**No guaranteed concrete List type:** `Collectors.toList()` does not promise a specific implementation or mutability. If an `ArrayList` is needed, use `Collectors.toCollection(ArrayList::new)`. `Stream.toList()` was introduced in **Java 16** and returns an unmodifiable List; do not use it in code that must compile on Java 8.

## 12. Comparator Contract: Right Sign, Consistency, and No Overflow

A `Comparator` is not just a lambda returning any arbitrary integer. For sorting to be meaningful, comparisons must obey the **contract**:

1. **Antisymmetry in sign:** the sign of `compare(a,b)` must be the opposite of `compare(b,a)`.
2. **Transitivity:** if `a` precedes `b` and `b` precedes `c`, then `a` must precede `c` under the same order.
3. **Consistency when returning 0:** if `compare(a,b) == 0`, both elements must compare identically against any third element.
4. **No changing criteria during a sort:** the Comparator should be stateless, not depend on mutable variables changing between comparisons, and never interfere with the source.

### Avoid Overflow When Comparing

Avoid:

```java
Comparator<Employee> byScoreBad =
        (a, b) -> a.getScore() - b.getScore();
```

If scores can approach `Integer.MIN_VALUE`/`MAX_VALUE`, subtraction can **overflow** and return the wrong sign. Choose the safe way:

```java
Comparator<Employee> byScore =
        Comparator.comparingInt(Employee::getScore);

// Or:
Comparator<Employee> byScoreExplicit =
        (a, b) -> Integer.compare(a.getScore(), b.getScore());
```

For `long`, use `Long.compare` or `comparingLong`; for `double`, use `Double.compare` or `comparingDouble`.

### Comparator Consistent With `equals`: When Does It Matter?

`Comparator.compare(a,b) == 0` **does not necessarily** imply `a.equals(b)`. For example, comparing `Employee` only by score makes two different employees with equal scores compare as equal in order.

- **`Stream.sorted`** still keeps both elements; it **does not automatically delete order-tied elements**.
- **`Stream.distinct()`** uses `Object.equals`, not a comparator, as its deduplication rule.
- **`TreeSet`/`TreeMap`** use Comparator ordering as key-equality criteria; a comparator treating two distinct keys as tied can behave unexpectedly if inconsistent with `equals`.

If business requirements demand a total deterministic order, add a tie-breaker such as an appropriate identifier. If business requirements demand **key-based deduplication**, use a separate step/grouping with defined semantics instead of expecting `sorted(comparator)` to deduplicate.

### Comparators Always Returning 0 or Forming Cycles

A broken Comparator can make sorting yield unpredictable results or throw `IllegalArgumentException` on some implementations/inputs if the general contract is violated. Do not try to work around it by "catching exceptions and continuing"; fix the comparison logic.

**Good testing:** pick three values `a, b, c` and verify antisymmetry in sign, transitivity, and tie-breakers, including `null` and numeric extremes when valid in the domain.

## 13. Top-k, `distinct`, Ordering, and Performance

### Selecting the k Smallest/Largest Elements

```java
List<Integer> smallest = numbers.stream()
        .sorted()
        .limit(3)
        .collect(Collectors.toList());

List<Integer> largest = numbers.stream()
        .sorted(Comparator.reverseOrder())
        .limit(3)
        .collect(Collectors.toList());
```

These are snippets inside a method where `numbers` is a finite collection. They are easy to read, though sorting all `n` elements usually carries significant sorting cost.

If you only need **one** maximum/minimum element, `max(comparator)` or `min(comparator)` is a better terminal reduction than sorting everything just to take the first element:

```java
Optional<Employee> top = employees.stream()
        .max(Comparator.comparingInt(Employee::getScore));
```

`max` returns `Optional` because the stream may be empty. When multiple elements tie for maximum, do not make arbitrary assumptions about which element is chosen unless a tie-breaker specifies the requirement.

If a dataset is huge and only a very small top-k is needed, consider a bounded heap/priority-queue algorithm with suitable complexity, yet **do not optimize prematurely** when datasets are small and readable pipelines are the goal.

### `sorted()` Then `distinct()` Does Not Mean Sort Deduplicates

```java
List<Integer> result = Stream.of(3, 1, 3, 2)
        .sorted()
        .distinct()
        .collect(Collectors.toList());
// [1, 2, 3]
```

`distinct` drops duplicate values per `equals`; `sorted` only determines order and does not delete records on its own. Swapping `distinct`/`sorted` on integers yields the same final output in this example, whereas for objects, ordering/identity and performance can differ by pipeline; always check each operation's contract.

### `sorted` and Infinite Sources

Do not write `Stream.generate(...).sorted().limit(5)` expecting sort to find "the first five numbers." Sorting needs finite input to determine total order. If you want to sort a **five-element sample**, place `limit(5).sorted()`—and recognize this yields **the first five taken elements**, not the five smallest elements of an unbounded source.

## 14. Practical Mistakes and Fixes

| Misconception or Bug | Correct Handling |
| --- | --- |
| Using `sorted()` on a class without `Comparable` | Supply a `Comparator` or a valid natural order |
| Thinking `sorted()` also mutates the source `List` | Use `List.sort` for in-place sorting; use `Stream.sorted` for pipelines |
| Thinking `sorted` runs before a terminal | Intermediate operations are lazy; a terminal is needed to observe results |
| Using `Comparator.comparing(Employee::getScore)` believing there is no boxing | When the key is primitive, choose `comparingInt` |
| Using `a.score - b.score` | Can overflow; use `Integer.compare` |
| Putting `reversed()` at the end of a multi-key chain when only one key should be reversed | Reverse that key's comparator **before** `thenComparing` |
| Forgetting `null` in elements or keys | Use `nullsFirst`/`nullsLast` at the proper level, or filter/validate |
| Expecting String natural order to match Vietnamese dictionary order | Consider `Collator` with a specific `Locale` |
| Expecting `CASE_INSENSITIVE_ORDER` to distinguish strings differing only in case | It treats them as equal in order; add a tie-breaker if needed |
| Assuming `Stream.sorted` is always stable for every source | Stable when **ordered**; unordered has no stability guarantee |
| Thinking parallel `forEach` still prints in sorted order | Use `forEachOrdered` or `collect` |
| Using `sorted().limit(k)` on an infinite source | Does not terminate; limit input before sorting if sampling is intended |
| Using `sorted().count()` to trigger side effects in a comparator | Not guaranteed; never put side effects in comparators |
| Sorting the whole stream just for top-1 | `min` or `max` is usually better |
| Expecting `sorted(comparator)` to remove duplicates | Use `distinct` or key-based grouping with defined semantics |
| Using a non-transitive Comparator | Violates contract; fix logic and write tests |
| Calling `IntStream.sorted(Comparator)` | Primitive streams lack that overload; convert via `boxed()` or use another approach |
| Thinking `Collectors.toList()` always returns a mutable `ArrayList` | Not guaranteed; use `toCollection(ArrayList::new)` if needed |

## 15. Complete Java Program With Verified Test Output

Create the file **`StreamSortedDemo.java`**. The program verifies natural order, reverse order, String sorting, multi-criteria Comparator, stable sorting, null policy, primitive stream, and errors on incomparable data.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class StreamSortedDemo {
    static final class Employee {
        final String name;
        final String team;
        final int score;

        Employee(String name, String team, int score) {
            this.name = name;
            this.team = team;
            this.score = score;
        }

        String getName() { return name; }
        String getTeam() { return team; }
        int getScore() { return score; }

        @Override public String toString() {
            return name + "(" + team + "," + score + ")";
        }
    }

    static final class Entry {
        final String id;
        final int priority;
        Entry(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(3, 1, 10, 2, 2);
        System.out.println("natural=" + numbers.stream().sorted()
                .collect(Collectors.toList()));
        System.out.println("descending=" + numbers.stream()
                .sorted(Comparator.reverseOrder()).collect(Collectors.toList()));
        System.out.println("source=" + numbers);

        List<String> words = Arrays.asList("pear", "Apple", "banana");
        System.out.println("wordNatural=" + words.stream().sorted()
                .collect(Collectors.toList()));

        List<String> mixed = Arrays.asList("bob", "Alice", "alice", "BOB", "carol");
        System.out.println("caseInsensitive=" + mixed.stream()
                .sorted(String.CASE_INSENSITIVE_ORDER)
                .collect(Collectors.toList()));

        List<Employee> employees = Arrays.asList(
                new Employee("Mai", "Dev", 90),
                new Employee("An", "QA", 90),
                new Employee("Binh", "Dev", 70),
                new Employee("Lan", "Dev", 90),
                new Employee("Chi", "QA", 70),
                new Employee("Hoa", "QA", 90));

        Comparator<Employee> byTeamScoreName =
                Comparator.comparing(Employee::getTeam)
                        .thenComparing(Comparator.comparingInt(Employee::getScore)
                                .reversed())
                        .thenComparing(Employee::getName);

        System.out.println("employees=" + employees.stream()
                .sorted(byTeamScoreName).collect(Collectors.toList()));

        List<Entry> entries = Arrays.asList(
                new Entry("x", 2), new Entry("a", 1),
                new Entry("y", 2), new Entry("b", 1),
                new Entry("z", 2));
        System.out.println("stable=" + entries.stream()
                .sorted(Comparator.comparingInt(e -> e.priority))
                .map(e -> e.id).collect(Collectors.toList()));

        List<String> nullable = Arrays.asList("pear", null, "apple", null, "banana");
        System.out.println("nullsLast=" + nullable.stream()
                .sorted(Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
                .collect(Collectors.toList()));

        System.out.println("primitive=" + Arrays.toString(
                IntStream.of(9, 4, 2).sorted().toArray()));

        try {
            Stream.of(new Object(), new Object()).sorted().toArray();
        } catch (ClassCastException expected) {
            System.out.println("nonComparable=rejected");
        }

        try {
            Stream.of("a", null, "b").sorted().toArray();
        } catch (NullPointerException expected) {
            System.out.println("naturalNull=rejected");
        }
    }
}
```

Run on **JDK 17+** (the code uses APIs available since Java 8):

```bash
javac StreamSortedDemo.java
java StreamSortedDemo
```

**Exact stdout of the program on OpenJDK 24:**

```text
natural=[1, 2, 2, 3, 10]
descending=[10, 3, 2, 2, 1]
source=[3, 1, 10, 2, 2]
wordNatural=[Apple, banana, pear]
caseInsensitive=[Alice, alice, bob, BOB, carol]
employees=[Lan(Dev,90), Mai(Dev,90), Binh(Dev,70), An(QA,90), Hoa(QA,90), Chi(QA,70)]
stable=[a, b, x, y, z]
nullsLast=[apple, banana, pear, null, null]
primitive=[2, 4, 9]
nonComparable=rejected
naturalNull=rejected
```

### Output Breakdown

1. **`natural=[1,2,2,3,10]`**: `Integer` has ascending natural order; duplicates are preserved.
2. **`descending=[10,3,2,2,1]`**: `Comparator.reverseOrder()` reverses natural order.
3. **`source=[3,1,10,2,2]`**: the two `sorted`/`collect` pipelines **do not modify the source List**.
4. **`wordNatural=[Apple,banana,pear]`**: String natural order is case-sensitive per `String.compareTo`.
5. **`caseInsensitive=[Alice,alice,bob,BOB,carol]`**: ignores case when comparing; because the source is ordered and the sort is stable, original order within each tied group is preserved.
6. **`employees=...`**: `Dev` team precedes `QA`; within each team score 90 precedes 70; when scores tie, names sort ascending.
7. **`stable=[a,b,x,y,z]`**: `Entry` compares only by priority, preserving encounter order within equal-priority groups.
8. **`nullsLast=[apple,banana,pear,null,null]`**: Comparator null policy puts nulls at the end and sorts non-null elements case-insensitively.
9. **`primitive=[2,4,9]`**: `IntStream.sorted()` sorts in natural order without boxing.
10. **`nonComparable=rejected`**: natural sort on non-`Comparable` `Object`s throws `ClassCastException`.
11. **`naturalNull=rejected`**: natural sort encountering null during comparison throws `NullPointerException`.

The final two error examples **catch the exceptions intentionally**, so the program completes successfully. Never use exceptions as a mechanism for handling bad comparison orders in production; validate inputs and pick the right Comparator.

## 16. Self-Check Exercises With Answers

**Question 1.** Which rule does `sorted()` use?  
**Answer:** Natural ordering from the elements' `Comparable`.

**Question 2.** What does `sorted(Comparator.comparingInt(User::getAge))` do?  
Sorts by `age` ascending without needing to implement `Comparable<User>` (assuming `User` has `getAge(): int`).

**Question 3.** Does `sorted` modify the order of the source `List`?  
**No.** `List.sort` sorts the `List` itself if that is the goal.

**Question 4.** Why doesn't `Stream.of(1,2,3).sorted()` execute sorting immediately?  
Because `sorted` is a **lazy intermediate operation**; a terminal triggers evaluation.

**Question 5.** Can `sorted()` be safely used on a non-`Comparable` object?  
Not safely; when comparisons occur, it throws `ClassCastException`. Supply a `Comparator`.

**Question 6.** To sort team A–Z, score descending, name A–Z, where should `reversed` be placed?  
Reverse the **score Comparator** before chaining with `thenComparing`, rather than reversing the whole chain at the end.

**Question 7.** How does `Comparator.comparingInt` differ from `Comparator.comparing`?  
Extracts a **primitive `int` key**, avoiding wrapper boxing during key comparison.

**Question 8.** When is `sorted(Comparator.nullsLast(...))` used?  
When elements may be null and business policy wants nulls placed last.

**Question 9.** A key field may be null, while the object itself is non-null—how should that be handled?  
`Comparator.comparing(getter, Comparator.nullsLast(keyComparator))`.

**Question 10.** If two distinct elements make the Comparator return 0, will one element be lost after `sorted`?  
**No.** `sorted` does not deduplicate; ordered stable sort even preserves encounter order between them.

**Question 11.** For which streams is stability of `sorted` guaranteed?  
**Ordered streams**. Unordered streams have no stability guarantee.

**Question 12.** Does `parallelStream().sorted().forEach(print)` print in sorted order?  
**Not guaranteed**, because parallel `forEach` does not preserve encounter order. Use `forEachOrdered` or materialize results.

**Question 13.** Will `Stream.generate(...).sorted().limit(3)` easily finish?  
**No.** Sorting an infinite source requires knowing the entire input. To sort three sampled items, put `limit(3)` before `sorted()`.

**Question 14.** Is `IntStream.sorted(Comparator.reverseOrder())` valid?  
**No.** Primitive streams only have natural `sorted()`; you can call `boxed()` first.

**Question 15.** Should `int` values be compared using subtraction `a - b`?  
**No**, due to overflow risk. Use `Integer.compare` or `comparingInt`.

**Question 16.** Do `sorted(comparator)` and `distinct()` share the same equality criterion?  
**No.** `distinct` uses `equals`; the comparator uses `compare`.

**Question 17.** Can a Comparator returning 0 for two different keys affect `TreeSet`?  
**Yes.** `TreeSet` relies on the comparator to identify equal-order elements; consistency with `equals` must be evaluated when using sorted sets/maps.

**Question 18.** If you only need the single highest-scoring employee, must you sort everything?  
**No.** Use `max(Comparator.comparingInt(Employee::getScore))` and handle `Optional`.

## 17. Project Application Checklist

- [ ] Does the data have reliable **natural ordering**, or is a `Comparator` needed?
- [ ] Can `null` occur in **elements** or **keys**? What is the null policy?
- [ ] Is each criterion ascending or descending? Is `reversed()` placed at the **right level**?
- [ ] If a comparator returns ties, should encounter order be preserved or a tie-breaker added?
- [ ] Does the source have encounter order? Is `unordered()` or parallel `forEach` used?
- [ ] Does the Comparator satisfy **antisymmetry, transitivity, consistency**, remain side-effect-free, and avoid mutating the source?
- [ ] Is there any `int`/`long` subtraction inside a comparator that could overflow?
- [ ] Is locale-aware sorting required instead of String natural order?
- [ ] Is the Stream finite? Is `limit` placed before/after `sorted` as intended?
- [ ] Have sort/buffering costs been evaluated if data is large?
- [ ] Does anything mistakenly expect `sorted` to mutate the List or drop duplicates?
- [ ] If targeting Java 8, are Java 16+ APIs like `Stream.toList()` avoided?
- [ ] Are there unit tests for null, tie-breakers, duplicates, numeric extremes, and ordered/parallel execution where appropriate?

## 18. Summary and Official Sources

**`Stream.sorted()`** sorts by **natural ordering** from `Comparable`; **`Stream.sorted(Comparator)`** applies an application-defined order. Factories like `Comparator.comparing`, `comparingInt`, `thenComparing`, `reversed`, `nullsFirst`, and `nullsLast` help build readable comparators while preserving multi-criteria intent.

`sorted` is a **stateful intermediate operation** and may need to buffer an entire finite source. On **ordered streams**, sorting is stable; on unordered streams, there is no stability guarantee. `Stream.sorted` does not modify the source `List`, does not deduplicate, and does not control side-effect order in parallel `forEach`.

**The knowledge in this lesson still applies in modern Java.** When choosing a solution, prioritize semantic correctness, stability, cost, and readability over forcing Streams everywhere.

Official documentation:

- [Oracle Java SE — `Stream.sorted()` and `sorted(Comparator)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#sorted()).
- [Oracle Java SE — `Comparator` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).
- [Oracle Java SE — `Comparable` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html).
- [Oracle Java SE — `java.util.stream` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html).
- [Oracle Java SE — `List.sort`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#sort(java.util.Comparator)).
- [Oracle Java SE — `IntStream.sorted`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html#sorted()).
