# Supplier, accumulator, combiner, and finisher in a custom Collector

## 1. Why understand these four components?

When working with Java Stream, a **mutable reduction** operation takes multiple input elements, accumulates them into one or more intermediate containers, and returns a final result. For example: building a list, joining strings, aggregating order statistics, summarizing a report, or constructing a domain-specific data structure.

`Collector<T, A, R>` in `java.util.stream` encapsulates this process using four main functions:

1. **Supplier** — creates a new accumulation container.
2. **Accumulator** — adds an input element into a container.
3. **Combiner** — merges two intermediate result containers.
4. **Finisher** — converts the accumulated container into the final result.

A reusable custom collector can be created with `Collector.of(...)`. This is a standard API introduced in Java 8 and still supported in modern Java. The most important part is understanding **each function's role, lifecycle, data types, and combination contract**; merely knowing how to pass four lambdas is not enough to write a collector that works correctly when a stream runs in parallel.

Business example: a `List<Integer>` contains `[1, 2, 3, 4]`. We want to return a `Report` with `count=4`, `sum=10`, and `average=2.5`. Instead of creating one `Report` and letting all threads mutate it concurrently, we let the supplier create containers, the accumulator add data, the combiner merge partial results, and finally the finisher build the report.

## 2. Collector<T, A, R> and the types of each component

General signature:

```java
Collector<T, A, R>
```

The three type parameters play distinct roles:

| Symbol | Meaning | Statistics collector example |
| --- | --- | --- |
| `T` | Type of **each input element** of the Stream | `Integer` |
| `A` | Type of the **intermediate accumulation container** | `StatsBox` with `count` and `sum` |
| `R` | Type of the **final result** of `collect` | Immutable `Report` |

The four corresponding functions:

| Component | Function type | Input | Result |
| --- | --- | --- | --- |
| Supplier | `Supplier<A>` | No parameters | Creates a **new A** |
| Accumulator | `BiConsumer<A, T>` | Container `A` and element `T` | Usually mutates `A` in place; returns `void` |
| Combiner | `BinaryOperator<A>` | Two intermediate containers `A` | Returns a merged `A` |
| Finisher | `Function<A, R>` | Merged container `A` | Returns the final result `R` |

**Important distinction:** the accumulator of a **Collector** is a `BiConsumer<A,T>`, so it usually mutates the container's state and returns `void`. The accumulator of certain `Stream.reduce(...)` overloads is a function that **returns a new reduced value**. Do not confuse these two contracts when writing your own code.

The two factory methods of `Collector.of`:

```java
// Form 1: A and R have the same type; finisher is identity.
static <T, R> Collector<T, R, R> of(
    Supplier<R> supplier,
    BiConsumer<R, T> accumulator,
    BinaryOperator<R> combiner,
    Collector.Characteristics... characteristics
);

// Form 2: A and R may have different types; explicitly specify finisher.
static <T, A, R> Collector<T, A, R> of(
    Supplier<A> supplier,
    BiConsumer<A, T> accumulator,
    BinaryOperator<A> combiner,
    Function<A, R> finisher,
    Collector.Characteristics... characteristics
);
```

These are **illustrative API signatures**, not two standalone methods to paste into a Java file and run immediately. The last parameter is varargs, so in subsequent examples we can call `Collector.of` without passing additional characteristics.

## 3. Lifecycle: how do the steps execute?

### 3.1. With a sequential stream

Sequential collection can be visualized as follows:

```text
Supplier.get()
    |
    v
initial container A
    |
    +-- Accumulator.accept(A, T1)
    +-- Accumulator.accept(A, T2)
    +-- Accumulator.accept(A, T3)
    |
    v
Finisher.apply(A) --> result R
```

When the source is a simple sequential stream, the runtime usually needs only one container and calls the accumulator for each element. **Do not write code assuming Java must call supplier or combiner a fixed number of times.** The API specifies the result and the constraints to preserve, while the runtime is free to optimize.

### 3.2. With a parallel stream

The runtime can split the data into multiple parts:

```text
               Stream<T>
                  |
          +-------+-------+
          |               |
     partition 1     partition 2
          |               |
  Supplier -> A1   Supplier -> A2
          |               |
  accumulator()    accumulator()
          |               |
          +-------+-------+
                  |
        combiner(A1, A2) -> A
                  |
           finisher(A) -> R
```

