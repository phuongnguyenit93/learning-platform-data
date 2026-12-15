# Building a Data Processing Pipeline with Built-in and Custom Gatherers

> **Chapter:** Java 24 Integrated Practice — **JAVA_VERSION_JAVA24**. This practice exercise builds a **standalone runnable data processing pipeline** using `Stream.gather(...)`, combining **built-in gatherers** (`windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent`) with stateful **custom gatherers** supporting business-rule batching and emitting the final batch in `finisher`. Beyond producing the right output, the lesson focuses on short-circuiting, backpressure, state isolation, memory bounds, and verification when upgrading JDKs.

**Currency note — 29/11/2026:** **JEP 485 — Stream Gatherers** became a **standard API in JDK 24** following preview rounds in JDK 22 (JEP 461) and JDK 23 (JEP 473). `Stream.gather`, `java.util.stream.Gatherer`, and `Gatherers` remain available in JDK 25–27. **On JDK 24+ you do not need `--enable-preview`** just to use gatherers. `mapConcurrent` uses **virtual threads**, preserves stream encounter order, does not guarantee mapper completion order, and does not automatically make CPU-bound workloads faster.

## 1. Learning Outcomes

Upon completion, you will be able to:

1. Distinguish `map`, `filter`, and `collect` from the general intermediate operation `gather`.
2. Use all five built-in gatherers properly and understand how they emit **0, 1, or multiple** output elements.
3. Combine operations into a **reproducible pipeline** rather than isolated toy snippets.
4. Write a custom gatherer that **drops consecutive duplicate records** without sharing global state.
5. Write a custom gatherer that **batches by sum threshold** using `initializer`, `integrator`, and `finisher`.
6. Push elements downstream via `downstream.push(...)` and handle `false` with accurate semantics.
7. Explain why `ofSequential(...)` is usually more accurate than declaring an unsafe `combiner`.
8. Contrast `windowFixed` with `windowSliding`, especially for the trailing group and empty/short streams.
9. Use `scan` for running step totals and `fold` for a single final aggregate output.
10. Use `mapConcurrent` with a **concurrency bound** and relatively independent mappers.
11. Verify behavior with assertions, boundary inputs, and expected failure cases.
12. Build a checklist for applying gatherers on Java 24–27 with realistic expectations around ordering, performance, and data safety.

**Prerequisites:** Familiarity with `Stream`, records, lambdas, `List`, and Java generics. **JDK 24+** with `javac`/`java`. Sample code is pure Java; no Gradle, Maven, external libraries, or preview flags required.

## 2. When Do You Need a Gatherer Instead of `map`/`filter`/`collect`?

`Stream.map` transforms **one** element into **one** element. `filter` keeps or drops elements based on a predicate. `collect` is a **terminal operation** accumulating results into a container after the stream finishes.

Some problems do not fit cleanly into those primitives:

- Creating **windows** of 3 samples from a continuous stream.
- Emitting a **running cumulative sum** after every element.
- Grouping into **variable-sized batches** based on total load.
- Filtering out records whose **sequence duplicates the immediately preceding record**.
- Performing enrichment with **bounded concurrency** while preserving encounter order.
- Emitting a partially filled batch at the **end of the source**.

`Gatherer<T, A, R>` supports a custom intermediate operation: it consumes `T`, may hold internal state of type `A`, and emits output of type `R`.

~~~mermaid
flowchart LR
    A["Source Stream<T>"] --> B["filter / map"]
    B --> C["gather(custom)"]
    C --> D["gather(built-in)"]
    D --> E["map / another gather"]
    E --> F["toList / reduce / forEach"]
~~~

**Key distinction:** `Stream.gather` is still a **lazy intermediate operation**; code in the integrator does not run when you only construct the pipeline—it executes when a **terminal operation** like `toList()`, `count()`, or `findFirst()` runs.

## 3. Relevant APIs by JDK Version

| Version | Gatherers status | Compilation |
|---|---|---|
| **JDK 21** | No `Stream.gather` | Cannot compile Java 24 examples directly |
| **JDK 22** | **JEP 461 — Preview** | Must enable preview on JDK 22 |
| **JDK 23** | **JEP 473 — Second Preview** | Must enable preview on JDK 23 |
| **JDK 24** | **JEP 485 — Final** | `javac Example.java`, **no preview needed** |
| **JDK 25–27** | Standard API remains supported | Continue using standard API; test on target JDK |

The types live in `java.util.stream`:

~~~java
import java.util.stream.Stream;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
~~~

### 3.1. Five Built-in Gatherers

| Built-in | Input / Output | Semantics |
|---|---|---|
| `Gatherers.windowFixed(n)` | `T → List<T>` | Groups into **non-overlapping** batches of up to n elements; final batch may have fewer than n |
| `Gatherers.windowSliding(n)` | `T → List<T>` | Each window of n elements **shifts by one position**; if total input is shorter than n, emits one window containing all input |
| `Gatherers.scan(initial, op)` | `T → R` | Emits **each accumulated result**, starting from the first element |
| `Gatherers.fold(initial, op)` | `T → R` | Accumulates and emits **one result** (including the initial value when the source is empty) |
| `Gatherers.mapConcurrent(max, fn)` | `T → R` | Executes mapper on **virtual threads**, limits in-flight tasks, preserves output **encounter order** |

**Bounds and constraints:**

- `windowFixed(0)`, `windowSliding(0)`, and `mapConcurrent(0, fn)` are invalid: n/max must be **at least 1**.
- Lists produced by `windowFixed`/`windowSliding` are **unmodifiable** per Javadoc. Do not mutate these windows directly.
- `mapConcurrent` can cancel running work on a **best-effort** basis when downstream stops accepting items; do not treat this as a transactional rollback mechanism.

## 4. Practical Problem Statement: Sequence-Based Device Telemetry

A service receives `Reading(sequence, units)` records in order:

- `sequence` is an origin-assigned sequence number; occasionally a record is **re-sent immediately after the original**.
- `units` is a non-negative load count.
- Input is assumed to be an **ordered stream**, not unsorted data.
- The goal is to **keep the first record when two adjacent records share the same sequence**, then produce multiple summaries.

