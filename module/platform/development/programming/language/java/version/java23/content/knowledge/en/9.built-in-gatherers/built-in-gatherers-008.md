# Generating Accumulated Values with `Gatherers.scan`

`Gatherers.scan()` produces a sequence of accumulated results for each element of a Stream. For each input element, the scanner function takes the current accumulated value and the new element, computes the next value, and emits that value down the remaining steps of the pipeline. The output therefore contains all *prefixes* of the accumulation, rather than only the final result.

For example, given input `1, 2, 3, 4, 5` and initial value `0`, addition produces `1, 3, 6, 10, 15`. This is a concise way to represent running totals, balances after each transaction, cumulative scores over time, or other accumulated states.

## Status and Versions

Stream Gatherers went through preview releases before becoming a stable API:

| Java Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 461 — Stream Gatherers | First preview |
| Java 23 | JEP 473 — Stream Gatherers | Second preview |
| Java 24 | JEP 485 — Stream Gatherers | Official, no longer preview |
| Java 25, 26, and 27 | — | Stable API inherited from Java 24 |

`Gatherers` and `Stream.gather()` belong to the `java.base` module, package `java.util.stream`; the `Gatherers` API has been available since Java 24. Therefore, code using `Gatherers.scan()` requires JDK 24 or later. On JDK 24+, `--enable-preview` is not needed for Stream Gatherers. Java 23 only had the preview version; do not use JDK 23 preview flags for modern projects now that the API is finalized.

## What Is `scan()`?

`scan()` is a built-in gatherer that performs a *prefix scan*. It accepts an initial value and a combining function. After each input element, the combining function is invoked with the current accumulated state and that element; the returned result becomes the new state and is emitted downstream.

API signature:

```java
public static <T, R> Gatherer<T, ?, R> scan(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> scanner)
```

Type meanings:

- `T`: type of the input elements.
- `R`: type of the accumulated state and also the output element type.
- `Supplier<R> initial`: provides the initial state for a gatherer execution.
- `BiFunction<? super R, ? super T, ? extends R> scanner`: takes the current state and the next input element, and returns the new state.

Both `initial` and `scanner` must be non-`null`; if `null` is passed, the method throws `NullPointerException`.

`T` and `R` do not need to be the same. For example, a Stream of `Integer` can use `scan()` to produce `String` prefixes, or a Stream of `Transaction` can produce `BigDecimal` balances.

## How `scan()` Produces Each Value

Suppose the input is `[1, 2, 3, 4, 5]`, the initial value is `0`, and the scanner is addition:

```java
Gatherers.scan(() -> 0, Integer::sum)
```

Accumulation process:

| Step | Previous State | New Element | Emitted Result |
|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 |
| 2 | 1 | 2 | 3 |
| 3 | 3 | 3 | 6 |
| 4 | 6 | 4 | 10 |
| 5 | 10 | 5 | 15 |

The result is `[1, 3, 6, 10, 15]`. This can be described generally as:

\[
r_0 = initial()
\]
\[
r_i = scanner(r_{i-1}, t_i), \quad i = 1, 2, \ldots, n
\]

The emitted values are `r1` through `rn` in encounter order. For a full execution, each input element produces one output element. `r0` is only the initial state, not a separate output element; if downstream short-circuits, the Stream may only request a subset of the input.

