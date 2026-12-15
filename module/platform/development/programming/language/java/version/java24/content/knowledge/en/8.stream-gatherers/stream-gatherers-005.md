# Accumulating Results with `scan` and `fold`

> **Chapter:** Stream Gatherers — **JAVA_VERSION_JAVA24**. This lesson covers two built-in gatherers, `Gatherers.scan` and `Gatherers.fold`, for accumulating state in a Stream pipeline. This is a practical skill when leveraging newer JDKs and evaluating Java code upgradeability. Both operations belong to **JEP 485 — Stream Gatherers**, which has been a **standard API since JDK 24** and remains available on modern JDKs.

**Version Scope:** Stream Gatherers were piloted in JDK 22–23, but **JEP 485 was standardized in JDK 24**. If you are using JDK 24 or later, the examples in this lesson **do not require `--enable-preview`**. Do not equate Stream Gatherers' status with other Java 24 features that remain in preview. Because this lesson focuses on the Stream API, no preview flags, incubator modules, or extra module flags are required.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain `Stream.gather(...)`, `Gatherers.scan(...)`, `Gatherers.fold(...)`, and the two parameters `initial` and `scanner`/`folder`.
2. Compute running totals, account balances after each transaction, and period-end summaries.
3. Distinguish `scan`'s **per-element output** from `fold`'s **single final output**.
4. Predict outcomes for empty, single-element, multi-element, and negative-value sources.
5. Choose among `scan`, `fold`, `reduce`, `collect`, and loops based on requirements.
6. Avoid pitfalls involving mutable state, element ordering, overflow, and false expectations about parallel streams.

**Prerequisites:** JDK 24 or newer, familiarity with `List`, `Stream`, lambdas, and terminal operations such as `toList()` and `findFirst()`.

## 2. How Accumulating Gatherers Work in a Pipeline

A traditional Stream typically transforms each element with `map`, filters with `filter`, and aggregates with a terminal operation like `reduce` or `collect`. However, when you want to **emit the accumulated result at each step**, plain `map` is insufficient because it is not designed to retain state from prior elements.

From Java 24 onward:

~~~java
import java.util.stream.Gatherers;

// An example of the new intermediate operation:
var prefixes = java.util.stream.Stream.of(1, 2, 3)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
~~~

`Stream.gather(Gatherer)` is an **intermediate operation**: it creates a new Stream and only executes when a terminal operation like `toList()` or `findFirst()` is invoked. Built-in gatherers live in `java.util.stream.Gatherers` in module `java.base`.

The two methods we study have the following conceptual signatures:

~~~java
static <T, R> Gatherer<T, ?, R> scan(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> scanner)

static <T, R> Gatherer<T, ?, R> fold(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> folder)
~~~

| Component | Meaning |
|---|---|
| `T` | Input element type. |
| `R` | Accumulated value and output element type; **can differ from `T`**. |
| `initial` | `Supplier<R>` providing the starting value for an execution. |
| `scanner` / `folder` | Function receiving current state `R` and next element `T`, returning new state `R`. |
| `gather(...)` | Appends an intermediate transformation step to the Stream. |
| Terminal operation | Triggers traversal and collects output. |

Both `scan` and `fold` are **stateful and order-dependent** operations. Do not treat them as an automatic way to accelerate data aggregation across multiple CPUs.

## 3. `scan`: Producing One Result per Input

The most intuitive example is a **running sum** (*prefix sum*). Suppose daily revenue changes are `[5, -2, 7, 1]`. At each step, we need to emit the cumulative total up to that point.

Create **`RunningTotals.java`**:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class RunningTotals {
    public static void main(String[] args) {
        List<Integer> changes = List.of(5, -2, 7, 1);

        List<Integer> runningTotals = changes.stream()
                .gather(Gatherers.scan(
                        () -> 0,
                        (total, change) -> Math.addExact(total, change)))
                .toList();

        System.out.println("Changes: " + changes);
        System.out.println("Running: " + runningTotals);
    }
}
~~~

Run:

