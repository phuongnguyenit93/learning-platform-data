# Gatherers.scan for Producing Cumulative Results Step by Step

`Gatherers.scan` creates an accumulating pipeline: for each input element, it combines that element with the previous accumulated state and emits the new state. The result is a sequence of *prefix results*, rather than only a single final result.

For example, given the sequence `1, 2, 3, 4` and addition, `scan` produces `1, 3, 6, 10`. This feature is useful when you need to compute balances after each transaction, running totals, cumulative counts, or progress states across a sequence of events.

Stream Gatherers was introduced as a preview feature in Java 22 and became an official API starting in JDK 24 under JEP 485. The examples in this lesson use the finalized API in `java.util.stream`, requiring no preview flags on JDK 24 or later.

## 1. Syntax and How It Works

The method has the form:

```java
Gatherers.scan(Supplier<R> initial, BiFunction<? super R, ? super T, ? extends R> scanner)
```

Where:

- `initial` provides the initial accumulated state of type `R`.
- `scanner` takes the previous accumulated state and an input element of type `T`, then returns the new state of type `R`.
- Each new state is emitted as an element of the resulting stream.

`scan` is an intermediate gatherer used with `Stream.gather(...)`. It does not emit the initial value; the first emitted element is the result of applying `scanner` to the initial state and the first element of the stream.

## 2. Simple Example: Running Total

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotal {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(1, 2, 3, 4)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals);
    }
}
```

Result:

```text
[1, 3, 6, 10]
```

The accumulation proceeds as follows:

| Input Element | Previous State | Calculation | Emitted Result |
| ---: | ---: | --- | ---: |
| `1` | `0` | `0 + 1` | `1` |
| `2` | `1` | `1 + 2` | `3` |
| `3` | `3` | `3 + 3` | `6` |
| `4` | `6` | `6 + 4` | `10` |

The value `0` serves only as the seed for the first calculation and does not appear in the result list. If the input stream is empty, no accumulated states are emitted, so the result is also empty.

## 3. Accumulated State with a Different Type from Input Elements

The input element type `T` does not have to match the accumulated state type `R`. For example, the input can be payments, while the output after each element is the transaction count and total amount received.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

record Payment(String description, long amountInCents) {}
record Balance(int paymentCount, long totalInCents) {}

public class PaymentSummary {
    public static void main(String[] args) {
        List<Payment> payments = List.of(
                new Payment("Order A", 125_00),
                new Payment("Order B", 80_00),
                new Payment("Order C", 45_00)
        );

        List<Balance> history = payments.stream()
                .gather(Gatherers.scan(
                        () -> new Balance(0, 0),
                        (balance, payment) -> new Balance(
                                balance.paymentCount() + 1,
                                balance.totalInCents() + payment.amountInCents()
                        )
                ))
                .toList();

        history.forEach(System.out::println);
    }
}
```

Result:

```text
Balance[paymentCount=1, totalInCents=12500]
Balance[paymentCount=2, totalInCents=20500]
Balance[paymentCount=3, totalInCents=25000]
```

Here, each input element is a `Payment`, yet `scan` emits a `Balance`. The initial state is `Balance(0, 0)`; after each payment, the scanner creates a new `Balance` holding the updated transaction count and total amount.

## 4. Role of the Supplier and State Lifecycle

The first parameter is a `Supplier<R>`, not a pre-created state object. The supplier provides the initial state when the gatherer is initialized for a stream execution. Therefore, if the state is a mutable object, create a new object inside the supplier rather than sharing an external instance. For example, `ArrayList<String>::new` creates a fresh list each time the supplier is invoked.

However, returning the same mutable object after each update can cause every element in the result to reference the same object that has been mutated multiple times. When collecting states for later use, prefer immutable states or create a new snapshot at each step.

The example below creates a new list at each step:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<String>> history = Stream.of("A", "B", "C")
        .gather(Gatherers.scan(
                () -> List.<String>of(),
                (previous, current) -> {
                    List<String> next = new ArrayList<>(previous);
                    next.add(current);
                    return List.copyOf(next);
                }
        ))
        .toList();

