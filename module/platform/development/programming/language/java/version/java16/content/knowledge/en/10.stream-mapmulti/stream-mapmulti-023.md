# Testing Emission Cardinality, Ordering, and Pipeline Equivalence

When using Stream.mapMulti to turn one input element into zero, one, or many output elements, three distinct aspects must be verified: **the number of emitted elements**, **emission order**, and **whether the results match a reference implementation**. A pipeline might return the right set of values yet drop duplicates, reverse order, or mishandle the zero-emission case.

mapMulti was introduced in Java 16 and remains current Stream API. This lesson focuses on writing deterministic tests on modern JDKs, comparing against flatMap, testing sequential/parallel streams, and recognizing cases where two pipelines cannot be considered equivalent merely by comparing result lists.

## 1. Define the Output Contract Before Writing Tests

For each input element, the mapMulti mapper can call the Consumer:

- Zero times: the input element produces 0 output elements.
- Once: the input element produces exactly 1 element.
- Multiple times: the input element produces multiple elements in the order accept is called.

For example, the rule expanding an integer n into numbers from 0 to n - 1:

~~~java
List<Integer> result = List.of(0, 1, 3, 2).stream()
        .<Integer>mapMulti((number, emit) -> {
            for (int i = 0; i < number; i++) {
                emit.accept(i);
            }
        })
        .toList();
~~~

The expected result is:

~~~text
[0, 0, 1, 2, 0, 1]
~~~

Input 0 emits nothing, 1 emits one value, 3 emits three values, and 2 emits two values. Total output count equals the total number of times the mapper calls the Consumer, not necessarily the number of input elements.

Before writing tests, explicitly note:

1. For each kind of input, how many elements must the mapper emit?
2. When emitting multiple elements, what is the order within a single mapper invocation?
3. Must order across input elements be preserved?
4. Should duplicate elements be kept or removed?
5. Is the pipeline allowed to run in parallel or drop encounter order?
6. Are there downstream filter, distinct, sort, or short-circuit rules?

## 2. Testing Cardinality: 0, 1, and Many Elements

Cardinality tests must cover all three cases. Testing only the case where every input emits one value misses common bugs like over-emitting, under-emitting, or mishandling the empty branch.

Example using JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class MapMultiCardinalityTest {
    @Test
    void emitsZeroOneOrManyValues() {
        List<Integer> input = List.of(0, 1, 3, 2);

        List<Integer> actual = input.stream()
                .<Integer>mapMulti((number, emit) -> {
                    for (int i = 0; i < number; i++) {
                        emit.accept(i);
                    }
                })
                .toList();

        assertEquals(6, actual.size());
        assertEquals(List.of(0, 0, 1, 2, 0, 1), actual);
    }
}
~~~

This test checks total element count as well as values and order. Checking only size would allow the pipeline to emit six wrong elements and still pass.

### Separating Cases for Clearer Failure Messages

~~~java
@Test
void handlesEmptyExpansion() {
    List<Integer> actual = List.of(0, 0).stream()
            .<Integer>mapMulti((number, emit) -> {
                for (int i = 0; i < number; i++) {
                    emit.accept(i);
                }
            })
            .toList();

    assertEquals(List.of(), actual);
}

@Test
void handlesSingleExpansion() {
    List<Integer> actual = List.of(1).stream()
            .<Integer>mapMulti((number, emit) -> emit.accept(number * 10))
            .toList();

    assertEquals(List.of(10), actual);
}

@Test
void handlesMultipleExpansion() {
    List<Integer> actual = List.of(3).stream()
            .<Integer>mapMulti((number, emit) -> {
                for (int i = 1; i <= number; i++) {
                    emit.accept(i);
                }
            })
            .toList();

    assertEquals(List.of(1, 2, 3), actual);
}
~~~

In real projects, you can combine cases into a parameterized test. Whichever style you choose, test names and input data should make clear whether the 0, 1, or multiple-emission branch is under test.

## 3. Verifying the Element-Count Formula

When a mapper determines emission count per input, you can compute the expected count independently of the mapMulti pipeline.

For example, each positive integer n emits n elements:

~~~java
List<Integer> input = List.of(0, 1, 4, 2, 3);

long expectedCount = input.stream()
        .mapToLong(number -> Math.max(0, number))
        .sum();

