# Collectors.collectingAndThen and Finalizing Stream Output

## 1. When Do You Need `collectingAndThen`?

In the Java Stream API, `Collectors.collectingAndThen` is a **collector adapter**: it accepts an existing collector, lets that collector accumulate the data, and then applies **one post-collection transformation** to produce the final result.

General syntax:

```java
Collector<T, ?, RR> adapted =
        Collectors.collectingAndThen(downstream, finisher);

RR result = stream.collect(adapted);
```

This is an illustrative syntax snippet: types `T`, `RR`, and the two variables `downstream`/`finisher` must be declared in actual code.

Meaning of the two parameters:

- **`downstream`:** the `Collector` performing the collection, such as `toList()`, `counting()`, `averagingInt()`, `maxBy()`, or `groupingBy()`.
- **`finisher`:** a `Function` transforming the **completed** downstream result into the desired output type or form: an unmodifiable list, formatted string, DTO, unwrapped `Optional` value, validation result, or nested structure.

Current API signature (since Java 8):

```java
public static <T, A, R, RR> Collector<T, A, RR> collectingAndThen(
        Collector<T, A, R> downstream,
        Function<R, RR> finisher)
```

| Symbol | Role |
| --- | --- |
| `T` | Input element type of the Stream |
| `A` | Intermediate container type used while downstream collects |
| `R` | Downstream result type before finalization |
| `RR` | Final result type after running finisher |

**Core point:** `finisher` is invoked after downstream finishes collecting. It **does not run once per element**. In a top-level `stream.collect(collectingAndThen(...))`, it finalizes that collection's result. If `collectingAndThen` is placed as the downstream of `groupingBy`, the inner finisher is applied to **each group's result**, not once to the entire map.

Visual example:

```text
Stream<T>
  └── collect(
        collectingAndThen(
            toList(),          // gather all elements into List<T>
            List::copyOf       // convert List<T> into unmodifiable List<T>
        )
      )
                  ↓
             Output List<T>
```

Do not use `collectingAndThen` just because you want to transform **each element**. For that, `map(...)` is the right choice:

```java
List<String> result = names.stream()
        .map(String::trim)    // runs for each name
        .collect(Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf   // runs after the whole list has been collected
        ));
```

This snippet illustrates usage in a context where `List<String> names` already exists.

## 2. Why Finalize Output After Collection?

Common situations:

1. **Lock down result structure**: create a list/map preventing callers from adding, editing, or removing elements.
2. **Convert result type**: collect into `Double` and format into `String`, or turn `Optional<T>` into an object matching business rules.
3. **Validate and normalize the whole result**: once all data is gathered, check set-wide invariants, sort, and produce an output copy.
4. **Finalize each group**: `groupingBy` builds groups, while `collectingAndThen` downstream turns each group into an unmodifiable list.
5. **Package a return structure**: construct a DTO/record from computed totals, counts, or statistics.

Comparison:

| Approach | Result and Semantics |
| --- | --- |
| `stream.collect(toList())` | Collects a `List`, though `Collectors.toList()` **makes no promise** on mutability, concrete class, or thread safety |
| `stream.collect(collectingAndThen(toList(), List::copyOf))` | Collects then returns an unmodifiable `List`, containing no `null` |
| `stream.collect(toUnmodifiableList())` | Collects directly into an unmodifiable `List`, since Java 10, rejecting `null` |
| `stream.toList()` | Terminal operation since Java 16, returning an unmodifiable `List`; not a collector adapter |
| `stream.collect(collectingAndThen(counting(), n -> "Count=" + n))` | Collects count as `Long`, then formats a `String` |

If you only need an unmodifiable list, on Java 17+ you can usually pick **`stream.toList()`** or **`Collectors.toUnmodifiableList()`** for clearer expression. `collectingAndThen` shines when you need to **combine a specific downstream collector with custom finalization logic**.

## 3. Pattern 1: Creating an Unmodifiable List from Collected Results

```java
List<String> immutableNames = names.stream()
        .collect(Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf));
```

This snippet assumes a context with `List<String> names`. `List.copyOf` has existed since Java 10:

- The returned list **forbids adding, removing, or replacing elements**; standard modification methods throw `UnsupportedOperationException`.
- `List.copyOf` rejects `null` elements; if the downstream output contains `null`, the finalization step throws `NullPointerException`.
- There is no guarantee the returned list is always a fresh physical copy. `List.copyOf` may reuse an input list that is already unmodifiable.
- If the inner elements are mutable objects, `List.copyOf` **does not make them immutable**. It only protects the list structure.

