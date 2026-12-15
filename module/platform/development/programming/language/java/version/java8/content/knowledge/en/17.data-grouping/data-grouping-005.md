# Collectors.partitioningBy and two boolean branches in Java Stream

## 1. Problem: splitting data by a true/false condition

In a Stream pipeline, many tasks require **dividing all elements into two groups**: passed/failed, valid/invalid, active/inactive, even/odd. From Java 8 through current JDKs, `Collectors.partitioningBy` is the standard collector for this case.

For example, given scores `[8, 5, 9, 4, 6]` and the condition `score >= 6`, we want:

- **`true` branch**: `[8, 9, 6]` — elements satisfying the condition.
- **`false` branch**: `[5, 4]` — elements not satisfying the condition.

`partitioningBy` takes a **`Predicate<T>`**, i.e., a function taking an element `T` and returning `boolean`. When calling `stream.collect(...)`, the Stream traverses the data, evaluates the condition, and puts elements into the corresponding branch.

~~~java
Map<Boolean, List<Integer>> parts = scores.stream()
        .collect(Collectors.partitioningBy(score -> score >= 6));

List<Integer> passed = parts.get(true);
List<Integer> failed = parts.get(false);
~~~

This is **illustrative code**, assuming `scores` is a `List<Integer>` and `Map`, `List`, `Collectors` are imported. Both lists are created in **a single collect**. With a source having encounter order such as `List.stream()`, the order of elements inside each `List` follows their appearance order in the source.

**Do not misunderstand:** `true`/`false` are outcomes of the predicate, not built-in labels of the data. If the predicate is `score < 6`, the meanings of the two branches are **reversed**.

## 2. Two overloads and return types

In `java.util.stream.Collectors`, there are two overloads applicable to this topic:

~~~java
// 1. Without a downstream:
static <T> Collector<T, ?, Map<Boolean, List<T>>>
    partitioningBy(Predicate<? super T> predicate)

// 2. With a downstream to reduce/collect each branch separately:
static <T, D, A> Collector<T, ?, Map<Boolean, D>>
    partitioningBy(
        Predicate<? super T> predicate,
        Collector<? super T, A, D> downstream)
~~~

These are **illustrative API declarations**, not two standalone methods you can paste into a class to run. Both overloads have existed since Java 8 and continue to be supported in modern Java.

| Component | Role |
| --- | --- |
| `Predicate<? super T>` | Classifies each element into the `true` or `false` branch. |
| `Map<Boolean, List<T>>` | Result of the one-argument overload: each branch holds a list of original elements. |
| `Collector<? super T, A, D> downstream` | Separate accumulation over elements of each branch: counting, summing, extracting names, finding max, etc. |
| `Map<Boolean, D>` | Result of the two-argument overload: each branch holds a value `D` produced by the downstream, not necessarily a `List`. |
| `collect(...)` | Terminal operation triggering source traversal and executing the partitioning. |

Suppose `Stream<Student>` with condition `Student::isPassed`:

~~~java
// Get the Student objects in each branch.
Map<Boolean, List<Student>> byStatus = students.stream()
        .collect(Collectors.partitioningBy(Student::isPassed));

// Count the Students in each branch.
Map<Boolean, Long> countByStatus = students.stream()
        .collect(Collectors.partitioningBy(
                Student::isPassed,
                Collectors.counting()));
~~~

The two `collect` calls here use **two new streams** created separately from the `students` collection. You must not reuse the same `Stream` object after a terminal operation.

## 3. Core contract: both boolean keys are always present

This is the most important distinction when using `partitioningBy`:

**The result Map always contains mappings for both `Boolean.TRUE` and `Boolean.FALSE`**, even when the source is empty or when all elements go into only one branch. This contract is explicitly stated in current Java Javadoc.

| Source / condition | `result.get(true)` with default overload | `result.get(false)` |
| --- | --- | --- |
| `[2, 3, 4]`, predicate `n % 2 == 0` | `[2, 4]` | `[3]` |
| `[2, 4]`, predicate `n % 2 == 0` | `[2, 4]` | `[]` |
| `[1, 3]`, predicate `n % 2 == 0` | `[]` | `[1, 3]` |
| Empty Stream | `[]` | `[]` |

The table describes **list values**, not the iteration order of `Map` entries. To tell which branch is which, access them via `get(true)` or `get(false)`.

~~~java
Map<Boolean, List<Integer>> emptyParts =
        Stream.<Integer>empty()
                .collect(Collectors.partitioningBy(n -> n % 2 == 0));

