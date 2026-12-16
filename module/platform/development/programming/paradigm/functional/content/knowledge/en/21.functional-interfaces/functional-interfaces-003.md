# Function, BiFunction, and Input–Output Value Transformations

In Java, a function can be treated as a **value**: we store it in a variable, pass it to a method, return it from another method, and compose it with other functions. `java.util.function.Function<T, R>` and `BiFunction<T, U, R>` are two representative interfaces for expressing this. They are especially useful when a program needs to decouple **data transformation rules** from **how data is traversed, orchestrated, or retrieved**.

For example, instead of writing a separate loop for each string transformation, we pass a `Function<String, String>` to `Stream.map`. When we need to combine two pieces of data, such as **unit price** and **quantity**, we use `BiFunction<Long, Integer, Long>` to take two inputs and produce one result.

These two interfaces do not force programming to be strictly functional. A callback can still write logs, mutate global variables, or throw exceptions. Therefore, in the **FUNCTIONAL_PROGRAMMING** module, we study **type signatures**, **composition**, **standard Java library usage**, and **conditions under which transformations are easy to reason about like pure functions**. This lesson belongs to the **Java Functional Interfaces** chapter and focuses on `Function`, `BiFunction`, and **input → output** data flow.

## Learning Objectives

After this lesson, you will be able to:

1. Read and write `Function<T, R>` and `BiFunction<T, U, R>` types accurately, identifying input count, parameter order, and return type.
2. Create functions using lambdas and method references, invoke `apply`, and pass functions via parameters or return values.
3. Use `compose`, `andThen`, and `Function.identity()` accurately; understand differences in **execution order** and **type-level composability**.
4. Know that `BiFunction` has `andThen` but **does not have a direct `compose` method** in the Java standard library.
5. Apply **partial application** and **currying** to turn two-argument transformations into single-argument functions.
6. Distinguish `Function`/`BiFunction` from `Consumer`, `Supplier`, `Predicate`, `UnaryOperator`, `BinaryOperator`, and primitive specializations.
7. Use functional interfaces with `Stream`, `Optional`, `Map.compute`, and `CompletableFuture`, while recognizing when callbacks cause side effects or require error handling.
8. Design and test a data transformation pipeline with clear I/O boundaries, understanding trade-offs around boxing, mutable objects, and readability.

## 1. Functional Interfaces and the Single Abstract Method

Java lambdas require a **target type** that is a functional interface. A functional interface has exactly **one meaningful abstract method** (*single abstract method*, often called SAM); `default` and `static` methods do not increase the abstract method count. Declarations matching public methods of `Object` are handled under special rules and do not break the SAM condition.

```java
@FunctionalInterface
interface Transformer<A, B> {
    B transform(A value);
}

class Example {
    public static void main(String[] args) {
        Transformer<String, Integer> length = text -> text.length();
        System.out.println(length.transform("Functor")); // 7
    }
}
```

`@FunctionalInterface` is an annotation that makes the compiler report an error if the interface no longer satisfies the functional interface contract. This annotation is **not required** for an interface to serve as a lambda target type; it is useful as a design commitment.

`java.util.function.Function` already provides the same idea out of the box:

```java
@FunctionalInterface
public interface Function<T, R> {
    R apply(T t);
    // Also includes compose, andThen, and identity.
}
```

The snippet above is a **simplified sketch** for reading the API, not the complete Java source code. The angle brackets `<T, R>` hold **generic type parameters**:

- `T` is the **input** type.
- `R` is the **return** (*result*) type.
- The `apply(T t)` method transforms a `T` into an `R`.

For `BiFunction<T, U, R>`:

```java
@FunctionalInterface
public interface BiFunction<T, U, R> {
    R apply(T t, U u);
    // Also includes andThen.
}
```

Here `T` is the first input type, `U` is the second input type, and `R` is the result type. **Argument order matters**: do not swap two values simply because both parameters happen to share the same type.

> A functional interface **describes the shape of an invocation**; it does not promise that the callback is pure, exception-free, lazy, parallel, or thread-safe.

## 2. `Function<T, R>`: One Input, One Output

Type model:

\[
\texttt{Function<T,R>} \quad\approx\quad T \rightarrow R
\]

We can transform **within the same type** or **between different types**:

```java
import java.util.function.Function;

class OneInput {
    public static void main(String[] args) {
        Function<String, Integer> countChars = String::length;
        Function<Integer, String> toLabel = n -> "length=" + n;
        Function<String, String> trim = String::trim;

        System.out.println(countChars.apply("Lambda")); // 6
        System.out.println(toLabel.apply(6));            // length=6
        System.out.println(trim.apply("  Java  "));       // Java
    }
}
```

`countChars` takes `String` and returns `Integer`. Inside a lambda body, Java can infer the parameter type from the target type:

```java
Function<String, Integer> length1 = text -> text.length();
Function<String, Integer> length2 = (String text) -> text.length();
Function<String, Integer> length3 = String::length;
```

All three representations correspond to the same transformation. The method reference `String::length` is not mandatory syntax; if a lambda includes extra data validation or multiple steps, a lambda can be clearer.

### 2.1. Using Functions as Data

A method can **accept** a `Function`:

```java
import java.util.function.Function;

class FunctionParameter {
    static <A, B> B transform(A input, Function<A, B> rule) {
        return rule.apply(input);
    }

    public static void main(String[] args) {
        int length = transform("Hello", String::length);
        String upper = transform("java", String::toUpperCase);

        System.out.println(length); // 5
        System.out.println(upper);  // JAVA
    }
}
```

And a method can **return** a `Function`:

```java
import java.util.function.Function;

class FunctionFactory {
    static Function<String, String> prefixWith(String prefix) {
        return value -> prefix + value;
    }

    public static void main(String[] args) {
        Function<String, String> warn = prefixWith("WARNING: ");
        System.out.println(warn.apply("Low memory"));
        // WARNING: Low memory
    }
}
```

`prefix` is a method parameter **captured** by the lambda; it is never reassigned, so it is *effectively final*. Java's capture rules still apply even when the function is returned and invoked after `prefixWith` has finished.

### 2.2. `Function` Is Not Limited to Simple Math

