# Primitive Variants to Avoid Boxing in Java

When using lambdas and Streams with numeric data, Java has two type worlds: **primitives** (`int`, `long`, `double`, etc.) and **reference types** like `Integer`, `Long`, `Double`. General functional interfaces (`Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`) use **generic type arguments**, and Java does not allow primitives directly there. Therefore, for some numeric operations, we either use wrapper objects or choose **primitive-specialized functional interfaces** in `java.util.function`.

This is not an outdated Java 8 trick: interfaces such as `IntUnaryOperator`, `ToIntFunction<T>`, and `IntPredicate`, together with `IntStream`, `LongStream`, and `DoubleStream`, remain used in modern Java, especially in computational pipelines with many elements. The goal is to **express the exact input/output types and reduce unnecessary boxing/unboxing conversions**; do not optimize blindly when data or APIs already require objects.

## 1. What are boxing and unboxing really?

**Boxing** converts a primitive value into its corresponding wrapper object, while **unboxing** extracts the primitive from the wrapper:

```java
int quantity = 5;
Integer boxed = quantity;   // autoboxing: int -> Integer
int restored = boxed;       // unboxing: Integer -> int
```

This is an **illustrative code snippet**, not a standalone program. In practice, wrappers are needed when storing `Integer` in a `List<Integer>`, passing to generic APIs, or representing `null`. Yet when an operation merely calculates numbers, repeated `int -> Integer -> int` conversions can add conversion work and memory pressure if objects are actually allocated. The JIT compiler can optimize some cases, so performance gains are **not an absolute guarantee for every program**.

Example:

```java
Function<Integer, Integer> squareBoxed = x -> x * x;
IntUnaryOperator squarePrimitive = x -> x * x;
```

These are two illustrative declarations requiring `import java.util.function.*;`. Both compute the square, yet their contracts differ:

- `Function<Integer,Integer>.apply(Integer)` accepts and returns a **wrapper**; multiplication in the body uses unboxing and the result may require boxing.
- `IntUnaryOperator.applyAsInt(int)` accepts and returns **`int`**, requiring no conversion to `Integer` along the interface's own primitive data path.

**You cannot write `Function<int, int>`:** generic type arguments in Java must be reference types. When keeping primitives along the processing path is desired, pick the appropriate specialization rather than trying to force primitives into generics.

## 2. Functional interface families for int, long, and double

`java.util.function` has many specializations; there is no need to memorize every name. Identify the **input type, parameter count, and result type** and locate the matching interface.

| Desired contract | Object/generic version | Common primitive specialization | SAM method |
| --- | --- | --- | --- |
| `int -> boolean` | `Predicate<Integer>` | `IntPredicate` | `boolean test(int)` |
| `long -> boolean` | `Predicate<Long>` | `LongPredicate` | `boolean test(long)` |
| `double -> boolean` | `Predicate<Double>` | `DoublePredicate` | `boolean test(double)` |
| `int -> void` | `Consumer<Integer>` | `IntConsumer` | `void accept(int)` |
| `long -> void` | `Consumer<Long>` | `LongConsumer` | `void accept(long)` |
| `double -> void` | `Consumer<Double>` | `DoubleConsumer` | `void accept(double)` |
| `() -> int` | `Supplier<Integer>` | `IntSupplier` | `int getAsInt()` |
| `() -> long` | `Supplier<Long>` | `LongSupplier` | `long getAsLong()` |
| `() -> double` | `Supplier<Double>` | `DoubleSupplier` | `double getAsDouble()` |
| `int -> int` | `UnaryOperator<Integer>` | `IntUnaryOperator` | `int applyAsInt(int)` |
| `long -> long` | `UnaryOperator<Long>` | `LongUnaryOperator` | `long applyAsLong(long)` |
| `double -> double` | `UnaryOperator<Double>` | `DoubleUnaryOperator` | `double applyAsDouble(double)` |
| `(int,int) -> int` | `BinaryOperator<Integer>` | `IntBinaryOperator` | `int applyAsInt(int,int)` |
| `(long,long) -> long` | `BinaryOperator<Long>` | `LongBinaryOperator` | `long applyAsLong(long,long)` |
| `(double,double) -> double` | `BinaryOperator<Double>` | `DoubleBinaryOperator` | `double applyAsDouble(double,double)` |