## Basic Example: Running Total

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotal {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals);
    }
}
```

Output:

```text
[1, 3, 6, 10, 15]
```

Here `Stream.gather()` is a stateful intermediate operation: it returns a new Stream so you can continue chaining `map()`, `filter()`, or a terminal operation like `toList()`. `scan()` does not consume all data at pipeline declaration time; the Stream remains lazy and starts processing when the terminal operation is called.

## Practical Example: Account Balance After Each Transaction

Suppose each transaction has a positive amount for deposits and a negative amount for withdrawals. We want to produce a list of balances after each transaction, starting from an opening balance.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

record Transaction(String reference, BigDecimal amount) { }

public class RunningBalance {
    public static void main(String[] args) {
        BigDecimal openingBalance = new BigDecimal("100.00");

        List<Transaction> transactions = List.of(
                new Transaction("deposit-01", new BigDecimal("20.00")),
                new Transaction("withdraw-02", new BigDecimal("-15.00")),
                new Transaction("deposit-03", new BigDecimal("7.00"))
        );

        List<BigDecimal> balances = transactions.stream()
                .gather(Gatherers.scan(
                        () -> openingBalance,
                        (currentBalance, transaction) ->
                                currentBalance.add(transaction.amount())
                ))
                .toList();

        System.out.println(balances);
    }
}
```

Output:

```text
[120.00, 105.00, 112.00]
```

`BigDecimal` is immutable, so each `add()` returns a new value without mutating the previous balance. This is a convenient accumulator type for monetary examples. In real-world applications, clearly define scale, rounding rules, and transaction data validation at business boundaries.

If you also need to include the opening balance in the result list, add it explicitly:

```java
import java.util.stream.Stream;

List<BigDecimal> balancesIncludingOpening = Stream.concat(
        Stream.of(openingBalance),
        transactions.stream().gather(Gatherers.scan(
                () -> openingBalance,
                (balance, transaction) -> balance.add(transaction.amount())
        ))
).toList();
```

The list then starts with `100.00`, followed by `120.00`, `105.00`, and `112.00`.

## Using an Accumulator with a Different Type from the Input

`scan()` does not only add numbers. The following example converts digits into prefix strings:

```java
List<String> prefixes = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.scan(
                () -> "",
                (text, digit) -> text + digit
        ))
        .toList();
```

Output:

```text
[1, 12, 123, 1234, 12345]
```

The input has type `Integer`, while the accumulator and output have type `String`. This usage is helpful when turning an event sequence into descriptive states, generating incremental identifiers, or assembling data step by step.

## Distinguishing `scan()`, `fold()`, and `reduce()`

These three approaches can use the same addition function, but the output shapes differ:

| Approach | Operation Type | Result with `[1, 2, 3, 4]` and Initial `0` |
|---|---|---|
| `Gatherers.scan(() -> 0, Integer::sum)` | Intermediate gatherer | `[1, 3, 6, 10]` |
| `Gatherers.fold(() -> 0, Integer::sum)` | Gatherer that accumulates and emits only the final result | One element `10` in the result Stream |
| `Stream.reduce(0, Integer::sum)` | Terminal reduction | Value `10` |

Choose `scan()` when all intermediate states are needed. Choose `reduce()` when only one final value is needed and the reduction satisfies Stream associativity rules. `fold()` is a gatherer option that allows ordered accumulation emitting a single result; it does not replace `scan()` when individual prefixes are needed.

One easily overlooked difference is that `scan()` does not emit the initial value. With an empty Stream, there are no input elements for the scanner to run on, so the result of `scan()` is also an empty Stream. If business logic needs to display the initial state, add it as a separate element, as in the balance example above.

## Combining `scan()` with Other Stream Operations

Because `scan()` returns a Stream, additional operations can be chained to filter or transform the accumulated values.

### Filtering After Accumulating

```java
List<Integer> milestones = Stream.of(2, -1, 3, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .filter(total -> total >= 3)
        .toList();
```

The prefixes are `[2, 1, 4, 8]`; the filtered result is `[4, 8]`. Here the `filter()` condition inspects the running total after each element, not the individual input elements themselves.

### Filtering Input Before Accumulating

```java
List<Integer> positiveTotals = Stream.of(2, -1, 3, 4)
        .filter(value -> value > 0)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
```

The `-1` element is removed before the scanner runs; the result is `[2, 5, 9]`. The order of `filter()` and `gather()` therefore changes the business meaning:

- `filter().gather(scan())`: accumulates only elements passing the condition.
- `gather(scan()).filter()`: accumulates all elements, then filters the generated states.

