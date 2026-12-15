# Creating Gatherers with `of`, `ofSequential`, and `Integrator`

> **Status updated 2026-11-29:** Stream Gatherers became an **official API in Java 24** via [JEP 485](https://openjdk.org/jeps/485). `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream`, and the factory methods in this lesson remain supported in **JDK 25 LTS** and **JDK 27**. Examples use JDK 25 or later and **do not require `--enable-preview`**. Java 24 is a non-LTS release; for real deployments, select a JDK still receiving vendor patches and compatible with your systems.

## 1. Why Build Custom Gatherers?

`map`, `filter`, `flatMap`, `reduce`, and `collect` solve most common Stream tasks. `Stream.gather(...)` adds the ability to **build a custom intermediate transformation** that can retain state across elements, emit zero or many results per input, stop early, or emit trailing data when the source ends.

Examples:

- Running totals `[2, 3, 4]` → `[2, 5, 9]`.
- Grouping `[A, B, C, D, E]` into `[[A, B], [C, D], [E]]`.
- Stopping reads **before** the first element meeting a threshold.
- Merging independent partition states during parallel processing.

`gather` still returns a `Stream` and can sit anywhere mid-pipeline:

```java
List<List<Integer>> groups = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(2))
        .toList(); // [[1, 2], [3, 4], [5]]
```

The snippet above uses a built-in gatherer. This lesson focuses on **how to build custom gatherers** with `Gatherer.of(...)`, `Gatherer.ofSequential(...)`, `Gatherer.Integrator.of(...)`, and `Gatherer.Integrator.ofGreedy(...)`. Whenever `Gatherers.scan`, `windowFixed`, `windowSliding`, `fold`, or `mapConcurrent` fits, prefer the standard implementation over reimplementing it.

## 2. Type Parameters and Four Components

The core interface is `Gatherer<T, A, R>`:

| Symbol | Meaning | Example |
|---|---|---|
| `T` | Input element type | `Integer`, `String` |
| `A` | Type of the gatherer's **private state** (may be mutable) | `SumState`, `BatchState<String>`; or `Void` when stateless |
| `R` | Output element type pushed down the pipeline | `Long`, `List<String>` |

A gatherer has up to four cooperating functions:

| Component | Functional Type | Purpose |
|---|---|---|
| Initializer | `Supplier<A>` | Creates fresh state for an execution/partition. |
| Integrator | `Gatherer.Integrator<A,T,R>` | Integrates each element into state and optionally pushes 0, 1, or many results. |
| Combiner | `BinaryOperator<A>` | Merges states from two partitions if the gather operation supports parallel execution. |
| Finisher | `BiConsumer<A, Gatherer.Downstream<? super R>>` | Processes the final state, e.g., emitting a trailing batch. |

```text
Stream<T> ──► initializer() ──► state A
                                    │
            integrator(state, T, downstream)
                   │                    │
                   ├─ push(0..n values R)
                   └─ true / false: continue consuming input?
                                    │
            combiner(left, right) if partitioned
                                    │
            finisher(state, downstream) ──► Stream<R>
```

This diagram only illustrates the contract. The runtime may optimize by skipping unnecessary default components, or by creating multiple states and merging them according to a parallel execution graph.

### Overloads to Distinguish

| Factory | State | Parallel at Gather Stage? | Purpose |
|---|---|---|---|
| `Gatherer.of(integrator)` | None (`Void`) | **Capable** | Independent per-element transforms. |
| `Gatherer.of(integrator, finisher)` | None (`Void`) | Capable | Independent transforms with a final action. |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Stateful | Capable if combiner is valid | Merging state across multiple partitions. |
| `Gatherer.ofSequential(integrator)` | None | **No** at gather stage | Transforms not needing parallelism. |
| `Gatherer.ofSequential(initializer, integrator)` | Stateful | No at gather stage | Running accumulation in input order. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Stateful | No at gather stage | Grouping elements and emitting a final group. |

Besides the overloads in the table, `ofSequential(integrator, finisher)` also supports the stateless case. The name `ofSequential` refers only to the **gatherer stage**; upstream/downstream stages are not necessarily forced to run sequentially overall. Conversely, `of` does not automatically guarantee faster or parallel execution.

## 3. The `Integrator` and `Downstream` Contract

`Integrator` takes three parameters:

```java
boolean integrate(A state, T element, Gatherer.Downstream<? super R> downstream);
```

- Return **`true`**: still wants the next source element.
- Return **`false`**: stops feeding further source elements into the gatherer (*short-circuit*). This is **not** a signal to “skip the current element and keep reading”.
- `downstream.push(result)` sends a result to the next stage and returns **`true`** if downstream still accepts more, or **`false`** if it accepts no more.
- `downstream.isRejecting()` offers a *best-effort* hint about whether downstream has already rejected results; `false` does not guarantee subsequent pushes will succeed.

Two factories for integrators:

| Factory | Contract | When to Use |
|---|---|---|
| `Gatherer.Integrator.of(...)` | Integrator may **actively short-circuit** based on its own condition. | Stop at threshold, hit sentinel, stop on business logic. |
| `Gatherer.Integrator.ofGreedy(...)` | Integrator **never stops on its own**; it only propagates downstream rejection. The JVM can optimize using this contract. | Mapping every element, running totals, continuous batching. |

Illustrative snippets (excerpts only, not complete programs):

```java
// Self-stopping: use of, not ofGreedy.
Gatherer.Integrator.of((state, element, downstream) -> {
    if (element >= limit) return false;
    return downstream.push(element);
});

// Never self-stops: use ofGreedy.
Gatherer.Integrator.ofGreedy((state, element, downstream) ->
        downstream.push(element));
```

Do not use `Integrator.ofGreedy(...)` and then arbitrarily `return false` upon hitting a custom threshold: that violates the **greedy** contract. A filter that wants to **skip an element while continuing** can simply omit calling `push` and return `true`.

**Ownership rule:** Never retain references to `state` or `downstream` beyond the lifetime of the callback invocation receiving them. Do not let async callbacks, virtual threads, or static fields hold them and call `push` later. This rule matters more than the difference between `of` and `ofSequential`.

## 4. Complete Demonstration Program

Save the following code in **`GathererWorkshop.java`** (UTF-8). The file uses five variants matching the cases in the table:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererWorkshop {

    // (1) Stateless + parallelizable: transform each string independently.
    static Gatherer<String, Void, String> normalize() {
        return Gatherer.of(
                Gatherer.Integrator.ofGreedy((unused, text, downstream) ->
                        downstream.push(text.strip().toUpperCase(Locale.ROOT)))
        );
    }

    static final class SumState {
        long total;
    }

    // (2) Stateful + sequential: running sum.
    static Gatherer<Integer, SumState, Long> runningSum() {
        return Gatherer.ofSequential(
                SumState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.total = Math.addExact(state.total, value.longValue());
                    return downstream.push(state.total);
                })
        );
    }

    // (3) Stateless + sequential: stop before the first element >= limit.
    static Gatherer<Integer, Void, Integer> beforeAtLeast(int limit) {
        return Gatherer.ofSequential(
                Gatherer.Integrator.of((unused, value, downstream) -> {
                    if (value >= limit) return false;
                    return downstream.push(value);
                })
        );
    }

    static final class BatchState<T> {
        final ArrayList<T> pending = new ArrayList<>();
    }

    // (4) Stateful + sequential + finisher: emit trailing group.
    // Input must not contain null because List.copyOf rejects null.
    static <T> Gatherer<T, BatchState<T>, List<T>> batches(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        return Gatherer.<T, BatchState<T>, List<T>>ofSequential(
                BatchState<T>::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.pending.add(value);
                    if (state.pending.size() == size) {
                        List<T> snapshot = List.copyOf(state.pending);
                        state.pending.clear();
                        return downstream.push(snapshot);
                    }
                    return !downstream.isRejecting();
                }),
                (state, downstream) -> {
                    if (!state.pending.isEmpty() && !downstream.isRejecting()) {
                        downstream.push(List.copyOf(state.pending));
                    }
                }
        );
    }

    static final class MaxState {
        boolean present;
        int max;
    }

    // (5) Stateful + parallelizable: combiner merges partitions.
    static Gatherer<Integer, MaxState, Integer> maxGatherer() {
        return Gatherer.of(
                MaxState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    if (!state.present || value > state.max) {
                        state.present = true;
                        state.max = value;
                    }
                    return true; // integrator does not self short-circuit
                }),
                (left, right) -> {
                    if (right.present &&
                            (!left.present || right.max > left.max)) {
                        left.present = true;
                        left.max = right.max;
                    }
                    return left;
                },
                (state, downstream) -> {
                    if (state.present && !downstream.isRejecting()) {
                        downstream.push(state.max);
                    }
                }
        );
    }

    public static void main(String[] args) {
        System.out.println(Stream.of("  lan ", "mai", " an ")
                .gather(normalize()).toList());

        System.out.println(Stream.of(2, 3, 4)
                .gather(runningSum()).toList());

        System.out.println(Stream.of(2, 4, 8, 1)
                .gather(beforeAtLeast(8)).toList());

        System.out.println(Stream.of("A", "B", "C", "D", "E")
                .gather(batches(2)).toList());

        System.out.println(Stream.of(3, 10, -2, 6).parallel()
                .gather(maxGatherer()).toList());
    }
}
```

Compile/run on **JDK 25 LTS** or a newer version supporting target 25:

```bash
java -version
javac -version
javac --release 25 GathererWorkshop.java
java GathererWorkshop
```

Expected output:

```text
[LAN, MAI, AN]
[2, 5, 9]
[2, 4]
[[A, B], [C, D], [E]]
[10]
```

Because these APIs have been **official since Java 24**, if you need to test JDK 24 compatibility in an appropriate environment, you can compile with `--release 24` on a compiler supporting that release **without enabling preview for Gatherers**. This lesson uses `--release 25` to establish a JDK 25 LTS baseline for running examples and building new applications.

## 5. Case `of(integrator)`: Independent Per-Element Processing

Revisit `normalize()`:

```java
static Gatherer<String, Void, String> normalize() {
    return Gatherer.of(
            Gatherer.Integrator.ofGreedy((unused, text, downstream) ->
                    downstream.push(text.strip().toUpperCase(Locale.ROOT)))
    );
}
```

Key points:

1. `A = Void`: the gatherer has **no state** to retain across elements; the `unused` parameter is ignored.
2. `text.strip()` and `toUpperCase(Locale.ROOT)` compute a result from **only the current element**. `Locale.ROOT` avoids dependence on the host's default locale.
3. `downstream.push(...)` returns the downstream continuation flag; returning it respects `limit(...)` or early-terminating terminal operations.
4. `Gatherer.of(integrator)` is the factory for **stateless and parallelizable** gatherers. Lambdas must still avoid shared mutable variables or side effects whose outcome depends on execution order.

Because `normalize()` is equivalent to `map`, production code is usually written more simply as:

```java
stream.map(text -> text.strip().toUpperCase(Locale.ROOT));
```

The `normalize()` example is intended to show **how to build with `of`**, not to recommend replacing every `map` with a custom gatherer.

## 6. Case `ofSequential(initializer, integrator)`: Ordered State

`runningSum()` must remember the sum of elements seen so far, so it uses private state:

```java
static final class SumState {
    long total;
}

