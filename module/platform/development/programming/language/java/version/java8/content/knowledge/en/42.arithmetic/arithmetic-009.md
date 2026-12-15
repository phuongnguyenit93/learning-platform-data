# Java Arithmetic: `sum`, `min`, and `max` as Functional Operators

**Parent topic:** Arithmetic. **Subject:** Understand and properly use the static methods `sum`, `min`, and `max` on `Integer`, `Long`, `Double`, and `Float` as **binary operator functions**. The focus is on method references (`Integer::sum`, `Long::max`, `Double::min`…), the functional interfaces `IntBinaryOperator`/`LongBinaryOperator`/`DoubleBinaryOperator`/`BinaryOperator<T>`, `Stream.reduce`, merge functions in `Map.merge`/`Collectors.toMap`, and `Arrays.parallelPrefix`; choosing the right identity, avoiding empty-set pitfalls, integer overflow, and floating-point arithmetic nuances.

**Version scope:** The static `sum`/`min`/`max` methods on integer/floating-point wrappers were added in **Java 8** and remain standard supported APIs today. All standalone Java examples in this lesson compile with **JDK 17+**. The goal is to master mechanisms still applicable in current Java without relying on deprecated APIs.

> **Summary:** `Integer::sum` is shorthand for the two-parameter function `(a,b) -> a+b`; `Integer::min` is `(a,b) -> Math.min(a,b)`; `Integer::max` is equivalent to `(a,b) -> Math.max(a,b)`. They **do not iterate collections on their own, hold state, or spawn threads**. Rather, `reduce`, `merge`, or `parallelPrefix` invokes that operator to accumulate or combine values. Choosing the **right type**, the **right identity**, and understanding **arithmetic semantics** determines the outcome; a method reference is merely syntax for passing an operation where a callback is expected.

## 1. Binary functions: from ordinary syntax to method references

If two values `a` and `b` are both `int`, Java can compute:

```java
int add = a + b;
int smaller = Math.min(a, b);
int larger = Math.max(a, b);
```

This is an **illustrative snippet inside a method**; `a` and `b` must be declared.

Since Java 8, static methods are also available:

```java
int add = Integer.sum(a, b);
int smaller = Integer.min(a, b);
int larger = Integer.max(a, b);
```

These three calls return the same results as their operator/`Math` counterparts. The major advantage of these static methods is not speed when computing `a + b`, but the ability to **pass a method reference**:

```java
IntBinaryOperator addOperator = Integer::sum;
IntBinaryOperator minOperator = Integer::min;
IntBinaryOperator maxOperator = Integer::max;
```

Here `addOperator`, `minOperator`, and `maxOperator` are **function objects** that can be passed to any API expecting `IntBinaryOperator`.

They are equivalent to:

```java
IntBinaryOperator addOperator = (left, right) -> left + right;
IntBinaryOperator minOperator =
        (left, right) -> Math.min(left, right);
IntBinaryOperator maxOperator =
        (left, right) -> Math.max(left, right);
```

**Not a closure holding an accumulator:** `Integer::sum` **does not remember** previous values; each time it is called, it computes a result solely from its two current operands. `IntStream.reduce` is what orchestrates the chain of combinations.

### 1.1. Signatures the compiler relies on

| Wrapper | `sum` | `min` | `max` | Result type |
| --- | --- | --- | --- | --- |
| `Integer` | `static int sum(int,int)` | `static int min(int,int)` | `static int max(int,int)` | `int` |
| `Long` | `static long sum(long,long)` | `static long min(long,long)` | `static long max(long,long)` | `long` |
| `Double` | `static double sum(double,double)` | `static double min(double,double)` | `static double max(double,double)` | `double` |
| `Float` | `static float sum(float,float)` | `static float min(float,float)` | `static float max(float,float)` | `float` |

All four wrappers provide these methods in current Java. No equivalent `Byte::sum` or `Short::sum` exists; with `byte`/`short`, Java arithmetic typically performs **numeric promotion** to `int`, so you can convert to `IntStream`/`IntBinaryOperator` as needed.

**Note on `Math`:** `Math.min`/`Math.max` also have primitive overloads; both forms are valid. `Integer::sum` cleanly references `int` addition, whereas `Math::addExact` is **overflow-checked** addition, **not** identical in behavior to `Integer::sum`.

### 1.2. Meaning of `::`

`Integer::sum` **does not invoke** `sum` at the site where it is written. It is a method-reference expression matched by the compiler to a **target functional interface**. For example:

```java
IntBinaryOperator op = Integer::sum;

int result = op.applyAsInt(7, 5); // 12
```

This is code inside a method. Writing `Integer.sum(7,5)` computes immediately; writing `Integer::sum` **passes a function to be called later**.

Ordinarily you cannot write `var op = Integer::sum;` because a method reference requires a target type for functional type inference (Java 17 still requires an appropriate target context). Declare `IntBinaryOperator`, `BinaryOperator<Integer>`, or pass it directly to a method with a clear functional interface parameter.

## 2. Matching functional interfaces

| Interface | Abstract method | Data shape | Example |
| --- | --- | --- | --- |
| `IntBinaryOperator` | `int applyAsInt(int,int)` | Two `int`s, returns `int` | `Integer::sum` |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Two `long`s | `Long::min` |
| `DoubleBinaryOperator` | `double applyAsDouble(double,double)` | Two `double`s | `Double::max` |
| `BinaryOperator<T>` | `T apply(T,T)` | Two objects of same type `T` | `Integer::sum` when `T=Integer` |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Two potentially different input types | Can accept a compatible method reference |

Primitive-specialized interfaces avoid **boxing/unboxing** overhead, especially over large numeric arrays or primitive streams. `BinaryOperator<Integer>` works with `Integer` objects; `Integer.sum(int,int)` can still be adapted via input unboxing and result boxing.

Example:

```java
import java.util.function.BinaryOperator;
import java.util.function.IntBinaryOperator;

IntBinaryOperator primitive = Integer::sum;
BinaryOperator<Integer> boxed = Integer::sum;

int x = primitive.applyAsInt(2, 3);
Integer y = boxed.apply(2, 3);
```

**This snippet sits inside a class/method** (do not place `import` statements inside a method body in real code). The results are `x == 5` and `y == 5`.

### 2.1. Do not confuse `BinaryOperator` with `Comparator`

`BinaryOperator<Integer> max = Integer::max` returns **the larger value** of two values. `Comparator<Integer>` returns a **negative/0/positive** `int` indicating the ordering relation between two objects. The two interfaces have different logical contracts even though both take two inputs.

`Integer::compare` fits `Comparator<Integer>`; `Integer::max` fits `BinaryOperator<Integer>` or `IntBinaryOperator`. Never substitute one for the other casually.

### 2.2. A method reference is not equivalent to an arbitrary stateful lambda

`Integer::sum` has no side effects and holds no mutable state. A lambda such as `(a,b) -> { counter++; return a+b; }` is **not equivalent in safety**, especially in parallel streams. `reduce` accumulators must satisfy the stateless/non-interfering/associative contract; side effects on shared variables cause data races and schedule-dependent outcomes.

When you only need primitive addition, min, or max, built-in methods are cleaner and easier to verify than custom callbacks.

## 3. Java 17+ example: primitive and boxed operators

Create **`ArithmeticOperatorsDemo.java`**:

```java
import java.util.function.BinaryOperator;
import java.util.function.DoubleBinaryOperator;
import java.util.function.IntBinaryOperator;
import java.util.function.LongBinaryOperator;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class ArithmeticOperatorsDemo {
    public static void main(String[] args) {
        int[] numbers = {8, -3, 5, 10};

        IntBinaryOperator sum = Integer::sum;
        IntBinaryOperator min = Integer::min;
        IntBinaryOperator max = Integer::max;

        System.out.println("Integer sum: "
                + IntStream.of(numbers).reduce(0, sum));
        System.out.println("Integer min: "
                + IntStream.of(numbers).reduce(
                        Integer.MAX_VALUE, min));
        System.out.println("Integer max: "
                + IntStream.of(numbers).reduce(
                        Integer.MIN_VALUE, max));

        LongBinaryOperator longSum = Long::sum;
        System.out.println("Long sum: "
                + LongStream.of(2_000_000_000L,
                        2_000_000_000L)
                        .reduce(0L, longSum));

        DoubleBinaryOperator doubleSum = Double::sum;
        System.out.println("Double sum: "
                + DoubleStream.of(3.5, -2.0, 4.25)
                        .reduce(0.0, doubleSum));

        BinaryOperator<Integer> boxedMax = Integer::max;
        System.out.println("Boxed max: "
                + boxedMax.apply(9, 12));

        System.out.println("Float sum: "
                + Float.sum(1.25f, 2.50f));
    }
}
```

Compile and run:

```bash
javac --release 17 ArithmeticOperatorsDemo.java
java ArithmeticOperatorsDemo
```

**Deterministic stdout:**

```text
Integer sum: 20
Integer min: -3
Integer max: 10
Long sum: 4000000000
Double sum: 5.75
Boxed max: 12
Float sum: 3.75
```

**Analysis:**

- Sum `8 + (-3) + 5 + 10 = 20`.
- Min is `-3`; max is `10`.
- Two `2_000_000_000L` values sum to `4_000_000_000L`, exceeding `int` yet fitting within `long`.
- Sum `3.5 - 2.0 + 4.25 = 5.75` is exact in this small binary-representable example.
- `BinaryOperator<Integer>` accepts two `Integer`s, while `IntBinaryOperator` uses `int`. Both work with `Integer::max` in the right context.
- `Float::sum` is also a current API; the last line calls `Float.sum` directly to show the `float` overload exists.

**This example demonstrates operator contracts and reducers**, not a benchmark claiming method references outperform lambdas. Compiler/runtime optimizations vary, so prioritize clarity and appropriate data types first.

## 4. `reduce`: operators, identities, and associativity

`IntStream.reduce(identity, op)` combines elements into one result using binary operator `op`. For a stream of `x1, x2, x3`, the typical sequential evaluation of a sum is:

```text
result = identity
result = op(result, x1)
result = op(result, x2)
result = op(result, x3)
...
```

However, **the Stream API does not require reductions to run sequentially**, especially with `parallel()`. Hence algebraic properties matter:

1. **Associative:** `op(op(a,b),c)` must yield results compatible with `op(a,op(b,c))`.
2. **Identity:** `op(identity,x) == x` for every `x` in the domain, symmetrically per the operator's contract.
3. **Stateless/non-interfering:** the function neither depends on nor mutates shared external mutable state.
4. **Right type and semantics:** addition can overflow or accumulate floating-point rounding drift even when the types compile cleanly.

`sum`, `min`, and `max` on `int` are valid combiners provided `int` overflow semantics are acceptable. For `double`, addition is **not strictly associative** due to rounding; see the dedicated section below rather than expecting bitwise-identical parallel results.

### 4.1. Choosing the right identity

| Operation | Type | Appropriate identity for `reduce(identity, op)` |
| --- | --- | --- |
| Sum | `int` | `0` |
| Sum | `long` | `0L` |
| Sum | `double` | Ordinarily `0.0` numerically; mind signed `±0.0` |
| Min | `int` | `Integer.MAX_VALUE` |
| Max | `int` | `Integer.MIN_VALUE` |
| Min | `long` | `Long.MAX_VALUE` |
| Max | `long` | `Long.MIN_VALUE` |
| Min | `double` | `Double.POSITIVE_INFINITY` |
| Max | `double` | `Double.NEGATIVE_INFINITY` |
| Min/Max | `float` | `Float.POSITIVE_INFINITY` / `Float.NEGATIVE_INFINITY` |

Why shouldn't `min` use 0? For positive numbers `[4,7,2]`, `reduce(0,Integer::min)` returns **0**, even though **0 does not appear** in the data. The true identity is `Integer.MAX_VALUE`, since `min(MAX_VALUE,x)==x` for every `int`.

Why shouldn't `max` use 0? For all-negative numbers `[-7,-2,-5]`, `reduce(0,Integer::max)` returns **0** even though the real maximum is `-2`. The true identity is `Integer.MIN_VALUE`.

### 4.2. `min` and `max` are idempotent

`min(x,x)==x` and `max(x,x)==x`. Besides associativity, `min`/`max` are also **commutative** on `int`/`long`: `min(a,b)==min(b,a)`. These properties make them ideal for merging partial results across partitions.

Mathematical integer `sum` is commutative, though Java `int`/`long` can overflow. Ordinary addition **wraps modulo fixed bit width**, so it remains associative in modular arithmetic even though the result may **not equal the exact mathematical sum**. Never use the modular associativity of wrap-around as an excuse to use `Integer::sum` for accounting that forbids overflow.

### 4.3. `reduce` with and without an identity

```java
int total = IntStream.of(4, 7, 2)
        .reduce(0, Integer::sum); // 13

OptionalInt minimum = IntStream.of(4, 7, 2)
        .reduce(Integer::min);    // Present: 2

OptionalInt nothing = IntStream.empty()
        .reduce(Integer::min);    // OptionalInt.empty()
```

This code belongs inside a method (import `OptionalInt` and `IntStream` as needed). The `reduce(IntBinaryOperator)` overload requires no identity and returns `OptionalInt` because the stream may be **empty**.

**Recommendation:** When computing min/max over data that may be empty, `IntStream.min()`/`max()` or `reduce(Integer::min/max)` returning `OptionalInt` usually **expresses intent much better** than passing a `MAX_VALUE`/`MIN_VALUE` sentinel and guessing whether the stream was empty.

## 5. Empty sets: never confuse "no data" with a numeric value

This is a common business mistake:

- The sum of an empty set under a reducer with identity 0 is **0**.
- Min/max of an empty set **has no element to select**, so standard `IntStream.min`/`max` terminal operations return `OptionalInt.empty()`.
- `reduce(Integer.MAX_VALUE, Integer::min)` on an empty set returns `Integer.MAX_VALUE` **by the identity contract**, not a "real minimum" observed in the data.
- Similarly, `reduce(Double.POSITIVE_INFINITY, Double::min)` returns `+Infinity` for an empty set; this is a **sentinel**, not a minimum discovered from observations.

If the data can legitimately contain `Integer.MAX_VALUE` or `Double.POSITIVE_INFINITY`, inspecting the sentinel alone **cannot distinguish** an empty set from a set containing that boundary element.

### 5.1. Prefer direct APIs when simpler

`IntStream` has `sum()`, `min()`, `max()`, and `summaryStatistics()`. When you simply need a sum, `data.sum()` is clearer than `data.reduce(0,Integer::sum)`. Method references shine when **another API** accepts a combiner operator, or when expressing generic reductions.