~~~shell
javac RunningTotals.java
java RunningTotals
~~~

Output:

~~~text
Changes: [5, -2, 7, 1]
Running: [5, 3, 10, 11]
~~~

**How `scan` computes:**

| Step | Input Element | State Before Step | New State, Emitted |
|---:|---:|---:|---:|
| Init | — | `0` | No element emitted yet |
| 1 | `5` | `0` | `5` |
| 2 | `-2` | `5` | `3` |
| 3 | `7` | `3` | `10` |
| 4 | `1` | `10` | `11` |

**No leading `0` in the result**: seed `() -> 0` is an internal starting point, not an element automatically pushed downstream. Given `n` input elements, this built-in `scan` normally emits `n` results, each representing the accumulation after the corresponding element.

### Formula Semantics

Given seed `a₀`, inputs `x₁, x₂, …, xₙ`, and accumulation function `f`:

~~~text
a₁ = f(a₀, x₁)
a₂ = f(a₁, x₂)
...
aₙ = f(aₙ₋₁, xₙ)

scan emits: [a₁, a₂, ..., aₙ]
~~~

Diagram:

~~~mermaid
flowchart LR
    S["seed = 0"] --> A["+ 5"]
    A --> O1["emit 5"]
    O1 --> B["+ (-2)"]
    B --> O2["emit 3"]
    O2 --> C["+ 7"]
    C --> O3["emit 10"]
    O3 --> D["+ 1"]
    D --> O4["emit 11"]
~~~

### What Else Can `scan` Compute?

Because `R` can differ from `T`, `scan` is not limited to adding numbers:

- Cumulative visit counts after each event.
- Account balance after each transaction.
- Error count seen up to each record.
- Running average with state containing `count` and `sum`.
- Tracking whether a threshold was ever crossed in prior steps.

This makes it useful for progressive reports or time-series alerting.

## 4. `fold`: Emitting Only One Final Result

If intermediate steps are unnecessary and you only need the summary value, use `Gatherers.fold`:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class FinalTotal {
    public static void main(String[] args) {
        List<Integer> changes = List.of(5, -2, 7, 1);

        int result = changes.stream()
                .gather(Gatherers.fold(
                        () -> 0,
                        (total, change) -> Math.addExact(total, change)))
                .findFirst()
                .orElseThrow();

        System.out.println("Final total: " + result);
    }
}
~~~

Output:

~~~text
Final total: 11
~~~

Instead of `[5, 3, 10, 11]`, downstream receives only **one value `11` once folding finishes**. Because `fold` itself is a gatherer, the result is still a **Stream**; the example uses `findFirst()` to extract the single value from that Stream.

### Quick Comparison Table

| Property | `Gatherers.scan` | `Gatherers.fold` |
|---|---|---|
| When elements emit | After each input accumulation | After entire accumulation completes |
| Input `[5,-2,7,1]`, seed `0` | `[5,3,10,11]` | `[11]` |
| Empty source stream | Emits no elements: `[]` | Emits initial value: `[0]` |
| Step-by-step progression analysis | Suitable | No intermediate values |
| Need only final total | Works, but unnecessarily emits all prefixes | Better fit |
| Ordering behavior | Accumulates in encounter order | Accumulates in encounter order |

**Note on empty sources:** `fold` emits the value supplied by `initial.get()` even when input has zero elements. This differs sharply from `stream.reduce(BinaryOperator)` without an identity, which returns `Optional.empty()` on an empty Stream.

Quick check:

~~~java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class EmptyInput {
    public static void main(String[] args) {
        var scan = Stream.<Integer>empty()
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        var fold = Stream.<Integer>empty()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .toList();

        System.out.println(scan); // []
        System.out.println(fold); // [0]
    }
}
~~~

You do not need `if (list.isEmpty())` for `fold` when the initial value matches business semantics; conversely, pick the seed carefully because it is emitted when there is no data.

## 5. Practical Example: Cash Flow and Balance After Each Transaction

