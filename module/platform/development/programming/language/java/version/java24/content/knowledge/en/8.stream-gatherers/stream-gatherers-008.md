# `Downstream.push`, Short-Circuiting, and Infinite Streams with Stream Gatherers

> **Chapter:** Stream Gatherers  
> **Module:** `JAVA_VERSION_JAVA24` — learn how to apply Java 24 capabilities on modern JDKs, distinguish standard APIs from version-dependent mechanisms, and test correctness, performance, and upgrade compatibility.  
> **Updated:** 2026-11-29. **Stream Gatherers are a standard API since JDK 24 (JEP 485)**, and `Stream.gather`, `Gatherer.Downstream`, `Gatherer.Integrator`, and `Gatherers` remain present in Java SE 27. Examples in this lesson use standard Java 24+ APIs and **do not require `--enable-preview`**.

## 1. The Problem: Producing Output While Knowing When to Stop

Traditional Streams provide `map`, `filter`, `flatMap`, `takeWhile`, and `limit`. For more complex transformations such as batching, cumulative scanning, expanding a single element into multiple results, or checking a threshold and stopping, Java provides `Stream.gather(Gatherer)`. A `Gatherer` is an **intermediate transformation** that can maintain state, emit 0, 1, or many elements per input, and actively terminate early.

The central focus of this lesson is the coordination between two signals:

1. **`downstream.push(result)`**: “I just tried sending a result to the next stage. Does that stage still want more?”
2. **Return value of `integrate(state, input, downstream)`**: “Does this gatherer still want the *next input element*?”

These two questions are related but distinct. If downstream already has enough data, the integrator should **propagate the stop signal upstream** instead of continuing to work; if the integrator itself detects a stopping condition, it can return `false` even when downstream has not hit any limit.

Diagram of a synchronous pipeline:

```mermaid
flowchart LR
    A["Upstream Stream"] -->|"input T"| B["Gatherer.Integrator"]
    B -->|"downstream.push(R)"| C["Stages after gather"]
    C --> D["Terminal operation"]
    C -.->|"push returns false: stop accepting"| B
    B -.->|"integrate returns false: stop pulling input"| A
```

**Stability:** Java 22–23 introduced Gatherers in preview; **JDK 24 finalized JEP 485**. Do not apply outdated preview notes from unupdated guide pages instead of Java SE 24/27 Javadoc and JEP 485. Older preview releases are not the interface you should target for new examples.

## 2. Components of a Gatherer

Type definition:

```java
Gatherer<T, A, R>
```

Here `T` is the input element type, `A` is the internal state type, and `R` is the output element type. State can be `Void` for stateless gatherers, or a dedicated class/record/list for stateful transformations.

| Component | Input/Output | Role and Constraints |
|---|---|---|
| `initializer()` | `Supplier<A>` | Initializes state for an evaluation. Never use shared `static` variables as hidden state across pipelines. |
| `integrator()` | `(A state, T element, Downstream<? super R>) → boolean` | Processes one input, may emit 0/many results; returns `false` to stop pulling further input. |
| `combiner()` | `(A left, A right) → A` | Enables merging states from parallel partitions; omit combiner (default) when computation depends on order and lacks a valid merge. |
| `finisher()` | `(A state, Downstream<? super R>) → void` | Final step when gathering ends; typically flushes partial batches or final aggregates. Must handle the possibility that downstream has stopped accepting. |
| `Stream.gather(...)` | `Stream<T> → Stream<R>` | Attaches the Gatherer to the pipeline; a terminal operation triggers execution. |

To construct a Gatherer, you can use standard factories:

- `Gatherer.ofSequential(...)` for sequential transforms; suited for `takeUntilInclusive`, maintaining counters, and order-dependent steps.
- `Gatherer.of(...)` for validly parallelizable gatherers; if stateful, requires a semantically valid combiner.
- `Gatherer.Integrator.of(...)` for integrators that **may actively short-circuit**.
- `Gatherer.Integrator.ofGreedy(...)` when the integrator **never initiates short-circuiting** and wants to consume all provided inputs unless downstream stops accepting.
- Built-in gatherers `Gatherers.windowFixed`, `windowSliding`, `scan`, `fold`, and `mapConcurrent` cover many common needs and should be preferred before writing custom ones.