A Java 8–compatible alternative:

```java
List<String> readonlyNames = names.stream()
        .collect(Collectors.collectingAndThen(
                Collectors.toList(),
                Collections::unmodifiableList));
```

`Collections.unmodifiableList` creates an **unmodifiable view** over the passed-in list; if other code holds a reference to the underlying list and mutates it, the view reflects those changes. In a standard `toList()` call, the accumulated list is created internally and not exposed outside, yet it is still important to understand the difference between a **wrapper view** and an **unmodifiable copy**.

If you only need unmodifiable output on Java 17+, avoid adding an adapter when `Collectors.toUnmodifiableList()` or `Stream.toList()` already meets the exact requirement.

## 4. Pattern 2: Converting an Aggregated Result into Final Format

Example: wanting to display an average score with one decimal digit:

```java
String averageDisplay = tasks.stream()
        .collect(Collectors.collectingAndThen(
                Collectors.averagingInt(Task::points),
                value -> String.format(Locale.ROOT, "%.1f", value)));
```

The snippet above assumes `List<Task> tasks`, `record Task(..., int points)`, and relevant imports already exist.

The computation flow is:

```text
Task(3), Task(4), Task(5)
     ↓ averagingInt(Task::points)
            Double 4.0
     ↓ value -> String.format(Locale.ROOT, "%.1f", value)
            String "4.0"
```

`Locale.ROOT` ensures a consistent decimal separator when running on machines with different locales.

**Watch out for empty sources:** `Collectors.averagingInt(...)` returns `0.0` when there are no elements. That is the collector contract, **not automatically meaning the business average of an empty set is 0**. If business logic requires "no data" instead of 0, choose another downstream (such as collecting to a list and checking emptiness) or use `summarizingInt` to check `count` before deciding.

Example checking the count:

```java
String display = tasks.stream().collect(Collectors.collectingAndThen(
        Collectors.summarizingInt(Task::points),
        stats -> stats.getCount() == 0
                ? "N/A"
                : String.format(Locale.ROOT, "%.1f", stats.getAverage())
));
```

Here, the finisher is the natural place to apply **display rules based on the overall collected result**.

## 5. Pattern 3: Finalizing an `Optional` from `minBy` / `maxBy`

`maxBy` and `minBy` return `Optional<T>` because the dataset may be empty. `collectingAndThen` lets you define a clear business output right inside the pipeline.

Example picking the task with the highest points, or `"none"` if there are no tasks:

```java
Collector<Task, ?, String> topTitle = Collectors.collectingAndThen(
        Collectors.maxBy(Comparator.comparingInt(Task::points)),
        option -> option.map(Task::title).orElse("none"));

String title = tasks.stream().collect(topTitle);
```

This snippet assumes `Task`, `tasks`, and `java.util.*`, `java.util.stream.*` imports are declared.

| Source | Downstream Result | Final Result from Finisher |
| --- | --- | --- |
| Task list with max points 5 | `Optional.of(Task(..., "Auth", 5))` | `"Auth"` |
| Empty Stream | `Optional.empty()` | `"none"` |

If **having no result must be an error**, choose:

```java
option -> option.orElseThrow(
        () -> new IllegalStateException("Task list is empty"))
```

Do not call `Optional.get()` when an empty source is possible. `Optional.orElseThrow(Supplier)` has existed since Java 8 and is a clear way to signal a missing-result condition. You should also decide the policy for **tied scores**: if multiple elements share the maximum value, add a secondary criterion to select deterministically instead of depending on parallel execution order.

## 6. Pattern 4: Finalizing the Output of `groupingBy`

Group by team and collect task titles. If you only write:

```java
Map<String, List<String>> grouped = tasks.stream().collect(
        Collectors.groupingBy(
                Task::team,
                Collectors.mapping(Task::title, Collectors.toList())));
```

The result is a `Map` containing multiple `List`s, but the API gives no standard guarantee that the result containers are locked against modification.

### 6.1. Locking Only Each Group's List

```java
Map<String, List<String>> grouped = tasks.stream().collect(
        Collectors.groupingBy(
                Task::team,
                Collectors.mapping(
                        Task::title,
                        Collectors.collectingAndThen(
                                Collectors.toList(),
                                List::copyOf))));
```

Each **per-group list** becomes unmodifiable. However, **the outer Map remains mutable** if the underlying map implementation allows it; do not infer "values are locked so the whole Map is locked."

### 6.2. Locking Both the Map and the Inner Lists

