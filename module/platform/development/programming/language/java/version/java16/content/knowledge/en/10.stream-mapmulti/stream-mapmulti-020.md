# Interaction with `limit()` and `findFirst()` When the Mapper Emits Multiple Elements

`Stream.mapMulti()` allows one input element to produce zero, one, or many output elements via a `Consumer`. When combined with `limit()` or `findFirst()`, it is important to distinguish the number of elements the pipeline keeps from the amount of work the mapper actually performs.

`limit()` and `findFirst()` can tell the pipeline to stop pulling more elements from the source once enough results are obtained. However, the `mapMulti()` callback receives neither a cancellation signal nor the number of elements downstream still needs. If the mapper is running a loop to emit multiple elements for the same input, that loop can still run to completion even though downstream has already received enough results. Therefore, keep the amount of work in each mapper invocation clearly bounded.

## 1. `mapMulti()` Emits Zero or Many Elements per Input

The generic signature of the method:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

For each element of type `T` in the source stream, the mapper is invoked once and receives:

- The current input element.
- A `Consumer<R>` to emit output elements.

The mapper can call `accept()` zero times, once, or multiple times. Emitted values become elements of the stream of type `R`.

Example splitting each string into tokens:

```java
import java.util.List;
import java.util.stream.Stream;

class TokenExample {
    static List<String> tokens() {
        return Stream.of("red,blue", "green")
            .<String>mapMulti((text, output) -> {
                for (String token : text.split(",")) {
                    if (!token.isBlank()) {
                        output.accept(token.trim());
                    }
                }
            })
            .toList();
    }
}
```

The result is `[red, blue, green]`. The first input emits two elements, and the second input emits one element. `mapMulti()` fits when the number of elements emitted per input is small and naturally bounded.

## 2. Placement of `limit()` Determines Whether Inputs or Outputs Are Limited

`limit(n)` limits only the number of elements passing through the position where it appears in the pipeline.

**Placing `limit()` after `mapMulti()`:** limits the number of output elements from the mapper.

```java
import java.util.List;
import java.util.stream.Stream;

class LimitAfterMapMulti {
    static List<Integer> firstFourOutputs() {
        return Stream.of(1, 2, 3)
            .<Integer>mapMulti((number, output) -> {
                output.accept(number * 10 + 1);
                output.accept(number * 10 + 2);
            })
            .limit(4)
            .toList();
    }
}
```

The result is `[11, 12, 21, 22]`: the pipeline keeps at most four elements after the mapper emits them.

**Placing `limit()` before `mapMulti()`:** limits the number of inputs fed into the mapper. Each input can still emit multiple outputs.

```java
import java.util.List;
import java.util.stream.Stream;

class LimitBeforeMapMulti {
    static List<Integer> outputsFromFirstTwoInputs() {
        return Stream.of(1, 2, 3, 4)
            .limit(2)
            .<Integer>mapMulti((number, output) -> {
                output.accept(number * 10 + 1);
                output.accept(number * 10 + 2);
            })
            .toList();
    }
}
```

The result is `[11, 12, 21, 22]`. Only the first two inputs are processed, yet they emit four outputs in total. Thus, `limit(2)` before `mapMulti()` does not mean the result list has at most two elements.

| Pipeline | What `limit(n)` bounds | Possible result |
| --- | --- | --- |
| `source.mapMulti(mapper).limit(n)` | Number of outputs after the mapper | At most `n` output elements |
| `source.limit(n).mapMulti(mapper)` | Number of inputs entering the mapper | Possibly more than `n` outputs |

## 3. `limit()` Stops Accepting Outputs but Does Not Interrupt an Active Callback

`limit()` is a short-circuiting intermediate operation. Once it has received the requested number of elements, the pipeline can stop requesting further inputs. However, the currently executing `mapMulti()` callback can still keep calling `Consumer.accept()` until the mapper returns.

The following example uses a counter to observe how many times the mapper attempts to emit outputs:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

