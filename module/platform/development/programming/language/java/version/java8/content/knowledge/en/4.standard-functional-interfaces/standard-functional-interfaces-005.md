# UnaryOperator and BinaryOperator in Java

## Learning objectives

`UnaryOperator<T>` and `BinaryOperator<T>` belong to the `java.util.function` package, provided since **Java 8** and still two standard functional interfaces in modern Java. They describe **type-preserving** transformations or combinations: both input(s) and result share the same type `T`. They commonly appear in data processing, string normalization, updating list elements, combining results, and reductions (`reduce`).

After this lesson, you will be able to:
- Distinguish `UnaryOperator<T>` from `Function<T,R>`, and `BinaryOperator<T>` from `BiFunction<T,U,R>`.
- Use lambdas, method references, and the factories `UnaryOperator.identity()`, `BinaryOperator.minBy()`, `BinaryOperator.maxBy()`.
- Explain why these operators have only **one generic type parameter** `T` and its implication for the return type.
- Properly use `List.replaceAll`, `Stream.reduce`, and primitive specializations such as `IntUnaryOperator` and `IntBinaryOperator`.
- Recognize errors involving types, `null`, side effects, overflow, and **non-associative** operations in parallel reductions.

## 1. What is an Operator in the context of functional interfaces?

In Java, an "operator" here is a **behavior represented by a functional interface object**, not a new keyword or syntactic operator. You can pass that behavior to another method, store it in a variable, or write a lambda to implement its single abstract method (SAM).

Two key definitions:

~~~java
@FunctionalInterface
public interface UnaryOperator<T> extends Function<T, T> {
    // Inherits R apply(T t) with R also being T.
}

@FunctionalInterface
public interface BinaryOperator<T> extends BiFunction<T, T, T> {
    // Inherits R apply(T t, U u), where T, U, and R are all T.
}
~~~

This is an **illustration of the generic shape**, not the complete JDK source code: both interfaces have additional API-defined members; you do not need to and should not redeclare them yourself to use them.

| Functional interface | SAM parameter count | Signature after generic substitution | Purpose |
| --- | --- | --- | --- |
| `Function<T,R>` | 1 | `R apply(T value)` | Transforms `T` to `R`, possibly different types |
| **`UnaryOperator<T>`** | **1** | **`T apply(T value)`** | Transforms `T` to `T` |
| `BiFunction<T,U,R>` | 2 | `R apply(T left, U right)` | Combines two possibly different input types |
| **`BinaryOperator<T>`** | **2** | **`T apply(T left, T right)`** | Combines two `T` values into `T` |

**Quick mnemonic:**
- `UnaryOperator<T>`: **`T -> T`**.
- `BinaryOperator<T>`: **`(T, T) -> T`**.

An important point: "preserving the type" **does not mean preserving the value** or **returning the exact input object**. `UnaryOperator<String>` can return a new normalized `String`; `UnaryOperator<List<String>>` can return a different list. The core constraint is that the **return type** is bound by `T`.

## 2. UnaryOperator<T>: single-input transformation with same-type output

Import:

~~~java
import java.util.function.UnaryOperator;
~~~

Example converting a string to uppercase:

~~~java
UnaryOperator<String> upper = text -> text.toUpperCase();
String result = upper.apply("java"); // "JAVA"
~~~

Here the compiler determines `text` is `String` from the target type `UnaryOperator<String>`; the return value of `apply` is also `String`.

Example with numeric types:

~~~java
UnaryOperator<Integer> twice = n -> n * 2;
Integer result = twice.apply(7); // 14
~~~

`Integer` is a wrapper class, so multiplication automatically unboxes to `int` and the result is boxed back to `Integer`. This is standard Java behavior; `UnaryOperator<T>` itself does not turn `T` into a primitive type.

### Can be implemented with a method reference

When a method matches the `T -> T` signature:

~~~java
UnaryOperator<String> withoutEdges = String::strip;
~~~