```java
import java.util.function.Function;

record Product(String sku, long priceCents) {}
record ProductView(String code, String priceText) {}

class ProductMapping {
    static final Function<Product, ProductView> TO_VIEW =
        product -> new ProductView(
            product.sku(),
            product.priceCents() + " cents"
        );
}
```

Here `Function<Product, ProductView>` represents **a data-model mapping**. If `Product` holds immutable values and the callback only creates a `ProductView` record, the transformation is easy to test via input/output. A Java `record` fixes bindings of its own fields, but if a field points to a mutable object, it does not automatically make the entire object graph deeply immutable.

## 3. `BiFunction<T, U, R>`: Combining Two Inputs

When a result depends on **two explicit values**, `BiFunction` has the form:

\[
\texttt{BiFunction<T,U,R>} \quad\approx\quad (T,U)\rightarrow R
\]

```java
import java.util.function.BiFunction;

class TwoInputs {
    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> add = Integer::sum;
        BiFunction<String, String, String> fullName =
            (first, last) -> first + " " + last;

        System.out.println(add.apply(7, 8));          // 15
        System.out.println(fullName.apply("An", "Lê")); // An Lê
    }
}
```

Example combining two different input types:

```java
import java.util.function.BiFunction;

record PriceLine(long unitCents, int quantity) {}

class PriceFunction {
    static final BiFunction<Long, Integer, Long> LINE_TOTAL =
        (unitCents, quantity) -> Math.multiplyExact(
            unitCents,
            (long) quantity
        );

    public static void main(String[] args) {
        long cents = LINE_TOTAL.apply(1250L, 3);
        System.out.println(cents); // 3750
    }
}
```

`Math.multiplyExact` checks for overflow in `long` multiplication and throws `ArithmeticException` on overflow. The example assumes **unit price and quantity have already been validated as non-negative**; input validation should occur at the appropriate business boundary.

**Note:** `BiFunction<T,U,R>` only states there are two arguments; it does not guarantee the operation is commutative. For example:

```java
BiFunction<Integer, Integer, Integer> subtract = (a, b) -> a - b;

System.out.println(subtract.apply(10, 3)); // 7
System.out.println(subtract.apply(3, 10)); // -7
```

Swapping arguments can change the meaning; names like `first`/`second` or clear domain names help prevent mistakes.

## 4. `compose` and `andThen`: Composing `Function`s

Suppose we have two functions:

\[
f: A\rightarrow B,\qquad g: B\rightarrow C.
\]

We can combine them into `g ∘ f: A → C`, meaning **run `f` first, then `g`**. Java provides two ways to express this depending on reading direction:

```java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> leftToRight = f.andThen(g);
Function<A, C> rightToLeft = g.compose(f);
```

The snippet above is a **generic type sketch**, not a standalone Java file: concrete types `A`, `B`, `C` and implementations are needed.

### 4.1. `andThen`: Run the Current Function, Then the Next

```java
import java.util.function.Function;

class AndThenDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            trim.andThen(length);

        System.out.println(trimmedLength.apply("  abc  ")); // 3
    }
}
```

Reading left to right:

```text
"  abc  " --trim--> "abc" --length--> 3

trim.andThen(length)
```

In terms of values, `f.andThen(g)` is equivalent to `x -> g.apply(f.apply(x))` when both functions are defined on those inputs and have no effects that alter expected semantics.

### 4.2. `compose`: Run the Passed-In Function First

```java
import java.util.function.Function;

class ComposeDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            length.compose(trim);

        System.out.println(trimmedLength.apply("  abc  ")); // 3
    }
}
```

`length.compose(trim)` means: run `trim` **first**, then run `length`.

| Expression | Call order | Meaning |
| --- | --- | --- |
| `f.andThen(g)` | `f` → `g` | Perform current step then next step |
| `g.compose(f)` | `f` → `g` | Perform argument step first, then current function |
| `f.compose(g)` | `g` → `f` | Not the same as `f.andThen(g)` in general |

A mnemonic: **`andThen` reads forward along the data flow; `compose` places a preprocessing step before**.

### 4.3. Two Functions Compose Only If Types Connect

```java
import java.util.function.Function;

class TypeComposition {
    public static void main(String[] args) {
        Function<String, Integer> length = String::length;
        Function<Integer, Boolean> isLong = n -> n >= 8;

        Function<String, Boolean> longText = length.andThen(isLong);

        System.out.println(longText.apply("Functional")); // true
        System.out.println(longText.apply("FP"));         // false
    }
}
```

Here, the `Integer` output of `length` connects to the `Integer` input of `isLong`. If the subsequent function requires an incompatible type with no appropriate conversion, the compiler reports an error. This is an advantage of generic types: wrong ordering or wrong input types can be caught **before runtime**.

### 4.4. `Function.identity()` and the Identity Law

`Function.identity()` returns an identity function: whatever input is given is returned unchanged.

```java
import java.util.function.Function;

class IdentityDemo {
    public static void main(String[] args) {
        Function<String, String> identity = Function.identity();
        Function<String, Integer> length = String::length;

        System.out.println(identity.apply("Java")); // Java
        System.out.println(length.compose(identity).apply("Java")); // 4
        System.out.println(length.andThen(Function.identity()).apply("Java")); // 4
    }
}
```

In the pure-function model, with `id(x) = x`:

\[
f\circ id = f,\qquad id\circ f = f.
\]

Note that the law concerns **results/semantics**; it does not require `Function` objects to share the same reference when compared with `==`.

## 5. `BiFunction.andThen`: Transforming the Result of a Two-Argument Function

`BiFunction` provides `andThen(Function<? super R, ? extends V> after)`. It applies the `BiFunction` to **the two arguments first**, then uses the second `Function` to transform **the single result value**.

```java
import java.util.function.BiFunction;

class BiFunctionAndThen {
    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> add = Integer::sum;

        BiFunction<Integer, Integer, String> description =
            add.andThen(total -> "Total is " + total);

        System.out.println(description.apply(7, 8)); // Total is 15
    }
}
```

Diagram:

```text
             x ---+
                  +--> BiFunction<T,U,R> --> R --> Function<R,V> --> V
             y ---+
```

