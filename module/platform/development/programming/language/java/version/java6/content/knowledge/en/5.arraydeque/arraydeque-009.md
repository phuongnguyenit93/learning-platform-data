# Testing ArrayDeque Emptiness, Multiple Resizes, and Element Order

## 1. What should be tested when using ArrayDeque?

A deque allows adding and removing elements at both ends. When using `ArrayDeque` as a queue or stack, bugs easily show up when transitioning from empty to one element, draining all data, or mixing operations at both ends. Tests should verify **values, order, and post-operation state**, rather than merely seeing that the program throws no exception.

The three target areas of this lesson are:

- **Emptiness:** empty-reporting methods follow contract; the deque can be reused after draining or clearing.
- **Multiple growth rounds:** start small, add large amounts of data, and continue adding after partial removal; existing values remain intact.
- **Order:** queues follow FIFO, stacks follow LIFO, and two-ended operations produce the expected sequence.

`ArrayDeque` grows capacity automatically as needed and prohibits `null` elements. The number passed to `new ArrayDeque<>(1)` is an initial capacity request, not a limit allowing only one element. See [ArrayDeque in modern Java](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayDeque.html).

This lesson uses a standalone test program on Java 17+, requiring no external test library. The same principles apply when converting each test method into a JUnit test case.

## 2. Define expected outcomes before writing code

### Emptiness has multiple ways to be observed

| Operation | Result when deque is empty |
| --- | --- |
| `size()` / `isEmpty()` | `0` / `true` |
| `peekFirst()`, `peekLast()` | `null`, without removing |
| `pollFirst()`, `pollLast()` | `null` |
| `getFirst()`, `getLast()` | `NoSuchElementException` |
| `removeFirst()`, `removeLast()`, `pop()` | `NoSuchElementException` |

Do not lump all methods into one assumption that "empty returns null." The special-value family and the exception-throwing family are two different contracts. `push` adds at the head, `pop` removes at the head; a FIFO queue normally adds at the tail and removes at the head. See the [Deque contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html).

Test emptiness after multiple paths: freshly created, removing the sole element, draining a large set, and calling `clear()`. States with identical public results can be reached via very different operation histories.

### Values and count cannot replace order

Suppose we add `1, 2, 3` in order:

- With `addLast` then `removeFirst`, we must receive `1, 2, 3`.
- With `push` then `pop`, we must receive `3, 2, 1`.

Checking `size() == 3` alone does not distinguish the two sequences. Checking a sum equal to 6 does not distinguish them either. To catch reversed order, missing one element while duplicating another, or mid-sequence bugs, verify every position or the entire sequence.

## 3. Testing growth without depending on internal details

A useful scenario starts with small capacity, adds tens of thousands of increasing values, removes some from the front, and then adds many new values at the back. This puts pressure on order preservation across varying add-remove histories.

In common JDK implementations, large growth from a small deque passes through multiple storage reallocations. However, the public API provides no method returning current capacity or resize count. Therefore:

- Do not hardcode that the 17th insertion always triggers a resize.
- Do not require capacity to always double or always be a power of two.
- Do not read private fields via reflection to test code using a deque.
- Do not conclude `clear()` shrank memory solely because `size()` equals 0.

This test suite verifies **observable behavior as data grows large**, without claiming to measure exact allocation counts. If maintaining the implementation code of a deque itself, internal tests for the growth algorithm belong in a separate test class.

The same program can test multiple scales such as 1, 2, 32, 1,024, and 50,000 elements. Small scales catch boundary bugs; large scales uncover data corruption after long operation histories. Do not pick a scale so huge that results mainly depend on machine memory.

## 4. Complete, runnable test suite

Save all the code below into `ArrayDequeChecks.java`.

The `equal` helper throws `AssertionError` on mismatch. Because it does not use the `assert` statement, checks always run without needing the `-ea` flag.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.LinkedList;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Random;