The standard API explicitly forbids retaining references to `state` or `Downstream` outside the callback invocation in which they are passed. Never let a background thread call `push` after the integrator/finisher returns.

## 3. The `Downstream.push` Contract

### 3.1. The Return Value Refers to **Future Elements**

Method:

```java
boolean push(R element);
```

When calling `downstream.push(value)`:

- `true`: downstream **may still** accept more elements.
- `false`: downstream accepts **no more** elements; subsequent `push` calls on the same downstream will also return `false`.
- The element **just passed** may still be accepted by downstream, even when `push` returns `false` because it just satisfied a `limit`. **Do not interpret `false` as “the current element was rejected”.**
- Calling `push` again after downstream rejects serves no purpose; avoid generating extra outputs, allocating memory, or performing pointless I/O.

For example, with `.limit(3)` after a Gatherer, the third `push` supplies the **valid third element** and simultaneously returns `false` because 3 elements have been reached. From that point, the integrator should stop or exit the current step without emitting further results.

### 3.2. Correct Pattern for Emitting One Output per Input

```java
return Gatherer.<Integer, Integer>ofSequential(
    Gatherer.Integrator.of((ignored, value, downstream) ->
        downstream.push(value * 2)
    )
);
```

This is a **method-body expression** returning a Gatherer, not a standalone file. After pushing the doubled value, the integrator **returns the boolean from `push` directly**. This propagates the “enough elements” signal from terminal stages like `limit` or `findFirst` upstream. For simple doubling, `Stream.map` remains the direct choice; the Gatherer merely illustrates the contract.

### 3.3. `isRejecting()` Is Only a *Best-Effort* Signal

`Gatherer.Downstream.isRejecting()` returns `true` if downstream is known to want no more data. However, the Javadoc describes this as a **best-effort** check and notes that the **default implementation always returns `false`**. Therefore:

- `isRejecting() == true` ⇒ you can skip extra output generation work.
- `isRejecting() == false` ⇒ **does not guarantee** the next `push` call will return `true`.
- After actually calling `push`, **you must inspect the boolean it returns** to cooperate on stopping; never rely solely on `isRejecting()`.
- Across gatherer chains composed with `andThen` or multiple stages, `isRejecting()` might not reflect every downstream detail; never base correctness on `false`.

Common scenario: `isRejecting()` is helpful in **finisher** to avoid computing and pushing large payloads if downstream is already known to have terminated. However, that is an optimization; logic must still handle `push` returning `false`.

## 4. Complete Example: Emitting Multiple Outputs While Respecting `limit`

One input can produce multiple outputs. When the first output causes downstream to stop, you must **not emit the second output**.