You cannot reuse **the same stream instance** for three separate terminal operations; to get multiple metrics, create fresh streams or use `summaryStatistics` where appropriate.

### 5.2. Runnable Java 17+: right and wrong identities

Create **`ReductionIdentityDemo.java`**:

```java
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;

public class ReductionIdentityDemo {
    public static void main(String[] args) {
        int[] positive = {4, 7, 2};
        int[] negative = {-7, -2, -5};

        System.out.println("Wrong min with zero: "
                + IntStream.of(positive)
                        .reduce(0, Integer::min));
        System.out.println("Correct min: "
                + IntStream.of(positive)
                        .reduce(Integer.MAX_VALUE, Integer::min));

        System.out.println("Wrong max with zero: "
                + IntStream.of(negative)
                        .reduce(0, Integer::max));
        System.out.println("Correct max: "
                + IntStream.of(negative)
                        .reduce(Integer.MIN_VALUE, Integer::max));

        System.out.println("Empty sum: "
                + IntStream.empty()
                        .reduce(0, Integer::sum));
        System.out.println("Empty min present: "
                + IntStream.empty().min().isPresent());
        System.out.println("Empty reduce min present: "
                + IntStream.empty()
                        .reduce(Integer::min).isPresent());
        System.out.println("Empty double min identity: "
                + DoubleStream.empty()
                        .reduce(Double.POSITIVE_INFINITY,
                                Double::min));
        System.out.println("Empty double max identity: "
                + DoubleStream.empty()
                        .reduce(Double.NEGATIVE_INFINITY,
                                Double::max));
    }
}
```

Run:

```bash
javac --release 17 ReductionIdentityDemo.java
java ReductionIdentityDemo
```

**Stdout:**

```text
Wrong min with zero: 0
Correct min: 2
Wrong max with zero: 0
Correct max: -2
Empty sum: 0
Empty min present: false
Empty reduce min present: false
Empty double min identity: Infinity
Empty double max identity: -Infinity
```

**Meaning:** Both `Wrong` lines are **intentional bugs** proving that a bad identity corrupts the output. `OptionalInt` preserves the distinction between "has a min" and "no elements". If you want a default for empty inputs, decide it **at the business layer**—e.g. `orElse(fallback)`—and document that fallback as application policy rather than a data-derived minimum.

## 6. Passing to Streams instead of writing manual accumulation loops

Several equivalent ways to compute an `int` sum:

```java
int a = IntStream.of(1, 2, 3).sum();

int b = IntStream.of(1, 2, 3)
        .reduce(0, Integer::sum);

int c = IntStream.of(1, 2, 3)
        .reduce(0, (x, y) -> x + y);
```

All three return 6. `sum()` is the most concise when you simply want a sum; `reduce` illustrates passing a binary operator.

Similarly:

```java
OptionalInt a = IntStream.of(1, 2, 3).min();
OptionalInt b = IntStream.of(1, 2, 3)
        .reduce(Integer::min);

OptionalInt c = IntStream.of(1, 2, 3).max();
OptionalInt d = IntStream.of(1, 2, 3)
        .reduce(Integer::max);
```

On side-effect-free data, each corresponding pair yields the same value.

### 6.1. Comparing primitive streams vs. boxed streams

| Scenario | Simple form | Characteristics |
| --- | --- | --- |
| `int[]` array | `Arrays.stream(a).sum()` | `IntStream`, no per-element boxing |
| `List<Integer>` | `list.stream().mapToInt(Integer::intValue).sum()` | Converts object stream to primitive stream |
| `Stream<Integer>` | `stream.reduce(0,Integer::sum)` | `BinaryOperator<Integer>`, may box/unbox |
| Need `int` min and empty check | `IntStream.min()` | Returns `OptionalInt` |
| Need object with max numeric property | `stream.max(Comparator.comparing(...))` | Do not use `Integer::max` on arbitrary objects |

For objects with a numeric field, use `Comparator` to select the **object**, rather than `Integer::max` which discards all other fields.

### 6.2. Boxed and primitive example

```java
int boxedSum = Stream.of(2, 3, 4)
        .reduce(0, Integer::sum); // 9

int primitiveSum = IntStream.of(2, 3, 4)
        .reduce(0, Integer::sum); // 9

Integer boxedMax = Stream.of(2, 3, 4)
        .reduce(Integer::max)
        .orElseThrow();           // 4

int primitiveMax = IntStream.of(2, 3, 4)
        .max().orElseThrow();     // 4
```

This is code inside a method; import `java.util.stream.*`. `orElseThrow()` works here because these streams are non-empty; for potentially empty sets, handle `Optional` appropriately.

## 7. `Integer::sum` and overflow issues

`Integer.sum(a,b)` simply computes `a+b`. It **does not check for overflow**. With `int`:

```java
int wrapped = Integer.sum(Integer.MAX_VALUE, 1);
// -2147483648, due to 32-bit wrap-around.
```

If business logic demands an exact mathematical sum, wrap-around produces corrupted data. Mitigations:

1. **Widen before adding**: for `int` elements whose sum can exceed `int`, use `asLongStream()` or `mapToLong`, followed by `Long::sum`.
2. **Checked addition**: `Math.addExact(int,int)`/`Math.addExact(long,long)` throw `ArithmeticException` on overflow.
3. **BigInteger**: when totals can exceed `long`, use `BigInteger::add` on `Stream<BigInteger>` with `BigInteger.ZERO`.
4. **Domain validation**: bound element counts, value ranges, and overflow policies rather than silently narrowing.

**Caution:** `Long.sum` can also overflow if the total exceeds `long`. Widening `int` to `long` helps only when the sum genuinely fits in `long`.

### 7.1. Widening must happen before the overflowing addition

Correct:

```java
long total = IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .reduce(0L, Long::sum);
// 2147483648
```

Semantically wrong:

```java
long wrong = (long) IntStream.of(
        Integer.MAX_VALUE, 1).reduce(0, Integer::sum);
// -2147483648 before casting to long.
```

Casting `(long)` after `int` has overflowed **cannot recover** the lost bits.

### 7.2. Checked addition does not replace `BigInteger` in all cases

`Math::addExact` can serve as an `IntBinaryOperator`:

```java
int checked = IntStream.of(1_000, 2_000)
        .reduce(0, Math::addExact); // 3000
```

If any intermediate addition overflows, an exception is thrown. However, in parallel reductions, element grouping order can vary. For some datasets where the **final sum fits the type**, one intermediate grouping can still overflow; thus checked addition detects overflow according to **execution order**, rather than guaranteeing that only the final mathematical sum matters.

If exactness independent of grouping order is required, use `BigInteger` or input-range validation rather than swapping every addition for `Math.addExact` and assuming order-invariance.

## 8. Runnable Java 17+: wrap-around, widening, and checked sum

Create **`ArithmeticOverflowDemo.java`**:

```java
import java.math.BigInteger;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ArithmeticOverflowDemo {
    public static void main(String[] args) {
        int wrapped = IntStream.of(Integer.MAX_VALUE, 1)
                .reduce(0, Integer::sum);

        long widened = IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream()
                .reduce(0L, Long::sum);

        BigInteger exact = Stream.of(
                        Integer.MAX_VALUE, 1, 1)
                .map(BigInteger::valueOf)
                .reduce(BigInteger.ZERO, BigInteger::add);

        boolean overflowDetected = false;
        try {
            IntStream.of(Integer.MAX_VALUE, 1)
                    .reduce(0, Math::addExact);
        } catch (ArithmeticException ex) {
            overflowDetected = true;
        }

        System.out.println("int wrapped: " + wrapped);
        System.out.println("widened long: " + widened);
        System.out.println("BigInteger exact: " + exact);
        System.out.println("Checked overflow: "
                + overflowDetected);
    }
}
```

Run:

```bash
javac --release 17 ArithmeticOverflowDemo.java
java ArithmeticOverflowDemo
```

**Stdout:**

```text
int wrapped: -2147483648
widened long: 2147483648
BigInteger exact: 2147483649
Checked overflow: true
```

**Analysis:** In the first `int` sum, `MAX_VALUE + 1` exceeds 32 bits and wraps to `MIN_VALUE`. In `long`, `2147483648` is valid; with `BigInteger`, adding another `1` yields `2147483649` accurately. `Math.addExact` catches the overflow and throws as expected.

**Do not confuse performance trade-offs:** `BigInteger` allocates objects and costs more than primitives; use it when range or precision demands it. Never accept wrong business totals just to avoid boxing.

## 9. `double` min/max: `NaN`, infinity, and `±0.0`

`Double.min` and `Double.max` behave identically to `Math.min`/`Math.max` on `double`. They are **not** a naive ternary comparison:

```java
double smaller = a < b ? a : b;
```

That line is an **illustrative snippet**, yet fails to match `NaN` and `-0.0` edge cases.

### 9.1. IEEE 754 rules to remember

- If **either operand is `NaN`**, `Double.min`/`Double.max` returns `NaN`.
- Between `+0.0` and `-0.0`, min is **`-0.0`** and max is **`+0.0`**.
- `Double.POSITIVE_INFINITY` is greater than every finite number; `Double.NEGATIVE_INFINITY` is less than every finite number.
- `Double.sum` performs standard floating-point addition, following Java's infinity, `NaN`, and rounding rules.
- `Float.min/max/sum` have matching semantics on `float`, with lower precision than `double`.

In Java, `-0.0 == +0.0` evaluates to `true` under `==`, yet the two **differ in raw sign bit**, observable via reciprocals: `1.0 / -0.0` is `-Infinity`, whereas `1.0 / +0.0` is `Infinity`.

### 9.2. Do not silently drop `NaN` using a naive rule

If inputs contain `NaN`, `Double::min` and `Double::max` propagate `NaN`. An application may choose to **ignore `NaN`**, **reject the input**, or **emit an invalid-data metric**, but must decide that policy before reducing.

If filtering manually:

```java
double minFiniteOrNonNaN = values
        .filter(v -> !Double.isNaN(v))
        .min()
        .orElseThrow();
```

This snippet belongs in a method with an unconsumed **`DoubleStream` `values`**. The result can still be `±Infinity`; this filter removes only `NaN`. To allow **finite numbers only**, filter with `Double.isFinite(v)` instead. If all elements are filtered out, `orElseThrow()` throws on emptiness; handle that appropriately.

### 9.3. `double` min/max identities

`Double.POSITIVE_INFINITY` is the identity of `Double::min`; `Double.NEGATIVE_INFINITY` is the identity of `Double::max` for this combiner, propagating `NaN`. Yet an `Infinity` outcome from an identity-based reduction **does not prove** real data was present. To distinguish absence, use the identity-free `reduce` overload returning `OptionalDouble`, or `DoubleStream.min()/max()`.

## 10. Floating-point addition is not strictly associative

In real arithmetic, `(a+b)+c == a+(b+c)`. With IEEE 754 `double`, rounding after each addition can break this equality.

Choose:

```text
a = 1e16
b = -1e16
c = 1.0
```

- `Double.sum(Double.sum(a,b),c)`: first `a+b = 0.0`, then `+1.0` → **1.0**.
- `Double.sum(a, Double.sum(b,c))`: `b+1.0` loses the `1` at that magnitude, remaining near `-1e16`; adding `a` → **0.0**.

This is why `Double::sum` **is not bitwise-associative** as a parallel reducer would need in order to guarantee identical results under arbitrary partitioning.

**Do not conclude "parallel streams are buggy".** The scheduler is permitted to combine in different orders; the limitation comes from floating-point arithmetic itself. If strict reproducibility is required, choose an appropriate summation algorithm, ordering, numeric domain, and parallelism model.

### 10.1. `DoubleStream.sum()` is not always identical to `reduce(0,Double::sum)`

The `DoubleStream.sum` documentation explicitly notes that `sum` may use **compensated summation** or other techniques to reduce rounding error. Therefore, never assume:

```java
stream.sum()
```

and

```java
stream.reduce(0.0, Double::sum)
```

always return identical bit patterns. These are **two illustrative fragments** (`stream` is a single-use `DoubleStream`; in practice create two separate streams to compare).

### 10.2. Zero identity and signed zero

For `double` addition, `+0.0` is the **numeric** identity, yet IEEE 754 distinguishes zero signs: adding `+0.0` and `-0.0` yields `+0.0` rather than preserving `-0.0`. If your program requires preserving zero's sign bit, handle it explicitly rather than relying on an identity reduction to preserve bit-level details.

Some computations tolerate small rounding drift; ledgers, cryptographic signatures, and exact scientific reproducibility do not. No single `sum` method satisfies every precision contract.

## 11. Runnable Java 17+: `NaN`, signed zero, and addition order

Create **`FloatingOperatorsDemo.java`**:

```java
import java.util.stream.DoubleStream;

public class FloatingOperatorsDemo {
    public static void main(String[] args) {
        double negativeZero = -0.0;
        double positiveZero = +0.0;

        System.out.println("Min signed zero: "
                + Double.min(positiveZero, negativeZero));
        System.out.println("Max signed zero: "
                + Double.max(positiveZero, negativeZero));
        System.out.println("Min reciprocal: "
                + 1.0 / Double.min(
                        positiveZero, negativeZero));
        System.out.println("Max reciprocal: "
                + 1.0 / Double.max(
                        positiveZero, negativeZero));

        System.out.println("Min with NaN: "
                + Double.min(Double.NaN, 4.0));
        System.out.println("Max with NaN: "
                + Double.max(Double.NaN, 4.0));

        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        System.out.println("Left grouped: "
                + Double.sum(Double.sum(a, b), c));
        System.out.println("Right grouped: "
                + Double.sum(a, Double.sum(b, c)));

        System.out.println("Empty min identity: "
                + DoubleStream.empty()
                        .reduce(Double.POSITIVE_INFINITY,
                                Double::min));
        System.out.println("Empty max identity: "
                + DoubleStream.empty()
                        .reduce(Double.NEGATIVE_INFINITY,
                                Double::max));
        System.out.println("Empty min optional: "
                + DoubleStream.empty()
                        .reduce(Double::min).isPresent());
    }
}
```

Run:

```bash
javac --release 17 FloatingOperatorsDemo.java
java FloatingOperatorsDemo
```

**Stdout:**

```text
Min signed zero: -0.0
Max signed zero: 0.0
Min reciprocal: -Infinity
Max reciprocal: Infinity
Min with NaN: NaN
Max with NaN: NaN
Left grouped: 1.0
Right grouped: 0.0
Empty min identity: Infinity
Empty max identity: -Infinity
Empty min optional: false
```

