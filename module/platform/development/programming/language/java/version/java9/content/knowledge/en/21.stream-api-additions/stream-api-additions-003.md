# Differences from filter, limit, and skip

In the Stream API, `filter`, `limit`, and `skip` have been available since Java 8. Java 9 added `takeWhile` and `dropWhile` to process a leading segment (prefix) of a stream based on a condition.

All of these are intermediate operations: they construct a new pipeline and execute only when a terminal operation such as `toList()`, `count()`, or `forEach()` is called. They do not modify the source collection. The difference lies in how elements are selected: by condition across the whole stream, by position, or by a contiguous segment starting from the beginning of the stream.

## 1. Distinguishing the Five Operations

Suppose a stream has an encounter order and contains:

```java
List<Integer> values = List.of(3, 6, 2, 8, 4, 10, 1, 12);
Predicate<Integer> belowEight = value -> value < 8;
```

The operations have the following semantics:

| Operation | Element selection rule | When an element fails the condition |
|---|---|---|
| `filter(p)` | Keeps every element satisfying the predicate at any position | Discards that element and continues evaluating the rest |
| `takeWhile(p)` | Keeps the longest contiguous segment from the start where all elements satisfy the predicate | Stops taking elements at the first boundary; subsequent elements are excluded from the result |
| `dropWhile(p)` | Discards the longest contiguous segment from the start where all elements satisfy the predicate | Starts keeping from the first non-matching element, along with all remaining elements |
| `limit(n)` | Keeps at most n leading elements in encounter order | Does not check a predicate |
| `skip(n)` | Discards n leading elements in encounter order, keeps the rest | Does not check a predicate |

A helpful way to remember them:

- `filter` asks for each element: “Does this element satisfy the condition?”
- `takeWhile` asks: “How far does the beginning of the stream continue to satisfy the condition?”
- `dropWhile` asks: “How far should the leading segment satisfying the condition be discarded?”
- `limit` and `skip` simply count elements by position.

`takeWhile` and `dropWhile` are not alternative ways of writing `filter`. An element appearing after the first boundary may satisfy the predicate yet still be dropped by `takeWhile`; conversely, `dropWhile` keeps that element.

## 2. Direct Example

With data `[3, 6, 2, 8, 4, 10, 1, 12]` and condition `value < 8`:

```java
import java.util.List;
import java.util.function.Predicate;

public class Main {
    public static void main(String[] args) {
        List<Integer> values = List.of(3, 6, 2, 8, 4, 10, 1, 12);
        Predicate<Integer> belowEight = value -> value < 8;

        System.out.println("filter: "
                + values.stream().filter(belowEight).toList());
        System.out.println("takeWhile: "
                + values.stream().takeWhile(belowEight).toList());
        System.out.println("dropWhile: "
                + values.stream().dropWhile(belowEight).toList());
        System.out.println("limit(4): "
                + values.stream().limit(4).toList());
        System.out.println("skip(2): "
                + values.stream().skip(2).toList());

        System.out.println("filter then limit: "
                + values.stream().filter(belowEight).limit(4).toList());
        System.out.println("limit then filter: "
                + values.stream().limit(4).filter(belowEight).toList());

        System.out.println("takeWhile first fails: "
                + List.of(9, 3, 6).stream().takeWhile(belowEight).toList());
        System.out.println("dropWhile first fails: "
                + List.of(9, 3, 6).stream().dropWhile(belowEight).toList());
    }
}
```