A few short examples, **purely illustrative** (require `import java.util.function.*;`):

```java
IntPredicate even = n -> n % 2 == 0;
LongPredicate positive = n -> n > 0;
DoublePredicate inRange = v -> v >= 0.0 && v <= 1.0;

IntConsumer show = System.out::println;
IntSupplier nextFixed = () -> 42;
IntUnaryOperator doubleIt = n -> n * 2;
LongBinaryOperator addLong = Long::sum;
DoubleUnaryOperator square = v -> v * v;
```

`IntPredicate.test`, `IntUnaryOperator.applyAsInt`, `DoubleUnaryOperator.applyAsDouble`, etc., show that Java uses **different method names** to express the exact result type. Do not call `apply` on `IntUnaryOperator` because it has `applyAsInt`. Do not call `get` on `IntSupplier` because it has `getAsInt`.

### What about other primitives?

Standard specializations in `java.util.function` primarily cover `int`, `long`, and `double`. There is no complete matching set for every `byte`, `short`, `char`, `float`, or `boolean`; predicates represent **boolean results** rather than a `BooleanUnaryOperator` in the standard library. Valid widening conversions (such as `char` or `short` to `int`) can be used when logic permits, though you must ensure semantics and output conversions yourself. If a specialized API genuinely needs other types, define a custom functional interface rather than assuming the JDK provides every variant.

## 3. Converting from object to primitive: ToIntFunction, ToLongFunction, ToDoubleFunction

Application inputs are often business objects, while the desired result is a primitive. This is the most practical group of specializations:

- `ToIntFunction<T>`: `int applyAsInt(T value)`.
- `ToLongFunction<T>`: `long applyAsLong(T value)`.
- `ToDoubleFunction<T>`: `double applyAsDouble(T value)`.

Example:

```java
ToIntFunction<String> length = String::length;
int size = length.applyAsInt("Lambda"); // 6
```

This is an illustrative snippet requiring `import java.util.function.ToIntFunction`. If written as `Function<String,Integer>`, the method reference output is still valid yet must adapt to the `Integer` wrapper. `ToIntFunction` states accurately that the result is `int`.

A domain object example:

```java
record Product(String name, long priceInCents) {}

ToLongFunction<Product> price = Product::priceInCents;
long cents = price.applyAsLong(new Product("Book", 1250L)); // 1250
```

This is an illustrative snippet requiring `import java.util.function.ToLongFunction` and placing the record/declaration at a valid location in a Java file. `record` was introduced in Java 16, making it suitable when compiling on Java 17+. If a project targets strictly Java 8, replace the record with a class and corresponding getter; **the `ToLongFunction` functional interface itself is still a Java 8 feature**.

**Choose the right unit:** `priceInCents` returns `long` because money is stored in the smallest integer unit; the example does not claim `long` suits every monetary workflow. For currency with fractional parts and rounding rules, `BigDecimal` with an explicit contract is typically used instead of arbitrarily switching to `double` just to use a primitive.

## 4. Converting from primitive to object: IntFunction, LongFunction, DoubleFunction

When the input is primitive yet the result is a reference type, use:

| Interface | Method | Example |
| --- | --- | --- |
| `IntFunction<R>` | `R apply(int value)` | Creating a label from an integer index |
| `LongFunction<R>` | `R apply(long value)` | Creating an object from a `long` timestamp |
| `DoubleFunction<R>` | `R apply(double value)` | Formatting a floating-point number into a string |

```java
IntFunction<String> label = n -> "item-" + n;
String text = label.apply(7); // "item-7"
```

This is an illustrative snippet requiring `import java.util.function.IntFunction`. Although the **`int` input** needs no boxing when calling `apply(7)`, the result is a `String` object by the nature of the problem. Using specializations does not mean every object in a pipeline disappears.

