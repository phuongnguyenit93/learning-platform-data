# Predicate, Function, Consumer, Supplier, and Primitive Variants in Java 27

In Java, a **functional interface** describes a behavior that can be passed to a method, stored in a variable, composed with other behavior, or used in APIs such as Stream, Optional, and Map. The four most frequently used interfaces in `java.util.function` are:

- `Predicate<T>`: tests a condition and returns `boolean`.
- `Function<T, R>`: transforms data from `T` to `R`.
- `Consumer<T>`: accepts data and performs an action, returning no result.
- `Supplier<T>`: provides data when called, taking no arguments.

Java also provides variants for two inputs, same-type operations, and primitive types (`int`, `long`, `double`, and `boolean` in certain groups) to express intent more clearly and avoid unnecessary boxing/unboxing.

This article belongs to the **Lambdas and Functional Interfaces** chapter in the **Java 27 and Related Knowledge** module. The content focuses on official APIs supported in current Java; no preview features or deprecated techniques are used.

## 1. Background: functional interfaces and lambdas

A functional interface is an interface with **one functional abstract method** (*single abstract method*, SAM) under Java language rules. It can still contain `default` methods, `static` methods, `private` methods, and method declarations corresponding to public methods of `Object` without increasing the number of functional abstract methods.

```java
@FunctionalInterface
interface TextRule {
    boolean accepts(String input);

    default boolean rejects(String input) {
        return !accepts(input);
    }
}
```

A lambda can supply the implementation for the abstract method:

```java
TextRule nonBlank = text -> text != null && !text.isBlank();

System.out.println(nonBlank.accepts("Java")); // true
System.out.println(nonBlank.accepts("   "));   // false
```

The `@FunctionalInterface` annotation is not mandatory for an interface to count as a functional interface, but you should use it when defining custom SAM contracts: the compiler will warn if an accidental future change breaks the rules.

### 1.1. Target typing

A lambda has no standalone inherent type like `String` or `int`; the compiler needs context to determine the *target type*:

```java
java.util.function.Predicate<String> check = s -> s.length() >= 3;
java.util.function.Function<String, Integer> length = s -> s.length();
java.util.function.Consumer<String> print = s -> System.out.println(s);
java.util.function.Supplier<String> greeting = () -> "Hello";
```

With the same parameter `s`:

- `check` has `test(String)` returning `boolean`.
- `length` has `apply(String)` returning `Integer`; the `int` from `length()` is boxed.
- `print` has `accept(String)` returning `void`.
- `greeting` has `get()` returning `String` and takes no arguments.

Without a suitable target type, the compiler cannot interpret a bare lambda as a standalone expression:

```java
// Invalid: no target type yet.
// var rule = s -> s.isBlank();
```

You can declare the type explicitly or pass the lambda directly to a method parameter whose type is a functional interface.

### 1.2. A lambda does not imply a pure function

The `Function` type does not force `apply` calls to be pure or side-effect-free. `Supplier` does not automatically cache, `Consumer` does not automatically execute asynchronously, and `Predicate` is not guaranteed by the runtime to always return the same result for the same input.

**The domain contract and usage** determine whether behavior is pure, thread-safe, idempotent, or resource-intensive.

## 2. Comparison table of the four core interfaces

| Interface | SAM | Mental model | When to use |
|---|---|---|---|
| `Predicate<T>` | `boolean test(T value)` | `T -> boolean` | Filtering, checking, validating |
| `Function<T, R>` | `R apply(T value)` | `T -> R` | Transforming, mapping data |
| `Consumer<T>` | `void accept(T value)` | `T -> void` | Printing, logging, emitting events, updating targets |
| `Supplier<T>` | `T get()` | `() -> T` | Fallback values, on-demand creation, factories |

Example working with the same string:

```java
import java.util.function.*;

Predicate<String> valid = text -> text != null && !text.isBlank();
Function<String, Integer> count = String::length;
Consumer<String> logger = System.out::println;
Supplier<String> fallback = () -> "No value yet";

String name = "Java";

System.out.println(valid.test(name)); // true
System.out.println(count.apply(name)); // 4
logger.accept(name);                  // Java
System.out.println(fallback.get());    // No value yet
```

There is no need to create a custom interface when a standard interface accurately expresses your intent. Conversely, if the contract carries important domain semantics, multiple related methods, or specific checked exceptions, a project-defined interface may make more sense.

## 3. `Predicate<T>`: describing a condition

`Predicate<T>` is used to test whether an object satisfies a condition.

```java
import java.util.function.Predicate;

Predicate<Integer> positive = number -> number > 0;

System.out.println(positive.test(10)); // true
System.out.println(positive.test(-3)); // false
```

In this example, `Predicate<Integer>` takes an `Integer` and `test` returns a primitive `boolean`.

### 3.1. Combining conditions with `and`, `or`, and `negate`

`Predicate` provides default methods for composing rules:

- `and(other)`: both conditions are true.
- `or(other)`: at least one condition is true.
- `negate()`: negates the condition.

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> lessThan100 = n -> n < 100;

Predicate<Integer> valid = positive.and(lessThan100);
Predicate<Integer> invalid = valid.negate();

System.out.println(valid.test(50));    // true
System.out.println(valid.test(150));   // false
System.out.println(invalid.test(-2));  // true
```

`and` and `or` use **short-circuit evaluation**:

- `left.and(right)` does not call `right.test(value)` if `left` returns `false`.
- `left.or(right)` does not call `right.test(value)` if `left` returns `true`.
- If a required evaluation throws an exception, the exception propagates out of the call; no normal `boolean` result is produced.

Null-safe example:

```java
import java.util.Objects;

Predicate<String> nonNull = Objects::nonNull;
Predicate<String> nonBlank = text -> !text.isBlank();

Predicate<String> validText = nonNull.and(nonBlank);

System.out.println(validText.test(null));    // false
System.out.println(validText.test("Java"));  // true
```

On `null` input, `nonNull` returns `false`, so `nonBlank` does not run and `isBlank()` is not invoked on `null`.

**Do not** reverse the order to `nonBlank.and(nonNull)` if `nonBlank` does not check for null itself: the first evaluation would throw `NullPointerException`.

### 3.2. `Predicate.not` and `Predicate.isEqual`

Java provides helpful static methods:

```java
Predicate<String> notBlank = Predicate.not(String::isBlank);
Predicate<String> isJava = Predicate.isEqual("Java");