`String.strip()` was added in **Java 11** and remains in modern JDKs. It fits because `String::strip` corresponds to a call on a `String` object returning a `String`.

If a project requires `--release 8`, use an API present in that baseline, such as `String::trim` **only if** `trim`'s whitespace handling rules meet the requirements. Do not treat `trim` and `strip` as completely synonymous for all Unicode characters.

### Distinguishing from Function<T,R>

~~~java
UnaryOperator<String> normalize = String::strip;
java.util.function.Function<String, Integer> countUnits =
        String::length;
~~~

`normalize` returns `String` so it fits `UnaryOperator<String>`. `countUnits` returns `Integer`/`int` so it fits `Function<String, Integer>`, **not** `UnaryOperator<String>`.

Invalid example:

~~~java
// DOES NOT COMPILE: length() returns int,
// incompatible with the String type of UnaryOperator<String>.
// UnaryOperator<String> invalid = String::length;
~~~

If you want a transformation returning a different type, choose `Function<T,R>`. Forcing an operator just because its name is shorter distorts type semantics.

## 3. UnaryOperator.identity(): the identity operation

`UnaryOperator.identity()` returns a unary operator that takes a value and returns that same value, i.e. **`x -> x`**.

~~~java
UnaryOperator<String> unchanged = UnaryOperator.identity();

System.out.println(unchanged.apply("Java")); // Java
~~~

It is useful when you need a default transformation that does not alter data, such as configuring a pipeline with an optional transformation step.

Because `UnaryOperator<T>` is also a `Function<T,T>`, you can pass it where an API expects `Function<T,T>`:

~~~java
java.util.function.Function<String, String> noChange =
        UnaryOperator.identity();
~~~

**Note:** `Function.identity()` also exists and returns `Function<T,T>`. If the target declaration is `UnaryOperator<T>`, use `UnaryOperator.identity()` to get the exact specialized type:

~~~java
UnaryOperator<String> operator = UnaryOperator.identity();

// The following assignment is invalid without an appropriate conversion:
// UnaryOperator<String> wrong = java.util.function.Function.identity();
~~~

Java's type system does not treat every object of type `Function<T,T>` as a `UnaryOperator<T>`, because `UnaryOperator` is a **sub-interface**, even though both have the same SAM shape in that case.

## 4. Composing transformations: compose and andThen

`UnaryOperator<T>` inherits two default methods from `Function<T,R>`:

- `andThen(after)`: applies the current operation **first**, then applies `after`.
- `compose(before)`: applies `before` **first**, then the current operation.

Example:

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> doubleIt = n -> n * 2;
UnaryOperator<Integer> addThree = n -> n + 3;

Function<Integer, Integer> a = doubleIt.andThen(addThree);
Function<Integer, Integer> b = doubleIt.compose(addThree);

// a.apply(4) == 11: (4 * 2) + 3
// b.apply(4) == 14: (4 + 3) * 2
~~~

**Be careful with the return type:** these two methods are **inherited from `Function`**, and their declared return type is `Function<...>`, **not `UnaryOperator<T>`**. Therefore, you cannot write:

~~~java
// Invalid: andThen returns Function<Integer, Integer>,
// with no guarantee of returning UnaryOperator<Integer>.
// UnaryOperator<Integer> bad = doubleIt.andThen(addThree);
~~~

Instead, declare a `Function<Integer,Integer>` variable as shown above, or write a new lambda if an API strictly requires `UnaryOperator<T>`:

~~~java
UnaryOperator<Integer> composed = n -> addThree.apply(doubleIt.apply(n));
~~~

This is a small but practically important distinction when working with generics and function composition. Composition order can also change results, especially with rounding, data cleaning, or non-commutative operations.

### UnaryOperator and List.replaceAll

`List<E>.replaceAll(UnaryOperator<E>)` (since Java 8) applies the operator to **each element** and **replaces the element in the list**:

~~~java
java.util.List<String> labels =
        new java.util.ArrayList<>(
                java.util.Arrays.asList(" java ", " stream "));

labels.replaceAll(String::strip);
// labels is ["java", "stream"] after the call.
~~~

This method **mutates the list in place**; that is a side effect of the `List.replaceAll` API, not a rule that `UnaryOperator` always requires mutating data. You must use a list that allows replacing elements; `List.of(...)` creates an unmodifiable list, so `replaceAll` is not suitable on it.

## 5. BinaryOperator<T>: two same-type inputs, one same-type result

Import:

~~~java
import java.util.function.BinaryOperator;
~~~

Example adding two integers:

~~~java
BinaryOperator<Integer> add = (a, b) -> a + b;

System.out.println(add.apply(7, 5)); // 12
~~~

Method references can be used for matching two-parameter methods:

~~~java
BinaryOperator<Integer> add = Integer::sum;
BinaryOperator<Integer> max = Integer::max;
BinaryOperator<String> concatenate = (left, right) -> left + right;
~~~

- `Integer::sum` takes two `int`s and returns `int`; Java performs boxing/unboxing when working with `BinaryOperator<Integer>`.
- `Integer::max` returns the larger number.
- String concatenation takes two `String`s and returns a `String`.

Addition, max, and string concatenation are all **use cases**, not mandatory requirements of `BinaryOperator<T>`. A binary operator can be subtraction, selecting an element, or merging two objects, as long as inputs/output satisfy `(T,T)->T`.

### Distinguishing from BiFunction<T,U,R>

~~~java
java.util.function.BiFunction<String, Integer, String> repeat =
        (text, count) -> text.repeat(count);
~~~

`repeat` takes `String` and `Integer`, then returns `String`: the two input types are **different**. It fits `BiFunction<String,Integer,String>`, **not** `BinaryOperator<String>`.

`String.repeat(int)` was added in **Java 11**; the example only works in programs running with Java 11+ APIs. When targeting Java 8, avoid this method or implement suitable repetition logic.

## 6. BinaryOperator.minBy and maxBy

`BinaryOperator.minBy(Comparator<? super T>)` and `BinaryOperator.maxBy(Comparator<? super T>)` are two standard static factories:

- `minBy` creates an operator picking the **smaller element according to the comparator**.
- `maxBy` creates an operator picking the **larger element according to the comparator**.

Example selecting shorter/longer strings by length:

~~~java
import java.util.Comparator;
import java.util.function.BinaryOperator;

Comparator<String> byLength =
        Comparator.comparingInt(String::length);

BinaryOperator<String> shorter =
        BinaryOperator.minBy(byLength);

BinaryOperator<String> longer =
        BinaryOperator.maxBy(byLength);

// shorter.apply("lambda", "java") == "java"
// longer.apply("lambda", "java") == "lambda"
~~~

The result depends on the **comparator rule**, not necessarily on `T`'s `Comparable.compareTo`. You can choose by length, price, priority, time, or other business attributes.

If the comparator considers two elements **equal** (`compare(a,b)==0`), by contract for min/max either is a valid answer; if stable tie-breaking matters, **add a tie-breaker criterion to the comparator**:

~~~java
Comparator<String> byLengthThenName =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
~~~

With this comparator, two strings of equal length are still distinguished lexicographically when needed. Do not rely on implementation details of picking the "first"/"second" element on ties if application specs require a deterministic decision.

### Requirements for a reliable comparator

Per the `Comparator` contract, comparison results must be consistent (sign symmetry, transitivity, and proper handling of `compare(a,b)==0`). An incorrect comparator can cause min/max selection or sorting to produce unpredictable results.

Avoid forms like:

~~~java
// Avoid: subtraction can overflow.
// Comparator<Integer> unsafe = (a, b) -> a - b;
~~~

Replace with:

~~~java
Comparator<Integer> ascending = Integer::compare;
~~~