JDK APIs frequently use `IntFunction` in `IntStream.mapToObj` and object-array creation operations. When the output must be another primitive, switch to the group in the next section to avoid creating wrapper objects at the boundary.

## 5. Converting between primitives and two-argument interfaces

Type conversions or aggregations often have specific specializations:

- `IntToLongFunction`: `long applyAsLong(int)`.
- `IntToDoubleFunction`: `double applyAsDouble(int)`.
- `LongToIntFunction`: `int applyAsInt(long)`.
- `LongToDoubleFunction`: `double applyAsDouble(long)`.
- `DoubleToIntFunction`: `int applyAsInt(double)`.
- `DoubleToLongFunction`: `long applyAsLong(double)`.

```java
IntToLongFunction widen = n -> (long) n;
IntToDoubleFunction half = n -> n / 2.0;
LongToIntFunction narrow = n -> Math.toIntExact(n);
```

Illustrative snippet requiring `import java.util.function.*;`. `Math.toIntExact(long)` throws `ArithmeticException` if the `long` value lies outside the `int` range, which is safer than silent casting when data loss is a business error. With `DoubleToIntFunction`, converting `double` to `int` also requires policies for rounding, NaN, infinity, and out-of-range values; merely "avoiding boxing" is not enough for numerically accurate results.

When taking two objects and returning a primitive, `ToIntBiFunction<T,U>`, `ToLongBiFunction<T,U>`, and `ToDoubleBiFunction<T,U>` express the exact contract:

```java
ToIntBiFunction<String, String> totalLength =
        (a, b) -> a.length() + b.length();
```

This is an illustration requiring `java.util.function.ToIntBiFunction`. Both inputs are objects, yet the result is `int`.

When taking one object and one primitive as input, the JDK provides `ObjIntConsumer<T>`, `ObjLongConsumer<T>`, and `ObjDoubleConsumer<T>`:

```java
ObjIntConsumer<StringBuilder> appendNumber =
        (builder, number) -> builder.append(number);
```

This is an illustration requiring `java.util.function.ObjIntConsumer`. `StringBuilder.append(int)` supports primitive `int` directly without converting to `Integer` just to append text. However, it **mutates the StringBuilder's state**, so this is an intentional side-effecting action; do not use it to replace pure transformations in a Stream with shared state.

## 6. Primitive Streams: keeping numeric operations unboxed

General `Stream<T>` carries **object references**. Java provides `IntStream`, `LongStream`, and `DoubleStream` to handle the three common primitives. This enables `sum`, `average`, `min`, `max`, `summaryStatistics`, and primitive transformations without forcing each element through wrapper objects in those steps.

Example computing total length:

```java
List<String> names = List.of("An", "Binh", "Chi");
int total = names.stream()
        .mapToInt(String::length)
        .sum();
// total = 2 + 4 + 3 = 9
```

This is an illustrative snippet requiring `import java.util.List;`. `mapToInt` takes `ToIntFunction<? super String>` and returns an `IntStream`. Using `map(String::length)` produces a `Stream<Integer>`; summing those values in an object pipeline could cause unnecessary boxing/unboxing.

### map, mapToInt, mapToLong, mapToDouble

| Source | Transformation | Result |
| --- | --- | --- |
| `Stream<Person>` | `map(Person::name)` | `Stream<String>` |
| `Stream<Person>` | `mapToInt(Person::age)` | `IntStream` |
| `Stream<Person>` | `mapToLong(Person::id)` | `LongStream` |
| `Stream<Person>` | `mapToDouble(Person::score)` | `DoubleStream` |
| `IntStream` | `map(n -> n * n)` | `IntStream` |
| `IntStream` | `mapToLong(n -> n)` | `LongStream` |
| `IntStream` | `mapToObj(n -> "id=" + n)` | `Stream<String>` |

`Person` is an illustrative domain type, not a built-in JDK class. The key point is that **`map` means different things depending on the source type**: `Stream<T>.map` accepts `Function<T,R>`, whereas `IntStream.map` accepts `IntUnaryOperator`.