System.out.println(notBlank.test("abc")); // true
System.out.println(isJava.test("Java"));   // true
System.out.println(isJava.test(null));     // false
```

`Predicate.not(predicate)` returns the negation of the given predicate. It can read more cleanly than `predicate.negate()` when paired with a method reference.

`Predicate.isEqual(target)` tests equality with semantics equivalent to `Objects.equals(target, value)`, allowing `null` checks without manually calling `equals` on a nullable reference.

### 3.3. `Predicate` in `Stream` and `Optional`

`Stream.filter` accepts a predicate (more precisely, a type compatible with `Predicate<? super T>`):

```java
import java.util.List;
import java.util.function.Predicate;

List<String> names = List.of("An", " ", "Binh", "Java");

List<String> meaningful = names.stream()
        .filter(Predicate.not(String::isBlank))
        .toList();

System.out.println(meaningful); // [An, Binh, Java]
```

`Optional.filter` also accepts a predicate:

```java
import java.util.Optional;

Optional<String> result = Optional.of("Java")
        .filter(text -> text.length() >= 3);

System.out.println(result.orElse("Not matching")); // Java
```

If the predicate fails, `Optional.filter` returns an empty `Optional`. If the `Optional` is already empty, the predicate is not invoked.

### 3.4. A `Predicate` does not replace an error-explaining result

A predicate only returns `true` or `false`. If input validation needs to explain in detail why something is invalid, do not cram all business validation into a complex predicate and lose the failure reasons.

You can use predicates for quick filtering and a structured result type (for example, a record describing errors) in formal validation steps.

## 4. `Function<T, R>`: transforming data

`Function<T, R>` takes a value of type `T` and returns a value of type `R`:

```java
import java.util.function.Function;

Function<String, Integer> parseNumber = Integer::parseInt;

Integer number = parseNumber.apply("42");
System.out.println(number); // 42
```

`Function<String, Integer>` does not handle invalid data on its own. `Integer.parseInt("abc")` still throws `NumberFormatException`; that belongs to the behavior of the supplied function.

### 4.1. `andThen`: process first, then next

`f.andThen(g)` corresponds to `g(f(x))`:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<String, Integer> parseAndDouble = parse.andThen(doubleValue);

System.out.println(parseAndDouble.apply("21")); // 42
```

Steps:

1. `parse.apply("21")` returns `21`.
2. `doubleValue.apply(21)` returns `42`.

If `parse` throws an exception, `doubleValue` is not called.

### 4.2. `compose`: run a function before the current function's input

`f.compose(g)` corresponds to `f(g(x))`:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<String, Integer> result = doubleValue.compose(parse);

System.out.println(result.apply("21")); // 42
```

Cheat sheet:

| Syntax | Execution order |
|---|---|
| `f.andThen(g)` | Run `f`, then `g` |
| `f.compose(g)` | Run `g`, then `f` |

Not only the method names, but also the **input and output types** must align when composing. Both `andThen` and `compose` reject a `null` function argument with `NullPointerException` per the API contract.

### 4.3. `Function.identity()`

`Function.identity()` returns a function that always returns its input argument unchanged:

```java
Function<String, String> unchanged = Function.identity();

System.out.println(unchanged.apply("Java")); // Java
```

It is useful when an API requires a transformation function, yet in the current case you want to keep the input object as is.

### 4.4. `Function` in `Stream.map`

`Stream.map` transforms each element using a function:

```java
List<String> words = List.of("java", "lambda");

List<Integer> lengths = words.stream()
        .map(String::length)
        .toList();

System.out.println(lengths); // [4, 6]
```

Here `String::length` adapts to `Function<String, Integer>`; the primitive `int` is boxed into `Integer`.

If you only need integer calculations, `mapToInt` usually expresses that need more accurately; the primitive variants section explains this.

### 4.5. `Function` in `Map.computeIfAbsent`

`Map.computeIfAbsent` takes a mapping function to compute a value when the key is not already mapped to a non-null value:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> lengths = new HashMap<>();

int value = lengths.computeIfAbsent("Java", String::length);
System.out.println(value); // 4
```

If the mapping function returns `null`, `computeIfAbsent` does not record a new mapping for that key. For maps with special concurrency behavior, read the implementation's contract instead of assuming computation always runs at most once.

## 5. `Consumer<T>`: performing an action

`Consumer<T>` accepts a value of type `T` and returns no result:

```java
import java.util.function.Consumer;

Consumer<String> show = System.out::println;
show.accept("Hello Java");
```

Common uses: printing data, emitting events, logging, updating a target object, or forwarding data to another system.

**`Consumer` does not strictly require side effects**; however, this type is typically chosen when the main intent is performing an action rather than producing a value for further transformation.

### 5.1. Chaining actions with `andThen`

`Consumer.andThen(other)` runs the current consumer first and then runs the second consumer with the **same input**:

```java
Consumer<String> printUpper = text ->
        System.out.println(text.toUpperCase());

Consumer<String> printLength = text ->
        System.out.println("Length: " + text.length());

Consumer<String> combined = printUpper.andThen(printLength);

combined.accept("Java");
```

Output:

```text
JAVA
Length: 4
```

If the first consumer throws an exception, the second consumer is **not** called. `andThen(null)` is not a way to specify "no follow-up action"; the argument must be non-`null`.

### 5.2. `Consumer` in `forEach`

`Iterable.forEach`, `Stream.forEach`, and `Map.forEach` use consumer variants:

```java
List<String> names = List.of("An", "Binh", "Chi");

names.forEach(System.out::println);
```

For a sequential stream with encounter order like this example, output typically follows the data order. However, with a **parallel stream**, never assume `forEach` processes elements in input order:

```java
names.parallelStream().forEach(System.out::println);
```

If action order matters on a stream with encounter order, `forEachOrdered` preserves that order:

```java
names.parallelStream().forEachOrdered(System.out::println);
```

Even so, pipeline designs should generally avoid shared side effects, especially in parallel execution. If the goal is building a resulting collection, use `map`, `filter`, `collect`, or `toList()` instead of mutating an external list from `forEach`.

### 5.3. Do not rely on `Consumer` for transactional guarantees

`Consumer<T>` says nothing about retry policies, replayability, idempotency, or transactions. If it writes to a database or publishes a message, design explicit handling for partial success and thrown exceptions.

## 6. `Supplier<T>`: providing a value when called

`Supplier<T>` takes no arguments and returns a value of type `T`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> newList = ArrayList::new;

List<String> first = newList.get();
List<String> second = newList.get();

System.out.println(first == second); // false
```

Each invocation here creates a new `ArrayList` because **that is how the lambda/method reference is defined**. The `Supplier` interface itself neither requires creating a new instance nor provides caching.

### 6.1. Lazy fallback with `Optional.orElseGet`

`Optional.orElseGet` takes `Supplier<? extends T>`. The supplier is called only when the `Optional` is empty:

```java
import java.util.Optional;

static String expensiveFallback() {
    System.out.println("Creating fallback value");
    return "Guest";
}

static void example() {
    String present = Optional.of("An")
            .orElseGet(() -> expensiveFallback());

    System.out.println(present); // An
}
```

In this example, `expensiveFallback()` does not run because the `Optional` already has a value.

Compare with:

```java
String result = Optional.of("An").orElse(expensiveFallback());
```

Here Java must evaluate the `expensiveFallback()` argument before calling `orElse`, so fallback creation runs **even when not needed**.

Use `orElseGet` when the fallback has a cost or side effect to avoid, whereas `orElse` is generally fine for constants or very cheap expressions.

### 6.2. `Supplier` in `Stream.generate`

`Stream.generate` accepts a Supplier to produce elements on demand as the stream processes them:

```java
import java.util.stream.Stream;

List<String> values = Stream.generate(() -> "tick")
        .limit(3)
        .toList();

System.out.println(values); // [tick, tick, tick]
```

`Stream.generate` produces an unbounded stream; use `limit` or another bounding mechanism if you intend to consume all results. With a stateful supplier, using it in a parallel pipeline requires special care regarding reusability and concurrency.

### 6.3. `Supplier` does not guarantee thread safety

Two threads can call the same `Supplier`. If the supplier reads/writes unsynchronized mutable state, a race condition can still occur. Thread safety must come from the function's design and the objects it uses, not from the interface name.

## 7. When should you use which interface?

| Scenario | Choose interface | Example |
|---|---|---|
| Check if an order meets a condition | `Predicate<Order>` | `order -> order.total() > 0` |
| Convert an order into a DTO | `Function<Order, OrderDto>` | `OrderDto::from` |
| Log an event | `Consumer<Event>` | `logger::record` |
| Supply the current timestamp | `Supplier<Instant>` | `Instant::now` |
| Compare two inputs | `BiPredicate<A, B>` | `(a, b) -> a.equals(b)` if `a` is non-null |
| Combine two values | `BiFunction<A, B, R>` | `(a, b) -> a + b` |
| Process a key-value pair | `BiConsumer<K, V>` | `(k, v) -> ...` |
| Transform a single value of the same type | `UnaryOperator<T>` | `String::strip` |
| Combine two values of the same type | `BinaryOperator<T>` | `Integer::sum` |

Choose based on **observable behavior**, not on how many lines are in the lambda. A transformation can still throw an exception; a consumer can still be complex; what matters is the API contract.

## 8. `BiPredicate`, `BiFunction`, and `BiConsumer`: two input parameters

Three of the four core interfaces have two-argument variants for the Predicate, Function, and Consumer groups:

```java
import java.util.function.*;

BiPredicate<String, Integer> minLength =
        (text, min) -> text.length() >= min;

BiFunction<Integer, Integer, Integer> add = Integer::sum;

BiConsumer<String, Integer> printScore =
        (name, score) -> System.out.println(name + ": " + score);

System.out.println(minLength.test("Java", 3)); // true
System.out.println(add.apply(20, 22));        // 42
printScore.accept("An", 9);
```

| Interface | Abstract method | Return type |
|---|---|---|
| `BiPredicate<T, U>` | `test(T, U)` | `boolean` |
| `BiFunction<T, U, R>` | `apply(T, U)` | `R` |
| `BiConsumer<T, U>` | `accept(T, U)` | `void` |

- `BiPredicate` has `and`, `or`, and `negate` just like `Predicate`.
- `BiFunction` has `andThen`, but has no `compose` counterpart like `Function`.
- `BiConsumer` has `andThen`; both consumers receive the same pair of inputs.
- There is no standard `BiSupplier`, because a Supplier by definition takes no inputs.

### 8.1. `Map.forEach` uses `BiConsumer`

```java
import java.util.Map;

Map<String, Integer> stock = Map.of("Pen", 10, "Notebook", 5);

stock.forEach((name, quantity) ->
        System.out.println(name + ": " + quantity));
```

`Map.forEach` passes both key and value to the action. With `Map.of`, **do not assume a fixed iteration order**; if a specific order is needed, use a collection with an ordering contract or sort beforehand.

### 8.2. `BiFunction.andThen`

```java
BiFunction<Integer, Integer, Integer> sum = Integer::sum;
Function<Integer, String> label = total -> "Total = " + total;

BiFunction<Integer, Integer, String> described = sum.andThen(label);

System.out.println(described.apply(10, 20)); // Total = 30
```

The `label` function is applied to the **result** of `sum`, not separately to each argument.

## 9. `UnaryOperator` and `BinaryOperator`: same input and output types

`UnaryOperator<T>` is a specialization of `Function<T, T>`: input and output have the same type.

```java
import java.util.function.UnaryOperator;

UnaryOperator<String> normalize = String::strip;

System.out.println(normalize.apply("  Java  ")); // Java
```

`BinaryOperator<T>` is a specialization of `BiFunction<T, T, T>`:

```java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> sum = Integer::sum;