## Important Note on Mutable Accumulator Objects

The scanner can return the same mutable object after modifying it, but the elements emitted downstream are references to that object. If `toList()` stores multiple references to the same object, the list may contain multiple elements all pointing to the final state instead of independent snapshots.

Error-prone example:

```java
List<List<Integer>> prefixes = Stream.of(1, 2, 3)
        .gather(Gatherers.scan(
                () -> new java.util.ArrayList<Integer>(),
                (current, value) -> {
                    current.add(value);
                    return current;
                }
        ))
        .toList();
```

Each time, the scanner returns the exact same mutated `ArrayList`. The elements in `prefixes` can therefore all reference the same list; once processing finishes, they all show `[1, 2, 3]`, rather than three snapshots `[1]`, `[1, 2]`, `[1, 2, 3]`.

If you need to store snapshots, create a new accumulator at each step and emit a value that is not mutated in later steps:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> prefixes = Stream.of(1, 2, 3)
        .gather(Gatherers.scan(
                () -> List.<Integer>of(),
                (current, value) -> {
                    var next = new ArrayList<>(current);
                    next.add(value);
                    return List.copyOf(next);
                }
        ))
        .toList();
```

The result is `[[1], [1, 2], [1, 2, 3]]`. This example prioritizes immutable snapshots to illustrate correctness; copying the entire prefix at every step can incur quadratic total time and memory overhead for large datasets. For large data, consider emitting only immutable aggregate values, or designing a downstream step that consumes each snapshot immediately without retaining the full history.

The `Supplier` must also create a fresh state for each execution. Avoid returning a shared mutable singleton from the supplier, as that can leak state across pipeline runs.

## Ordering and Parallel Execution Capability

A prefix scan depends on the result of the previous element. `Gatherers.scan()` is implemented as a sequential gatherer (`Gatherer.ofSequential`); it has no combiner to merge prefix states from multiple partitions. Therefore, do not expect adding `.parallel()` to make the `scan()` step itself run in parallel.

```java
List<Integer> totals = Stream.of(1, 2, 3, 4, 5)
        .parallel()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
```

The code snippet is still valid, but the `scan` gatherer itself is sequential. Other steps in the pipeline may execute in parallel according to Stream rules, but `scan()` should not be viewed as a parallel prefix-sum operation.

If the source has encounter order, such as `List.stream()`, prefixes are computed in that order. Avoid calling `unordered()` before `scan()` if the output must reflect business order. If only the final sum is needed, `mapToInt(...).sum()` or `reduce()` may be more appropriate and can leverage parallel reduction when the combining operation qualifies.

## When Should `scan()` Be Used?

| Need | Suitable Usage |
|---|---|
| Cumulative revenue after each transaction | `scan()` with `BigDecimal` accumulator |
| Account balance after each change | `scan()` with opening balance |
| Cumulative score by turn | `scan()` with integer accumulator |
| Generating prefix strings or descriptive states per event | `scan()` with `String` or immutable record accumulator |
| Need only a sum or a single final result | `reduce()`, `sum()`, or `fold()` depending on the case |
| Average/median of a most recent window | Consider `Gatherers.windowSliding()` or a specialized gatherer; `scan()` accumulates from the start of the stream, not a sliding window |

## Compiling and Running

Examples in this guide use Stream Gatherers stabilized since Java 24. They can be compiled with JDK 24 or later:

```bash
javac --release 24 RunningTotal.java
java RunningTotal
```

No `--enable-preview` is required. If your project targets a higher compatibility level, replace `24` with the `--release` level matching the target JDK.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — finalizes the Gatherer API in Java 24.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — signatures and behavior of `scan()`, `fold()`, and other built-in gatherers.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — model of initializer, integrator, combiner, finisher, and sequential prefix scan example.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `Stream.gather()` as a stateful intermediate operation.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in Java 23.