long actualCount = input.stream()
        .<Integer>mapMulti((number, emit) -> {
            for (int i = 0; i < number; i++) {
                emit.accept(i);
            }
        })
        .count();

assertEquals(expectedCount, actualCount);
~~~

The expected formula must be derived from business rules or test data, not by copying the exact mapMulti loop into the expected calculation. If both sides share the same buggy loop, the test may validate the implementation's own mistake.

For mappers emitting conditionally, express the count per branch explicitly. For example, each even number emits two values, while odd numbers emit one value:

~~~java
long expectedCount = input.stream()
        .mapToLong(number -> number % 2 == 0 ? 2 : 1)
        .sum();
~~~

Do not use distinct or a Set when the goal is verifying cardinality, because duplicate elements will be removed and skew the count under verification.

## 4. Testing Order Within a Single Mapper Invocation

The Consumer is called multiple times in imperative order inside the mapper body. If the mapper emits values in a loop, that order is part of the expected result.

~~~java
@Test
void preservesEmissionOrderWithinEachInput() {
    List<String> actual = List.of("A", "B").stream()
            .<String>mapMulti((value, emit) -> {
                emit.accept(value + "1");
                emit.accept(value + "2");
                emit.accept(value + "3");
            })
            .toList();

    assertEquals(
            List.of("A1", "A2", "A3", "B1", "B2", "B3"),
            actual);
}
~~~

This test catches bugs such as reversing element order in a loop, calling the Consumer in an unintended branch, emitting an element before checking a condition, or using an unordered data structure when preparing values to emit.

If order has business significance, compare complete Lists rather than only comparing Sets.

## 5. Testing Encounter Order Across Input Elements

With an ordered stream, intermediate operations like mapMulti maintain encounter order. When using an order-preserving terminal operation such as toList, results must reflect both source order and per-mapper emission order.

~~~java
@Test
void preservesEncounterOrderForOrderedSource() {
    List<Integer> input = List.of(3, 1, 2);

    List<String> actual = input.stream()
            .<String>mapMulti((number, emit) -> {
                emit.accept(number + "-first");
                emit.accept(number + "-second");
            })
            .toList();

    assertEquals(
            List.of(
                    "3-first", "3-second",
                    "1-first", "1-second",
                    "2-first", "2-second"),
            actual);
}
~~~

Do not test only a List source. If the application uses other sources such as LinkedHashSet, a sorted stream, file lines, or a custom Spliterator, check whether that source has an encounter order and test against the source's exact contract.

### Ordered Streams vs. Unordered Streams

unordered() allows the pipeline to drop encounter-order requirements so the implementation has more freedom to optimize. After calling unordered, do not write tests expecting a specific order.

If order is not part of the contract, compare normalized results or compare frequencies:

~~~java
List<Integer> actual = input.parallelStream()
        .unordered()
        .<Integer>mapMulti((number, emit) -> {
            emit.accept(number);
            emit.accept(number);
        })
        .sorted()
        .toList();

List<Integer> expected = input.stream()
        .flatMap(number -> java.util.stream.Stream.of(number, number))
        .sorted()
        .toList();

assertEquals(expected, actual);
~~~

Sorting works only if elements have natural order or a suitable Comparator. If sorting is not possible, use a frequency-counting Map to verify the multiset; this preserves duplicate occurrence counts.

## 6. Distinguishing forEach and forEachOrdered in Parallel Tests

An ordered parallel stream still has an encounter order, yet the forEach terminal operation does not promise to run its action in that order. If a test needs to observe order, use toList or forEachOrdered.

~~~java
@Test
void preservesEncounterOrderWhenCollectedFromParallelStream() {
    List<Integer> input = List.of(1, 2, 3, 4);

    List<Integer> actual = input.parallelStream()
            .<Integer>mapMulti((number, emit) -> {
                emit.accept(number);
                emit.accept(number * 10);
            })
            .toList();

    assertEquals(
            List.of(1, 10, 2, 20, 3, 30, 4, 40),
            actual);
}
~~~

If recording via side effects in the terminal stage is needed:

~~~java
List<Integer> observed = new java.util.ArrayList<>();

