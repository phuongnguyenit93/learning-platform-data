# tryAdvance and forEachRemaining in Java Spliterator

## 1. Objectives and Main Idea

`Spliterator<T>` is an interface in `java.util` used to **traverse and optionally partition** elements of a data source. Introduced in Java 8, it remains a current component of the Java Collections/Stream API. The name *Spliterator* combines the ideas of **split** and **iterator**.

The two most important methods when directly traversing a Spliterator:

- **`tryAdvance(action)`**: attempts to take **at most one next element** and pass it to `action`. Returns `true` if an element was processed; returns `false` if exhausted.
- **`forEachRemaining(action)`**: processes **all remaining elements** of the spliterator, starting from the current position, and then finishes. Returns `void`, without per-step status.

For example, given the source `["An", "Binh", "Chi", "Dung"]`:

```text
Initially: An | Binh | Chi | Dung

tryAdvance(action)    -> processes "An";   returns true
tryAdvance(action)    -> processes "Binh"; returns true
forEachRemaining(...) -> processes "Chi", "Dung"; returns void

tryAdvance(action)    -> processes nothing; returns false
```

**Key takeaway:** Both methods operate on **the same traversal position** of the `Spliterator` object. Once an element has been processed, it does not reappear in subsequent calls. To traverse from the beginning again, normally obtain a new spliterator from the source (if the source is still traversable and appropriate), rather than trying to “reset” the old spliterator.

In this lesson, full Java examples are written for Java 17+, while using core APIs that still apply in modern Java. Knowledge of `tryAdvance`, `forEachRemaining`, and `Spliterator` is neither deprecated nor obsolete.

## 2. How is Spliterator different from Iterator and Stream?

All three concepts are related, though not synonymous:

| Concept | Role | Common interface |
| --- | --- | --- |
| `Iterator<T>` | Traverses elements using `hasNext()` and `next()`, primarily along a single traversal stream. | `Iterator<T>` |
| `Spliterator<T>` | Traverses via `tryAdvance`/`forEachRemaining` and **may** split the source via `trySplit` to create independent processing parts. | `Spliterator<T>` |
| `Stream<T>` | Describes a pipeline of `filter`, `map`, `collect`, `reduce`...; may use an underlying spliterator to traverse and split the source. | `Stream<T>` |

Example of obtaining a Spliterator from a `List`:

```java
// Illustrative snippet in a context with import java.util.*.
List<String> names = Arrays.asList("An", "Binh", "Chi");
Spliterator<String> cursor = names.spliterator();
```

Here `cursor` **has not traversed** all elements yet; it merely represents the traversal work that can be performed. Calling `tryAdvance` or `forEachRemaining` advances the traversal state forward.

`Spliterator` differs from `Iterator` by having `trySplit()` and characteristics describing the source such as `ORDERED`, `SIZED`, `DISTINCT`, `SORTED`. However, **not every Spliterator can split**: `trySplit()` may return `null`.

**Do not confuse with `Stream.forEach(...)`:** `spliterator.forEachRemaining(...)` is a method that traverses **the remaining elements of the spliterator itself**. `stream.forEach(...)` is a stream terminal operation with its own rules when running in parallel. They are not the same API.

## 3. Exact contract of tryAdvance

Conceptual signature:

```java
boolean tryAdvance(Consumer<? super T> action);
```

This is an **API method signature**, not a standalone Java program.

In a single call, if an element remains:

1. The Spliterator selects the next element according to its traversal order.
2. Executes `action.accept(element)` **exactly once** for that element.
3. Returns `true`.

If **no elements remain**:

1. Does not invoke `action.accept(...)`.
2. Returns `false`.

Example:

```java
// Illustrative snippet: cursor was created from List<String>.
boolean advanced = cursor.tryAdvance(
    name -> System.out.println("name=" + name)
);
```

The `advanced` value indicates **whether an element was traversed**, not the computation result inside the lambda. `action` itself has type `Consumer` and returns no value.

### 3.1. With an ordered source

If the Spliterator has the `ORDERED` characteristic, the element is passed to the action in the source's **encounter order**. For a normal `List`, that is the positional order in the list. If the source **has no guaranteed encounter order** (e.g., certain sets), do not assume traversal will always follow the same order observed when printing or running once.

