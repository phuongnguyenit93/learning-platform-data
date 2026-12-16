# Primitive Specializations and Reducing Boxing Overhead

In Java, functional interfaces such as `Function<T, R>`, `Predicate<T>`, and `Consumer<T>` allow passing **behavior** into higher-order functions. However, when processing millions of `int`, `long`, or `double` values, representing them as `Integer`, `Long`, or `Double` can introduce conversion overhead between **primitive types** and **wrapper objects**. For this reason, the standard library provides **primitive-specialized** functional interfaces.

For example, instead of using `Function<Integer, Integer>` to double a number, we can use `IntUnaryOperator`. Instead of taking `Predicate<Integer>` to filter integers, we can use `IntPredicate`. And instead of creating `Stream<Integer>` for a sequence of numbers, many computations can run directly over `IntStream`.

These variants do not change the core philosophy of **Functional Programming**: we still express computations with functions, compose transformations, and control side effects. What changes is that **interfaces and data paths can work directly with primitives**, reducing conversions and sometimes reducing heap allocations.

In this lesson from the **Java Functional Interfaces** chapter, you will learn how to choose the right functional interface for `int`/`long`/`double`, understand boxing and unboxing at each boundary, use primitive streams, recognize cases where generics are still required, and measure actual performance rather than assuming primitive-typed code is always faster.

Examples use Java 17 or later. Snippets marked "requires library" or "does not compile" illustrate applicability conditions rather than standalone runnable programs.

## 1. Primitives and Wrappers: Same Arithmetic Meaning, Different Representation

Java has primitive types such as `int`, `long`, and `double`. Their corresponding wrapper types are `Integer`, `Long`, and `Double`.

~~~java
class PrimitiveVsWrapper {
    void demo() {
        int count = 42;
        Integer objectCount = Integer.valueOf(count);

        int again = objectCount.intValue();

        System.out.println(count == again); // true
    }
}
~~~

`count` is an `int` value. `objectCount` is an `Integer` reference; a wrapper object carries a numeric value while also having **object identity** and the ability to be referenced from elsewhere.

### Boxing

**Boxing** converts a primitive into a wrapper:

~~~java
int primitive = 7;
Integer boxed = primitive; // Autoboxing: roughly equivalent to Integer.valueOf(primitive).
~~~

The compiler automatically inserts *autoboxing* when the target type requires a wrapper. Converting **does not necessarily allocate a brand-new object** every time: Java may reuse cached objects or the JIT compiler may eliminate allocations in certain cases.

### Unboxing

**Unboxing** converts a wrapper into a primitive:

~~~java
Integer boxed = Integer.valueOf(7);
int primitive = boxed; // Auto-unboxing: roughly equivalent to boxed.intValue().
~~~

If the wrapper is `null`, unboxing throws `NullPointerException`:

~~~java
Integer missing = null;

// Do not run the line below without handling null:
// int value = missing; // Throws NullPointerException at runtime.
~~~

In a long numeric processing pipeline, if every callback invocation converts `int → Integer → int`, conversions can increase CPU cost, memory pressure, or GC activity. **Actual cost depends on workload, JIT optimizations, and where data is stored**, so measure rather than inferring from syntax alone.

## 2. Why `Function<Integer, Integer>` Differs from `IntUnaryOperator`

A `Function<T, R>` accepts and returns **reference types**:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class MappingNumbers {
    void demo() {
        Function<Integer, Integer> general = x -> x * 2;
        IntUnaryOperator primitive = x -> x * 2;

        Integer a = general.apply(21);
        int b = primitive.applyAsInt(21);

        System.out.println(a); // 42
        System.out.println(b); // 42
    }
}
~~~

In `general.apply(21)`, because the interface requires `Integer`, the input `int` is converted to a wrapper and the multiplication result is boxed back to `Integer`. Inside the callback, `x * 2` also unboxes `x` to compute.

For `IntUnaryOperator.applyAsInt(21)`, the method signature is:

~~~java
int applyAsInt(int operand);
~~~

Both parameter and result are `int`. We can express a primitive transformation **without forcing wrapper creation at the boundary of the functional method**.

Comparing signatures:

\[
\begin{aligned}
\operatorname{Function<Integer,Integer>}
 &: \operatorname{Integer}\rightarrow\operatorname{Integer}\\
\operatorname{IntUnaryOperator}
 &: \operatorname{int}\rightarrow\operatorname{int}
\end{aligned}
\]

Notably, **both remain functional interfaces**, usable with lambdas or method references. There is no dichotomy where "generic is object-oriented and primitive is functional"; they simply describe **different data type contracts**.

### Avoid Absolute Claims About Allocations

The JVM can cache wrappers, inline calls, and apply escape analysis to eliminate some intermediate objects. Thus, you should not claim every `Function<Integer, Integer>` allocates exactly two objects per call. Conversely, using `IntUnaryOperator` does not eliminate every object in a program: **lambda instances**, containers, or stored results may still exist.

State this more accurately: specialized interfaces **remove the need for boxing at the API boundary of integer operations**, giving the JVM and libraries room to handle primitives efficiently.

## 3. Map of Common Primitive Functional Interfaces

In `java.util.function`, the three primary primitive families are **`int`, `long`, and `double`**. Names starting with `Int`, `Long`, and `Double` usually indicate input or output types clearly.

| Need | `int` | `long` | `double` |
| --- | --- | --- | --- |
| Check a condition | `IntPredicate` | `LongPredicate` | `DoublePredicate` |
| Accept value, return nothing | `IntConsumer` | `LongConsumer` | `DoubleConsumer` |
| Supply value, no arguments | `IntSupplier` | `LongSupplier` | `DoubleSupplier` |
| Transform same primitive type | `IntUnaryOperator` | `LongUnaryOperator` | `DoubleUnaryOperator` |
| Combine two same primitives | `IntBinaryOperator` | `LongBinaryOperator` | `DoubleBinaryOperator` |
| Primitive to object `R` | `IntFunction<R>` | `LongFunction<R>` | `DoubleFunction<R>` |
| Object `T` to primitive | `ToIntFunction<T>` | `ToLongFunction<T>` | `ToDoubleFunction<T>` |
| Accept `T` and primitive | `ObjIntConsumer<T>` | `ObjLongConsumer<T>` | `ObjDoubleConsumer<T>` |