System.out.println(sum.apply(10, 32)); // 42
```

`BinaryOperator.minBy(comparator)` and `BinaryOperator.maxBy(comparator)` produce operators selecting the smallest or largest element according to a comparator. They are useful with `Stream.reduce` when both operands and the result share the same type.

**Note on reduction:** if an operator is used in a parallel `reduce`, the operation must satisfy the **associativity** contract required by reduction. Not every `BinaryOperator` is suitable for parallel reduction; for example, ordinary subtraction is not associative.

## 10. Why does Java have primitive functional interfaces?

A lambda using `Predicate<Integer>` works with the `Integer` wrapper:

```java
Predicate<Integer> isEven = value -> value % 2 == 0;
```

When working with `int` data, converting between `int` and `Integer` can incur boxing/unboxing. In large loops or numeric pipelines, this can be unnecessary overhead, although the actual impact depends on the JVM and workload.

Java provides specialized interfaces such as `IntPredicate`:

```java
import java.util.function.IntPredicate;

IntPredicate isEven = value -> value % 2 == 0;

System.out.println(isEven.test(8)); // true
```

`IntPredicate.test` accepts `int` directly, without requiring `Integer` in its signature.

### 10.1. Distinguishing input and output specialization

There are three directions of specialization:

1. **Primitive input**: `IntFunction<R>` accepts `int` and returns `R`.
2. **Primitive output**: `ToIntFunction<T>` accepts `T` and returns `int`.
3. **Both primitive input and output**: `IntUnaryOperator` accepts and returns `int`; `IntToLongFunction` accepts `int` and returns `long`.

The same applies to `long` and `double`, for the combinations defined by the standard library.

## 11. Primitive `Predicate` group

| Interface | SAM | Purpose |
|---|---|---|
| `IntPredicate` | `boolean test(int value)` | Condition on `int` |
| `LongPredicate` | `boolean test(long value)` | Condition on `long` |
| `DoublePredicate` | `boolean test(double value)` | Condition on `double` |

```java
import java.util.function.*;

IntPredicate positive = n -> n > 0;
LongPredicate large = n -> n > 1_000_000L;
DoublePredicate finite = Double::isFinite;

System.out.println(positive.test(5));         // true
System.out.println(large.test(2_000_000L));  // true
System.out.println(finite.test(Double.NaN)); // false
```

All three primitive predicates provide corresponding `and`, `or`, and `negate` methods, keeping primitive values throughout the call.

```java
IntPredicate positiveEven =
        ((IntPredicate) (n -> n > 0))
                .and(n -> n % 2 == 0);

System.out.println(positiveEven.test(12)); // true
```

To avoid casting lambdas in real code, it is usually more readable to name the separate predicates and then compose them:

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;
IntPredicate positiveEven = positive.and(even);
```

## 12. `Function` variants specialized by input or output type

The following interfaces are **not interchangeable** even though they all contain "Int":

| Interface | Method | Meaning |
|---|---|---|
| `IntFunction<R>` | `R apply(int value)` | `int -> R` |
| `LongFunction<R>` | `R apply(long value)` | `long -> R` |
| `DoubleFunction<R>` | `R apply(double value)` | `double -> R` |
| `ToIntFunction<T>` | `int applyAsInt(T value)` | `T -> int` |
| `ToLongFunction<T>` | `long applyAsLong(T value)` | `T -> long` |
| `ToDoubleFunction<T>` | `double applyAsDouble(T value)` | `T -> double` |

Example:

```java
import java.util.function.*;

IntFunction<String> numberLabel = n -> "Code #" + n;
ToIntFunction<String> textLength = String::length;

System.out.println(numberLabel.apply(7));       // Code #7
System.out.println(textLength.applyAsInt("Java")); // 4
```

Pay attention to method names:

- `IntFunction<R>` uses `apply(int)` because the return type is the reference type `R`.
- `ToIntFunction<T>` uses `applyAsInt(T)` because the return type is `int`.
- `ToLongFunction` and `ToDoubleFunction` use `applyAsLong` and `applyAsDouble`.

### 12.1. Creating arrays with `IntFunction<R[]>`

One place the standard API uses a primitive input is `Stream.toArray(IntFunction<A[]>)`:

```java
import java.util.stream.Stream;

String[] words = Stream.of("Java", "Lambda")
        .toArray(String[]::new);

System.out.println(words.length); // 2
```

`String[]::new` adapts to `IntFunction<String[]>`: the function takes an **`int` length** to allocate a new array.

This differs from `Supplier<String[]>`, which has no size parameter.

### 12.2. Switching to a primitive stream with `mapToInt`

```java
import java.util.List;

List<String> words = List.of("Java", "API", "Lambda");

int totalCharacters = words.stream()
        .mapToInt(String::length)
        .sum();

System.out.println(totalCharacters); // 13
```

`mapToInt` accepts a type compatible with `ToIntFunction<String>` and returns an `IntStream`. Subsequent operations such as `sum` work directly on `int`.

## 13. Primitive `UnaryOperator` and `BinaryOperator` groups

When **both input and output** are primitives of the same type, the operator interfaces are usually the most concise:

| Interface | SAM | Meaning |
|---|---|---|
| `IntUnaryOperator` | `int applyAsInt(int x)` | `int -> int` |
| `LongUnaryOperator` | `long applyAsLong(long x)` | `long -> long` |
| `DoubleUnaryOperator` | `double applyAsDouble(double x)` | `double -> double` |
| `IntBinaryOperator` | `int applyAsInt(int a, int b)` | `(int, int) -> int` |
| `LongBinaryOperator` | `long applyAsLong(long a, long b)` | `(long, long) -> long` |
| `DoubleBinaryOperator` | `double applyAsDouble(double a, double b)` | `(double, double) -> double` |

```java
import java.util.function.*;

IntUnaryOperator twice = n -> n * 2;
IntBinaryOperator sum = Integer::sum;

System.out.println(twice.applyAsInt(21)); // 42
System.out.println(sum.applyAsInt(20, 22)); // 42
```

Primitive unary operators provide `compose`, `andThen`, and `identity`:

```java
IntUnaryOperator plusOne = n -> n + 1;
IntUnaryOperator doubleIt = n -> n * 2;

IntUnaryOperator firstPlusThenDouble = plusOne.andThen(doubleIt);
IntUnaryOperator firstDoubleThenPlus = plusOne.compose(doubleIt);

System.out.println(firstPlusThenDouble.applyAsInt(3)); // 8
System.out.println(firstDoubleThenPlus.applyAsInt(3)); // 7
```

Breakdown:

- `plusOne.andThen(doubleIt)`: `(3 + 1) * 2 = 8`.
- `plusOne.compose(doubleIt)`: `3 * 2 + 1 = 7`.

**Integer overflow:** an `IntUnaryOperator` does not automatically check for overflow. If business logic requires failure on overflow, use `Math.addExact` or `Math.multiplyExact` as appropriate.

### 13.1. Conversions between primitive types

Interfaces converting from one primitive type to another:

| Interface | SAM |
|---|---|
| `IntToLongFunction` | `long applyAsLong(int value)` |
| `IntToDoubleFunction` | `double applyAsDouble(int value)` |
| `LongToIntFunction` | `int applyAsInt(long value)` |
| `LongToDoubleFunction` | `double applyAsDouble(long value)` |
| `DoubleToIntFunction` | `int applyAsInt(double value)` |
| `DoubleToLongFunction` | `long applyAsLong(double value)` |

Example:

```java
IntToLongFunction toMilliseconds = seconds -> seconds * 1_000L;
DoubleToIntFunction toInt = value -> (int) value;

System.out.println(toMilliseconds.applyAsLong(10)); // 10000
System.out.println(toInt.applyAsInt(3.9));            // 3
```

Converting `double` to `int` in the example is a **narrowing (lossy) cast** and has specific handling rules for NaN, infinity, and out-of-range values for `int`. When an application needs explicit rounding or invalid-value detection, define it explicitly instead of relying carelessly on default casting.

## 14. Primitive `Consumer` group

| Interface | SAM | Scenario |
|---|---|---|
| `IntConsumer` | `void accept(int)` | Processing `int` |
| `LongConsumer` | `void accept(long)` | Processing `long` |
| `DoubleConsumer` | `void accept(double)` | Processing `double` |
| `ObjIntConsumer<T>` | `void accept(T, int)` | Object and `int` |
| `ObjLongConsumer<T>` | `void accept(T, long)` | Object and `long` |
| `ObjDoubleConsumer<T>` | `void accept(T, double)` | Object and `double` |

```java
import java.util.function.*;

IntConsumer printInt = System.out::println;
ObjLongConsumer<String> printAmount =
        (label, amount) -> System.out.println(label + ": " + amount);

printInt.accept(42);                      // 42
printAmount.accept("Total VND", 150_000L); // Total VND: 150000
```

`IntConsumer`, `LongConsumer`, and `DoubleConsumer` provide `andThen` for consumers of the same primitive type. The `ObjIntConsumer`, `ObjLongConsumer`, and `ObjDoubleConsumer` variants primarily supply their SAM; **do not assume they have the same full set of default methods as `BiConsumer`**.

### 14.1. Primitive streams and `forEach`

```java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 3)
        .forEach(System.out::println);
```

`IntStream.forEach` takes `IntConsumer`, not `Consumer<Integer>`. Thus the pipeline can pass `int` values without wrapping each element in the processing signature.

## 15. Primitive `Supplier` group

| Interface | SAM | Return value |
|---|---|---|
| `IntSupplier` | `int getAsInt()` | `int` |
| `LongSupplier` | `long getAsLong()` | `long` |
| `DoubleSupplier` | `double getAsDouble()` | `double` |
| `BooleanSupplier` | `boolean getAsBoolean()` | `boolean` |

```java
import java.util.function.*;

IntSupplier answer = () -> 42;
LongSupplier epochMillis = System::currentTimeMillis;
DoubleSupplier pi = () -> Math.PI;
BooleanSupplier enabled = () -> true;

System.out.println(answer.getAsInt());       // 42
System.out.println(pi.getAsDouble());         // 3.141592653589793
System.out.println(enabled.getAsBoolean());   // true
```

`BooleanSupplier` is an important variant for `boolean`. There is no full standard `BooleanPredicate`, `BooleanFunction`, or `BooleanConsumer` family matching the `Int...` family.

Note: `BooleanSupplier` **is not a subtype of** `Supplier<Boolean>`. If an API requires `Supplier<Boolean>`, you can pass a lambda or method reference compatible with that target type, with the corresponding type conversion when retrieving the value.

## 16. Variants accepting two inputs and returning a primitive

Some APIs take two objects and return a primitive number. For those cases:

| Interface | SAM |
|---|---|
| `ToIntBiFunction<T, U>` | `int applyAsInt(T left, U right)` |
| `ToLongBiFunction<T, U>` | `long applyAsLong(T left, U right)` |
| `ToDoubleBiFunction<T, U>` | `double applyAsDouble(T left, U right)` |

Example:

```java
import java.util.function.ToLongBiFunction;

ToLongBiFunction<Long, Integer> total =
        (unitPrice, quantity) -> Math.multiplyExact(unitPrice, quantity);

System.out.println(total.applyAsLong(5_000L, 3)); // 15000
```

The signature still receives two wrapper/reference types (`Long`, `Integer`), but returns primitive `long`. Therefore, do not read the name `ToLongBiFunction` as "all arguments are `long`".

If **both arguments** are `long` and the result is `long`, choose `LongBinaryOperator` to avoid boxing on input.

## 17. Primitive variants in `Stream`

One of the most practical benefits appears in specialized streams:

- `IntStream` uses `IntPredicate` for `filter`, `IntUnaryOperator` for `map`, and `IntConsumer` for `forEach`.
- `LongStream` uses `LongPredicate`, `LongUnaryOperator`, and `LongConsumer`.
- `DoubleStream` uses `DoublePredicate`, `DoubleUnaryOperator`, and `DoubleConsumer`.
- `Stream<T>.mapToInt`, `mapToLong`, and `mapToDouble` use `ToIntFunction<T>`, `ToLongFunction<T>`, and `ToDoubleFunction<T>` respectively.