Common points of confusion:

- `BiFunction` **does not have** a direct `compose` method in `java.util.function`.
- `BiFunction.andThen` only transforms **the `R` result**; it does not automatically preprocess inputs `T` and `U`.
- If you want to transform inputs **before** calling `BiFunction`, write an explicit adapter lambda or helper.

Example preprocessing both strings before combining:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class PreprocessBiFunction {
    public static void main(String[] args) {
        BiFunction<String, String, String> combine =
            (first, last) -> first + " " + last;

        Function<String, String> trim = String::trim;

        BiFunction<String, String, String> normalized =
            (first, last) -> combine.apply(
                trim.apply(first),
                trim.apply(last)
            );

        System.out.println(normalized.apply(" An ", " Bình "));
        // An Bình
    }
}
```

Both `trim` steps on the two inputs are stated **explicitly**, rather than being a default behavior of `andThen`.

## 6. Partial Application: Fixing One Input to Get a `Function`

A `BiFunction<T,U,R>` can be turned into a `Function<T,R>` by **fixing the second argument**. This is *partial application* — supplying a portion of the arguments in advance.

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class PartialApplication {
    static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B fixedB
    ) {
        return a -> function.apply(a, fixedB);
    }

    public static void main(String[] args) {
        BiFunction<Long, Integer, Long> multiply =
            (price, quantity) -> Math.multiplyExact(price, (long) quantity);

        Function<Long, Long> costOfThree = bindSecond(multiply, 3);

        System.out.println(costOfThree.apply(1500L)); // 4500
    }
}
```

`bindSecond` retains `fixedB` in a closure. The caller only needs to supply `A`; the generated function already knows `B`.

You can also fix the **first** argument:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class BindFirstDemo {
    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixedA
    ) {
        return b -> function.apply(fixedA, b);
    }

    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> subtract =
            (left, right) -> left - right;

        Function<Integer, Integer> subtractFromTen =
            bindFirst(subtract, 10);

        System.out.println(subtractFromTen.apply(3)); // 7
    }
}
```

For subtraction, choosing which argument to fix **changes the meaning**: `10 - x` differs from `x - 10`. Helper names should express the direction of argument binding clearly.

**Connection to Java capture:** `function` and `fixedA`/`fixedB` are method parameters used by the inner lambda. They are never reassigned, so they satisfy the *effectively final* requirement. If a fixed value is a reference to a mutable object, mutating that object can still affect the closure's results; partial application does not automatically make data immutable.

## 7. Currying: Turning a Two-Argument Function into a Chain of Single-Argument Functions

*Currying* transforms a function taking two arguments into **a function taking the first argument and returning a function that takes the second argument**:

\[
(A,B)\to R \quad\longrightarrow\quad A\to(B\to R).
\]

In Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class CurryExample {
    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<A, B, R> f
    ) {
        return a -> b -> f.apply(a, b);
    }

    public static void main(String[] args) {
        BiFunction<String, String, String> fullName =
            (first, last) -> first + " " + last;

        Function<String, Function<String, String>> curried =
            curry(fullName);

        Function<String, String> withFirstName = curried.apply("An");

        System.out.println(withFirstName.apply("Trần")); // An Trần
        System.out.println(curried.apply("Bình").apply("Lê")); // Bình Lê
    }
}
```

### How Do Currying and Partial Application Differ?

- **Currying** changes the **function's shape**: `(A,B) → R` becomes `A → (B → R)`.
- **Partial application** takes a multi-argument function and **fixes some arguments upfront** to produce a function with fewer arguments.
- The two ideas work well together: `curried.apply("An")` is a form of partial application on an already-curried function.

Not every problem must be curried at all costs. For a clear combination of two inputs, `BiFunction.apply(a,b)` may be easier to read than two `apply` calls. Currying is most useful when you need to reuse **pre-configured** functions or compose with single-argument functions.

## 8. `UnaryOperator`, `BinaryOperator`, and Related Interfaces

`Function` and `BiFunction` allow **different input/output types**. When the output shares the same type as the input, Java provides specializations:

```java
import java.util.function.BinaryOperator;
import java.util.function.UnaryOperator;

UnaryOperator<String> normalize = String::trim;
BinaryOperator<Integer> max = Integer::max;

System.out.println(normalize.apply("  FP  ")); // FP
System.out.println(max.apply(7, 11));         // 11
```

In terms of types:

| Interface | Conceptual signature | When to use |
| --- | --- | --- |
| `Function<T,R>` | `T → R` | One input, output may have a different type |
| `BiFunction<T,U,R>` | `(T,U) → R` | Two inputs, output may differ from both |
| `UnaryOperator<T>` | `T → T` | Transforms one value while keeping the same type |
| `BinaryOperator<T>` | `(T,T) → T` | Combines two values of the same type into the same type |
| `Predicate<T>` | `T → boolean` | Checks a condition |
| `BiPredicate<T,U>` | `(T,U) → boolean` | Checks a condition with two arguments |
| `Consumer<T>` | `T → void` | Primarily performs an action on the input |
| `BiConsumer<T,U>` | `(T,U) → void` | Primarily performs an action on two inputs |
| `Supplier<T>` | `() → T` | Supplies a value without parameters |

`UnaryOperator<T>` **extends** `Function<T,T>`; `BinaryOperator<T>` **extends** `BiFunction<T,T,T>`. For integer addition, you could choose `BinaryOperator<Integer>` or `BiFunction<Integer,Integer,Integer>`; the specialized name lets readers quickly see that **all three types are Integer**.

Some differences in intent:

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> nonEmpty = text -> !text.isEmpty();
Consumer<String> print = System.out::println;
```

`Function` returns a value; `Predicate` returns a boolean condition; `Consumer` returns `void` and is typically used for effects. However, the type does not prevent effects on its own: a `Function` can still log and a `Consumer` can still merely read data.

### `Function.identity()` Is Not a `BinaryOperator`

`Function.identity()` is a **single-argument** operation, not the identity element of an arbitrary binary combination operation. Do not confuse it with the **Monoid identity** concept for a `BinaryOperator`. The identity element for addition is `0`, for multiplication is `1`, whereas `Function.identity()` is the function `x -> x`.

## 9. Primitive Specializations and Boxing Cost

Generic `Function<T,R>` and `BiFunction<T,U,R>` operate on **reference types**. When using `Integer`, `Long`, or `Double`, **boxing/unboxing** conversions can occur in computation pipelines:

```java
import java.util.function.Function;