File `PushAndLimitDemo.java`, using JDK 24+:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class PushAndLimitDemo {
    // For each x, emit x and x * 10 in order.
    static Gatherer<Integer, ?, Integer> expand() {
        return Gatherer.<Integer, Integer>ofSequential(
            Gatherer.Integrator.of((ignored, value, downstream) -> {
                // After the first push, downstream may already have enough data.
                if (!downstream.push(value)) {
                    return false;
                }
                return downstream.push(value * 10);
            })
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(1, 2, 3, 4)
                .gather(expand())
                .limit(3)
                .toList();
        System.out.println(result);
    }
}
```

Output:

```text
[1, 10, 2]
```

Explanation: `1` produces `1` and `10`. For `2`, `push(2)` is the third result element and can return `false` because downstream is satisfied. The integrator immediately returns `false`, so `push(20)` **never executes**. Stopping proactively here not only saves work but also strictly bounds emitted outputs.

An incorrect implementation:

```java
// WRONG: ignores that downstream stopped accepting.
downstream.push(value);
downstream.push(value * 10);
return true;
```

Once downstream rejects, subsequent `push` calls yield no output; wasted computation may still run and cause side effects. Even if an integrator does not self-terminate, when it emits **multiple** elements per input it should check each `push` and propagate `false` upward.

## 5. `short-circuit`: Two Causes of Early Termination

### 5.1. Downstream Terminates Proactively

Example:

```java
Stream.iterate(1, n -> n + 1)
      .gather(expand())
      .limit(5)
      .toList();
```

The `Stream.iterate` source is **infinite**. Because the terminal operation only requests 5 outputs and the gatherer propagates the stop signal, the pipeline returns `[1, 10, 2, 20, 3]` without pulling infinitely many source elements.

### 5.2. Gatherer Decides to Stop Itself

Conversely, an integrator can return `false` **on a business condition** even when downstream still wants more:

```java
if (event.isTerminal()) {
    downstream.push(event); // include the terminating event in output
    return false;           // do not read subsequent events
}
return downstream.push(event);
```

This is a **standalone illustration** assuming an `event` type with an `isTerminal()` method, not a self-compiling class. Better yet, see the complete generic `takeUntilInclusive` function below, which handles both stopping reasons simultaneously.

| Cause | Who Signals Stop? | Symptom | What Integrator Should Do |
|---|---|---|---|
| `limit(n)` or `findFirst()` after `gather` got enough output | Downstream | `push(...)` returns `false` | Stop producing new output, return `false`. |
| Data meets business termination condition | The integrator itself | e.g., `predicate.test(element) == true` | Optionally `push` final element, then return `false`. |
| Upstream exhausted | Stream source | No more inputs to invoke integrator | Run `finisher` if any, then terminate. |
| Upstream is infinite and gatherer does not short-circuit | Neither side stops | Input remains, no terminal condition met | Pipeline may **never return**. |

When an integrator returns `false`, Javadoc treats the process as equivalent to having no more source elements for the gatherer. **This does not automatically mean all resources are closed**: streams backed by files, sockets, or closeable resources must still be managed properly.

## 6. Complete Example: `takeUntilInclusive` on an Infinite Stream

Streams have had `takeWhile(predicate)` since Java 9, but it **discards** the first element failing the predicate. If you want to **keep the terminating element**, you can build a stateless Gatherer:

File `TakeUntilInclusiveDemo.java`:

```java
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class TakeUntilInclusiveDemo {
    static <T> Gatherer<T, ?, T> takeUntilInclusive(
            Predicate<? super T> stop) {
        Objects.requireNonNull(stop, "stop");

        return Gatherer.<T, T>ofSequential(
            Gatherer.Integrator.of((ignored, element, downstream) -> {
                // 1) Emit element, including the element matching stop.
                boolean wantsMore = downstream.push(element);

                // 2) Return false if downstream is full OR
                //    the business condition wants to stop.
                return wantsMore && !stop.test(element);
            })
        );
    }

    public static void main(String[] args) {
        var result = Stream.iterate(1, n -> n + 1)
                .gather(takeUntilInclusive(n -> n >= 5))
                .toList();
        System.out.println(result);

        var exclusive = Stream.iterate(1, n -> n + 1)
                .takeWhile(n -> n < 5)
                .toList();
        System.out.println(exclusive);
    }
}
```

Output:

```text
[1, 2, 3, 4, 5]
[1, 2, 3, 4]
```

**Why doesn't it hang?** At `n == 5`, element `5` is pushed first, and then the integrator returns `false`; upstream stops supplying further elements. No trailing `limit` is needed because the **Gatherer itself** guarantees termination when the condition triggers.

Crucial requirement: the predicate must **actually become true after finitely many inputs**. If `stop.test(element)` always returns false on an infinite source and downstream imposes no output bound, `toList()` will never finish and can exhaust memory. Never rely on termination conditions based on unproven assumptions.

This function intentionally evaluates `stop.test` **after `push`**; if downstream just returned `false`, the `&&` short-circuits and skips evaluating the predicate. The predicate should be side-effect-free so this optimization does not affect business behavior. If you need to test **before pushing** and drop the stopping element, use `takeWhile` or a gatherer with matching semantics.

## 7. Built-in Transformations on Infinite Streams

Not every gatherer emits output immediately upon receiving input. Where you place `limit` determines whether the pipeline terminates.

### 7.1. `windowFixed`: Output by Batch

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowInfiniteDemo {
    public static void main(String[] args) {
        List<List<Integer>> firstTwo = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.windowFixed(3))
                .limit(2)
                .toList();
        System.out.println(firstTwo);

        var sliding = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.windowSliding(3))
                .limit(2)
                .toList();
        System.out.println(sliding);
    }
}
```

Output:

```text
[[1, 2, 3], [4, 5, 6]]
[[1, 2, 3], [2, 3, 4]]
```

To emit two full `windowFixed(3)` outputs, the gatherer must see two batches of 3 inputs. With `windowSliding(3)`, each subsequent output shifts by one element. Result lists from both standard gatherers are **unmodifiable**; do not depend on their concrete implementation types.

On a **finite source** with fewer elements than one full window, the standard gatherer's `finisher` can emit a trailing window shorter than the requested size. On an **infinite source**, there is no “final window” because input never ends naturally; a short-circuit criterion is required for the terminal operation to finish.

### 7.2. `scan`: Progressive Output Can Stop After N Results

```java
var runningSums = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .limit(5)
        .toList();

System.out.println(runningSums);
// [1, 3, 6, 10, 15]
```

`scan` emits an accumulated value after each input, so a trailing `limit(5)` receives 5 outputs and terminates. However, `int` addition can overflow if too many elements are summed; for large sums, use `long` or `BigInteger` as needed.

### 7.3. `fold`: Waits for Entire Upstream Before Emitting

`Gatherers.fold` emits **one final aggregated result** after all inputs are processed (unlike `scan`, which emits partial sums). Therefore:

```java
// WRONG for termination on an infinite source: do not run this example.
Stream.iterate(1, n -> n + 1)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .findFirst();
```

`findFirst()` terminates only when an output appears; with `fold` on an infinite source, no output ever arrives because upstream never ends. Putting `limit(1)` **after** `fold` does not solve this either.

The **correct** pattern limits inputs **before** `fold`:

```java
var sum = Stream.iterate(1, n -> n + 1)
        .limit(8) // upstream has exactly 8 elements
        .gather(Gatherers.fold(() -> 0L, (acc, n) -> acc + n))
        .findFirst();

System.out.println(sum); // Optional[36]
```

| Pipeline on Infinite Source | Guaranteed to Terminate? | Reason |
|---|---|---|
| `.gather(Gatherers.scan(...)).limit(5).toList()` | **Yes**, if scan function finishes normally. | Scan emits output per input; downstream reaches 5 results. |
| `.gather(Gatherers.windowFixed(3)).limit(2).toList()` | **Yes** for normal element-producing sources. | Two windows are produced after finitely many inputs. |
| `.gather(Gatherers.fold(...)).limit(1).toList()` | **No**. | Fold waits for input to end; limit after fold does not make upstream finite. |
| `.limit(8).gather(Gatherers.fold(...)).toList()` | **Yes**. | Upstream is capped at 8 inputs; finisher can emit the result. |
| `.gather(takeUntilInclusive(...)).toList()` | **Depends on predicate**. | Must encounter a matching element in finitely many inputs. |
| `.filter(predicate).limit(5).toList()` | **Depends on data**. | If infinite input never yields 5 matching elements, pipeline does not terminate. |

**Operational rule:** For infinite streams, prove that only **finitely many inputs need to be read before the terminal operation completes**. Bounding outputs alone does not guarantee termination if a stage only emits after reading the entire source or if too many elements are filtered out.

## 8. `finisher`, Incomplete Batches, and Rejecting State

Custom gatherers sometimes hold part of the input until the stream ends, such as a trailing batch below target size. On **finite** sources, `finisher` flushes remaining results. On **infinite** sources with no natural end, finisher is not invoked unless the pipeline short-circuits.

### 8.1. Custom Batching Gatherer Example

File `BatchGathererDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchGathererDemo {
    static <T> Gatherer<T, ?, List<T>> batches(int size) {
        if (size < 1) {
            throw new IllegalArgumentException("size must be >= 1");
        }

        return Gatherer.<T, List<T>, List<T>>ofSequential(
            ArrayList::new, // per-evaluation state
            Gatherer.Integrator.of((batch, element, downstream) -> {
                batch.add(element);
                if (batch.size() < size) {
                    return true; // No output emitted yet: continue input.
                }

                List<T> complete = List.copyOf(batch);
                batch.clear();
                return downstream.push(complete);
            }),
            (batch, downstream) -> {
                // Might not be sent if downstream already terminated.
                if (!batch.isEmpty() && !downstream.isRejecting()) {
                    downstream.push(List.copyOf(batch));
                }
            }
        );
    }

    public static void main(String[] args) {
        System.out.println(
            Stream.of(1, 2, 3, 4, 5)
                  .gather(batches(2))
                  .toList()
        ); // [[1, 2], [3, 4], [5]]

        System.out.println(
            Stream.iterate(1, n -> n + 1)
                  .gather(batches(2))
                  .limit(2)
                  .toList()
        ); // [[1, 2], [3, 4]]
    }
}
```

**Semantics:**

- The integrator holds up to `size` elements in state; when full, it pushes `List.copyOf(batch)` and returns the boolean from `push`. `List.copyOf` rejects `null` elements; the example assumes **non-null** inputs. If nulls must be supported, choose a list-copying strategy compatible with that requirement.
- The finisher attempts to flush the incomplete remainder when the stream ends and downstream is **not yet known to be rejecting**. Checking `isRejecting` avoids useless work, though `false` does not guarantee `push` will succeed.
- On the infinite stream cut off by `limit(2)` after two batches, downstream wants no more output. Do not rely on finisher to emit a “final batch” once downstream has reached its limit.
- If you only need batching, **prefer `Gatherers.windowFixed(size)`**: it is built-in, tested in the JDK, and clearly specifies trailing batch emission.

### 8.2. Can You Assume `finisher` Always Runs?

The specification provides a finishing hook: normal gathering completion or early termination may invoke the finisher callback; however, for a gatherer with **`defaultFinisher`**, invoking an empty hook is implementation-dependent. When supplying a custom finisher, design it around state and possible downstream rejection.

Never treat finisher as guaranteed to deliver output regardless of `limit`/`findFirst`. If downstream is already rejecting, new outputs may be discarded; meanwhile, `isRejecting()` is not an absolute predictor of future `push` results. Do not place mandatory business-consistency logic on “the terminal stage definitely sees the finisher value” in a short-circuiting pipeline.

## 9. Distinguishing `Integrator.of` and `Integrator.ofGreedy`

Both factories return an integrator with the signature:

```java
boolean integrate(A state, T element, Gatherer.Downstream<? super R> downstream)
```

But their **contracts with the Stream engine** differ:

| Factory | Capability | When to Choose? |
|---|---|---|
| `Gatherer.Integrator.of(...)` | Allowed to return `false` due to internal conditions, even while downstream still accepts. | `takeUntilInclusive`, emit N items then stop, stop at threshold, take until sentinel. |
| `Gatherer.Integrator.ofGreedy(...)` | Promises the integrator never self-short-circuits; it only propagates downstream rejection. | Transformations always consuming all supplied inputs, e.g., regular prefix scans. |

For `ofGreedy`, the engine **is permitted to ignore the boolean returned by the integrator as an optimization** since it knows the gatherer never initiates termination. Therefore **do not use `ofGreedy`** if you need to stop at a threshold value; your `return false` might not be treated as an independent short-circuit request.

Example:

```java
// Never stops based on a data condition:
Gatherer<Integer, ?, Integer> addOne =
        Gatherer.<Integer, Integer>ofSequential(
            Gatherer.Integrator.ofGreedy(
                (ignored, item, out) -> out.push(item + 1)
            )
        );
```

This gatherer illustrates greedy semantics, not a reason to replace `map(n -> n + 1)` in real code.

## 10. Impact of Parallelism and Asynchronous Execution

### 10.1. `ofSequential` Prevents Invalid Combiner Promises

Gatherers that count elements in order, identify the “first element”, or terminate on a predicate should generally use `ofSequential`. When writing a combiner for a stateful gatherer, you must preserve encounter-order and short-circuiting semantics across partitions. Never just concatenate two lists and assume any transformation becomes valid.

`Stream.parallel()` **does not guarantee** a custom gatherer processes partitions in parallel: a gatherer with the default combiner is only evaluated sequentially at the gather stage. Conversely, if a valid combiner is provided, the Stream engine may partition the source and combine states; in that case, never rely on callback counts or side-effect ordering for correctness.

### 10.2. `mapConcurrent` and *Best-Effort* Cancellation

JDK 24+ provides `Gatherers.mapConcurrent(maxConcurrency, mapper)` using **virtual threads**, bounding mapper concurrency, and **preserving stream encounter order**. If downstream stops early, running tasks are **canceled on a best-effort basis**.

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ConcurrentDemo {
    static String lookup(Integer id) {
        // Simulated synchronous code; in real systems this may perform I/O.
        return "order-" + id;
    }

    public static void main(String[] args) {
        var firstThree = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.mapConcurrent(4, ConcurrentDemo::lookup))
                .limit(3)
                .toList();
        System.out.println(firstThree); // [order-1, order-2, order-3]
    }
}
```

**Do not** interpret `limit(3)` succeeding as proof that all other `lookup` calls were immediately canceled with zero side effects. In-flight tasks may have partially executed; mappers should enforce timeouts, handle interrupts, and be idempotent if performing external I/O or writes. `mapConcurrent` does not implement retry policies, transactions, or network flow control.

## 11. Memory Safety, Resources, and Termination

### 11.1. Avoid Retaining Unbounded Input in State

The most severe bugs when handling infinite sources arise from state design or terminal operations:

| Design | Consequence | Fix |
|---|---|---|
| `state.add(element)` for **every** input unboundedly | Memory grows with elements received. | Use bounded state like counters/sums/fixed-size windows; spill data externally if needed. |
| `toList()` on infinite output | Cannot finish and can exhaust heap. | Set a **provably reachable** bound; or use a sequential consumer terminal with a stopping plan. |
| `fold` emitting only at end of infinite source | No output for `findFirst/limit` to stop on. | Put `limit` **upstream** or use `scan` for progressive emission. |
| `windowFixed(veryLargeSize)` | Can allocate overly large buffers before emitting a window. | Choose batch size from real load; measure throughput, heap, and GC. |
| Ignoring `push(false)` during multi-output fan-out | Continues computing/pushing wasted outputs. | Check every `push` and propagate `false` out of integrator. |
| Storing `Downstream` in a field or calling from async tasks post-callback | Violates API contract, risks races or use-after-lifecycle. | Use `Downstream` only inside the active callback; use standard concurrent APIs or dedicated queues instead. |
| Performing side effects in mapper/integrator expecting short-circuit to roll them back | Tasks or partial work may already have executed. | Idempotency, timeouts, bounded retries, and cancellation tests. |

### 11.2. Early Termination Does Not Imply Closing Resources

If a Stream source holds OS resources, such as `Files.lines(path)`, use `try-with-resources` to guarantee closure even when the gatherer short-circuits:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class FileGatherDemo {
    public static List<String> throughEndMarker(Path file) throws Exception {
        try (Stream<String> lines = Files.lines(file)) {
            return lines
                    .gather(TakeUntilInclusiveDemo.takeUntilInclusive(
                            line -> line.equals("END")))
                    .toList();
        }
    }
}
```