Test source:

| Position | Sequence | Units | Handling |
|---|---:|---:|---|
| 1 | 1 | 12 | Keep |
| 2 | 1 | 999 | **Drop** — adjacent duplicate sequence matching previous record |
| 3 | 2 | 18 | Keep |
| 4 | 3 | 5 | Keep |
| 5 | 4 | 25 | Keep |
| 6 | 5 | 10 | Keep |
| 7 | 6 | 15 | Keep |
| 8 | 7 | 20 | Keep |

Normalized data:

~~~text
[12, 18, 5, 25, 10, 15, 20]
Element count = 7
Total units = 105
~~~

**Business rule note:** This is **adjacent deduplication**, not global deduplication. If sequence `1` appears again **after** a record with sequence `2`, this gatherer treats it as a new record. Real systems require full ID/key/event-time deduplication or idempotency records if duplicates can arrive far apart.

## 5. Integrated Pipeline Design

~~~mermaid
flowchart TD
    A["8 Readings, 1 adjacent duplicate"] --> B["Custom gatherer<br/>dropAdjacentDuplicateSequences"]
    B --> C["7 valid Readings"]
    C --> D["map(Reading::units)"]
    D --> E["[12,18,5,25,10,15,20]"]
    E --> F["windowFixed(3)"]
    F --> G["[[12,18,5],[25,10,15],[20]]"]
    G --> H["sum each batch"]
    H --> I["[35,50,20]"]
    I --> J["scan(0, sum)"]
    J --> K["[35,85,105]"]
    E --> L["Custom batchBySumLimit(35)"]
    L --> M["[[12,18,5],[25,10],[15,20]]"]
    E --> N["windowSliding(3)"]
    N --> O["5 sliding windows"]
    E --> P["fold(0, sum)"]
    P --> Q["105"]
    E --> R["mapConcurrent(3, x → x*2)"]
    R --> S["[24,36,10,50,20,30,40]"]
~~~

We will build **one complete Java program** running all processing branches from **fresh source streams**. This is necessary because a `Stream` instance **cannot be reused** after a terminal operation has executed.

### Outputs That Must Match

| Pipeline | Result |
|---|---|
| Filter adjacent duplicate records | `[12, 18, 5, 25, 10, 15, 20]` |
| `windowFixed(3)` | `[[12,18,5],[25,10,15],[20]]` |
| Sum of each fixed window | `[35,50,20]` |
| `scan` over batch sums | `[35,85,105]` |
| Custom `batchBySumLimit(35)` | `[[12,18,5],[25,10],[15,20]]` |
| `windowSliding(3)` | `[[12,18,5],[18,5,25],[5,25,10],[25,10,15],[10,15,20]]` |
| `fold` | `105` |
| `mapConcurrent` doubling | `[24,36,10,50,20,30,40]` |

## 6. Complete Program: `IntegratedGathererPipeline.java`