Function<Integer, Integer> square = x -> x * x;

int result = square.apply(12); // May require boxing/unboxing.
```

Java provides many primitive-specialized interfaces to express intent and, in suitable computation paths, avoid intermediate boxing:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.IntUnaryOperator;
import java.util.function.ToIntFunction;

class PrimitiveFunctions {
    public static void main(String[] args) {
        IntUnaryOperator doubleIt = x -> x * 2;
        IntBinaryOperator add = Integer::sum;
        ToIntFunction<String> count = String::length;
        IntFunction<String> label = n -> "value=" + n;

        System.out.println(doubleIt.applyAsInt(5)); // 10
        System.out.println(add.applyAsInt(2, 3));    // 5
        System.out.println(count.applyAsInt("Java")); // 4
        System.out.println(label.apply(7));         // value=7
    }
}
```

A few more examples:

- `LongUnaryOperator` and `LongBinaryOperator` for `long` values.
- `DoubleUnaryOperator` and `DoubleBinaryOperator` for `double`.
- `IntToLongFunction` for `int → long`.
- `ToIntBiFunction<T,U>` for **two reference-type arguments** and an `int` result.

You do not need to mechanically convert every `Function<Integer,Integer>` to `IntUnaryOperator`. For orchestration code or small lists, clarity and API composability may matter more than micro-optimization. For large computation pipelines, measure boxing cost, memory allocation, and compatibility with `IntStream`, `LongStream`, `DoubleStream`.

## 10. Generics, Type Inference, and Wildcards

Java generics **do not turn `Function<Object,Integer>` into `Function<String,Integer>` just because `String` is an `Object`**. Generics are generally **invariant**. However, a callback accepting a wider type can be used where a narrower type needs processing, because it still accepts those narrower values.

That is why many APIs use wildcard type parameters:

```java
import java.util.function.Function;

class WildcardExample {
    public static void main(String[] args) {
        Function<Number, Integer> toInt = Number::intValue;

        Function<? super Integer, ? extends Number> compatible = toInt;
        Number result = compatible.apply(42);

        System.out.println(result); // 42
    }
}
```

How to read this:

- `? super Integer`: the function is allowed to accept `Integer` because its input type can be `Integer` or a wider type.
- `? extends Number`: the return value is `Number` or a subtype of `Number`.

The signature of `Function.andThen` in Java uses the same idea:

```java
default <V> Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
```

This is a **partial illustrative signature** of the interface. `after` must accept a result of type `R`, and the value it returns must be compatible with the final type `V`. This flexibility helps when composing functions across inheritance hierarchies.

### When the Compiler Does Not Infer Types as Expected

```java
import java.util.function.Function;

class InferenceExample {
    static <A, B> B run(A input, Function<A, B> function) {
        return function.apply(input);
    }

    public static void main(String[] args) {
        Integer length = run("abc", String::length);
        System.out.println(length); // 3
    }
}
```

If a complex lambda makes generic error messages hard to read, name an intermediate variable with a concrete type:

```java
Function<String, Integer> parseLength = String::length;
Integer length = run("abc", parseLength);
```

Intermediate names and types clarify the connection points of the pipeline, rather than cramming every transformation into one long, hard-to-debug expression.

## 11. Method References Are Not Just for `Function`

Java has several forms of method references that match functional interfaces when **the method signature matches the target type**.

| Form | Example | Interpretation |
| --- | --- | --- |
| Static method | `Integer::parseInt` | `String → int`, usable as `Function<String,Integer>` with boxing |
| Method of a specific object | `prefix::concat` | Uses `prefix` as receiver, takes remaining arguments |
| Unbound instance method | `String::length` | `String → int`, first argument is the receiver |
| Constructor | `ArrayList::new` | Creates an object matching the constructor signature |

In particular, an **unbound** instance method reference can match `BiFunction`:

```java
import java.util.function.BiFunction;

class UnboundMethodReference {
    public static void main(String[] args) {
        BiFunction<String, Integer, String> fromIndex =
            String::substring;

        System.out.println(fromIndex.apply("Functional", 4)); // tional
    }
}
```

`String::substring` corresponds to calling `text.substring(beginIndex)`. Because it requires a **`String` receiver** and an **`Integer` index**, it matches `BiFunction<String,Integer,String>`.

Not every method reference is shorter or clearer than a lambda. When a class has many overloads, type inference can become hard to read; a lambda with explicit parameters and signature is sometimes more maintainable.

## 12. Using `Function` with Stream and Optional

### 12.1. `Stream.map` Takes a Transformation

```java
import java.util.List;
import java.util.function.Function;

class StreamMapping {
    public static void main(String[] args) {
        List<String> rawNames =
            List.of("  An  ", " Bình ", " Chi");

        Function<String, String> normalize = String::trim;
        Function<String, Integer> measure = String::length;

        List<Integer> lengths = rawNames.stream()
            .map(normalize)
            .map(measure)
            .toList();

        System.out.println(lengths); // [2, 4, 3]
    }
}
```

`Stream.map` uses `Function<? super T, ? extends R>` to **transform each element** from the input type to the output type. Unlike JavaScript's `Array.map`, `Stream.map` is an **intermediate operation**: it normally sets up the pipeline, and a **terminal operation** such as `toList()` triggers evaluation.

Points to keep in mind:

- The result of `stream().map(...).toList()` is a new list according to Stream result semantics. `Stream.toList()` (Java 16+) returns an **unmodifiable** list via that list API.
- With an ordered source and order-preserving pipeline, `toList()` preserves the encounter order of elements; this does not mean the callback is guaranteed to execute sequentially if using a parallel stream.
- Do not mutate the Stream source or external state inside mapping functions. Pure and *stateless/non-interfering* transformations make programs easier to reason about, especially when pipelines are optimized.