public class ArrayDequeChecks {
    private static void equal(Object expected, Object actual, String where) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(where + ": expected=" + expected
                    + ", actual=" + actual);
        }
    }

    private static void empty(Deque<Integer> q) {
        equal(0, q.size(), "empty size");
        equal(true, q.isEmpty(), "empty flag");
        equal(null, q.peekFirst(), "empty peekFirst");
        equal(null, q.peekLast(), "empty peekLast");
        equal(null, q.pollFirst(), "empty pollFirst");
        equal(null, q.pollLast(), "empty pollLast");
    }

    private static void noElement(Runnable operation, String where) {
        try {
            operation.run();
        } catch (NoSuchElementException expected) {
            return;
        }
        throw new AssertionError(where + ": missing NoSuchElementException");
    }

    private static void emptyAndSingle() {
        Deque<Integer> q = new ArrayDeque<>(1);
        empty(q);
        noElement(q::getFirst, "getFirst");
        noElement(q::getLast, "getLast");
        noElement(q::removeFirst, "removeFirst");
        noElement(q::removeLast, "removeLast");
        noElement(q::pop, "pop");

        q.addLast(10);
        equal(1, q.size(), "single size");
        equal(10, q.peekFirst(), "single first");
        equal(10, q.peekLast(), "single last");
        equal(1, q.size(), "peek preserves size");
        equal(10, q.pollFirst(), "single removal");
        empty(q);

        q.addFirst(20);
        equal(20, q.pollLast(), "opposite-end removal");
        empty(q);
    }

    private static void fifoGrowth() {
        Deque<Integer> q = new ArrayDeque<>(1);
        int n = 50_000;
        for (int i = 0; i < n; i++) {
            q.addLast(i);
        }
        equal(n, q.size(), "FIFO initial size");
        for (int i = 0; i < n / 2; i++) {
            equal(i, q.removeFirst(), "FIFO first phase " + i);
        }
        for (int i = n; i < 3 * n; i++) {
            q.addLast(i);
        }
        equal(3 * n - n / 2, q.size(), "FIFO second size");
        int next = n / 2;
        for (Integer value : q) {
            equal(next++, value, "FIFO iteration");
        }
        equal(3 * n, next, "FIFO iterator length");
        for (int i = n / 2; i < 3 * n; i++) {
            equal(i, q.removeFirst(), "FIFO drain " + i);
        }
        empty(q);
    }

    private static void lifoGrowth() {
        Deque<Integer> q = new ArrayDeque<>(1);
        int n = 50_000;
        for (int i = 0; i < n; i++) {
            q.push(i);
        }
        equal(n - 1, q.peek(), "stack top");
        equal(n, q.size(), "peek does not pop");
        for (int i = n - 1; i >= 0; i--) {
            equal(i, q.pop(), "LIFO pop " + i);
        }
        empty(q);
        noElement(q::pop, "pop after drain");
    }

    private static void mixedEndsAndReuse() {
        Deque<Integer> q = new ArrayDeque<>(2);
        q.addLast(1);
        q.addFirst(0);
        q.addLast(2);
        q.addFirst(-1);
        equal(List.of(-1, 0, 1, 2), new ArrayList<>(q), "forward");

        List<Integer> reverse = new ArrayList<>();
        q.descendingIterator().forEachRemaining(reverse::add);
        equal(List.of(2, 1, 0, -1), reverse, "backward");
        equal(4, q.size(), "iteration preserves size");

        equal(-1, q.removeFirst(), "mixed first");
        equal(2, q.removeLast(), "mixed last");
        q.addFirst(0);
        q.addLast(1);
        equal(List.of(0, 0, 1, 1), new ArrayList<>(q), "duplicates");
        q.clear();
        empty(q);

        q.addLast(99);
        equal(99, q.removeFirst(), "reuse after clear");
        empty(q);
    }

    private static void modelSequence() {
        Deque<Integer> actual = new ArrayDeque<>(1);
        Deque<Integer> expected = new LinkedList<>();
        Random random = new Random(2026L);

        for (int step = 0; step < 12_000; step++) {
            int value = random.nextInt(11) - 5;
            switch (random.nextInt(6)) {
                case 0 -> {
                    actual.addFirst(value);
                    expected.addFirst(value);
                }
                case 1 -> {
                    actual.addLast(value);
                    expected.addLast(value);
                }
                case 2 -> equal(expected.pollFirst(), actual.pollFirst(),
                        "model pollFirst step " + step);
                case 3 -> equal(expected.pollLast(), actual.pollLast(),
                        "model pollLast step " + step);
                case 4 -> equal(expected.peekFirst(), actual.peekFirst(),
                        "model peekFirst step " + step);
                case 5 -> equal(expected.peekLast(), actual.peekLast(),
                        "model peekLast step " + step);
                default -> throw new AssertionError("unreachable");
            }

            equal(expected.size(), actual.size(), "model size " + step);
            equal(new ArrayList<>(expected), new ArrayList<>(actual),
                    "model order " + step);

            if (step % 997 == 996) {
                expected.clear();
                actual.clear();
                empty(actual);
            }
        }

        List<Integer> reverseExpected = new ArrayList<>(expected);
        Collections.reverse(reverseExpected);
        List<Integer> reverseActual = new ArrayList<>();
        actual.descendingIterator().forEachRemaining(reverseActual::add);
        equal(reverseExpected, reverseActual, "model final reverse");
    }

    public static void main(String[] args) {
        emptyAndSingle();
        System.out.println("PASS empty and single");
        fifoGrowth();
        System.out.println("PASS FIFO growth");
        lifoGrowth();
        System.out.println("PASS LIFO growth");
        mixedEndsAndReuse();
        System.out.println("PASS mixed ends and reuse");
        modelSequence();
        System.out.println("PASS deterministic model");
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 ArrayDequeChecks.java
java ArrayDequeChecks
```

Exact output when all test cases pass:

```text
PASS empty and single
PASS FIFO growth
PASS LIFO growth
PASS mixed ends and reuse
PASS deterministic model
```

If any check fails, the program stops with an `AssertionError` and does not print PASS lines for subsequent cases. The message includes context such as `FIFO drain 25000` or `model order 713` to help locate the failing operation.

## 5. What does each test case prove?

### emptyAndSingle: empty → single element → empty

This case tests both empty-reporting mechanisms: `null` and exceptions. After adding one element, it checks that both ends observe that element; reading with `peek` does not reduce count.

Both add-remove pairings are tested separately: add at tail then remove at head, and add at head then remove at tail. Testing only one side could miss bugs in wrapper code around the opposite end.

The `noElement` helper catches `NoSuchElementException` specifically. It does not use `catch (Exception)` and treat any error as passing: the wrong exception type must also fail the test.

### fifoGrowth: add many, remove some, continue adding

The first phase adds `0..49,999`, then removes `0..24,999`. The next phase adds `50,000..149,999`.

The remaining sequence must be `25,000..149,999`, totaling 125,000 elements. The test checks:

1. Size after each batch.
2. Each value removed in the first phase.
3. Complete order when iterating without removing.
4. Each value when draining in the final phase.
5. Final empty state.

The iteration count is also verified so an iterator ending prematurely while yielding valid prefix values cannot appear to pass. This is a correctness check, not a performance benchmark.

### lifoGrowth: maintain stack top as data grows

`push(0)` through `push(49_999)` makes 49,999 the top. Reading the top with `peek()` must keep size unchanged; successive `pop()` calls must yield a descending sequence back to 0.

Using the same input data while expecting FIFO order here would be a buggy test. Before evaluating results, determine clearly whether the program uses the deque under queue or stack conventions.

### mixedEndsAndReuse: both ends, duplicates, and reuse

The short sequence is hand-crafted so readers can trace it themselves:

```text
[] -> [1] -> [0, 1] -> [0, 1, 2] -> [-1, 0, 1, 2]
```

The test iterates forward and backward, removes at both ends, and then builds `[0, 0, 1, 1]`. Duplicate elements help catch buggy tests that accidentally treat a deque like a set.

After `clear()`, it adds and removes a new element to confirm the deque remains usable. Do not infer anything about internal array capacity from this result.

### modelSequence: many operations against a reference model

The last case generates 12,000 operations using a fixed random seed `2026L`. A `LinkedList` accessed through the `Deque` interface serves as a reference model; the program sends identical operations to both structures and compares return values, sizes, and full sequences after each step.

This expands operation-history coverage: add head, add tail, poll head, poll tail, peek head, peek tail; periodically clearing and reusing. The fixed seed makes failures reproducible. Values in the small range `-5..5` intentionally generate many duplicate elements.

A reference model does not replace hand-computed examples: if both sides are called wrongly in the same way, they could yield identical results without reflecting business goals. Thus the suite retains both short deterministic cases and long operation histories.

## 6. Comparing order properly

Do not write a test like the following expecting content comparison:

```java
// Khong dung de so sanh day phan tu cua ArrayDeque:
boolean same = new ArrayDeque<>(List.of(1, 2))
        .equals(new ArrayDeque<>(List.of(1, 2)));
```

`ArrayDeque` does not define `equals` by element sequence like `List`. Two instances containing the same sequence remain two distinct objects under identity equality. This general characteristic is also noted in the [Deque documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html).

In the program, `new ArrayList<>(q)` extracts the sequence in traversal order for comparison using list contract semantics. For reverse traversal, the program collects `descendingIterator()` output into a separate list. This directly expresses what needs to be tested.

Do not use `containsAll` to verify order or multiplicity; do not convert to a `Set` for comparison because duplicate information would be lost.

## 7. Limitations to keep in mind when reading results

- The test suite runs on a single thread. It does not prove `ArrayDeque` is safe when multiple threads modify it concurrently.
- There is no timing measurement; running fast or slow does not determine whether correctness tests pass.
- Resize counts, actual capacity, and array layout are not inferred from stdout.
- A single fixed seed creates one reproducible long history, not coverage of every possible history.
- Merely printing a deque to the screen does not constitute a test: clear expectations and failure conditions when wrong are required.

## 8. Practice

1. Change the large scale from 50,000 down to 1, then up to 100,000. Explain why the size calculation and loop bounds in `fifoGrowth` remain correct even when `n` is odd.
2. In a copy of the FIFO case, intentionally change `removeFirst()` to `removeLast()`. Identify which check catches the error first and why comparing size alone cannot catch it.
3. Add a case using only `addFirst` and `removeLast` as a queue in the reverse direction. Write the short expected sequence by hand first before scaling up the data.
4. When migrating to JUnit, keep each scenario independent with clear failure messages. Do not treat any thrown error as "pass"; expected outcomes must be defined prior to each operation.