Save the code in `Main.java`, compile and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
filter: [3, 6, 2, 4, 1]
takeWhile: [3, 6, 2]
dropWhile: [8, 4, 10, 1, 12]
limit(4): [3, 6, 2, 8]
skip(2): [2, 8, 4, 10, 1, 12]
filter then limit: [3, 6, 2, 4]
limit then filter: [3, 6, 2]
takeWhile first fails: []
dropWhile first fails: [9, 3, 6]
```

Result analysis:

1. `filter` keeps both `4` and `1` because they satisfy the condition, even though they appear after the non-matching values `8` and `10`.
2. `takeWhile` only takes `3, 6, 2`. Upon encountering `8` for the first time, it ends the taken segment. `4` and `1` afterward are not considered for inclusion.
3. `dropWhile` discards `3, 6, 2` and keeps from `8` to the end. The remainder still includes `4` and `1` even though they satisfy the condition.
4. `limit(4)` takes the first four positions, regardless of whether values are less than 8.
5. `skip(2)` skips the first two positions and keeps starting from the third element.
6. `filter(...).limit(4)` finds matching elements first, then takes at most four matching results. `limit(4).filter(...)` restricts to the first four elements before filtering; thus the results differ.
7. If the first element fails the predicate, `takeWhile` returns an empty stream. `dropWhile` has no prefix to discard so it keeps the entire ordered stream intact.

## 3. Prefix Rules for takeWhile and dropWhile

For an ordered stream, a prefix is a contiguous segment of elements starting from the beginning of the stream. The boundary occurs at the first element that fails the predicate.

Suppose the predicate is `p`:

```text
Source:      A  B  C  D  E  F
Predicate:   ✓  ✓  ✓  ✗  ✓  ✗

takeWhile:   A  B  C
dropWhile:   ✗  ✗  ✗  D  E  F
filter:      A  B  C     E
```

In the diagram, ✓ and ✗ indicate predicate results. `takeWhile` keeps only the prefix before boundary D. `dropWhile` discards that prefix, keeping D and all elements after D. `filter` continues keeping all matching elements on both sides of the boundary.

Edge cases:

| Data in encounter order | `takeWhile(p)` | `dropWhile(p)` |
|---|---|---|
| Empty stream | Empty | Empty |
| All elements match | Keeps all | Empty |
| No elements match | Empty | Keeps all |
| First element does not match | Empty | Keeps all |
| A matching prefix, followed by a non-matching element | Keeps prefix | Keeps from the first non-matching element onward |

The predicate must be non-null. Passing a null predicate throws `NullPointerException` when constructing the pipeline.

## 4. Difference from filter

`filter` evaluates the condition on every element processed by the pipeline. It does not stop selecting elements simply because one element fails. A subsequent element can still be kept if it satisfies the predicate.

`takeWhile` and `dropWhile` only have prefix semantics when the stream has an encounter order. They use the position of the first non-matching element to determine the boundary.

Example:

```java
List<Integer> values = List.of(2, 4, 9, 6, 8);
Predicate<Integer> even = value -> value % 2 == 0;

System.out.println(values.stream().filter(even).toList());
System.out.println(values.stream().takeWhile(even).toList());
System.out.println(values.stream().dropWhile(even).toList());
```

Output:

```text
[2, 4, 6, 8]
[2, 4]
[9, 6, 8]
```

After `9`, `filter` still keeps `6` and `8`. `takeWhile` stops at `9`. `dropWhile` keeps `9` and the remainder, including the even numbers afterward.

Use `filter` when you need to filter every element by a condition. Use `takeWhile` when you need to take a leading segment while a condition holds. Use `dropWhile` when you need to discard a matching leading segment and process the rest.

## 5. Difference from limit and skip

`limit(n)` and `skip(n)` are based on element counts, not conditions. With an ordered stream, `limit(3)` takes the first three elements and `skip(3)` discards the first three elements.

`takeWhile(p)` has an output count that depends on the data and the predicate. It may return 0, 1, or many elements. `dropWhile(p)` likewise takes no fixed count; where the remainder starts depends on the first occurrence where the predicate fails.

Example with the same source:

```java
List<Integer> values = List.of(3, 6, 2, 8, 4, 10, 1, 12);
Predicate<Integer> belowEight = value -> value < 8;

List<Integer> prefix = values.stream()
        .takeWhile(belowEight)
        .toList();

List<Integer> firstFour = values.stream()
        .limit(4)
        .toList();

List<Integer> suffix = values.stream()
        .dropWhile(belowEight)
        .toList();

List<Integer> afterTwo = values.stream()
        .skip(2)
        .toList();