Create **`IntegratedGathererPipeline.java`** and copy the **entire** listing below:

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class IntegratedGathererPipeline {

    record Reading(long sequence, int units) {
        Reading {
            if (sequence <= 0 || units < 0) {
                throw new IllegalArgumentException(
                        "sequence must be positive and units nonnegative");
            }
        }
    }

    // Custom gatherer 1: drop only elements whose sequence matches
    // the immediately preceding element.
    static Gatherer<Reading, ?, Reading>
            dropAdjacentDuplicateSequences() {

        class State {
            long previous;
            boolean seen;
        }

        return Gatherer.<Reading, State, Reading>ofSequential(
                State::new,
                Gatherer.Integrator.ofGreedy(
                        (state, reading, downstream) -> {
                            if (state.seen
                                    && state.previous == reading.sequence()) {
                                return true; // Drop duplicate, keep accepting input.
                            }
                            state.previous = reading.sequence();
                            state.seen = true;
                            return downstream.push(reading);
                        }
                )
        );
    }

    // Custom gatherer 2: batch items so each batch's unit sum
    // does not exceed maxSum; emit final batch in finisher.
    static Gatherer<Integer, ?, List<Integer>>
            batchBySumLimit(int maxSum) {
        if (maxSum <= 0) {
            throw new IllegalArgumentException("maxSum must be positive");
        }

        class State {
            final ArrayList<Integer> items = new ArrayList<>();
            long total;
        }

        return Gatherer.<Integer, State, List<Integer>>ofSequential(
                State::new,
                Gatherer.Integrator.ofGreedy(
                        (state, value, downstream) -> {
                            if (value < 0 || value > maxSum) {
                                throw new IllegalArgumentException(
                                        "Each item must be in [0, maxSum]");
                            }

                            if (!state.items.isEmpty()
                                    && state.total + value > maxSum) {
                                // Snapshot: never push a mutable ArrayList.
                                boolean canContinue =
                                        downstream.push(List.copyOf(state.items));
                                if (!canContinue) {
                                    return false;
                                }
                                state.items.clear();
                                state.total = 0;
                            }

                            state.items.add(value);
                            state.total += value;
                            return true;
                        }
                ),
                (state, downstream) -> {
                    if (!state.items.isEmpty()
                            && !downstream.isRejecting()) {
                        downstream.push(List.copyOf(state.items));
                    }
                }
        );
    }

    // Each call creates a new Stream: never reuse a consumed Stream.
    static Stream<Integer> normalizedUnits(List<Reading> source) {
        return source.stream()
                .gather(dropAdjacentDuplicateSequences())
                .map(Reading::units);
    }

    static void expectEquals(String label,
                             Object expected,
                             Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label
                    + ": expected=" + expected + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        List<Reading> readings = List.of(
                new Reading(1, 12),
                new Reading(1, 999),  // adjacent duplicate
                new Reading(2, 18),
                new Reading(3, 5),
                new Reading(4, 25),
                new Reading(5, 10),
                new Reading(6, 15),
                new Reading(7, 20)
        );

        List<Integer> normalized =
                normalizedUnits(readings).toList();

        // Built-in 1: non-overlapping windows.
        List<List<Integer>> fixed =
                normalizedUnits(readings)
                        .gather(Gatherers.windowFixed(3))
                        .toList();

        // Built-in 2: sum each batch, then running cumulative totals.
        List<Integer> runningTotals =
                normalizedUnits(readings)
                        .gather(Gatherers.windowFixed(3))
                        .map(batch -> batch.stream()
                                .mapToInt(Integer::intValue).sum())
                        .gather(Gatherers.scan(
                                () -> 0,
                                Integer::sum))
                        .toList();

        // Custom 2: batches whose sum does not exceed 35 units.
        List<List<Integer>> variable =
                normalizedUnits(readings)
                        .gather(batchBySumLimit(35))
                        .toList();

        // Built-in 3: sliding window of width 3.
        List<List<Integer>> sliding =
                normalizedUnits(readings)
                        .gather(Gatherers.windowSliding(3))
                        .toList();

        // Built-in 4: single final sum result.
        int total = normalizedUnits(readings)
                .gather(Gatherers.fold(
                        () -> 0,
                        Integer::sum))
                .findFirst()
                .orElseThrow();

        // Built-in 5: mapper runs with max concurrency 3,
        // output still follows source encounter order.
        List<Integer> doubled =
                normalizedUnits(readings)
                        .gather(Gatherers.mapConcurrent(3, value -> {
                            try {
                                Thread.sleep(Duration.ofMillis(15));
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                throw new IllegalStateException(
                                        "Enrichment was interrupted", ex);
                            }
                            return value * 2;
                        }))
                        .toList();

        expectEquals("normalized",
                List.of(12, 18, 5, 25, 10, 15, 20),
                normalized);

        expectEquals("fixed",
                List.of(
                        List.of(12, 18, 5),
                        List.of(25, 10, 15),
                        List.of(20)),
                fixed);

        expectEquals("runningTotals",
                List.of(35, 85, 105),
                runningTotals);

        expectEquals("variable",
                List.of(
                        List.of(12, 18, 5),
                        List.of(25, 10),
                        List.of(15, 20)),
                variable);

        expectEquals("sliding",
                List.of(
                        List.of(12, 18, 5),
                        List.of(18, 5, 25),
                        List.of(5, 25, 10),
                        List.of(25, 10, 15),
                        List.of(10, 15, 20)),
                sliding);

        expectEquals("fold", 105, total);
        expectEquals("mapConcurrent",
                List.of(24, 36, 10, 50, 20, 30, 40),
                doubled);

        System.out.println("normalized = " + normalized);
        System.out.println("fixed = " + fixed);
        System.out.println("runningTotals = " + runningTotals);
        System.out.println("variable = " + variable);
        System.out.println("sliding = " + sliding);
        System.out.println("fold = " + total);
        System.out.println("mapConcurrent = " + doubled);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

### Compiling and Running

On **JDK 24**:

~~~shell
java --version
javac --release 24 IntegratedGathererPipeline.java
java IntegratedGathererPipeline
~~~

Or more concisely:

~~~shell
javac IntegratedGathererPipeline.java
java IntegratedGathererPipeline
~~~

On **JDK 25/26/27**, use the exact same code without `--enable-preview`. If your compiler is JDK 21 or 23, it **cannot target `--release 24`**: you must install/select a JDK 24+ toolchain.

### Expected Output

~~~text
normalized = [12, 18, 5, 25, 10, 15, 20]
fixed = [[12, 18, 5], [25, 10, 15], [20]]
runningTotals = [35, 85, 105]
variable = [[12, 18, 5], [25, 10], [15, 20]]
sliding = [[12, 18, 5], [18, 5, 25], [5, 25, 10], [25, 10, 15], [10, 15, 20]]
fold = 105
mapConcurrent = [24, 36, 10, 50, 20, 30, 40]
ALL CHECKS PASSED
~~~

`mapConcurrent` **does not guarantee mapper start or completion order**, but its Javadoc guarantees **result ordering matches encounter order**. Thus, the `doubled` list always has the order shown; **execution timing must not be hard-coded** into assertions.

**Note on test status:** The listing above includes **internal assertions** when you run it. This guide does not assume the code has been run on every vendor/JDK build; run it in your own environment before using patterns in production.

## 7. Analyzing the First Custom Gatherer: Dropping Adjacent Duplicates

This is a **many inputs → fewer or equal outputs** transformation, but it must remember the **previous sequence**.

~~~java
static Gatherer<Reading, ?, Reading>
        dropAdjacentDuplicateSequences() {

    class State {
        long previous;
        boolean seen;
    }

    return Gatherer.<Reading, State, Reading>ofSequential(
            State::new,
            Gatherer.Integrator.ofGreedy((state, reading, downstream) -> {
                if (state.seen
                        && state.previous == reading.sequence()) {
                    return true;
                }
                state.previous = reading.sequence();
                state.seen = true;
                return downstream.push(reading);
            })
    );
}
~~~

### Meaning of the Three Type Parameters

- `T = Reading` — each **input** element's type.
- `A = State` — internal **state** type, holding `previous` and `seen`.
- `R = Reading` — each **output** element's type.

The `?` in the return type `Gatherer<Reading, ?, Reading>` **hides the `State` implementation detail** from callers, so they never have to know the internal state class.

### Why Is `boolean seen` Needed?

If you used `previous = 0` alone as a sentinel, real data in another problem might have sequence `0` and break the check. Even though `Reading` requires a positive sequence here, `seen` clearly demonstrates distinguishing **no element seen yet** from **a value already recorded**.

### Why Update `previous` Only for Kept Elements?

The problem drops **adjacent duplicate sequences**. When the second element with the same sequence is dropped, `state` keeps that sequence so further consecutive repeats are also dropped. Once a new sequence arrives, `state` updates.

**Warning:** If the source contains `(1,12), (2,18), (1,999)`, `(1,999)` is **not** dropped: it does not match its immediate predecessor's sequence. Never use this gatherer for **exactly-once ingestion** or global idempotency.

### Why Use `ofSequential`?

The `previous` state depends on **encounter order**. If a stream were split into chunks for parallel execution, you could not decide whether an element is an "adjacent" duplicate using independent chunk states alone unless you defined an exact boundary-combining operation.

`Gatherer.ofSequential(...)` uses the **default combiner** indicating sequential evaluation. That is the right choice rather than writing `(left, right) -> left` and silently losing boundary data.

## 8. Second Custom Gatherer: Batching with a Sum Limit

Built-in `windowFixed(3)` only knows **element count**, not the **total units** in each batch. A real problem may require:

> In each batch, total units **must not exceed 35**, while the number of elements per batch may vary.

Data:

~~~text
12, 18, 5, 25, 10, 15, 20
~~~

Step by step:

| Current input | Batch held | Sum | Action |
|---|---|---:|---|
| 12 | [12] | 12 | Keep |
| 18 | [12,18] | 30 | Keep |
| 5 | [12,18,5] | 35 | Keep |
| 25 | [25] | 25 | **Emit [12,18,5]** before adding 25 |
| 10 | [25,10] | 35 | Keep |
| 15 | [15] | 15 | **Emit [25,10]** before adding 15 |
| 20 | [15,20] | 35 | Keep |
| End of source | [] | — | **Finisher emits [15,20]** |

Result: `[[12,18,5], [25,10], [15,20]]`.

### Three Callbacks in `ofSequential`

~~~java
Gatherer.ofSequential(
        initializer,  // Fresh state for each evaluation
        integrator,   // Processes each input
        finisher      // Flushes trailing partial batch at the end
);
~~~

Comparison of roles:

| Callback | Function | In this example |
|---|---|---|
| `initializer` | Creates state for one gatherer execution | `new State()` holding `ArrayList<Integer>` and `total` |
| `integrator` | Receives `value`, checks condition, and emits batch when ready | If adding `value` exceeds max, `push(List.copyOf(items))` first |
| `finisher` | Called when gatherer finishes input, may emit final output | Emits remaining `items` if downstream is not rejecting |
| `combiner` | Required if supporting parallel state merging | **Not provided**; sequential evaluation preserves exact order |

### Why Use `List.copyOf`?

If you wrote:

~~~java
// DO NOT do this in a custom gatherer that clears its buffer:
downstream.push(state.items);
state.items.clear();
~~~

then downstream could hold a reference to **the exact mutable `ArrayList`** that was just cleared. An expected `[12,18,5]` could turn into `[]` or be mutated by subsequent inputs.

Instead use:

~~~java
boolean accepted =
        downstream.push(List.copyOf(state.items));
~~~

`List.copyOf` creates an **unmodifiable snapshot** of the current elements. Because `Integer` is immutable, this is safe. If elements are mutable objects, `List.copyOf` only **copies references**, not deep-copying the entire object graph.

### Why Is a `finisher` Necessary?

A gatherer that only emits when a batch **is about to exceed max** will never emit the **final batch** if the source ends without another element arriving.

~~~mermaid
flowchart TD
    A["state.items holds elements"] --> B{"next input exceeds max?"}
    B -->|"Yes"| C["push(snapshot of old batch)"]
    C --> D["reset state and add new input"]
    B -->|"No"| E["add input to state"]
    D --> F["Continue"]
    E --> F
    F --> G{"Source exhausted?"}
    G -->|"Yes"| H["finisher → push final batch if non-empty"]
    G -->|"No"| B
~~~

This is a classic case where `Gatherers.windowFixed` cannot serve as a drop-in replacement because batching depends on **sum**, not **count**.

### What Happens to an Item Exceeding Max?

`batchBySumLimit(35)` in the example **rejects** `value=36` with an `IllegalArgumentException`. A production design might instead:

- Split the item into smaller units, **if** business semantics allow.
- Route the item to a **dead-letter queue**.
- Return an explicit validation error to the source.
- Apply an oversized-batch policy, after **updating the contract** and tests.

Never silently drop an oversized item, as doing so skews totals and loses data.

## 9. Downstream, Boolean Returns, and Short-Circuiting

`Gatherer.Integrator.integrate(state, element, downstream)` returns `boolean`:

- `true`: ready to continue receiving the **next input**.
- `false`: signals no further input is needed from upstream.
- `downstream.push(value)` also returns `boolean`: `true` if downstream is still willing to accept more; `false` otherwise.

### Path in the Custom Gatherer

~~~java
boolean canContinue =
        downstream.push(List.copyOf(state.items));

if (!canContinue) {
    return false;
}
~~~

When a terminal operation like `findFirst` or `limit` needs no more elements, downstream can return `false`. A custom gatherer must **respect** that signal to avoid pointless loops or wasted emission.

**Do not confuse the two booleans:** the return value of `integrator` decides whether to keep **consuming input**; the return value of `push` reports whether **downstream still accepts output**.

### Why Use `Integrator.ofGreedy`?

`Gatherer.Integrator.ofGreedy(...)` describes an integrator that **consumes input until downstream wants no more**. Both custom gatherers in this lesson **do not independently short-circuit upstream**; they only return `false` when `downstream.push` rejects.

If you need to stop reading the source based on a **custom business rule** (e.g., "stop at marker"), use a regular `Integrator` and return `false` for that case—do not force it into `ofGreedy` and violate its contract.

### `isRejecting` Is Best Effort

`downstream.isRejecting()` tells you whether downstream **is known to reject further items**. Javadoc confirms this check is **best effort**: `false` **does not guarantee** the next push will be accepted.

In our `finisher`:

~~~java
if (!state.items.isEmpty() && !downstream.isRejecting()) {
    downstream.push(List.copyOf(state.items));
}
~~~

Do not rely on `isRejecting()` to claim the pipeline can never short-circuit; the check simply avoids unnecessary output construction.

### Does a `finisher` Always "Commit"?

**No.** `finisher` helps flush remaining state when the gatherer completes evaluation, but it is **not a transaction commit hook**—it is not guaranteed to run on JVM kill, process crash, cancellation, or exceptions. Never rely on it as the sole mechanism to **persist critical data** without proper transaction/ack/recovery mechanisms.

## 10. `windowFixed`: Fixed-Count Batches

Simple example:

~~~java
List<List<Integer>> result = Stream.of(12, 18, 5, 25, 10, 15, 20)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[12,18,5],[25,10,15],[20]]
~~~

**Four properties to remember:**

1. Groups are **non-overlapping**.
2. Elements **preserve encounter order**.
3. The final group may contain **fewer than 3 elements**.
4. An empty stream **produces no groups**, unlike `fold`.

### Edge Cases

| Input | `windowFixed(3)` |
|---|---|
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1,2]` | `[[1,2]]` |
| `[1,2,3]` | `[[1,2,3]]` |
| `[1,2,3,4,5]` | `[[1,2,3],[4,5]]` |

Returned windows are **unmodifiable `List`s**. `windowFixed(0)` or a negative size throws `IllegalArgumentException`.

**Memory risk:** Javadoc warns the implementation may eagerly allocate memory up to the window size; using `windowFixed(1_000_000)` on a stream with only a few elements can waste substantial memory during evaluation. Validate configured sizes before constructing the gatherer.

## 11. `windowSliding`: Sliding Windows and Rolling Statistics

~~~java
List<List<Integer>> rolling = Stream.of(12, 18, 5, 25, 10)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[12,18,5], [18,5,25], [5,25,10]]
~~~

Unlike `windowFixed`, each subsequent window **shares n − 1 elements** with the previous window. Thus, window count does not equal grouped input count.

### Commonly Misunderstood Edge Cases

| Input | `windowSliding(3)` |
|---|---|
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1,2]` | `[[1,2]]` |
| `[1,2,3]` | `[[1,2,3]]` |
| `[1,2,3,4]` | `[[1,2,3],[2,3,4]]` |