### 12.2. `Optional.map` and `Optional.flatMap`

`Optional<T>` expresses the presence or absence of a value. `map` applies the function only when a value is present:

```java
import java.util.Optional;

class OptionalMapping {
    public static void main(String[] args) {
        Optional<String> maybeName = Optional.of("  An ");

        Optional<Integer> length = maybeName
            .map(String::trim)
            .map(String::length);

        System.out.println(length); // Optional[2]
    }
}
```

If the passed function **itself returns `Optional<U>`**, `map` will not replace the role of `flatMap`:

```java
import java.util.Optional;
import java.util.function.Function;

class OptionalFlatMapping {
    static Optional<Integer> parseAge(String text) {
        if (text == null || !text.matches("\\d+")) {
            return Optional.empty();
        }
        try {
            return Optional.of(Integer.parseInt(text));
        } catch (NumberFormatException error) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        Optional<String> input = Optional.of("25");
        Function<String, Optional<Integer>> parse =
            OptionalFlatMapping::parseAge;

        Optional<Optional<Integer>> nested = input.map(parse);
        Optional<Integer> flat = input.flatMap(parse);

        System.out.println(nested); // Optional[Optional[25]]
        System.out.println(flat);   // Optional[25]
    }
}
```

**Business note:** `Optional.empty()` in `parseAge` is used because the example defines the rule **"try to parse; if not possible, return no value."** In a form that needs to explain format errors or out-of-range numbers, a `Result<ParseError,Integer>` type or categorized exception would be more appropriate. Do not use `Optional.empty()` to **swallow every network or system error**.

With `Optional.map`, if the mapper returns `null`, Java treats it as an empty result per `Optional`'s contract; whereas `Optional.flatMap` requires the mapper to return a **non-null** `Optional`. Returning `null` from a callback easily loses information, so prefer valid values or explicitly typed errors.

## 13. `BiFunction` in Map and CompletableFuture

### 13.1. `Map.compute` Uses the Key and Current Value

`Map.compute` accepts a `BiFunction` to determine the new value based on the **key** and the **existing value**:

```java
import java.util.HashMap;
import java.util.Map;

class ComputeMap {
    public static void main(String[] args) {
        Map<String, Integer> visits = new HashMap<>();

        visits.compute(
            "functional",
            (key, previous) -> previous == null ? 1 : previous + 1
        );
        visits.compute(
            "functional",
            (key, previous) -> previous == null ? 1 : previous + 1
        );

        System.out.println(visits.get("functional")); // 2
    }
}
```

The callback receives `key` and `previous`. When there is no mapping yet or the mapping is `null` (if the `Map` type permits it), `previous` can be `null`. If the callback returns `null`, `Map.compute` may remove the mapping per its contract. Therefore, do not write `previous + 1` without a guard condition.

**This is an effectful operation:** `visits.compute(...)` **mutates the Map**. The callback itself can be a pure calculation, yet the `compute` call belongs to the state-management layer. Do not infer that it is concurrency-safe merely because it takes a `BiFunction`; `Map` implementations have different concurrency contracts. When using `ConcurrentHashMap`, read the atomicity contract of each method carefully and avoid placing non-repeatable external effects inside remapping functions that some concurrent update APIs may retry.

### 13.2. `Map.merge` Receives **Two Values**, Not the Key

```java
import java.util.HashMap;
import java.util.Map;

class MergeMap {
    public static void main(String[] args) {
        Map<String, Integer> counts = new HashMap<>();

        counts.merge("A", 1, Integer::sum);
        counts.merge("A", 1, Integer::sum);

        System.out.println(counts.get("A")); // 2
    }
}
```

In `merge(key, value, remappingFunction)`, the remapping function has the form **`(oldValue, suppliedValue) → newValue`**, not `(key, oldValue)` like `compute`. Both APIs use `BiFunction`, yet **the semantics of each parameter differ**; read the contract rather than looking only at the type name.

### 13.3. `CompletableFuture.thenApply` and `thenCombine`

`thenApply` takes a `Function` to transform the result when a stage completes:

```java
import java.util.concurrent.CompletableFuture;

class FutureApply {
    static CompletableFuture<Integer> lengthAsync(
        CompletableFuture<String> source
    ) {
        return source.thenApply(String::length);
    }
}
```

`thenCombine` coordinates **two stages** using a `BiFunction`:

```java
import java.util.concurrent.CompletableFuture;

class FutureCombine {
    static CompletableFuture<String> combine(
        CompletableFuture<String> nameFuture,
        CompletableFuture<Integer> scoreFuture
    ) {
        return nameFuture.thenCombine(
            scoreFuture,
            (name, score) -> name + ": " + score
        );
    }

    public static void main(String[] args) {
        var name = CompletableFuture.completedFuture("An");
        var score = CompletableFuture.completedFuture(95);

        System.out.println(combine(name, score).join()); // An: 95
    }
}
```

What `BiFunction` supplies is **the formula for combining two available values**, not a guarantee to spawn worker threads or run two CPU tasks in parallel. Overlap and scheduling depend on **how the two stages were created**, the executor, and the async/non-async method chosen. Standard `thenApply` and `thenCombine` operations do not automatically guarantee that the callback runs on a separate thread.

When a callback **itself returns an asynchronous stage**, `thenCompose` is typically needed instead of `thenApply` to avoid a `CompletableFuture<CompletableFuture<R>>` layer:

```java
import java.util.concurrent.CompletableFuture;

class FutureCompose {
    static CompletableFuture<String> lookupName(int id) {
        return CompletableFuture.completedFuture("user-" + id);
    }

    public static void main(String[] args) {
        CompletableFuture<Integer> id =
            CompletableFuture.completedFuture(42);

        CompletableFuture<String> name =
            id.thenCompose(FutureCompose::lookupName);

        System.out.println(name.join()); // user-42
    }
}
```

This connects to `map` and `flatMap` in functional programming: `thenApply` transforms a plain result; `thenCompose` chains a computation that returns an async context. Exceptional completion, cancellation, and resource management must be handled separately.

## 14. Practical Example: An Order Pricing Pipeline