The diagram illustrates **one possible split**, not a guarantee of only two branches or a one-to-one mapping between threads and containers. In practice there may be many containers and multiple levels of combiner calls; when no merging is needed (such as in a single sequential pass), the combiner might not be called at all.

**A correct collector must produce an equivalent result even when the data is split and combined differently.** That is why supplier, accumulator, and combiner must obey identity and associativity constraints; business logic must never depend on how many times the runtime invokes each function.

## 4. Supplier — creating independent accumulation containers

`supplier()` is a `Supplier<A>`, often written as a constructor reference:

```java
ArrayList::new
StringBuilder::new
HashMap::new
```

Or a lambda creating a custom container type:

```java
() -> new long[2]  // long[0] = count, long[1] = sum
```

The supplier may be called multiple times when `collect` runs in parallel. **Each call must allocate a new container suitable for the collection**, especially when the accumulator mutates the container in place. A supplier returning the same collection from an external variable would allow branches to share state and break collection semantics.

**Incorrect** example:

```java
// Incorrect illustrative snippet; do not use as a real collector.
List<String> shared = new ArrayList<>();
Supplier<List<String>> badSupplier = () -> shared;
```

**Correct** example:

```java
// Illustrative snippet; each call returns a new list.
Supplier<List<String>> goodSupplier = ArrayList::new;
```

These illustrative snippets require importing `java.util.*` and `java.util.function.*` if placed in a standalone program. A supplier does not have to create a `List`: it can create a `StringBuilder`, a `Map`, an internal statistics class, or another container type, as long as that structure serves the accumulation and merging workflow.

## 5. Accumulator — adding one element into a container

Type of the accumulator:

```java
BiConsumer<A, T>
```

It accepts `A` and `T`, updates the intermediate data, and finishes without returning a value. Examples:

```java
// Illustrative code, T = String and A = List<String>
(list, value) -> list.add(value)

// Illustrative code, T = String and A = StringBuilder
(builder, value) -> builder.append(value)
```

For statistics:

```java
// Illustrative code, StatsBox has two fields: long count and sum.
(box, number) -> {
    box.count++;
    box.sum += number;
}
```

These patterns **are allowed to mutate the collector's internal container**: mutable reduction is designed to work this way. However, the accumulator must not modify the Stream source, mutate an externally shared result variable, or rely on state that changes unpredictably across other invocations.

For a regular collector not declared `CONCURRENT`, the runtime manages accumulation so that each appropriate container is not updated concurrently by multiple threads; that does not magically make `ArrayList` or `StringBuilder` thread-safe types. Never take that container outside and let multiple threads mutate it without proper synchronization.

## 6. Combiner — merging two intermediate results

Type:

```java
BinaryOperator<A>
```

The combiner accepts two containers of the same type `A` and returns an `A` representing the merged result. It **may** mutate one container and return it, or create a new container. Example for merging lists:

```java
// Illustrative code; A = List<String>.
(left, right) -> {
    left.addAll(right);
    return left;
}
```

Example for merging statistics:

```java
// Illustrative code; A = StatsBox.
(left, right) -> {
    left.count += right.count;
    left.sum += right.sum;
    return left;
}
```

If `left` has `count=2, sum=30` and `right` has `count=3, sum=70`, the merged result must represent `count=5, sum=100`. Regardless of how many levels the runtime merges across, the aggregation remains correct.

**The combiner is not merely a filler parameter.** It determines whether the collector works properly with parallel streams. Writing a combiner such as `(left, right) -> left` silently **discards** data from the `right` branch. The code may still appear to work sequentially if the combiner is never invoked, yet fail in a parallel environment.

Furthermore, the combiner in `Collector.of(...)` is a `BinaryOperator<A>`, which **must return `A`**. In the three-argument overload `Stream.collect(supplier, accumulator, combiner)`, the combiner parameter is instead a `BiConsumer<R,R>` and **returns `void`**. Both APIs share the concept of merging results, but they have different functional types.

## 7. Finisher — producing the final result, possibly of a different type A

`finisher()` has type `Function<A,R>`. It is applied after accumulation completes to convert `A` into `R`. Examples:

- `StringBuilder -> String` via `StringBuilder::toString`.
- `StatsBox -> Report` via a report-constructing function.
- `ArrayList<String> -> List<String>` unmodifiable via an appropriate copy and wrapper.

The reason for separating `A` and `R`: a mutable type is convenient for accumulation, whereas an immutable/read-only type is safer and clearer in meaning for the business result.