**Special rule:** If the entire stream is **shorter than the window size**, `windowSliding`'s Javadoc specifies emitting **exactly one window** containing all input (if non-empty). It does **not** emit every short prefix `[1]`, `[1,2]` as some other streaming libraries do.

### Rolling Average Example

~~~java
List<Double> averages = Stream.of(12, 18, 5, 25, 10)
        .gather(Gatherers.windowSliding(3))
        .map(window -> window.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();
~~~

With sufficiently long input, we get **3 averages from 3 sliding windows**. However, if the input has only one element, you get an average from a **1-element window**; your business logic must decide whether to accept that "warm-up window".

If you require **full windows only**, add:

~~~java
.filter(window -> window.size() == 3)
~~~

before `map`. That is an application-level filter, **not a change to `windowSliding` itself**.

## 12. `scan` and `fold`: Both Accumulate, Different Output Cardinalities

Suppose the fixed batch sums are `[35,50,20]`.

### `scan`: One Result Per Step

~~~java
List<Integer> running = Stream.of(35, 50, 20)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

// [35,85,105]
~~~

`scan` applies `sum` after **each input element** and emits the new running value. It **does not emit the seed `0` before the first element**.

### `fold`: One Final Result

~~~java
List<Integer> totals = Stream.of(35, 50, 20)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

// [105]
~~~

`fold` emits **a single value** upon completion, ideal for order-dependent reductions without a suitable combiner. When the stream is **empty**, `fold` still emits the value supplied by `initial`:

~~~java
List<Integer> empty = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

// [0]
~~~

### Comparison Table

| Criterion | `scan` | `fold` |
|---|---|---|
| Three-element input | 3 outputs | 1 output |
| Output for `[35,50,20]` | `[35,85,105]` | `[105]` |
| Empty input | `[]` | `[0]` when initial = 0 |
| Emission timing | After each accumulation | Upon completion |
| Use case | Running balance, cumulative metrics | Order-dependent final aggregate |

**Do not use `fold` by default for every sum**: a simple `IntStream.sum()` or `reduce` is clearer when you only need a final total. `fold` shines when you want to **compose it as a gatherer**, or when the accumulation has order-dependent semantics you want to keep as an intermediate operation.

## 13. `mapConcurrent`: Bounded Concurrent Mapping

`Gatherers.mapConcurrent(maxConcurrency, mapper)` is a built-in gatherer that runs mappers on **virtual threads** while preserving output encounter order.

~~~java
List<String> enriched = Stream.of("a", "b", "c", "d")
        .gather(Gatherers.mapConcurrent(3, value -> {
            try {
                Thread.sleep(Duration.ofMillis(30));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Mapper cancelled", ex);
            }
            return value.toUpperCase();
        }))
        .toList();

// [A, B, C, D]
~~~

This snippet uses `Duration`, so it needs `import java.time.Duration;`. If you only run `String::toUpperCase` with no I/O or waiting, plain `map(String::toUpperCase)` is simpler and cheaper.

### What Does It Guarantee?

| Property | Guarantee / limitation |
|---|---|
| **Concurrency** | Active mappers capped at `maxConcurrency` |
| **Threads** | Uses **virtual threads** |
| **Output order** | Preserves **encounter order** of an ordered stream |
| **Mapper start/finish timing** | Not guaranteed to match encounter order |
| **Exceptions** | Mapper failures propagate during gather, typically as `RuntimeException`; remaining tasks are requested to cancel |
| **Cancellation** | **Best effort**, does not roll back external transactions |
| **CPU speed-up** | **Not guaranteed**; depends on CPU quota, workload type, and downstream |

### Why Must Mappers Be Concurrency-Safe?

Never share an unsynchronized mutable `ArrayList` inside a mapper:

~~~java
// WRONG example: shared mutable list is not thread-safe.
List<Integer> sideEffects = new ArrayList<>();

var result = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.mapConcurrent(4, x -> {
            sideEffects.add(x); // Possible data race / lost elements.
            return x * 2;
        }))
        .toList();