A common requirement is **viewing balance history** and **knowing the closing balance**. Use `BigDecimal` to avoid unintended rounding from `double` monetary arithmetic.

Create **`AccountStatement.java`**:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

public class AccountStatement {

    record Entry(String description, BigDecimal amount) {}
    record Snapshot(String description, BigDecimal balance) {}

    public static void main(String[] args) {
        BigDecimal opening = new BigDecimal("100.00");

        List<Entry> entries = List.of(
                new Entry("Credit", new BigDecimal("200.00")),
                new Entry("Debit A", new BigDecimal("-35.50")),
                new Entry("Debit B", new BigDecimal("-19.25"))
        );

        List<Snapshot> history = entries.stream()
                .gather(Gatherers.scan(
                        () -> new Snapshot("Opening", opening),
                        (previous, entry) -> new Snapshot(
                                entry.description(),
                                previous.balance().add(entry.amount()))))
                .toList();

        BigDecimal closing = entries.stream()
                .gather(Gatherers.fold(
                        () -> opening,
                        (balance, entry) -> balance.add(entry.amount())))
                .findFirst()
                .orElseThrow();

        history.forEach(System.out::println);
        System.out.println("Closing balance: " + closing);
    }
}
~~~

Compile and run with JDK 24+:

~~~shell
javac AccountStatement.java
java AccountStatement
~~~

Output:

~~~text
Snapshot[description=Credit, balance=300.00]
Snapshot[description=Debit A, balance=264.50]
Snapshot[description=Debit B, balance=245.25]
Closing balance: 245.25
~~~

### Why Use `record` as State?

- `Entry` holds input transaction details; positive `amount` means credit, negative means debit.
- `Snapshot` is a **fresh, structurally immutable value** per step. `BigDecimal` is also immutable.
- `scan` never mutates previously emitted snapshots, so `history` preserves **exact historical balances**.
- `fold` only needs a single current `BigDecimal`, avoiding snapshot creation or retaining full history.

The opening balance `100.00` is **not** a separate output snapshot: `scan` only emits balances after processing each `Entry`. If a UI must also display the opening balance, render that row separately or explicitly construct a pipeline with a leading item.

### Why Use Two Streams?

A Stream **can only be traversed once**. `entries.stream()` is called twice to create **two separate pipelines** from the same `List`. Never hold one `Stream<Entry> stream` variable and call two terminal operations on the same Stream instance, as the second call typically throws `IllegalStateException`.

### Business Extension Exercise

Add a `-300.00` debit entry and use `history.stream().anyMatch(s -> s.balance().signum() < 0)` to detect whether the balance ever went negative. Real-world systems also need policies for duplicate transactions, out-of-order records, currencies, rounding rules, and overdraft handling.

## 6. Changing Types: From Input Elements to Accumulated State

Both `scan` and `fold` allow `T` and `R` to differ. Suppose the input Stream contains `String`s and the state you want to track is the **total number of characters read so far**:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class TextLengths {
    public static void main(String[] args) {
        List<Integer> lengths = Stream.of("Java", "24", "Stream")
                .gather(Gatherers.scan(
                        () -> 0,
                        (total, word) -> Math.addExact(total, word.length())))
                .toList();

        System.out.println(lengths);
    }
}
~~~

Output:

~~~text
[4, 6, 12]
~~~

In this snippet:

- `T = String` because the source produces `Stream<String>`.
- `R = Integer` because the seed returns `0` and the accumulator returns `Integer`.
- The program sums length by **UTF-16 code units** via `String.length()`; if Unicode code point counting is required, use `word.codePointCount(0, word.length())`.

If only a single final count is needed, replace `scan` with `fold`, and use `findFirst().orElseThrow()` instead of `toList()`. This is a common transformation when switching from a progress report to a summary report.

## 7. Composing Gatherers: Accumulating and Formatting Together

Because `scan` emits a new Stream, you can chain `map`, `filter`, or another gatherer. For example, formatting running totals into display strings:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ProgressiveReport {
    public static void main(String[] args) {
        List<String> messages = Stream.of(3, 1, 4)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .map(total -> "Current total: " + total)
                .toList();

        System.out.println(messages);
    }
}
~~~