System.out.println(history);
// [[A], [A, B], [A, B, C]]
```

This example illustrates independent snapshots, though each step must copy the previous list, so cost grows with data size. For large datasets, choose a more suitable state type, such as a record holding counters or totals rather than storing the entire history.

## 5. Using scan in a Stream Pipeline

Because `scan` is an intermediate gatherer, you can chain it with other Stream operations before or after `gather`.

For example, computing running totals and keeping only milestones greater than 100:

```java
List<Integer> milestones = Stream.of(30, 40, 50, 20)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .filter(total -> total > 100)
        .toList();

System.out.println(milestones); // [120, 140]
```

You can filter inputs before accumulating:

```java
List<Integer> totals = Stream.of(10, -5, 20, -3, 8)
        .filter(amount -> amount > 0)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(totals); // [10, 30, 38]
```

Operation placement matters. Placing `filter` before `scan` ensures filtered-out elements do not participate in state updates. Placing `filter` after `scan` includes every element in the state calculation, while some resulting states may be filtered out of the output stream.

## 6. Distinguishing scan from reduce

Both `scan` and `reduce` combine multiple elements using an accumulation operation, but they serve different purposes:

| Criterion | `Gatherers.scan` | `Stream.reduce` |
| --- | --- | --- |
| Operation kind | Intermediate via `gather` | Terminal stream operation |
| Result | A sequence of states after each element | A single final aggregated result |
| Can chain subsequent Stream operations? | Yes | No, because the pipeline has terminated |
| Use cases | Per-transaction balances, running totals, progress states | Sums, products, or a single combined value |

Example using the same addition operation:

```java
Stream<Integer> values = Stream.of(1, 2, 3, 4);

List<Integer> prefixes = values.gather(
        Gatherers.scan(() -> 0, Integer::sum)
).toList();
// [1, 3, 6, 10]

int total = Stream.of(1, 2, 3, 4)
        .reduce(0, Integer::sum);
// 10
```

Choose `scan` when intermediate states are part of the data you need to process. Choose `reduce` when you only need the final result.

## 7. Usage Notes

- **The seed is not emitted:** `scan(() -> 0, ...)` on input `[1, 2]` produces `[1, 3]`, not `[0, 1, 3]`. If you need to display the seed, you can prepend it explicitly with another pipeline step.
- **Supplier creates the initial state:** Do not use a supplier that returns a mutable instance shared across multiple executions.
- **Scanner takes the previous state and the current element:** Do not mix up the parameter order; the signature is `(state, element)`, not `(element, state)`.
- **Prefer immutable states:** A new state per step prevents previously emitted results from being unexpectedly mutated.
- **Encounter order:** Running totals or per-element balances depend on input order. For business-ordered data, preserve a source with encounter order and do not drop ordering before calling `scan`.
- **Not a universal replacement for reduce:** `scan` produces many intermediate results and can consume more memory if the entire history is collected.
- **Use the official API:** `Gatherers.scan` and `Stream.gather` are stable APIs starting in JDK 24. `--enable-preview` is not needed on JDK 24 or later.

## 8. When Should You Use Gatherers.scan?

Use `scan` when each processing step needs to know the state accumulated up to that point, for example:

- Calculating account balances after each transaction.
- Tracking cumulative revenue or order counts in event order.
- Counting elements processed up to each position.
- Building progressive states from an event sequence.
- Generating prefix values to continue filtering, mapping, or analyzing within the same pipeline.

If you only need a single final aggregated value, `reduce` is usually simpler. If you need to emit a result after every element, `Gatherers.scan` expresses the intent cleanly and lets you keep processing intermediate states with the Stream API.

## 9. References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — Stream Gatherers became an official feature in JDK 24.
- [Java SE 24 — Gatherers](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — API documentation for `Gatherers.scan` and built-in gatherers.
- [Java SE 24 — Stream.gather](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — how to insert a gatherer into a Stream pipeline.
- [Java SE 22 — JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — background on introducing Stream Gatherers in Java 22.