Let us build an example **focused on input–output transformations**. The inputs are a list of line items and a known shipping fee. The output is the total amount in the smallest currency unit, using `long` and overflow checks.

**Preconditions:** input data has been validated at the boundary: `unitCents >= 0`, `quantity >= 0`, `shippingCents >= 0`, and all amounts share the same currency. Do not mix different currencies in the same addition. Using `Math.addExact` and `Math.multiplyExact` rejects operations exceeding `long` range, though they do not replace input validation.

### 14.1. Defining Immutable Data

```java
record OrderLine(String sku, long unitCents, int quantity) {}
record OrderTotal(long subtotalCents, long shippingCents, long totalCents) {}
```

These `record` types hold primitive and `String` components, making them easy to use as immutable data within the scope of the example. `record` classes do not automatically guarantee all arguments are valid; validation must still happen before calculation.

### 14.2. Using `Function` for Each Line and `BiFunction` to Combine Two Quantities

```java
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

record Line(String sku, long unitCents, int quantity) {}
record Total(long subtotalCents, long shippingCents, long totalCents) {}

class CheckoutExample {
    static final Function<Line, Long> LINE_TOTAL =
        line -> Math.multiplyExact(
            line.unitCents(),
            (long) line.quantity()
        );

    static final BiFunction<Long, Long, Long> ADD_SHIPPING =
        Math::addExact;

    static final BiFunction<Long, Long, Total> MAKE_TOTAL =
        (subtotal, shipping) -> new Total(
            subtotal,
            shipping,
            ADD_SHIPPING.apply(subtotal, shipping)
        );

    static Total quote(List<Line> lines, long shippingCents) {
        long subtotal = lines.stream()
            .map(LINE_TOTAL)
            .reduce(0L, Math::addExact);

        return MAKE_TOTAL.apply(subtotal, shippingCents);
    }

    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("BOOK-1", 1500L, 2),
            new Line("PEN-2", 250L, 3)
        );

        System.out.println(quote(lines, 500L));
        // Total[subtotalCents=3750, shippingCents=500, totalCents=4250]
    }
}
```

Data flow:

```text
List<Line>
    |
    v
Stream.map(LINE_TOTAL)       : Line -> Long
    |
    v
reduce(0, Math::addExact)    : Stream<Long> -> Long
    |
    | subtotal
    +---------------------+
                          |
shippingCents ------------+--> MAKE_TOTAL.apply(...) --> Total
                                 BiFunction<Long,Long,Total>
```

Each component has a clear responsibility:

- `LINE_TOTAL` converts a `Line` into a monetary amount.
- `reduce` aggregates the lines, with `0` as the identity element for integer addition.
- `ADD_SHIPPING` takes two monetary amounts and returns the sum.
- `MAKE_TOTAL` combines two quantities into a record result.

With valid inputs, this is a **pure computation core with no I/O**. It does not call databases, HTTP, or loggers. If a calculation overflows `long`, `Math.*Exact` throws `ArithmeticException`; in systems requiring typed errors, that exception can be converted to `Result<AmountError,Total>` at the computation boundary instead of letting a UI handler fail to understand the cause.

### 14.3. Testing Each Transformation Individually

```java
import java.util.List;

class CheckoutChecks {
    public static void main(String[] args) {
        long line = CheckoutExample.LINE_TOTAL.apply(
            new Line("X", 1200L, 3)
        );
        if (line != 3600L) {
            throw new AssertionError("Wrong line total");
        }

        Total emptyOrder = CheckoutExample.quote(List.of(), 500L);
        if (emptyOrder.totalCents() != 500L) {
            throw new AssertionError("Wrong empty order total");
        }
    }
}
```

This check assumes `Line`, `Total`, and `CheckoutExample` are in the same package or organized appropriately. In real projects, use a test framework and include cases for `null`, negative inputs, `long` overflow, discounts, taxes, and currency rules per business requirements.

## 15. `Function` Does Not Automatically Make a Callback Pure

A functional interface only states **what it takes and what it returns**. It does not prevent reading or mutating external state:

```java
import java.util.function.Function;

class ImpureFunction {
    static int factor = 2;

    static final Function<Integer, Integer> SCALE =
        value -> value * factor;

    public static void main(String[] args) {
        System.out.println(SCALE.apply(3)); // 6
        factor = 5;
        System.out.println(SCALE.apply(3)); // 15
    }
}
```

`SCALE` receives `3` both times yet returns different results because it reads the mutable field `factor`. It is not pure when considering only the public argument of `apply`.

Another example: a `Function` can still log while transforming:

```java
import java.util.function.Function;

Function<String, String> noisyTrim = value -> {
    System.out.println("Trimming: " + value);
    return value.trim();
};
```

In this case, changing composition or reordering a pipeline can change **the order of logs**. The mathematical laws of function composition apply most cleanly when transformation functions are **pure and deterministic**.

### 15.1. Separating Computation from Effects

```java
import java.util.function.Function;

class PureAndShell {
    static final Function<String, String> NORMALIZE = String::trim;

    static void process(String raw) {
        String normalized = NORMALIZE.apply(raw);
        // Side effect performed intentionally at the outer layer:
        System.out.println(normalized);
    }
}
```

`NORMALIZE` only transforms data; `process` orchestrates I/O. This is a small example of the **functional core / imperative shell** mindset.

### 15.2. Final / Effectively Final Does Not Mean Deep Immutability

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class MutableCapture {
    static void example() {
        List<String> history = new ArrayList<>();

        Function<String, String> save = value -> {
            history.add(value);
            return value;
        };

        save.apply("first");
        System.out.println(history); // [first]
    }
}
```

The local variable `history` is validly captured by the lambda because the reference itself is not reassigned. Yet the list is still mutated. A lambda permitted to capture **does not mean** the callback is side-effect-free or safe for parallel execution.

## 16. Common Pitfalls: Return Types, Nulls, Exceptions, and Order

### 16.1. Returning `void` Does Not Match `Function<T,R>`

```java
// Does not compile because println returns void:
// Function<String, String> print = System.out::println;