Beyond this table, there are interfaces combining two object parameters to return a primitive, such as `ToIntBiFunction<T, U>`, as well as direct conversions between primitive types like `IntToLongFunction` and `DoubleToIntFunction`.

**Not every Java primitive has a full symmetric family.** Java does not provide `ByteUnaryOperator`, `ShortPredicate`, or `CharConsumer` in `java.util.function`. One notable exception is `BooleanSupplier` for producing `boolean` values, though there is no full family like `BooleanUnaryOperator` and `BooleanPredicate` in the standard library.

When processing `byte`, `short`, or `char`, Java can **widen** them to `int` in suitable operations/methods. However, check ranges and narrowing conversions back to the original type to avoid data loss.

## 4. `IntPredicate`: Conditions Directly on `int`

`IntPredicate` accepts an `int` and returns `boolean` via `test(int)`:

~~~java
import java.util.function.IntPredicate;

class PrimitivePredicates {
    void demo() {
        IntPredicate positive = n -> n > 0;
        IntPredicate even = n -> n % 2 == 0;

        IntPredicate positiveEven = positive.and(even);
        IntPredicate other = positive.or(even);
        IntPredicate notPositive = positive.negate();

        System.out.println(positiveEven.test(6)); // true
        System.out.println(positiveEven.test(-2)); // false
        System.out.println(other.test(-2));        // true
        System.out.println(notPositive.test(0));   // true
    }
}
~~~

`and`, `or`, and `negate` compose conditions without boxing arguments.

### Short-Circuiting Still Applies

`IntPredicate.and` and `IntPredicate.or` have **short-circuit** semantics matching `&&` and `||`. Example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

class PredicateShortCircuit {
    void demo() {
        AtomicInteger calls = new AtomicInteger();

        IntPredicate first = n -> n > 10;
        IntPredicate second = n -> {
            calls.incrementAndGet();
            return n % 2 == 0;
        };

        boolean accepted = first.and(second).test(3);

        System.out.println(accepted);    // false
        System.out.println(calls.get());  // 0
    }
}
~~~

The second predicate does not run because the first returned `false`. The example uses a counter to illustrate **callback execution count**, not as recommended style for pure logic.

When predicates are pure, we can reason via boolean logic and compose them. When callbacks log, mutate state, or throw exceptions, **invocation order and conditions** become part of observable behavior.

## 5. `IntConsumer`, `IntSupplier`, and `IntUnaryOperator`: Three Distinct Roles

Not every callback returns a value. The interface type should reflect its **role**:

~~~java
import java.util.function.IntConsumer;
import java.util.function.IntSupplier;
import java.util.function.IntUnaryOperator;

class PrimitiveRoles {
    void demo() {
        IntSupplier fixed = () -> 12;
        IntUnaryOperator doubleIt = x -> x * 2;
        IntConsumer show = x -> System.out.println("Value: " + x);

        int value = fixed.getAsInt();
        int result = doubleIt.applyAsInt(value);
        show.accept(result); // Value: 24
    }
}
~~~

- `IntSupplier.getAsInt()`: **takes no parameters**, returns an `int`.
- `IntUnaryOperator.applyAsInt(int)`: **accepts and returns `int`**, suited for transformations.
- `IntConsumer.accept(int)`: **accepts `int`, returns `void`**, suited for boundary actions like logging or updating a target object.

`IntConsumer` also has `andThen` to run two consumers sequentially:

~~~java
IntConsumer print = n -> System.out.println(n);
IntConsumer printSquare = n -> System.out.println(n * n);

IntConsumer both = print.andThen(printSquare);
both.accept(3); // Prints 3 then 9.
~~~

If the first consumer throws an exception, the second consumer does not execute in the chain above. **`andThen` does not create a transaction or rollback**; it is ordered action composition.

### Operators Have Their Own Composition

~~~java
import java.util.function.IntUnaryOperator;

class ComposedOperators {
    void demo() {
        IntUnaryOperator addTwo = n -> n + 2;
        IntUnaryOperator triple = n -> n * 3;

        IntUnaryOperator firstAdd = addTwo.andThen(triple);
        IntUnaryOperator firstTriple = addTwo.compose(triple);

        System.out.println(firstAdd.applyAsInt(4));    // 18
        System.out.println(firstTriple.applyAsInt(4)); // 14

        IntUnaryOperator identity = IntUnaryOperator.identity();
        System.out.println(identity.applyAsInt(4));    // 4
    }
}
~~~

`addTwo.andThen(triple)` computes `triple(addTwo(x))`, while `addTwo.compose(triple)` computes `addTwo(triple(x))`. Order cannot be swapped freely if the two operations are **not commutative** or have effects.

## 6. `IntBinaryOperator` and `reduce`: Combining Two Values

`IntBinaryOperator` has signature:

~~~java
int applyAsInt(int left, int right);
~~~

It fits an operation **combining two integers**, such as taking the maximum or adding:

~~~java
import java.util.function.IntBinaryOperator;
import java.util.stream.IntStream;

class IntegerReduction {
    void demo() {
        IntBinaryOperator max = Math::max;
        IntBinaryOperator add = Integer::sum;

        System.out.println(max.applyAsInt(3, 8)); // 8

        int total = IntStream.of(2, 4, 6)
            .reduce(0, add);

        System.out.println(total); // 12
    }
}
~~~

To use `reduce(identity, operator)` in ways that permit changing groupings or parallel execution, the operation must satisfy **associativity** and the initial value must be an **identity element**:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

\[
e\oplus a=a\oplus e=a
\]

For `int` addition under Java semantics, overflow follows 32-bit wraparound rules; addition remains associative modulo \(2^{32}\), yet the result may **no longer be the mathematical sum expected by business logic**. For subtraction, associativity fails:

~~~java
IntBinaryOperator subtract = (a, b) -> a - b;

System.out.println(subtract.applyAsInt(
    subtract.applyAsInt(20, 7), 3
)); // 10

System.out.println(subtract.applyAsInt(
    20, subtract.applyAsInt(7, 3)
)); // 16
~~~

Therefore, a lambda matching `IntBinaryOperator`'s signature **does not prove it is a valid reduction operator** for every `reduce` problem. The type guarantees call shape; algebraic laws must be verified separately.

## 7. `IntFunction<R>` and `ToIntFunction<T>`: Watch Conversion Direction

These two similarly named interfaces go in **opposite directions**:

\[
\operatorname{IntFunction<R>}: int\rightarrow R
\]

\[
\operatorname{ToIntFunction<T>}: T\rightarrow int
\]

### From `int` to an Object

~~~java
import java.util.function.IntFunction;

class PrimitiveToObject {
    record Label(String text, int priority) {}

    void demo() {
        IntFunction<Label> makeLabel =
            number -> new Label("Task-" + number, number);

        Label result = makeLabel.apply(7);

        System.out.println(result.text());     // Task-7
        System.out.println(result.priority()); // 7
    }
}
~~~

`IntFunction<Label>` takes `int` without a wrapper, yet **intentionally returns a `Label` object**. Primitive specialization does not mean "everything in the pipeline must be primitive."

### From an Object to `int`

~~~java
import java.util.List;
import java.util.function.ToIntFunction;

class ObjectToPrimitive {
    record Article(String title, int readingMinutes) {}

    void demo() {
        List<Article> articles = List.of(
            new Article("Intro", 5),
            new Article("Patterns", 8),
            new Article("Laws", 4)
        );

        ToIntFunction<Article> extractMinutes =
            Article::readingMinutes;

        int total = articles.stream()
            .mapToInt(extractMinutes)
            .sum();

        System.out.println(total); // 17
    }
}
~~~

The nice part is that the source remains `Stream<Article>` because each element holds multiple fields, yet **after extracting a primitive quantity** via `mapToInt`, the computation chain runs on `IntStream`.

### Selection Table by Input and Output

| Task | Suggested interface | Logical signature |
| --- | --- | --- |
| `String` to its length | `ToIntFunction<String>` | `String → int` |
| `int` to `String` | `IntFunction<String>` | `int → String` |
| Increment an `int` | `IntUnaryOperator` | `int → int` |
| Check if `int` is even | `IntPredicate` | `int → boolean` |
| Write an `int` to a device | `IntConsumer` | `int → void` |
| Supply an `int` on demand | `IntSupplier` | `() → int` |

If you only spot the word "Int" in an interface name without reading its method signature, it is easy to pick the wrong direction.

## 8. Primitive-to-Primitive: Avoiding Wrappers When Converting Numeric Types

Java provides specialized interfaces for converting between primitives:

~~~java
import java.util.function.IntToLongFunction;
import java.util.function.IntToDoubleFunction;
import java.util.function.DoubleToIntFunction;

class CrossPrimitive {
    void demo() {
        IntToLongFunction widen = value -> (long) value;
        IntToDoubleFunction toDouble = value -> value / 2.0;
        DoubleToIntFunction truncate = value -> (int) value;

        System.out.println(widen.applyAsLong(30));     // 30
        System.out.println(toDouble.applyAsDouble(5)); // 2.5
        System.out.println(truncate.applyAsInt(2.9));  // 2
    }
}
~~~

These interfaces help avoid going through `Integer`, `Long`, or `Double` as intermediate objects solely to convert numeric types.

**However, avoiding boxing does not erase numeric conversion rules:** casting `double → int` truncates fractional parts, saturates at representation bounds, or turns `NaN` into `0` under Java rules. `long → int` can lose high-order bits. To keep data accurate, **validate ranges or specify rounding rules** rather than treating primitive conversions as unconditionally safe.

Example of checked narrowing from `long`:

~~~java
import java.util.function.LongToIntFunction;

class CheckedNarrowing {
    LongToIntFunction safeInt = Math::toIntExact;

    void demo() {
        System.out.println(safeInt.applyAsInt(123L)); // 123

        // safeInt.applyAsInt(Long.MAX_VALUE);
        // Throws ArithmeticException when outside int range.
    }
}
~~~

`Math.toIntExact(long)` throws an exception when the value cannot be represented as `int`. If the application needs to represent errors as a `Result` value, wrap the check at an appropriate layer rather than letting exceptions fly across the pipeline.

## 9. `ToIntBiFunction` and `ObjIntConsumer`: Mixed Types

Not every computation takes only primitives. Some operations accept **two objects and compute a number**:

~~~java
import java.util.function.ToIntBiFunction;

class CombiningObjects {
    record Document(String title, int pages) {}

    void demo() {
        ToIntBiFunction<Document, Document> pageDifference =
            (left, right) -> left.pages() - right.pages();

        int difference = pageDifference.applyAsInt(
            new Document("A", 12),
            new Document("B", 7)
        );

        System.out.println(difference); // 5
    }
}
~~~

Here both parameters have reference type `Document`, while the result is `int` — no need to return `Integer`.

`ObjIntConsumer<T>` fits operations taking a target object alongside an `int`:

~~~java
import java.util.IntSummaryStatistics;
import java.util.function.ObjIntConsumer;

class MixedConsumer {
    void demo() {
        ObjIntConsumer<IntSummaryStatistics> appendValue =
            IntSummaryStatistics::accept;

        IntSummaryStatistics stats = new IntSummaryStatistics();
        appendValue.accept(stats, 4);
        appendValue.accept(stats, 9);

        System.out.println(stats.getSum());   // 13
        System.out.println(stats.getCount()); // 2
    }
}
~~~

The interface in the example has conceptual signature `(T, int) → void`. It uses a mutable statistics object within a controlled scope. **Using a primitive interface does not force callbacks to be pure**: `appendValue` intentionally mutates `stats`.

APIs like `IntStream.collect` use `ObjIntConsumer<R>` when accumulating primitive data into a controlled result container.