~~~

The broken snippet is not recommended code. Use a **pure** mapper that returns a result and let downstream/gatherers/collectors accumulate according to stream semantics. If you must call external services, use a thread-safe client, rate limits, timeouts, and a retry/idempotency policy.

**Do not use `mapConcurrent` as a distributed exactly-once processor.** If a mapper writes to a database or sends external requests, side effects may already have occurred even if the pipeline fails or cancels; use separate idempotency keys, transaction boundaries, and recovery.

## 14. Composing Gatherers with `andThen`

Two ways to express the same intent:

~~~java
// Assumes List<Reading> source and the custom gatherer from the main example class.
List<List<Reading>> a = source.stream()
        .gather(dropAdjacentDuplicateSequences())
        .gather(Gatherers.windowFixed(3))
        .toList();
~~~

Or:

~~~java
Gatherer<Reading, ?, List<Reading>> composed =
        dropAdjacentDuplicateSequences()
                .andThen(Gatherers.windowFixed(3));

List<List<Reading>> b = source.stream()
        .gather(composed)
        .toList();
~~~

**`a` and `b` have identical output logic**. `andThen` is useful when you want to encapsulate a multi-step transformation as a single named gatherer reused across pipelines.

### Composition Order Matters

~~~text
drop duplicates → windowFixed(3)
  = deduplicate first; group 3 normalized elements