Output:

~~~text
[Current total: 3, Current total: 4, Current total: 8]
~~~

You can compose **`scan` then `fold`** when intermediate results need to be combined into one overall output:

~~~java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposeGatherers {
    public static void main(String[] args) {
        Gatherer<Integer, ?, Integer> running =
                Gatherers.scan(() -> 0, Integer::sum);

        Gatherer<Integer, ?, String> formatAll =
                Gatherers.fold(
                        () -> "",
                        (text, total) -> text.isEmpty()
                                ? Integer.toString(total)
                                : text + "," + total);

        String report = Stream.of(2, 3, 4)
                .gather(running.andThen(formatAll))
                .findFirst()
                .orElseThrow();

        System.out.println(report);
    }
}
~~~

Output:

~~~text
2,5,9
~~~

`running` emits `2`, `5`, `9`. `formatAll` concatenates those values sequentially and emits only the final result. Calling `running.andThen(formatAll)` packages the transformation chain; semantically, you can also write:

~~~java
Stream.of(2, 3, 4)
        .gather(running)
        .gather(formatAll)
        .findFirst();
~~~

**Performance warning:** Repeatedly concatenating `String`s with `+` inside an accumulation loop reallocates intermediate strings many times. The example above is kept short to illustrate `andThen`. For large datasets, if you only need to join into one final string, `Collectors.joining(",")` is usually cleaner and more efficient.

## 8. Distinguishing `scan`, `fold`, `reduce`, and `collect`

These four mechanisms all involve accumulation, but serve different goals.

| Mechanism | Operation Kind | Output | Preferred Use Case |
|---|---|---|---|
| `scan` | Intermediate gatherer | Stream of results after each step | Running totals, balance history, prefix statistics |
| `fold` | Intermediate gatherer | Stream holding one final accumulated result | Order-dependent summary, type-changing result, continuing pipeline |
| `reduce` | Terminal reduction | One value or `Optional` | Sums, max, min, associative operations, often parallelizable |
| `collect` | Terminal mutable reduction | Container or aggregated value | `List`, `Map`, `groupingBy`, `joining`, statistics |

Comparing three expressions on the same data:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class CompareResults {
    public static void main(String[] args) {
        List<Integer> data = List.of(2, 3, 4);

        var running = data.stream()
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();                         // [2, 5, 9]

        int folded = data.stream()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .findFirst().orElseThrow();         // 9

        int reduced = data.stream()
                .reduce(0, Integer::sum);          // 9

        System.out.println(running);
        System.out.println(folded);
        System.out.println(reduced);
    }
}
~~~

When **simply summing integers**, `reduce(0, Integer::sum)` is simpler and more appropriate than `fold`. `fold` pays off when you need accumulation into a **different type from the input**, an **order-dependent** transformation without an easy combiner, or an **intermediate** step to chain further pipeline stages.

Do not mechanically convert every `reduce` into `fold`: `reduce`/`collect` have splitting and combining mechanisms suitable for parallel execution when algebraic laws hold; `scan` and `fold` accumulate in order and carry their own constraints.

## 9. Correctness: Points You Must Verify

### 9.1. When Is the Seed Emitted?

~~~text
Input:  []
Seed:    100

scan:    []
fold:    [100]

Input:  [5]
Seed:    100

scan:    [105]
fold:    [105]

Input:  [5, -2, 7]
Seed:    100

scan:    [105, 103, 110]
fold:    [110]
~~~

Use a `Supplier` to create the seed rather than a shared mutable state object across pipelines. Each independent execution needs its own state if accumulation mutates it.

### 9.2. Mutable State Easily Produces Corrupted Snapshots

**Anti-pattern to avoid** if you need independent history entries:

~~~java
// Intentionally demonstrates an aliasing bug; DO NOT use for real history.
var history = java.util.stream.Stream.of(2, 3, 4)
        .gather(Gatherers.scan(
                () -> new long[1],
                (box, value) -> {
                    box[0] += value;
                    return box;
                }))
        .toList();