```java
Collector<Task, ?, Map<String, List<String>>> byTeam =
        Collectors.collectingAndThen(
                Collectors.groupingBy(
                        Task::team,
                        TreeMap::new,
                        Collectors.mapping(
                                Task::title,
                                Collectors.collectingAndThen(
                                        Collectors.toList(),
                                        List::copyOf))),
                Collections::unmodifiableMap);

Map<String, List<String>> output = tasks.stream().collect(byTeam);
```

This snippet assumes `Task`, `tasks`, and imports already exist. There are **two levels of finalization**:

1. `collectingAndThen(toList(), List::copyOf)` inside `mapping` runs for **each group**, creating unmodifiable `List`s.
2. `collectingAndThen(groupingBy(...), Collections::unmodifiableMap)` on the outside runs after the Map finishes collecting, returning an unmodifiable Map.

`TreeMap::new` is chosen when **deterministic key order** is desired (here, natural `String` ordering). `Collections.unmodifiableMap` wraps the collected Map, thereby preserving `TreeMap` iteration order; `Map.copyOf` does not promise to preserve input Map iteration order.

Because `Task` is a record containing `String` and `int`, the Map and title lists form a reasonable read-only structure. With mutable element objects, two layers of container protection **do not provide deep immutability of all objects**. True deep immutability requires designing or copying the elements themselves.

## 7. Complete Java 17+ Example That Compiles and Runs

Create file **`CollectingAndThenDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;
import static java.util.stream.Collectors.*;

public class CollectingAndThenDemo {
    record Task(String team, String title, int points) {}

    private static boolean rejectsListChange(List<String> values) {
        try {
            values.add("extra");
            return false;
        } catch (UnsupportedOperationException expected) {
            return true;
        }
    }

    private static boolean rejectsMapChange(Map<String, List<String>> values) {
        try {
            values.put("C", List.of("Other"));
            return false;
        } catch (UnsupportedOperationException expected) {
            return true;
        }
    }

    public static void main(String[] args) {
        List<String> names = Stream.of("An", "Binh", "Chi")
                .collect(collectingAndThen(toList(), List::copyOf));
        System.out.println("names=" + names);
        System.out.println("namesUnmodifiable=" + rejectsListChange(names));

        List<Task> tasks = List.of(
                new Task("A", "API", 3),
                new Task("B", "UI", 4),
                new Task("A", "Auth", 5));

        String average = tasks.stream().collect(collectingAndThen(
                averagingInt(Task::points),
                value -> String.format(Locale.ROOT, "%.1f", value)));
        System.out.println("average=" + average);

        Comparator<Task> byPoints = Comparator.comparingInt(Task::points);
        Collector<Task, ?, String> topTitle = collectingAndThen(
                maxBy(byPoints),
                option -> option.map(Task::title).orElse("none"));
        System.out.println("topTitle=" + tasks.stream().collect(topTitle));
        System.out.println("emptyTopTitle=" + Stream.<Task>empty().collect(topTitle));

        Collector<Task, ?, Map<String, List<String>>> byTeam =
                collectingAndThen(
                        groupingBy(Task::team, TreeMap::new,
                                mapping(Task::title,
                                        collectingAndThen(toList(), List::copyOf))),
                        Collections::unmodifiableMap);

        Map<String, List<String>> groups = tasks.stream().collect(byTeam);
        System.out.println("groups=" + groups);
        System.out.println("nestedUnmodifiable=" +
                (rejectsMapChange(groups) && rejectsListChange(groups.get("A"))));
        System.out.println("parallelEqualsSequential=" +
                groups.equals(tasks.parallelStream().collect(byTeam)));
        System.out.println("emptyGroups=" + Stream.<Task>empty().collect(byTeam));

        Collector<String, ?, List<String>> freezingCollector =
                collectingAndThen(toList(), List::copyOf);
        System.out.println("identityFinish=" + freezingCollector.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
    }
}
```

Run:

```bash
javac CollectingAndThenDemo.java
java CollectingAndThenDemo
```

Expected output:

```text
names=[An, Binh, Chi]
namesUnmodifiable=true
average=4.0
topTitle=Auth
emptyTopTitle=none
groups={A=[API, Auth], B=[UI]}
nestedUnmodifiable=true
parallelEqualsSequential=true
emptyGroups={}
identityFinish=false
```

Explanation of output:

- `namesUnmodifiable=true` because `List.copyOf` creates a list forbidding element addition/removal.
- `average=4.0` from the three scores 3, 4, and 5.
- `topTitle=Auth` is the Task with the highest points; `emptyTopTitle=none` proves the finisher handles `Optional.empty()`.
- `groups={A=[API, Auth], B=[UI]}` because team names are sorted by `TreeMap` and task titles within each group follow the encounter order of the ordered source.
- `nestedUnmodifiable=true` because you cannot `put` into the Map and cannot `add` into a group's list.
- `parallelEqualsSequential=true` compares the same data and collector across both pipelines. This is test evidence for this concrete example, not a claim that any arbitrary custom collector is always parallel-safe.
- `emptyGroups={}`: `groupingBy` on an empty Stream builds an empty Map, and the outer finisher still returns an unmodifiable empty Map.
- `identityFinish=false`: because the adapter has a real finalization step, it cannot mark `IDENTITY_FINISH` to allow skipping it.

## 8. Empty Sources: Check the Downstream Contract First

`collectingAndThen` **does not independently define** empty-Stream behavior. The downstream runs first, and the finisher receives that result.

| Downstream | Result on Empty Stream | Example Finisher | Output Result |
| --- | --- | --- | --- |
| `toList()` | Empty list | `List::copyOf` | Unmodifiable empty list |
| `counting()` | `0L` | `count -> "Total=" + count` | `"Total=0"` |
| `averagingInt(Task::points)` | `0.0` | Format with one decimal digit | `"0.0"` |
| `maxBy(comparator)` | `Optional.empty()` | `o -> o.orElseThrow(...)` | Throws business exception |
| `maxBy(comparator)` | `Optional.empty()` | `o -> o.orElse(defaultValue)` | Returns fallback value |
| `groupingBy(key)` | Empty Map | `Collections::unmodifiableMap` | Unmodifiable empty Map |

**Standard approach:** check empty downstream behavior first, then clearly define whether the finisher returns a fallback, throws an error, or displays "no data". Do not test only with non-empty inputs.

Illustrative example that throws if the list is empty:

```java
List<String> requiredNames = Stream.<String>empty().collect(
        Collectors.collectingAndThen(
                Collectors.toList(),
                list -> {
                    if (list.isEmpty()) {
                        throw new IllegalArgumentException("At least one name is required");
                    }
                    return List.copyOf(list);
                }));
```

This snippet throws `IllegalArgumentException` per the rule written in the finisher. It is an intentional failure-branch example, not a succeeding program.

## 9. Parallelism, Ordering, `Collector.Characteristics`, and Cost

### 9.1. In Parallel, the Finisher Runs at the End of Collection

A `parallelStream()` may accumulate into intermediate containers and combine them. For a top-level `collect(collectingAndThen(downstream, finisher))`, **the finisher finalizes the already-merged result**; it is not applied per element, and it is not a combiner function. Do not write a finisher expecting it to run separately on each parallel partition.

The finisher should be a clean function that does not depend on who is running or external mutable state. If it reads a variable that can be mutated concurrently, the final result can become unpredictable.

### 9.2. `IDENTITY_FINISH` and Collector Characteristics

`Collector.Characteristics.IDENTITY_FINISH` states that the finisher can be skipped because the accumulation result is already the return value. `collectingAndThen` has a transformation step at the end, so **the adapted collector never has `IDENTITY_FINISH`**, even when the downstream collector has that characteristic.

Other characteristics such as `UNORDERED` or `CONCURRENT` depend on the downstream collector and its contract; the adapter does not turn a non-thread-safe collector into a thread-safe one. Check `collector.characteristics()` and the API documentation rather than guessing from method names.

### 9.3. Preserving Data Order

- `toList()` on a source with an encounter order (such as `List`) preserves element encounter order per the collector contract.
- `TreeMap::new` gives the Map deterministic key order; `HashMap` makes no iteration-order guarantee. `Map.copyOf` also makes no promise to preserve source iteration order.
- With unordered sources or unordered downstream collectors, do not force unit tests to expect fixed ordering when the API does not guarantee it.
- A contract-compliant collector still yields equivalent results when run in parallel, though execution time is not necessarily faster.

### 9.4. Avoid Making the Finisher Unnecessarily Expensive

`collectingAndThen(toList(), List::copyOf)` may have to iterate/copy the data structure to build an unmodifiable result. If you only want an unmodifiable list, `Stream.toList()`/`toUnmodifiableList()` is usually simpler. When the finisher needs to sort, validate the whole set, or assemble a DTO, that cost is a legitimate part of the requirement.

If the finisher needs to sort the collected list, you can write:

```java
List<String> sorted = names.stream().collect(
        Collectors.collectingAndThen(Collectors.toList(), list -> {
            list.sort(Comparator.naturalOrder());
            return List.copyOf(list);
        }));
```