input.parallelStream()
        .<Integer>mapMulti((number, emit) -> {
            emit.accept(number);
            emit.accept(number * 10);
        })
        .forEachOrdered(observed::add);
~~~

forEachOrdered executes the action in encounter order on ordered streams. Conversely, do not use a plain ArrayList to collect side effects from forEach on a parallel stream; multiple threads can invoke the action concurrently.

A test should not rely on forEach happening to preserve order on a developer machine. If the contract requires order, use a terminal operation with that guarantee.

## 7. Checking Duplicate Elements and Frequencies

mapMulti emits exactly what the mapper requests. It does not automatically remove duplicates. Example:

~~~java
@Test
void preservesDuplicateEmissions() {
    List<Integer> actual = List.of(2, 2).stream()
            .<Integer>mapMulti((number, emit) -> {
                emit.accept(number);
                emit.accept(number);
            })
            .toList();

    assertEquals(List.of(2, 2, 2, 2), actual);
}
~~~

If results are unordered yet duplicates still matter, you can compare frequencies:

~~~java
Map<Integer, Long> frequencies = actual.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                java.util.function.Function.identity(),
                java.util.stream.Collectors.counting()));
~~~

Frequency tests catch cases where a mapper emits one too few or one too many of a value even when the set of unique values is unchanged. For instance, [A, A, B] and [A, B, B] share the same Set {A, B} but differ in occurrence counts.

## 8. Using flatMap as a Reference Implementation

Because both mapMulti and flatMap allow one input to produce zero or many outputs, you can write a reference implementation using flatMap and compare results. This is useful when replacing an older pipeline or verifying complex expansion logic.

For example, each number n produces numbers from 0 to n - 1:

~~~java
import java.util.List;
import java.util.stream.IntStream;

class ExpansionFunctions {
    static List<Integer> expandWithMapMulti(List<Integer> input) {
        return input.stream()
                .<Integer>mapMulti((number, emit) -> {
                    for (int i = 0; i < number; i++) {
                        emit.accept(i);
                    }
                })
                .toList();
    }

    static List<Integer> expandWithFlatMap(List<Integer> input) {
        return input.stream()
                .flatMap(number ->
                        IntStream.range(0, number).boxed())
                .toList();
    }
}
~~~

Equivalence test:

~~~java
@Test
void mapMultiMatchesFlatMapReference() {
    List<Integer> input = List.of(0, 1, 4, 2, 3);

    assertEquals(
            expandWithFlatMap(input),
            expandWithMapMulti(input));
}
~~~

The reference implementation should be independent in how it is expressed. If both pipelines call the same buggy helper, comparing them will not catch that bug. In the example above, flatMap uses IntStream.range, while mapMulti uses a loop calling the Consumer.

## 9. Testing Equivalence Across Multiple Deterministic Datasets

A single test can miss edge cases. You can build small input sets covering 0, 1, many elements, negative numbers if part of the domain, and boundary values.

~~~java
@Test
void mapMultiMatchesFlatMapForManyInputRanges() {
    for (int upperBound = 0; upperBound <= 50; upperBound++) {
        List<Integer> input = IntStream.rangeClosed(0, upperBound)
                .boxed()
                .toList();

        assertEquals(
                expandWithFlatMap(input),
                expandWithMapMulti(input),
                "upperBound=" + upperBound);
    }
}
~~~

This is a repeatable multi-case testing style that requires no extra property-based library. If the project already uses jqwik or QuickTheories, you can generate random data with a fixed seed and shrink failing cases; however, there is no need to add a dependency just to test a simple mapper.

With data that can contain negative numbers, define the contract first. IntStream.range(0, number) emits empty when number is less than or equal to 0; the loop i < number also emits empty. If the domain requires throwing an exception for negative numbers, both implementation and expected reference must enforce that same rule.

## 10. Comparing the Whole Pipeline, Not Just the Mapper

Two mappers may emit the same sequence of elements while the overall pipelines still differ if subsequent operations have different order or state.

For example, filter before mapMulti differs from filter after mapMulti:

~~~java
List<Integer> filterBefore = input.stream()
        .filter(number -> number > 0)
        .<Integer>mapMulti((number, emit) -> {
            emit.accept(number);
            emit.accept(number * number);
        })
        .toList();