### 3.2. A null value is not an end-of-stream signal

`tryAdvance` returns `true/false` to indicate whether an element existed, **not based on whether the element is null**. If the source is permitted to contain `null`, invoking the action with `null` still counts as processing **one element**, and `tryAdvance` returns `true`. Use the boolean return value, not `element == null`, as the general end-of-traversal check.

### 3.3. Exceptions and null actions

- `tryAdvance(null)` throws `NullPointerException` per the API contract.
- Any exception thrown by the action is relayed to the caller.
- If the action throws an exception, subsequent Spliterator behavior **is not guaranteed by the API**; do not treat this as a safe way to pause and resume traversal at the exact same position.

## 4. Exact contract of forEachRemaining

Conceptual signature:

```java
default void forEachRemaining(Consumer<? super T> action);
```

This method invokes the action for **each remaining element**, sequentially in the current thread, until:

- No elements remain; or
- The action throws an exception and traversal is aborted.

If the Spliterator has `ORDERED`, actions are executed in encounter order.

In particular, `forEachRemaining` **does not restart from the beginning**. If you have already called `tryAdvance` twice, it only traverses the elements **not yet consumed**.

### 4.1. What is the default implementation equivalent to?

According to the `Spliterator` contract, the default implementation is equivalent to looping `tryAdvance(action)` until it returns `false`:

```java
// Illustrative pseudocode (not a standalone Java program).
while (spliterator.tryAdvance(action)) {
    // No extra logic needed.
}
```

This explains why `forEachRemaining` can process everything left without writing a manual `while` loop. Concrete implementations **may override** `forEachRemaining` to optimize bulk traversal, while preserving the API's semantics.

### 4.2. Can it stop early?

`forEachRemaining` returns `void` and has no mechanism to return `false` to stop after a specific element. If you need to **limit the number of elements** or **check after each step**, use `tryAdvance` combined with a loop and stopping condition.

Do not use the trick of throwing an exception inside the action to simulate `break`; Spliterator behavior after an exception is unspecified. If solving a search or limit problem on a Stream pipeline, operations like `findFirst`, `limit`, or `takeWhile` (Java 9+) usually express the intent better.

### 4.3. After traversal completes

Once `forEachRemaining` completes normally:

- `tryAdvance` will return `false` on subsequent calls.
- Calling `forEachRemaining` again has no elements left to pass to the action.
- Standard Spliterators do not have `reset()` or `rewind()` to start over.

## 5. Example 1 — combining both methods on the same cursor

Create file **BasicTraversalDemo.java**:

```java
import java.util.Arrays;
import java.util.Spliterator;

public class BasicTraversalDemo {
    public static void main(String[] args) {
        Spliterator<String> cursor =
            Arrays.asList("An", "Binh", "Chi", "Dung")
                  .spliterator();

        boolean first = cursor.tryAdvance(
            name -> System.out.println("first=" + name)
        );

        boolean second = cursor.tryAdvance(
            name -> System.out.println("second=" + name)
        );

        System.out.println("advanced=" + first + "," + second);

        cursor.forEachRemaining(
            name -> System.out.println("remaining=" + name)
        );

        boolean exhausted = cursor.tryAdvance(
            name -> System.out.println("unexpected=" + name)
        );

        System.out.println("hasMore=" + exhausted);

        cursor.forEachRemaining(
            name -> System.out.println("unexpectedRest=" + name)
        );
    }
}
```

Compile and run on JDK 17+:

```bash
javac BasicTraversalDemo.java
java BasicTraversalDemo
```

Exact output:

```text
first=An
second=Binh
advanced=true,true
remaining=Chi
remaining=Dung
hasMore=false
```

Why do `unexpected=...` and `unexpectedRest=...` not appear?

1. The first `tryAdvance` processed `An` and returned `true`.
2. The second `tryAdvance` processed `Binh` and returned `true`.
3. `forEachRemaining` only had `Chi` and `Dung` left to process.
4. Once exhausted, `tryAdvance` returned `false` without running the lambda.
5. The final `forEachRemaining` also had nothing left to do, so nothing new was printed.

This example demonstrates **the same cursor being progressively consumed**. Do not treat `forEachRemaining` as “process every element of the collection” if the Spliterator has already been partially traversed; it only processes **remaining** elements.