This example calls `takeUntilInclusive` from `TakeUntilInclusiveDemo.java` in Section 6, so both files must be in the same package and compiled together. If the file lacks `END`, the method still stops at EOF; if the marker is present, it keeps the marker and stops reading further. Either way, `try-with-resources` closes the file stream properly.

**Distinguishing concepts:**

- **Short-circuit:** limiting how many elements are pulled to complete the computation.
- **Resource cleanup:** closing streams/files/sockets/connections deterministically.
- **Asynchronous backpressure:** coordinating demand over time between producer and consumer. `Downstream.push` in Gatherer provides a **cooperative stop signal within a Stream pipeline**, not an independent Reactive Streams protocol with subscriber request/cancel signals.

## 12. Diagnosing Common Errors

| Symptom | Possible Cause | Fix and Verification |
|---|---|---|
| `toList()` hangs on `Stream.iterate` | No guaranteed finite bound. | Use `limit`, `takeWhile`, a short-circuiting custom gatherer, or a naturally finite source. |
| `findFirst()` hangs even though placed after `fold` | `fold` emits only in finisher, producing no output before input ends. | Bound input with `limit` **before fold** or use `scan`. |
| `limit(3)` outputs 3 items but logs show extra work | Integrator ignored `push`'s boolean, or pipeline has lookahead/buffering. | Handle `push(false)` properly, then verify with controlled counters/benchmarks; never assume exact read count solely from output count. |
| `isRejecting() == false` yet `push(...)` returns `false` | `isRejecting` is only best effort. | Use the return value of `push` as the authoritative signal when emitting. |
| `finisher` fails to add trailing partial batch to result | Downstream already stopped accepting output. | Emit trailing batch only if still wanted; for “always flush” durability requirements, use a mechanism outside `finisher`. |
| `NullPointerException` in custom batching | Example used `List.copyOf` on a null element. | Define explicit null policy and use compatible containers or filter beforehand. |
| `ofGreedy` fails to stop when threshold is hit | Greedy integrator is assumed by engine not to self-short-circuit. | Use `Integrator.of` and return `false` upon reaching the threshold. |
| Pipeline uses `parallel()` but gatherer runs sequentially | Gatherer has default combiner or was created with `ofSequential`. | Add a combiner only if state merging is proven correct; re-benchmark. |
| `mapConcurrent` finishes late despite small `limit` | In-flight tasks, best-effort cancellation, or slow I/O. | Set timeouts, handle interrupts, measure p95/p99; do not rely on instant cancellation. |
| Compiler cannot find `Stream.gather` or `Gatherers` | JDK baseline older than 24. | Use JDK 24+ and `--release 24` or newer; do not use preview flags to supply missing APIs on older JDKs. |