List<Integer> filterAfter = input.stream()
        .<Integer>mapMulti((number, emit) -> {
            emit.accept(number);
            emit.accept(number * number);
        })
        .filter(number -> number > 0)
        .toList();
~~~

If the input has negative numbers, the two pipelines above do not produce the same result: filterBefore drops negative inputs completely; filterAfter still keeps the positive squares emitted by the mapper. Write tests matching the exact placement of each operation.

When comparing pipelines, keep identical:

- Filter order and conditions.
- distinct, sorted, limit, and skip.
- Comparator and element equality semantics.
- Ordered vs. unordered Stream.
- Sequential vs. parallel.
- Terminal operation and how results are collected.

Do not just swap mapMulti for flatMap and assume two pipelines are equivalent if other operations were refactored as well.

## 11. Equivalence Limits When Side Effects Exist

Stream pipelines should use stateless and non-interfering mappers. Do not rely on mapper invocation count, thread order, or side effects inside the mapper to determine business results.

The following test easily misleads:

~~~java
AtomicInteger calls = new AtomicInteger();

List<Integer> result = input.stream()
        .<Integer>mapMulti((number, emit) -> {
            calls.incrementAndGet();
            emit.accept(number);
        })
        .toList();
~~~

Counting how many times a mapper runs can help when investigating a specific implementation, but do not turn it into an application contract unless the API actually specifies evaluation counts. Intermediate operations with side effects are not a safe place for logic that must run exactly once.

Similarly, do not modify the source collection or state used by predicates/mappers while the pipeline is running. Interfering with the source can produce undefined results or concurrent modification errors.

When comparing mapMulti with flatMap, prefer pure mappers: the same input always yields the same output sequence, with no external state writes, no thread dependency, and no source mutation.

## 12. Short-Circuiting: Identical Results Do Not Guarantee Identical Execution Cost

mapMulti receives a Consumer for the mapper to emit elements. The Consumer has no API for the mapper to ask whether downstream has stopped. If the mapper runs a loop and emits very many elements, a downstream limit(1) is not a signal for that imperative loop to break mid-way.

~~~java
List<Integer> actual = Stream.of(100_000)
        .<Integer>mapMulti((number, emit) -> {
            for (int i = 0; i < number; i++) {
                emit.accept(i);
            }
        })
        .limit(1)
        .toList();
~~~

The result has only one element, yet the mapper may have called the Consumer very many times before the pipeline finished processing the current input. Thus, a test checking only the result of limit does not prove the mapper stopped early.

With flatMap, the mapper returns a nested Stream. The Stream pipeline can propagate short-circuit requests into nested Stream traversal, so traversal can stop early more naturally. Actual behavior and savings still need to be measured on the specific implementation and pipeline.

If the number of emitted elements can be very large, consider:

- Placing a limit right inside the mapper before calling the Consumer.
- Using flatMap when data is already a nested Stream and short-circuiting must propagate to the source.
- Using specialized APIs supporting cancellation/backpressure if the problem requires flow control.
- Avoiding generating a huge sequence inside the mapper only for downstream to discard almost all of it.

## 13. Testing Exceptions and Edge Inputs

Tests should verify behavior when the mapper cannot emit results:

- Empty input.
- Null input, whether explicitly allowed or rejected by the contract.
- Boundary values such as 0, negative numbers, very large numbers.
- Mapper emits a few values and then throws an exception.
- Downstream operation throws an exception.

For example, if domain rules require rejecting negative numbers:

~~~java
@Test
void rejectsNegativeInput() {
    assertThrows(IllegalArgumentException.class, () ->
            Stream.of(-1)
                    .<Integer>mapMulti((number, emit) -> {
                        if (number < 0) {
                            throw new IllegalArgumentException(
                                    "number must not be negative");
                        }
                        emit.accept(number);
                    })
                    .toList());
}
~~~

If the mapper emitted one element and then threw an exception, the terminal operation does not return a partial List. The pipeline fails and the exception propagates. Do not inspect an external collection mutated inside the mapper as a way to collect partial results; that is a side effect that makes tests unpredictable.

## 14. Sample Test Suite: Cardinality, Order, and flatMap Equivalence