class LimitWorkExample {
    public static void main(String[] args) {
        AtomicInteger emissionAttempts = new AtomicInteger();

        List<Integer> result = Stream.of(1, 2, 3)
            .<Integer>mapMulti((number, output) -> {
                for (int offset = 1; offset <= 2; offset++) {
                    emissionAttempts.incrementAndGet();
                    output.accept(number * 10 + offset);
                }
            })
            .limit(3)
            .toList();

        System.out.println(result); // [11, 12, 21]
        System.out.println(emissionAttempts.get()); // 4
    }
}
```

Explanation:

1. For input `1`, the mapper calls `accept()` twice: emitting `11` and `12`.
2. For input `2`, the mapper calls `accept()` two more times: emitting `21` and attempting to emit `22`.
3. `limit(3)` forwards only the first three outputs to the terminal operation; `22` is not included in the list.
4. Even though downstream already had three elements after `21`, the callback for input `2` still finishes its loop and performs the fourth `accept()` call.
5. After the callback returns, the pipeline no longer needs to request input `3`.

The counter in the example is solely for observing behavior. Do not rely on such side effects in business mappers; mappers should not interfere with shared state and should produce deterministic results from inputs.

Key point to remember: `limit(3)` bounds the size of the output list, but does not necessarily bound how many times the mapper calls `accept()` or the amount of work in the last callback.

## 4. `findFirst()` Takes the First Output Without Interrupting the Mapper

`findFirst()` is a short-circuiting terminal operation and returns `Optional<T>`. On a stream with encounter order, it finds the first element in that order. Once the first element is emitted downstream, the pipeline can stop requesting further inputs.

However, if the mapper for the current input is emitting multiple outputs in a loop, that callback can still finish before control returns to the pipeline:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

class FindFirstWorkExample {
    public static void main(String[] args) {
        AtomicInteger mapperCalls = new AtomicInteger();
        AtomicInteger emissionAttempts = new AtomicInteger();

        Optional<Integer> first = Stream.of(1, 2, 3)
            .<Integer>mapMulti((number, output) -> {
                mapperCalls.incrementAndGet();

                for (int offset = 1; offset <= 3; offset++) {
                    emissionAttempts.incrementAndGet();
                    output.accept(number * 10 + offset);
                }
            })
            .findFirst();

        System.out.println(first); // Optional[11]
        System.out.println(mapperCalls.get()); // 1
        System.out.println(emissionAttempts.get()); // 3
    }
}
```

`findFirst()` needs only `11`, so it does not ask the mapper to process inputs `2` and `3`. Yet the callback for input `1` still made all three `accept()` calls before returning. The two outputs `12` and `13` are not used as results.

If the first input emits zero elements, `findFirst()` keeps requesting subsequent inputs until the first output is found or the source ends.

## 5. Avoid Unbounded Emission in a Single Mapper Call

Do not use `limit()` or `findFirst()` hoping to interrupt an infinite loop inside the mapper:

```java
import java.util.stream.Stream;

class UnboundedMapMultiExample {
    static void run() {
        Stream.of(1)
            .<Integer>mapMulti((number, output) -> {
                int value = 0;
                while (true) {
                    output.accept(value++);
                }
            })
            .findFirst(); // Cannot terminate because the mapMulti callback never returns.
    }
}
```

`Consumer.accept()` returns no status indicating whether downstream still needs output. The callback also receives no cancellation token. Thus, the mapper has no direct way to know that `findFirst()` or `limit()` already has enough results.

This is why each mapper invocation must perform finite work. If child data sources can be infinite or very large, redesign traversal so it can be bounded right where data is generated, paginated, or processed in chunks.

## 6. Enforce Limits Inside the Mapper When There Is a Clear Business Rule

If business logic specifies that each input should emit at most a certain number of elements, express that limit inside the mapper. For example, each order only needs at most the first two qualifying lines:

```java
import java.util.List;

record Order(List<String> lines) {}

class OrderLineExample {
    static List<String> firstTwoLinesPerOrder(List<Order> orders) {
        return orders.stream()
            .<String>mapMulti((order, output) -> {
                int emitted = 0;

                for (String line : order.lines()) {
                    if (!line.isBlank()) {
                        output.accept(line);
                        emitted++;

                        if (emitted == 2) {
                            break;
                        }
                    }
                }
            })
            .toList();
    }
}
```

Here the loop caps outputs at two per order. This is a business-level limit, independent of downstream `limit()`.

If the requirement is to take at most two lines across the entire list of orders—not two lines per order—place the limit on the pipeline after flattening the data or use an appropriate pagination strategy. Do not copy a global limit into each mapper, as that can produce more outputs than intended.