```java
int[] squares = IntStream.rangeClosed(1, 5)
        .map(n -> n * n)
        .toArray();
// [1, 4, 9, 16, 25]
```

This is an illustrative snippet requiring `java.util.stream.IntStream`. `IntStream.rangeClosed(1,5)` emits values `1` through `5` **inclusive of 5**; `range(1,5)` emits only `1` through `4`. `toArray()` returns `int[]`, not `Integer[]`.

### boxed(): returning to the object world when needed

```java
List<Integer> numbers = IntStream.rangeClosed(1, 3)
        .boxed()
        .collect(Collectors.toList());
```

Illustrative snippet requiring `List`, `IntStream`, and `Collectors`. `boxed()` converts an `IntStream` into a `Stream<Integer>`. This is an **explicit boxing** step to integrate with generic collection APIs. Boxing here is necessary if the data genuinely requires a `List<Integer>`; primitive specializations give you control over where boxing occurs, rather than banning wrappers everywhere.

If you need primitive array data, prefer `int[] values = intStream.toArray();` rather than `List<Integer>` just to store numbers. If the input is already a `List<Integer>`, `mapToInt(Integer::intValue)` still has to unbox the existing wrappers; it cannot erase prior object allocation costs.

### OptionalInt, OptionalLong, OptionalDouble

`min()`, `max()`, and `average()` on primitive streams return corresponding Optional types because a Stream may be **empty**:

```java
OptionalInt maximum = IntStream.of(5, 8, 2).max();
int max = maximum.orElse(0); // 8

OptionalDouble mean = IntStream.of(5, 7, 9).average();
double average = mean.orElse(0.0); // 7.0
```

This is an illustrative snippet requiring `java.util.OptionalInt`, `java.util.OptionalDouble`, and `java.util.stream.IntStream`. Primitive Optionals avoid wrapping the result in `Optional<Integer>` or `Optional<Double>`. However, `orElse(0)` or `orElse(0.0)` is a **business policy**, not universally valid: for an empty list, "no average" may differ from "average is 0". When you need to distinguish them, check `isPresent()`/`isEmpty()` or handle `OptionalInt`/`OptionalDouble` appropriately.

## 7. Composing logic with primitive operators and predicates

Specializations are not just primitive signatures; many interfaces also provide default/static methods for composing operations just like the generic versions.

```java
IntUnaryOperator plusTwo = n -> n + 2;
IntUnaryOperator triple = n -> n * 3;

IntUnaryOperator step1 = plusTwo.andThen(triple);
IntUnaryOperator step2 = plusTwo.compose(triple);

// step1.applyAsInt(4) = (4 + 2) * 3 = 18
// step2.applyAsInt(4) = 4 * 3 + 2 = 14
```

This is an illustration requiring `java.util.function.IntUnaryOperator`. `andThen` runs the current operator then the subsequent one; `compose` runs the argument operator first. You can use `IntUnaryOperator.identity()` when an identity transformation is needed. Avoid bouncing back and forth between `Integer` and `int` just to compose numeric functions.

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;
IntPredicate positiveEven = positive.and(even);

