# Impact of Traversal Order and Parallel Mode in Streams

## Objective

A Java Stream describes a sequence of operations over data. When processing a Stream, two concepts must be distinguished:

- **Encounter order:** the logical order of elements determined by the data source or preceding operations.
- **Execution order:** the timing and order in which operations actually run on execution threads.

These two orders are not necessarily the same. A parallel Stream may process elements in various orders across multiple threads, yet still produce a result in encounter order if the source is ordered and the terminal operation requires preserving order.

Understanding this distinction helps avoid bugs when using forEach, findFirst, findAny, limit, takeWhile, dropWhile, and parallel operations.

## 1. What Is Encounter Order?

Encounter order is the order in which a Stream presents elements to the pipeline. This order usually originates from the data source:

- A List has an encounter order following the sequence of elements in the list.
- An array has an order according to its indices.
- A Stream created from a sequence of numbers is ordered according to that sequence.
- A HashSet does not guarantee a stable encounter order.
- A TreeSet iterates according to its comparator or natural order.

Example with a List:

~~~java
List<Integer> numbers = List.of(4, 1, 3, 2);

List<Integer> result = numbers.stream()
        .map(number -> number * 10)
        .toList();

System.out.println(result);
~~~

Output:

~~~text
[40, 10, 30, 20]
~~~

The map operation transforms values without losing the Stream's encounter order. Therefore, the result retains the 4, 1, 3, 2 order of the original List.

Some operations can establish or alter order:

- sorted() establishes an order according to a comparator or natural order.
- unordered() removes the encounter-order constraint of the Stream.
- Intermediate operations such as map and filter normally preserve encounter order if the source is ordered.

Do not assume that every Stream source is ordered. If a source does not define an encounter order, the program must not rely on a specific traversal order.

## 2. Sequential Stream and Parallel Stream

### Sequential Stream

A Sequential Stream executes the pipeline sequentially:

~~~java
List<Integer> result = numbers.stream()
        .map(number -> number * 2)
        .toList();
~~~

Elements are processed within one pipeline execution stream at a time. With a source that has an encounter order, the result of order-preserving operations retains that order.

### Parallel Stream

A Parallel Stream allows the pipeline to split work into chunks for parallel processing:

~~~java
List<Integer> result = numbers.parallelStream()
        .map(number -> number * 2)
        .toList();
~~~

Elements may be processed across multiple threads. An element appearing later in the source may finish processing before an earlier element.

However, with a source having an encounter order and a terminal operation requiring order, the result is still assembled in encounter order. For example, toList() on an ordered Stream preserves the encounter order of elements even when the pipeline runs in parallel.

**Key takeaway:** parallel() changes the execution mode; it does not automatically erase encounter order. Parallel processing also does not guarantee faster execution; the overhead of splitting work, synchronization, and combining results can outweigh the benefit for small datasets or lightweight operations.

## 3. forEach and forEachOrdered

Both operations perform an action on each element, but they have different guarantees regarding order.

### forEach

forEach does not guarantee encounter order when running on an ordered parallel Stream:

~~~java
numbers.parallelStream()
        .forEach(System.out::println);
~~~

Actions may execute on multiple threads in arbitrary order. Therefore, do not rely on the printed line order to represent the original order.

On a sequential Stream, forEach typically processes in pipeline traversal order, but the API does not provide an explicit ordering guarantee like forEachOrdered. If the program needs an explicit guarantee of encounter order, use forEachOrdered.

### forEachOrdered

forEachOrdered performs actions in encounter order if the Stream is ordered:

~~~java
numbers.parallelStream()
        .forEachOrdered(System.out::println);
~~~

Even though the pipeline is parallel, the final action is still performed in encounter order. The action on one element happens before the action on the next element according to the happens-before relationship specified for this operation.

forEachOrdered can reduce parallelism at the result-consumption stage because actions must follow order. Use it only when action order actually matters.

| Operation | Sequential Stream | Parallel Stream with encounter order |
|---|---|---|
| forEach | Typically follows traversal order, but lacks an ordering guarantee like forEachOrdered | Does not guarantee encounter order |
| forEachOrdered | Follows encounter order | Guarantees encounter order |

If the Stream has no encounter order, forEachOrdered cannot restore an original order that does not exist.

## 4. findFirst and findAny

Both operations find an element matching the pipeline, but they differ in ordering guarantees.

### findFirst

findFirst returns the first element in encounter order if the Stream is ordered:

~~~java
Optional<Integer> first = numbers.parallelStream().findFirst();
~~~

For a List containing 4, 1, 3, 2, the result is 4. In a parallel Stream, ensuring the first element is found may require coordination among processing chunks.

### findAny

findAny returns an arbitrary element:

~~~java
Optional<Integer> any = numbers.parallelStream().findAny();
~~~

There is no guarantee that the result is the first element. The result may vary between runs or execution strategies, especially in parallel mode.

findAny is appropriate when the program only needs some matching element and does not care about its position.

| Criterion | findFirst | findAny |
|---|---|---|
| Guarantees first element | Yes, if the Stream has an encounter order | No |
| Usable with parallel Stream | Yes | Yes |
| Ordering constraint | Higher when the first element must be determined | More flexible |
| When appropriate | Exact first element is needed | Any matching element suffices |

Both return an Optional. If the Stream is empty, the result is Optional.empty().

## 5. unordered() and Its Impact on Stateful Operations

unordered() returns a Stream equivalent in elements but without the encounter-order guarantee. It does not shuffle data according to a specific algorithm and does not turn a Stream into parallel by itself.

Example:

~~~java
long count = numbers.parallelStream()
        .unordered()
        .limit(2)
        .count();
~~~

The count result is 2 if the source has enough elements. The two chosen elements are not guaranteed to be the first two elements of the List.

When order does not matter, removing the ordering constraint can help some parallel operations reduce coordination overhead. However, unordered() should only be used when any accepted result satisfies the business requirement.

### limit and skip

For an ordered Stream:

- limit(n) keeps at most the first n elements in encounter order.
- skip(n) skips the first n elements in encounter order.

On an ordered parallel Stream, these two operations may require coordination to pinpoint the exact start of the sequence, reducing performance.

After unordered(), the program no longer requires selecting or skipping the exact leading elements in source order. This can allow more efficient parallel execution, though the specific subset of elements may differ.

## 6. takeWhile and dropWhile in Java 9+

Java 9 added takeWhile and dropWhile to Stream. These operations are useful when processing the beginning of a sequence based on a condition.

For a Stream with an encounter order:

- takeWhile(predicate) keeps the longest prefix whose elements all satisfy the predicate; stops at the first non-matching element.
- dropWhile(predicate) discards the longest prefix whose elements all satisfy the predicate; keeps the remainder.

Example:

~~~java
List<Integer> values = List.of(1, 2, 3, 4, 2, 5);

List<Integer> prefix = values.stream()
        .takeWhile(value -> value < 4)
        .toList();

List<Integer> remainder = values.stream()
        .dropWhile(value -> value < 4)
        .toList();

System.out.println(prefix);
System.out.println(remainder);
~~~

Output:

~~~text
[1, 2, 3]
[4, 2, 5]
~~~

The element 4 is the first element that fails the condition, so takeWhile stops there and dropWhile starts keeping from there. The value 2 appearing after 4 is still kept because dropWhile only discards the contiguous prefix.

### When the Stream Lacks an Encounter Order

On an unordered Stream, takeWhile and dropWhile no longer have prefix semantics in a fixed order. The operations may select or discard a subset of matching elements according to the rules for unordered Streams.

Therefore, if the requirement is to take an exact leading segment of a List, keep encounter order. Only call unordered() when the logic accepts selecting or discarding matching elements without relying on their original positions.

In an ordered parallel Stream, takeWhile and dropWhile can incur coordination overhead to preserve the prefix. Measure performance with real data before optimizing.

## 7. Side Effects, Shared State, and Thread Safety

A common mistake is mutating a shared object inside a parallel Stream operation:

~~~java
List<Integer> result = new ArrayList<>();

numbers.parallelStream()
        .forEach(result::add); // Not safe
~~~

ArrayList does not support concurrent modification by multiple threads in this way. Results may be wrong, lose elements, or throw errors due to concurrent access.

Prefer operations without side effects and use a collector to gather results:

~~~java
List<Integer> result = numbers.parallelStream()
        .map(number -> number * 2)
        .toList();
~~~

For a Stream with an encounter order, toList() preserves encounter order. Stream.toList() has been available since Java 16 and returns an unmodifiable List.

If you need to collect into a different structure, use an appropriate collector:

~~~java
Set<Integer> unique = numbers.parallelStream()
        .collect(Collectors.toSet());
~~~