## 7. Combining `mapMulti()`, `limit()`, and `findFirst()` in a Parallel Stream

With an ordered parallel stream, operations must still respect encounter order when the contract requires it. `limit(n)` must select the first prefix in encounter order; `findFirst()` must find the first element in encounter order. Coordinating ordering can reduce parallel speedup compared to when order is not needed.

```java
import java.util.List;
import java.util.Optional;

class ParallelExpansion {
    static List<Integer> firstFive(List<Integer> source) {
        return source.parallelStream()
            .<Integer>mapMulti((number, output) -> {
                output.accept(number * 10 + 1);
                output.accept(number * 10 + 2);
            })
            .limit(5)
            .toList();
    }

    static Optional<Integer> firstOutput(List<Integer> source) {
        return source.parallelStream()
            .<Integer>mapMulti((number, output) -> {
                output.accept(number * 10 + 1);
                output.accept(number * 10 + 2);
            })
            .findFirst();
    }
}
```

With an ordered source, the list from `firstFive()` keeps the first five outputs in encounter order; `firstOutput()` returns the first output in encounter order. Do not infer mapper execution order from the list order: callbacks can run concurrently on different threads.

Do not use side effects or unsynchronized counters in parallel stream mappers. If encounter order is not needed and business rules accept any element, you may consider `unordered()` or `findAny()`, though those two choices change the result contract and must be decided based on business needs.

## 8. Choosing `mapMulti()` or Another Transformation

`mapMulti()` fits when the mapper can emit a small, bounded number of elements using imperative logic. If the mapper typically emits very many elements, needs to traverse a large child source, or needs to bound reading the child source according to downstream demand, consider a different pipeline structure.

| Need | Approach |
| --- | --- |
| Each input emits 0 to a few bounded outputs | Use `mapMulti()`. |
| Each input maps to exactly one value | Use `map()`. |
| Need to cap total outputs | Place `limit(n)` after `mapMulti()`, while keeping callbacks finite. |
| Only need the first output | Use `findFirst()`; do not let the first callback do unbounded work. |
| Need to cap how many inputs are processed | Place `limit(n)` before `mapMulti()`. |
| Very large child source or demand-driven traversal | Design a pipeline that can traverse in chunks, paginate, or use a suitable nested stream. |

`mapMulti()` does not replace every use of `flatMap()`. When a transformation naturally creates a nested stream, `flatMap()` usually models it better. When a transformation emits a few values directly with a short loop, `mapMulti()` can be concise and avoid creating a nested stream per input. Choose according to the data model and measure performance with realistic workloads.

## 9. Notes When Writing Mappers

- The mapper should be stateless and non-interfering; do not modify the stream source while processing.
- Each callback should finish in finite time with a clear bound on output count.
- Do not store the received `Consumer` in a field or use it after the callback finishes; the consumer is only for the current mapper invocation.
- Do not assume a downstream `limit()` will interrupt a loop running inside the mapper.
- `findFirst()` returns `Optional<T>`; if the first emitted element is `null`, the terminal operation throws `NullPointerException`. If null is invalid, filter or validate before `findFirst()`.
- On a parallel stream, do not rely on callback execution order or side effects; rely only on the encounter order guaranteed by the API for results.

## 10. Key Takeaways

- `mapMulti()` can emit zero, one, or many outputs per input.
- `limit()` after `mapMulti()` limits outputs; `limit()` before `mapMulti()` limits inputs.
- `limit()` and `findFirst()` can stop requesting further inputs once enough results are obtained.
- The active `mapMulti()` callback can still finish its loop because `Consumer` provides no cancellation signal.
- Do not emit infinitely or perform unbounded work inside a single callback.
- Apply limits inside the mapper when that is a specific business rule; use pagination or another pipeline when you need to control child-source traversal.
- With an ordered parallel stream, results still follow encounter order, even though callbacks may run concurrently.

Treat `limit()` and `findFirst()` as mechanisms that cap what the pipeline needs to receive, not as mechanisms to arbitrarily interrupt code running inside the mapper. When `mapMulti()` emits multiple elements, make sure each mapper invocation has a finite and predictable amount of work.

## References

- [Stream.mapMulti() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#mapMulti(java.util.function.BiConsumer))
- [Stream.limit() and Stream.findFirst() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [Stream – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [java.util.stream package – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