~~~

All elements in `history` may reference the **same `long[1]` array mutated repeatedly**. Inspecting earlier entries afterward reveals they no longer reflect the state at the moment of emission. This is a classic aliasing bug.

For reliable history, **create a new state** at each step or return an immutable copy:

~~~java
var safeHistory = java.util.stream.Stream.of(2, 3, 4)
        .gather(Gatherers.scan(
                () -> 0L,
                (total, value) -> Math.addExact(total, value)))
        .toList();  // [2, 5, 9]
~~~

Using `record`/`BigDecimal` as in the cash-flow example also keeps snapshots independent.

### 9.3. Input Order Is Part of the Result

With input `[5, -2, 7]`, summing `scan` produces `[5, 3, 10]`; reordering to `[-2, 7, 5]` produces `[-2, 5, 10]`. The final sum matches, but the **trajectory** differs.

Therefore:

- Use a source with a clear **encounter order** such as `List` when sequential history matters.
- Do not use `unordered()` or inherently unordered sources when business logic depends on sequence.
- If transactions arrive from distributed sources, sort by a valid business key before calling `scan`; equal timestamps need a tie-breaker to avoid nondeterministic results.

### 9.4. `parallel()` Does Not Automatically Speed Up `scan`/`fold`

`Gatherers.scan` and `Gatherers.fold` are **order-dependent** accumulations that inherently operate sequentially; they do not expose a combiner mechanism for splitting the same accumulation easily. Calling `stream.parallel()` before `gather(...)` does not turn either operation into an effective parallel prefix scan/fold.

To optimize:

- If you only need a final sum using an associative addition, prefer `mapToLong(...).sum()` or `reduce(...)`.
- For historical lists requiring strict ordering, evaluate the pipeline sequentially before optimizing.
- When processing millions of records, measure **throughput**, **memory allocation**, and **boxing overhead** with proper benchmarks rather than assuming a newer API is always faster.
- `gather` here operates on **`Stream<T>`**; to consume primitive integers from `IntStream`, converting to a reference stream (e.g., `boxed()`) may incur boxing overhead.

### 9.5. Watch Out for Overflow, Nulls, and Monetary Values

- `Integer::sum` and `Long::sum` wrap silently on overflow. If data can exceed integer ranges, use `Math.addExact` to **throw `ArithmeticException`** or switch to `BigInteger`.
- For monetary math, `BigDecimal` with explicit rounding/unit rules is usually more appropriate than `double`.
- Avoid returning `null` from accumulation functions. `null` values can break terminal operations such as `findFirst()` or trigger `NullPointerException` downstream.
- Do not rely on side effects like mutating a global variable inside a lambda to “store the total”: it complicates state testing and breaks when pipelines change.

## 10. Quick Check Table and Common Pitfalls

Small verification table:

| Input | Seed | Scan | Fold |
|---|---:|---|---|
| `[]` | `0` | `[]` | `[0]` |
| `[4]` | `0` | `[4]` | `[4]` |
| `[4, 3]` | `0` | `[4, 7]` | `[7]` |
| `[4, -6, 10]` | `0` | `[4, -2, 8]` | `[8]` |
| `[4, 3]` | `100` | `[104, 107]` | `[107]` |