// positiveEven.test(4) == true
// positiveEven.test(-2) == false
```

This is an illustration requiring `IntPredicate`. `and` and `or` short-circuit just like Java logical operators; `negate` inverts the predicate. Keep predicates focused on **boolean results** rather than hiding external state mutations inside their bodies.

## 8. Benefits, limits, and misconceptions about performance

**Well-founded benefits:**

- Signatures accurately communicate primitive vs. object values; callers cannot pass `null` into an `int`, `long`, or `double` parameter.
- Calculation paths can avoid unnecessary boxing/unboxing and intermediate objects.
- Primitive streams offer convenient numeric reductions such as `sum`, `average`, and `summaryStatistics`.
- In pipelines with many elements or hot loops, reducing conversion overhead **can** be meaningful.

**Limits you must know:**

1. **Not a guaranteed speedup:** JIT compilation, escape analysis, dataset size, CPU caches, branches, hardware, and algorithms all matter. When performance matters, benchmark properly (e.g., with JMH) and evaluate allocation/GC under realistic workloads.
2. **Does not remove boxing at API boundaries:** `List<Integer>`, `Map<Integer, ...>`, `Stream<Integer>`, or nullable fields still use wrappers. `ObjIntConsumer<List<Integer>>` can accept an unboxed `int` at the call site, yet calling `list.add(n)` still boxes it to store in the list.
3. **Primitive streams do not automatically make queries faster:** pick the right data structure and algorithm first; Stream pipelines can add overhead compared to simple loops over arrays.
4. **Primitives do not fix arithmetic bugs:** `int` and `long` can overflow; `double` is binary floating point, unsuitable for all decimal rounding needs.
5. **API readability remains critical:** a simple transformation over a few values should not be twisted into a convoluted operator chain merely to avoid one boxing conversion.

### Overflow vs. boxing example

```java
int wrapped = IntStream.of(Integer.MAX_VALUE, 1).sum();
// wrapped == Integer.MIN_VALUE due to int overflow

long widened = IntStream.of(Integer.MAX_VALUE, 1)
        .mapToLong(n -> n)
        .sum();
// widened == 2147483648L
```

Illustrative snippet requiring `IntStream`. `mapToLong` widens each number before summing, so the sum here fits within `long`; it is not a "cure" for all overflows if the `long` sum also exceeds limits. For mathematical safety, choose types and range checks based on real value domains.

### Do not call boxed() only to unbox immediately

```java
// AVOID if the goal is just the sum:
int sum = IntStream.rangeClosed(1, 10)
        .boxed()
        .mapToInt(Integer::intValue)
        .sum();

// CLEARER: stay primitive throughout the calculation:
int directSum = IntStream.rangeClosed(1, 10).sum();
```

This is an illustrative example. Both give `55`. Java may optimize part of the first case, yet the second version states intent clearly and avoids pointless conversions in the API model.

## 9. Complete runnable program on Java 17+

The following program demonstrates: primitive operator/predicate/consumer/supplier, `ToIntFunction`, `IntFunction`, type conversions, `ObjIntConsumer`, primitive streams, boxed boundaries, and widening `int` to `long` for safe summation. No external libraries are needed.

Save as **PrimitiveFunctionalDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.OptionalDouble;
import java.util.function.DoubleUnaryOperator;
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.IntPredicate;
import java.util.function.IntSupplier;
import java.util.function.IntUnaryOperator;
import java.util.function.IntToDoubleFunction;
import java.util.function.ObjIntConsumer;
import java.util.function.ToIntFunction;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class PrimitiveFunctionalDemo {
    public static void main(String[] args) {
        IntPredicate even = n -> n % 2 == 0;
        IntUnaryOperator timesTen = n -> n * 10;
        IntBinaryOperator add = Integer::sum;

        int filteredSum = IntStream.rangeClosed(1, 6)
                .filter(even)
                .map(timesTen)
                .sum();
        System.out.println("Even x10 sum: " + filteredSum);
        System.out.println("Reduced: " +
                IntStream.of(2, 4, 6).reduce(0, add));

        IntSupplier answer = () -> 42;
        System.out.println("Supplier: " + answer.getAsInt());

        ToIntFunction<String> length = String::length;
        IntFunction<String> label = n -> "item-" + n;
        System.out.println("Length: " + length.applyAsInt("Java"));
        System.out.println("Label: " + label.apply(7));

        List<String> names = Arrays.asList("An", "Binh", "Chi");
        int totalNameLength = names.stream()
                .mapToInt(length)
                .sum();
        System.out.println("Name lengths: " + totalNameLength);

        IntToDoubleFunction half = n -> n / 2.0;
        System.out.println("Half of 7: " + half.applyAsDouble(7));

        DoubleUnaryOperator addTenPercent = value -> value * 1.10;
        System.out.printf(Locale.ROOT, "Price: %.2f%n",
                addTenPercent.applyAsDouble(20.0));

        StringBuilder builder = new StringBuilder("id=");
        ObjIntConsumer<StringBuilder> append = (b, n) -> b.append(n);
        append.accept(builder, 42);
        System.out.println(builder);

        OptionalDouble average = IntStream.of(10, 20, 30).average();
        System.out.println("Average: " + average.orElse(0.0));

        int[] squares = IntStream.rangeClosed(1, 5)
                .map(n -> n * n)
                .toArray();
        System.out.println("Squares: " + Arrays.toString(squares));

        List<Integer> boxed = IntStream.rangeClosed(1, 3)
                .boxed()
                .collect(Collectors.toList());
        System.out.println("Boxed: " + boxed);

        long safeSum = IntStream.of(Integer.MAX_VALUE, 1)
                .mapToLong(n -> n)
                .sum();
        System.out.println("Widened sum: " + safeSum);
    }
}
```

