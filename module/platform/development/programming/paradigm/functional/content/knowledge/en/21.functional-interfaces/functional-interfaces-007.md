# UnaryOperator and BinaryOperator for Same-Type Operations

In Java, a function can be represented by a **functional interface** so it can be passed as an argument, returned from another function, or used in data-processing pipelines. `UnaryOperator<T>` and `BinaryOperator<T>` are especially useful when **the inputs and output share the same type `T`**: for example, normalizing a string into another string, adding two monetary amounts into a monetary amount, or picking the better of two objects of the same kind.

This content belongs to the **Java Functional Interfaces** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We do not just study lambda and method reference syntax; we also examine how these interfaces support **pure functions**, **immutable data**, **function composition**, and trade-offs around state, side effects, and parallelization.

After this lesson, you will be able to:

- Explain the `T → T` contract of `UnaryOperator<T>` and `(T, T) → T` of `BinaryOperator<T>`.
- Distinguish them from `Function<T, R>` and `BiFunction<T, U, R>`.
- Use lambdas and method references with the right types to build transformations and combiners.
- Understand why `compose`, `andThen`, `reduce`, and `minBy`/`maxBy` have specific constraints.
- Recognize that "same type" does not mean **pure**, **associative**, **commutative**, or **thread-safe in parallel execution**.

## 1. What Does Same Type Mean?

A **unary operation** accepts one value and produces one value. For example:

```text
normalize string: String → String
increment number: Integer → Integer
apply discount:   Money → Money
```

A **binary operation** accepts two values and produces one result:

```text
add two numbers:    (Integer, Integer) → Integer
concat two strings: (String, String)   → String
pick lower price:   (Money, Money)     → Money
```

If input and output types differ, more general interfaces are appropriate:

```text
string length:       String → Integer
compare two numbers: (Integer, Integer) → Boolean
format money:        Money → String
```

Two terms to distinguish:

- **Same type (`T`)**: a compile-time type constraint, such as both input and output being `String`.
- **Same value**: not required. `String::strip` returns a string with whitespace removed; `Integer::sum` returns a sum, typically different from either input.

Same type also **does not guarantee the same object reference**. A `UnaryOperator<List<String>>` may return a new list or mutate the existing list. That is a decision about state and immutability, not something enforced by generic type parameters.

## 2. Where the Two Operators Fit in Java

`UnaryOperator` and `BinaryOperator` belong to `java.util.function`, available since Java 8. In terms of type hierarchy:

```java
@FunctionalInterface
public interface UnaryOperator<T> extends Function<T, T> {
    // Declares no additional abstract methods.
}

@FunctionalInterface
public interface BinaryOperator<T> extends BiFunction<T, T, T> {
    // Adds static methods minBy and maxBy.
}
```

This is an abbreviated representation to explain inheritance relationships, not the full JDK source code.

| Interface | Functional method signature (*SAM*) | Constraint |
| --- | --- | --- |
| `Function<T, R>` | `R apply(T value)` | Input `T`, output `R` |
| **`UnaryOperator<T>`** | **`T apply(T value)`** | **Input and output share type `T`** |
| `BiFunction<T, U, R>` | `R apply(T first, U second)` | Two inputs may differ in type; output is independent |
| **`BinaryOperator<T>`** | **`T apply(T first, T second)`** | **Both inputs and output share type `T`** |

Because they extend `Function` and `BiFunction`, both operators share the method name `apply`:

```java
import java.util.function.BinaryOperator;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> increment = value -> value + 1;
BinaryOperator<Integer> add = (left, right) -> left + right;

System.out.println(increment.apply(4));  // 5
System.out.println(add.apply(4, 7));     // 11
```

Lambda syntax expresses the **function shape**; the variable's type supplies the **target type** so Java can infer parameter types. You do not need to write `(Integer value) -> ...` in every case.

`UnaryOperator<T>` and `BinaryOperator<T>` are **specialized interfaces that communicate clearer intent** than their general counterparts. They are not brand-new function kinds at runtime: invocation still goes through the inherited SAM.

## 3. When to Choose `Function` vs `UnaryOperator`?

Both declarations below are valid:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

Function<String, String> normalizeGeneral =
        value -> value.strip().toLowerCase();