| Symptom | Cause | Resolution |
|---|---|---|
| `cannot find symbol: Gatherers` | JDK older than 24 or wrong `JAVA_HOME`/`PATH` | Check `java --version`, `javac --version`, and switch to JDK 24+ for the examples. |
| `cannot find symbol: method gather(...)` | `Stream.gather` absent on active JDK, or operating on `IntStream` | Switch to JDK 24+, use `IntStream.boxed()` when a reference stream is needed. |
| Extra seed appears at start of `scan` output | Manually prepended seed to source or output | `scan` itself does not emit the initial seed as an output. |
| Only one result appears after `fold` | Expected by design | Use `scan` if intermediate results are needed. |
| `findFirst()` does not return first balance as expected | `fold` emits **only after accumulation finishes** | Use `scan` and `findFirst()` if you truly want the first prefix, or use `fold` for the final value. |
| History entries all turn into the final total | Emitted the same mutable reference repeatedly | Create immutable snapshots or copies at each step. |
| Results vary across runs | Nondeterministic source order, side effects, or changing inputs | Guarantee encounter order, avoid shared state, validate data sources. |
| `IllegalStateException: stream has already been operated upon or closed` | Reused the same `Stream` for multiple terminal operations | Create a new Stream from the collection or use `Supplier<Stream<T>>` if truly needed. |
| Total becomes unexpectedly negative or wildly wrong | Integer overflow | Use `Math.addExact` or a numeric type with sufficient range. |

### What If You Don't Have JDK 24+?

If a project is still on an older JDK and hasn't upgraded yet, common approaches remain loops for running totals or `reduce`/`collect` for final totals. Example compatible across many JDKs:

~~~java
import java.util.ArrayList;
import java.util.List;

public class RunningTotalWithoutGatherers {
    public static void main(String[] args) {
        List<Integer> input = List.of(5, -2, 7, 1);
        List<Integer> history = new ArrayList<>();

        int total = 0;
        for (int change : input) {
            total = Math.addExact(total, change);
            history.add(total);
        }

        System.out.println(history); // [5, 3, 10, 11]
    }
}
~~~

This is a **compatibility fallback**, not a recommendation to avoid Gatherers when JDK 24+ is available. Which approach to choose depends on the JDK baseline your project supports, pipeline intent, and testability.

## 11. Practice Exercises

1. **Running total with non-zero seed:** Apply `scan(() -> 100, Integer::sum)` to `[1, 2, 3]`. Predict `[101, 103, 106]` and verify.
2. **Running product:** Write `scan(() -> 1L, (product, x) -> Math.multiplyExact(product, x))` with `Long` data. Distinguish step 1's output from the final output.
3. **Negative balance detection:** Create a `List<Integer>` of credits and debits, use `scan` to compute all balances, then use `anyMatch(x -> x < 0)` to detect if it ever went negative.
4. **Period-end summary:** Use `fold` with `record Statistics(long count, long sum)` to compute count and sum in a **single pass**. Choose `Statistics(0, 0)` when the stream is empty.
5. **Empty case verification:** On `Stream.<Integer>empty()`, explain why `scan` gives `[]` while `fold` gives `[seed]`.
6. **Pipeline composition:** Use `scan` on `[2, 3, 4]` and then `fold` into the string `"2,5,9"` using `andThen`.
7. **Preventing mutable bugs:** Spot the bug in the `new long[1]` example in Section 9.2 and replace it with a `record` or immutable type.
8. **Tool comparison:** When the sole goal is summing `1..1_000_000`, explain why `IntStream.rangeClosed(...).asLongStream().sum()` is usually much better than `scan(...).toList()`.

**Completion criteria:** You can independently write two programs for the same data source — one returning **every accumulated state**, one returning the **final result** — and explain precisely when elements are emitted, the empty-stream case, ordering behavior, and mutable-state risks.

## 12. Official References

1. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — standardization process and API goals in JDK 24.
2. Oracle, [`Gatherers` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — specification of `scan`, `fold`, seeds, functional signatures, and outputs.
3. Oracle, [`Stream.gather(Gatherer)` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — Stream intermediate operation.
4. Oracle, [`Gatherer` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — principles for state handling, combiners, and sequential/parallel execution.
5. Oracle, [`Gatherers` (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html) — confirms continued API support on subsequent JDKs.
6. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — JEP 485 listed under released library enhancements.

> **Reading docs by final status:** Some older Oracle tutorial pages for Stream Gatherers under JDK 24 Core Libraries still keep “preview” notes from the experimental phase. To determine the **actual status in the JDK 24 release**, prioritize **JEP 485**, **release notes**, and the **Java SE 24 API**: `Gatherers`/`Stream.gather` are standardized and **require no preview flag**.