System.out.println(emptyParts.containsKey(true));  // true
System.out.println(emptyParts.containsKey(false)); // true
System.out.println(emptyParts.get(true).isEmpty()); // true
System.out.println(emptyParts.get(false).isEmpty());// true
~~~

This snippet is illustrative only; full imports appear in the runnable program in Section 5.

**Practical consequence:** With the default collector, you can access `result.get(true)` and `result.get(false)` and iterate both lists **without manually filling in a missing key**. However, rely only on the two-key contract and `List` type, not on a specific `Map`/`List` implementation class.

### 3.1. Empty branch when a downstream is used

With `partitioningBy(predicate, downstream)`, the `Map` still always has both keys, while the value for an empty branch **depends on the downstream**. Current Javadoc explains: for a branch with no elements, the value is created by the downstream's **supplier**, followed by applying the downstream's **finisher**.

| Downstream | Value when a branch has no elements |
| --- | --- |
| `Collectors.toList()` | Empty list `[]` |
| `Collectors.toSet()` | Empty `Set`; do not infer print order |
| `Collectors.counting()` | `0L` |
| `Collectors.summingInt(mapper)` | `0` |
| `Collectors.averagingInt(mapper)` | `0.0` |
| `Collectors.maxBy(comparator)` | `Optional.empty()` |
| `Collectors.mapping(mapper, toList())` | Empty list |

Do not assume that **every** downstream produces a business-valid "empty" value. A custom downstream or finisher like `Optional::get` can **throw an exception on an empty branch**. Design the downstream to handle empty cases upfront.

## 4. Why two-branch partitioning beats filtering twice

You could write two `filter` passes over a collection:

~~~java
List<Integer> passed = scores.stream()
        .filter(n -> n >= 6)
        .collect(Collectors.toList());

List<Integer> failed = scores.stream()
        .filter(n -> n < 6)
        .collect(Collectors.toList());
~~~

This is **illustrative code**. It creates **two pipelines**, each traversing the data from the beginning. For large sources, expensive checks, or single-pass sources, `partitioningBy` clearly expresses the intent to **split the same input into two complementary branches in one collect**:

~~~java
Map<Boolean, List<Integer>> parts = scores.stream()
        .collect(Collectors.partitioningBy(n -> n >= 6));
~~~

During partitioning, each element enters **exactly one of the two branches** based on the predicate value at evaluation time. Thus, for normal input data, if `trueCount` and `falseCount` are the sizes of the two lists, then `trueCount + falseCount` equals the total number of collected elements (including elements with equal values).

`partitioningBy` **does not deduplicate**, **does not sort**, and **does not filter out** elements. If deduplication or transformation is needed, apply appropriate operations before collecting or use an intentional downstream.

## 5. Complete Java program: partitioning, counting, mapping, and empty branches