## 10. `IntStream`, `LongStream`, and `DoubleStream`

In addition to functional interfaces, Java provides **primitive streams**:

- `IntStream` for `int` elements.
- `LongStream` for `long` elements.
- `DoubleStream` for `double` elements.

They support `filter`, `map`, `sum`, `average`, `min`, `max`, and other aggregations without representing **every pipeline element** with a generic wrapper.

~~~java
import java.util.stream.IntStream;

class PrimitiveStreamBasics {
    void demo() {
        int result = IntStream.of(1, 2, 3, 4, 5, 6)
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .sum();

        System.out.println(result); // 4 + 16 + 36 = 56

        long count = IntStream.range(0, 10)
            .filter(n -> n % 3 == 0)
            .count();

        System.out.println(count); // 4: 0, 3, 6, 9
    }
}
~~~

`IntStream.filter` takes `IntPredicate`; `map` takes `IntUnaryOperator`; `sum` returns `int`. In numeric processing, you do not need `Stream<Integer>` just to access `map`.

### `range` and `rangeClosed`

~~~java
import java.util.stream.IntStream;

class Ranges {
    void demo() {
        int exclusive = IntStream.range(1, 4).sum();
        int inclusive = IntStream.rangeClosed(1, 4).sum();

        System.out.println(exclusive); // 1 + 2 + 3 = 6
        System.out.println(inclusive); // 1 + 2 + 3 + 4 = 10
    }
}
~~~

`range(startInclusive, endExclusive)` excludes the upper bound; `rangeClosed` includes it. For large datasets or bounds near `int` limits, check the numeric range and sum type carefully.

### Primitive Streams Are Not Long-Lived Storage Structures

A stream is a **pipeline for consuming data**, not an array you can traverse repeatedly at will. After a terminal operation such as `sum()`, a stream cannot be reused:

~~~java
import java.util.stream.IntStream;

class SingleUseStream {
    void demo() {
        IntStream values = IntStream.of(2, 3, 5);
        int total = values.sum(); // 10

        // values.count();
        // Cannot reuse an already-consumed stream;
        // may throw IllegalStateException.
    }
}
~~~

If multiple aggregations are required, create a fresh stream from the source, or use `summaryStatistics` to compute multiple metrics in a single pass.

## 11. Generic ↔ Primitive Boundaries in the Stream API

Programs often mix **business objects** with primitive quantities. Java offers explicit directional conversions:

| From | Conversion | Produces |
| --- | --- | --- |
| `Stream<T>` | `mapToInt(ToIntFunction<T>)` | `IntStream` |
| `Stream<T>` | `mapToLong(ToLongFunction<T>)` | `LongStream` |
| `Stream<T>` | `mapToDouble(ToDoubleFunction<T>)` | `DoubleStream` |
| `IntStream` | `mapToObj(IntFunction<R>)` | `Stream<R>` |
| `IntStream` | `mapToLong(IntToLongFunction)` | `LongStream` |
| `IntStream` | `mapToDouble(IntToDoubleFunction)` | `DoubleStream` |
| `IntStream` | `boxed()` | `Stream<Integer>` |

### Switch to Primitives Early When Subsequent Steps Only Need Numbers

~~~java
import java.util.List;

class LengthAggregation {
    long totalCharacters(List<String> texts) {
        return texts.stream()
            .mapToInt(String::length)
            .asLongStream()
            .sum();
    }

    void demo() {
        System.out.println(
            totalCharacters(List.of("Java", "FP", "API"))
        ); // 9
    }
}
~~~

`String::length` takes `String` and returns `int`, matching `ToIntFunction<String>` of `mapToInt`. Once lengths are extracted, the pipeline avoids creating an intermediate `Stream<Integer>`. We widen to `LongStream` so the sum has a larger range when character counts are large.

### Switch from Primitive to Object Only When Actually Needed

~~~java
import java.util.List;
import java.util.stream.IntStream;

class BuildLabels {
    List<String> labels() {
        return IntStream.rangeClosed(1, 3)
            .mapToObj(n -> "item-" + n)
            .toList();
    }
}
~~~

Here the final target is **strings**, so `mapToObj` matches the intent. There is no need to box `int` into `Integer` before creating `String`.

### `boxed()` Is an Intentional Boundary

~~~java
import java.util.List;
import java.util.stream.IntStream;

class BoxedCollection {
    List<Integer> firstFive() {
        return IntStream.rangeClosed(1, 5)
            .boxed()
            .toList();
    }
}
~~~

`boxed()` converts each `int` into reference type `Integer` inside `Stream<Integer>`. This can be **necessary** when an API requires `List<Integer>` or a generic collector. However, if the goal is merely sum, average, or extrema, boxing early and unboxing back creates unnecessary work.

Note that `Stream.toList()` in modern Java creates a list **that disallows modification via the List API**; do not expect `add` to succeed on that result.

## 12. `OptionalInt`, `OptionalLong`, and `OptionalDouble`: What When No Value Exists?

Not every aggregation with potentially empty input has a sensible numeric default. `IntStream.min()` or `IntStream.average()` may have **no value** when the stream is empty.

Java uses primitive optional variants:

~~~java
import java.util.OptionalInt;
import java.util.OptionalDouble;
import java.util.stream.IntStream;

class PrimitiveOptionals {
    void demo() {
        OptionalInt smallest = IntStream.of(5, 2, 9).min();
        OptionalInt missing = IntStream.empty().min();
        OptionalDouble average = IntStream.of(2, 4, 6).average();

        System.out.println(smallest.orElse(-1)); // 2
        System.out.println(missing.isPresent()); // false
        System.out.println(average.orElseThrow()); // 4.0
    }
}
~~~

`OptionalInt` avoids using `Optional<Integer>` just to represent the presence or absence of an `int`. Similarly, there are `OptionalLong` and `OptionalDouble`.

### Do Not Use a Sentinel If It Can Be a Valid Value

~~~java
OptionalInt result = IntStream.of(-1, 3).min();
// result holds -1; -1 cannot be interpreted as "no result".
~~~