windowFixed(3) → drop duplicates
  = TYPE MISMATCH: output is List<Reading>,
    no longer Reading to inspect sequence
~~~

Even when types still align, changing order can alter behavior:

- `mapConcurrent` before deduplication can trigger unnecessary side effects on duplicate records.
- `windowFixed` before `filter` can produce empty or unexpectedly small groups.
- `scan` before `filter` sums elements that are later discarded.

**Rule:** Apply business invariants first (`validation → deduplication → enrichment → grouping/aggregation`), then recheck edge cases.

## 15. Testing Edge Cases in Practice

The main program verifies 8 output assertions. To build a serious test suite, add the following independent cases.

### 15.1. Empty and Short Streams

~~~java
// Snippets to place in a main/test method importing java.util.stream.Stream.

List<List<Integer>> a = Stream.<Integer>empty()
        .gather(Gatherers.windowFixed(3))
        .toList(); // []

List<List<Integer>> b = Stream.of(8, 9)
        .gather(Gatherers.windowSliding(3))
        .toList(); // [[8,9]]

List<Integer> c = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList(); // []

List<Integer> d = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList(); // [0]
~~~

### 15.2. Partially Filled Batch at End of Source

~~~java
List<List<Integer>> variable = Stream.of(10, 11)
        .gather(batchBySumLimit(35))
        .toList();

// [[10,11]], emitted by finisher.
~~~

Without a `finisher`, the result here would be `[]`. This test is especially valuable because missing-tail-batch bugs are easily hidden when datasets always happen to trigger a `push` in the integrator.

### 15.3. Rejecting Invalid Input

~~~java
// For a test method in a class containing batchBySumLimit.
try {
    Stream.of(10, 36)
            .gather(batchBySumLimit(35))
            .toList();
    throw new AssertionError("Expected invalid value rejection");
} catch (IllegalArgumentException expected) {
    System.out.println("Rejected oversized item");
}
~~~

This test verifies we **do not silently drop an item exceeding max**. If business requirements differ, update the test contract alongside the implementation.

### 15.4. Non-Adjacent Duplicates

~~~text
Input:
Reading(1, 12), Reading(2, 18), Reading(1, 999)

Custom dropAdjacentDuplicateSequences:
keeps all three because adjacent sequences are 1, 2, 1.
~~~

If **global deduplication** is required, use keyed state with clear memory bounds and TTL, or a database/stream processor with a state store. An unbounded `HashSet` on an infinite stream causes a **logical memory leak**.

### 15.5. Testing Short-Circuiting

~~~java
List<List<Integer>> firstBatch = Stream.of(
        12, 18, 5, 25, 10, 15, 20)
        .gather(batchBySumLimit(35))
        .limit(1)
        .toList();

// [[12,18,5]]
~~~

When downstream stops accepting elements, the integrator should propagate the stop signal accordingly. Do not rely on `finisher` performing critical side effects after `limit(1)` halts the pipeline.

### 15.6. Assertions to Watch

| Case | Expected outcome |
|---|---|
| `windowFixed(0)` | `IllegalArgumentException` |
| `windowSliding(0)` | `IllegalArgumentException` |
| `mapConcurrent(0, mapper)` | `IllegalArgumentException` |
| `batchBySumLimit(0)` | `IllegalArgumentException` from custom factory |
| Negative value in custom batch | `IllegalArgumentException` |
| Value exceeding limit | `IllegalArgumentException` |
| Empty custom batch | Never emits an empty batch |
| Source with adjacent duplicates | Keeps only the first record in each consecutive run |
| Unordered source | "Adjacent" has no business meaning without establishing order |
| Interrupted mapper | Propagate/cancel per contract; never swallow silently |

**Do not assert mapper completion order** in `mapConcurrent`; assert only the **guaranteed output**. Timing tests tightly coupled to scheduler delays can flake on shared CI runners.

## 16. State, Parallel Streams, and Performance

### 16.1. Why Not Use a `static` Field to Remember the Previous Element?

~~~java
// Broken when the same gatherer is used by multiple requests/threads.
static long previousSequence;
~~~

Global variables mix data across evaluations and violate Gatherer state isolation. Use `initializer` to allocate `new State()` per gatherer evaluation instead.

Javadoc requires that state and `Downstream` **never be retained or handed to another thread** beyond the invocation scope, because they belong to the **pipeline's lifecycle**. Never store `downstream` in a static field or pass it to an async callback to push later.

### 16.2. Parallelism Considerations

| Design | Use parallel stream? | Why |
|---|---|---|
| `dropAdjacentDuplicateSequences` | **Needs sequential semantics** | Decision depends on element-to-element boundaries |
| `batchBySumLimit` | **Needs sequential semantics** | Batch boundaries depend on running sum from the start and encounter order |
| `Gatherers.windowFixed/Sliding` | Supported per contract, but measure in practice | Window state/placement has overhead |
| `mapConcurrent` | **Already has internal concurrency** | No need to add `parallel()` just to run mappers concurrently |
| Pure, stateless `map`/`filter` | Consider parallel for large workloads | Fork/join overhead must be outweighed by useful work |

**Never supply a fake combiner** like `(left, right) -> left` for a stateful gatherer: it discards state/output from the right-hand partition. Valid parallel support requires defining a **meaningful state-merging operation, associativity, encounter order, and downstream emission**. For order-dependent batching, `ofSequential` is the honest choice.