## 6. Example 2 — using tryAdvance to actively control a loop

`tryAdvance` is especially useful when code needs to know **whether an element was just processed** and decide whether to continue.

Create file **LoopTraversalDemo.java**:

```java
import java.util.Arrays;
import java.util.Spliterator;

public class LoopTraversalDemo {
    public static void main(String[] args) {
        Spliterator<Integer> cursor =
            Arrays.asList(3, 6, 9).spliterator();

        int[] calls = {0};

        while (cursor.tryAdvance(value -> {
            System.out.println("value=" + value);
            calls[0]++;
        })) {
            // Each iteration processed exactly one element.
        }

        System.out.println("processed=" + calls[0]);

        System.out.println("end=" +
            cursor.tryAdvance(
                x -> System.out.println("never=" + x)));
    }
}
```

```bash
javac LoopTraversalDemo.java
java LoopTraversalDemo
```

Output:

```text
value=3
value=6
value=9
processed=3
end=false
```

In this small example, `int[] calls` is used as a holder because local variables captured by a lambda must be *final/effectively final*. Do not carry this shared mutable holder pattern into a `parallelStream()` task and consider it thread-safe. Here we are **directly traversing a Spliterator sequentially in a single thread**.

### 6.1. Taking at most k elements

Suppose you need to process **at most 2 elements** from an existing spliterator:

```java
// Illustrative snippet in a context with an existing Spliterator<String> cursor.
int taken = 0;
while (taken < 2 && cursor.tryAdvance(System.out::println)) {
    taken++;
}
```

The loop will not succeed with `tryAdvance` more than twice. It may finish earlier if the data runs out. Any **unconsumed** elements remain on the same cursor if subsequent code continues traversing.

Placing the condition `taken < 2` **outside** `tryAdvance` matters: if you put the check inside the lambda while continuing to call `tryAdvance`, you can silently **consume** elements even when you skip processing them.

### 6.2. For paging/chunking or backpressure?

`tryAdvance` allows consuming code to step through elements in controlled quantities. It is a lower-level mechanism than a Stream pipeline, useful for adapters, parsers, or custom data sources. However, `Spliterator` **does not provide** an asynchronous backpressure protocol like a reactive-streams library; it only offers traversal calls returning a boolean. Do not conflate the two concepts.

## 7. forEachRemaining and traversing the remainder

If you do not need to make a decision after every element, `forEachRemaining` is usually simpler than a hand-written `while(tryAdvance(...))` loop:

```java
// The following two snippets are equivalent for traversing remaining elements.
// Illustrative code: each snippet needs its own spliterator.

spliteratorA.forEachRemaining(System.out::println);

while (spliteratorB.tryAdvance(System.out::println)) {
    // Consume until exhausted.
}
```

With the same Spliterator type and side-effect-free actions, both snippets process the remaining elements in the corresponding order. Do not run both snippets **on the same cursor** expecting elements to be printed twice.

**Performance:** Some implementations override `forEachRemaining` to reduce overhead when traversing many elements. However, there is no universal guarantee that it is always faster than `while(tryAdvance(...))`: performance depends on the source, implementation, action, and JIT optimizer. Prioritize clarity and semantics first; benchmark only when optimization is needed.

**Actions with side effects:** Printing to the console or adding to a list is a side effect and can be appropriate in direct sequential traversal examples. When processing in parallel, however, writing to a shared `ArrayList` or unsynchronized counter introduces race hazards. To process data in a Stream, it is usually better to let the pipeline produce **results** using `map`/`filter`/`collect` rather than relying on `forEach` side effects.

## 8. Spliterator.trySplit and the remainder after splitting

`trySplit()` is distinct from the two primary traversal methods but closely related: it allows creating another Spliterator that manages **a portion** of the remaining work. If splitting succeeds, elements managed by the new spliterator **no longer belong** to the original spliterator's work.

For a Spliterator with the `ORDERED` characteristic, the object returned by `trySplit()` represents a **prefix** of the remaining elements; the original object then manages the corresponding **suffix**.

`trySplit()` may return `null` if the implementation does not support splitting or cannot split at that moment. The API **does not guarantee** the length of each split or the exact number of splits. Therefore, never write application logic assuming a `List` will always split evenly in half.