static Gatherer<Integer, SumState, Long> runningSum() {
    return Gatherer.ofSequential(
            SumState::new,
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state.total = Math.addExact(state.total, value.longValue());
                return downstream.push(state.total);
            })
    );
}
```

| Step | Incoming `T` | Prior Total | New Total | Pushed `R` |
|---|---:|---:|---:|---:|
| 1 | 2 | 0 | 2 | 2 |
| 2 | 3 | 2 | 5 | 5 |
| 3 | 4 | 5 | 9 | 9 |

A prefix result in a later partition depends on **all elements before that partition**. Simply adding two final totals is insufficient to reconstruct the full prefix sequence equivalently. `ofSequential(...)` uses the default combiner, making the gatherer stage **non-parallelizable**, even if the source called `parallel()`. For sources with an encounter order, this is an easy-to-reason-about choice.

`Math.addExact` intentionally throws `ArithmeticException` if the `long` sum overflows. If you do not want to maintain a custom prefix-scan gatherer, the standard API already provides:

```java
List<Long> totals = Stream.of(2, 3, 4)
        .gather(Gatherers.scan(() -> 0L, (sum, n) -> sum + n))
        .toList();
// [2, 5, 9]
```

Allocating state **per evaluation** via the initializer avoids cross-run state contamination. Never replace gatherer state with a `static long sum` or global `ArrayList`, especially with parallel streams.

## 7. `Integrator.of(...)`: Proper Active Short-Circuiting

`beforeAtLeast(8)` stops **before** the first value greater than or equal to 8:

```java
static Gatherer<Integer, Void, Integer> beforeAtLeast(int limit) {
    return Gatherer.ofSequential(
            Gatherer.Integrator.of((unused, value, downstream) -> {
                if (value >= limit) return false; // stop and do not push value
                return downstream.push(value);
            })
    );
}
```

Given `[2, 4, 8, 1]`, the gatherer pushes 2 and 4, sees 8 and executes `return false`; element 1 need not be read. Output is `[2, 4]`. If the very first element already meets or exceeds the threshold, the output is `[]`.

Do not confuse:

- **Skip one element and keep reading:** omit `downstream.push(value)` and **return `true`**.
- **Stop reading all remaining elements:** return **`false`**.
- **Pushed an element and downstream rejected further items:** honor the `false` returned by `downstream.push(...)`.

For ordered streams, the transformation in this example is equivalent to `takeWhile(value -> value < limit)`. If that is all you need, prefer built-in `takeWhile`. If the source lacks an **encounter order**, “the first element reaching the threshold” has no fixed meaning; `ofSequential` cannot impose an ordering the source itself lacks.

## 8. `finisher`: Emitting Remaining Data from State

`batches(2)` emits a group as soon as two elements accumulate; at the end of the source, an incomplete group may remain.

```text
Input:     A   B   C   D   E
                │       │   │
