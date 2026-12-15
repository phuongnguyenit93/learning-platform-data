# Timing of Condition Checking and Next-Element Generation in Streams

Since Java 9, Stream provides the overload **iterate(seed, hasNext, next)** to generate a sequence of elements by an iteration rule and terminate automatically when a condition no longer holds. A key topic for this overload is **execution order**: the stream creates a candidate element with the `next` function, checks the candidate with the `hasNext` predicate, and only then passes the candidate into the pipeline. These steps happen only when a terminal operation requests elements.

Understanding when these two functions are called lets you accurately predict which elements are emitted, when the stream stops, and whether an element may be generated yet not emitted.

## 1. Streams Process Data Lazily

A Java Stream describes a data-processing pipeline. Intermediate operations such as map, filter, peek, and limit generally only build the pipeline; they do not traverse data at the moment they are called. Traversal begins when a terminal operation such as forEach, toList, reduce, count, or findFirst is invoked.

This mechanism is called **lazy evaluation**. It allows the pipeline to process only the necessary amount of data. Terminal operations capable of stopping early such as findFirst, anyMatch, or limit can cause the source to generate only part of the elements.

With Stream.iterate, this means calling the method to create the Stream does not automatically run the predicate or the next function. Those functions are only called when the pipeline begins requesting elements.

## 2. Three-Parameter iterate Overload from Java 9

General signature:

~~~java
static <T> Stream<T> iterate(
    T seed,
    Predicate<? super T> hasNext,
    UnaryOperator<T> next
)
~~~

The three parameters have the following roles:

- **seed:** the starting element of the sequence.
- **hasNext:** predicate checking whether a candidate element is allowed to appear in the Stream.
- **next:** function producing the next element from the current element, typically returning a new value of the same type T.

The returned Stream is sequential and ordered. The predicate is applied to the seed and each subsequent element before that element is emitted to the pipeline. When the predicate returns false, the Stream terminates. The next function is not called again after the condition fails.

The three-parameter overload was added in Java 9. It is suitable when you want to generate a sequence with an explicit stopping condition right at the source, such as generating integers from 1 to 5.

~~~java
Stream<Integer> numbers =
        Stream.iterate(1, number -> number <= 5, number -> number + 1);
~~~

The result when traversing the entire Stream is:

~~~text
1
2
3
4
5
~~~

The condition uses <= so element 5 is still emitted. When candidate element 6 is generated, the predicate returns false and the Stream terminates; 6 does not appear in the output.

## 3. Order of Candidate Generation, Checking, and Emission

Three actions must be distinguished in the process:

1. **Check the seed:** when the first element is needed, the Stream calls hasNext(seed). If the result is true, the seed is emitted. If false, the Stream is empty and the next function is never called.
2. **Generate the next candidate:** when the pipeline needs another element, the Stream calls next(current) to produce a new candidate from the previous element.
3. **Check the candidate:** the Stream calls hasNext(candidate). If true, the candidate is emitted. If false, the candidate is discarded and the Stream terminates; the next function is not called further.

Example with seed 1, condition number <= 3, and next function number + 1:

| Step | Action | Result |
|---|---|---|
| First | hasNext(1) | true, emits 1 |
| Next | next(1) creates 2; hasNext(2) | true, emits 2 |
| Next | next(2) creates 3; hasNext(3) | true, emits 3 |
| Final | next(3) creates 4; hasNext(4) | false, does not emit 4 and terminates |

Thus, when fully traversing a finite sequence with a terminal operation that reads to the end, the next function can generate **one final candidate that is not emitted**. That candidate is produced so the predicate can check whether the sequence has ended.

This point is easy to confuse: the predicate checks the candidate element before that element is emitted. To obtain the next candidate, the next function must run first; the predicate then decides whether the candidate is admitted into the Stream.

## 4. Runnable Example: Observing When Both Functions Are Called

Save the program as **IterateTimingDemo.java**. The example uses Java 17 or later and records each invocation of hasNext and next so you can clearly see the execution order.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

public class IterateTimingDemo {

    private static Stream<Integer> sequence(List<String> events) {
        return Stream.iterate(
                1,
                value -> {
                    events.add("hasNext(" + value + ")");
                    return value <= 3;
                },
                value -> {
                    int candidate = value + 1;
                    events.add("next(" + value + ") -> " + candidate);
                    return candidate;
                });
    }