The complete example below groups the main checks into one test class:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class MapMultiPipelineTest {
    private static List<Integer> mapMulti(List<Integer> input) {
        return input.stream()
                .<Integer>mapMulti((number, emit) -> {
                    for (int i = 0; i < number; i++) {
                        emit.accept(i);
                    }
                })
                .toList();
    }

    private static List<Integer> flatMap(List<Integer> input) {
        return input.stream()
                .flatMap(number ->
                        IntStream.range(0, number).boxed())
                .toList();
    }

    @Test
    void checksCardinalityAndEmissionOrder() {
        List<Integer> input = List.of(0, 1, 3, 2);

        List<Integer> actual = mapMulti(input);

        assertEquals(6, actual.size());
        assertEquals(List.of(0, 0, 1, 2, 0, 1), actual);
    }

    @Test
    void matchesFlatMapReference() {
        List<Integer> input = List.of(0, 1, 4, 2, 3);

        assertEquals(flatMap(input), mapMulti(input));
    }

    @Test
    void preservesOrderForParallelOrderedStream() {
        List<Integer> input = List.of(3, 1, 2);

        List<Integer> actual = input.parallelStream()
                .<Integer>mapMulti((number, emit) -> {
                    for (int i = 0; i < number; i++) {
                        emit.accept(number * 10 + i);
                    }
                })
                .toList();

        assertEquals(
                List.of(30, 31, 32, 10, 20, 21),
                actual);
    }

    @Test
    void matchesReferenceAcrossInputRanges() {
        for (int upperBound = 0; upperBound <= 50; upperBound++) {
            List<Integer> input = IntStream.rangeClosed(0, upperBound)
                    .boxed()
                    .toList();

            assertEquals(flatMap(input), mapMulti(input));
        }
    }
}
~~~

These tests run on Java 16 and later because they use mapMulti and Stream.toList. If a project needs to support a JDK older than Java 16, tests calling mapMulti cannot compile directly on that JDK; run tests using a JDK toolchain that provides the corresponding API.

## 15. Test Review Checklist for mapMulti

- [ ] Is there a test where the mapper emits 0 elements?
- [ ] Is there a test where the mapper emits exactly 1 element?
- [ ] Is there a test where the mapper emits multiple elements?
- [ ] Is cardinality verified by exact count?
- [ ] Are emitted content and order within each mapper verified?
- [ ] Is encounter order across inputs verified when the source is ordered?
- [ ] Are duplicates preserved or removed according to contract?
- [ ] Do parallel ordered streams use an order-preserving terminal operation when needed?
- [ ] Are unordered streams compared by set/frequency rather than arbitrary order?
- [ ] Is there an independent reference implementation with flatMap where appropriate?
- [ ] Are multiple boundary datasets and empty cases tested?
- [ ] Are pipelines compared with the same filter/sort/distinct/limit and terminal operation?
- [ ] Does the mapper avoid side effects, shared mutable state, or thread-order dependencies?
- [ ] If short-circuiting is used, has the actual amount of work performed by the mapper been checked?
- [ ] Do exceptions and invalid-input cases have dedicated tests?

## 16. Key Takeaways

- mapMulti can emit 0, 1, or many elements per input.
- Cardinality is the total number of times the Consumer is called; not necessarily the input count.
- For ordered streams, verify both order across inputs and emission order inside the mapper.
- Parallel streams still have encounter order if the source is ordered and the pipeline does not drop order; use toList or forEachOrdered to observe order.
- forEach does not promise to run actions in encounter order on parallel streams.
- Do not use a Set or distinct when checking occurrence counts of duplicates.
- flatMap is a useful reference implementation if the mapper is pure and both pipelines share the same emission rules.
- Compare the whole pipeline, not just the mapper; placement of filter, sort, distinct, and limit can change results.
- mapMulti and flatMap do not necessarily have the same cost under downstream short-circuiting.
- Avoid side effects inside the mapper; test output behavior rather than assuming internal evaluation counts.

Good mapMulti testing verifies output count, order, and content. Using flatMap as a reference implementation for pure mappers, testing ordered/parallel contracts properly, and keeping separate tests for short-circuiting makes refactoring Stream pipelines safer on modern JDKs.

## References

- [Java 25 Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html) — contracts for mapMulti, flatMap, encounter order, and terminal operations.
- [Java 25 Stream package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html) — stateless/non-interfering behavioral parameters, ordering, and parallel execution.