### Example 3 — traversing prefix and suffix properly

Create file **SplitRemainingDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Spliterator;

public class SplitRemainingDemo {
    public static void main(String[] args) {
        Spliterator<String> suffix =
            Arrays.asList("A", "B", "C", "D", "E", "F")
                  .spliterator();

        Spliterator<String> prefix = suffix.trySplit();

        List<String> reconstructed = new ArrayList<>();

        if (prefix != null) {
            prefix.forEachRemaining(reconstructed::add);
        }

        suffix.forEachRemaining(reconstructed::add);

        System.out.println("reconstructed=" + reconstructed);
        System.out.println("count=" + reconstructed.size());
    }
}
```

```bash
javac SplitRemainingDemo.java
java SplitRemainingDemo
```

Output:

```text
reconstructed=[A, B, C, D, E, F]
count=6
```

**Why is the result stable even though the prefix element count is not guaranteed?**

- The source `Arrays.asList(...)` is a list with an encounter order.
- If splitting succeeds, `prefix` is the **front** portion and `suffix` is the **back** portion of the untraversed work.
- The code traverses **the entire prefix first**, then **the entire suffix**, reconstructing all six elements in order.
- If `trySplit()` returns `null`, `suffix` still manages all elements; the result still contains all six elements.

This example processes the two spliterators **sequentially in a single thread** for deterministic stdout. When processing the two parts **in parallel**, assign each spliterator to an appropriate worker, avoid having multiple threads operate on **a single Spliterator** not designed for concurrent access, and avoid concurrent unsynchronized writes to a shared `ArrayList`.

### 8.1. Note after calling tryAdvance

If you have already processed some elements via `tryAdvance` and then call `trySplit()`, splitting applies only to **the remaining elements**. Elements already processed by the action **are not recreated** in the new prefix/suffix.

## 9. Primitive Spliterators: OfInt, OfLong, OfDouble

In addition to `Spliterator<T>` for reference types, Java provides primitive variants:

- `Spliterator.OfInt`, using `IntConsumer`.
- `Spliterator.OfLong`, using `LongConsumer`.
- `Spliterator.OfDouble`, using `DoubleConsumer`.

These variants allow direct processing of `int`, `long`, `double` without boxing each value into wrappers like `Integer`/`Long`/`Double`.

Example specialized signatures:

```java
// Illustrative signatures, not a standalone runnable program.
boolean tryAdvance(IntConsumer action);
void forEachRemaining(IntConsumer action);

boolean tryAdvance(LongConsumer action);
void forEachRemaining(LongConsumer action);

boolean tryAdvance(DoubleConsumer action);
void forEachRemaining(DoubleConsumer action);
```

A common pitfall is that the primitive specializations also inherit overloads taking `Consumer<? super Integer>` or equivalent from the superinterface; use the proper `IntConsumer`, `LongConsumer`, `DoubleConsumer` to avoid unnecessary boxing. When a lambda causes ambiguous overload readability, explicitly declare the consumer variable with the primitive type.

### Example 4 — traversing primitives without boxing

Create file **PrimitiveTraversalDemo.java**:

```java
import java.util.Spliterator;
import java.util.function.DoubleConsumer;
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveTraversalDemo {
    public static void main(String[] args) {
        Spliterator.OfInt ints =
            IntStream.rangeClosed(1, 3).spliterator();

        IntConsumer first =
            n -> System.out.println("intFirst=" + n);

        IntConsumer rest =
            n -> System.out.println("intRest=" + n);

        System.out.println("intAdvanced=" +
            ints.tryAdvance(first));

        ints.forEachRemaining(rest);

        Spliterator.OfLong longs =
            LongStream.of(10L, 20L).spliterator();

        longs.forEachRemaining((LongConsumer)
            n -> System.out.println("long=" + n));

        Spliterator.OfDouble doubles =
            DoubleStream.of(0.5, 1.5).spliterator();

        doubles.forEachRemaining((DoubleConsumer)
            n -> System.out.println("double=" + n));
    }
}
```

```bash
javac PrimitiveTraversalDemo.java
java PrimitiveTraversalDemo
```

Output:

```text
intFirst=1
intAdvanced=true
intRest=2
intRest=3
long=10
long=20
double=0.5
double=1.5
```

**Explanation:** `ints.tryAdvance(first)` processes `1`, then `ints.forEachRemaining(rest)` only has `2` and `3` left. The other two primitive spliterators process all their elements because they were unconsumed. Explicitly casting/typing `LongConsumer`/`DoubleConsumer` selects the primitive overload; in small examples the performance difference is negligible, but over large datasets reducing boxing can be worthwhile.

Note: calling `spliterator()` on a Stream is a way of extracting the traversal source for that consumption; **do not try to reuse the same Stream** for another terminal operation. If you need to process with the regular Stream API, build a new Stream pipeline from the original data.

## 10. Writing a custom Spliterator: tryAdvance is the foundation

When writing your own Spliterator, you need to understand how the methods cooperate. An implementation can define `tryAdvance` to fetch the next element. `forEachRemaining` is a **default method**, so it can be inherited if looping via `tryAdvance` suffices; override it when you have a justified optimization.

The next example builds a Spliterator that counts down from `start` to `1`, **without supporting splitting** (returning `null` in `trySplit`). Its `estimateSize` reflects the remaining element count.

### Example 5 — Countdown Spliterator

Create file **CustomTraversalDemo.java**:

```java
import java.util.Objects;
import java.util.Spliterator;
import java.util.function.Consumer;