Save the code below as **PartitioningByDemo.java**. The program uses Java 8 APIs, runs on JDK 17+, and does not depend on `Map` iteration order.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class PartitioningByDemo {
    static final class Student {
        private final String name;
        private final int score;

        Student(String name, int score) {
            this.name = name;
            this.score = score;
        }

        String getName() {
            return name;
        }

        int getScore() {
            return score;
        }

        boolean isPassed() {
            return score >= 6;
        }
    }

    public static void main(String[] args) {
        List<Student> students = Arrays.asList(
                new Student("An", 8),
                new Student("Binh", 5),
                new Student("Chi", 9),
                new Student("Dung", 4),
                new Student("Em", 6));

        // Default: two lists hold the original Student objects.
        Map<Boolean, List<Student>> byPass = students.stream()
                .collect(Collectors.partitioningBy(Student::isPassed));

        List<String> passing = byPass.get(true).stream()
                .map(Student::getName)
                .collect(Collectors.toList());
        List<String> failing = byPass.get(false).stream()
                .map(Student::getName)
                .collect(Collectors.toList());

        System.out.println("pass names = " + passing);
        System.out.println("fail names = " + failing);

        // Downstream counts elements in each branch.
        Map<Boolean, Long> counts = students.stream()
                .collect(Collectors.partitioningBy(
                        Student::isPassed,
                        Collectors.counting()));
        System.out.println("pass count = " + counts.get(true)
                + ", fail count = " + counts.get(false));

        // Downstream maps Student to name in each branch.
        Map<Boolean, List<String>> names = students.stream()
                .collect(Collectors.partitioningBy(
                        Student::isPassed,
                        Collectors.mapping(
                                Student::getName,
                                Collectors.toList())));
        System.out.println("mapped pass = " + names.get(true));
        System.out.println("mapped fail = " + names.get(false));

        // Downstream computes separate averages for each branch.
        Map<Boolean, Double> averages = students.stream()
                .collect(Collectors.partitioningBy(
                        Student::isPassed,
                        Collectors.averagingInt(Student::getScore)));
        System.out.println("pass average = "
                + String.format(Locale.ROOT, "%.2f", averages.get(true)));
        System.out.println("fail average = "
                + String.format(Locale.ROOT, "%.2f", averages.get(false)));

        // Downstream picks the highest-scoring student in each branch.
        Map<Boolean, Optional<Student>> best = students.stream()
                .collect(Collectors.partitioningBy(
                        Student::isPassed,
                        Collectors.maxBy(
                                Comparator.comparingInt(Student::getScore))));
        System.out.println("best pass = "
                + best.get(true).map(Student::getName).orElse("none"));
        System.out.println("best fail = "
                + best.get(false).map(Student::getName).orElse("none"));

        // Both keys always exist even when the source is completely empty.
        Map<Boolean, List<Integer>> empty = Stream.<Integer>empty()
                .collect(Collectors.partitioningBy(n -> n % 2 == 0));
        System.out.println("empty keys = " + empty.keySet().size()
                + "; true = " + empty.get(true).size()
                + "; false = " + empty.get(false).size());

        // An empty branch with counting() downstream has value 0L.
        Map<Boolean, Long> allPassed = Arrays.asList(7, 8).stream()
                .collect(Collectors.partitioningBy(
                        n -> n >= 6,
                        Collectors.counting()));
        System.out.println("onlyPassed count = " + allPassed.get(true)
                + ", noPassed count = " + allPassed.get(false));
    }
}
~~~

Compile and run with JDK 17+ (verifying Java 8 compatibility):

~~~bash
javac --release 8 PartitioningByDemo.java
java PartitioningByDemo
~~~

**Exact stdout:**

~~~text
pass names = [An, Chi, Em]
fail names = [Binh, Dung]
pass count = 3, fail count = 2
mapped pass = [An, Chi, Em]
mapped fail = [Binh, Dung]
pass average = 7.67
fail average = 4.50
best pass = Chi
best fail = Binh
empty keys = 2; true = 0; false = 0
onlyPassed count = 2, noPassed count = 0
~~~

When reading the output, note:

1. The source is a `List` with encounter order, so the order of names in each list reflects input order. The code **does not print the whole `Map`**, because `Map` key iteration order is not promised.
2. `passing` and `failing` are two lists created from the partitioned results; they contain only names for printing, while `byPass` holds the `Student` objects themselves.
3. `counting()` produces `Long`; counts `3L` and `2L` print as `3` and `2`.
4. `mapping(Student::getName, toList())` directly produces `Map<Boolean, List<String>>`. When only names are needed, you can avoid re-iterating the `Student` lists.
5. `averagingInt` returns `Double`, and `String.format(Locale.ROOT, "%.2f", ...)` fixes the decimal separator as a period in output.
6. `maxBy` returns `Optional<Student>` for both branches; if a branch is empty, `Optional.empty()` must be handled, e.g., with `orElse`.
7. An empty source still produces a `Map` with both keys and two empty lists. When only passing data exists, the failing branch has value `0L` with `counting()`.

## 6. Comparing partitioningBy and groupingBy

Both group data, yet they differ in purpose and **key contract**.

| Criterion | `partitioningBy(predicate)` | `groupingBy(classifier)` |
| --- | --- | --- |
| Function accepted | `Predicate<T>` → `boolean` | `Function<T, K>` → key `K` |
| Branch structure | **Strictly two logical branches:** `true`/`false` | One or more groups depending on classifier output |
| When a branch has no elements | **Key still exists** with empty list | **Does not create a key** if no element maps to that key |
| When entire source is empty | `Map` has both boolean keys | `Map` has no groups |
| Common type | `Map<Boolean, List<T>>` | `Map<K, List<T>>` |
| When to use | One true/false condition where both branches must be read clearly | Grouping by multiple values such as department, status, or product type |

Exact example of the empty-branch difference:

~~~java
// Illustrative snippet: only even numbers.
List<Integer> values = Arrays.asList(2, 4);

Map<Boolean, List<Integer>> partitioned = values.stream()
        .collect(Collectors.partitioningBy(n -> n % 2 == 0));