UnaryOperator<String> normalizeOperator =
        value -> value.strip().toLowerCase();

System.out.println(normalizeGeneral.apply("  FP  "));  // "fp"
System.out.println(normalizeOperator.apply("  FP  ")); // "fp"
```

In this case, `UnaryOperator<String>` emphasizes **a transformation staying within the same type domain**. It is helpful when your API specifically accepts `String → String` or `Money → Money` transformations.

If the output has a different type, you must use `Function`:

```java
Function<String, Integer> length = String::length;

// Invalid because output is Integer while input is String:
// UnaryOperator<String> wrong = String::length;
```

The choice is not merely to make code shorter:

- Use **`UnaryOperator<T>`** when the parameter's semantic role is **transforming a value of `T` into another value of `T`**.
- Use **`Function<T, R>`** when the transformation yields another type, or when a general API intentionally allows the target type to change.
- If matching input/output types is merely a **coincidence** in a general API, `Function<T, T>` remains valid. Picking the specialized name should help readers understand the contract, not just shorten generic declarations.

### Method References with `UnaryOperator`

When a method matches `T → T`, a lambda can be replaced by a method reference:

```java
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> strip = String::strip;

System.out.println(trim.apply("  Java  "));  // "Java"
System.out.println(strip.apply("  Java  ")); // "Java"
```

`String::strip` is an **unbound instance method reference**: the `String` argument to `apply` serves as the receiver of `strip()`. `String::length` does not fit `UnaryOperator<String>` because `length()` returns `int`, which boxes to `Integer`, not `String`.

`strip` was introduced in Java 11. Complete examples in this lesson target Java 17+ so `record` and `List.of` can be used.

## 4. When to Choose `BiFunction` vs `BinaryOperator`?

`BinaryOperator<T>` expresses combining **two values of the same type** into **one value of the same type**.

```java
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;

BiFunction<Integer, Integer, Integer> sumGeneral =
        (a, b) -> a + b;

BinaryOperator<Integer> sumOperator =
        (a, b) -> a + b;

System.out.println(sumGeneral.apply(2, 3));  // 5
System.out.println(sumOperator.apply(2, 3)); // 5
```

In Java, `BinaryOperator<Integer>` communicates intent more clearly when both operands and the result are `Integer`.

Method references can be used:

```java
BinaryOperator<Integer> addIntegers = Integer::sum;
BinaryOperator<String> concatenate = String::concat;

System.out.println(addIntegers.apply(3, 4));             // 7
System.out.println(concatenate.apply("functional", "FP")); // "functionalFP"
```

The two references differ in nature:

- `Integer::sum` references a **static method** `sum(int, int)`: the two arguments to `apply` fill the two parameters; Java performs necessary unboxing/boxing.
- `String::concat` references an **unbound instance method**: the first argument to `apply` is the `String` receiver, and the second argument is the string to append.

If the output has a different type, use `BiFunction<T, U, R>`. For example:

```java
BiFunction<String, String, Boolean> sameText =
        String::equalsIgnoreCase;

// Two Strings go in; result is Boolean.
// Cannot use BinaryOperator<String> for a Boolean result.
System.out.println(sameText.apply("java", "JAVA")); // true
```

You can also choose `BiPredicate<String, String>` if the primary purpose is a **true/false condition**. `BinaryOperator<String>` does not fit a comparison operation because the result type differs from the operand type.

## 5. Composing `UnaryOperator`: Order Still Matters

Because `UnaryOperator<T>` extends `Function<T, T>`, it inherits two default methods:

- `andThen(after)`: runs the current operation first, then `after`.
- `compose(before)`: runs `before` first, then the current operation.

Example:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> doubleValue = value -> value * 2;
UnaryOperator<Integer> addThree = value -> value + 3;

Function<Integer, Integer> doubleThenAdd =
        doubleValue.andThen(addThree);

Function<Integer, Integer> addThenDouble =
        doubleValue.compose(addThree);

System.out.println(doubleThenAdd.apply(4)); // (4 * 2) + 3 = 11
System.out.println(addThenDouble.apply(4)); // (4 + 3) * 2 = 14
```

Important note on **the return type of `andThen` and `compose`**: even though the starting operation is `UnaryOperator<Integer>`, the inherited methods return `Function<..., ...>`. They are **not declared to return `UnaryOperator`**.