**Meaning:** Signed zero, `NaN`, and grouping effects are arithmetic properties, not scheduler artifacts. The example invokes each operation directly so stdout is deterministic. In actual parallel reductions, grouping can differ and yield different bit-level results. Test with appropriate tolerances/algorithms if approximation is allowed, or use exact arithmetic otherwise.

## 12. `Map.merge`: using `sum`/`min`/`max` to aggregate by key

`Map.merge(key, value, remappingFunction)` takes a `BiFunction` to combine the **old value** with the **new incoming value** when the key already exists.

Example:

```java
Map<String, Integer> scores = new HashMap<>();

scores.merge("java", 1, Integer::sum);
scores.merge("java", 1, Integer::sum); // "java" -> 2
```

This snippet runs inside a method; import `java.util.Map` and `HashMap`.

With `Integer::max`:

```java
scores.merge("java", 10, Integer::max);
// Keeps the larger of old and 10.
```

With `Integer::min`:

```java
scores.merge("java", 3, Integer::min);
// Keeps the smaller of old and 3.
```

### 12.1. The merge callback does NOT run when the key is absent

If `key` has no mapping yet, or is mapped to `null` in a `Map` permitting null values, `merge` associates `value` directly **without invoking the callback**. Thus:

```java
scores.merge("new", 10, Integer::min);
```

on an absent key stores **10**, without needing any global identity like `Integer.MAX_VALUE`. This is **combining two values per key**, distinct from `Stream.reduce(identity, op)` over an entire collection.

### 12.2. Do not mix types when merging

`Map<String, Long>` requires `Long::sum`, not forcing `Integer::sum` and casting. `Map<String, Double>` can use `Double::max`, provided you account for `NaN`, `-0.0`, and precision.

**Thread safety depends on the map implementation:** `HashMap.merge` is unsafe under concurrent unsynchronized modification. `ConcurrentHashMap.merge` guarantees **per-key atomic updates** and requires a short callback that does not modify the map itself; pure method references like `Integer::sum` fit nicely. However, merging across multiple keys does **not** form a multi-key atomic transaction.

### 12.3. Examples of label-based aggregation

- Event counting: `map.merge(category, 1, Integer::sum)`.
- Highest score per group: `map.merge(category, score, Integer::max)`.
- Lowest price per group: `map.merge(category, price, Integer::min)`.

When counts can exceed `Integer.MAX_VALUE`, choose `Long` or a safer structure. When groups can contain missing/`null` values, define a policy before merging rather than expecting `Integer::min` to accept `null`.

## 13. `Collectors.toMap`: resolving duplicate keys with an operator

`Collectors.toMap(keyMapper, valueMapper, mergeFunction)` takes a merge function invoked whenever **two source elements map to the same key**.

```java
Map<String, Integer> best = rows.stream()
        .collect(Collectors.toMap(
                Row::key,
                Row::score,
                Integer::max));
```

This is an **illustrative snippet inside a class** assuming type `Row` and variable `rows`; it is not a standalone program. For identical keys, it keeps the **highest score**.

### 13.1. Handle duplicate keys explicitly

Omitting the merge function when source elements produce duplicate keys causes `Collectors.toMap` to throw `IllegalStateException`. That is a frequent contract error when collecting streams into maps.

`Integer::sum`/`min`/`max` are clean, associative merge functions for `int`. With parallel streams, duplicate-key merging must have no callback side effects. Passing `TreeMap::new` as the map supplier ensures deterministic key order for **demo printing**, though `Collectors.toMap` does not return a `TreeMap` by default.

### 13.2. `toMap` is not `groupingBy`

`Collectors.groupingBy(keyMapper)` groups all values sharing a key into a list (or downstream collector), whereas `toMap(..., Integer::max)` retains **only one representative value**—the maximum. When you need min, max, sum, and count together, use `IntSummaryStatistics` as a downstream collector or a combined record accumulator instead of scanning or boxing multiple times.

## 14. Runnable Java 17+: `merge` and `Collectors`

Create **`ArithmeticMapMergeDemo.java`**:

```java
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ArithmeticMapMergeDemo {
    public static void main(String[] args) {
        Map<String, Integer> merged = new TreeMap<>();

        merged.merge("java", 3, Integer::sum);
        merged.merge("java", 4, Integer::sum);
        merged.merge("java", 5, Integer::max);
        merged.merge("go", 6, Integer::min);
        merged.merge("go", 2, Integer::min);

        System.out.println("Merge: " + merged);

        Map<String, Integer> maxima = Stream.of(
                        "a:3", "b:5", "a:7", "b:1")
                .map(line -> line.split(":"))
                .collect(Collectors.toMap(
                        parts -> parts[0],
                        parts -> Integer.parseInt(parts[1]),
                        Integer::max,
                        TreeMap::new));

        System.out.println("toMap max: " + maxima);

        System.out.println("Boxed sum: "
                + Stream.of(2, 3, 4)
                        .reduce(0, Integer::sum));
        System.out.println("Boxed max: "
                + Stream.of(2, 3, 4)
                        .reduce(Integer::max)
                        .orElseThrow());
    }
}
```

Run:

```bash
javac --release 17 ArithmeticMapMergeDemo.java
java ArithmeticMapMergeDemo
```

**Stdout:**

```text
Merge: {go=2, java=7}
toMap max: {a=7, b=5}
Boxed sum: 9
Boxed max: 4
```

**Explanation:**

1. `java` adds 3 and 4 to get 7, then `max` with 5 remains 7.
2. `go` starts at 6, then `min` with 2 produces 2.
3. `Collectors.toMap` encounters key `a` twice and keeps the max of 3 and 7 (7); key `b` keeps the max of 5 and 1 (5).
4. `TreeMap` orders keys for deterministic stdout, **not** because `merge` requires sorted keys.
5. `Stream<Integer>.reduce` accepts `Integer::sum` and `Integer::max` via `BinaryOperator<Integer>`.

## 15. `Arrays.parallelPrefix`: computing cumulative sum/min/max

`Arrays.parallelPrefix(int[], IntBinaryOperator)` computes **prefix accumulation at each index**. After the operation, each element holds the combination of all elements from the start of the array up to that position.

Array example:

```text
Input: [2, 5, -1, 3]

prefix sum: [2, 7, 6, 9]
prefix min: [2, 2, -1, -1]
prefix max: [2, 5, 5, 5]
```

Unlike `IntStream.reduce` (one aggregate result), `parallelPrefix` **mutates the array in place** to hold results at **every prefix**. The combiner must be side-effect-free and associative; floating-point `double` results can differ from a sequential loop due to rounding.

### 15.1. Do not reuse an array that was mutated in place

If you want to compare prefix sum, min, and max on **the same original data**, create three separate arrays or call `clone()` beforehand, because each `parallelPrefix` call **mutates the array itself**.

### 15.2. Index ranges

The overloads taking `fromIndex, toIndex` use the half-open interval **`[fromIndex, toIndex)`** (inclusive start, exclusive end). When computing prefixes over a subrange, accumulation begins at the first element **within that range**, leaving elements outside untouched.

### 15.3. Why not use subtraction?