`list.sort(...)` runs on the already-collected list. `List.copyOf` locks the final result. This snippet assumes strings are non-`null`; if `null` is possible, a separate comparison and copying policy is needed.

## 10. Common Pitfalls and Fixes

**Mistake 1 — Confusing the finisher with per-element transformation.**

`collectingAndThen(toList(), list -> ...)` receives a **List**, not individual elements one by one. To process each record, use `stream.map(...)` or `Collectors.mapping(...)` inside the downstream of `groupingBy`.

**Mistake 2 — Locking only the Map and forgetting the inner lists.**

`collectingAndThen(groupingBy(..., toList()), Collections::unmodifiableMap)` only makes the outer Map unmodifiable. The value `List`s remain mutable. To lock both levels of output, use `collectingAndThen(toList(), List::copyOf)` as each group's downstream **and** an outer finisher on the Map.

**Mistake 3 — Believing unmodifiable means deeply immutable.**

An unmodifiable `List<PersonMutable>` can still contain `PersonMutable` objects whose internal state changes. Build immutable snapshots of elements (such as records with immutable components) if business rules require it.

**Mistake 4 — Overlooking `null` when using `List.copyOf`/`toUnmodifiableList`.**

Both options reject null elements. Decide your policy: drop nulls via `filter(Objects::nonNull)`, replace with a valid value, or fail explicitly. Do not silently filter nulls if null carries business meaning.

**Mistake 5 — Using `orElseThrow` without considering empty input.**

`maxBy`/`minBy` return an empty Optional on empty sources. A finisher using `orElseThrow(...)` will throw. That is valid **when required**, provided tests cover the empty branch.

**Mistake 6 — Thinking every `collectingAndThen` is necessary.**

When `Collectors.toUnmodifiableList()` already exists, do not combine `toList()` with `List::copyOf` just to lock a list. If the goal is mapping each element to a name, use `map`. Use the adapter for **finalizing the aggregate result**.

**Mistake 7 — Assuming parallel results always have random order or are always faster.**

Results and encounter order depend on the source, operations, and collector. Test against the contract: assert values or ordering only when guaranteed by the API. Evaluate performance via well-designed benchmarks on realistic data, not a single ad-hoc run.

**Mistake 8 — Trying to mutate external shared state inside a finisher.**

For pure computation logic, a finisher should accept the downstream value and return a new value. Avoid mutating global variables, calling external systems, or logging to count executions. Intentional business integration may have exceptions, yet separating side effects from the collection pipeline makes testing much easier.

## 11. Project Adoption Checklist

- [ ] Which downstream collector is truly needed, and what is its result type `R`?
- [ ] What final output type `RR` is wanted: unmodifiable List, DTO, String, or value unwrapped from Optional?
- [ ] Does the finisher handle empty sources according to business rules?
- [ ] Can null elements appear? Are `List.copyOf`/`toUnmodifiableList` appropriate?
- [ ] If the result is a Map of Lists, should one level or both levels be locked?
- [ ] Are there encounter-order or Map key-order requirements?
- [ ] When using parallel streams, does the downstream have a suitable contract? Is the finisher pure and predictable?
- [ ] Do tests verify return values, unmodifiability, and empty/error branches?
- [ ] On Java 17+, would `toUnmodifiableList()` or `Stream.toList()` be simpler?

## Self-Practice

1. Collect `Stream.of("A", "BB", "CCC")` with `collectingAndThen(counting(), n -> "Items: " + n)`. What is the result? **`"Items: 3"`**.
2. What does `Stream.<String>empty().collect(collectingAndThen(maxBy(Comparator.naturalOrder()), o -> o.orElse("N/A")))` produce? **`"N/A"`**.
3. Does a `groupingBy` with `collectingAndThen(toList(), List::copyOf)` as downstream automatically make the outer Map unmodifiable? **No**: the inner lists are unmodifiable, while the outer Map is not locked.
4. With data containing `null`, will `collectingAndThen(toList(), List::copyOf)` always succeed? **No**: `List.copyOf` throws `NullPointerException` if a null element is present.
5. What does `collectingAndThen(toList(), List::copyOf)` return on an empty Stream? **An unmodifiable empty list**, not `Optional.empty()`.

## References (Currently Used APIs)

- [Oracle JDK 26 — Collectors.collectingAndThen and other Collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle JDK 25 — Collector and Characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html)
- [Oracle JDK 25 — List.copyOf and unmodifiable lists](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Oracle JDK 25 — Stream.toList and collect](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle JDK 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html)