public class CustomTraversalDemo {
    static final class Countdown implements Spliterator<Integer> {
        private int current;

        Countdown(int value) {
            current = value;
        }

        @Override
        public boolean tryAdvance(Consumer<? super Integer> action) {
            Objects.requireNonNull(action);

            if (current <= 0) {
                return false;
            }

            action.accept(current--);
            return true;
        }

        @Override
        public Spliterator<Integer> trySplit() {
            return null; // Splitting is not supported.
        }

        @Override
        public long estimateSize() {
            return Math.max(0, current);
        }

        @Override
        public int characteristics() {
            return ORDERED | SIZED | SUBSIZED | NONNULL | IMMUTABLE;
        }

        // forEachRemaining is inherited from Spliterator.
    }

    public static void main(String[] args) {
        Countdown spl = new Countdown(4);

        System.out.println("initialSize=" + spl.estimateSize());

        System.out.println("firstCall=" +
            spl.tryAdvance(x -> System.out.println("step=" + x)));

        spl.forEachRemaining(
            x -> System.out.println("rest=" + x));

        System.out.println("afterSize=" + spl.estimateSize());

        System.out.println("lastCall=" +
            spl.tryAdvance(x -> System.out.println("never=" + x)));
    }
}
```

```bash
javac CustomTraversalDemo.java
java CustomTraversalDemo
```

Output:

```text
initialSize=4
step=4
firstCall=true
rest=3
rest=2
rest=1
afterSize=0
lastCall=false
```

**Design decisions in the example:**

1. `Countdown` holds state `current`. When elements remain, `tryAdvance` passes the current value to the action and decrements `current`; when `current <= 0`, it returns `false`.
2. `forEachRemaining` does not need overriding: the default method keeps calling `tryAdvance` for `3,2,1` until it returns `false`.
3. `trySplit()` returns `null` because the example chooses sequential traversal. A valid Spliterator is **not required** to split.
4. `estimateSize()` returns the count of remaining elements. `SIZED`/`SUBSIZED` is a promise about size; reporting the decrementing `current` keeps the info accurate during traversal.
5. `ORDERED` fits because the sequence `4,3,2,1` is fixed. `NONNULL` fits because every element is a non-null integer. `IMMUTABLE` describes the number-generating source as not being externally structurally modified.
6. `action` is checked with `Objects.requireNonNull` to honor the contract. If the action throws an exception, do not rely on subsequent state to resume traversal because the API does not guarantee behavior in that case.

The example creates a source in a small `int` range; if business logic requires very large numbers, boundary conditions, parallel splitting, or `long` support, design and test it thoroughly.

**Do not add `CONCURRENT` arbitrarily:** Even if a Spliterator supports `trySplit`, that does not mean multiple threads may concurrently invoke `tryAdvance` on **the same object**. Parallel stream mechanisms typically split the source into separate spliterators and assign them to distinct tasks, rather than sharing one cursor across threads by default.

## 11. Encounter order, characteristics, and size estimation

### 11.1. ORDERED

When the `Spliterator.ORDERED` characteristic is present, actions invoked by `tryAdvance` or `forEachRemaining` follow the encounter order of that spliterator's elements. For a normal `List`, the order is the list order.

For an unordered source, **no encounter order is promised**. A single run might happen to look stable, but you must not turn that observation into a business assumption.

### 11.2. SIZED and estimateSize

`estimateSize()` gives an estimate of the **remaining** element count. When a Spliterator has `SIZED` and the source has not been modified in a way that alters the contract, the size is exact per the characteristic's rules. Without `SIZED`, it may only be an estimate.

- `getExactSizeIfKnown()` returns the exact size when `SIZED` applies; if unknown, it typically returns `-1`.
- Do not rely on `estimateSize()` as a substitute for `tryAdvance` on arbitrary Spliterators: the estimate may be inaccurate or `Long.MAX_VALUE` when unknown.
- Once some elements are traversed, the estimated/exact size may change.

To answer “are there actually elements remaining?”, the directly reliable answer is the **boolean returned by `tryAdvance`**, not guessing from the estimate.

### 11.3. Do not confuse trySplit with tryAdvance

| API | Effect | Return value |
| --- | --- | --- |
| `tryAdvance(action)` | Consumes at most **one element** and runs action | `boolean` |
| `forEachRemaining(action)` | Consumes **all remaining elements** | `void` |
| `trySplit()` | Attempts to split **part of the remaining work** into another spliterator | `Spliterator<T>` or `null` |
| `estimateSize()` | Provides an estimate of remaining elements | `long` |

**Never call `trySplit` to “advance to the next element”**. It is not a traversal step replacing `tryAdvance`, but a source-splitting operation.

## 12. Safety during traversal and source modification

Spliterators have source-dependent policies: some are **late-binding**, some **early-binding**, some **fail-fast**, and some designed as **concurrent**. There is no single rule that applies to every collection.

A safe practical rule:

> While traversing a source that does not support concurrent modification, **do not add or remove elements from the source structure inside the action** of `tryAdvance` or `forEachRemaining`.

The snippet below **intentionally illustrates bad design**:

```java
// DO NOT RUN: dangerous pattern modifying a List while it is being traversed.
List<String> names = new ArrayList<>(List.of("A", "B", "C"));
Spliterator<String> spl = names.spliterator();
spl.forEachRemaining(name -> names.add(name + "!"));
```

With an `ArrayList` spliterator, structural modification during traversal can trigger `ConcurrentModificationException`. However, fail-fast is only a best-effort detection mechanism, **not a guarantee** that an application will reliably receive an exception whenever an invalid modification occurs. Exact behavior depends on implementation and timing.

Instead, collect results **separately**, and only then decide whether to update the source:

```java
// Complete illustrative snippet in a context with import java.util.*.
List<String> names = new ArrayList<>(List.of("A", "B", "C"));
List<String> transformed = new ArrayList<>();