### 16.3. Memory and Backpressure

A pipeline ending in `toList()` **materializes the entire output**; it is unsuitable for huge or unbounded streams when constant memory is needed.

- `windowFixed(n)`/`windowSliding(n)` buffer up to `n` elements and allocate multiple lists.
- Custom `batchBySumLimit` caps **total units**, not **element count**, if many items have `value=0`. To bound memory too, add a `maxElements` limit.
- `mapConcurrent(n)` bounds concurrent tasks, not automatically throttling every downstream service or database.
- `fold` can hold small state depending on `R`; if `R` is a growing concatenated `String`, copying costs can become large.
- `toList()`, `sorted()`, or collecting terminals after a gatherer can consume memory proportional to output size.

**Design note:** For streams backed by files, databases, or sockets, explicitly design **backpressure, pagination, bounded buffers, cancellation, and resource closing**. `Stream.gather` does not replace a message broker or a stateful distributed stream processor.

### 16.4. Proper Benchmarking

Never assume `gather` is always faster than a `for` loop:

1. Benchmark on the **same JDK build/vendor**, with identical input and JVM flags.
2. Include warm-up and multiple iterations; avoid conclusions from a single `System.nanoTime` measurement.
3. Measure throughput, allocation rate, GC, p95/p99 latency, and CPU.
4. Test `mapConcurrent` primarily on **blocking/I/O-bound** workloads, not just `x*2` arithmetic.
5. Verify **identical outputs** before comparing speeds.
6. For rigorous performance claims, use **JMH** or a controlled harness—never cite demo output as a benchmark.

## 17. Connections to Other Java 24 Capabilities

This lesson belongs to **JAVA_VERSION_JAVA24** — surveying APIs useful on modern JDKs and distinguishing standard features from version-dependent mechanisms.

| Related topic | Role in a system | Relationship to gatherer pipelines |
|---|---|---|
| **Virtual threads** | Run concurrent I/O tasks efficiently | `mapConcurrent` is backed by virtual threads; understand blocking, cancellation, and concurrency limits |
| **JEP 491 — virtual threads + synchronization** | Java 24 reduces monitor pinning | Can affect performance of mappers using `synchronized`, without changing gatherer semantics |
| **JFR/JMX observability** | Track CPU, threads, allocations, and latency | Used to diagnose slow pipelines, especially with `mapConcurrent` |
| **Class-File API — JEP 484** | Read/write/transform class files, final in JDK 24 | Another data source analyzable via Streams, though not a dependency of this lesson |
| **AOT class loading/linking — JEP 483** | Startup optimization on supported runtimes | Does not change gatherer results; requires separate benchmarking |
| **HKDF / ML-KEM / ML-DSA** | Cryptographic APIs per respective JDK status | Never use gatherers to replace crypto primitives or reorder signed records |
| **Other preview APIs** | May require `--enable-preview` | Do not enable preview flags solely for `Stream.gather`: gatherers are final in JDK 24+ |

A production pipeline can integrate other APIs, provided it respects the **version floor**. For example, `Gatherers.mapConcurrent` uses virtual threads on JDK 24+, while concurrency behavior and provider-specific runtime behavior must be tested on the target JDK.

## 18. Production Operations: Designing a Safe Data Pipeline

### 18.1. Data Contract

Specify clearly:

- Where **encounter order** comes from (partition/order key, timestamp, validated sequence).
- Definition of **duplicate**: adjacent vs. global, and whether late/out-of-order events must be handled.
- Valid values: negatives, nulls, overflow, units, and per-record maximums.
- **Window semantics**: are incomplete trailing windows emitted? Are sliding windows shorter than n included?
- **Batch limit**: bounded by total value, record count, bytes, time, or a combination?
- **Error policy**: fail-fast, quarantine, dead-letter queue, retry, idempotency.

### 18.2. Resource Protection

For production data pipelines:

1. Never accept `maxSum` or window sizes directly from untrusted input without validation.
2. Cap **record count per batch** and total bytes, not only unit sums.
3. If a mapper calls HTTP/DB, enforce timeouts, bounded connections, rate limiters, and retry budgets.
4. Never trigger side effects before deduplication if doing so could cause duplicate writes or double billing.
5. Never log PII or secrets in exceptions or full output dumps.
6. Monitor memory allocations and GC since window lists/snapshots allocate.
7. Support cancellation; never retain `Downstream` beyond the integrator/finisher scope.
8. When exactly-once processing is needed, use external transaction/idempotency checkpoints outside the gatherer.

### 18.3. Metrics and Logs

| Metric | Purpose |
|---|---|
| `input_records_total` | Number of source elements received |
| `duplicates_dropped_total` | Tracks duplicates dropped per contract |
| `batches_emitted_total` | Number of batches successfully pushed downstream |
| `batch_size_records` / `batch_sum_units` | Batch size distribution to spot memory risks |
| `mapper_in_flight` | Concurrent enrichment calls, instrumented at the application layer |
| `mapper_latency_seconds` | External enrichment duration |
| `pipeline_errors_total` | Count of validation/mapper/terminal errors |
| `pipeline_end_to_end_latency` | Latency until completion, distinguishing streaming vs. materialization |

**Never add unsynchronized side effects to an integrator solely to count metrics.** Use thread-safe counters/timers and remember that pipelines can short-circuit: not every expected input is necessarily read in a single evaluation.