When no transformation step is needed and you want to return the accumulation container itself, use the overload `Collector.of(supplier, accumulator, combiner)`: `A` and `R` have the same type, and the resulting collector has the `IDENTITY_FINISH` characteristic.

When an actual type conversion takes place (`StatsBox` to `Report`, `StringBuilder` to `String`), use the overload with a finisher. **Do not mark `IDENTITY_FINISH` on a collector whose finisher converts types**, because that characteristic allows the runtime to skip the finisher step and assume `A` can be cast to `R`.

### Finisher and invocation count

In normal collection, the finisher produces the result after the accumulation/merging phase. When a collector is used **nested inside** `groupingBy`, the final transformation may be applied once per group. When a collector has `IDENTITY_FINISH`, the runtime may omit calling the finisher altogether. Therefore, do not treat the finisher as a place guaranteed to perform a global side effect "exactly once".

## 8. Example 1 — Collector.of with three components and IDENTITY_FINISH

This example creates a `List<String>` preserving input order, even when the stream runs in parallel. Create file **IdentityCollectorDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collector;

public class IdentityCollectorDemo {
    public static void main(String[] args) {
        Collector<String, List<String>, List<String>> collector =
            Collector.of(
                ArrayList::new,                 // supplier
                List::add,                      // accumulator
                (left, right) -> {              // combiner
                    left.addAll(right);
                    return left;
                }
            );

        List<String> steps = Arrays.asList("read", "check", "write")
            .parallelStream()
            .collect(collector);

        System.out.println("steps=" + steps);
        System.out.println("identityFinish=" +
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH));
    }
}
```

Run with JDK 17 or later; the APIs in the example have existed since Java 8:

```bash
javac IdentityCollectorDemo.java
java IdentityCollectorDemo
```

Output:

```text
steps=[read, check, write]
identityFinish=true
```

**Why is this correct?**

1. `ArrayList::new` creates a new container each time the supplier is called.
2. `List::add` inserts each element into the container provided by the runtime.
3. The `addAll` combiner merges two lists and returns `left`. For streams with an encounter order, the collector does not declare `UNORDERED`, so it must preserve an ordered result matching source traversal.
4. No finisher is passed; the final result is the `List<String>` container itself. `IDENTITY_FINISH` is set automatically by the three-component overload.

This example is educational, but **in production code** you should consider `collect(Collectors.toCollection(ArrayList::new))`: the intent is clearer and avoids reimplementing a standard collector. To return an unmodifiable `List` in modern Java, you can use `stream.toList()` (Java 16+) if behavior and compatibility requirements allow.

## 9. Example 2 — four components: from StatsBox to Report

Suppose we need to aggregate element count and sum of values, then return an **unmodifiable** report with three fields: `count`, `sum`, `average`. We use mutable `StatsBox` as `A` and `Report` as `R`.

Create file **ReportCollectorDemo.java**:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.stream.Collector;

public class ReportCollectorDemo {
    // Intermediate container: used only during collect.
    static class StatsBox {
        long count;
        long sum;
    }

    // Final result: all fields are final.
    static final class Report {
        private final long count;
        private final long sum;
        private final double average;

        Report(long count, long sum) {
            this.count = count;
            this.sum = sum;
            this.average = count == 0 ? 0.0 : (double) sum / count;
        }

        @Override
        public String toString() {
            return "Report{count=" + count +
                   ", sum=" + sum +
                   ", average=" + average + "}";
        }
    }

    public static void main(String[] args) {
        Collector<Integer, StatsBox, Report> summary =
            Collector.of(
                StatsBox::new,                    // supplier
                (box, n) -> {                    // accumulator
                    box.count++;
                    box.sum += n;
                },
                (left, right) -> {               // combiner
                    left.count += right.count;
                    left.sum += right.sum;
                    return left;
                },
                box -> new Report(box.count, box.sum)  // finisher
            );

        Report report = Arrays.asList(1, 2, 3, 4)
            .parallelStream()
            .collect(summary);

        Report emptyReport = Collections.<Integer>emptyList()
            .stream()
            .collect(summary);

        System.out.println("summary=" + report);
        System.out.println("empty=" + emptyReport);
        System.out.println("identityFinish=" +
            summary.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH));
    }
}
```

```bash
javac ReportCollectorDemo.java
java ReportCollectorDemo
```

Deterministic output:

```text
summary=Report{count=4, sum=10, average=2.5}
empty=Report{count=0, sum=0, average=0.0}
identityFinish=false
```

**Breakdown by the four components:**

- **Supplier:** each call to `StatsBox::new` provides a box with `count=0`, `sum=0`.
- **Accumulator:** each integer is counted once and added to `sum`.
- **Combiner:** two boxes are merged by summing `count` and `sum`. `long` integer addition is associative under Java's modulo semantics; no overflow occurs with the example's inputs.
- **Finisher:** converts the container to a `Report`, computes the average `sum/count`, and handles the empty case to avoid division by 0.

Because `StatsBox` and `Report` are **two different types**, this collector does **not** carry `IDENTITY_FINISH`. Callers of the collector only receive `Report` and do not need to know about the mutable accumulator class `StatsBox`.

Returning `Report{count=0, sum=0, average=0.0}` for the empty case is a **convention chosen for this example**, not a universal rule for all reports. In real business domains, an average with no data might be represented using `OptionalDouble` or another representation.

## 10. Example 3 — StringBuilder as A, String as R

For string concatenation, `StringBuilder` is suitable as the mutable container because appending strings avoids repeatedly allocating intermediate `String` objects. `String` is suitable as the final result.

Create file **JoinCollectorDemo.java**:

```java
import java.util.Arrays;
import java.util.stream.Collector;

public class JoinCollectorDemo {
    public static void main(String[] args) {
        Collector<String, StringBuilder, String> join =
            Collector.of(
                StringBuilder::new,
                (builder, text) -> builder.append(text),
                (left, right) -> left.append(right),
                StringBuilder::toString
            );

        String result = Arrays.asList("Java ", "Stream ", "Collector")
            .parallelStream()
            .collect(join);

        System.out.println("joined=" + result);
    }
}
```

```bash
javac JoinCollectorDemo.java
java JoinCollectorDemo
```

Output:

```text
joined=Java Stream Collector
```

`StringBuilder` **is not thread-safe**, but here the supplier creates separate containers and the collector does not declare `CONCURRENT`. The runtime orchestrates merging intermediate results according to the Collector contract. Only **one final String** is needed rather than returning a mutable StringBuilder.

This example clearly demonstrates the finisher's job, though when you only want to concatenate strings, the standard `Collectors.joining()` or `Collectors.joining(delimiter)` is usually easier to maintain. Only write `Collector.of` if you have specialized business logic that built-in collectors or their compositions cannot express clearly.

## 11. Example 4 — using a custom collector as a downstream of groupingBy

A custom collector can be reused across an entire Stream or used as a **downstream collector** to compute a result within each group. Example: each team of employees should yield a string `count=..., points=...`.

In this example, `A` is `long[2]`, where `[0]` holds count and `[1]` holds total points. `R` is `String`. Create file **GroupingCollectorDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class GroupingCollectorDemo {
    static final class Employee {
        private final String team;
        private final int points;

        Employee(String team, int points) {
            this.team = team;
            this.points = points;
        }

        String getTeam() {
            return team;
        }

        int getPoints() {
            return points;
        }
    }

    public static void main(String[] args) {
        List<Employee> employees = Arrays.asList(
            new Employee("API", 20),
            new Employee("UI", 30),
            new Employee("API", 30)
        );

        Collector<Employee, long[], String> perTeam =
            Collector.of(
                () -> new long[2],              // supplier
                (box, employee) -> {           // accumulator
                    box[0]++;
                    box[1] += employee.getPoints();
                },
                (left, right) -> {              // combiner
                    left[0] += right[0];
                    left[1] += right[1];
                    return left;
                },
                box -> "count=" + box[0] +     // finisher
                       ", points=" + box[1]
            );

        Map<String, String> result = employees.parallelStream()
            .collect(Collectors.groupingBy(
                Employee::getTeam,
                TreeMap::new,
                perTeam
            ));

        System.out.println(result);
    }
}
```

```bash
javac GroupingCollectorDemo.java
java GroupingCollectorDemo
```

Output:

```text
{API=count=2, points=50, UI=count=1, points=30}
```

**Why is this example important?** `groupingBy` manages multiple containers of the downstream collector, isolated per group. The final result is `Map<String,String>`; each `String` value has passed through the defined collector's finisher. `TreeMap::new` is used so the output has deterministic key ordering rather than relying on the unguaranteed ordering of a `HashMap`.

In real-world tasks, you could also use standard collectors to count and sum, or design a strongly typed report class instead of a string. The goal here is to prove that **the same four components still work when the collector is nested**.

## 12. Mandatory contract: identity, associativity, and equivalence

A correct custom collector must behave **equivalently** when the Stream splits data into multiple branches and merges them under different groupings. The `Collector` Javadoc specifies the key requirements.

### 12.1. Identity: merging with an empty container does not alter semantics

If `a` is an accumulated container and `empty = supplier.get()` is a newly created empty container, then:

```text
combiner(a, empty) must be equivalent to a
```

In the statistics example, an empty container has `count=0`, `sum=0`. Merging with it preserves the data of `a`, so identity holds.

If the supplier creates a container defaulting to `count=1` or `sum=100` without an algebraic justification, merging can inject spurious data. Never treat the supplier as "initializing a sample record" with business data and expect the combiner to fix it.

### 12.2. Associativity: splitting/merging in different ways remains equivalent

Example with input `[1, 2, 3]`:

```text
Way A:
  accumulator(1), accumulator(2), accumulator(3)
  -> count=3, sum=6