names.spliterator().forEachRemaining(
    name -> transformed.add(name + "!")
);
// names stays unchanged; transformed contains [A!, B!, C!].
```

In this example, the action appends to **a different list** within the same thread. If processing via a parallel stream, prefer a `map` and `toList`/`collect` pipeline rather than having multiple threads mutate `transformed`.

### 12.1. Thread safety is not automatic

Do not pass **the same Spliterator** to two threads and call `tryAdvance` concurrently without explicit guarantees from the implementation. Most spliterators are not designed for multiple threads to operate on one cursor simultaneously.

If concurrent processing is needed, `trySplit` allows creating separate work partitions (when supported), though you must still manage merging results and avoid races in the action. In most regular applications, `parallelStream()` or `StreamSupport.stream(...)` managing task splitting is less error-prone than coordinating threads manually.

### 12.2. Action throws an exception

Both `tryAdvance` and `forEachRemaining` propagate exceptions thrown by the action to the caller. Afterward, traversal state **has no guarantee of continuing accurately** per the API contract. If recovery or re-reading is needed, build checkpointing on the **data source** or start a new traversal pass rather than relying on the position of a faulted spliterator.

## 13. When to use these two methods instead of Stream?

`Spliterator` is a lower-level API than a `Stream` pipeline. It is very useful when:

- You are building a **custom Stream source** and need to implement “next element” logic.
- You need to manually read **a controlled number of elements** and keep the cursor for later use.
- You are building an adapter for an API with its own callback/consumption model.
- You want to understand or inspect how a source supports traversal and splitting for parallel processing.

For straightforward tasks such as “filter a list”, “map then collect”, “find the first matching element”, or “count/sum”, the Stream API is usually clearer and less error-prone:

```java
// Illustrative snippet: no need to manage the spliterator directly.
List<String> result = names.stream()
    .filter(name -> name.length() >= 2)
    .map(String::toUpperCase)
    .toList();  // Java 16+