If you pick `orElse(-1)`, make sure `-1` is a meaningful fallback under the contract; otherwise, **keep `OptionalInt`** until a layer with enough context handles the empty case.

### Do Not Assume `OptionalInt` Has the Full API of `Optional<T>`

`OptionalInt`, `OptionalLong`, and `OptionalDouble` lack many convenience transformations of `Optional<T>`; for example, Java 17 does not directly provide `OptionalInt.map(IntUnaryOperator)`. To transform an optional value, use the methods actually present on that type, write a small helper with `isPresent`/`getAsInt`, or convert via `Optional<Integer>` when generic APIs are required.

**Primitive optionals avoid wrappers in optional representation**, without automatically solving error-handling chains or missing-value logic.

## 13. Primitive Arrays and `List<Integer>`: Where Is the Data Stored?

A frequent source of overhead comes from **data storage representation**, not only callback signatures.

~~~java
import java.util.Arrays;
import java.util.List;

class DataRepresentations {
    void demo() {
        int[] primitiveArray = {1, 2, 3, 4};
        List<Integer> boxedList = List.of(1, 2, 3, 4);

        int sumPrimitive = Arrays.stream(primitiveArray).sum();
        int sumFromList = boxedList.stream()
            .mapToInt(Integer::intValue)
            .sum();

        System.out.println(sumPrimitive); // 10
        System.out.println(sumFromList);   // 10
    }
}
~~~

`int[]` stores an array of `int` values. `List<Integer>` stores **`Integer` references** according to the list implementation's structure; individual `Integer`s may be shared or cached, yet the `List` elements remain reference types.

If a large numeric dataset already lives in a `List<Integer>`, calling `stream().mapToInt(...)` lets **subsequent operations use primitives**, yet it does not erase the memory footprint and wrapper overhead **already present in the source**.

When compatible with the API, you can use:

~~~java
import java.util.stream.IntStream;

class PrimitiveArrayOutput {
    int[] squares(int maxExclusive) {
        return IntStream.range(0, maxExclusive)
            .map(n -> n * n)
            .toArray();
    }
}
~~~

`IntStream.toArray()` returns `int[]`, not `Integer[]` or `List<Integer>`. This is often the natural choice for a pure numeric batch destined for further primitive algorithms.

### Generics Do Not Accept Primitives as Type Arguments

Java does not allow `List<int>` or `Function<int, int>`:

~~~java
// Does not compile:
// List<int> values = ...;
// Function<int, int> mapping = ...;

List<Integer> values = List.of(1, 2, 3);
~~~

Variants like `IntStream`, `IntUnaryOperator`, and `OptionalInt` exist partly because **traditional Java generics only allow reference types as type arguments**. They give integer APIs explicit primitive paths, rather than serving as a complete replacement generic system.

## 14. Choosing `IntStream.collect` and `IntSummaryStatistics` Over Pointless Boxing

When you need **sum, count, min, max, and average** in one pass, `IntStream.summaryStatistics()` supplies statistical results:

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

class StatisticsExample {
    void demo() {
        IntSummaryStatistics stats = IntStream.of(3, 7, 11)
            .summaryStatistics();

        System.out.println(stats.getCount());   // 3
        System.out.println(stats.getSum());     // 21
        System.out.println(stats.getMin());     // 3
        System.out.println(stats.getMax());     // 11
        System.out.println(stats.getAverage()); // 7.0
    }
}
~~~

An important detail: `IntSummaryStatistics.getSum()` returns **`long`**, not `int`. It is safer than `IntStream.sum()` when sums can exceed `int` range, though `long` still has limits.

### Primitive `collect` Takes Specialized Accumulators

`IntStream.collect` has the conceptual form:

~~~java
<R> R collect(
    Supplier<R> supplier,
    ObjIntConsumer<R> accumulator,
    BiConsumer<R, R> combiner
);
~~~

Example building statistics:

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

class PrimitiveCollect {
    IntSummaryStatistics statistics(int[] data) {
        return IntStream.of(data)
            .collect(
                IntSummaryStatistics::new,
                IntSummaryStatistics::accept,
                IntSummaryStatistics::combine
            );
    }
}
~~~

`supplier` creates an accumulator, `accumulator` receives the accumulator and each `int`, and `combiner` merges two accumulators. Correctness when the stream is split or run in parallel depends on **combining rules**, including associativity and the conditions specified in the `collect` contract.

This example intentionally permits **local mutation within the accumulator** managed by the collection API. Functional programming does not require banning every mutation; what matters is not letting those updates leak into **uncontrolled shared state**.

### Do Not Pass a Generic `Collector` Directly to `IntStream`

~~~java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

class CollectToList {
    void demo() {
        // Incompatible:
        // IntStream.range(0, 3).collect(Collectors.toList());

        var boxed = IntStream.range(0, 3)
            .boxed()
            .collect(Collectors.toList());

        System.out.println(boxed); // [0, 1, 2]
    }
}
~~~

`IntStream.collect` takes three parameters `Supplier`/`ObjIntConsumer`/`BiConsumer`, unlike `Stream<T>.collect(Collector)`. When a generic collector is needed, convert intentionally via `boxed()`; when only `int[]` or primitive statistics are needed, prefer the primitive API directly.

## 15. Side Effects and Primitive Callbacks: Fast Types Do Not Imply Purity

An `IntUnaryOperator` can be pure:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = value -> value * value;
~~~

Yet it can also read or mutate external state:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

class StatefulOperator {
    private final AtomicInteger calls = new AtomicInteger();

    private final IntUnaryOperator addCallNumber = value ->
        value + calls.incrementAndGet();

    void demo() {
        System.out.println(addCallNumber.applyAsInt(10)); // 11
        System.out.println(addCallNumber.applyAsInt(10)); // 12
    }
}
~~~

Two calls with the same `10` return different results. `AtomicInteger` makes counter updates atomic, **not pure**.

This is particularly critical in the Stream API. Callbacks passed to `filter`, `map`, or `reduce` should adhere to **the operation's contract**, especially when switching a pipeline to `parallel()`:

~~~java
import java.util.stream.IntStream;

class PureParallelMapping {
    int[] squares() {
        return IntStream.range(1, 6)
            .parallel()
            .map(n -> n * n)
            .toArray();
    }
}
~~~

Here each `n → n*n` depends only on `n` and mutates no shared data. With an ordered stream, `toArray()` matches the stream's encounter order.

Conversely, writing to an external `ArrayList` inside a parallel `forEach` is a dangerous design:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

class UnsafeParallelSideEffect {
    List<Integer> unsafe() {
        List<Integer> results = new ArrayList<>();

        // Avoid: ArrayList is not safe for concurrent add calls.
        IntStream.range(0, 1_000)
            .parallel()
            .forEach(results::add);

        return results;
    }
}
~~~

`IntStream` cannot protect a mutable object captured by a callback. For producing a numeric sequence, `map(...).toArray()` or a contract-compliant `collect` usually expresses intent better.

### Do Not Assume Callbacks Run Exactly Once for Every Element

Some pipelines **short-circuit**, such as `anyMatch` or `findFirst`. With lazy stream evaluation, intermediate stages run only as demanded by the terminal operation. Therefore, recording mandatory business events in `map`/`filter` may result in events **not happening for unconsumed elements**.

Use primitive interfaces for transformations and checks, while managing I/O at explicit boundaries. Performance gains are no excuse to ignore side-effect contracts.

## 16. Primitive Arithmetic Still Requires Ensuring Correctness

Optimizing away boxing has no value if arithmetic overflows or rounds inconsistently with business rules.

### `int` Addition Can Overflow

~~~java
import java.util.stream.IntStream;

class OverflowExamples {
    void demo() {
        int wrapped = IntStream.of(
            Integer.MAX_VALUE, 1
        ).sum();

        long widened = IntStream.of(
            Integer.MAX_VALUE, 1
        ).asLongStream().sum();

        System.out.println(wrapped); // -2147483648
        System.out.println(widened); // 2147483648
    }
}
~~~

`IntStream.sum()` returns `int`, so the result can overflow under Java arithmetic. If business logic requires an exact integer sum within `long` limits, convert to `LongStream` **before summing**.

An `IntBinaryOperator` using `Math.addExact` can detect overflow:

~~~java
import java.util.function.IntBinaryOperator;

class ExactIntegerAdd {
    IntBinaryOperator safeAdd = Math::addExact;
}
~~~

When the result exceeds `int` range, `Math.addExact` throws `ArithmeticException` instead of silently wrapping. However, when using a throwing operator in parallel `reduce`, **the timing or sub-combination that fails** can depend on splitting; review error-handling contracts and pick numeric types suited to the problem.

### `double` Does Not Guarantee Strict Mathematical Associativity

~~~java
class FloatingPointOrder {
    void demo() {
        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        System.out.println((a + b) + c); // 1.0
        System.out.println(a + (b + c)); // 0.0
    }
}
~~~

Due to binary floating-point rounding, `double` addition **is not strictly associative**. Changing the reduction tree in a parallel pipeline can alter results in low-order digits even with zero boxing. A `DoubleStream.sum()` implementation may use compensated summation and need not equal a manual fold in a different order.

If exact decimal results with specific rounding rules are required, choose an appropriate numeric model such as `BigDecimal` in the computation layer. In that case, data is intentionally represented as objects; **do not cram every calculation into `double` just to avoid wrappers**.

### Type Conversions and `NaN`

`DoublePredicate` must handle special values if the input domain forbids them:

~~~java
import java.util.function.DoublePredicate;

class ValidMeasurement {
    DoublePredicate finiteAndNonNegative =
        value -> Double.isFinite(value) && value >= 0.0;

    void demo() {
        System.out.println(finiteAndNonNegative.test(2.5)); // true
        System.out.println(finiteAndNonNegative.test(Double.NaN)); // false
        System.out.println(
            finiteAndNonNegative.test(Double.POSITIVE_INFINITY)
        ); // false
    }
}
~~~

The core issue is **defining the valid value domain**. Using primitive specializations improves processing form, yet cannot replace validating that data meets requirements.

## 17. Measuring Performance: JIT, Warmup, GC, and Reliable Benchmarks

Boxing is a potential source of overhead, not a **guaranteed constant** across all programs:

- The JVM can inline lambdas and interface calls under favorable conditions.
- Wrappers may be reused from caches; JIT can eliminate some non-escaping allocations.
- If data already sits in `List<Integer>`, the source wrapper overhead remains.
- If an algorithm spends most of its time in I/O, switching `Function<Integer,Integer>` to `IntUnaryOperator` may produce no noticeable difference.
- Primitive streams also incur pipeline setup, splitting, and traversal overhead; for a few elements, a simple `for` loop may be more readable and no slower.

### Why Naive `nanoTime` Loops Easily Mislead

A hand-rolled benchmark can be skewed by:

- Missing **JIT warmup**.
- Dead-code elimination by the JVM if results are unused.
- Noise from GC, background load, or CPU frequency scaling.
- Input data and sizes unrepresentative of production workloads.
- Comparing two versions that differ in **algorithm**, not just boxing.

When optimization matters, use **JMH (Java Microbenchmark Harness)** or a proper benchmarking tool to control warmup, forking, result consumption, and experimental parameters.

### JMH Harness Example

The snippet below **requires adding JMH dependencies and build configuration**; it is not a JDK-only runnable example:

~~~java
import java.util.Arrays;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class PrimitiveBoxingBenchmark {
    @Param({"1000", "100000"})
    public int size;

    private int[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = IntStream.range(0, size).toArray();
    }

    @Benchmark
    public long primitivePipeline() {
        return Arrays.stream(data)
            .mapToLong(n -> n)
            .sum();
    }

    @Benchmark
    public long boxedPipeline() {
        return Arrays.stream(data)
            .boxed()
            .mapToLong(Integer::longValue)
            .sum();
    }
}
~~~