Integrator:  [A,B]   [C,D]  hold E
                │       │   │
Output:      [A,B]   [C,D]  │
Finisher:                  [E]
```

In the implementation above:

- **Initializer** allocates a fresh `BatchState<T>` containing `ArrayList<T> pending`.
- **Integrator** appends an element; when `size() == size`, it creates a snapshot, clears the buffer for reuse, and pushes.
- When the batch is not yet full, the integrator emits nothing but still wants more input unless `downstream.isRejecting()` already indicates rejection.
- **Finisher** checks for remaining elements; if any exist and downstream still accepts, it pushes the final snapshot.

**Why snapshot?** Pushing `state.pending` directly and then calling `clear()` would mutate the list already sent downstream into an empty list. `List.copyOf(state.pending)` creates an unmodifiable copy, though it **rejects `null` elements**. When handling nullable data, choose a copying mechanism and null contract suited to that requirement.

On empty input, `pending` stays empty so finisher emits nothing; on `["A"]` with `size = 2`, finisher emits `[A]`. If you only need fixed-size chunking, `Gatherers.windowFixed(size)` already handles it with no custom code required.

## 9. `Gatherer.of(initializer, integrator, combiner, finisher)`: Stateful Parallelism

This is the key overload **different** from `ofSequential`. A stateful gatherer can only be parallelized when given a **semantically valid combiner**. In `maxGatherer()`:

```java
static final class MaxState {
    boolean present;
    int max;
}