Therefore:

```java
UnaryOperator<String> trim = String::trim;
UnaryOperator<String> upper = String::toUpperCase;

Function<String, String> clean = trim.andThen(upper);

// Does not compile: andThen returns Function<String, String>,
// not guaranteed at the type level to be UnaryOperator<String>.
// UnaryOperator<String> wrong = trim.andThen(upper);
```

If an API truly requires a `UnaryOperator<T>` after composition, create a new lambda:

```java
UnaryOperator<String> cleanOperator =
        value -> upper.apply(trim.apply(value));

System.out.println(cleanOperator.apply("  hello  ")); // "HELLO"
```

Do not cast `(UnaryOperator<String>) trim.andThen(upper)`: a returned `Function` is not required to implement `UnaryOperator`. Writing a lambda expresses the contract properly.

### Is Composition Like Addition?

Not necessarily. For arbitrary transformations:

```text
andThen(f, g): x → g(f(x))
andThen(g, f): x → f(g(x))
```

The two results can differ. You cannot arbitrarily reorder `trim`, `replace`, `round`, `discount`, or side-effecting steps and expect the same behavior. **Composition** means building a larger computation; it does not grant permission to swap step order.

When both functions are pure, we can reason via intermediate values. If either function mutates external state or performs I/O, order becomes part of the behavior that must be controlled.

## 6. `BinaryOperator` in `Stream.reduce`

`Stream.reduce` is where `BinaryOperator<T>` commonly appears: combining multiple `T` values into a single `T` result.

```java
import java.util.List;
import java.util.function.BinaryOperator;

List<Integer> values = List.of(2, 3, 4);

BinaryOperator<Integer> multiply = (a, b) -> a * b;
int product = values.stream().reduce(1, multiply);

System.out.println(product); // 24
```

In `reduce(1, multiply)`:

- `1` is the **identity element** for multiplication: `1 × x = x × 1 = x`.
- `multiply` combines two values into one value of the same type.
- Integer multiplication within an assumed overflow-free range is **associative**: grouping `(a × b) × c` or `a × (b × c)` yields the same result.

Java also provides the `reduce(BinaryOperator<T>)` overload returning `Optional<T>` when no identity is supplied:

```java
import java.util.Optional;

Optional<Integer> maximum =
        values.stream().reduce(Integer::max);

System.out.println(maximum.orElseThrow()); // 4
```

Returning `Optional` is necessary because the stream might be empty, leaving no element to pick when no initial value is provided.

### Important Laws When Using `reduce`

For `reduce(identity, operator)` to behave properly, especially for **parallel streams**, the operation must be **associative** and `identity` must be a valid identity element:

```text
op(op(a, b), c) = op(a, op(b, c))

op(identity, x) = x
op(x, identity) = x
```

Subtraction fails associativity:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Thus, you should not use `(a, b) -> a - b` as the combiner for a parallel reduction and expect every grouping to match. Nor is `0` a two-sided identity for subtraction because `0 - x` does not equal `x`.

**Associativity does not imply commutativity.** String concatenation is associative:

```text
("a" + "b") + "c" = "a" + ("b" + "c")
```

yet not commutative because `"a" + "b"` differs from `"b" + "a"`. With parallel streams, consider source ordering characteristics, the operation, and the terminal operation contract; do not assume "parallel allows reordering values."

### Side Effects Inside `reduce` Create Risk

```java
BinaryOperator<Integer> unsafe = (a, b) -> {
    System.out.println("Combine " + a + " and " + b);
    return a + b;
};
```

This may still compute the sum, yet the log lines become side effects whose order depends on how the stream executes. In a parallel stream, combinations can run across multiple threads. If the combiner mutates a shared object, there is also risk of race conditions or corrupted results.

In functional programming style, reductions should use **pure functions** that produce new results or combine immutable objects. If tracing is needed, design a separate observation boundary rather than assuming `reduce` callback order is fixed.

## 7. `BinaryOperator.minBy` and `maxBy`

`BinaryOperator` provides two convenient **static** methods:

```java
static <T> BinaryOperator<T> minBy(Comparator<? super T> comparator)
static <T> BinaryOperator<T> maxBy(Comparator<? super T> comparator)
```