Both benchmarks compute the same sum, yet the second introduces an intermediate `Stream<Integer>`. **Do not pre-judge the numbers**: compilers and JVMs optimize differently across JDK versions, datasets, and flags. When reporting results, record JDK version, hardware specs, data sizes, timings, variance, and GC behavior if relevant.

The deciding factor remains **end-to-end impact**. A microbenchmark gain is unhelpful if it makes APIs harder to read, introduces arithmetic risks, or misses the real bottleneck in the system.

## 18. API Design: When to Specialize vs Keep Generic?

Suppose you are designing an API that transforms a batch of integers:

~~~java
import java.util.function.IntUnaryOperator;

class BatchTransforms {
    static int[] mapInts(
        int[] source,
        IntUnaryOperator transform
    ) {
        int[] result = new int[source.length];
        for (int i = 0; i < source.length; i++) {
            result[i] = transform.applyAsInt(source[i]);
        }
        return result;
    }
}
~~~

This signature fits well if:

- The actual input is `int[]`.
- The callback only needs `int → int`.
- Data volume is large enough or the path is hot enough that avoiding conversions matters.
- The API wants to make explicit that there are no `null` elements among the `int`s.

By contrast, if an API processes domain objects:

~~~java
import java.util.List;
import java.util.function.Function;

class DomainTransforms {
    record User(String name, boolean active) {}

    static <A, B> List<B> transformAll(
        List<A> source,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream().map(transform).toList();
    }
}
~~~

Generic `Function` communicates that the API supports **arbitrary object types**, and that flexibility outweighs locking everything into primitives.

### Selection Guidelines

| Question | If the answer is… | Prefer |
| --- | --- | --- |
| Is the input primarily `int[]`/`long[]`/`double[]`? | Yes | Primitive functional interfaces and primitive streams |
| Should the output be domain objects? | Yes | `IntFunction<R>` or `mapToObj` at the transition point |
| Are inputs objects, yet you want to extract numbers? | Yes | `ToIntFunction<T>`, `mapToInt` |
| Must the API handle diverse reference types? | Yes | `Function<T,R>`, `Predicate<T>` |
| Need a potentially absent numeric value? | Yes | `OptionalInt`/`OptionalLong`/`OptionalDouble` or an appropriate optional type |
| Facing a real memory/CPU bottleneck? | Yes, measured | Specialize the actual hot path |
| Does the code handle few elements and prioritize maintainability? | Yes | Prioritize clear domain expression first |

### Lambda Overloading Can Be Ambiguous

If two overloads differ only by functional interfaces taking similarly shaped callbacks, a lambda may **lack enough target-type information for the compiler to choose**:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class AmbiguousOverload {
    static void apply(IntUnaryOperator op) {
        System.out.println(op.applyAsInt(3));
    }

    static void apply(Function<Integer, Integer> fn) {
        System.out.println(fn.apply(3));
    }

    static void demo() {
        // Ambiguous: both target types accept a single-number lambda.
        // apply(x -> x + 1);

        IntUnaryOperator primitive = x -> x + 1;
        apply(primitive); // Selects IntUnaryOperator overload.
    }
}
~~~

Do not design redundant overloads merely to "optimize every primitive" if doing so frustrates callers. Sometimes a distinct method name like `mapInts` conveys intent much better.

## 19. Common Pitfalls When Reducing Boxing

### Pitfall 1 — Using a Primitive Stream Then Boxing Too Early

~~~java
// Just to compute the sum, no need to box back into Stream<Integer>:
int sum = IntStream.of(2, 3, 5).sum();

// Unnecessary intermediate wrappers for this goal:
int another = IntStream.of(2, 3, 5)
    .boxed()
    .mapToInt(Integer::intValue)
    .sum();
~~~

Both return `10`, yet the second performs type conversions that add no semantic value.

### Pitfall 2 — Thinking Primitive Interfaces Eliminate `null` Everywhere

`IntUnaryOperator` cannot receive `null` because its parameter is `int`. Yet a source `List<Integer>` can still hold `null`; an error can occur **at the unboxing boundary before the callback ever receives a primitive**:

~~~java
import java.util.Arrays;
import java.util.List;

class NullBoundary {
    void demo() {
        List<Integer> values = Arrays.asList(1, null, 3);

        // values.stream().mapToInt(Integer::intValue).sum();
        // Throws NullPointerException when encountering null.
    }
}
~~~

If `null` means "missing data," establish a rule to filter, fail, or use a proper representation **before unboxing**.

### Pitfall 3 — Using `==` to Compare Wrapper Values

~~~java
Integer a = Integer.valueOf(1000);
Integer b = Integer.valueOf(1000);

System.out.println(a.equals(b)); // true: equal by value.

// a == b compares reference identity, not numeric equality
// contract across all wrappers.
~~~

Wrappers can be cached, so `==` sometimes gives results that fool us into thinking it compares values. For two wrappers, use `equals` (handling null properly) or convert to primitives when appropriate for the domain.

### Pitfall 4 — Optimizing Boxing While Forgetting Overflow

`IntStream.sum()` can yield a result that is no longer the mathematical integer sum once it exceeds `int` range. For large totals, choose `LongStream`/`BigInteger` or an overflow-reporting mechanism **before** aggregating.

### Pitfall 5 — Creating Unnecessary Adapter Calls

Passing an `IntUnaryOperator` into a generic API may require an adapting lambda:

~~~java
import java.util.List;
import java.util.function.IntUnaryOperator;

class Adapters {
    void demo() {
        IntUnaryOperator doubleIt = n -> n * 2;
        List<Integer> input = List.of(2, 3, 4);

        List<Integer> output = input.stream()
            .map(n -> doubleIt.applyAsInt(n))
            .toList();

        System.out.println(output); // [4, 6, 8]
    }
}
~~~

`Stream<Integer>` still processes wrappers. To **genuinely run most of the pipeline on primitives**, use `input.stream().mapToInt(Integer::intValue).map(doubleIt).toArray()` if `int[]` is the desired result.

### Pitfall 6 — Using Logging Callbacks as a "Guaranteed Element Counter"