Way B:
  A1 receives [1]      -> count=1, sum=1
  A2 receives [2, 3]   -> count=2, sum=5
  combiner(A1, A2)     -> count=3, sum=6
```

Both ways must yield **equivalent final results** after the finisher. A combiner that takes `max` for `sum` or drops one container breaks the result, even if sequential tests look fine.

For an ordered collector (not declaring `UNORDERED`), the result must respect the source's encounter order when order is part of the semantics. For example, a string-joining collector may need to distinguish `"AB"` and `"BA"`; although string concatenation is associative, it is **not commutative**, so the combiner must join the two merged segments in the required order.

### 12.3. Equivalence does not necessarily mean the same reference

A collector may produce different `A` containers, as long as the result after the finisher is **equivalent** under the contract. For ordered collectors, the Javadoc uses equality of the finished results as the equivalence criterion. For collectors declaring `UNORDERED`, comparisons may ignore order differences if that matches the result's semantics.

Do not test a collector by requiring reference equality (`a == b`) between two runs. Check **the values and structure of the final result**.

## 13. Characteristics: metadata for the runtime to choose an execution strategy

In addition to the four functions, `Collector` provides `characteristics()`. There are three standard characteristics:

| Characteristic | Core meaning | When it may be declared |
| --- | --- | --- |
| `IDENTITY_FINISH` | The finisher is the identity function; the runtime may skip it and treat `A` as `R`. | When the final result is the container itself and casting `A` to `R` is valid; the three-function `Collector.of` overload adds it automatically. |
| `UNORDERED` | The collector does not promise to preserve encounter order in the result. | When reordering input elements does not affect result meaning, e.g., certain set operations or order-independent sums. |
| `CONCURRENT` | The accumulator may be called concurrently on **the same** result container. | Only when both the container and accumulator genuinely support safe concurrent updates. |

**Do not add a characteristic to "speed things up" if the contract is not met.**

- If `A = StringBuilder` and `R = String`, do **not** declare `IDENTITY_FINISH`: casting `StringBuilder` to `String` is invalid, so the finisher must run.
- If the collector uses `ArrayList::add` without protecting concurrent updates, do **not** declare `CONCURRENT`.
- If the collector concatenates strings in order yielding `"Java Stream Collector"`, do **not** declare `UNORDERED`; order is part of the meaning.
- `CONCURRENT` does not mean using `parallelStream()` guarantees multiple threads update the same container. A concurrent collector that still requires encounter order is only evaluated concurrently when the source is unordered under Stream conditions. The runtime also retains the freedom to choose an appropriate strategy.

**Not declaring `CONCURRENT` still supports parallel streams.** It simply means the runtime uses intermediate containers per the collector contract and merges them via the combiner, rather than letting multiple threads concurrently mutate a single shared container by default.

## 14. Distinguishing two ways to write collect and built-in options

### 14.1. Collector.of and three-argument Stream.collect

Two APIs can look quite similar:

```java
// Illustrative code used inside a method with a Stream<String> stream variable.
stream.collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
```

This is the **`Stream.collect(Supplier<R>, BiConsumer<R,T>, BiConsumer<R,R>)`** overload. Its combiner is a `BiConsumer`, so `ArrayList::addAll` can be used here without returning the container.

By contrast:

```java
// Illustrative code for Collector.of.
Collector<String, List<String>, List<String>> collector =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