## 13. Effective Testing and Practice Exercises

Standard examples in this lesson compile on **JDK 24+** without preview flags:

```bash
java --version
javac --version

javac --release 24 PushAndLimitDemo.java
java PushAndLimitDemo

javac --release 24 TakeUntilInclusiveDemo.java
java TakeUntilInclusiveDemo

javac --release 24 WindowInfiniteDemo.java
java WindowInfiniteDemo

javac --release 24 BatchGathererDemo.java
java BatchGathererDemo
```

Sample Java files can live in the same working directory, **each containing one `public` class matching its filename**. Snippets marked “WRONG” illustrate bugs and must not be compiled verbatim. For `FileGatherDemo`, `TakeUntilInclusiveDemo` must be in the same package along with an actual input file.

### 13.1. Exercise 1: Simulating Stop Signals

In `PushAndLimitDemo`, change `limit(3)` to `limit(1)`, `limit(2)`, and `limit(5)`. Predict outputs before running; note that the final pushed element may still be accepted even when `push` returns `false`.

### 13.2. Exercise 2: Changing Termination Conditions

Run `TakeUntilInclusiveDemo` on `Stream.iterate(1, n -> n + 1)` stopping when `n % 7 == 0`. Expected output is `[1, 2, 3, 4, 5, 6, 7]`. Add `.limit(3)` after the Gatherer and confirm downstream can stop **before** the business condition is reached.