// Correct: Consumer<String>.
java.util.function.Consumer<String> print = System.out::println;
```

If the goal is solely to perform an action on data, `Consumer` expresses intent better than a `Function` returning a dummy `null`.

### 16.2. Function Returning an Incompatible Type

```java
import java.util.function.Function;

Function<String, Integer> length = String::length;

// Does not compile: apply returns Integer, not String.
// String value = length.apply("abc");

Integer value = length.apply("abc"); // 3
```

The output of the previous step must fit the input of the next step. Attempting to cast `(String) (Object) length.apply("abc")` does not turn an `Integer` into a `String` and will cause a `ClassCastException` at runtime.

### 16.3. Nulls Are Not Handled Automatically by `Function`

```java
Function<String, Integer> length = String::length;
// length.apply(null) -> NullPointerException.
```

If data may be missing, specify the policy clearly: reject `null` at the boundary, use `Optional` according to contract, or model errors explicitly. Do not assume `Function` turns `null` into a default value.

### 16.4. `Function.apply` Does Not Declare Checked Exceptions

For example, a method reading a file can throw `IOException`. You cannot pass a lambda calling that method directly to `Function<Path,String>` without handling the checked exception:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class CheckedExceptionExample {
    static Function<Path, String> reader() {
        return path -> {
            try {
                return Files.readString(path);
            } catch (IOException error) {
                throw new java.io.UncheckedIOException(error);
            }
        };
    }
}
```

The example converts checked `IOException` into unchecked `UncheckedIOException`, but that is **not** the only solution. If a read failure is an expected business branch, you can choose a `Result<ReadError,String>` return type. If converting to unchecked, the calling layer must still have an error-handling contract; do not `catch` and return an empty string for every read error.

### 16.5. Fusing Callbacks with Side Effects Can Change Effect Order

```java
import java.util.List;
import java.util.ArrayList;
import java.util.function.Function;

class EffectOrder {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        Function<Integer, Integer> f = x -> {
            events.add("f" + x);
            return x + 1;
        };
        Function<Integer, Integer> g = x -> {
            events.add("g" + x);
            return x * 2;
        };

        List<Integer> values = List.of(1, 2);
        values.stream().map(f).map(g).toList();
        System.out.println(events);
        // Example of a sequential pipeline: [f1, g2, f2, g3].
    }
}
```

Streams are free to optimize traversal under their contract; especially with parallel streams or operations that only care about results, do not rely on callback side effects to prove execution order. With `Stream.toList()` and an ordered source as above, the sequential example illustrates per-element interleaving rather than a safe rule for business logging. If effects must occur in order, use a mechanism with an explicit contract such as a loop or sequential orchestration.

## 17. Composition Laws and Their Limits

For **pure** functions with compatible types:

\[
(h\circ g)\circ f = h\circ(g\circ f).
\]

This allows organizing a long pipeline into smaller sub-functions. Example:

```java
import java.util.function.Function;

class CompositionLaws {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;
        Function<Integer, Boolean> longEnough = x -> x >= 3;

        Function<String, Boolean> first =
            trim.andThen(length).andThen(longEnough);

        Function<String, Boolean> second =
            longEnough.compose(length.compose(trim));

        System.out.println(first.apply("  ABC  "));  // true
        System.out.println(second.apply("  ABC  ")); // true
    }
}
```

Questions to check when refactoring:

1. **Do input and output have the same meaning?** Both pipelines must accept the same domain and return equivalent results.
2. **Is call order preserved?** `compose` and `andThen` place functions before/after differently if misused.
3. **Are there external effects?** Logging, state updates, and I/O can mean "same final value" does not equate to identical overall behavior.
4. **Are there exceptions, nulls, or invalid data elements?** Equivalence laws only apply within the defined semantics for the relevant execution paths.

### Do Not Confuse Function Composition with Monad

`Function` represents a mapping `A → B`. `map`/Functor lets you map a function over a contextual value; `flatMap`/Monad chains computations returning a **context**; `BiFunction` and `liftA2` can express combining multiple pieces of data. However, **merely declaring `Function` or `BiFunction` does not turn the whole application into a Functor/Applicative/Monad**. Those algebraic concepts also require specific structures and laws.

## 18. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`Function` is always a pure function." | It only defines the `apply` signature; callbacks can still have side effects. |
| "`BiFunction` takes two values of the same type." | Input types `T` and `U` can differ. `BinaryOperator<T>` is the same-type specialization. |
| "`compose` and `andThen` always write functions in the same order." | `f.andThen(g)` equals `g.compose(f)`, not `f.compose(g)`. |
| "`BiFunction` also has a default `compose`." | Standard Java `BiFunction` only provides `andThen`; input preprocessing needs a helper or lambda. |
| "`Function.identity()` is the `0` of addition." | It is the **identity function**, not the identity element of an arbitrary binary operation. |
| "Method references make functions faster than lambdas." | There is no such performance guarantee; choose for clarity and measure when needed. |
| "Using generics with `Integer` avoids boxing." | Generics use reference types; primitive specializations can reduce boxing in some pipelines. |
| "`Stream.map` executes immediately when called." | It is an intermediate Stream operation, typically evaluated when a terminal operation runs. |
| "`Optional.map` handles all errors automatically." | It only handles absence; callbacks can still throw exceptions. |
| "`BiFunction` in `Map.compute` is pure and does not modify the Map." | The callback can be pure, yet `compute` itself updates the Map. |
| "`CompletableFuture.thenCombine` guarantees parallel CPU execution." | It combines stage results; scheduling depends on stages, executors, and runtime. |
| "`final` on a reference makes the object immutable." | `final`/effectively final does not prevent mutating the referenced object. |
| "Currying and partial application are the same operation." | Currying changes function shape; partial application fixes some arguments. |

## 19. Practice Exercises

### Exercise 1 — Reading Signatures

Given:

```java
Function<String, Integer> f = String::length;
BiFunction<String, Integer, String> g =
    (text, count) -> text.repeat(count);
```

Identify input types, output types, and results:

```java
f.apply("Java");
g.apply("FP", 3);
```

**Answer:** `f` has type `String → Integer`, returning `4`. `g` takes `String` and `Integer`, returning `String` `"FPFPFP"`. Ensure `count` is non-negative and the repeat count fits resource limits in real applications.