In `Collector.of`, the combiner is a `BinaryOperator<A>`, so it must **return left** or return another merged container. This difference in parameter type frequently causes compilation errors when porting code between the two APIs.

Additionally, a `Collector` is an object describing a collection strategy, so it can be **reused** across multiple new streams or passed as a downstream collector. The intermediate containers created by the supplier must still be fresh and managed per collection.

### 14.2. Prefer composing built-in collectors when they express the intent

Many requirements do not need a custom collector:

- Building a list: `Collectors.toList()` or `Collectors.toCollection(ArrayList::new)` if an exact `ArrayList` is needed.
- Joining strings: `Collectors.joining(", ")`.
- Statistics: `Collectors.summarizingInt(...)`, `summarizingLong(...)`, `summarizingDouble(...)`.
- Grouping: `Collectors.groupingBy(...)`.
- Transforming the final result of an existing collector: `Collectors.collectingAndThen(downstream, finisher)`.

An example of transforming the final result can be written as:

```java
// Java 17+ illustrative snippet: obtain an unmodifiable List.
List<String> result = values.stream().collect(
    Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    )
);
```

`values` is a `List<String>` already declared in the program. `List.copyOf` returns an unmodifiable list and **does not accept null elements**. If using Java 8 and wanting a read-only result, you can wrap a copy using `Collections.unmodifiableList(new ArrayList<>(list))`. When `collectingAndThen` or a standard collector already expresses the intent, there is no need to implement the four functions yourself.

## 15. Common mistakes when writing your own collector

### Mistake 1 — supplier returns the same object

`() -> sharedList` returns a shared container. When running in parallel, branches can mutate the same object. Change it to `ArrayList::new` or a supplier that allocates an independent container.

### Mistake 2 — combiner discards the right branch's data

`(left, right) -> left` causes results from `right` to be lost. For lists, you must actually merge: `left.addAll(right); return left;`. For sums/counts, you must add the fields of both intermediate results.

### Mistake 3 — treating combiner as optional because sequential runs do not call it

Even when sequential tests all pass, a collector must define a proper combiner so it does not break when used with `parallelStream()` or another partitioning strategy. Do not rely on logs simply to count how many times the combiner runs.

### Mistake 4 — using a type-converting finisher while declaring IDENTITY_FINISH

If `A` is `StringBuilder` and `R` is `String`, the `toString` finisher is not an identity function. Declaring the wrong characteristic allows the runtime to skip the finisher and perform an invalid cast, leading to wrong results or runtime errors.

### Mistake 5 — adding CONCURRENT to a non-thread-safe container

`ArrayList`, `StringBuilder`, or ordinary arrays are not safe when multiple threads mutate them at the same time. Do not add `CONCURRENT` if the accumulator cannot handle concurrent updates on **the same container**.

### Mistake 6 — marking UNORDERED when the result needs encounter order

Collectors producing strings, ordered lists, or business-ordered data need to preserve the source's encounter order. `UNORDERED` does not make the result "random" by definition, but it removes the requirement to preserve order.

### Mistake 7 — accumulator or finisher uses external side effects

Do not rely on global counters, shared mutable state, logging to infer execution schedules, or assume the finisher always runs once. The functions must obey the **stateless** and **non-interfering** contracts; mutating the specific container supplied by the runtime in the accumulator is valid.

### Mistake 8 — using a container with non-neutral initial data

A supplier creating `count=1` or pre-populating a record not from the input will cause merging multiple branches to double-count those values. The supplier must create a container that acts as the neutral identity element of combination.

### Mistake 9 — assuming fixed counts of supplier/combiner calls or threads

`parallelStream()` does not guarantee how many partitions exist, that each thread has exactly one container, or how many times the combiner runs. Those details are not part of the business contract.

### Mistake 10 — testing only with a single sequential run

A collector can work on a small sequential input yet fail on large inputs or in parallel. Compare **value-based** results between `stream()` and `parallelStream()` across many cases, especially empty, single-element, multi-element, and multi-partition inputs.

### Mistake 11 — ignoring numeric bounds and combination properties

For example, `long` addition can overflow; `double` arithmetic can vary slightly by grouping order due to floating-point approximation. If the business domain requires exact precision, define the numeric type, precision, and combination operation carefully before writing the collector.

## 16. How to test a custom collector yourself