Map<Boolean, List<Integer>> grouped = values.stream()
        .collect(Collectors.groupingBy(n -> n % 2 == 0));

// partitioned.get(false) is an empty list.
// grouped.containsKey(false) is false; grouped.get(false) is null.
~~~

Because `groupingBy` creates a key only when the classifier actually returns that key, `groupingBy(n -> predicate)` should not be treated as a fully equivalent replacement for `partitioningBy(predicate)`. If the business domain has **three statuses** like `PENDING`, `APPROVED`, `REJECTED`, using `groupingBy` on status models it more accurately; forcing three states into a boolean can lose meaning.

### 6.1. Element order vs. key order

In a pipeline with **encounter order** and a `toList()` downstream, elements within **each list** preserve their relative appearance order in that branch. For example, input `[8, 5, 9, 4, 6]` yields `[8, 9, 6]` in the `true` branch and `[5, 4]` in the `false` branch.

This does **not** mean the `Map` will iterate `false` before `true` or vice versa. Do not write logic like "the first entry is the passing group." If stable display order is needed, label and access both keys explicitly:

~~~java
System.out.println("Passed: " + parts.get(true));
System.out.println("Not passed: " + parts.get(false));
~~~

The snippet above assumes `parts` has already been created. If the source Stream is **unordered**, relying on element order within the `List` is also unfounded.

## 7. Useful downstreams and selection rules

The downstream runs **separately for each branch**. Choose it based on the output data type the problem genuinely needs, rather than always keeping every element in a `List` and post-processing afterward.

| Need | Collector | Result |
| --- | --- | --- |
| Keep all objects in each branch | `partitioningBy(p)` | `Map<Boolean, List<T>>` |
| Count each branch | `partitioningBy(p, counting())` | `Map<Boolean, Long>` |
| Total sales per branch | `partitioningBy(p, summingLong(Order::getAmount))` | `Map<Boolean, Long>` |
| Average per branch | `partitioningBy(p, averagingInt(Item::getScore))` | `Map<Boolean, Double>` |
| Extract only name field | `partitioningBy(p, mapping(User::getName, toList()))` | `Map<Boolean, List<String>>` |
| Deduplicate values in each branch | `partitioningBy(p, mapping(User::getRole, toSet()))` | `Map<Boolean, Set<Role>>` |
| Get maximum element | `partitioningBy(p, maxBy(comparator))` | `Map<Boolean, Optional<T>>` |
| Min/max/sum/count/average stats of `int` | `partitioningBy(p, summarizingInt(mapper))` | `Map<Boolean, IntSummaryStatistics>` |

The expressions in the table are **abbreviated templates**, assuming domain types `Order`/`Item`/`User`, a valid predicate `p`, an appropriate `comparator`, and `import static java.util.stream.Collectors.*;`. These are not standalone programs.

### 7.1. Reading an empty branch when the downstream does not return a List

Do not write:

~~~java
Map<Boolean, Long> counts = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n > 0, Collectors.counting()));

// Type error: counts.get(true).size()
~~~

`counts.get(true)` has type `Long`, which has no `size()`. When using `counting()`, check via `counts.get(true)` or compare against `0L`.

Similarly, when the downstream is `maxBy`, each branch holds an `Optional<T>`; calling `get()` on `Optional.empty()` throws `NoSuchElementException`. Use `ifPresent`, `map`, `orElse`, or intentional absence handling.

### 7.2. Downstreams also have contract limits

`Collectors.toList()` does not promise an `ArrayList` or mutability; `Collectors.toSet()` does not promise iteration order, implementation class, or mutability. When `toList()/toSet()` are used as downstreams in `partitioningBy`, those limitations **still apply**.

If you need a specific list type supporting add/remove, request the collector explicitly:

~~~java
Map<Boolean, java.util.ArrayList<Integer>> parts = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n % 2 == 0,
                Collectors.toCollection(java.util.ArrayList::new)));
~~~

This is an **illustrative snippet** with `numbers` of type `Collection<Integer>`. It guarantees each branch is an `ArrayList` per the requested downstream. Do not cast `(ArrayList<T>) result.get(true)` merely because an implementation was observed on a specific JDK version.

## 8. Accurate, stable predicates and null handling

### 8.1. Write predicates matching exact business meaning

Define the condition once, with a clear name when logic is complex:

~~~java
java.util.function.Predicate<Order> isOverdue =
        order -> !order.isPaid() && order.getDueDate().isBefore(today);