    public static void main(String[] args) {
        List<String> fullEvents = new ArrayList<>();
        Stream<Integer> fullStream = sequence(fullEvents);

        System.out.println("after creation: " + fullEvents);
        List<Integer> fullValues = fullStream.toList();

        System.out.println("values: " + fullValues);
        fullEvents.forEach(System.out::println);

        List<String> limitedEvents = new ArrayList<>();
        List<Integer> limitedValues =
                sequence(limitedEvents).limit(3).toList();

        System.out.println("limited values: " + limitedValues);
        limitedEvents.forEach(System.out::println);

        List<String> firstEvents = new ArrayList<>();
        Integer firstValue = sequence(firstEvents).findFirst().orElse(-1);

        System.out.println("first value: " + firstValue);
        firstEvents.forEach(System.out::println);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 IterateTimingDemo.java
java IterateTimingDemo
~~~

Stdout output:

~~~text
after creation: []
values: [1, 2, 3]
hasNext(1)
next(1) -> 2
hasNext(2)
next(2) -> 3
hasNext(3)
next(3) -> 4
hasNext(4)
limited values: [1, 2, 3]
hasNext(1)
next(1) -> 2
hasNext(2)
next(2) -> 3
hasNext(3)
first value: 1
hasNext(1)
~~~

Explanation of each part:

- **after creation: []** proves that calling sequence to construct the Stream has not yet executed the predicate or the next function.
- When toList() is called, the pipeline traverses until the predicate returns false. Therefore, after emitting 3, the next function creates 4 and hasNext(4) checks it and terminates. The value 4 is not in the resulting list.
- With limit(3), the pipeline only requests three elements. The predicate is checked for 1, 2, and 3; the next function only needs to create 2 and 3. There is no request for a fourth element, so 4 is never generated.
- With findFirst(), the pipeline only needs the first element. The Stream checks hasNext(1), emits 1, and stops; the next function is not called.

The side effects writing into the events list are solely for observing execution order in this learning example. In real applications, keep the predicate and next function stateless and avoid relying on side effects to determine results.

## 5. Traversal Demand, Terminal Operations, and Short-Circuiting

The number of times hasNext and next are invoked depends on how many elements the pipeline needs. Terminal operations may require full traversal or stop immediately once enough results are obtained. Note: `limit(n)` is a short-circuiting intermediate operation, not a terminal operation. It caps how many elements the pipeline requests from the source; a downstream terminal operation (such as `toList()` or `forEach()`) triggers traversal and can stop once n elements are received.

| Operation | Traversal demand | Effect on iterate |
|---|---|---|
| toList() | Traverses until the source ends | May generate a final candidate rejected by the predicate |
| forEach() | Traverses completely | Continues generating and checking until the predicate is false |
| limit(n) + terminal operation | Terminal operation needs at most n elements | After n elements are obtained, the pipeline can stop requesting more from the source |
| findFirst() | Needs only the first element | If the seed is valid, next does not need to run |
| anyMatch() | Stops when a matching element is found | May generate only part of the sequence |
| noneMatch() | Stops when the predicate returns true for an element; result is then false | May not traverse the entire source |

For example, if the Stream is created with condition number <= 100 but the pipeline only calls limit(5), the source only needs to generate and check the first five elements. There is no need to generate the sixth element to prove the sequence's termination condition.

If the iterate predicate stops before n elements are reached, limit(n) returns only the elements actually present in the source. limit does not synthesize extra elements to reach the count.

One important note: a Stream is single-use. Once a terminal operation has consumed a Stream, that same Stream object cannot be reused for another terminal operation. If you need to rerun the example with a fresh trace, call the Stream-creating method to obtain a new Stream.

## 6. Comparing the Two-Parameter and Three-Parameter Overloads

Stream has two commonly used current iterate overloads:

~~~java
Stream<Integer> unbounded =
        Stream.iterate(1, number -> number + 1);

Stream<Integer> bounded =
        Stream.iterate(1, number -> number <= 5, number -> number + 1);
~~~

- The two-parameter overload takes a seed and a next function. It creates a sequential, ordered Stream with no built-in termination condition. When finite traversal is needed, it must be bounded using an operation like limit.
- The three-parameter overload additionally takes a hasNext predicate. The predicate controls whether a candidate element is emitted; when the predicate is false, the source terminates.

Example bounding the two-parameter overload:

~~~java
Stream.iterate(1, number -> number + 1)
      .limit(5)
      .forEach(System.out::println);
~~~

Output:

~~~text
1
2
3
4
5
~~~

Both overloads remain supported in current Java. The three-parameter overload was introduced in Java 9 and is useful when the stopping condition is a natural part of the data-generation rule.

## 7. Guidelines for Writing Predicates and Next Functions

To keep Stream behavior predictable:

- **The predicate must define a termination condition:** for finite sequences, there must be a point where hasNext returns false.
- **The next function must make progress:** if the function always returns the same value and the predicate is always true, the Stream will not terminate on its own.
- **Keep functions stateless:** the predicate and next function should compute results based on the current argument, not external mutable state.
- **Avoid interfering with the data source:** do not modify data structures that the pipeline is using to generate or traverse elements.
- **Watch the cost of generating the final candidate:** when traversing to the end, the next function may run one extra time to produce a candidate that the predicate rejects. If creating a candidate is expensive or causes side effects, reconsider the data-source design.
- **Use bounding operations when needed:** for sources that might not terminate, limit or an appropriate short-circuiting terminal operation prevents infinite traversal.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking the predicate checks the current element to decide whether to call next | Misunderstanding candidate generation and checking order | next creates the next candidate first; hasNext checks that candidate before emitting |
| Thinking a rejected candidate is never created | Missing one extra call to next when exhausting a finite source | Remember that the final candidate may be generated before being rejected by the predicate |
| Expecting functions to run immediately when Stream.iterate is called | Assuming no trace means the API is not working | Streams are lazy; a terminal operation is needed to start traversal |
| Using an always-true predicate for an unbounded sequence | The source never terminates | Set a stopping condition or bound with limit |
| Reusing the same Stream after a terminal operation | Throws IllegalStateException or violates Stream lifecycle rules | Create a new Stream from the source or a factory method |
| Using side effects as core logic in next or hasNext | Results become hard to control, test, and depend on traversal order | Use stateless functions and do not interfere with source data |

## 9. Summary Notes

- Stream.iterate(seed, hasNext, next) is a Java 9 overload for creating a sequential Stream with a stopping condition.
- When the seed is needed, the Stream checks hasNext(seed) before emitting the seed.
- When the next element is needed, the Stream calls next(current) to create a candidate and then checks hasNext(candidate).
- A candidate is emitted only if the predicate returns true. If false, the Stream terminates and that candidate does not appear in the output.
- Streams are lazy: constructing the pipeline does not invoke the predicate or next; a terminal operation triggers traversal.
- Short-circuiting such as limit or findFirst can stop before generating candidates that a full traversal would require.
- When traversing a finite source to completion, one final candidate may be generated yet not emitted.