static Gatherer<Integer, MaxState, Integer> maxGatherer() {
    return Gatherer.of(
            MaxState::new, // initializer
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                if (!state.present || value > state.max) {
                    state.present = true;
                    state.max = value;
                }
                return true;
            }),
            (left, right) -> { // combiner
                if (right.present &&
                        (!left.present || right.max > left.max)) {
                    left.present = true;
                    left.max = right.max;
                }
                return left;
            },
            (state, downstream) -> { // finisher
                if (state.present && !downstream.isRejecting()) {
                    downstream.push(state.max);
                }
            }
    );
}
```

Hypothetical partition breakdown:

| Partition | State After Integrator |
|---|---|
| `[3, 10]` | `{present=true, max=10}` |
| `[-2, 6]` | `{present=true, max=6}` |
| Combiner | `max(10,6) = 10` |
| Finisher | Pushes single element 10 |

**The `present` flag is essential** to distinguish an empty stream from a valid `Integer.MIN_VALUE` element. On an empty source, finisher pushes nothing, yielding `[]`. Regardless of how data is split into partitions, `max` is associative, and this merge produces the same result.

In a real pipeline, finding a maximum via `Stream.max(...)` or `IntStream.max()` is usually simpler. The custom example serves to demonstrate a **valid combiner**. A dummy combiner like `(left, right) -> left` drops one partition's data and yields wrong results. Using `parallel()` also does not guarantee faster execution due to partitioning, state allocation, and combining overhead.

## 10. Testing, Constraints, and Common Pitfalls

### Rules for Writing Safe Custom Gatherers

1. **Properly scoped state.** Initializer returns a fresh state for each execution/partition; never share a global mutable state directly.
2. **Do not retain `Downstream` or state past the callback.** Specifically, never store them in static fields or hand them off to another thread.
3. **Honor backpressure per the API contract.** If `push` returns false, stop trying to emit; `isRejecting()` is only a best-effort hint.
4. **Ensure emitted outputs are not mutated later.** Whenever a buffer is reused, snapshot before pushing.
5. **Account for edge-case inputs.** Check nulls, empty inputs, large inputs, overflow, invalid sizes, cancellation, and infinite sources.
6. **Valid parallel semantics.** State merging must be associative and preserve output meaning; never add a fake combiner just to force parallelism.

| Scenario | How to Test | Expected Result |
|---|---|---|
| `normalize()` | Source `[" a ","b"]` | `[A, B]`; independent of default locale |
| `runningSum()` | Sources `[]`, `[2]`, `[2,3,4]` | `[]`, `[2]`, `[2,5,9]` |
| `beforeAtLeast(8)` | `[8,1]`, `[2,8,3]`, `[1,2]` | `[]`, `[2]`, `[1,2]` |
| `batches(2)` | `[]`, `[A]`, `[A,B]`, `[A,B,C]` | `[]`, `[[A]]`, `[[A,B]]`, `[[A,B],[C]]` |
| `maxGatherer()` | Empty, all negative, with `Integer.MIN_VALUE` | `[]` or exact maximum value |
| `maxGatherer()` | Same data under `sequential()` and `parallel()` | **Identical result**, independent of partition splits |
| Gatherer state | Reuse the **same gatherer instance** on two fresh streams | No leaked totals or pending items from prior run |

Do not assert a fixed number of callback calls on a pipeline with short-circuiting or runtime optimizations. Verify **observable outputs** and transformation invariants.

### Misconceptions to Avoid

| Statement | Why It Is Wrong |
|---|---|
| “Gatherers on Java 24 are still preview.” | [JEP 485](https://openjdk.org/jeps/485) was **finalized** in Java 24. |
| “`Integrator.ofGreedy` may freely `return false` anytime.” | Greedy promises **not to actively short-circuit**; use `Integrator.of` when business-logic stopping is needed. |
| “`return false` skips a single element.” | It stops **all subsequent source elements**, not just filtering the current one. |
| “Calling `parallel()` makes every gatherer run in parallel.” | Stages created with `ofSequential` have no combiner for parallelization. |
| “Pushing an `ArrayList` and then calling `clear` does not affect output.” | Downstream may hold the exact reference to the cleared list. |
| “A Gatherer is always better than `map`, `takeWhile`, `max`, or built-in `Gatherers`.” | Writing unnecessary custom gatherers adds complexity, testing burden, and contract-violation risks. |

## 11. Practice Questions

1. In `Gatherer<String, Void, String>`, what does the `Void` type parameter indicate? Is an initializer required?
2. Why is `ofSequential` better suited for prefix sums than a gatherer whose combiner simply adds two final sums?
3. Given `[2, 4, 8, 1]`, why does `beforeAtLeast(8)` emit neither 8 nor 1?
4. If you omit the finisher in `batches(2)`, which group is lost on input `[A, B, C]`?
5. Why does `maxGatherer()` need the `present` flag? What invariant must the `max` merge preserve under `parallel()`?
6. Write a gatherer using `ofSequential` to drop **consecutive duplicate elements**: `[A,A,B,B,A]` → `[A,B,A]`. When dropping a duplicate element, should the integrator return true or false?

## 12. Official Sources

- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): Stream Gatherers **official since Java 24**.
- [Oracle — Java SE 25 `Gatherer` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.html): `of` and `ofSequential` overloads, initializer/integrator/combiner/finisher, implementation requirements.
- [Oracle — Java SE 25 `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): meaning of `integrate`, `of`, `ofGreedy`, and short-circuiting.
- [Oracle — Java SE 25 `Gatherer.Integrator.Greedy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html): greedy contract against active stopping.
- [Oracle — Java SE 25 `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push` and `isRejecting`.
- [Oracle — Java SE 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): built-in gatherers.
- [Oracle — Java SE 27 `Gatherer` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): verifying API applicability on JDK 27.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): checking JDK support lifecycles when choosing a production runtime.

**Takeaway:** `Gatherer.of` suits stateless transforms or stateful ones with a **valid combiner** to permit parallel execution. `Gatherer.ofSequential` suits order-dependent processing, sequential state, or finisher usage. `Integrator.of` permits active early stopping; `Integrator.ofGreedy` **never** self-stops on custom conditions. This is an **official API since Java 24**, usable on supported newer JDKs without enabling preview.