If data may contain `null`, explicitly decide the `null` policy and use a comparator that supports it (e.g. `Comparator.nullsFirst(...)` or `nullsLast(...)`) when appropriate. `minBy` and `maxBy` do not impose a `null` handling rule for you.

## 7. Complete Java 17+ program: both UnaryOperator and BinaryOperator

Create the file **`OperatorsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;
import java.util.function.UnaryOperator;

public class OperatorsDemo {
    public static void main(String[] args) {
        UnaryOperator<String> trimSpace = String::strip;
        UnaryOperator<String> upper =
                s -> s.toUpperCase(Locale.ROOT);

        Function<String, String> normalize =
                trimSpace.andThen(upper);

        UnaryOperator<String> same =
                UnaryOperator.identity();

        System.out.println("normalize=" +
                normalize.apply("  java  "));
        System.out.println("identity=" +
                same.apply("hello"));

        List<String> names = new ArrayList<>(
                Arrays.asList(" an ", " binh ", " chi "));
        names.replaceAll(trimSpace);
        System.out.println("names=" + names);

        BinaryOperator<Integer> add = Integer::sum;
        BinaryOperator<Integer> max = Integer::max;

        System.out.println("add=" + add.apply(7, 5));
        System.out.println("max=" + max.apply(7, 5));

        Comparator<String> byLengthThenName =
                Comparator.comparingInt(String::length)
                          .thenComparing(Comparator.naturalOrder());

        BinaryOperator<String> shorter =
                BinaryOperator.minBy(byLengthThenName);
        BinaryOperator<String> longer =
                BinaryOperator.maxBy(byLengthThenName);

        System.out.println("shorter=" +
                shorter.apply("lambda", "java"));
        System.out.println("longer=" +
                longer.apply("lambda", "java"));

        List<Integer> numbers = Arrays.asList(2, 3, 4);
        int sum = numbers.stream()
                         .reduce(0, Integer::sum);
        int product = numbers.stream()
                             .reduce(1, (a, b) -> a * b);

        System.out.println("reduce-sum=" + sum);
        System.out.println("reduce-product=" + product);

        IntUnaryOperator triple = n -> n * 3;
        IntBinaryOperator bigger = Integer::max;

        System.out.println("triple=" +
                triple.applyAsInt(5));
        System.out.println("primitive-max=" +
                bigger.applyAsInt(8, 11));
    }
}
~~~

Compile and run with JDK 17 or a newer version supporting `--release 17`:

~~~bash
javac --release 17 OperatorsDemo.java
java OperatorsDemo
~~~

**Exact stdout:**

~~~text
normalize=JAVA
identity=hello
names=[an, binh, chi]
add=12
max=7
shorter=java
longer=lambda
reduce-sum=9
reduce-product=24
triple=15
primitive-max=11
~~~

Explanation:

1. `trimSpace` and `upper` are two `UnaryOperator<String>` instances; `andThen` creates a **`Function<String,String>`** executing both steps sequentially.
2. `UnaryOperator.identity()` leaves `hello` unchanged.
3. `names.replaceAll(trimSpace)` applies a single-input transformation to each element of a modifiable list.
4. `BinaryOperator<Integer>` applies addition and max; `apply(7,5)` returns the exact result per operator.
5. `minBy` and `maxBy` select according to the length comparator (and name when lengths are equal).
6. `Stream.reduce` accepts a `BinaryOperator<Integer>` behavior to combine many elements into one value; `0` is the additive identity, `1` is the multiplicative identity.
7. `IntUnaryOperator` and `IntBinaryOperator` work directly with `int`, reducing boxing/unboxing in primitive computational streams.

The example uses `String.strip()` (Java 11+) and `Locale.ROOT` to avoid system locale dependence when uppercasing; meanwhile the two operators along with `Stream.reduce` and `List.replaceAll` have existed since Java 8. Do not conflate the **Java 8 topic title** with a requirement to run on an old Java 8 runtime in a new application.

## 8. BinaryOperator and Stream.reduce: understanding associativity

`Stream<T>.reduce(T identity, BinaryOperator<T> accumulator)` takes:
- An **identity**: a neutral value for the combining operation.
- A **BinaryOperator<T>**: combines two `T` values into one `T`.

Example:

~~~java
int total = java.util.stream.Stream.of(2, 3, 4)
        .reduce(0, Integer::sum); // 9
~~~

Addition satisfies:

~~~text
0 + x = x + 0 = x
(a + b) + c = a + (b + c)
~~~

Thanks to having an identity and **associativity**, elements can be grouped without changing the mathematical result, which is especially important when running a **parallel stream**.

### BinaryOperator<T> does not guarantee associativity on its own

The interface only requires the `(T,T)->T` signature. It **does not** verify associativity. Take subtraction:

~~~java
BinaryOperator<Integer> subtract = (a, b) -> a - b;
~~~

Subtraction gives:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

The two results differ, so subtraction is **not associative**. Do not use it as a reduction requiring associativity in a parallel stream expecting the same result as sequential execution. Code compiling does not prove a reduction is mathematically valid.

### Identity must truly be neutral

Example:

~~~java
BinaryOperator<Integer> multiply = (a, b) -> a * b;

int product = java.util.stream.Stream.of(2, 3, 4)
        .reduce(1, multiply); // 24
~~~

`1` is the multiplicative identity; `0` is **not** the multiplicative identity because `0 * x = 0`. For integer summation, `0` is the additive identity; for string concatenation, the empty string can be the identity.

**A common mistake:** using the first element as an initial seed in `reduce(identity, op)` just to "start computing". When a stream is non-empty, identity is treated as a neutral value participating in the reduction, not an arbitrary sample value. If no suitable identity exists, consider the `reduce(BinaryOperator<T>)` overload:

~~~java
java.util.Optional<Integer> result =
        java.util.stream.Stream.of(2, 3, 4)
                .reduce(Integer::max);

// result holds 4; empty stream -> Optional.empty().
~~~

`Optional<T>` expresses that an empty stream may have no result. When using the `Optional`-returning overload, the combining operation must still satisfy the reduce contract; null results also have API constraints, so avoid combiners that return `null`.

### Stateless and non-interfering with the source

An accumulator used in reduce should **have no side effects altering the source data** and follow the non-interfering, stateless requirements imposed by the Stream API. Do not build a reduction by writing to an external `ArrayList` from multiple threads. For building collections, use `collect` with an appropriate collector instead of misusing `reduce`.

If using the three-argument `reduce(identity, accumulator, combiner)` overload on Stream, the signatures and combining rules are more complex; identity and combiner must be compatible with the accumulator. This lesson focuses on the overload matching `BinaryOperator<T>`, though associativity/non-interference principles still apply.

## 9. Primitive specializations: Int/Long/Double UnaryOperator and BinaryOperator

Generic `UnaryOperator<Integer>` or `BinaryOperator<Integer>` works via the `Integer` wrapper. When processing large volumes of primitives in loops or primitive streams, Java provides specialized interfaces:

| Type | Unary | Binary | SAM method |
| --- | --- | --- | --- |
| `int` | `IntUnaryOperator` | `IntBinaryOperator` | `int applyAsInt(int)` / `int applyAsInt(int,int)` |
| `long` | `LongUnaryOperator` | `LongBinaryOperator` | `long applyAsLong(long)` / `long applyAsLong(long,long)` |
| `double` | `DoubleUnaryOperator` | `DoubleBinaryOperator` | `double applyAsDouble(double)` / `double applyAsDouble(double,double)` |

Example:

~~~java
java.util.function.IntUnaryOperator square =
        x -> x * x;

java.util.function.IntBinaryOperator sum =
        Integer::sum;

int a = square.applyAsInt(4); // 16
int b = sum.applyAsInt(4, 5); // 9
~~~

Primitive specializations use `applyAsInt`, `applyAsLong`, or `applyAsDouble`, **not `apply`**. Using them properly avoids many boxing/unboxing conversions, especially in `IntStream`, `LongStream`, `DoubleStream`, and frequent calculations.

**There are no** corresponding `FloatUnaryOperator` or `BooleanBinaryOperator` pairs in standard `java.util.function`; do not guess interface names from naming patterns. For other types, use a suitable existing functional interface or define a custom one if the contract truly needs it.

### Switching from boxed to primitive: null considerations

`UnaryOperator<Integer>` can accept `null` at the reference-type level, yet arithmetic operations typically unbox and can throw `NullPointerException`. `IntUnaryOperator` accepts `int`, so the parameter itself cannot be `null`. When input data allows missing values, define an explicit representation/error strategy rather than relying on accidental unboxing.

## 10. Generics, type inference, and choosing the right interface

Given a generic operator:

~~~java
static <T> T applyOnce(
        T value,
        java.util.function.UnaryOperator<T> change) {
    return change.apply(value);
}
~~~

If called as:

~~~java
String result = applyOnce("java", String::toUpperCase);
~~~

the compiler infers `T` as `String` (in a suitable context) and verifies `String::toUpperCase` has a signature matching `String -> String`.

Similarly:

~~~java
static <T> T combine(
        T first,
        T second,
        java.util.function.BinaryOperator<T> op) {
    return op.apply(first, second);
}
~~~

Choosing meaningful parameter names helps readers tell whether `op` is addition, min, merging, or concatenation. The interface **does not** specify the algorithm name, associativity, commutativity, or purity of an operation.

### T is not required to be immutable

Example:

~~~java
UnaryOperator<StringBuilder> appendMark =
        builder -> builder.append("!");
~~~

This is a type-valid operator because it takes and returns `StringBuilder`. However, it **mutates** the input object and returns the same object. Applied multiple times, the result depends on state; concurrent calls on the same `StringBuilder` also carry thread-safety risks.

That is why in streams and pipelines, you must consider the **side-effect** contract rather than assuming every operator is a pure function. With immutable data and pure transformations, reasoning and testing are usually easier, though not every use case requires immutability.

## 11. Common mistakes and fixes

1. **Confusing UnaryOperator<T> with Function<T,R>:** `UnaryOperator<String> length = String::length` is wrong because it returns `int`; use `Function<String,Integer>`.
2. **Confusing BinaryOperator<T> with BiFunction<T,U,R>:** two parameters of different types cannot be represented by a common `BinaryOperator<T>` if the result is not of that same type.
3. **Misassigning the result of andThen/compose:** the two inherited methods return `Function<...>`, and do not automatically become `UnaryOperator<T>`.
4. **Assuming identity() means "default-initialize a value":** `UnaryOperator.identity()` simply returns its input, without creating `new T()`.
5. **Using minBy/maxBy without understanding the Comparator:** results are governed by the comparator, not automatically by numeric or natural name order.
6. **Using `a - b` as a Comparator<Integer>:** can overflow; replace with `Integer.compare(a,b)`.
7. **Using a non-associative operator in parallel reduce:** output depends on grouping; choose a combiner satisfying the reduce contract.
8. **Using the wrong identity in reduce:** `0` is not the multiplicative identity; `1` is not the additive identity.
9. **Using integer addition without checking overflow:** `Integer::sum` works on `int` and can overflow; when business logic must report errors, consider `Math.addExact` or a wider numeric type.
10. **Forgetting null and boxing:** wrapper `Integer` can be null, and primitive arithmetic can cause NPE upon unboxing.
11. **Not realizing List.replaceAll mutates the list:** do not use it on lists that do not support element replacement; consider `stream().map(...)` if you want a new collection.
12. **Relying on unspecified tie-breaking behavior:** with `minBy/maxBy` when two values compare equal, add a tie-breaker when deterministic selection rules are needed.
13. **Assuming Java 8 has every API shown in modern Java examples:** `String.strip()`/`String.repeat()` belong to Java 11+, while `UnaryOperator`, `BinaryOperator`, and their key static methods have existed since Java 8.

## 12. Practice exercises

**Exercise 1.** Declare a `UnaryOperator<String>` that normalizes a string by stripping leading/trailing whitespace and converting to lowercase independently of locale. Test with `"  JAVA  "`. Explain why `String::length` cannot replace this operator.

**Exercise 2.** Write a `BinaryOperator<Integer>` picking the smaller number using a lambda and using `BinaryOperator.minBy(Integer::compare)`. Compare results for pairs `(7, 3)`, `(-5, 4)`, and `(0, 0)`.

**Exercise 3.** Given `UnaryOperator<Integer> minusOne = n -> n - 1` and `UnaryOperator<Integer> square = n -> n * n`, compute the result when applying **square then minusOne** to `5`, and the reverse order. Note the return type of `andThen`.

**Exercise 4.** Use `List.replaceAll` to turn `[" An ", " Binh "]` into `["An", "Binh"]`. Contrast this operation with `stream().map(String::strip).toList()` regarding creating a new collection; `Stream.toList()` was added in Java 16.

**Exercise 5.** Using `Stream.of(2,3,4)`, compute the sum, product, and max via `reduce`. Choose the right identity when using the identity overload; explain why reducing an empty stream needs separate consideration.

**Exercise 6.** Given `BinaryOperator<Integer> subtract = (a,b) -> a-b`, give a triple of numbers showing it is not associative. Explain why you must not rely on parallel reduce results with this operator.

**Exercise 7.** Replace `UnaryOperator<Integer>` and `BinaryOperator<Integer>` with `IntUnaryOperator` and `IntBinaryOperator`. State the differences in SAM method names and `null` acceptance.

**Exercise 8.** Write a comparator picking the shortest string, breaking ties by smaller lexicographical order, then create `BinaryOperator.minBy(comparator)`. Test with `"cat"` and `"ant"`.

## Summary

- **`UnaryOperator<T>` is `Function<T,T>`:** one input `T`, one result `T`, SAM `apply(T)`.
- **`BinaryOperator<T>` is `BiFunction<T,T,T>`:** two inputs both of type `T`, one result `T`, SAM `apply(T,T)`.
- Use **`UnaryOperator.identity()`** when a no-op transformation is needed, and **`BinaryOperator.minBy/maxBy`** when selecting by comparator.
- `UnaryOperator` fits element-wise transformations such as **`List.replaceAll`**; `BinaryOperator` fits combining operations such as **`Stream.reduce`**.
- **Same type T does not imply purity, associativity, commutativity, or thread safety.** Those properties depend on the operation's contract and how the API uses it.
- For primitive data, consider **`Int/Long/DoubleUnaryOperator`** and **`Int/Long/DoubleBinaryOperator`**.
- These interfaces remain standard parts of modern Java; just distinguish the Java 8 baseline from APIs like `String.strip`/`repeat` in Java 11 or `Stream.toList` in Java 16.

## Official references

- Java SE 17, `UnaryOperator<T>`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/UnaryOperator.html
- Java SE 17, `BinaryOperator<T>`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/BinaryOperator.html
- Java SE 17, `Function<T,R>` (`compose`, `andThen`): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Function.html
- Java SE 17, `BiFunction<T,U,R>`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/BiFunction.html
- Java SE 17, `IntUnaryOperator` and `IntBinaryOperator`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/IntUnaryOperator.html and https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/IntBinaryOperator.html
- Java SE 17, `List.replaceAll`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#replaceAll(java.util.function.UnaryOperator)
- Java SE 17, `Stream.reduce`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html
- Java SE 17, `Comparator`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Comparator.html

When targeting a different baseline, check the Javadoc and `@since` tag of the **exact API used**; do not assume every API appearing in a JDK 17 illustrative lesson existed in Java 8.
