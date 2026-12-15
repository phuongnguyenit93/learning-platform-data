# Function<T, R> and Value Transformation in Modern Java

`Function<T, R>` is a functional interface in `java.util.function`, introduced in Java 8 and still a foundational part of modern Java. It represents a rule that **accepts a value of type `T` and produces a value of type `R`**. When reading code, a `Function` should answer the question: "How is the input data transformed into the output?"

For example: getting the length from an input string; creating an `OrderView` from an `Order`; creating a display name from raw data; creating a lookup key from a product code. `Function` makes it possible to pass a transformation as a parameter, compose multiple transformations, and use them uniformly in `Stream.map`, `Optional.map`, or APIs that accept callbacks.

This lesson explains the nature, signature, usage of `apply`, `compose`, `andThen`, `identity`, error handling and side effects, along with examples runnable on JDK 17 or later. The Java APIs used here remain applicable in newer JDKs.

## 1. Contract: T goes in, R comes out

The core definition of `Function<T, R>` can be pictured as follows:

```java
@FunctionalInterface
public interface Function<T, R> {
    R apply(T value);
    // Also has default and static methods for composing behavior.
}
```

This is a **simplified model for explanation**, not a copy of the entire JDK source code. The single abstract method is `R apply(T value)`. Therefore, you can create a `Function` using a lambda or a method reference:

```java
Function<String, Integer> length = text -> text.length();
Function<Integer, String> label = number -> "Number " + number;
Function<String, String> trim = String::trim;
```

These are **illustrative snippets** requiring `import java.util.function.Function;` and placement inside a suitable method or class.

- `Function<String, Integer>` takes a `String` and returns an `Integer`. Calling `length.apply("Java")` gives `4`.
- `Function<Integer, String>` takes an `Integer` and returns a `String`. `label.apply(8)` returns `"Number 8"`.
- `Function<String, String>` keeps the same data type while changing the value. `trim.apply("  Hi  ")` returns `"Hi"`.

`T` and `R` are **type parameters**; they can be the same or different. `Function` does not restrict you to `String`/`Integer`: it also accepts domain objects, records, DTOs, collections, or custom domain types. Generic types allow the compiler to catch many type-mismatch errors at compile time.

Whether the body is a lambda or a method reference, the actual return type must be compatible with `R`. Java can infer the lambda parameter's type from the *target type*: write `text -> text.length()` instead of always writing `(String text) -> text.length()`.

## 2. apply(): executing the transformation

`apply` is the primary invocation point. Assigning a lambda to a variable does not execute its body; the code runs when `apply` is called or when an API like `Stream.map` applies it.

```java
Function<String, Integer> parse = Integer::parseInt;
int value = parse.apply("42");  // 42 via automatic unboxing from Integer to int
```

This example is purely illustrative. `Integer.parseInt` returns `int`, and Java performs boxing to `Integer` when needed to match type `R`. Some scenarios with large amounts of numeric data may benefit from primitive-specialized functional interfaces, covered later.

If a lambda returns a result using an **expression body**, the expression's value is returned implicitly:

```java
Function<Integer, Integer> doubleValue = number -> number * 2;
```

If there are multiple statements, use a **block body** and an explicit `return`:

```java
Function<String, String> display = raw -> {
    String normalized = raw == null ? "" : raw.trim();
    if (normalized.isEmpty()) {
        return "(no name)";
    }
    return normalized;
};
```

These are illustrative snippets requiring `Function` to be imported. Both forms fulfill the same `T -> R` contract. Do not force a complex transformation into a one-line lambda; naming a method like `normalizeDisplayName` and passing `MyFormatter::normalizeDisplayName` is clearer when logic has multiple rules.

## 3. compose() and andThen(): chaining transformations in the right order

A major benefit of `Function` is combining small functions into a pipeline. **Order matters greatly**.

Suppose we have:
- `trim`: `String -> String`, strips leading and trailing whitespace.
- `length`: `String -> Integer`, gets string length.