## 19. Common Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `cannot find symbol: Gatherer/Gatherers` | Pre-Java 24 toolchain or preview not enabled on JDK 22/23 | Use standard JDK 24+; do not backport syntax to JDK 21 |
| `NoSuchMethodError: Stream.gather` | Compiled on JDK 24 but run on an older runtime | Align build and runtime to JDK 24+ |
| `IllegalStateException: stream has already been operated upon or closed` | Reused a `Stream` after a terminal operation | Create a fresh stream from the `List`/source |
| Wrong result because item `999` remains | Custom dedup not placed before aggregation or wrong key | Check pipeline order and state |
| Trailing batch missing | Custom gatherer missing `finisher` | Flush remaining buffer at end of source |
| Batch output turned into `[]` | Pushed mutable `ArrayList` then cleared/reused it | Use `List.copyOf` before `push` |
| Batches exceed record count limit | Capped only unit sum; many `0` values | Add `maxElements` and `maxBytes` |
| `windowFixed(3)` emits a 1-element final batch | Matches built-in contract | Filter incomplete batches if required by business rules |
| `windowSliding(3)` on 2 items emits one 2-item window | Matches JDK contract | Filter `size==3` if only full windows are wanted |
| `fold` returns 1 result, `scan` returns many | Expected output cardinality difference | Pick the right operation |
| `mapConcurrent` returns output in different order than mapper completion | Javadoc guarantees encounter order, not completion order | Avoid assuming side-effect ordering |
| Data races in `mapConcurrent` | Mapper mutates shared non-thread-safe structure | Use pure mappers, thread-safe clients, or synchronization |
| `mapConcurrent` slows down a CPU-bound pipeline | Task scheduling/virtual thread overhead | Use `map` or benchmark the real workload |
| `parallel()` yields wrong output | Order-dependent state with a broken custom combiner | Use `ofSequential`; avoid shared mutable state |
| Pipeline hangs / runs out of memory | `toList` on huge/unbounded stream; oversized window | Bound streams, paginate, shrink windows, stream terminals |
| `NoSuchElementException` on `findFirst` | Upstream pipeline may emit nothing | Handle `Optional` or use `fold` with a seed |
| Validation error `value > maxSum` | Batch contract caps each item | Route to dead-letter policy or revise business rule |
| Short-circuit yet integrator keeps pushing | Return value of `downstream.push` ignored | Propagate `false`; never retain `downstream` |

## 20. Tiered Extension Exercises

### Level A — Correctness

1. Run `IntegratedGathererPipeline.java` and verify **all outputs** against the expected table.
2. Change `windowFixed(3)` to `windowFixed(2)`. Predict the new batches before running.
3. Change `windowSliding(3)` to `windowSliding(4)`. Predict the window count and each window's values.
4. Apply `scan` directly to `normalizedUnits` instead of batch sums; compare the two running sequences.
5. Replace `fold` with `mapToInt(...).sum()` for the final total and verify equality.
6. Test an empty source and a single-record source.
7. Add three consecutive records with identical sequences; only the first should remain.

### Level B — Advanced Custom Gatherers

8. Update `batchBySumLimit` to enforce **both `maxSum` and `maxElements`**. Never emit empty batches.
9. Track a `batchCount` state and emit results as a **`Batch` record** containing `count`, `sum`, and `items`. Return immutable snapshots.
10. Write a test where an item larger than max triggers `IllegalArgumentException`; describe how to route it to a dead-letter queue.
11. Try `.limit(1)` after the custom batch gatherer and explain downstream rejection.
12. Write a custom gatherer splitting consecutive runs by **deviceId**, ensuring two non-adjacent appearances of the same `deviceId` separated by another device are not merged.
13. Test a long `[0,0,0,...]` input and explain why capping unit sum alone is insufficient to bound memory.
14. State the requirements for a valid parallel `combiner` and explain why order-based batching in this example should not use a fake combiner.

### Level C — Concurrency and System Design

15. Replace the doubling mapper with a simulated HTTP call having a bounded timeout; use `mapConcurrent(4, ...)` and verify output order.
16. Make one mapper intentionally throw an exception. Observe the terminal outcome, best-effort cancellation, and handling of side effects from already-started mappers.
17. Compare `mapConcurrent` and `parallelStream().map(...)` on an **identically configured I/O-bound** workload, recording metrics rather than guessing.
18. Build a CLI/endpoint accepting `windowSize`, `maxSum`, and `maxConcurrency`, validating all inputs before constructing the pipeline.
19. Report input count, duplicate drops, batch sizes, and mapper latency metrics without using unsafe shared mutable counters.
20. Run the pipeline on **JDK 24 and JDK 27** with identical data to verify correctness; if benchmarking performance, hold CPU/heap/GC/config fixed before analyzing.

**Completion criteria:** You can build a **pipeline combining custom and built-in gatherers**, accurately explain **state, integrator, downstream, and finisher**, assert outputs, catch boundary cases, explain why `mapConcurrent` preserves output order despite concurrent execution, and avoid preview/legacy APIs on **Java 24–27**.

## 21. Official and Still-Applicable References

1. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — Finalized in JDK 24.
2. OpenJDK, [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — historical context from JDK 22 preview, **not a guide for running on JDK 24+**.
3. OpenJDK, [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — historical context from JDK 23 preview.
4. Oracle, [Stream Gatherers — Core Libraries Developer Guide, JDK 24](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) — examples of `fold`, `scan`, `windowFixed`, `windowSliding`, custom gatherers, and `andThen`.
5. Oracle, [`Gatherers` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — five built-in gatherers and boundary contracts.
6. Oracle, [`Gatherer` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher, `ofSequential`, `of`, and `andThen`.
7. Oracle, [`Gatherer.Integrator` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — boolean return, `ofGreedy`, and short-circuiting.
8. Oracle, [`Gatherer.Downstream` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` and `isRejecting`.
9. Oracle, [`Stream` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) — `gather`, lazy evaluation, single-use streams, and terminal operations.
10. Oracle, [`Gatherers` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — confirms standard API remains supported and current bounds.
11. Oracle, [`Gatherer` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — confirms custom gatherer contracts remain applicable.
12. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — virtual threads and `sleep(Duration)` for mapper illustration.
13. Oracle, [`List` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/List.html) — `List.copyOf` and immutable collection snapshots.

> **Key takeaway:** `Gatherers.windowFixed` and `windowSliding` create windows, `scan` emits running cumulative results, `fold` emits a final result, and `mapConcurrent` runs mappers concurrently on **virtual threads** while preserving encounter-order output. When built-ins cannot express a rule (such as unit-sum batching), use `Gatherer.ofSequential(initializer, integrator, finisher)` to isolate state and flush the final buffer. **JDK 24 standardized Stream Gatherers**: do not enable preview flags solely for this feature.