```

`prefix` is `[3, 6, 2]` because the condition stops at `8`. `firstFour` is `[3, 6, 2, 8]` because it takes the exact first four positions. `suffix` is `[8, 4, 10, 1, 12]` because it discards the first three elements matching the condition. `afterTwo` is `[2, 8, 4, 10, 1, 12]` because it discards the exact first two positions.

Pay attention to the order in which operations are combined. `filter(p).limit(n)` means filtering first and then taking at most n matching elements. `limit(n).filter(p)` only filters within the first n elements. The two pipelines do not necessarily produce the same result.

Similarly, `filter(p).skip(n)` skips n elements from the filtered results, whereas `skip(n).filter(p)` skips n source elements before filtering.

`limit` takes a non-negative count; `skip` also takes a non-negative count. Passing a negative number to either operation throws `IllegalArgumentException`. With `limit(0)`, the result is empty; `skip(0)` retains all elements.

## 6. Encounter Order, Unordered Streams, and Parallel Streams

The prefix rules above apply directly to streams with an encounter order, such as `List.stream()`. Encounter order is the order in which a stream source guarantees to supply elements; it does not necessarily mean ascending or descending sorted order.

When a stream is unordered, there is no stable concept of a prefix. Under the Stream API contract:

- `takeWhile` is allowed to take any subset of the elements matching the predicate, including the empty set. If all elements match, it takes all; if no elements match, it takes none.
- `dropWhile` is allowed to discard any subset of the elements matching the predicate, including the empty set. If all elements match, it discards all; if no elements match, it discards none.
- `filter` still retains all elements matching the predicate; the order of results is not guaranteed when the source has no encounter order.
- `limit` and `skip` likewise do not guarantee selecting/discarding specific elements according to the original order when the stream is unordered.

The ordering constraint can be dropped with `unordered()` when business logic does not depend on order:

```java
List<Integer> selected = values.parallelStream()
        .unordered()
        .filter(value -> value < 8)
        .toList();
```

Do not call `unordered()` solely for optimization if the result must preserve the original source order or require an exact prefix. Removing encounter order changes the semantics of order-dependent operations.

With an ordered parallel stream, `takeWhile` and `dropWhile` can incur significant cost because the runtime must determine the prefix boundary in encounter order. `limit` and `skip` may also require coordination to preserve the exact leading stream positions. When order is meaningless for the problem, an unordered stream can allow more efficient parallel execution; measure performance and verify that the semantic change is acceptable.

## 7. Laziness, Short-Circuiting, and Stream Usage

Intermediate operations only describe the pipeline. Predicates or element-selection operations execute when a terminal operation begins consuming the stream.

- `filter` is a stateless intermediate operation. It does not maintain a prefix or position counter.
- `takeWhile` is a stateful and short-circuiting intermediate operation: on an ordered stream, once the first non-matching element is identified, no element after it is included in the result.
- `dropWhile` is a stateful intermediate operation: it must locate the boundary before emitting the suffix.
- `limit` is stateful and short-circuiting; `skip` is stateful because it must skip the requested number of leading elements.

The short-circuiting of `takeWhile` or `limit` does not mean every predicate invocation in a parallel pipeline will stop instantaneously at the exact moment one thread finds the boundary. Tasks already executing in parallel may have already processed additional elements. Do not rely on predicate invocation counts or side effects inside predicates to drive business logic.

A stream can also be consumed only once. If you need to compare multiple operations as in the example above, create a new stream from the source for each pipeline; do not invoke multiple terminal operations on the same consumed stream.

## 8. Operation Selection Table

| Need | Choose |
|---|---|
| Keep all elements matching a condition, even after non-matching elements | `filter` |
| Keep the contiguous leading segment until the first non-matching element is encountered | `takeWhile` |
| Discard the contiguous leading segment matching a condition, keep the rest | `dropWhile` |
| Keep at most n leading elements in encounter order | `limit` |
| Discard n leading elements in encounter order | `skip` |

Before choosing, ask yourself whether your problem's condition applies per element or to the boundary of a leading segment, and whether the number of elements to process is fixed or depends on a predicate. The answer will determine the right operation.

`takeWhile` and `dropWhile` add prefix-processing capabilities to the Stream API from Java 9 onward. They address a different requirement than `filter`, `limit`, and `skip`: determining the first predicate boundary on an ordered stream. Understanding encounter order, pipeline composition order, and the behavior of unordered/parallel streams helps write pipelines that yield correct results and avoid wrong assumptions about performance.