### 13.3. Exercise 3: Checking Input vs. Output Bounds

Compare:

```java
// Finite: 8 inputs reach fold.
Stream.iterate(1, n -> n + 1)
      .limit(8)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .findFirst();

// Non-finite: do not run on an unbounded infinite source.
Stream.iterate(1, n -> n + 1)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .limit(1)
      .findFirst();
```

Explain **why the placement of `limit`** changes termination despite using the exact same `fold`.

### 13.4. Exercise 4: Testing the Finisher

Test `batches(2)` on inputs `[]`, `[1]`, `[1,2]`, and `[1,2,3]`. Expected outputs are `[]`, `[[1]]`, `[[1,2]]`, and `[[1,2],[3]]` respectively. Add `.limit(1)` after the Gatherer and verify no extra batch is sent once downstream has enough output.

### 13.5. Exercise 5: Testing on the Target Runtime

When upgrading an application from JDK 24 to a newer JDK, build a tracking matrix for **outputs, upstream elements processed, mapper invocations, state memory, execution time, and resource closure behavior**. Compare sequential vs. parallel separately if a combiner exists, and test with infinite sources paired with finite stopping conditions. Never draw performance conclusions from a single run or output counts alone.

## 14. Conclusion for Current JDKs

`Downstream.push` bridges results to the next stage. **Its boolean return value indicates capacity for further outputs**, while `Integrator.integrate`'s boolean decides **whether to keep pulling inputs**. This protocol lets a Gatherer stop early both when downstream is satisfied and when the Gatherer itself meets a stopping condition.