Map<Boolean, List<Order>> byOverdue = orders.stream()
        .collect(Collectors.partitioningBy(isOverdue));
~~~

This is an **illustration in a system having appropriate `Order`, `today`, and `orders` types**. The `true` branch holds unpaid and overdue orders; the `false` branch holds **all remaining cases**, including already-paid orders and orders not yet due. The `false` branch does not necessarily consist solely of "unpaid and not yet due" orders.

If you want three states—"paid / unpaid and overdue / unpaid and not yet due"—represent them with an enum and use `groupingBy`; a boolean predicate cannot preserve three independent states.

### 8.2. Nulls in the source

`partitioningBy` does not automatically skip `null` elements. If the Stream contains `null` and the predicate dereferences the element, such as `s -> s.length() > 3`, collection will throw `NullPointerException`. Define the business meaning of null clearly:

~~~java
// Approach 1: discard null before partitioning.
Map<Boolean, List<String>> nonNullParts = values.stream()
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.partitioningBy(s -> s.length() > 3));

// Approach 2: treat null as failing the condition.
// The false branch will also contain nulls.
Map<Boolean, List<String>> includingNull = values.stream()
        .collect(Collectors.partitioningBy(
                s -> s != null && s.length() > 3));
~~~

These two examples are **not equivalent**: the first reduces the number of elements partitioned, while the second assigns every element to one of the two branches. If business rules require distinguishing `null` as a third state, a boolean-keyed `Map` cannot represent it.

### 8.3. Predicates should have no side effects

Do not use predicates to write required business logs, increment external counters, modify the source, or depend on execution order. When running `parallelStream()`, evaluation can occur across multiple threads and not in an expected observed order.

A pure predicate like `student -> student.getScore() >= 6` keeps results meaningful and easy to test. If scores change while the Stream runs, classification can become non-deterministic or violate non-interference with the source.

## 9. Performance characteristics and returned collection contracts

### 9.1. Collect consumes the data

`partitioningBy` **is not a short-circuiting operation**: to build both complete groups, terminal `collect` generally must traverse all remaining elements in the pipeline. On an infinite stream without an appropriate limit, `collect` will never complete. If you only need to know "whether any element matches," `anyMatch(predicate)` is more suitable because it can stop early.

With the default overload, all output elements are stored in two lists, so memory grows with input size. When only counts are needed, `partitioningBy(predicate, counting())` avoids holding full lists; `collect` still traverses the source, but accumulated memory is significantly smaller.

### 9.2. Sequential, parallel, and thread safety

`partitioningBy` works with both `stream().collect(...)` and `parallelStream().collect(...)`. The Stream framework may use thread-local accumulators and combine results. This **does not mean** the returned `Map` and `List`s are safe for concurrent modification by multiple threads afterward.

According to Javadoc, **there are no guarantees about**:

- The concrete `Map` or `List` class used for the result.
- Mutability of collections after `collect`.
- Serializability.
- Thread safety of the returned `Map`/`List`.

If you need to mutate or share results, make decisions based on explicit collection contracts or apply appropriate copying/synchronization. Do not cast results to `HashMap`/`ArrayList` and treat that as an API guarantee.

### 9.3. Do not rely on Map iteration order

A program might observe `{false=[...], true=[...]}` on one JDK and assume that order is fixed. The contract promises only **two keys**, not the order of `entrySet()`, `keySet()`, or `toString()`. When printing reports, display the two groups by accessing `get(false)` and `get(true)` in the desired order.

### 9.4. Do not force boolean as a model for every problem

Two boolean branches work when two conditions are exact complements. If logic needs multiple labels, priority levels, an "unknown" state, or failure reasons, use a status type and `groupingBy` rather than layering boolean partitions that lose information.

## 10. Common mistakes and fixes

**Mistake 1 — Assuming an empty branch will not appear.** With `partitioningBy`, `containsKey(true)` and `containsKey(false)` are always true. With the default overload, a branch with no elements is an empty list. Do not check for `null` to detect an empty branch; use `isEmpty()`.

**Mistake 2 — Confusing `true` with "passing group" regardless of predicate.** The `true` key only means the predicate returned `true`. Name predicates clearly and test boundary inputs; flipping a comparison sign swaps the meaning of the two branches.

**Mistake 3 — Using `groupingBy` and assuming both keys exist.** `groupingBy` creates keys only when data exists; the difference shows clearly on empty inputs and single-outcome inputs. Choose `partitioningBy` when the two-key contract is needed.

