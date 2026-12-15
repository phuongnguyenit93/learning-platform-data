# Built-in Gatherers

## Accumulating Results with `Gatherers.fold`

`Gatherers.fold` is a built-in gatherer in Java Streams used to read elements in order and accumulate them into a single final result. This API has been stable since **Java 24** under [JEP 485](https://openjdk.org/jeps/485), so it can be used on JDK 24 and later without enabling preview. Java 27 continues to provide this API in `java.util.stream.Gatherers`.

`fold` is suitable for many-to-one transformations when the calculation depends on order or when there is no way to combine two independent partial states. It returns a `Gatherer`, so it is placed in a pipeline using `Stream.gather(...)`; a terminal operation such as `findFirst()` or `toList()` triggers processing.

### API and How It Works

API signature in Java SE 27:

```java
public static <T, R> Gatherer<T, ?, R> fold(
    Supplier<R> initial,
    BiFunction<? super R, ? super T, ? extends R> folder
)
```

The two parameters have distinct roles:

- `initial`: `Supplier` that creates the initial value for the accumulation. This value is also emitted as the result if the input stream is empty.
- `folder`: `BiFunction` that takes the current accumulated state (`R`) and the next input element (`T`), and returns the new state (`R`).

Conceptually, processing an ordered stream works as follows:

1. Call `initial` to obtain the initial state.
2. Read each element in encounter order.
3. For each element, call `folder` with the current state and that element; use the returned value as the state for the next step.
4. When upstream finishes, emit the final state as a single downstream element.

Therefore, if no exception occurs, `fold` produces only one aggregated result. For an empty stream, that result is the value provided by `initial`. If `initial` or `folder` is `null`, the API throws `NullPointerException`.

### Example: Applying a Sequence of Commands in Strict Order

Suppose a stream of commands modifies a balance: add 10, multiply by 2, then subtract 3. Each command operates on the result of the previous one, so you cannot arbitrarily split the command sequence into independent groups and sum the group results.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

record Command(String operation, BigDecimal amount) { }

public class FoldExample {
    public static void main(String[] args) {
        List<Command> commands = List.of(
            new Command("ADD", new BigDecimal("10")),
            new Command("MULTIPLY", new BigDecimal("2")),
            new Command("SUBTRACT", new BigDecimal("3"))
        );

        BigDecimal result = commands.stream()
            .gather(Gatherers.fold(
                () -> BigDecimal.ZERO,
                (current, command) -> switch (command.operation()) {
                    case "ADD" -> current.add(command.amount());
                    case "MULTIPLY" -> current.multiply(command.amount());
                    case "SUBTRACT" -> current.subtract(command.amount());
                    default -> throw new IllegalArgumentException(
                        "Unknown operation: " + command.operation()
                    );
                }
            ))
            .findFirst()
            .orElseThrow();

        System.out.println(result);
    }
}
```

Output:

```text
17
```

The accumulation steps are `0 + 10 = 10`, `10 × 2 = 20`, and then `20 - 3 = 17`. `folder` receives the current result and the next command; it does not process commands independently.

In this example, `BigDecimal` is immutable, so the supplier can return `BigDecimal.ZERO`. If the state is a mutable object such as `StringBuilder`, create a new object in the supplier each time it is called, for example `StringBuilder::new`; do not return a shared mutable accumulator across runs.

### Result When the Stream Is Empty

`initial` serves both as the starting state and as the result when there are no elements for `folder` to process. Thus, `fold` still emits one result for an empty stream:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

String result = Stream.<String>empty()
    .gather(Gatherers.fold(
        () -> "no items",
        (summary, item) -> summary + ", " + item
    ))
    .findFirst()
    .orElseThrow();

System.out.println(result); // no items
```

`findFirst()` returns a populated `Optional` because the gatherer emits the initial value. This is an important point to remember when using `fold` to produce an aggregated result for inputs that may be empty.

### Distinguishing `fold` from `reduce`, `scan`, and `collect`

These APIs all accumulate or aggregate data, but serve different purposes:

| API | Result | When to Use |
|---|---|---|
| `Gatherers.fold` | One result after upstream ends; initial value is emitted if input is empty | Ordered accumulation, dependent on prior state, or lacking a suitable combiner |
| `Stream.reduce` | One aggregated value | Reduction whose accumulator is associative and has a suitable identity; can run in parallel |
| `Gatherers.scan` | One result after each element, i.e., prefix values | Need to observe accumulation progress rather than only the final result |
| `Stream.collect` | A container or mutable reduction result | Collecting elements into a `List`, `Map`, `Set`, or other data structure |

For example, summing integers should use `reduce` or `mapToInt(...).sum()`:

```java
import java.util.List;

int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);
```

If you need the running totals `2`, `5`, `10`, you can use `scan`:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> runningTotals = List.of(2, 3, 5).stream()
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList();

// [2, 5, 10]
```

`fold` emits only `10` for the same input sequence. You should not use `fold` merely to replace a `sum`, `reduce`, or `collect` that already expresses intent clearly and can leverage parallel processing.

### Ordering and Parallel Processing Capability

The Java SE 27 Javadoc describes `fold` as an *ordered* transformation intended for cases where a combiner cannot be implemented or the fold inherently depends on order. This gatherer does not provide a combiner, so the fold operation cannot split state into partitions and combine them in parallel.

This has several implications:

- Preserve encounter order if the result depends on order. Sources such as `List.stream()` and `Stream.of(...)` have a defined order; do not call `unordered()` before `fold` if order matters.
- Calling `.parallel()` on the stream does not turn a fold into a parallel reduction. Choose `reduce` or a gatherer with a combiner if the operation can genuinely be split and combined safely.
- `fold` only emits a result after reading all of upstream. Therefore, it cannot complete on an infinite stream; if step-by-step results are needed, consider `scan`.
- Computation in `folder` occurs in input order. Avoid relying on external side effects; represent necessary state in the accumulated value.

### Building and Composing Pipelines

`fold` is an intermediate operation, not a terminal operation. Filtering or transformation steps can be placed before it:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

String names = Stream.of("An", "", "Bình", "Chi")
    .filter(name -> !name.isBlank())
    .gather(Gatherers.fold(
        StringBuilder::new,
        (result, name) -> {
            if (result.length() > 0) result.append(", ");
            return result.append(name);
        }
    ))
    .map(StringBuilder::toString)
    .findFirst()
    .orElseThrow();

System.out.println(names); // An, Bình, Chi
```

Gatherers can be composed using `andThen`, or by calling `gather` multiple times sequentially. Choose the more readable representation and ensure the output type of the preceding gatherer is compatible with the input type of the following gatherer.

### History and Current Status

| JDK | JEP | Status |
|---|---|---|
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview of Stream Gatherers. |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview; `Gatherers.fold` remained in the preview API. |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | Stream Gatherers finalized; `Gatherers.fold` became a stable API (`Since: 24`). |
| Java 25–27 | Java SE API | Continues as a stable API in `java.util.stream`; no preview flags required. |

In current development, use the stable API from Java 24 and later. Java 22–23 guides may mention preview flags; that is historical context, not configuration to apply for JDK 24–27.

### Compiling and Running

On JDK 24 and later, the `FoldExample.java` example can be compiled and run without enabling preview:

```bash
javac --release 24 FoldExample.java
java FoldExample
```

If the project uses JDK 27, replace `24` with `27` to target that version. `Gatherers.fold` belongs to the `java.base` module, so no additional module declarations are needed.

### Usage Recommendations

- Use `fold` when each subsequent element must be interpreted based on accumulated state and only the final result is needed.
- Choose a meaningful initial value even for the empty-input case; if you do not want to emit a default result, handle the empty case explicitly at the business layer.
- For a mutable accumulator, the supplier must create a fresh state, never sharing a mutable object across pipeline evaluations.
- Preserve encounter order and avoid external side effects in `folder`.
- Use `reduce` for parallelizable associative reductions, `scan` for step-by-step results, and `collect` for collecting into containers.

### References

- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