Complete example:

```java
import java.util.stream.IntStream;

int result = IntStream.rangeClosed(1, 6)
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .sum();

System.out.println(result); // 56 = 2² + 4² + 6²
```

Regarding target types, the lambda in `filter` is an `IntPredicate`, and the lambda in `map` is an `IntUnaryOperator`.

### 17.1. `boxed()` when objects are needed

If a downstream API needs a `Stream<Integer>`, convert via `boxed()`:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = IntStream.range(1, 4)
        .boxed()
        .toList();

System.out.println(values); // [1, 2, 3]
```

Use `boxed()` only when working with wrapper/reference types is required. Primitive specialization helps avoid unnecessary boxing, though it **does not guarantee a pipeline is always faster**: performance must be evaluated on real data and JVM conditions.

### 17.2. Aggregating data with a primitive pipeline

```java
record Line(String item, long unitPrice, int quantity) {}

List<Line> lines = List.of(
        new Line("Pen", 5_000L, 3),
        new Line("Notebook", 12_000L, 2)
);

long total = lines.stream()
        .mapToLong(line ->
                Math.multiplyExact(line.unitPrice(), line.quantity()))
        .sum();

System.out.println(total); // 39000
```

`mapToLong` uses a contract matching `ToLongFunction<Line>`. Here `Math.multiplyExact` detects overflow when multiplying each line, but `LongStream.sum()` **does not check for overflow the way `Math.addExact` does**. If monetary totals could exceed `long` limits, choose an appropriate representation and overflow-checked addition.

## 18. Runnable example: combining all four roles and primitive specializations

The following program is self-contained in `FunctionalInterfacesDemo.java`. It applies:

1. `Predicate<Item>` to select items.
2. `Function<Item, String>` to build display labels.
3. `Consumer<String>` to print results.
4. `Supplier<String>` as a fallback value.
5. `ToLongFunction<Item>` to compute line totals from an item.
6. `IntPredicate` and `IntUnaryOperator` via `IntStream`.
7. `ObjLongConsumer<String>` to print a metric label along with its `long` value.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.*;
import java.util.stream.IntStream;

record Item(String name, int quantity, long unitPriceVnd) {
    Item {
        Objects.requireNonNull(name, "name");

        if (name.isBlank()) {
            throw new IllegalArgumentException("Blank item name");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}

public class FunctionalInterfacesDemo {

    public static void main(String[] args) {
        List<Item> items = List.of(
                new Item("Pen", 3, 5_000L),
                new Item("Notebook", 1, 12_000L),
                new Item("Backpack", 2, 30_000L),
                new Item("Eraser", 2, 0L)
        );

        Predicate<Item> bulk = item -> item.quantity() >= 2;
        Predicate<Item> priced = item -> item.unitPriceVnd() > 0;
        Predicate<Item> selected = bulk.and(priced);

        Function<Item, String> toLabel =
                item -> item.name() + " x" + item.quantity();

        Consumer<String> output = System.out::println;
        Supplier<String> fallback =
                () -> "No matching items yet";

        ToLongFunction<Item> lineTotal = item ->
                Math.multiplyExact(
                        item.unitPriceVnd(),
                        item.quantity()
                );

        List<String> labels = items.stream()
                .filter(selected)
                .map(toLabel)
                .toList();

        output.accept("Selected: " + labels);

        long total = items.stream()
                .filter(selected)
                .mapToLong(lineTotal)
                .reduce(0L, Math::addExact);

        ObjLongConsumer<String> printAmount =
                (label, value) ->
                        System.out.println(label + ": " + value);

        printAmount.accept("Total amount (VND)", total);

        String firstOrFallback =
                labels.stream().findFirst().orElseGet(fallback);

        output.accept("First: " + firstOrFallback);

        IntPredicate even = n -> n % 2 == 0;
        IntUnaryOperator square = n -> n * n;

        int score = IntStream.rangeClosed(1, 6)
                .filter(even)
                .map(square)
                .sum();

        System.out.println("Score: " + score);
    }
}
```

Compile and run:

```bash
javac FunctionalInterfacesDemo.java
java FunctionalInterfacesDemo
```

Expected output:

```text
Selected: [Pen x3, Backpack x2]
Total amount (VND): 75000
First: Pen x3
Score: 56
```

### 18.1. Design analysis

`Predicate<Item>` concerns only item-selection conditions. `Function<Item, String>` handles label formatting. `ToLongFunction<Item>` produces amounts as `long` so no `Long` wrapper is returned. `Consumer<String>` handles output actions, and `Supplier<String>` is invoked only if finding the first element produces no match.

Filtering and transformation are described using functional interfaces without needing dedicated classes for each behavior. Additionally, monetary summation uses `Math.addExact` inside `reduce` to detect overflow.

### 18.2. Why not turn every behavior into a lambda?

Writing a lambda does not automatically make a design better. If business rules grow complex, require several dependencies, multiple validation branches, or detailed error messages, put them into a named method or class with an explicit contract and pass them via a method reference when needed.

For instance, an `isEligible(Item item)` method in a suitable service can be passed as `service::isEligible` without stuffing complex logic into a long lambda expression.

## 19. Method references and signature compatibility

A lambda can be replaced by a method reference when the expression binds directly to a method or constructor matching the target type.

| Lambda | Corresponding method reference | Example target type |
|---|---|---|
| `s -> s.length()` | `String::length` | `ToIntFunction<String>` |
| `s -> Integer.parseInt(s)` | `Integer::parseInt` | `ToIntFunction<String>` |
| `s -> System.out.println(s)` | `System.out::println` | `Consumer<String>` |
| `() -> new ArrayList<String>()` | `ArrayList<String>::new` | `Supplier<List<String>>` |
| `(a, b) -> Integer.sum(a, b)` | `Integer::sum` | `IntBinaryOperator` |
| `size -> new String[size]` | `String[]::new` | `IntFunction<String[]>` |

Example:

```java
ToIntFunction<String> length = String::length;
Supplier<List<String>> listFactory = ArrayList::new;
IntBinaryOperator add = Integer::sum;
```

With an unbound instance method reference such as `String::length`, the functional interface's first parameter acts as the **receiver**.