Subtraction is not associative: `(10-3)-2=5`, whereas `10-(3-2)=9`. Because `parallelPrefix` can regroup sub-computations, an operator like `(a,b)->a-b` **violates the associativity contract**. `Integer::sum/min/max` on `int` works properly as long as the overflow limits noted earlier are respected.

## 16. Runnable Java 17+: three kinds of parallel prefix

Create **`ParallelPrefixOperatorsDemo.java`**:

```java
import java.util.Arrays;

public class ParallelPrefixOperatorsDemo {
    public static void main(String[] args) {
        int[] sumPrefix = {2, 5, -1, 3};
        int[] minPrefix = {8, 3, 6, 2};
        int[] maxPrefix = {2, 7, 1, 9};

        Arrays.parallelPrefix(sumPrefix, Integer::sum);
        Arrays.parallelPrefix(minPrefix, Integer::min);
        Arrays.parallelPrefix(maxPrefix, Integer::max);

        System.out.println("Sum prefix: "
                + Arrays.toString(sumPrefix));
        System.out.println("Min prefix: "
                + Arrays.toString(minPrefix));
        System.out.println("Max prefix: "
                + Arrays.toString(maxPrefix));
    }
}
```

Run:

```bash
javac --release 17 ParallelPrefixOperatorsDemo.java
java ParallelPrefixOperatorsDemo
```

**Stdout:**

```text
Sum prefix: [2, 7, 6, 9]
Min prefix: [8, 3, 3, 2]
Max prefix: [2, 7, 7, 9]
```

**Calculation:** 
- Sum: `2`, `2+5=7`, `7-1=6`, `6+3=9`.
- Min: `min(8) = 8`; `min(8,3)=3`; `min(3,6)=3`; `min(3,2)=2`.
- Max: `max(2)=2`; `max(2,7)=7`; `max(7,1)=7`; `max(7,9)=9`.

Having "parallel" in the API name does not guarantee multiple threads are used on small arrays; implementations may run sequentially below a size threshold. The demo illustrates **prefix semantics**, not parallel speedup.

## 17. Parallel reduce: why pure and associative operators matter

`parallel()` allows a stream to split input into chunks, compute partial reductions, and merge them. With `Integer::sum/min/max`, having no side effects eliminates data races inside the operator. Each task reduces a sub-slice and the partial results are combined.

Example:

```java
int result = IntStream.rangeClosed(1, 10_000)
        .parallel()
        .reduce(0, Integer::sum);
```

The result is `50_005_000`, within `int` range; `int` addition is appropriate when overflow cannot corrupt business meaning.

**Never do this:**

```java
int[] total = {0};

IntStream.rangeClosed(1, 10_000)
        .parallel()
        .forEach(value -> total[0] += value);
```

This is an **anti-pattern**, not safe code. Multiple workers write to `total[0]` unsynchronized; `+=` is a read-modify-write operation that loses updates. `reduce` is the right tool because the API manages combining local partial results per contract.

### 17.1. Why is `Integer::max` easy to parallelize?

`max` on `int`:
- **Associative:** `max(max(a,b),c) = max(a,max(b,c))`.
- **Commutative:** `max(a,b) = max(b,a)`.
- **Idempotent:** `max(a,a) = a`.
- **No external state.**

These properties make the result independent of combination order. The same holds for `min`. For `Integer::sum`, keep wrap-around overflow in mind, though `int` addition remains associative modulo 2^32.

### 17.2. `double` sum and parallel outcomes

`Double::sum` is **not bitwise-associative**. Hence in a parallel stream, the `double` result can differ from a sequential loop. `DoubleStream.sum()` may also employ compensated summation and unspecified summation ordering to reduce rounding error.

Do not assume two approaches produce bitwise-identical results:

```java
double a = DoubleStream.of(values)
        .parallel().reduce(0.0, Double::sum);

double b = DoubleStream.of(values)
        .parallel().sum();
```

This is a **method snippet** where `values` is a `double[]`. Using two separate streams is proper, yet you should not assert `Double.doubleToLongBits(a) == Double.doubleToLongBits(b)` for arbitrary inputs.

### 17.3. When should you use `reduce` explicitly?

When you simply need sum, min, or max on a primitive stream, standard terminal methods are shorter and purpose-built. `reduce(..., Integer::sum)` is useful when:
- Passing a uniform combiner into a generic API.
- Implementing custom merge rules satisfying the reduction contract.
- Integrating with `Map.merge`/`Collectors.toMap`/`Arrays.parallelPrefix`.
- Analyzing and testing associativity and identity properties of an aggregation.

Do not force `reduce` in place of standard APIs just for style if it makes code harder to read.

## 18. Runnable Java 17+: proper parallel reduction

Create **`ParallelArithmeticReduceDemo.java`**:

```java
import java.util.stream.IntStream;

public class ParallelArithmeticReduceDemo {
    public static void main(String[] args) {
        int sum = IntStream.rangeClosed(1, 10_000)
                .parallel()
                .reduce(0, Integer::sum);

        int min = IntStream.rangeClosed(1, 10_000)
                .parallel()
                .reduce(Integer::min)
                .orElseThrow();

        int max = IntStream.rangeClosed(1, 10_000)
                .parallel()
                .reduce(Integer::max)
                .orElseThrow();

        System.out.println("Parallel sum: " + sum);
        System.out.println("Parallel min: " + min);
        System.out.println("Parallel max: " + max);
    }
}
```

Run:

```bash
javac --release 17 ParallelArithmeticReduceDemo.java
java ParallelArithmeticReduceDemo
```

**Stdout:**

```text
Parallel sum: 50005000
Parallel min: 1
Parallel max: 10000
```

Because the input is `1..10000` with no overflow, the results are independent of partitioning or worker scheduling. Do not assume a parallel stream is faster than sequential for 10,000 numbers; CPU count, task granularity, and scheduler overhead can outweigh parallelism gains.

## 19. Combining sum/min/max for statistics: avoid scanning a stream three times

When you want **count, sum, min, max, and average** from an integer source, `IntSummaryStatistics` collects them in **one terminal operation**:

```java
IntSummaryStatistics stats =
        IntStream.of(4, 7, 2).summaryStatistics();

long count = stats.getCount(); // 3
long sum = stats.getSum();     // 13
int min = stats.getMin();      // 2
int max = stats.getMax();      // 7
double average = stats.getAverage();
```

This snippet runs inside a method; import `java.util.IntSummaryStatistics` and `java.util.stream.IntStream`.

**Notes:**

- `IntSummaryStatistics.getSum()` returns `long`, reducing overflow risk compared to `IntStream.sum()` on `int`; however, `long` can still overflow on enormous ranges.
- On **empty data**, `getMin()` defaults to `Integer.MAX_VALUE` and `getMax()` defaults to `Integer.MIN_VALUE` as initial sentinels; always check `getCount()` before treating them as real observations.
- `IntSummaryStatistics` is a stateful accumulator object; while collectors combine instances per contract, never call `accept` concurrently on **the same instance** from multiple threads without synchronization.
- `DoubleSummaryStatistics` follows floating-point semantics; do not use it for monetary ledgers requiring exact decimal precision.

### 19.1. Method names `min`/`max` alone do not reveal null/empty semantics

Different APIs represent absence differently:
- `OptionalInt.empty()` for no elements.
- Identity sentinels (`MAX_VALUE`/`MIN_VALUE`).
- Throwing an exception on empty input.
- Returning a caller-chosen default.