They can be combined:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> withAndThen = trim.andThen(length);
Function<String, Integer> withCompose = length.compose(trim);
```

Both mean **trim first, get length afterward**.

### andThen(): run the current function first, the next one after

`f.andThen(g)` is equivalent to the function `x -> g.apply(f.apply(x))`.

```java
Function<Integer, Integer> doubleIt = n -> n * 2;
Function<Integer, Integer> plusThree = n -> n + 3;

int result = doubleIt.andThen(plusThree).apply(4);
// (4 * 2) + 3 = 11
```

Illustrative snippet requiring `Function` imported. Read left to right: "double, then add three". That is why `andThen` is often suitable when writing a sequence of data processing steps.

### compose(): run the passed function first, the current one after

`f.compose(g)` is equivalent to `x -> f.apply(g.apply(x))`.

```java
Function<Integer, Integer> doubleIt = n -> n * 2;
Function<Integer, Integer> plusThree = n -> n + 3;

int result = doubleIt.compose(plusThree).apply(4);
// (4 + 3) * 2 = 14
```

`compose` reads as "apply `plusThree` first, then `doubleIt`". Both APIs return **a new Function**; the original `Function` instances remain usable. When writing code where order is easy to confuse, name each transformation clearly and write tests with data where the two orders yield different results.

### Type compatibility requirement for composition

The later function must accept a type compatible with the output of the earlier function:

| First step | Second step | Can use `andThen`? |
| --- | --- | --- |
| `Function<String, Integer>` | `Function<Integer, String>` | Yes: `String -> Integer -> String` |
| `Function<String, String>` | `Function<CharSequence, Integer>` | Yes: `String` is a `CharSequence` |
| `Function<Integer, String>` | `Function<Double, String>` | Not directly: `String` output is not a `Double` |

This is a conceptual table; the general signature of `andThen` is `<V> Function<T, V> andThen(Function<? super R, ? extends V> after)`. Wildcards allow more general composition when the output is a subtype and the next function accepts a supertype. `compose` has a similar signature in the reverse direction.

## 4. identity(): keeping the value unchanged

`Function.identity()` is a static factory returning an **identity** transformation: whatever value goes in is returned as-is.

```java
Function<String, String> same = Function.identity();
String value = same.apply("Java"); // "Java"
```

A practical example is where an API requires a `Function` but you want to keep the element unchanged, or use the element itself as a key when collecting data:

```java
Map<String, String> byName = names.stream()
        .collect(Collectors.toMap(
                Function.identity(),
                String::toUpperCase
        ));
```

This is an **illustrative snippet**, requiring `names` to be defined and importing `java.util.Map`, `java.util.function.Function`, `java.util.stream.Collectors`. `Function.identity()` takes the string itself as the key; `String::toUpperCase` produces the value. If the input has duplicate keys, the two-argument `Collectors.toMap` overload will throw `IllegalStateException`; when duplicates are possible, provide an appropriate merge function. For operations that do not need a map, do not use `identity()` just to make syntax longer.

`identity()` **does not mean creating a copy**. If `T` is an object, it returns the exact same object reference. Do not treat it as a copying or immutability mechanism.

## 5. Function in Stream.map(): converting each element

`Stream.map` accepts a `Function<? super T, ? extends R>`, applies the transformation to each element processed by the Stream, and produces a resulting Stream of type `R`. This is a common application of `Function`:

```java
List<String> rawNames = Arrays.asList("  An  ", " Binh ", "Chi");
Function<String, String> trim = String::trim;

List<Integer> lengths = rawNames.stream()
        .map(trim)
        .map(String::length)
        .collect(Collectors.toList());