A stream may short-circuit or alter execution strategy, and callbacks may run on different threads when parallel. To count elements, use `count()`; to record information, design an explicit I/O step rather than relying on side effects in `peek` or `map`.

### Pitfall 7 — Treating Every Microbenchmark as the Final Word

JVM optimizations depend on context. Compare realistic data, GC, latency, and maintainability, not just one short loop benchmark. Prioritize **correctness and a clear profile** before sacrificing API design to save boxing.

## 20. Practice Exercises

The exercises below encourage predicting **input/output types**, primitive–wrapper conversions, and behavior before running code. Use Java 17 or later if supported by your environment.

### Exercise 1 — Choosing the Right Interface

For each signature, name the standard interface in `java.util.function`:

1. `int → boolean`.
2. `int → int`.
3. `String → int`.
4. `int → String`.
5. `(int, int) → int`.
6. `() → double`.
7. `(User, int) → void`.
8. `long → int`.

Explain why `IntFunction<R>` is not the right name for `String → int`, even though both mention "int."

### Exercise 2 — Comparing `Function` and `IntUnaryOperator`

Write two versions that double a number: `Function<Integer, Integer>` and `IntUnaryOperator`. For each, identify parameter/return types and where the compiler may insert boxing or unboxing. Explain why **you cannot count exact allocations just by reading source code**.

### Exercise 3 — Composing Predicates and Operators

Write `IntPredicate`s checking positive, even, and less than `100`. Compose them into a single predicate. Then write two `IntUnaryOperator`s adding `3` and multiplying by `4`; compare `a.andThen(b)` with `a.compose(b)` for input `5`.

### Exercise 4 — Extracting Numbers from Objects

Create a record `Book(String title, int pages)` and a sample `List<Book>`. Use `ToIntFunction<Book>` with `mapToInt` to compute total pages; switch to `LongStream` if a `long` total is desired. Contrast with using `map(Book::pages)` and a `Stream<Integer>`.

### Exercise 5 — Handling Empty Data

On `IntStream.empty()`, call `min()` and `average()`. Determine the result types, presence states, and how to handle absence **without using `-1` as an error sentinel** when `-1` could be valid data.

### Exercise 6 — Intentional Boxing

From the numbers `1..100`, produce:

- An `int[]` of squares using `IntStream.map(...).toArray()`.
- A `List<Integer>` of squares using `IntStream.boxed().toList()` after transformation.
- A `List<String>` formatted as `"n=..."` using `IntStream.mapToObj(...)`.

Analyze which boundary needs `Integer` wrappers and which only needs `String` objects.

### Exercise 7 — Large Sums and Type Overflow

Compute the sum of `Integer.MAX_VALUE` and `1` using `IntStream.sum()`, then using `asLongStream().sum()`. Explain why the two results differ. Try `Math.addExact` and describe how the API reports overflow.

### Exercise 8 — Primitive `collect` and Associativity

Use `IntStream.collect` with `IntSummaryStatistics::new`, `IntSummaryStatistics::accept`, and `IntSummaryStatistics::combine`. Compare with `summaryStatistics()`. Explain the role of `ObjIntConsumer` and why a combiner using subtraction is unsuitable for parallel statistics merging.

### Exercise 9 — Side Effects in Parallel Streams

Given `IntStream.range(0, 10_000).parallel()`. Compare writing results into an external `ArrayList` against using `map(...).toArray()`. Explain thread safety, encounter order, and why primitive specializations **do not automatically make callbacks pure**.

### Exercise 10 — Designing a Benchmark

Design a benchmark comparing summing an `int[]` via a primitive pipeline versus a pipeline passing through `Stream<Integer>`. Specify data setup, warmup, measurement iterations, result consumption, variance, GC, and JDK version. Explain why conclusions apply only to the measured workload and environment.

## 21. Checklist When Designing Primitive Processing Paths

Before choosing primitive specializations for an API or pipeline:

1. **Identify the real data types:** is the source `int[]`, `List<Integer>`, or objects with numeric fields?
2. **Read conversion direction:** `int → int`, `T → int`, `int → R`, or `(T, int) → void`?
3. **Pick the right functional interface:** avoid `Function<Integer,Integer>` out of habit if the interface only handles primitives.
4. **Place boxing boundaries explicitly:** `boxed()` when generic objects are truly needed; `mapToInt`/`mapToLong` when returning to numeric paths.
5. **Handle missing inputs:** can source data be `null`? Where could unboxing fail?
6. **Check numeric domains:** is there `int`/`long` overflow, `NaN`, infinity, or `double` precision error?
7. **Verify reduction laws:** does parallel `reduce` have associativity and a valid identity element?
8. **Keep callbacks clear on side effects:** do not mutate shared state inside `map`/`filter` just because the API allows it.
9. **Choose the right result shape:** `int[]`, `OptionalInt`, `IntSummaryStatistics`, `List<Integer>`, or a domain object?
10. **Measure before claiming it is faster:** check end-to-end impact, not just a single lambda invocation cost.

Not every application needs to switch to primitive streams. If most values are objects or datasets are small, generic APIs can be clearer and fast enough. If processing large volumes of primitive data or facing GC/boxing pressure, specialized variants are well worth considering.

## Key Takeaways

**Primitive functional interfaces in Java preserve the higher-order function model while avoiding passing `int`, `long`, and `double` through wrappers at every boundary.** Choose `IntPredicate` for conditions, `IntUnaryOperator` for `int → int`, `IntBinaryOperator` for reductions, `IntFunction<R>` for `int → R`, and `ToIntFunction<T>` for `T → int`. The `Long...` and `Double...` families carry analogous meanings.

`IntStream`, `LongStream`, `DoubleStream`, `OptionalInt`, and `mapToInt`/`mapToObj`/`boxed` help **control where conversions between primitives and objects happen**. However, **reducing boxing does not guarantee unconditional speedups**, nor does it replace rules about purity, associativity, shared state, numeric ranges, or error-handling policies. In software design, prioritize **accurate types, sound semantics, clear boundaries, and evidence-based measurement**, then optimize the paths that are genuinely expensive.