**Mistake 4 — Assuming Map iteration order.** Do not depend on `Map.toString()` or entry positions; access directly using the `Boolean` key.

**Mistake 5 — Thinking `partitioningBy` automatically deduplicates or sorts.** It only splits by predicate. If deduplication or sorting is needed, design separate operations and consider encounter order.

**Mistake 6 — Forgetting the downstream type.** With `counting()`, each branch has type `Long`, not `List`; with `maxBy`, it is `Optional<T>` and can be empty; with `mapping(..., toSet())`, it is a `Set` with no index access.

**Mistake 7 — Not handling empty branches when using a finisher.** A downstream must produce a valid result from a branch with zero elements. Operations like `Optional::get` on `Optional.empty()` will throw an exception; handle missing data with a meaningful result.

**Mistake 8 — Using boolean to hide a third state.** The `false` branch collects every case failing the predicate. When `UNKNOWN`/`PENDING` must be distinguished, use a multi-valued status type.

**Mistake 9 — Expecting collect to short-circuit on an infinite source.** `collect` needs full output for both branches; bound the source appropriately or use a short-circuiting terminal operation if only a yes/no answer is needed.

**Mistake 10 — Mutating input data or updating shared variables in the predicate.** Violates stateless/non-interfering rules and causes bugs under parallel execution. Let the collector handle accumulation.

## 11. Check-your-understanding questions

**Question 1.** What branches does `Stream.of(1, 2, 3, 4).collect(partitioningBy(n -> n % 2 == 0))` have?

**Answer:** `true → [2, 4]`, `false → [1, 3]` if the source is ordered such as `Stream.of`. The `Map` contains both `Boolean` keys; do not infer `Map` display order.

**Question 2.** With `Stream.of(2, 4)`, what does `partitioningBy(n -> n % 2 == 0)` return for `get(false)`?

**Answer:** An empty list `[]`, **not `null`**.

**Question 3.** With an empty Stream, what does `partitioningBy(p, counting())` return for `get(true)` and `get(false)`?

**Answer:** Both equal `0L`. Both keys exist even though the predicate was never applied to any element.

**Question 4.** Why does `groupingBy(n -> n % 2 == 0)` not completely replace `partitioningBy(n -> n % 2 == 0)`?

**Answer:** `groupingBy` does not create a key for a branch with no data; `partitioningBy` always has both keys.

**Question 5.** When needing `Map<Boolean, List<String>>` from `Stream<Student>`, which collector should be chosen?

**Answer:** `partitioningBy(Student::isPassed, mapping(Student::getName, toList()))` with appropriate static imports. The downstream directly builds the name list for each branch.

**Question 6.** Can `parallelStream().collect(partitioningBy(p))` be used, and is the result thread-safe for concurrent writes?

**Answer:** It can be used on a parallel stream. However, the returned `Map`/`List` has **no thread-safety guarantee** for concurrent modification.

**Question 7.** Is `partitioningBy(p)` the fastest way just to know whether any element satisfies `p`?

**Answer:** Usually not the right tool. `anyMatch(p)` can stop as soon as one matching element is found; `partitioningBy` must collect both branches completely.

## 12. Summary

- `partitioningBy(predicate)` produces **`Map<Boolean, List<T>>`**, placing each element into the `true` or `false` branch based on the predicate result.
- **Both Boolean keys always exist**, even for an empty source or when one branch has no data.
- `partitioningBy(predicate, downstream)` produces **`Map<Boolean, D>`**; an empty branch receives the result produced by the downstream from an empty accumulation state.
- **`partitioningBy` differs from `groupingBy`** primarily in predicate type and the two-key guarantee, especially on empty data.
- Do not rely on implementation classes, mutability, serialization, thread safety, or `Map` iteration order; access `get(true)`/`get(false)`.
- Choose the downstream for **the data actually needed**: `counting` when only counts are needed; `mapping` when only fields are needed; `maxBy` when only the maximum element is needed.
- Predicates should have clear semantics, no side effects, and handle null/unknown states according to business contracts.
- All core API examples in this lesson have existed since Java 8 and remain in use on current JDKs.

### Official references

- [Oracle Java SE 8 — Collectors, partitioningBy and downstreams](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Collectors, two-key contract and empty branches](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Stream, collect and encounter order](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 8 — Predicate](https://docs.oracle.com/javase/8/docs/api/java/util/function/Predicate.html)