// lengths contains [2, 4, 3]
```

Illustrative snippet requiring imports `java.util.*`, `java.util.function.Function`, and `java.util.stream.Collectors`. The pipeline above is **Stream<String> -> Stream<String> -> Stream<Integer> -> List<Integer>**. `map` does not mutate the source elements just because it is called "map"; it takes the values returned by the Function. However, if the lambda calls a setter on an object, you yourself are causing a side effect, so design carefully.

**Distinguishing `map` and `flatMap`:** `map` transforms one element into **one corresponding result** (the result can be an object or a collection). `flatMap` is used when you want to transform each element into a sub-Stream and then *flatten* them into a single Stream. For instance, calling `map(List::stream)` on a `List<List<String>>` produces a Stream of Streams, whereas `flatMap(List::stream)` produces a Stream of Strings. Both still receive behavior as a function, but `flatMap` expects the function to return a corresponding Stream.

### Combine filter first or map first?

`filter` accepts `Predicate<T>`, a check returning `boolean`; `map` accepts `Function<T,R>`, a transformation returning `R`.

```java
List<Integer> lengths = rawNames.stream()
        .map(String::trim)
        .filter(name -> !name.isEmpty())
        .map(String::length)
        .collect(Collectors.toList());
```

This is illustrative. If the filter depends on the **normalized value**, you must call `map(String::trim)` first. If the filter can safely apply to raw data and eliminates many elements, placing filter earlier can reduce work, but you must ensure semantics do not change. Do not swap order solely for optimization when the two orders produce different results.

A Stream is a *lazy* pipeline: intermediate steps usually execute only when there is a terminal operation. Therefore, do not use `map` as a mandatory place for logging or auditing, because you cannot rely on how many times the Function is called when short-circuiting or optimizations occur.

## 6. Function in Optional.map() and other APIs

`Optional.map` also takes a `Function`, but only applies the transformation when the Optional has a value. If the mapper returns `null`, the result is `Optional.empty()`; if the Optional is already empty, the mapper does not run.

```java
Optional<String> maybeName = Optional.of("  An  ");
int length = maybeName
        .map(String::trim)
        .map(String::length)
        .orElse(0);
// length = 2
```

Illustrative snippet requiring `import java.util.Optional;`. You can use `Optional.map` to continue transforming a value safely instead of calling `get()` immediately when data presence is unknown.

**Difference between Optional's `map` and `flatMap`:** if the mapper returns `Optional<R>`, use `flatMap` to avoid `Optional<Optional<R>>`. Only use `map` when the mapper returns a normal value `R` (which may be `null`, in which case the result is empty). The rule "map keeps the wrapper structure, flatMap merges the wrapper structure" is also useful when learning Stream and other functional APIs.

`CompletableFuture.thenApply` takes a `Function` to convert the result to another type; `thenCompose` is used when the transformation itself returns a `CompletionStage`. These APIs still share the same idea: **a transformation function `T -> R` can be passed and composed across different contexts**.

## 7. When to use Function, UnaryOperator, Predicate, Consumer, or BiFunction?

These functional interfaces are easy to confuse because they can all accept lambdas.

| Need | Interface | Functional method |
| --- | --- | --- |
| One input, one output of any type | `Function<T, R>` | `R apply(T)` |
| One input, output of the same type | `UnaryOperator<T>` | `T apply(T)` |
| One input, true/false check | `Predicate<T>` | `boolean test(T)` |
| Receive data and perform an action, no return value | `Consumer<T>` | `void accept(T)` |
| Receive no data, supply a result | `Supplier<T>` | `T get()` |
| Two inputs, one output | `BiFunction<T, U, R>` | `R apply(T, U)` |

`UnaryOperator<T>` is a specialization of `Function<T,T>` so it conveys the exact meaning of "same type"; choose it when an API wants to express this contract clearly. `Predicate<T>` separates **condition checking** from **value transformation**. `Consumer<T>` fits operations with explicit side effects such as sending results to a sink or printing.

```java
Function<String, Integer> parse = Integer::parseInt;
UnaryOperator<String> trim = String::trim;
Predicate<Integer> positive = n -> n > 0;
Consumer<String> print = System.out::println;
BiFunction<Integer, Integer, Integer> add = Integer::sum;
```

This is an illustrative snippet requiring `import java.util.function.*;`. Choose the interface based on API semantics first; do not force every lambda into `Function` just because it is flexible.

## 8. Primitive specializations to reduce boxing

`Function<T, R>` uses **reference types**, so numeric transformations may require boxing/unboxing when working with `int`, `long`, `double`.

Important interfaces that remain widely used:

- `IntFunction<R>`: `R apply(int value)` — `int` input, object output.
- `ToIntFunction<T>`: `int applyAsInt(T value)` — object input, `int` output.
- `IntUnaryOperator`: `int applyAsInt(int operand)` — `int` input and output.
- `IntToLongFunction`, `LongToDoubleFunction`, and similar forms when converting between primitives.

Example computing total string length without creating an intermediate `Stream<Integer>`:

```java
int totalLength = names.stream()
        .mapToInt(String::length)
        .sum();