Compile and run with JDK 17+:

```bash
javac PrimitiveFunctionalDemo.java
java PrimitiveFunctionalDemo
```

**Standard output:**

```text
Even x10 sum: 120
Reduced: 12
Supplier: 42
Length: 4
Label: item-7
Name lengths: 9
Half of 7: 3.5
Price: 22.00
id=42
Average: 20.0
Squares: [1, 4, 9, 16, 25]
Boxed: [1, 2, 3]
Widened sum: 2147483648
```

**Why does it produce this output?**

1. `IntStream.rangeClosed(1,6)` generates `1..6`. `IntPredicate` keeps `2,4,6`, `IntUnaryOperator` multiplies by ten, and `sum()` returns `20 + 40 + 60 = 120`.
2. `IntBinaryOperator` sums the numbers in `reduce(0, add)`, yielding `12`; this is a reduction with initial seed `0`.
3. `IntSupplier` returns a constant `int` `42`; `ToIntFunction<String>` reads the length of `"Java"` as `4`, and `IntFunction<String>` builds `"item-7"`.
4. `List<String>.stream().mapToInt(length).sum()` yields `2 + 4 + 3 = 9`; the summing pipeline remains primitive.
5. `IntToDoubleFunction` returns `3.5` from `7 / 2.0`. `DoubleUnaryOperator` multiplies `20.0` by `1.10`; `printf(Locale.ROOT, "%.2f%n", ...)` prints `22.00` consistently with a decimal point.
6. `ObjIntConsumer<StringBuilder>` appends `42` to the builder, which is an object mutation at a clearly specified boundary.
7. `average()` returns an `OptionalDouble` containing `20.0`; `IntStream.toArray()` returns `int[]`; `boxed()` converts to `Stream<Integer>` before `Collectors.toList()`.
8. `mapToLong(n -> n)` widens both numbers to `long` before adding, so `Integer.MAX_VALUE + 1` is represented as `2147483648` instead of overflowing in `int`.

## 10. Common mistakes when applying specializations

### Mistake: wrong method name

```java
IntUnaryOperator twice = n -> n * 2;
// WRONG: twice.apply(4)
// RIGHT:
int result = twice.applyAsInt(4);
```

Illustrative snippet requiring `IntUnaryOperator` imported. Check the exact SAM signature; families like `IntFunction<R>` and `IntUnaryOperator` have different names (`apply` vs. `applyAsInt`).

### Mistake: thinking primitives can be generic type arguments

```java
// WRONG: Function<int, int> f = n -> n + 1;
// RIGHT when avoiding boxing at the interface:
IntUnaryOperator f = n -> n + 1;
```

Generic type arguments must be reference types. If an API requires `Function<Integer,Integer>`, you must abide by that contract; you cannot pass `IntUnaryOperator` directly without an adaptation step.

### Mistake: modifying the source list inside a Stream

```java
// AVOID: never interfere with the Stream source during traversal.
List<Integer> items = new java.util.ArrayList<>(
        Arrays.asList(1, 2, 3));
items.stream().mapToInt(n -> {
    items.remove(n);
    return n;
}).sum();
```