Not every method reference makes sense in every context: the compiler must match argument count, parameter types, return type, accessibility, and exception rules of the target SAM.

### 19.1. Overloads and target types

A lambda can match multiple overloads, making a call ambiguous.

```java
// Illustrating an overloaded API:
// static void choose(Predicate<String> p) { ... }
// static void choose(Function<String, Boolean> f) { ... }
//
// choose(s -> !s.isBlank()); // Can be ambiguous between the two target types.
```

The solution is to use a variable with an explicit type or an intentional cast at the call site:

```java
Predicate<String> rule = s -> !s.isBlank();
// choose(rule);
```

Do not fix it with raw casts or unchecked casts. State the intended target type explicitly.

## 20. Checked exceptions and functional interfaces

The standard SAMs in `java.util.function` generally **do not declare checked exceptions** such as `IOException`. Therefore, you cannot freely pass a method throwing a checked exception to `Function<T, R>` without handling the exception.

The following example is invalid:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Does not compile: Files.readString may throw IOException.
// Function<Path, String> reader = Files::readString;
```

One approach is to place the logic at an appropriate boundary and translate the exception under a clearly designed contract:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

static Function<Path, String> uncheckedReader() {
    return path -> {
        try {
            return Files.readString(path);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }
    };
}
```

This example **translates a checked exception into an unchecked exception**; it does not make I/O errors disappear. Callers still need to decide how to handle `UncheckedIOException`.

If checked exceptions are an essential part of the API, a custom functional interface declaring `throws` may be more accurate than forcing every failure into an unchecked exception. The choice should reflect the actual contract.

## 21. Captured variables and effective finality

A lambda can read local variables from the enclosing scope when those variables are `final` or **effectively final** (never reassigned).

```java
int minimum = 10;

Predicate<Integer> valid = n -> n >= minimum;

System.out.println(valid.test(12)); // true
```

Invalid:

```java
// int minimum = 10;
// Predicate<Integer> valid = n -> n >= minimum;
// minimum = 20; // Does not compile: minimum is not effectively final.
```

This rule applies to the **local reference variable**, not automatically making the state of the referenced object immutable. A lambda can invoke mutating methods on a captured mutable object, but thread safety and side effects must be considered.

### 21.1. Stateful lambdas in parallel streams

Example to avoid:

```java
// Avoid using with parallel streams:
// List<Integer> result = new ArrayList<>();
// IntStream.range(0, 1_000).parallel()
//         .forEach(result::add); // ArrayList is not thread-safe.
```

Instead of mutating a shared collection, prefer an appropriate collector or express the result via a pure pipeline:

```java
List<Integer> result = IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .toList();
```

This delegates result assembly to the pipeline rather than mutating a shared `ArrayList` from multiple threads. When ordering matters, verify the encounter-order contract of the source and terminal operation used.

## 22. Generics, wildcards, and variance in API signatures

Even though a lambda can operate on subtypes, `Predicate<Number>` is not a direct subtype of `Predicate<Integer>`: Java generics are **invariant** in their type arguments. Standard APIs use wildcards to express input/output flexibility.

Common signature examples:

- `Stream<T>.filter(Predicate<? super T>)`: accepts a predicate capable of testing objects of type `T`.
- `Stream<T>.map(Function<? super T, ? extends R>)`: accepts inputs of a compatible type and returns a subtype of `R`.
- `Stream<T>.forEach(Consumer<? super T>)`: accepts a consumer capable of processing `T`.
- `Optional<T>.orElseGet(Supplier<? extends T>)`: supplier can return a subtype of `T`.

Example:

```java
import java.util.List;
import java.util.function.Predicate;

Predicate<Number> nonNegative = n -> n.doubleValue() >= 0;

List<Integer> values = List.of(-2, 0, 3);

List<Integer> kept = values.stream()
        .filter(nonNegative)
        .toList();

System.out.println(kept); // [0, 3]
```

`Predicate<Number>` can handle `Integer` because `Integer extends Number`. This works because `filter` accepts `Predicate<? super Integer>`; no manual cast is needed.

The **PECS mnemonic** is also helpful: parameters acting as data producers typically use `? extends T`, while parameters accepting and consuming data typically use `? super T`. Inspect the exact signature rather than assuming all `java.util.function` methods follow the same pattern.

## 23. Boxing costs and limits of optimization

Compare two pipelines:

```java
// Uses Integer wrappers in Stream<Integer>.
long sum1 = java.util.stream.IntStream.range(0, 1000)
        .boxed()
        .filter(n -> n % 2 == 0)
        .mapToLong(Integer::longValue)
        .sum();

// At the signature level, keeps data as int longer.
long sum2 = java.util.stream.IntStream.range(0, 1000)
        .filter(n -> n % 2 == 0)
        .asLongStream()
        .sum();
```

Both compute the sum of even numbers from 0 to 999. The second pipeline avoids converting to `Stream<Integer>` at the API level.

However, **do not claim that every boxed value necessarily allocates a new object**, or that every primitive stream is dramatically faster. The JVM performs caching, escape analysis, and other optimizations; performance depends on workload, JDK, JIT, and runtime environment.

When performance matters, measure with a proper benchmarking tool (such as JMH) instead of relying on assumptions from interface names. First and foremost, choose the API with the clearest semantics.

## 24. Common mistakes