They build an operator that picks **one of two same-type values** according to a `Comparator`. This is an interesting example because the result is neither a sum nor a brand-new object; the result can be one of the two input objects themselves.

```java
import java.util.Comparator;
import java.util.function.BinaryOperator;

Comparator<String> byLength = Comparator.comparingInt(String::length);

BinaryOperator<String> shorter = BinaryOperator.minBy(byLength);
BinaryOperator<String> longer = BinaryOperator.maxBy(byLength);

System.out.println(shorter.apply("FP", "functional")); // "FP"
System.out.println(longer.apply("FP", "functional"));  // "functional"
```

They combine cleanly with `reduce` to find the optimal element:

```java
import java.util.List;
import java.util.Optional;

List<String> labels = List.of("FP", "lambda", "functional");

Optional<String> longest =
        labels.stream().reduce(BinaryOperator.maxBy(byLength));

System.out.println(longest.orElse("none")); // "functional"
```

Assuming the `Comparator` establishes a consistent ordering over inputs. If two elements tie under the comparator, how the representative element is picked matters when business logic requires deterministic stability; a secondary tie-breaker criterion can be added:

```java
Comparator<String> byLengthThenAlphabetical =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

Now `maxBy` prefers the longer string; on equal length, it prefers the lexicographically greater string as defined by the comparator.

`minBy` and `maxBy` are **not** instance methods of `BinaryOperator` and do not perform arithmetic. They construct a binary operator from a supplied comparator.

## 8. Complete Example: Designing Operations with an Immutable Money Type

Let us illustrate a pricing flow using `UnaryOperator` for **amount transformation policies** and `BinaryOperator` for **combining amounts**.

Hypothetical store policy:

1. Subtotal equals the sum of line-item prices in the cart.
2. Apply a `10%` discount on the subtotal, using integer division in Vietnamese dong.
3. If the **post-discount** amount is below `300,000` VND, add `30,000` VND shipping fee.
4. All amounts are non-negative integers; multi-currency handling is omitted in this example.

The Java 17+ code below can be saved as a standalone `PricingOperators` class:

```java
import java.util.List;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public class PricingOperators {

    // record for a monetary value, no setters.
    record MoneyVnd(long amount) {
        MoneyVnd {
            if (amount < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
        }
    }

    // Two MoneyVnd values into one MoneyVnd.
    static final BinaryOperator<MoneyVnd> ADD =
            (left, right) -> new MoneyVnd(
                    Math.addExact(left.amount(), right.amount())
            );

    // One MoneyVnd input, one discounted MoneyVnd output.
    static final UnaryOperator<MoneyVnd> DISCOUNT_10_PERCENT =
            original -> new MoneyVnd(
                    Math.subtractExact(
                            original.amount(),
                            original.amount() / 10
                    )
            );

    // Shipping fee depends on the post-discount price.
    static final UnaryOperator<MoneyVnd> ADD_SHIPPING =
            discounted -> {
                long fee = discounted.amount() >= 300_000
                        ? 0
                        : 30_000;

                return new MoneyVnd(
                        Math.addExact(discounted.amount(), fee)
                );
            };

    public static void main(String[] args) {
        List<MoneyVnd> items = List.of(
                new MoneyVnd(120_000),
                new MoneyVnd(80_000),
                new MoneyVnd(50_000)
        );

        MoneyVnd subtotal = items.stream()
                .reduce(new MoneyVnd(0), ADD);

        // andThen returns Function<MoneyVnd, MoneyVnd>.
        Function<MoneyVnd, MoneyVnd> calculateFinal =
                DISCOUNT_10_PERCENT.andThen(ADD_SHIPPING);

        MoneyVnd finalAmount = calculateFinal.apply(subtotal);

        System.out.println("Subtotal: " + subtotal.amount());
        System.out.println("Total: " + finalAmount.amount());
    }
}
```

Output:

```text
Subtotal: 250000
Total: 255000
```

Step-by-step breakdown:

| Step | Operation | Value (VND) |
| --- | --- | ---: |
| Sum of line items | `BinaryOperator<MoneyVnd> ADD` | 250,000 |
| `10%` discount | `UnaryOperator<MoneyVnd> DISCOUNT_10_PERCENT` | 225,000 |
| Add shipping fee | `UnaryOperator<MoneyVnd> ADD_SHIPPING` | 255,000 |

**Why split it this way?**

- `MoneyVnd` is a data type expressing **unit and invariant**: amounts in this example are non-negative.
- `ADD` takes two money values and returns a new money value; it fits `reduce` via associative addition and `MoneyVnd(0)` as identity, within non-overflow bounds.
- `DISCOUNT_10_PERCENT` and `ADD_SHIPPING` are two **rules transforming one money value into another**, so `UnaryOperator<MoneyVnd>` is used.
- `andThen` makes **policy order** explicit. Changing the order to add shipping before discounting yields a different business result; do not swap arbitrarily.
- Transformations never mutate the input `MoneyVnd`. A new value is produced at every step, making reasoning and testing straightforward.

`Math.addExact` and `Math.subtractExact` throw `ArithmeticException` on overflow. Here we **do not** silently convert exceptions into wrong amounts; real systems should enforce bounds checking, error handling, or choose an appropriate monetary numeric type. `record` expresses shallowly immutable data; for types with fields holding mutable objects, deep immutability must still be examined.

## 9. Is It Wrong to Rewrite the Example with `Function` or `BiFunction`?

No. A specialized interface does not create computational power that its parent interface cannot represent:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<MoneyVnd, MoneyVnd> discount = DISCOUNT_10_PERCENT;
BiFunction<MoneyVnd, MoneyVnd, MoneyVnd> sum = ADD;
```

Both assignments are valid because `UnaryOperator<MoneyVnd>` is a `Function<MoneyVnd, MoneyVnd>`, and `BinaryOperator<MoneyVnd>` is a `BiFunction<MoneyVnd, MoneyVnd, MoneyVnd>`.

However, assignment does not work in the reverse direction:

```java
Function<MoneyVnd, MoneyVnd> plain =
        value -> value;

// Does not compile merely because generic signatures match:
// UnaryOperator<MoneyVnd> operator = plain;

// To get a UnaryOperator, explicitly create an adapting lambda:
UnaryOperator<MoneyVnd> adapted = plain::apply;
```

This is a key point about **interface type relationships**: `UnaryOperator` is a **subtype** of `Function`; an object typed only as `Function` does not automatically become an implementation of the subtype.

The same applies to `BiFunction<T, T, T>` and `BinaryOperator<T>`. If an API expects a binary operator, you can write:

```java
BiFunction<MoneyVnd, MoneyVnd, MoneyVnd> generic =
        (a, b) -> new MoneyVnd(Math.addExact(a.amount(), b.amount()));

BinaryOperator<MoneyVnd> adaptedBinary =
        (a, b) -> generic.apply(a, b);
```

The adapter is required at the type level, though `generic` itself remains a general contract. In practice, declare `BinaryOperator` from the start when that reflects the true meaning of the operation.

## 10. Mutable Data and Side Effects: Operator Types Do Not Guarantee Purity

With the same input/output `List<String>`, two implementations can behave very differently.

**In-place mutation approach**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.UnaryOperator;

UnaryOperator<List<String>> addItemInPlace = values -> {
    values.add("new");
    return values;
};

List<String> original = new ArrayList<>(List.of("old"));
List<String> result = addItemInPlace.apply(original);

System.out.println(original); // [old, new]
System.out.println(result == original); // true
```

The function has a side effect because it mutates the input list. Results of subsequent calls may depend on mutated state.

**Returning a new copy approach**:

```java
UnaryOperator<List<String>> appendImmutable = values -> {
    List<String> copy = new ArrayList<>(values);
    copy.add("new");
    return List.copyOf(copy);
};

List<String> original = new ArrayList<>(List.of("old"));
List<String> result = appendImmutable.apply(original);

System.out.println(original); // [old]
System.out.println(result);   // [old, new]
System.out.println(result == original); // false
```

The second function leaves the passed-in list untouched. `List.copyOf` returns a list that disallows structural mutation; it does not automatically make inner elements deeply immutable if elements themselves are mutable objects.

**Both examples have type `UnaryOperator<List<String>>`.** Therefore, purity cannot be inferred from generics alone. For safer composition and parallel processing, prefer immutable data and avoid sharing mutable objects across callbacks.

You can also write a `BinaryOperator<List<String>>` concatenating two lists; returning a fresh copy fits better than a combiner mutating one of its inputs, especially inside `reduce`. Still, repeated copying can cost memory and time. For large datasets, consider `collect` with an appropriate collector or more efficient persistent/immutable data structures.

## 11. Variants for Primitive Types

`UnaryOperator<Integer>` and `BinaryOperator<Integer>` work with `Integer`, which may incur boxing/unboxing. Java provides specialized variants for primitive types:

| Interface | SAM | Primitive same-type mapping |
| --- | --- | --- |
| `IntUnaryOperator` | `int applyAsInt(int operand)` | `int → int` |
| `IntBinaryOperator` | `int applyAsInt(int left, int right)` | `(int, int) → int` |
| `LongUnaryOperator` | `long applyAsLong(long operand)` | `long → long` |
| `LongBinaryOperator` | `long applyAsLong(long left, long right)` | `(long, long) → long` |
| `DoubleUnaryOperator` | `double applyAsDouble(double operand)` | `double → double` |
| `DoubleBinaryOperator` | `double applyAsDouble(double left, double right)` | `(double, double) → double` |

Example:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = number -> number * number;
IntBinaryOperator addExact = Math::addExact;

System.out.println(square.applyAsInt(6));       // 36
System.out.println(addExact.applyAsInt(3, 4));  // 7
```

`IntUnaryOperator` and `IntBinaryOperator` reduce object conversions in dedicated integer processing paths. However, primitive types still have overflow limits; `square` above can produce an incorrect result if `number * number` exceeds `int` range.

Some primitive interfaces provide their own composition methods returning the primitive interface itself, e.g., `IntUnaryOperator.andThen` returns `IntUnaryOperator`. This differs from `UnaryOperator<T>`, which inherits `Function.andThen` returning `Function`.

## 12. Common Misconceptions

**"UnaryOperator is only for adding one."** False. "Unary" means **one operand** — it can normalize, uppercase, apply a discount, round, or produce a modified copy of the same type.

**"BinaryOperator is only for math."** False. It can also concatenate strings, merge sets, select an element via a comparator, or combine two business objects.

**"Same output type means the value cannot change."** False. `String → String` can clean a string; `Money → Money` can alter an amount. Generics describe types, not value equality.

**"Any BinaryOperator is automatically valid for parallel reduce."** False. You must check associativity, identity element, and side effects. Subtraction is the classic counterexample.

**"`UnaryOperator` and `Function<T, T>` are the same type."** False in Java's type system. `UnaryOperator` is a subtype; a general `Function` cannot be assigned back without adaptation.

**"`andThen` on UnaryOperator returns a UnaryOperator."** False for this generic interface: the method inherited from `Function` returns `Function`. To get a `UnaryOperator`, write a new lambda with the matching signature.

**"Operators are pure functions by default."** False. A lambda can log, mutate external variables, modify lists, or access the network. Functional interfaces do not enforce purity.

**"`minBy` is only for numbers."** False. It works with any `T` that has a matching `Comparator<? super T>`.

**"`reduce` always produces a result when the list is empty."** Only the overload with an identity returns `T` using the initial identity value. `reduce(BinaryOperator<T>)` returns `Optional<T>` because there may be no values to combine.

**"Method references automatically fix null errors."** False. `String::trim` still throws `NullPointerException` on a null receiver. If null is an allowed state, handle it per the data contract.

## 13. Practice Exercises

### Exercise 1 — Choosing the Right Interface

Choose `UnaryOperator`, `BinaryOperator`, `Function`, or `BiFunction` for each operation:

1. Normalize a `String` and return a `String`.
2. Get the length of a `String` as an `Integer`.
3. Concatenate two `String`s into one `String`.
4. Compare two `Integer`s and return a `Boolean`.
5. Take a `MoneyVnd` and return a discounted `MoneyVnd`.

**Suggested answers:** (1) `UnaryOperator<String>`; (2) `Function<String, Integer>`; (3) `BinaryOperator<String>`; (4) `BiFunction<Integer, Integer, Boolean>` or `BiPredicate<Integer, Integer>` if intended as a condition; (5) `UnaryOperator<MoneyVnd>`.

### Exercise 2 — Predicting Composition Order

Given:

```java
UnaryOperator<Integer> minusTwo = value -> value - 2;
UnaryOperator<Integer> triple = value -> value * 3;

Function<Integer, Integer> a = minusTwo.andThen(triple);
Function<Integer, Integer> b = minusTwo.compose(triple);

System.out.println(a.apply(5));
System.out.println(b.apply(5));
```

Calculate the results before running. **Answer:** `a.apply(5) = (5 - 2) * 3 = 9`, while `b.apply(5) = (5 * 3) - 2 = 13`. Step order cannot be swapped arbitrarily.

### Exercise 3 — Identifying an Invalid Reduction

Suppose we have:

```java
BinaryOperator<Integer> subtract = (left, right) -> left - right;
int value = List.of(10, 3, 2).stream().reduce(0, subtract);
```

Why should you not switch to `parallelStream()` and expect the same result? Point out the violated algebraic property and propose a combiner with an identity and associativity, such as `Integer::sum` with identity `0`.

### Exercise 4 — Using `minBy` for Business Objects

Given:

```java
record Product(String sku, long priceVnd) {}
```

Create a `Comparator<Product>` by `priceVnd`, then use `BinaryOperator.minBy` to select the cheaper of two products. Then use `Stream.reduce` with that operator to find the cheapest product in a potentially empty list. What type will you return if not using an identity?

**Suggested answer:**

```java
Comparator<Product> byPrice =
        Comparator.comparingLong(Product::priceVnd);

BinaryOperator<Product> cheaper =
        BinaryOperator.minBy(byPrice);

Optional<Product> cheapest = products.stream().reduce(cheaper);
```

This is `Optional<Product>` because `products` may be empty. If two prices tie, add a tie-breaking policy if deterministic output is required, such as comparing by `sku` next.

### Exercise 5 — Spotting Side Effects

Both transformations below share type `UnaryOperator<List<Integer>>`. Identify which mutates the input list and why it poses a risk in multi-step pipelines:

```java
UnaryOperator<List<Integer>> mutate = values -> {
    values.add(1);
    return values;
};

UnaryOperator<List<Integer>> copyAndAppend = values -> {
    List<Integer> copy = new ArrayList<>(values);
    copy.add(1);
    return List.copyOf(copy);
};
```

**Answer:** `mutate` directly modifies `values`; `copyAndAppend` creates a new list, avoiding external mutation. Both share the exact same type signature; the function body determines whether side effects occur.

### Exercise 6 — Extending the Pricing Policy

In the `PricingOperators` example, add `UnaryOperator<MoneyVnd> CAP_AT_500K`: if the price exceeds `500,000` VND, cap it at `500,000`; otherwise leave it unchanged. Compose this step **after** shipping via `andThen` and predict the result for an initial cart total of `700,000` VND. Then reflect: does capping total price after shipping make business sense? A type-correct operation can still be **wrong policy** if placed at the wrong step.

### Self-Check Question

Does a `(T, T) → T` operation guarantee safety for `parallelStream().reduce`? **No.** It only guarantees type shape. You must verify associativity, a valid identity when used, purity, shared state, and ordering characteristics of the operation.

## 14. Summary and Guiding Principles

`UnaryOperator<T>` and `BinaryOperator<T>` allow Java's type model to state clearly that an operation **preserves the data type** across one or two operands. They are useful when transforming strings, monetary amounts, business objects, and reducing data in streams.

When designing in functional style, check each item in turn:

1. Is the operation **unary** or **binary**? Are input and output types genuinely identical?
2. Does using the specialized interface help readers understand the **business contract**?
3. Is the operation pure, avoiding mutating input data and relying on hidden state?
4. When composing multiple `UnaryOperator`s, which **order** is business-correct?
5. When using `BinaryOperator` in `reduce`, is the operation **associative**, with a valid identity, and suited for parallel execution?
6. When working with money, primitives, or mutable objects, have **overflow, rounding, immutability, and performance** been considered?

Choosing the right operator aligns type declarations closer to the computation's meaning. Yet the greater value of functional programming lies in the accompanying decisions: writing pure functions easy to reason about, keeping data immutable where appropriate, composing intentionally, and controlling side effects at clear boundaries.