A checklist you can use during code review:

1. **Container creation:** does the supplier create a new, empty container of type `A` on each call?
2. **Adding elements:** does the accumulator add each `T` to its given container without mutating the source or shared variables?
3. **Merging:** does the combiner preserve all data from both branches and return a valid `A`?
4. **Finishing:** does the finisher convert `A` to `R` with the right type, handle empty input, and avoid leaking an unintended mutable container?
5. **Algebra:** does merging with an empty container leave the result unchanged? Does splitting input into different groups produce equivalent results?
6. **Characteristics:** do `IDENTITY_FINISH`, `UNORDERED`, and `CONCURRENT` accurately reflect actual behavior?
7. **Boundaries:** test empty input, single element, multiple elements, duplicates, large datasets, boundary values, and `null` if the model permits it.
8. **Parallel:** compare sequential/parallel results; for order-sensitive collectors, verify encounter order is preserved when the source is ordered.

Verification example for the `summary` collector above:

```java
// Illustrative snippet assuming summary and input are already defined.
Report sequential = input.stream().collect(summary);
Report parallel = input.parallelStream().collect(summary);
// Compare the values of count, sum, and average fields between the two reports.
```

This is a conceptual check snippet, **not a standalone program**. For automated testing, write assertions checking actual metrics and invariants instead of comparing two distinct object references with the `==` operator.

## 17. Self-check questions

**Question 1.** For `Collector<String, StringBuilder, String>`, what are `T`, `A`, and `R`?

**Answer:** `T=String` is the input element; `A=StringBuilder` is the mutable container; `R=String` is the final result. The finisher is typically `StringBuilder::toString`.

**Question 2.** Why can the supplier `() -> sharedArrayList` be wrong even though the accumulator `List::add` itself is simple?

**Answer:** The supplier returns the same reference, causing branches or collections to share mutable state. This can cause races, duplicate data, or lost data. The supplier must create a new container when needed.

**Question 3.** Why must a collector that wants to support parallel streams implement the combiner properly?

**Answer:** The runtime may create multiple intermediate results and merge them. If the combiner drops data or violates associativity, the result will depend on how the input is partitioned.

**Question 4.** Can a collector whose finisher converts `StatsBox -> Report` be marked `IDENTITY_FINISH`?

**Answer:** No. The two types are different and the conversion step must run; `IDENTITY_FINISH` allows the runtime to skip the finisher.

**Question 5.** Why does `Collector.of(...)` use a combiner returning `A`, while `Stream.collect(supplier, accumulator, combiner)` uses a combiner returning `void`?

**Answer:** They are two API overloads with different functional types: `Collector.of` uses `BinaryOperator<A>`, whereas three-argument `Stream.collect` uses `BiConsumer<R,R>`. When porting code, you must match the expected signature.

**Question 6.** Must a collector have `CONCURRENT` to be used with a parallel stream?

**Answer:** No. A regular collector can still execute in parallel via separate intermediate containers and a combiner. `CONCURRENT` is only for collectors that allow multiple threads to accumulate safely into **the same** container under Stream conditions.

**Question 7.** Why should `finisher` not be used to increment a global counter with the expectation that it is called exactly once?

**Answer:** The collector may be used as a downstream collector across many groups; a collector with `IDENTITY_FINISH` may have its finisher optimized away. Such side effects are not part of a collector's stable business result.

## 18. Currently supported API documentation

- [Oracle Java SE 26 — `Collector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): function signatures, identity, associativity, parallel behavior, and characteristics.
- [Oracle Java SE 26 — `Stream.collect`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): overloads of `collect` and the mutable reduction contract.
- [Oracle Java SE 26 — `Collectors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): standard collectors, `collectingAndThen`, `groupingBy`, and alternatives before writing a custom collector.
- [dev.java — Creating Your Own Collector](https://dev.java/learn/api/collections-and-streams/streams/custom-collectors/): official guide to collector components.
- [dev.java — Implementing the Collector Interface](https://dev.java/learn/api/collections-and-streams/streams/collector-interface/): distinguishing container types, results, and characteristics.

**Key takeaway:** `supplier` creates independent intermediate state; `accumulator` receives each element and updates the state; `combiner` merges states so collection remains correct across splits; `finisher` turns the merged state into the final result. **All four functions must jointly satisfy the identity, associativity, ordering, and state-safety contracts**, so that the same custom collector produces accurate results for both sequential and parallel streams.