| Mistake | Why it is wrong or risky | How to avoid it |
|---|---|---|
| Confusing `Predicate` with `Function<T, Boolean>` | `Predicate`'s SAM returns primitive `boolean`; `Function` returns `Boolean` | Choose by semantics and watch boxing |
| Using `Consumer` when a return value is needed | `accept` returns `void` | Use `Function` or an operator |
| Assuming `Supplier` memoizes automatically | `get` has no caching contract | Build a cache or lazy holder explicitly when needed |
| Thinking `Supplier` runs asynchronously by default | The interface dictates neither timing nor thread | Check the API calling the supplier, e.g., `CompletableFuture` |
| Swapping `compose` and `andThen` order | The two operations have opposite evaluation orders | Remember `f.andThen(g) = g(f(x))` |
| Placing a null-unsafe predicate first in `and` | Short-circuiting protects only the right-hand side | Put the null check first |
| Using `forEach` to mutate shared data in a parallel stream | Race conditions and unguaranteed order | Use an appropriate collector or terminal operation |
| Assuming `Consumer.andThen` runs the second action after the first fails | If the first throws an exception, the second does not run | Handle errors per contract |
| Using `Function<String, Integer>` in heavy numeric pipelines when `int` suffices | Potential boxing/unboxing | Consider `ToIntFunction` and `IntStream` |
| Confusing `IntFunction<R>` with `ToIntFunction<T>` | One takes a primitive; the other returns a primitive | Read the `apply` / `applyAsInt` signatures |
| Calling `get()` on `IntSupplier` | The actual SAM is `getAsInt()` | Use the specialized method name |
| Thinking `BooleanSupplier` is a `Supplier<Boolean>` | They are two unrelated interfaces | Adapt via a lambda or method reference if needed |
| Using a lambda with unhandled checked exceptions | The SAM does not declare the checked exception | Handle the error or define a `throws`-capable interface |
| Capturing a local variable and reassigning it | The variable is no longer effectively final | Use an unchanged variable or design state explicitly |
| Expecting method references to always be inferred | May lack a target type or have ambiguous overloads | Declare types explicitly |
| Assuming lambdas are thread-safe due to short syntax | Mutable captured state can still race | Design immutability or proper synchronization |
| Forgetting the `Map.computeIfAbsent` contract | Mapping function may not run or may return null | Write safe functions and understand the Map implementation |

## 25. Practice exercises

### Exercise 1: `Predicate` and short-circuiting

Create a `Predicate<String>` that checks a string is non-null, non-blank, and at most 50 characters long. Use `and` to compose them, ensuring `null` input does not throw `NullPointerException`. Test with `null`, `""`, `"Java"`, and a 51-character string.

### Exercise 2: `Function` `compose` and `andThen`

Write a `Function<String, Integer>` that parses a number and a `Function<Integer, Integer>` that doubles it. Create one function with `andThen` and one with `compose`, and test both with `"21"`. Try `"abc"`, and explain at which step the exception occurs.

### Exercise 3: Composing `Consumer`

Create two `Consumer<String>` instances: one printing `"START"` and the string, the other printing `"END"` and the string's length. Chain them with `andThen`. Then make the first consumer throw an exception to observe whether the second consumer runs.

### Exercise 4: `Supplier` and `Optional`

Write an observable fallback method (for example, logging `"Generating default"`). Compare `Optional.of("value").orElse(...)` with `orElseGet(...)`; describe how many times the fallback is called when the `Optional` has a value and when it is empty.

### Exercise 5: Primitive `Predicate` and `Operator`

Using `IntStream.rangeClosed(1, 100)`, an `IntPredicate` selecting numbers divisible by 3, and an `IntUnaryOperator` squaring values, compute the sum using `sum()`. Explain why the transformation does not need `Integer` according to these interfaces' signatures.

### Exercise 6: `IntFunction` and `ToIntFunction`

Create an `IntFunction<String[]>` taking a length and allocating a `String[]` array. Create a `ToIntFunction<String>` returning string length. Explain which side is the primitive input and which is the primitive output in each case.

### Exercise 7: `BiFunction` and `ObjLongConsumer`

Use `ToLongBiFunction<Long, Integer>` to compute a line-item total with `Math.multiplyExact`. Use `ObjLongConsumer<String>` to print the item name and total as a `long`. Try large values to observe overflow detection.

### Exercise 8: Refactoring a pipeline

Given a list of `Student(String name, int score)` records, use `Predicate<Student>` to filter scores of 60 or higher, `Function<Student, String>` to extract names, and `Consumer<String>` to print the results. Then compute the total score with `mapToInt(Student::score).sum()` and explain why `mapToInt` uses `ToIntFunction`.

### Exercise 9: Custom interface for checked exceptions

Suppose you need to read a file and preserve `IOException` in the contract. Design a functional interface with a single abstract method `read(Path) throws IOException`. Write an implementing lambda and compare it with forcing `Function<Path, String>`.

### Exercise 10: Choosing the right interface

For each behavior below, select the exact interface and SAM name: checking whether a `double` is finite, converting `long` to `double`, producing a `long` timestamp, logging an `int`, computing the maximum of two `int` values, and converting a `String` to `int`. Explain when wrapper types are necessary.

## 26. Summary

The four core functional interfaces can be remembered as follows:

- **`Predicate<T>` — `test(T)`**: returns `boolean` to describe a condition; supports `and`, `or`, and `negate`.
- **`Function<T, R>` — `apply(T)`**: transforms data; supports `compose`, `andThen`, and `identity`.
- **`Consumer<T>` — `accept(T)`**: performs an action returning no result; provides `andThen`.
- **`Supplier<T>` — `get()`**: supplies a value taking no arguments, suitable for fallbacks or on-demand factories.

Variants such as `BiPredicate`, `BiFunction`, `BiConsumer`, `UnaryOperator`, and `BinaryOperator` express parameter counts and type relationships more precisely. Primitive interfaces (`IntPredicate`, `ToLongFunction`, `IntUnaryOperator`, `IntConsumer`, `IntSupplier`, `ObjLongConsumer`, etc.) preserve `int`, `long`, and `double` in signatures when needed while improving clarity in numeric pipelines.

Choose an interface based on the **behavioral contract**, not out of habit when writing lambdas. Pay attention to nulls, short-circuiting, composition order, checked exceptions, captured variables, side effects, and potential parallel execution. When performance optimization matters, primitive specialization is a useful tool, though it never replaces actual measurement.

## References

- [Java SE 27 API — java.util.function (package summary)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 27 API — Predicate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Predicate.html)
- [Java SE 27 API — Function](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Function.html)
- [Java SE 27 API — Consumer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Consumer.html)
- [Java SE 27 API — Supplier](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Supplier.html)
- [Java SE 27 API — IntStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html)
- [Java Language Specification — Section 15.27: Lambda Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27)
- [Java Language Specification — Section 9.8: Functional Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.8)