```

Here `names` is an already-declared `List<String>`. `Stream.toList()` returns an unmodifiable list per the current contract.

If you need to create a Stream from a custom Spliterator:

```java
// Illustrative snippet; spliterator was created from an appropriate source.
Stream<T> stream = StreamSupport.stream(spliterator, false);
```

`false` specifies a sequential pipeline; `true` requests a parallel pipeline. **Choosing parallel does not guarantee better speed** and does not make a `trySplit` that always returns `null` suddenly splittable. Consider `SIZED`, `ORDERED`, processing cost, and the source's actual splitting capability.

## 14. Common mistakes

### Mistake 1. Thinking tryAdvance returns the element instead of a boolean

`tryAdvance` **does not return the element**; it passes the element to a `Consumer` and returns a `boolean`. If you need to store the value, use a holder in sequential traversal or consider `Iterator`/`Stream.findFirst`.

### Mistake 2. Thinking each tryAdvance consumes the entire remainder

Each successful call processes **one** element. To traverse everything, use a `while(tryAdvance(...))` loop or `forEachRemaining`.

### Mistake 3. Calling forEachRemaining after two tryAdvance calls expecting it to start from the beginning

It starts from the **current position**, without resetting. The result depends on elements already traversed earlier.

### Mistake 4. Calling forEachRemaining and trying to `break` via `return` inside the lambda

A `return` inside a `Consumer` lambda only finishes processing the **current element**; it does not stop the traversal loop driven by `forEachRemaining`. If early termination is needed, switch to `tryAdvance` with a loop condition, or use a Stream operation supporting limits/searching.

### Mistake 5. Throwing an exception to simulate break

After an action throws an exception, subsequent spliterator behavior is unspecified. Do not use this mechanism to paginate and resume.

### Mistake 6. Forgetting to handle `trySplit() == null`

Splitting may validly fail; never call `prefix.forEachRemaining` when `prefix` is `null`. Check before using.

### Mistake 7. Traversing prefix/suffix in a way that loses source order

For an `ORDERED` source, the prefix precedes the suffix. If business logic requires ordered results, design result merging properly; do not arbitrarily append the suffix before the prefix.

### Mistake 8. Assuming forEachRemaining runs in parallel automatically

This method traverses the remaining elements of **one spliterator** per contract, without spawning tasks on its own. To process splits in parallel, `trySplit` and a suitable execution mechanism—or a parallel Stream—are needed.

### Mistake 9. Using a boxed Consumer on a primitive spliterator unnecessarily

`OfInt`, `OfLong`, and `OfDouble` have methods accepting primitive consumers, avoiding unnecessary boxing. Prefer `IntConsumer`, `LongConsumer`, `DoubleConsumer` when working with large primitive sources.

### Mistake 10. Mutating the source collection inside the action

This can cause `ConcurrentModificationException` or unpredictable behavior. Separate source and output; do not rely on fail-fast as a synchronization mechanism.

### Mistake 11. Sharing the same cursor across multiple threads

Standard spliterators make no guarantee for concurrent access on a single object. Partition work properly or let the Stream API manage parallelism.

### Mistake 12. Implementing a custom tryAdvance without advancing the cursor

If `tryAdvance` returns `true` without advancing state, the default `forEachRemaining` can loop infinitely on the same element. Every successful step must advance the spliterator to the next position or maintain a proper termination rule.

### Mistake 13. Reporting SIZED or estimateSize inaccurately

If `SIZED` is declared while the estimate does not reflect the true remaining element count, algorithms consuming the Spliterator may rely on false assumptions. When implementing your own, declare only characteristics you genuinely guarantee.

## 15. Review checklist and practice

### Code review checklist

1. Does `tryAdvance` actually process **at most one element** and return the right `true/false`?
2. On success, does the cursor advance to the next element?
3. Does `forEachRemaining` traverse only **unconsumed** elements without duplicates?
4. For an `ORDERED` source, are actions executed in encounter order?
5. If `trySplit()` works, do prefix/suffix cover all remaining elements without loss or duplication?
6. If using a primitive Spliterator, are `IntConsumer/LongConsumer/DoubleConsumer` properly chosen?
7. Does the code avoid mutating the source, avoid shared mutable state, and avoid concurrent calls on the same cursor?
8. If the action throws an exception, does the code avoid continuing on unguaranteed state?
9. Do `SIZED`/`ORDERED`/`IMMUTABLE` characteristics accurately reflect the real source?
10. For high-level business needs, is using a Stream pipeline simpler than using Spliterator directly?

### Self-check questions

**Question 1.** Given `["A", "B", "C"]`, call `tryAdvance(print)` once and then `forEachRemaining(print)`. Which elements are printed?

**Answer:** `"A"` is printed on the first call, followed by `"B"` and `"C"`. Each element is processed exactly once if there is no interference.

**Question 2.** If `tryAdvance` returns `false`, is the action called?

**Answer:** No, because no elements remain to process on that call.

**Question 3.** What type does `forEachRemaining` return? Does it allow `break` via a boolean?

**Answer:** Returns `void`; does not provide a boolean to stop. Use `tryAdvance` if step-by-step control is needed.

**Question 4.** If `trySplit()` returns `null`, is the spliterator considered buggy?

**Answer:** No. It may not support splitting or may be unable to split at the current moment.

**Question 5.** When traversing `Spliterator.OfInt`, which consumer should be preferred?

**Answer:** `IntConsumer`, because it is the primitive-specialized API and avoids unnecessary boxing.

**Question 6.** When executing a `Consumer` that throws an exception, can you reliably continue from the next element using the same Spliterator?

**Answer:** No. The Javadoc does not guarantee subsequent spliterator behavior after an exception thrown by an action.

**Question 7.** Does `forEachRemaining` automatically split work across multiple threads?

**Answer:** No. It traverses all remaining elements of the spliterator per contract, and is not a tool for launching parallel tasks.

**Question 8.** Why can `while (spliterator.tryAdvance(action)) {}` never terminate when a custom Spliterator is implemented incorrectly?

**Answer:** If `tryAdvance` fails to advance state yet keeps returning `true`, the loop will process the same data indefinitely.

**Question 9.** Take one element first, then call `trySplit`: will the element just taken be included in the new prefix?

**Answer:** No. Splitting applies only to the **unconsumed** elements of the spliterator at the time of the call.

## 16. Current API references

- [Oracle Java SE 26 — Spliterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html): describes `tryAdvance`, `forEachRemaining`, `trySplit`, `ORDERED`, `SIZED`, and source access contracts.
- [Oracle Java SE 26 — Spliterator.OfPrimitive](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.OfPrimitive.html): primitive methods and default `forEachRemaining`.
- [Oracle Java SE 26 — Spliterator.OfInt](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.OfInt.html): overloads accepting `IntConsumer`, `Consumer`, and notes on avoiding boxing.
- [Oracle Java SE 26 — Spliterators](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterators.html): utilities and helper classes for Spliterator implementations.
- [Oracle Java SE 26 — StreamSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/StreamSupport.html): how to create a Stream from a Spliterator when needed.

**Conclusion:** `tryAdvance` is a tool to advance **one step** and report a `boolean`; `forEachRemaining` traverses **all remaining steps** without returning a status. Both share the same cursor and must respect encounter order if `ORDERED`. When source splitting is needed, `trySplit` separates remaining work; when traversing primitives, choose the specialized `OfInt/OfLong/OfDouble` methods. Understanding step-by-step consumption helps prevent duplicate processing, dropped elements, and bugs when writing custom Spliterators.