When designing public APIs, document empty behavior and value domains explicitly; never write sentinels to a database as real measurements.

## 20. Common pitfalls when using `sum`/`min`/`max` as functions

1. **Thinking `Integer::sum` maintains an internal running total:** it only takes two operands and returns a result; `reduce`/`merge` drives iteration.
2. **Confusing `Integer::sum` with `Integer.sum(...)`:** a method reference differs from immediate invocation.
3. **Writing `var op = Integer::sum` without a target functional type:** the compiler needs a functional interface context.
4. **Using `IntUnaryOperator` for `Integer::sum`:** `sum` takes two parameters and requires `IntBinaryOperator`.
5. **Using `DoubleBinaryOperator` for `Long::sum`:** incompatible types; match the wrapper and operator interface.
6. **Using `BinaryOperator<Integer>` on huge primitive datasets without considering boxing:** prefer `IntBinaryOperator`/`IntStream`.
7. **Using `Integer::compare` to find max/min:** `Comparator` returns an ordering int, not one of the two values.
8. **Using `reduce(0,Integer::min)` with all-positive numbers:** min can falsely become 0.
9. **Using `reduce(0,Integer::max)` with all-negative numbers:** max can falsely become 0.
10. **Treating a sentinel as an answer for an empty set:** the identity is returned even when no elements existed.
11. **Calling `orElseThrow` on min/max when emptiness is possible without a policy:** unexpected exceptions may result.
12. **Calling `sum`, `min`, and `max` on the same `IntStream` instance:** a stream supports only one terminal operation.
13. **Using `Integer::sum` for large sums without checking overflow:** `int` wraps around silently.
14. **Casting to `long` after an `int` reduction already overflowed:** lost bits cannot be recovered.
15. **Using `Long::sum` assuming it can never overflow:** `long` still has a 64-bit limit.
16. **Using `Math::addExact` assuming parallel `reduce` depends solely on the final sum:** intermediate groupings can throw early.
17. **Using `Double::sum` and assuming strict associativity:** IEEE 754 rounding depends on grouping order.
18. **Asserting `DoubleStream.sum() == reduce(0.0,Double::sum)` bitwise:** `sum()` may use compensated summation.
19. **Passing `NaN` to `Double::min/max` expecting it to be ignored:** `NaN` propagates.
20. **Writing `a<b?a:b` instead of `Double::min` ignoring `NaN` and signed zero:** they are not equivalent in all cases.
21. **Assuming `+0.0` and `-0.0` are completely indistinguishable:** the sign bit has semantic effects.
22. **Using `Float::sum` for measurements needing high precision:** `float` has limited precision.
23. **Using `Integer::max` to find the object with the highest score:** it returns an integer, not the entity; use a `Comparator` over objects.
24. **Forgetting that `Map.merge` skips the callback when the key is absent:** the incoming value is inserted directly.
25. **Calling `HashMap.merge` from multiple threads thinking it is atomic:** `HashMap` is not thread-safe; `ConcurrentHashMap` has per-key atomicity.
26. **Merging multiple keys in `ConcurrentHashMap` thinking it is one transaction:** atomicity does not span multiple keys.
27. **Using `Collectors.toMap` with duplicate keys without a merge function:** throws `IllegalStateException`.
28. **Using `Collectors.toMap` assuming deterministic iteration order by default:** pass a supplier like `TreeMap::new` if tests require ordering.
29. **Using a side-effecting merge lambda in a parallel reduce:** risks data races and breaks the stateless/non-interfering contract.
30. **Using subtraction in `Arrays.parallelPrefix` expecting left-to-right order:** subtraction is not associative.
31. **Calling multiple `parallelPrefix` passes on the same array thinking each reads original input:** `parallelPrefix` mutates the array in place.
32. **Assuming `parallelPrefix` always spawns multiple workers:** small arrays may execute sequentially.
33. **Writing `(a,b)-> a+b` with extraneous stateful logic:** pure method references are concise and easy to verify.
34. **Assuming method references always beat lambdas in speed across every runtime:** benchmark realistically.
35. **Reading `IntSummaryStatistics.getMin/getMax` without checking emptiness:** defaults are sentinels, not real data.
36. **Using `Double::sum` for monetary amounts:** use integer minor units or `BigDecimal` with a domain rounding policy.
37. **Failing to check value ranges before picking `int`/`long`/`double`/`BigInteger`:** each type carries distinct semantics.
38. **Assuming parallel execution always beats sequential:** scheduling overhead and data size often dominate.

## 21. Design and review checklist

- [ ] Am I combining **two values** or **a collection of numbers**? Static two-arg methods and reduction APIs serve different roles.
- [ ] Is the data `int`, `long`, `float`, or `double`? Did I select the matching wrapper and operator?
- [ ] When using primitive streams, did I prefer `IntBinaryOperator`/`LongBinaryOperator`/`DoubleBinaryOperator` where appropriate?
- [ ] When only a simple sum/min/max is needed, is `sum()`/`min()`/`max()` clearer than manual `reduce`?
- [ ] When using `reduce(identity, op)`, is the identity valid across **the entire domain**?
- [ ] If min/max inputs can be empty, am I using `Optional` or checking `count` explicitly?
- [ ] When summing integers, have I checked overflow risk and chosen `int`/`long`/`BigInteger`/`Math.addExact` appropriately?
- [ ] When using `Double::sum` in parallel streams, am I accounting for grouping-dependent rounding?
- [ ] When using `Double::min/max`, is there an explicit policy for `NaN`, signed zero, and infinity?
- [ ] If bitwise `double` comparison is required, are signed zero and `NaN` handled properly?
- [ ] When using `Map.merge`, do I remember the callback only runs when a key already exists?
- [ ] When using `Collectors.toMap`, are duplicate keys and merge semantics handled?
- [ ] When using `ConcurrentHashMap`, is atomicity understood as **per-key** with no map mutation inside callbacks?
- [ ] When using `Arrays.parallelPrefix`, is the operator associative and side-effect-free?
- [ ] Did I clone the array before testing different prefix operators?
- [ ] When multiple metrics are needed in one pass, did I consider `summaryStatistics()`?
- [ ] Have negative/all-positive values, empty sets, `MAX`/`MIN`, overflow, `NaN`, `±0.0`, and infinities been tested?
- [ ] Are parallel reductions tested via mathematical invariants rather than thread ordering?
- [ ] Does the code preserve input immutability and avoid mutable shared accumulators in parallel streams?
- [ ] Was demo stdout verified on an appropriate JDK, distinguishing scoped snippets from standalone programs?

## 22. Java 17+ test suite without `-ea`

Create **`ArithmeticOperatorChecks.java`**. It uses a custom `check` helper that throws `AssertionError` on failure without depending on Java `-ea` assertions:

```java
import java.util.Arrays;
import java.util.OptionalInt;
import java.util.function.IntBinaryOperator;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;

public class ArithmeticOperatorChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        IntBinaryOperator sum = Integer::sum;
        IntBinaryOperator min = Integer::min;
        IntBinaryOperator max = Integer::max;

        check(sum.applyAsInt(2, 3) == 5, "sum function");
        check(min.applyAsInt(2, 3) == 2, "min function");
        check(max.applyAsInt(2, 3) == 3, "max function");
        System.out.println("Function references: PASS");

        int[] data = {8, -3, 5, 10};
        check(IntStream.of(data)
                .reduce(0, sum) == 20, "int sum");
        check(IntStream.of(data)
                .reduce(Integer.MAX_VALUE, min) == -3,
                "int min");
        check(IntStream.of(data)
                .reduce(Integer.MIN_VALUE, max) == 10,
                "int max");
        System.out.println("Identity: PASS");

        OptionalInt missing = IntStream.empty()
                .reduce(Integer::min);
        check(missing.isEmpty(), "empty min");
        check(IntStream.empty()
                .reduce(0, Integer::sum) == 0,
                "empty sum");
        System.out.println("Empty streams: PASS");

        check(Integer.sum(Integer.MAX_VALUE, 1)
                == Integer.MIN_VALUE, "wrap around");
        check(IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream()
                .reduce(0L, Long::sum)
                == 2_147_483_648L, "widen before sum");
        System.out.println("Overflow awareness: PASS");

        check(Double.isNaN(
                Double.min(Double.NaN, 2.0)),
                "NaN min");
        check(1.0 / Double.min(+0.0, -0.0)
                == Double.NEGATIVE_INFINITY,
                "signed zero min");
        check(1.0 / Double.max(+0.0, -0.0)
                == Double.POSITIVE_INFINITY,
                "signed zero max");
        System.out.println("Floating point: PASS");

        int[] prefix = {2, 5, -1, 3};
        Arrays.parallelPrefix(prefix, Integer::sum);
        check(Arrays.equals(prefix,
                new int[]{2, 7, 6, 9}),
                "parallel prefix");
        System.out.println("Parallel prefix: PASS");

        int parallel = IntStream.rangeClosed(1, 10_000)
                .parallel()
                .reduce(0, Integer::sum);
        check(parallel == 50_005_000, "parallel reduce");
        System.out.println("Parallel reduction: PASS");

        check(!DoubleStream.empty()
                .reduce(Double::max).isPresent(),
                "empty double max");
        System.out.println("OptionalDouble: PASS");
        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 ArithmeticOperatorChecks.java
java ArithmeticOperatorChecks
```

**Stdout:**

```text
Function references: PASS
Identity: PASS
Empty streams: PASS
Overflow awareness: PASS
Floating point: PASS
Parallel prefix: PASS
Parallel reduction: PASS
OptionalDouble: PASS
All checks: PASS
```

**Determinism:** Does not depend on worker names, thread IDs, or parallel stream execution order. The `int` values in the parallel check stay well within non-overflow range; `Double.min/max` are verified against `NaN` and signed zero rules. Empty cases are verified via `Optional` rather than equating sentinels with real values.

## 23. Review questions

1. Is `Integer::sum` an accumulator that stores a running total?
2. How do `Integer.sum(a,b)` and `Integer::sum` differ?
3. If an API takes an `IntBinaryOperator`, why does `Integer::sum` fit?
4. How do `BinaryOperator<Integer>` and `IntBinaryOperator` differ regarding boxing?
5. When should `IntStream.sum()` be preferred over `reduce(0,Integer::sum)`?
6. What are the proper identities for `Integer::min` and `Integer::max`?
7. Why can `reduce(0,Integer::min)` fail on an all-positive set?
8. Why does `IntStream.min()` return `OptionalInt` instead of `int`?
9. What does `reduce(Integer::min)` return when empty?
10. Which value does `Double::min` pick between `+0.0` and `-0.0`?
11. Does `Double::max` ignore `NaN`?
12. Can `Double::sum` be claimed bitwise-associative for all `double` values?
13. Does `DoubleStream.sum()` always match `reduce(0,Double::sum)` bit-for-bit?
14. Does `Integer::sum` detect overflow?
15. Does casting to `long` **after** an `int` sum overflows fix the error?
16. If a sum exceeds `long`, which exact type can be used?
17. When calling `Map.merge` on an absent key, does the `Integer::sum` callback execute?
18. What happens if `Collectors.toMap` encounters duplicate keys without a merge function?
19. How does `Arrays.parallelPrefix` differ from `IntStream.reduce` in number of outputs and input mutation?
20. Why shouldn't subtraction be used as the operator for `parallelPrefix`?
21. Is a mapper or reducer with side effects on a shared `ArrayList` safe in a parallel stream?
22. Why can `IntSummaryStatistics.getMin` be misleading when `count=0`?
23. Can `Integer::compare` directly replace `Integer::max` as an `IntBinaryOperator` to find the maximum?
24. To select the object with the highest `price` rather than just returning a number, which method should be used?
25. When using `Double::min/max` on scientific data, which edge cases must be tested?

**Suggested answers:** (1) No, it is a pure two-operand function. (2) Immediate invocation vs. passing a method reference to a callback. (3) Its signature `(int,int)->int` matches. (4) `BinaryOperator` uses objects and may box/unbox; `IntBinaryOperator` uses primitives. (5) When you just need a straightforward sum. (6) `MAX_VALUE` for min, `MIN_VALUE` for max. (7) Identity 0 is smaller than all elements, pulling the min down to 0. (8) Because the stream might be empty. (9) `OptionalInt.empty()`. (10) `-0.0`. (11) No, `NaN` propagates. (12) No. (13) No. (14) No. (15) No, you must widen beforehand. (16) `BigInteger`. (17) No, the incoming value is inserted directly. (18) Throws `IllegalStateException`. (19) `parallelPrefix` mutates the array and writes all prefix results; `reduce` returns a single result. (20) Subtraction is not associative. (21) No, data races can occur. (22) The default min is a sentinel, not a real element. (23) No, `compare` returns an ordering relation rather than the maximum value. (24) `Stream.max(Comparator.comparing(...))`. (25) `NaN`, `±0.0`, `±Infinity`, empty sets, rounding, and combination order.

**Conclusion:** `Integer::sum`, `Long::sum`, `Double::sum`, `Integer::min/max`, and their counterparts are convenient **binary functional operators** for `reduce`, `Map.merge`, `Collectors.toMap`, and `Arrays.parallelPrefix`. Using them correctly requires identifying the **data type**, **identity**, **empty-set handling**, **associativity**, **integer overflow**, and **IEEE 754 rules**. For simple primitive sums, mins, or maxes, specialized `Stream` terminal methods are often clearer; when an API expects a callback, method references provide concise, pure, easily tested combination rules. Never mistake a method reference for synchronization or cross-key transaction protection.

## Official Java documentation — still applicable APIs

- `Integer` — static `sum`, `min`, `max` (Since Java 8): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Integer.html
- `Long` — static `sum`, `min`, `max`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Long.html
- `Double` — static `sum`, `min`, `max`; `NaN`/signed zero: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Double.html
- `Float` — static `sum`, `min`, `max`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Float.html
- `IntBinaryOperator`, `LongBinaryOperator`, `DoubleBinaryOperator`, `BinaryOperator`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/IntBinaryOperator.html
- `IntStream`, `LongStream`, `DoubleStream` — `reduce`, `sum`, `min`, `max`, `Optional`, numerical behavior: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html
- `java.util.stream` — reduction/associativity/statelessness/parallelism: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- `Map.merge`, `ConcurrentHashMap.merge` — per-key value merging: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- `Collectors.toMap` — handling duplicate keys with a merge function: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- `Arrays.parallelPrefix` — parallel prefix accumulation: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html
- `Math.addExact` and `BigInteger.add` — overflow-checked addition / practically unbounded integers: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html