### Exercise 2 — Choosing the Right Order for `compose`

Given:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;
```

Write two ways to create a function calculating length after trimming.

**Answer:**

```java
Function<String, Integer> a = trim.andThen(length);
Function<String, Integer> b = length.compose(trim);
```

Both run `trim` first, then `length`.

### Exercise 3 — Finding the Type Error

Which snippet fails to compile?

```java
Function<String, Integer> parse = Integer::parseInt;
Function<String, String> trim = String::trim;

// A:
Function<String, Integer> valid = trim.andThen(parse);

// B:
// Function<String, Integer> wrong = parse.andThen(trim);
```

**Answer:** B fails to compile: `parse` returns `Integer`, while `trim` expects `String`. Reverse the order as in A or define an appropriate `Integer → String` conversion.

### Exercise 4 — `BiFunction.andThen`

Given `BiFunction<Integer,Integer,Integer> multiply = (a,b) -> a*b;`, create a `BiFunction<Integer,Integer,String>` returning `"Result: 12"` for inputs `3` and `4`.

**Answer:**

```java
BiFunction<Integer, Integer, Integer> multiply = (a, b) -> a * b;
BiFunction<Integer, Integer, String> labelled =
    multiply.andThen(value -> "Result: " + value);

System.out.println(labelled.apply(3, 4)); // Result: 12
```

### Exercise 5 — Partial Application

Write a `Function<Integer,Integer>` computing `price * 3` from a `BiFunction<Integer,Integer,Integer> multiply` by fixing the second argument.

**Suggested answer:** use `bindSecond(multiply, 3)` as in section 6, or write directly `price -> multiply.apply(price, 3)`. The direct form is shorter for single use; a helper helps when repeating the function-creation pattern.

### Exercise 6 — Detecting Side Effects

```java
List<String> log = new ArrayList<>();
Function<String, String> normalize = text -> {
    log.add(text);
    return text.trim();
};
```

Is this a pure function? How do you separate the processing?

**Answer:** No, because `log.add` mutates a list shared via closure. You can define `Function<String,String> normalize = String::trim;` and log in the orchestration layer when I/O is genuinely needed.

### Exercise 7 — Choosing Interfaces

Choose the appropriate functional interface:

1. Create a `User` value with no arguments.
2. Check `isActive(user)` returning boolean.
3. Log `user`.
4. Combine two integers into an integer.
5. Convert `Order` to `OrderView`.
6. Compare `(user, permission)` returning boolean.

**Answer:** (1) `Supplier<User>`; (2) `Predicate<User>`; (3) `Consumer<User>`; (4) `BinaryOperator<Integer>` or `IntBinaryOperator`; (5) `Function<Order,OrderView>`; (6) `BiPredicate<User,Permission>`.

### Exercise 8 — `Map.compute` vs `merge`

Why do `visits.compute("A", (key, old) -> ...)` and `visits.merge("A", 1, (old, next) -> ...)` not interpret the two callback arguments the same way?

**Answer:** `compute` passes **the key and current value**; `merge` passes **the old value and the newly supplied value**. Both use `BiFunction`, yet their parameter contracts differ. Read the API signature rather than inferring from shape alone.

### Exercise 9 — `Optional.map` vs `flatMap`

Given `Function<String,Optional<Integer>> parse` and `Optional<String> input`. Compare the types of `input.map(parse)` and `input.flatMap(parse)`.

**Answer:** `map` yields `Optional<Optional<Integer>>`; `flatMap` yields `Optional<Integer>`. Since the next step already returns an Optional, use `flatMap` to keep only a single layer.

### Exercise 10 — Notes on Performance and Correctness

A pricing function uses `Function<Integer,Integer>` with multiplication. Should it be changed to `IntUnaryOperator`?

**Suggested answer:** Consider it if the pipeline processes many integers and boxing is a significant cost; measure on realistic workloads. More importantly, check for **overflow**, pricing contracts, and whether `long`/`BigDecimal` should be used instead. Changing the functional interface does not fix business or arithmetic bugs.

## 20. Checklist When Designing Input–Output Transformations

1. **Count inputs and determine output type.** One input → `Function`; two inputs → `BiFunction`; same type can use `UnaryOperator`/`BinaryOperator`.
2. **Distinguish transformations from effectful tasks.** If only logging or saving data, `Consumer` or an explicit I/O port may fit better.
3. **Name by domain.** `normalizeName` or `calculateLineTotal` is clearer than `f` in complex pipelines.
4. **Be explicit about composition direction.** `f.andThen(g)` runs `f` then `g`; `g.compose(f)` does the same. Do not mix up the order.
5. **Check connecting types between steps.** The output of a step must match the input of the next; extract intermediate variables if generics get hard to read.
6. **Choose method references when they clarify intent.** For multi-step logic, an explicit lambda is often easier to inspect.
7. **Need to fix an argument upfront?** Use partial application or currying if it truly aids reuse; not every `BiFunction` must be curried.
8. **Can inputs be null or invalid?** `Function` does not protect against `NullPointerException` or checked/unchecked exceptions; validate at appropriate boundaries.
9. **Is the callback pure?** Reading mutable variables, mutating lists, logging, or doing I/O affects refactorability under composition laws.
10. **Is there primitive boxing or overflow?** Use specializations when backed by measurements; use arithmetic types suited to the value domain.
11. **Do library interfaces have specific contracts?** `Stream.map`, `Optional.map`, `Map.compute`, and `CompletableFuture.thenCombine` all use functional interfaces yet have different effect semantics and execution timing.
12. **Are key branches tested?** Success, empty data, invalid inputs, overflow, infrastructure failures, and type-incompatible composition cases.

**Conclusion:** `Function<T,R>` and `BiFunction<T,U,R>` turn **input → output** rules into values that can be passed and composed. `compose`, `andThen`, `identity`, currying, and partial application help organize transformations into readable, reusable programs. Yet **functional interface types do not automatically guarantee purity, immutability, concurrency safety, or error handling**. To apply functional style effectively in Java, use these types to clarify data and transformation order while keeping side effects at controlled, tested boundaries.