This is an **anti-pattern example, not for runnable programs**. Stream behavioral parameters must be non-interfering; moreover, `ArrayList` is not safe for concurrent modification. Use transformations that do not mutate the source, collectors, or an appropriate in-place collection operation outside the active pipeline.

### Mistake: using a boxed Stream and assuming boxing is gone

```java
List<Integer> values = IntStream.range(0, 3)
        .boxed()
        .collect(Collectors.toList());
```

Illustrative snippet requiring `List`, `IntStream`, and `Collectors`. `List<Integer>` holds wrappers rather than raw `int` elements; boxing still occurs at the conversion point per the type model. This can be the right design if downstream APIs require `List<Integer>`.

### Mistake: confusing integer division and floating-point division

```java
IntToDoubleFunction wrongHalf = n -> n / 2;
IntToDoubleFunction correctHalf = n -> n / 2.0;
// wrongHalf.applyAsDouble(7) == 3.0
// correctHalf.applyAsDouble(7) == 3.5
```

Illustrative snippet requiring `IntToDoubleFunction`. A `double` return type does not retroactively change an `int / int` integer division performed beforehand.

### Mistake: believing primitives always solve performance problems

With a handful of elements, code complexity costs can outweigh boxing savings. When an API ultimately must create `Integer` instances or store objects, boxing has not vanished. Choose primitive types for **exact output contracts and numeric data**, then use benchmarks/measurements to draw conclusions about performance optimizations.

## 11. Checklist and practice exercises

**Checklist when choosing a functional interface:**

1. Is the input `int`, `long`, or `double`? If so, prefer the matching specialization at calculation boundaries.
2. Is the result a primitive or an object? Distinguish `IntFunction<R>` from `ToIntFunction<T>` and `IntUnaryOperator`.
3. Are there two inputs? Check `IntBinaryOperator`, `ToIntBiFunction`, or `ObjIntConsumer` per the contract.
4. Use `Stream<T>` or `IntStream`/`LongStream`/`DoubleStream`? Are there unnecessary `boxed()` or unboxing steps?
5. Could the result be empty? Use `OptionalInt`/`OptionalLong`/`OptionalDouble` and a meaningful default policy.
6. Is there a risk of overflow, precision loss, or side effects in callbacks? Primitives optimize representation, not business correctness.
7. For large workloads, did you measure benchmarks/GC/allocations to confirm benefits instead of guessing?

**Exercise 1 — filter and sum:** Using `IntStream.rangeClosed(1, 10)`, `IntPredicate` keeping numbers divisible by 3, then compute the sum of squares using `IntUnaryOperator`. Answer: `3² + 6² + 9² = 126`.

**Exercise 2 — object to primitive:** From a `List<String>` containing `"A"`, `"Java"`, `"Lambda"`, write a `ToIntFunction<String>` extracting length and run `mapToInt(...).average()`. Compute the average length: `(1 + 4 + 6) / 3.0 = 3.666...`. Define a policy for an empty list.

**Exercise 3 — primitive to object:** Use `IntStream.range(1, 4).mapToObj(n -> "id-" + n)` to build a `List<String>`; identify the exact output type and explain why `String` objects are still created.

**Exercise 4 — operator order:** Given `IntUnaryOperator multiply = n -> n * 5` and `plusOne = n -> n + 1`, compute `multiply.andThen(plusOne).applyAsInt(2)` and `multiply.compose(plusOne).applyAsInt(2)`. Answers: `11` and `15`.

**Exercise 5 — overflow:** Why does `IntStream.of(Integer.MAX_VALUE, 1).sum()` not produce `2147483648`? Fix it with `mapToLong(n -> n).sum()`, and explain when `BigInteger` or checked arithmetic is necessary.

### Official references

- [Java SE 25: java.util.function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 25: IntUnaryOperator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/IntUnaryOperator.html)
- [Java SE 25: ToIntFunction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/ToIntFunction.html)
- [Java SE 25: IntStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html)
- [Java SE 25: Stream.mapToInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#mapToInt(java.util.function.ToIntFunction))
- [Java SE 25: OptionalInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html)