For infinite Streams, establish a clear stopping point via `limit`, `takeWhile`, a properly short-circuiting Gatherer, or an input bound prior to end-only stages like `fold`. Choose `scan`/`windowFixed` when progressive output is needed so results can be bounded; avoid unbounded state. Use `isRejecting` solely as an optimization hint, never as a substitute for `push`'s return value. When pipelines touch files or I/O, manage resource lifecycles and side effects independently of short-circuiting.

Stream Gatherers are a **standard Java API since JDK 24**, remaining useful on JDK 25–27. Most examples depend on neither preview syntax nor incubator modules; other Java 24 features such as AOT, virtual threads, the Class-File API, or post-quantum cryptography have their own deployment and testing rules and should not be inferred from `Downstream.push` behavior.

## 15. Official Documentation

1. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — official JEP integrated into JDK 24.
2. [Java SE 24 — `Gatherer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher, and callback constraints.
3. [Java SE 24 — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push`, `isRejecting`, and post-`false` behavior.
4. [Java SE 24 — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — meaning of integrator return booleans and creating greedy integrators.
5. [Java SE 27 — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) and [`Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — verifying the API remains current.
6. [Java SE 27 — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — `windowFixed`, `windowSliding`, `scan`, `fold`, and `mapConcurrent`.
7. [Java SE 27 — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — intersection of Gatherer, Stream, and short-circuiting.
8. [dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/) — in-depth guide on `push`, rejecting state, and finisher handling (cross-check against standard Javadoc if differences appear).
9. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — confirms JEP 485 among Java 24 library additions.

> **Documentation note:** Some Oracle `Stream Gatherers` guide pages still contain “preview” notes from earlier rounds before JEP 485 was finalized. At the time of writing, **Java SE 24/27 Javadoc and JEP 485** are the accurate sources for standardized API status; do not follow those preview instructions when choosing compiler flags.