Set does not guarantee encounter order. If an ordered result is needed, choose a structure or collector matching the requirement, such as TreeSet when sorted order is desired.

### Stateless and Non-Interfering

Functions passed to a Stream should be:

- **Stateless:** results do not depend on mutable external state across invocations.
- **Non-interfering:** does not modify the Stream's data source while the pipeline is processing that source.

For example, do not use an external counter inside map:

~~~java
int[] counter = {0};

numbers.parallelStream()
        .map(number -> {
            counter[0]++;
            return number * 2;
        })
        .toList();
~~~

counter[0] is accessed by multiple threads without synchronization. The result may be inaccurate. Use count(), reduce(), or an appropriate collector to express the computation.

Also do not rely on peek() to guarantee that a mandatory side effect always executes. The Stream may optimize the pipeline and skip executing certain intermediate operations if they do not affect the final result.

## 8. Complete Example: Ordering and Parallel Streams

File StreamOrderDemo.java:

~~~java
import java.util.ArrayList;
import java.util.List;

public class StreamOrderDemo {
    public static void main(String[] args) {
        List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

        List<Integer> mapped = source.parallelStream()
                .map(value -> value * 10)
                .toList();

        List<Integer> orderedActions = new ArrayList<>();
        source.parallelStream()
                .forEachOrdered(orderedActions::add);

        int first = source.parallelStream()
                .findFirst()
                .orElseThrow();

        int any = source.parallelStream()
                .findAny()
                .orElseThrow();

        List<Integer> prefix = source.parallelStream()
                .takeWhile(value -> value < 4)
                .toList();

        List<Integer> remainder = source.parallelStream()
                .dropWhile(value -> value < 4)
                .toList();

        long unorderedLimitCount = source.parallelStream()
                .unordered()
                .limit(3)
                .count();

        System.out.println("parallel toList: " + mapped);
        System.out.println("forEachOrdered: " + orderedActions);
        System.out.println("findFirst: " + first);
        System.out.println("findAny is a source member: " + source.contains(any));
        System.out.println("takeWhile: " + prefix);
        System.out.println("dropWhile: " + remainder);
        System.out.println("unordered limit count: " + unorderedLimitCount);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 StreamOrderDemo.java
java StreamOrderDemo
~~~

Standard output:

~~~text
parallel toList: [10, 20, 30, 40, 50, 60]
forEachOrdered: [1, 2, 3, 4, 5, 6]
findFirst: 1
findAny is a source member: true
takeWhile: [1, 2, 3]
dropWhile: [4, 5, 6]
unordered limit count: 3
~~~

The check line for findAny only verifies that the returned value belongs to the source. The specific value could be any element in the source. The example avoids printing that value directly to prevent giving the false impression that findAny always returns the first element.

The example uses a parallel Stream yet achieves deterministic results for operations with encounter-order guarantees. unordered().limit(3) only guarantees that the counted number of elements is 3, not which specific three elements are chosen.

## 9. Choosing Operations by Requirement

| Requirement | Appropriate operation |
|---|---|
| Traverse and process every element without needing order | forEach |
| Perform actions in encounter order | forEachOrdered |
| Get the exact first element | findFirst |
| Get any matching element | findAny |
| Keep the first n elements in source order | limit |
| Discard the first n elements in source order | skip |
| Keep the prefix satisfying a condition | takeWhile |
| Discard the prefix satisfying a condition | dropWhile |
| Drop the encounter-order constraint when business logic permits | unordered |
| Create a List preserving the order of an ordered Stream | toList |

## 10. Checklist When Reviewing Parallel Streams

- Determine whether the source has an encounter order.
- Distinguish thread execution order from result order.
- Use forEachOrdered when the final action must follow exact order.
- Use findFirst when the first element is needed; use findAny when any matching element suffices.
- Only use unordered() if business logic does not depend on order.
- Inspect limit, skip, takeWhile, and dropWhile because they may require coordination to preserve order.
- Avoid mutating shared state inside parallel map, filter, or forEach.
- Prefer reduce and collectors to aggregate data.
- Do not assume a parallel Stream is always faster than a sequential Stream.
- Benchmark with representative data and test both correctness and thread safety.

Traversal order is part of Stream semantics when the source has an encounter order. Parallel mode only changes how work is executed; it does not automatically erase guarantees on the output. By clearly identifying requirements for ordering, state, and side effects, you can choose the right Stream operations while still taking advantage of parallel processing when beneficial.