```

This is an illustrative snippet requiring a `List<String> names`. `mapToInt` accepts `ToIntFunction<? super String>`, returns an `IntStream`, and then uses `sum()`. For small data, clarity comes first; for large computational pipelines, primitive specializations can also reduce intermediate object allocations.

## 9. Null data, exceptions, and transformation contracts

`Function` does not automatically check for `null` or catch errors. Your provided lambda may throw exceptions and may return `null` depending on the contract:

```java
Function<String, Integer> parse = Integer::parseInt;
int number = parse.apply("100"); // valid
// parse.apply("abc"); // NumberFormatException
// parse.apply(null);  // NumberFormatException
```

This is an illustrative snippet; the two commented lines indicate error scenarios and are not executed. For user-provided data, you can design a dedicated parse method to distinguish success/failure instead of unexpectedly throwing errors deep inside a pipeline.

```java
static Optional<Integer> tryParseInt(String input) {
    if (input == null) {
        return Optional.empty();
    }
    try {
        return Optional.of(Integer.parseInt(input.trim()));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

This is an **illustrative method**, requiring `import java.util.Optional;` and placement in a class. This behavior makes sense when "not a valid integer" is treated as missing data. If the application needs to **report the exact cause of an input error**, return a result type containing error details or throw an exception with clear context; never silently turn arbitrary errors into an empty Optional.

For `compose` and `andThen`, if the earlier step throws an exception, the later step does not execute. If the earlier step returns `null` and the later step does not accept `null`, the pipeline may raise a `NullPointerException`; composition methods have **no** automatic `null`-filtering mechanism. When a contract requires non-null values, validate inputs or use `Objects.requireNonNull` at appropriate boundaries.

Standard `java.util.function.Function` does not declare checked exceptions in `apply`. Therefore, a lambda calling an API that throws a checked exception must handle the error or move the logic into an abstraction designed for that kind of error; do not swallow exceptions or wrap them arbitrarily just to fit a one-line lambda.

### Side effects reduce composability

To keep `compose`, `andThen`, and `Stream.map` reliable, prefer transformations that **do not mutate the source and do not depend on external mutable state**:

```java
// GOOD: transforms value without mutating input.
Function<String, String> normalized = String::trim;

// CAUTION: updates external data then returns result.
List<String> audit = new ArrayList<>();
Function<String, String> hiddenWrite = s -> {
    audit.add(s);
    return s.trim();
};
```

This is an illustrative snippet requiring `java.util.List`, `java.util.ArrayList`, and `Function`. `audit` is validly captured by the lambda because the reference variable is effectively final, yet the list remains mutable. If used in a parallel Stream, mutating a shared `ArrayList` is unsafe; additionally, a Stream may short-circuit so **the mapper execution count is not a reliable audit mechanism**.

Separate data transformation from logging, saving to a database, or publishing events. For operations with side effects, use a separate step with clear error, retry, and concurrency contracts.

## 10. Complete example: applying, composing functions, and mapping data

The program below demonstrates `apply`, `compose`, `andThen`, `identity`, and transforming data in Streams and Optional. Inputs are fixed so stdout can be verified.

Save the entire code into **FunctionTransformationDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;

public class FunctionTransformationDemo {

    static final class Order {
        final String customer;
        final int amount;

        Order(String customer, int amount) {
            this.customer = customer;
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimThenLength =
                trim.andThen(length);
        Function<String, Integer> lengthAfterTrim =
                length.compose(trim);

        System.out.println(trimThenLength.apply("  Java  "));
        System.out.println(lengthAfterTrim.apply("  Java  "));

        Function<Integer, Integer> twice = n -> n * 2;
        Function<Integer, Integer> plusThree = n -> n + 3;

        System.out.println(twice.andThen(plusThree).apply(4));
        System.out.println(twice.compose(plusThree).apply(4));

        Function<String, String> unchanged = Function.identity();
        System.out.println(unchanged.apply("same"));

        Function<String, String> uppercase =
                text -> text.toUpperCase(Locale.ROOT);

        List<String> names = Arrays.asList(
                "  An  ", " Binh ", "Chi"
        );

        List<String> normalized = names.stream()
                .map(trim)
                .map(uppercase)
                .collect(Collectors.toList());

        System.out.println(normalized);

        Function<String, Integer> parse = Integer::parseInt;
        System.out.println(trim.andThen(parse).apply(" 42 "));

        List<Order> orders = Arrays.asList(
                new Order("An", 100),
                new Order("Binh", 80)
        );

        Function<Order, String> summary =
                order -> order.customer + ":" + order.amount;

        System.out.println(orders.stream()
                .map(summary)
                .collect(Collectors.joining(", ")));

        int optionalLength = Optional.of("  An  ")
                .map(trim)
                .map(length)
                .orElse(0);

        System.out.println(optionalLength);
    }
}
```

Compile and run with JDK 17+:

```bash
javac FunctionTransformationDemo.java
java FunctionTransformationDemo
```

**Expected output (stdout):**

```text
4
4
11
14
same
[AN, BINH, CHI]
42
An:100, Binh:80
2
```

Step-by-step explanation:

1. `trim.andThen(length)` and `length.compose(trim)` both turn `"  Java  "` into `"Java"` and then compute `4`.
2. `twice.andThen(plusThree)` computes `4 * 2 + 3 = 11`; `twice.compose(plusThree)` computes `(4 + 3) * 2 = 14`.
3. `Function.identity()` returns `"same"`.
4. Two `Stream.map` steps normalize names and convert to uppercase using `Locale.ROOT`. `Collectors.toList()` collects into a list; the order of the source `List` is preserved in this collector's result.
5. `trim.andThen(parse)` turns `" 42 "` into the number `42`.
6. `summary` converts each `Order` into a string of customer and amount; `Collectors.joining(", ")` joins those strings.
7. `Optional.map(trim).map(length)` processes the present value `"  An  "`, yielding `2`; if the Optional were empty, the mappers would not run and `orElse(0)` would return `0`.

All APIs in the example have been available since Java 8 and remain available on modern JDKs. The example intentionally avoids I/O, networking, or out-of-pipeline mutation so the result is easy to verify.

## 11. Common mistakes and fixes

### Confusing compose and andThen order

```java
Function<Integer, Integer> f = n -> n * 2;
Function<Integer, Integer> g = n -> n + 3;

// f.andThen(g): g(f(4)) = 11
// f.compose(g): f(g(4)) = 14
```

This is an illustrative example. Read them as two distinct sentences and verify order with tests whose outputs differ.

### Confusing Function with Consumer

```java
// WRONG: println returns void, but Function requires a result R.
// Function<String, String> invalid = s -> System.out.println(s);

// RIGHT: an action that returns no value.
Consumer<String> print = System.out::println;

// RIGHT: a transformation that returns a value.
Function<String, String> normalized = String::trim;
```

This is illustrative; the valid declarations require `import java.util.function.*;`. When an operation only produces a side effect, choose `Consumer` or a named action method instead of disguising it as a `Function`.

### Making wrong assumptions about null handling

```java
Function<String, Integer> length = String::length;
// length.apply(null) will throw NullPointerException.
```

`Function` is not "null-safe" by default. Define the policy for accepting, rejecting, or converting `null` at the API boundary. For possibly absent data, `Optional.map` can express the appropriate handling.

### Thinking identity is copy or immutable

```java
Function<List<String>, List<String>> sameList = Function.identity();
```

This is illustrative; requires `List` and `Function`. `sameList.apply(list)` returns the exact same `list` reference. If you need a copy, use an explicit copy operation such as `new ArrayList<>(list)`, while understanding that is only a shallow copy.

### Using map for side effects

```java
// AVOID: writing to another list inside map.
List<String> collected = new ArrayList<>();
names.stream()
     .map(name -> {
         collected.add(name); 
         return name.trim();
     })
     .count();
```

This is an anti-pattern example, not a standalone runnable program. Beyond shared-state risks, using `count()` can skip running intermediate operations if the runtime optimizes on a known-size source. There is no guarantee `collected` will hold the expected number of elements. To build a result list, use `map(...).collect(Collectors.toList())`. To audit, create an explicit recording step outside the pipeline.

### Forcing a Function into an overly long lambda

If a lambda validates, queries, transforms, formats, logs, and handles errors in the same body, split it into small methods with specific contracts. Chain with `andThen` only when each step is meaningful and fits the data model; do not turn function chains into hard-to-debug "magic". Clarity matters more than line count.

## 12. Design checklist and practice exercises

Before putting `Function<T,R>` into production code, check:

1. **Types:** Do `T` and `R` represent real input/output types; is the target type suitable?
2. **Intent:** Does the function name, lambda, or method reference clearly state the transformation?
3. **Order:** Are `compose` and `andThen` applied in the intended business order?
4. **Missing data:** Is there a clear policy for `null`, invalid values, and exceptions?
5. **Side effects:** Does the mapper mutate external state, perform I/O, or rely on Stream invocation counts?
6. **Performance:** For large numeric datasets, are `ToIntFunction`, `IntUnaryOperator`, or `mapToInt` better than boxing?
7. **Testing:** Are there tests for normal, empty, and abnormal inputs as well as composition order?

**Exercise 1.** Create `Function<String,String> trim` and `Function<String,Integer> length`. Use `andThen` and `compose` to both compute the length of `"  Lambda  "`. Both are expected to return `6`.

**Exercise 2.** Create `Function<Integer,Integer> square` and `Function<Integer,Integer> minusOne`. Given input `3`, determine the values of `square.andThen(minusOne).apply(3)` and `square.compose(minusOne).apply(3)`. Answers: `8` and `4`.

**Exercise 3.** Given a `List<String>` containing strings with whitespace, use `map(String::trim)` then `map(String::length)` to get a list of lengths. Then use `mapToInt(String::length).sum()` to compute the sum; explain the meaning of `ToIntFunction`.

**Exercise 4.** An API accepts `Function<String,Integer>` to read integers. Propose different ways to handle invalid input for two requirements: (a) "unparseable counts as missing" and (b) "must report detailed error". Explain why you should not catch every `Exception` and return `0`.

**Exercise 5.** Refactor a `stream.map(...)` that both computes labels and writes to an external audit list into two steps: produce the output data with a pure transformation, then record the audit with an operation that has a clear error policy.

### Official references

- [Java SE 25 — Function<T,R>](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html)
- [Java SE 25 — package java.util.function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 25 — Stream.map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#map(java.util.function.Function))
- [Java SE 25 — Optional.map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html#map(java.util.function.Function))
- [Java SE 25 — Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)
