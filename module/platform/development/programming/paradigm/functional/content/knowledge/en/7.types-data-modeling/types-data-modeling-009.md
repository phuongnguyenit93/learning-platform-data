# Parametric Polymorphism and Generic Functions

Suppose we write three functions expressing the same idea:

```java
static String firstString(java.util.List<String> values) {
    return values.get(0);
}

static Integer firstInteger(java.util.List<Integer> values) {
    return values.get(0);
}

static Order firstOrder(java.util.List<Order> values) {
    return values.get(0);
}
```

The three functions differ only in **element type**, while their element-selection logic is completely identical. Duplicating the logic per type breeds copy-paste bugs, complicates fixes, and makes APIs awkward to compose. We can state the contract more precisely: "For **any element type** `T`, if the list has at least one element, I return a value of that exact type `T`."

```java
static <T> T first(java.util.List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException(
            "Expected non-empty list"
        );
    }
    return values.get(0);
}
```

This is a **generic function** built on **parametric polymorphism**: the algorithm's structure remains fixed while the type `T` is chosen at the **call site**. Crucially, `<T> T first(List<T>)` guarantees **the return type stays tied to the input type**; it does not collapse into an arbitrary `Object` forcing callers to cast.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. It supports functional thinking: pure functions, immutable data, higher-order transformations, composition, recursion, lazy evaluation, and type-guided reasoning. It also explains how abstractions like `map`, `filter`, `fold`, `Optional`, Functor, and Monad operate uniformly across many value types without duplicating algorithms.

The primary examples use **Java 17**, alongside comparisons with **TypeScript** and functional notation such as **Haskell** where helpful. Unless noted otherwise, small snippets assume placement inside an enclosing class/method with standard imports; standalone programs name their source files explicitly. Examples that intentionally **fail to compile** to demonstrate type-system boundaries are clearly marked.

## Learning Objectives

After completing this lesson, you will be able to:

1. Define **parametric polymorphism** and distinguish it from **subtype polymorphism** and **ad-hoc polymorphism/overloading**.
2. Read and write **Java generic function signatures** like `static <T> T first(List<T>)` and explain the role of `T`.
3. Distinguish **generic method** declarations from **generic class/interface/record** declarations.
4. Explain how compilers perform **type inference** when calling generic functions or passing method references/lambdas into `Stream`s.
5. Understand how **input and output types stay connected** via shared type parameters instead of losing type precision to `Object`.
6. Apply `Function<A,B>`, `Predicate<T>`, `BiFunction<A,B,R>`, and `compose` in generic higher-order functions.
7. Distinguish truly **type-agnostic** generic functions from **bounded generics** like `<T extends Comparable<? super T>>`.
8. Read and use **wildcards** `? extends T` and `? super T` following PECS, and recognize when a **named type parameter** is needed instead.
9. Identify Java `List<T>` **invariance** and its impact on API design.
10. Explain **parametricity** and intuitive "free theorems", along with practical exceptions in Java such as `null`, exceptions, reflection, side effects, and equality.
11. Contrast **Java type erasure** with runtime representations, and identify unchecked casts, raw types, and heap pollution.
12. Use generic value objects, `Optional<T>`, and typed success/error result types safely.
13. Explain why Java lacks direct **higher-kinded type parameters** like `F<_>` and the resulting trade-offs for Functor/Monad.
14. Design, test, and choose abstractions that are both general and readable without overusing generics.

## 1. "Polymorphism" Covers Different Mechanisms

*Polymorphism* means one interface applies across multiple type situations. However, its common forms **work very differently**:

| Form | Primary mechanism | Java example | Design question |
| --- | --- | --- | --- |
| **Parametric polymorphism** | Write one algorithm parameterized by type variable `T` | `<T> List<T> copy(List<T>)` | Is the algorithm independent of the element type? |
| **Subtype polymorphism** | Use subtype instances through a base type/interface | `Shape shape = new Circle()` | Which behavior dispatches dynamically per runtime object? |
| **Ad-hoc polymorphism** | Select distinct implementations per type / overloading | `print(int)`, `print(String)` | Are there separate per-type implementations? |

### 1.1. Parametric polymorphism: same logic for any `T`

```java
import java.util.List;

static <T> boolean isEmpty(List<T> values) {
    return values.isEmpty();
}

boolean a = isEmpty(List.of("A", "B"));
boolean b = isEmpty(List.of(1, 2, 3));
```

`isEmpty` does not care whether `T` is `String` or `Integer`. It relies solely on `List.isEmpty()` guaranteed by the `List<T>` contract.

### 1.2. Subtype polymorphism: behavior varies by implementation

```java
interface Shape {
    double area();
}

record Square(double side) implements Shape {
    @Override
    public double area() {
        return side * side;
    }
}

record Circle(double radius) implements Shape {
    @Override
    public double area() {
        return Math.PI * radius * radius;
    }
}

static double area(Shape shape) {
    return shape.area();
}
```

`area` accepts a `Shape` and invokes each subtype's **polymorphic behavior**. It does not need a generic method parameter, and each `area()` implementation differs.

### 1.3. Overloading is not generics

```java
static String describe(int x) {
    return "number=" + x;
}

static String describe(String x) {
    return "text=" + x;
}
```

These two methods supply **distinct implementations** chosen by overload resolution. Do not treat that as equivalent to `<T> describe(T)` if the core logic depends heavily on which concrete type `T` is.

### 1.4. Combining mechanisms is completely normal

```java
import java.util.List;

static <T extends Shape> double sumAreas(List<T> shapes) {
    return shapes.stream()
        .mapToDouble(Shape::area)
        .sum();
}
```

`sumAreas` is generic over subtype `T` while calling `Shape.area()` dynamically dispatched per implementation. **Having `<T>` does not mean total ignorance of type behavior**: the bound `extends Shape` grants access to the `Shape` interface.

## 2. Syntax and Scope of Type Parameters in Java

A generic method generally follows this layout:

```java
static <T> T identity(T value) {
    return value;
}
```

Reading left to right:

1. `static`: static modifier (optional; instance methods can be generic too).
2. `<T>` **before the return type**: declares type variable `T` for the method.
3. `T` right before method name: return type.
4. `T value`: parameter type sharing the **same type variable**.

Because `T` appears in both input and output, the compiler links them:

```java
String s = identity("hello"); // T inferred as String.
Integer n = identity(42);     // T inferred as Integer.
```

### 2.1. Difference between `<T> T identity(T)` and `Object identity(Object)`

```java
static Object weakIdentity(Object value) {
    return value;
}

static <T> T strongIdentity(T value) {
    return value;
}
```

`weakIdentity("A")` returns static type `Object`, forcing a cast to assign to `String`; `strongIdentity("A")` preserves `String -> String` so the compiler infers it cleanly. `Object` is not "more generic" merely because it sits at the top of the class hierarchy.

### 2.2. Declare `<T>` in the right place

```java
// Valid:
static <T> T echo(T value) {
    return value;
}

// Invalid unless T is declared in an enclosing scope:
// static T echo(T value) { return value; }
```

`T` is not a built-in concrete type like `String`; it is a **type variable** that must be declared.

### 2.3. Multiple type parameters

```java
import java.util.Map;

static <K, V> Map.Entry<K, V> entry(K key, V value) {
    return Map.entry(key, value);
}

var e = entry("score", 42);
// Map.Entry<String, Integer>, inferred from arguments.
```

`K` and `V` vary independently. When two arguments must share the same type, **reuse `T`**; when they play distinct roles, using `K,V` or `A,B` sharpens the contract.

### 2.4. Avoid naming everything `T`

Common conventions:

- `T`: an arbitrary value type.
- `E`: collection element type.
- `K`, `V`: Map key and value types.
- `A`, `B`, `R`: function input/output types.

These single letters are **conventions**, not keywords. In APIs with several type variables, descriptive names are equally valid:

```java
static <Input, Output> java.util.List<Output> transform(
    java.util.List<Input> values,
    java.util.function.Function<? super Input, ? extends Output> fn
) {
    return values.stream().map(fn).toList();
}
```

### 2.5. Generic methods vs. generic classes

```java
record Box<T>(T value) {}

final class Utilities {
    static <T> T first(java.util.List<T> input) {
        return input.get(0);
    }
}
```

- `Box<T>` declares `T` at the **type level**, shared across instance components and methods.
- `Utilities.first` declares `T` at the **method level**, allowing each call to infer its own type.

A `static` method inside a generic class **cannot use the class's instance type parameter directly** unless it declares its own method type parameter:

```java
class Container<T> {
    // Invalid:
    // static T give(T value) { return value; }

    // Valid: U belongs to the static method.
    static <U> U give(U value) {
        return value;
    }
}
```

## 3. Java Generic Methods Instantiate Type Arguments Per Call

```java
import java.util.List;

static <T> T last(List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("Empty list");
    }
    return values.get(values.size() - 1);
}

String a = last(List.of("red", "blue"));
Integer b = last(List.of(1, 2, 3));
```

This is a single method declaration. We did not have to hand-write `lastString`, `lastInteger`, and every other variant.

### 3.1. Compiler infers types from arguments

In `last(List.of("red","blue"))`, the argument exposes `String` elements, so `T` resolves to `String`. With `List<Integer>`, `T` resolves to `Integer`.

Do not think of this as "the runtime compiles a separate method specialization per type" like C++ templates. Standard Java generics run via **type erasure** (covered in Section 12).

### 3.2. Supplying explicit type witnesses

```java
String name = Utilities.<String>first(
    List.of("An", "Bình")
);
```

`Utilities.<String>first(...)` passes `String` directly as a type witness to the generic method. Normally inference handles this automatically, yet explicit witnesses help when inference fails or arguments carry too little type context.

### 3.3. Empty `List.of()` can rely on target typing

```java
import java.util.List;

List<String> strings = List.of();
List<Integer> numbers = List.of();
```

A zero-arg factory like `List.of()` provides no values to infer from; the compiler uses the **target type** (assignment context) to infer the intended element type. Without a target type, it may fall back to a wide type such as `Object`.

### 3.4. Generic types cannot take primitives directly as type arguments

```java
// Invalid:
// List<int> numbers;

// Valid:
List<Integer> numbers = List.of(1, 2, 3);
```

`List<Integer>` holds references to boxed `Integer` wrappers; boxing/unboxing overhead can occur. For heavy numeric pipelines, Java offers `IntStream`, `LongStream`, and primitive functional interfaces, though they are distinct from `List<int>`.

### 3.5. Generic signatures do not guarantee total functions

`first(List<T>)` works across many types `T` yet **is undefined on empty lists** if implemented with an exception. Parametric polymorphism governs **types**; it does not prove an algorithm handles all valid **values** of those types without error.

To make the API total over empty lists, return `Optional<T>`:

```java
import java.util.List;
import java.util.Optional;

static <T> Optional<T> firstOrEmpty(List<T> values) {
    return values.isEmpty()
        ? Optional.empty()
        : Optional.of(values.get(0));
}
```

`Optional.of` forbids `null`. If collections may contain `null` elements, clarify **how absence differs from a null element** before choosing `Optional<T>` as your contract.

## 4. Type Parameters Are Not Always Useful

Compare two ways to accept anything:

```java
static void printAny(Object value) {
    System.out.println(value);
}

static <T> void printGeneric(T value) {
    System.out.println(value);
}
```

If `T` appears **only once in parameters** and links to neither another parameter nor the return type, making the method generic **adds no type-level benefit**. `printAny(Object)` is plenty for a standard logging helper.

Similarly:

```java
static <T> int length(java.util.List<T> input) {
    return input.size();
}
```

When element type `T` is unused, a wildcard expresses intent directly:

```java
static int length(java.util.List<?> input) {
    return input.size();
}
```

### 4.1. When do you need a named type parameter?

Use `<T>` when **linking two or more positions**:

```java
static <T> T choose(
    boolean condition,
    T whenTrue,
    T whenFalse
) {
    return condition ? whenTrue : whenFalse;
}
```

`T` ties both branch inputs to the return type. Note that Java may infer a **common supertype** for two differently typed arguments; this signature does not force identical runtime classes.

### 4.2. Wildcards say "I don't need to name the element type"

```java
import java.util.List;

static int count(List<?> values) {
    return values.size();
}
```

`List<?>` represents a List of **some unknown element type**. You can inspect `size()` or read elements as `Object`, but you cannot add arbitrary non-null elements since the concrete element type is unknown.

### 4.3. Generic type parameters do not make runtime casts safe

```java
// Anti-pattern:
// @SuppressWarnings("unchecked")
// static <T> T unsafe(Object value) {
//     return (T) value;
// }
```

This method merely **pretends** to enforce an input-output type link. The `(T)` cast cannot be checked properly at that site due to type erasure, triggering `ClassCastException` far downstream at usage sites. True type-safe generality comes from **type-preserving algorithm structure**, not unchecked casts.

## 5. What Can a Generic Function Tell Us From `T`?

In an idealized parametric type system, a function:

\[
f : \forall T.\; T \to T
\]

must operate **without inspecting the internals of `T`**. If it is completely pure, total, and incapable of conjuring a `T` "out of thin air", this constraint yields a strong deduction: given an arbitrary `T`, its only general behavior is **returning that same value**.

### 5.1. The `identity` example

```java
import java.util.function.Function;

static <T> T identity(T value) {
    return value;
}

static <T> Function<T, T> identityFunction() {
    return Function.identity();
}
```

These illustrate genuine **parametric behavior**: the function never asks whether `value` is a `String`, `List`, or `Order`; it simply passes `T` through.

### 5.2. Yet Java permits "escape hatches" from pure reasoning

```java
static <T> T alwaysNull(T value) {
    return null;
}

static <T> T fail(T value) {
    throw new IllegalStateException("No result");
}
```

Both compile in Java despite not behaving like `identity`. Therefore, never claim "simply seeing `<T> T f(T)` in Java proves `f` returns its input".

Java also permits side effects, `equals`, reflection, `instanceof`, casting, and mutable state, so **free theorems** must always be stated **with explicit assumptions**.

### 5.3. Why does this still matter for API design?

A generic signature linking inputs and outputs **narrows what a function can plausibly do** before you even read its body. For instance:

```java
static <A, B> java.util.List<B> map(
    java.util.List<A> source,
    java.util.function.Function<? super A, ? extends B> f
) {
    return source.stream().map(f).toList();
}
```

cannot assume `A` or `B` supports addition, comparison, serialization, or arithmetic. To use such operations, the implementation needs **explicit bounds/interfaces** or caller-supplied callbacks.

### 5.4. Parametricity does not equal "bug-free code"

Even a clean generic signature can still:

- Throw on empty inputs.
- Return `null` when absent.
- Mutate a mutable structure passed in.
- Read global state to alter outputs.
- Abuse reflection or unchecked casts.

Signatures constrain callers and implementations before runtime, while non-null contracts, immutability, exception behavior, purity, thread safety, and performance **never come free from `<T>` alone**.

## 6. An Intuitive "Free Theorem": `map` and Identity

In the mathematical model of lists and pure mapping:

\[
\operatorname{map}(\mathrm{id}, xs)=xs
\]

as a **sequence of values**, because applying the identity function to each element changes no value.

```java
import java.util.List;
import java.util.function.Function;

List<String> original = List.of("An", "Bình");

List<String> mapped = original.stream()
    .map(Function.identity())
    .toList();

System.out.println(mapped.equals(original)); // true
```

Read this precisely:

1. Both lists hold **identical elements in the same order** per `List.equals`.
2. There is no guarantee of **identical object reference** (`mapped == original`).
3. `Stream.toList()` returns an unmodifiable list; if the input was mutable, **mutability contracts differ** despite equal current contents.
4. If elements are mutable objects, `map(identity)` **does not deep-copy** them.

Thus the algebraic law `map(id, xs) = xs` translates into **the right notion of equivalence** in Java: sequence value equality, **not** reference identity or identical mutability behavior.

### 6.1. Map composition law

Given pure, total functions `f:A->B` and `g:B->C`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

```java
import java.util.List;
import java.util.function.Function;

Function<String, Integer> length = String::length;
Function<Integer, Integer> doubleIt = x -> x * 2;

List<String> source = List.of("a", "java", "fp");

List<Integer> separate = source.stream()
    .map(length)
    .map(doubleIt)
    .toList();

List<Integer> composed = source.stream()
    .map(length.andThen(doubleIt))
    .toList();

System.out.println(separate.equals(composed)); // true
```

If `f` or `g` reads clocks, increments counters, or fails based on call counts, full **observable behavioral equivalence** requires further assumptions. In `Stream`, certain terminal operations (like `count`) may even skip unnecessary `map` steps.

### 6.2. "Free theorems" follow from type relationships, not method names

Calling a generic method `map` does not make a type a Functor. A Functor requires **identity and composition preservation laws** within a well-defined semantic model. Types and signatures provide the **capability** to express the abstraction; laws must be established and verified by contract.

### 6.3. State the limits of parametricity intuition explicitly

In purer typed functional languages, free theorems follow tightly from types alone. In Java, any `<T>` can still invoke `Object.toString()`, `getClass()`, `equals()`, reflection, or casts. Never treat mathematical theorems as **automatic Java compiler guarantees** without stating preconditions.

## 7. Generic Functions in Higher-Order Functional Programming

Java uses functional interfaces to pass behavior as values. Generics keep **input types, callback types, and output types** aligned.

### 7.1. `map`: transforming `A` into `B`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

static <A, B> List<B> mapList(
    List<? extends A> values,
    Function<? super A, ? extends B> mapper
) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(mapper, "mapper");
    List<B> result = new ArrayList<>(values.size());
    for (A value : values) {
        result.add(mapper.apply(value));
    }
    return List.copyOf(result);
}
```

This method:

- Accepts a source whose elements are compatible with `A`.
- Accepts a mapper handling `A` (or a supertype) and returning `B` (or a subtype).
- Returns `List<B>` matching the transformed element type.
- Uses an **internal** mutable buffer, then freezes the result via `List.copyOf`.

**Crucial caveat:** `List.copyOf` rejects `null` elements. If `mapper` may return `null` and the contract requires keeping nulls, this implementation **violates that requirement** even though its generic signature looks right. Define null policies explicitly rather than assuming every mapper returns non-null.

### 7.2. `filter`: preserving element type `T`

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> values,
    Predicate<? super T> predicate
) {
    return values.stream()
        .filter(predicate)
        .toList();
}
```

`select` does not turn `T` into another type; it **keeps a subset of elements** satisfying `predicate`, so output remains `List<T>`. From its signature alone, you know it cannot produce `List<Integer>` from `List<String>` without another transformation step.

### 7.3. `fold`: accumulating a result type `R` distinct from `T`

```java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <T, R> R foldLeft(
    List<? extends T> values,
    R initial,
    BiFunction<? super R, ? super T, ? extends R> step
) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(step, "step");
    R accumulator = initial;
    for (T item : values) {
        accumulator = step.apply(accumulator, item);
    }
    return accumulator;
}
```

`R` is the accumulator state type; `T` is the element type. They **do not have to match**:

```java
int totalChars = foldLeft(
    List.of("a", "java", "fp"),
    0,
    (sum, text) -> sum + text.length()
);
System.out.println(totalChars); // 7
```

Generic folding factors **loop accumulation** out of callers while keeping step functions strictly typed. Note that this `foldLeft` is **sequential**. Never parallelize a reduction unless `step` satisfies associativity with an appropriate identity and combiner.

### 7.4. `zip`: multiple type parameters

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWith(
    List<A> left,
    List<B> right,
    BiFunction<? super A, ? super B, ? extends R> fn
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(fn, "fn");

    int n = Math.min(left.size(), right.size());
    List<R> result = new ArrayList<>(n);
    for (int i = 0; i < n; i++) {
        result.add(fn.apply(left.get(i), right.get(i)));
    }
    return List.copyOf(result);
}

List<String> labeled = zipWith(
    List.of("A", "B"),
    List.of(10, 20, 30),
    (name, score) -> name + "=" + score
);

System.out.println(labeled); // [A=10, B=20]
```

Truncating to the **shorter length** is a **design/API policy**, not something deduced from generics. If unequal lengths must fail, validate lengths and report an error explicitly. Again, if `fn` returns `null`, `List.copyOf` will throw.

### 7.5. Greater generality demands documenting what types leave unspecified

`zipWith`'s signature links `A`, `B`, and `R`, yet leaves unspecified:

- Behavior on mismatched lengths.
- Null-element handling.
- Encounter-order preservation.
- Exception propagation if callbacks throw.
- Structural copying of source elements.
- Parallelism eligibility.

Generics **do not replace behavioral contracts**. They form one powerful layer alongside them.

## 8. Generic Composition: Why Type Parameters Keep Pipelines Safe

Composing two functions:

\[
f:A\to B,\qquad g:B\to C
\]

yields:

\[
g\circ f:A\to C.
\]

In Java:

```java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C> Function<A, C> compose(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    return value -> second.apply(first.apply(value));
}
```

### 8.1. Changing types across pipeline stages

```java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Boolean> positive = n -> n > 0;

Function<String, Boolean> isPositiveInteger =
    compose(parse, positive);

System.out.println(isPositiveInteger.apply("12")); // true
System.out.println(isPositiveInteger.apply("-2")); // false
```

`String -> Integer` connects smoothly into `Integer -> Boolean`. Supplying `Function<LocalDate, Boolean>` as the second stage fails compilation because `Integer` cannot feed into `LocalDate` without an explicit conversion.

### 8.2. Built-in `Function.andThen` and `compose`

```java
Function<String, Boolean> viaJdk =
    parse.andThen(positive);

Function<String, Boolean> viaCompose =
    positive.compose(parse);
```

There is no need to reinvent helpers when `Function` already provides them. Writing `compose` here simply highlights **the A–B–C type chain**.

### 8.3. `? super` and `? extends` make composition helpers flexible

A `Function<Object, Integer>` can accept `String`; a `Function<Integer, StringBuilder>` returns a subtype of `CharSequence`. Wildcards accommodate **subtype-compatible functions** without demanding exact generic type invariance:

```java
Function<Object, Integer> lengthOfDescription =
    x -> x.toString().length();

Function<Number, String> show =
    n -> "length=" + n;

Function<String, String> result =
    compose(lengthOfDescription, show);

System.out.println(result.apply("java")); // length=4
```

Here `A` can be `String`, `B` is `Integer` (or compatible intermediate), and `C` is `String`; the compiler reconciles bounds across both callbacks and the target variable.

### 8.4. Type preservation fails once raw types enter

If code begins with a raw `Function` or unchecked casts, the compiler loses the static evidence needed to verify stage alignment. Never use raw types in generic pipelines.

## 9. Generic Records and Immutable Data Models

A generic type defines a **shared container shape** without fixing the concrete type of its payloads in advance.

```java
import java.util.Objects;

record Pair<A, B>(A first, B second) {
    Pair {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
    }
}

Pair<String, Integer> score = new Pair<>("An", 95);
Pair<Integer, Boolean> flag = new Pair<>(7, true);
```

`Pair<A,B>` is a **generic record**. The compiler guarantees `first()` has type `A` and `second()` has type `B`. With immutable components as shown here, `Pair` behaves cleanly as a **value object**.

### 9.1. Generic records do not freeze mutable nested payloads

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>(List.of("A"));
Pair<List<String>, Integer> value = new Pair<>(mutable, 1);

mutable.add("B");
System.out.println(value.first()); // [A, B]
```

Record fields are `final`, yet hold a **reference** to the mutable List; generics do not deep-copy values. For value immutability, snapshot in specialized constructors or store components that are **contractually immutable**.

### 9.2. Generic classes and mapping a wrapped value

```java
import java.util.Objects;
import java.util.function.Function;

record Box<T>(T value) {
    <R> Box<R> map(Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(mapper, "mapper");
        return new Box<>(mapper.apply(value));
    }
}

Box<String> name = new Box<>("An");
Box<Integer> size = name.map(String::length);
System.out.println(size.value()); // 2
```

`T` is declared on the **`Box` record**, while `R` is declared separately on **`map`**, because mapping can transform the contained type from `T` to `R`.

### 9.3. Transforming values inside a container without hardcoding `T`

```java
Box<Integer> number = new Box<>(10);

Box<String> described = number
    .map(n -> n + 5)
    .map(n -> "value=" + n);

System.out.println(described.value()); // value=15
```

At every stage, `map`'s return type tracks the mapper's return type. This is the synergy of **generic data models paired with higher-order functions**.

## 10. Type Bounds: What Can a Generic Function Assume?

An unbounded `<T>` knows nothing about addition, ordering, or concrete fields on `T`. When an algorithm requires a **shared capability** backed by an interface, add a **type bound**.

### 10.1. `<T extends Comparable<? super T>>`

```java
import java.util.List;
import java.util.NoSuchElementException;

static <T extends Comparable<? super T>> T maximum(
    List<T> values
) {
    if (values.isEmpty()) {
        throw new NoSuchElementException("Empty list");
    }

    T best = values.get(0);
    for (int i = 1; i < values.size(); i++) {
        T next = values.get(i);
        if (next.compareTo(best) > 0) {
            best = next;
        }
    }
    return best;
}
```

Here:

- `T extends Comparable<? super T>` permits calling `compareTo` against another `T`.
- `? super T` also supports types whose `Comparable` implementation lives on a **supertype**, rather than forcing strictly `Comparable<T>`.
- The method remains generic across **comparable types**, while excluding types without comparison semantics.

```java
String maxWord = maximum(List.of("Java", "Kotlin", "Scala"));
Integer maxNumber = maximum(List.of(4, 9, 2));

System.out.println(maxWord);   // Scala (String lexicographical order)
System.out.println(maxNumber); // 9
```

### 10.2. Bounds do not prove semantic correctness

`Comparable` guarantees a `compareTo` method exists, yet an implementation can be inconsistent or have side effects. If `compareTo` violates transitivity or contracts, `maximum` produces unpredictable results.

Separate three concerns:

- **Type validity:** compiler permits calling `compareTo`.
- **Ordering axioms:** consistency, transitivity, and null policy.
- **Tie-breaking rule:** when elements compare equal, should the first or last one win?

The method above preserves the **first** maximal element because `best` updates only when `compareTo > 0`, not `>= 0`.

### 10.3. Generic functions bounded by domain interfaces

```java
interface Identified {
    String id();
}

record Customer(String id, String name)
    implements Identified {}

record Invoice(String id, long totalCents)
    implements Identified {}

static <T extends Identified> java.util.List<String> ids(
    java.util.List<T> values
) {
    return values.stream()
        .map(Identified::id)
        .toList();
}
```

`ids` works with `Customer`, `Invoice`, and any subtype of `Identified`, while rejecting `List<Integer>` because `Integer` does not satisfy `Identified`.

### 10.4. Multiple bounds

```java
interface HasCode {
    String code();
}

interface Auditable {
    String auditTag();
}

static <T extends HasCode & Auditable> String describe(T value) {
    return value.code() + "@" + value.auditTag();
}
```

`T extends A & B` requires `T` to implement **both interfaces**. If a concrete class bound is present, it must appear **first** before interfaces. Bounds constrain required capabilities rather than introducing multiple implementation inheritance.

### 10.5. Sometimes passing a callback beats requiring a bound

If you only need a sortable key, this API:

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.Function;

static <T, K extends Comparable<? super K>> T maximumBy(
    List<T> values,
    Function<? super T, ? extends K> key
) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("Empty");
    }

    T best = values.get(0);
    K bestKey = key.apply(best);
    for (int i = 1; i < values.size(); i++) {
        T candidate = values.get(i);
        K candidateKey = key.apply(candidate);
        if (candidateKey.compareTo(bestKey) > 0) {
            best = candidate;
            bestKey = candidateKey;
        }
    }
    return best;
}
```

compares any `T`—even one not implementing `Comparable`—as long as the caller supplies a **comparable key extractor**. Example:

```java
record Product(String name, long priceCents) {}

Product maxPrice = maximumBy(
    List.of(
        new Product("A", 100),
        new Product("B", 250)
    ),
    Product::priceCents
);

System.out.println(maxPrice.name()); // B
```

The method remains unbounded on `T`, bounding only `K`. Document key nullability explicitly: if `key` returns `null`, `compareTo` throws `NullPointerException`. Accepting a `Comparator` directly can be even more flexible when custom null ordering or composite keys are needed.

### 10.6. `Comparable<? super T>` is not container variance

`? super T` inside the bound expresses subtype compatibility for `Comparable`'s argument. It does not mean `List<Integer>` can be passed wherever `List<Number>` is expected. Container invariance and wildcards are covered next.

## 11. Java Generic Invariance and Wildcards

Many beginners mistakenly assume:

> Because `Integer extends Number`, `List<Integer>` must be a subtype of `List<Number>`.

That is **false** in Java. Parameterized types such as `List<T>` are **invariant** in their type arguments by default.

### 11.1. Why can't `List<Integer>` act as `List<Number>`?

Suppose Java permitted it:

```java
// Code that intentionally FAILS to compile:
//
// List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers;
// numbers.add(3.14); // Double is valid in List<Number>.
// Integer x = integers.get(0); // Broken assumption!
```

If `numbers` aliased `integers`, adding a `Double` would corrupt `List<Integer>`. Invariance prevents that runtime failure.

### 11.2. Covariant reads: `? extends T`

```java
import java.util.List;

static double sumNumbers(List<? extends Number> values) {
    double sum = 0.0;
    for (Number value : values) {
        sum += value.doubleValue();
    }
    return sum;
}

double a = sumNumbers(List.of(1, 2, 3));
double b = sumNumbers(List.of(1.5, 2.5));
```

`List<? extends Number>` means "a List of **some concrete subtype** of `Number`". You can safely **read** elements as `Number`, while `add(new Double(...))` is forbidden because the underlying list could be `List<Integer>`.

### 11.3. Contravariant writes: `? super T`

```java
import java.util.ArrayList;
import java.util.List;

static void addIntegers(List<? super Integer> target) {
    target.add(1);
    target.add(2);
}

List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addIntegers(numbers);
addIntegers(objects);
```

`List<? super Integer>` holds **Integer or a supertype** such as `Number` or `Object`. You can safely **insert `Integer`s**, whereas reading elements only guarantees `Object`—you do not know whether the actual target is `List<Integer>` or `List<Object>`.

### 11.4. The PECS rule

**Producer Extends, Consumer Super**:

- If a generic parameter **produces** `T` values for you to read, consider `? extends T`.
- If a generic parameter **consumes** `T` values that you supply, consider `? super T`.

```java
import java.util.List;

static <T> void copyInto(
    List<? extends T> source,
    List<? super T> destination
) {
    for (T value : source) {
        destination.add(value);
    }
}
```

`source` produces `T` values; `destination` consumes `T` values. This permits:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> src = List.of(1, 2, 3);
List<Number> dst = new ArrayList<>();

copyInto(src, dst);
System.out.println(dst); // [1, 2, 3]
```

### 11.5. PECS is not applied mechanically by class name

`List<T>` supports both `get` and `add`; what determines `extends` vs. `super` is **the role of that parameter inside your method**. If a method must both read `T` and write `T` to the same list, you normally keep `List<T>` invariant.

### 11.6. Why `Function<? super A, ? extends B>`?

In:

```java
static <A, B> java.util.List<B> mapValues(
    java.util.List<A> values,
    java.util.function.Function<? super A, ? extends B> fn
) {
    return values.stream().map(fn).toList();
}
```

The function **consumes** an `A` → `? super A` on input, and **produces** a `B` → `? extends B` on output. This applies PECS directly to the type arguments of functional interfaces.

For example, a function accepting `Object` handles `Integer`s cleanly:

```java
import java.util.List;
import java.util.function.Function;

Function<Object, String> show = String::valueOf;

List<String> strings = mapValues(
    List.of(1, 2, 3),
    show
);
```

`Function<Object,String>` accepts `Integer` because every `Integer` is an `Object`. It isn't rejected just because its first type argument isn't literally `Integer`.

### 11.7. Wildcard capture: why helper methods are sometimes needed

```java
import java.util.List;

static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) return;
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

`List<?>` denotes an **unnamed element type**. A private `<T>` helper gives the compiler a single name tying `get` and `set` to the **exact same unknown element type**, avoiding unchecked casts.

Note: `swapFirstTwo` intentionally **mutates order**, so it works only on mutable lists supporting `set`. Passing `List.of(...)` throws `UnsupportedOperationException`; generics do not certify mutability.

### 11.8. Both `List<? extends T>` and `List<T>` have their place

If a method only reads, `? extends T` increases caller flexibility. Putting wildcards **everywhere** needlessly complicates signatures and type inference. When an API strictly needs `List<T>` matching input and output types, the simpler invariant signature can be clearer.

## 12. Java Type Erasure: Compile-Time vs. Runtime Generics

Java implements generics primarily via **type erasure**. Type arguments such as `String` and `Integer` in `List<String>` and `List<Integer>` are verified at compile time. At runtime, those two lists do not become separate runtime classes based on their element type arguments.

### 12.1. Cannot check `instanceof List<String>`

```java
import java.util.List;

Object value = List.of("A");

if (value instanceof List<?>) {
    System.out.println("Some list");
}

// Invalid:
// if (value instanceof List<String>) { ... }
```

Runtime List instances do not carry reified `String` element tags for `instanceof List<String>`.

### 12.2. Cannot instantiate `new T()` directly

```java
// Invalid:
// static <T> T create() {
//     return new T();
// }
```

A generic method cannot assume a no-arg constructor exists for every `T`, and erasure leaves no runtime class for `T`. To construct instances, accept a **factory**:

```java
import java.util.Objects;
import java.util.function.Supplier;

static <T> T createWith(Supplier<? extends T> factory) {
    return Objects.requireNonNull(factory, "factory").get();
}

StringBuilder builder = createWith(StringBuilder::new);
```

`Supplier` delegates **value creation** from the caller into the generic method without reflection or unchecked casts.

### 12.3. Cannot allocate generic arrays arbitrarily

```java
// Invalid:
// static <T> T[] createArray(int n) {
//     return new T[n];
// }
```

Java arrays carry a **reified runtime component type** and are covariant, whereas generics are erased and invariant—mixing them arbitrarily breaks soundness. Prefer `List<T>` or accept `IntFunction<T[]>` as an array constructor:

```java
import java.util.function.IntFunction;

static <T> T[] makeArray(
    int size,
    IntFunction<T[]> factory
) {
    if (size < 0) {
        throw new IllegalArgumentException("Negative size");
    }
    return factory.apply(size);
}

String[] values = makeArray(3, String[]::new);
```

### 12.4. Overloading is constrained by erasure

```java
// Invalid in the same class:
//
// static void log(List<String> values) { }
// static void log(List<Integer> values) { }
//
// Both erase to the exact same parameter type List.
```

You cannot overload solely by `List<String>` vs. `List<Integer>` because both share the erased signature `log(List)`.

### 12.5. Raw types bypass static type safety

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();
List raw = words;        // Raw type: compiler warning.
raw.add(123);            // Unchecked operation.

// May throw ClassCastException later on read:
// String first = words.get(0);
```

This is **heap pollution**: a variable typed as `List<String>` points to a list containing an `Integer` inserted via raw/unchecked bypasses.

In new code, avoid raw types and unchecked casts. When integrating legacy APIs, confine casts tightly, validate elements, and document assumptions.

### 12.6. Reflection reads metadata, not per-instance erased arguments

Reflection can inspect **generic declaration metadata** on fields or method signatures (preserved in class files), yet an individual `new ArrayList<String>()` instance still does not retain `"String"` at runtime for element validation. When a runtime token is required, accept `Class<T>` or a structured type descriptor library.

### 12.7. `Class<T>` for checked casts

```java
import java.util.Objects;

static <T> T checkedCast(Object value, Class<T> type) {
    return Objects.requireNonNull(type, "type").cast(value);
}

String text = checkedCast("A", String.class);
// checkedCast(123, String.class) throws ClassCastException.
```

`Class<T>` checks reifiable runtime classes like `String.class`. It does not solve element-level checks for `List<String>`, since `List<String>.class` does not exist.

## 13. Other Generic Limitations to Know

### 13.1. Primitive type arguments are invalid

```java
// Invalid:
// Optional<int> count;

// Valid:
java.util.Optional<Integer> count =
    java.util.Optional.of(10);
```

To avoid boxing for optional primitives, Java provides `OptionalInt`, `OptionalLong`, and `OptionalDouble`. These are separate classes, not `Optional<int>`.

### 13.2. Generic exceptions are disallowed

```java
// Java forbids subclasses of Throwable from
// declaring type parameters:
//
// class MyError<T> extends Exception { ... }
```

To represent errors generically, prefer **result data values** such as `Result<T,E>` or non-generic exception classes. Match semantics to intent: exceptions represent **failure control flow**, while `Result<T,E>` represents **data denoting success or failure**.

### 13.3. Type parameters do not guarantee non-null

```java
static <T> T echo(T value) {
    return value;
}

String text = echo(null); // May be null.
```

Java generic reference types have no built-in non-null guarantee. Enforce non-null with `Objects.requireNonNull`, nullability annotations/static analysis, or explicit `Optional`/`Result` wrappers.

### 13.4. Generic overloads cannot differ solely by type arguments

Even when callers hold `List<String>` and `List<Integer>`, erasure gives `consume(List<String>)` and `consume(List<Integer>)` identical runtime signatures. Use distinct domain method names or accept callbacks/decoders instead of raw-type hacks.

### 13.5. Do not treat `T` as magic runtime metadata

`T` is a **compile-time type variable**. It does not support:

```java
// Invalid hypothetical operations:
// if (value instanceof T) { ... }
// T x = new T();
// T[] xs = new T[10];
```

Provide capabilities explicitly via **bounds, callbacks, or type tokens**. That preserves generality without assuming runtime metadata that does not exist.

## 14. Parameterized Algebraic Data Types: `Optional<T>` and `Result<T,E>`

A major strength of parametric polymorphism is modeling **shared contexts**—such as presence vs. absence—once without duplicating types per domain entity.

### 14.1. `Optional<T>` preserves type relationships

```java
import java.util.Optional;

Optional<String> maybeName = Optional.of("An");
Optional<Integer> maybeLength =
    maybeName.map(String::length);

System.out.println(maybeLength.orElse(0)); // 2
```

`Optional.map` is a generic method: given `Optional<T>` and `Function<T,R>`, it produces `Optional<R>`. This captures Functor intuition: **transforming the inner value while preserving the surrounding context shape**.

Still, `Optional<T>` does not make every `T` non-null; `Optional` specifically models present vs. absent values (`Optional.of(null)` throws, while `Optional.ofNullable(null)` yields empty).

### 14.2. `Optional<T>` cannot explain why parsing failed

Returning `Optional<Integer>` from an integer parser distinguishes success vs. failure minimally, yet drops:

- Which field failed.
- Format violation vs. range violation.
- User-facing message or error code.

When reasons matter, a parameterized sum type `Result<T,E>` fits cleanly:

\[
\operatorname{Result}<T,E>
=\operatorname{Ok}(T)\;|\;\operatorname{Err}(E).
\]

This is a **sum type**: a value sits in **strictly one of two branches**, each with its own payload type. Java 17 models it cleanly with `sealed interface` and records.

### 14.3. Why two type parameters?

`T` is the **success value type**, and `E` is the **error type**. Fixing errors to `String` forces prose parsing everywhere; fixing them to `Exception` conflates expected domain errors with control flow. Having two parameters lets you express:

- `Result<Integer, ParseIssue>`.
- `Result<Order, ValidationErrors>`.
- `Result<Profile, HttpError>`.

Then `map` transforms `T` to `R` while **preserving `E`**, and `flatMap` chains dependent operations sharing error type `E`.

### 14.4. Multiple branches do not prove algebraic laws automatically

Defining `Result<T,E>` does not make it a lawful monad automatically. `map` and `flatMap` must be implemented cleanly to satisfy the expected laws, especially around side effects. Still, the sum type eliminates impossible "both value and error present" states that two nullable fields invite.

## 15. Java 17 Case Study: Parsing Data with Generic `Result<T,E>`

Problem: the system receives text order lines containing SKU, quantity, and unit price in cents. We want to:

1. Parse a positive integer quantity and a non-negative `long` unit price.
2. Return structured domain errors instead of throwing indistinguishable exceptions.
3. Reuse **one generic `Result` container** across value types rather than writing `ParseIntResult`, `ParseLongResult`, etc.
4. Use `map` for infallible transformations and `flatMap` to sequence fallible steps.
5. Process multiple lines using a **generic higher-order function**.
6. Leave inputs unmodified and preserve strong typing on outputs.
7. Test both success and failure cases without unchecked casts.

### 15.1. Standalone program

Create `GenericResultDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class GenericResultDemo {
    private GenericResultDemo() {}

    sealed interface Result<T, E>
        permits Result.Ok, Result.Err {

        <R> Result<R, E> map(
            Function<? super T, ? extends R> mapper
        );

        <R> Result<R, E> flatMap(
            Function<? super T, ? extends Result<R, E>> next
        );

        <R> R fold(
            Function<? super T, ? extends R> whenOk,
            Function<? super E, ? extends R> whenErr
        );

        record Ok<T, E>(T value) implements Result<T, E> {
            public Ok {
                Objects.requireNonNull(value, "value");
            }

            @Override
            public <R> Result<R, E> map(
                Function<? super T, ? extends R> mapper
            ) {
                return new Ok<>(
                    Objects.requireNonNull(mapper, "mapper")
                        .apply(value)
                );
            }

            @Override
            public <R> Result<R, E> flatMap(
                Function<? super T, ? extends Result<R, E>> next
            ) {
                return Objects.requireNonNull(
                    Objects.requireNonNull(next, "next")
                        .apply(value),
                    "result"
                );
            }

            @Override
            public <R> R fold(
                Function<? super T, ? extends R> whenOk,
                Function<? super E, ? extends R> whenErr
            ) {
                return Objects.requireNonNull(
                    whenOk, "whenOk"
                ).apply(value);
            }
        }

        record Err<T, E>(E error) implements Result<T, E> {
            public Err {
                Objects.requireNonNull(error, "error");
            }

            @Override
            public <R> Result<R, E> map(
                Function<? super T, ? extends R> mapper
            ) {
                Objects.requireNonNull(mapper, "mapper");
                return new Err<>(error);
            }

            @Override
            public <R> Result<R, E> flatMap(
                Function<? super T, ? extends Result<R, E>> next
            ) {
                Objects.requireNonNull(next, "next");
                return new Err<>(error);
            }

            @Override
            public <R> R fold(
                Function<? super T, ? extends R> whenOk,
                Function<? super E, ? extends R> whenErr
            ) {
                return Objects.requireNonNull(
                    whenErr, "whenErr"
                ).apply(error);
            }
        }
    }

    record RawLine(String sku, String quantity, String unitCents) {}

    record ParseIssue(String field, String message) {
        ParseIssue {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(message, "message");
        }
    }

    record ValidLine(String sku, int quantity, long unitCents) {
        ValidLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0 || unitCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(unitCents, (long) quantity);
        }
    }

    static Result<Integer, ParseIssue> positiveInt(
        String input,
        String field
    ) {
        if (input == null) {
            return new Result.Err<>(
                new ParseIssue(field, "Missing number")
            );
        }
        try {
            int value = Integer.parseInt(input);
            if (value <= 0) {
                return new Result.Err<>(
                    new ParseIssue(field, "Must be positive")
                );
            }
            return new Result.Ok<>(value);
        } catch (NumberFormatException exception) {
            return new Result.Err<>(
                new ParseIssue(field, "Invalid integer")
            );
        }
    }

    static Result<Long, ParseIssue> nonnegativeLong(
        String input,
        String field
    ) {
        if (input == null) {
            return new Result.Err<>(
                new ParseIssue(field, "Missing number")
            );
        }
        try {
            long value = Long.parseLong(input);
            if (value < 0) {
                return new Result.Err<>(
                    new ParseIssue(field, "Must be nonnegative")
                );
            }
            return new Result.Ok<>(value);
        } catch (NumberFormatException exception) {
            return new Result.Err<>(
                new ParseIssue(field, "Invalid long")
            );
        }
    }

    static Result<ValidLine, ParseIssue> parse(RawLine raw) {
        if (raw == null || raw.sku() == null ||
            raw.sku().isBlank()) {
            return new Result.Err<>(
                new ParseIssue("sku", "Required")
            );
        }

        // flatMap preserves the ParseIssue error type.
        return positiveInt(raw.quantity(), "quantity")
            .flatMap(quantity ->
                nonnegativeLong(raw.unitCents(), "unitCents")
                    .map(unitCents ->
                        new ValidLine(
                            raw.sku(), quantity, unitCents
                        )
                    )
            );
    }

    static <A, B, E> List<Result<B, E>> mapResults(
        List<A> source,
        Function<? super A, ? extends Result<B, E>> mapper
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(mapper, "mapper");
        return source.stream().map(mapper).toList();
    }

    public static void main(String[] args) {
        List<RawLine> raw = List.of(
            new RawLine("BOOK", "2", "1200"),
            new RawLine("PEN", "0", "150"),
            new RawLine("ERASER", "3", "50"),
            new RawLine("BAG", "wrong", "1000")
        );

        List<Result<ValidLine, ParseIssue>> results =
            mapResults(raw, GenericResultDemo::parse);

        List<String> rendered = results.stream()
            .map(result -> result.fold(
                line -> "OK: " + line.sku() +
                    " " + line.amountCents(),
                error -> "ERROR: " + error.field() +
                    " " + error.message()
            ))
            .toList();

        for (String text : rendered) {
            System.out.println(text);
        }

        if (!rendered.equals(List.of(
            "OK: BOOK 2400",
            "ERROR: quantity Must be positive",
            "OK: ERASER 150",
            "ERROR: quantity Invalid integer"
        ))) {
            throw new AssertionError("Unexpected results");
        }

        System.out.println("PASS");
    }
}
```

### 15.2. Running the program

With JDK 17 in the file's directory:

```bash
javac GenericResultDemo.java
java GenericResultDemo
```

Expected output:

```text
OK: BOOK 2400
ERROR: quantity Must be positive
OK: ERASER 150
ERROR: quantity Invalid integer
PASS
```

### 15.3. Analyzing type relationships

Diagram:

```text
RawLine
   |
   | parse(RawLine)
   v
Result<ValidLine, ParseIssue>
   |
   | mapResults over List
   v
List<Result<ValidLine, ParseIssue>>
   |
   | fold(result)
   v
List<String> for display
```

Meaning of the generic parameters:

- `Result<T,E>`: `T` is success value, `E` is error.
- `Result.map`: turns `Result<T,E>` and `T -> R` into `Result<R,E>`.
- `Result.flatMap`: turns `Result<T,E>` and `T -> Result<R,E>` into `Result<R,E>`, short-circuiting on the first error.
- `Result.fold`: unifies both branches into a single output type `R`.
- `mapResults`: keeps the `Result` wrapper intact while converting each item of `List<A>`.

Zero casts like `(ValidLine)` or `(ParseIssue)` are needed: **all relationships are encoded directly in generic signatures**.

### 15.4. Why does `parse` need `flatMap`?

`positiveInt` returns `Result<Integer,ParseIssue>`, not a bare `Integer`. Calling `map` with a callback **that also returns `Result`** creates **two nested layers**:

\[
\operatorname{Result}<\operatorname{Result}<T,E>,E>.
\]

`flatMap` unwraps the success branch and flattens the returned `Result`, maintaining a single layer. If already in `Err`, it short-circuits past subsequent steps.

### 15.5. Contractual decisions and limitations

1. `Result.Ok` and `Err` reject `null` payloads in constructors, and `map` throws if a mapper returns `null`. That is a **deliberate policy** of this example.
2. `parse` reports the **first error** in SKU → quantity → unitCents order rather than accumulating all errors. Error accumulation requires a different abstraction.
3. `Long.parseLong` and `Integer.parseInt` follow Java's standard parsing rules; formatted currencies with commas or decimals require custom domain parsers.
4. `ValidLine.amountCents()` uses `Math.multiplyExact`. Huge values can throw `ArithmeticException`; this demo **does not automatically map overflow into `ParseIssue`** unless an explicit step converts it.
5. Records holding `String`s and primitives behave cleanly as immutable values here; a record holding `List<MutableItem>` would need defensive copying.
6. `mapResults` streams sequentially without I/O or mutating the input list; `toList()` yields an unmodifiable structure.

## 16. Turning `Result<T,E>` into a Reusable Specialization Tool

Conceptually, one generic type powers multiple **domain-specific pairings** (though Java lacks lightweight type aliases like TypeScript). You instantiate it concretely:

```java
Result<ValidLine, ParseIssue> parsed;
Result<Customer, ValidationIssue> customer;
Result<Invoice, StorageIssue> invoice;
```

Here `Customer`, `ValidationIssue`, `Invoice`, and `StorageIssue` are **illustrative domain names** not declared in `GenericResultDemo.java`; the snippet illustrates how types read rather than runnable code.

An abstraction like `Result` works across domains while keeping error types specialized. Still, avoid replacing *every* exception with `Result<T,E>`: unrecoverable I/O failures, programming bugs, task cancellations, and expected validation errors carry distinct semantics.

### 16.1. Transforming errors also uses type parameters

`Result<T,E>` currently defines `map` over **success values**. Adding `mapError`:

```java
// Conceptual signature:
// <F> Result<T, F> mapError(
//     Function<? super E, ? extends F> mapper
// );
```

lets you convert error `E` to `F` while preserving `T`. Both branches must be handled consistently to preserve laws. This demonstrates parametric polymorphism across **both type parameters**, not only `T`.

### 16.2. Do not equate `Result` with blanket exception catching

`flatMap` here **does not automatically catch exceptions** thrown by callbacks. If a mapper throws `NullPointerException` or `ArithmeticException`, it propagates out. `Result<T,E>` represents failures **explicitly modeled as `Err`** by the API.

## 17. TypeScript and Haskell: Shared Idea, Different Type Mechanics

Parametric polymorphism is not unique to Java. Many languages express algorithms parameterized over types using **type parameters** or **quantified types**.

### 17.1. TypeScript: generic functions

```ts
function identity<T>(value: T): T {
  return value;
}

const a = identity("Hello"); // string
const b = identity(42);      // number
```

`<T>` declares a type variable just like in Java, inferred from arguments. Remember that **TypeScript type annotations are stripped from compiled JavaScript**, providing zero automatic runtime JSON validation.

### 17.2. TypeScript: hand-written generic `map`

```ts
function mapArray<A, B>(
  values: ReadonlyArray<A>,
  transform: (value: A) => B
): B[] {
  const result: B[] = [];
  for (const value of values) {
    result.push(transform(value));
  }
  return result;
}

const lengths = mapArray(
  ["An", "Bình", "Chi"],
  text => text.length
);

console.log(lengths); // [2, 4, 3]
```

`ReadonlyArray<A>` prevents mutating the input array at **compile time** without deep-freezing elements at runtime. `mapArray` returns a mutable `B[]`; if an API needs a read-only view, return `ReadonlyArray<B>`—again a compile-time check, not runtime `Object.freeze`.

### 17.3. TypeScript `unknown` vs. `any`

```ts
function unsafe(value: any) {
  return value.notReallyThere().whatever;
}

function safer(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  return value.trim();
}
```

`any` disables type checking. `unknown` forces **narrowing/validation** before usage. Never use generic `<T>` as a backdoor to replace `unknown` and silently cast untrusted inputs.

### 17.4. TypeScript structural typing and constraints

In TypeScript, generics interact with **structural typing**, unions, `T extends ...` constraints, and conditional types. That is expressive, though Java generics work differently:

```ts
function getId<T extends { id: string }>(value: T): string {
  return value.id;
}

console.log(getId({ id: "C-1", name: "An" })); // C-1
```

Any object carrying a compatible `id: string` matches without declaring `implements SomeInterface`. Still, untrusted runtime inputs require decoding and validation.

### 17.5. Haskell: `forall` notation and polymorphic types

Familiar signatures:

```haskell
id :: a -> a

map :: (a -> b) -> [a] -> [b]

fst :: (a, b) -> a

const :: a -> b -> a
```

Here `a` and `b` are type variables. `id :: a -> a` means `forall a. a -> a`; callers instantiate `id` across diverse types.

`map` accepts `a -> b` and `[a]`, returning `[b]`. In Java, the closest higher-order equivalent uses `Function<? super A, ? extends B>` and `List<A>`.

### 17.6. Do not translate Haskell syntax literally into Java

- Haskell uses currying and different function-application syntax.
- Java has overloading, nominal interfaces, reference types, `null`, and exceptions.
- TypeScript uses structural typing and erases types upon compilation to JS.
- Java type erasure restricts what can be inspected at runtime.

The **shared idea** is "one algorithm, multiple related types tracked accurately", while compiler and runtime enforcement differ across languages.

## 18. Parametricity: What Types Imply, and What They Don't

Parametricity acts as a **uniformity principle**: when a function works over every `T` without inspecting `T`'s internals, its possible behaviors on `T` are tightly constrained.

### 18.1. `T -> T` behaves like identity in pure, total models

```haskell
identity :: a -> a
identity x = x
```

Excluding non-termination, bottom values, exceptions, unsafe casts, and reflection, a total pure function of type `forall a. a -> a` cannot invent a new `a` independent of its input: it is forced to **return the input**.

In Java, never forget escape hatches:

```java
static <T> T nullInstead(T x) {
    return null;
}

static <T> T failInstead(T x) {
    throw new IllegalStateException();
}
```

These remind us that **a Java signature alone is not formal proof of purity or totality**.

### 18.2. `List<T> -> List<T>` does not uniquely determine an algorithm

A generic method:

```java
static <T> java.util.List<T> transform(
    java.util.List<T> input
) {
    // Unknown behavior.
    return input;
}
```

could validly:

- Return the original list.
- Return an empty list.
- Reverse the elements.
- Take a positional prefix or suffix.
- Duplicate elements multiple times.

All of these work **without knowing what `T` is**. Thus `List<T> -> List<T>` alone never implies `transform` is the identity function.

### 18.3. `map` still requires explicit laws

A function:

\[
\forall A,B.\;(A\to B)\to List<A>\to List<B>
\]

is not forced by its type alone to map every element in order. It could **drop everything** and return empty, or reverse elements after mapping.

To specify true mapping behavior, state the **contract**:

1. Preserve element count and encounter order.
2. Apply the mapper to each element per specified semantics.
3. Obey identity and composition laws under appropriate equivalence.

That is why **strong types and algebraic laws complement one another**.

### 18.4. Type signatures clarify where values can come from

```java
static <A, B> B transform(A input) {
    // No B, no callback, no factory.
    // Cannot safely/totally produce an arbitrary B.
    throw new UnsupportedOperationException();
}
```

To produce `B` from `A`, require a **conversion capability**:

```java
import java.util.function.Function;

static <A, B> B transform(
    A input,
    Function<? super A, ? extends B> conversion
) {
    return conversion.apply(input);
}
```

Callers immediately see **who supplies the `A -> B` conversion**, avoiding guesswork via reflection or unchecked casts.

### 18.5. Genericity and side effects are orthogonal axes

`<T> void log(T x)` is generic yet performs side effects. `int add(int a,int b)` is monomorphic yet pure. **Parametric polymorphism does not imply functional purity.** FP uses both together: types govern data relationships while purity governs effects.

## 19. Java Lacks Direct Higher-Kinded Type Parameters

In Haskell, we talk about a **type constructor** `F` taking a type to produce a type:

\[
F : \mathrm{Type}\to\mathrm{Type}.
\]

For example:

- `List<T>` takes `T` and produces a List type of `T`.
- `Optional<T>` takes `T` and produces an Optional type of `T`.
- `Result<T,E>` has two parameters; fixing `E` yields a conceptual one-parameter constructor over `T`.

### 19.1. Functor `map` parameterized by constructor

Abstractly:

\[
\operatorname{map}_F :
(A\to B) \to F<A>\to F<B>.
\]

Meaning: transform values inside context `F` while preserving the context wrapper. For `List`:

```java
java.util.List<String> words = java.util.List.of("ab", "java");
java.util.List<Integer> lengths =
    words.stream().map(String::length).toList();
```

For `Optional`:

```java
java.util.Optional<String> maybe = java.util.Optional.of("java");
java.util.Optional<Integer> count = maybe.map(String::length);
```

### 19.2. Why can't Java write `interface Functor<F<_>>` directly?

Java generic type parameters stand for **concrete types**, not **higher-kinded type constructors waiting for type arguments**. The sketch below is invalid Java:

```java
// Idealized syntax, NOT valid Java:
//
// interface Functor<F<_>> {
//     <A, B> F<B> map(F<A> source, Function<A, B> f);
// }
```

Consequently, Java FP libraries abstracting over context `F` resort to **encodings, type witnesses, wrappers, or specialized library patterns**, trading off complexity, inference, and readability.

### 19.3. You do not need HKT to practice practical FP

In most applications, using:

- `List<T>` with `Stream.map`,
- `Optional<T>` with `map`/`flatMap`,
- `CompletableFuture<T>` with `thenApply`/`thenCompose`, and
- Domain `Result<T,E>` with `map`/`flatMap`

is more than enough to express clean transformation and error pipelines. Avoid importing heavy HKT encodings into everyday codebases just because you studied Functor/Monad.

### 19.4. Laws matter more than method names

When claiming Functor-like behavior, verify the laws:

\[
\operatorname{map}(\mathrm{id},x)=x
\]

\[
\operatorname{map}(g\circ f,x)
=\operatorname{map}(g,\operatorname{map}(f,x)).
\]

In Java, interpret "equals" under **appropriate semantics**: content equality, exceptions, null policy, order, and side effects all matter. A custom wrapper naming a method `map` while breaking these laws is not a proper Functor.

### 19.5. Monads and generic `bind`

A context `M<T>` supporting:

\[
\operatorname{flatMap} :
M<A>\to(A\to M<B>)\to M<B>
\]

chains dependent computations returning the same context type. `Result<T,E>` preserves `E` across chained steps. Mastering Monads further requires understanding **identity/associativity laws** and execution strategy impacts; having a generic `flatMap` signature alone does not certify every API as a lawful Monad.

## 20. Immutability, Aliasing, and Generics

Generics guard **element types**, not mutability.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> alias = source;

alias.add("B");
System.out.println(source); // [A, B]
```

`List<String>` stops the compiler from inserting an `Integer` through typed APIs, yet both references still point to the same mutable list.

### 20.1. Generic records can hold mutable components

```java
record Holder<T>(T value) {}

List<String> mutable = new ArrayList<>();
Holder<List<String>> holder = new Holder<>(mutable);
mutable.add("X");

System.out.println(holder.value()); // [X]
```

`Holder<T>` merely holds a `final` reference to `value`. It neither deep-copies `T` nor knows whether `T` is mutable.

### 20.2. `List.copyOf` is a shallow structural snapshot

```java
List<String> fixed = List.copyOf(mutable);
```

For immutable `String`s, this yields a stable value snapshot. For `List<MutableCustomer>`, copying the list does not clone each customer object; element-level mutations still leak through aliases.

### 20.3. Generic functions cannot universally deep-copy arbitrary `T`

```java
// No safe, total, semantically universal deep clone
// exists for an arbitrary type T:
//
// static <T> T deepClone(T value) { ??? }
```

Values may wrap sockets, locks, database connections, cyclic graphs, or entity identities. No generic function can infer how to copy them from type variable `T`. When copying is required, accept a **copier**:

```java
import java.util.Objects;
import java.util.function.UnaryOperator;

static <T> T duplicate(
    T value,
    UnaryOperator<T> copier
) {
    return Objects.requireNonNull(copier, "copier")
        .apply(value);
}
```

This delegates copying cleanly to `copier`, though callers remain responsible for verifying that `copier` respects deep ownership invariants for concrete types.

### 20.4. Pure generic functions may use local mutation

Creating an internal `ArrayList<R>` buffer inside `mapList`, mutating it locally, and returning an unmodifiable `List.copyOf` snapshot remains **externally observationally pure** as long as the mapper is pure and inputs are stable. Conversely, if the mapper mutates inputs or globals, the generic call is impure.

### 20.5. Combining data boundaries and types

A clean, easy-to-reason-about architecture:

```text
Untrusted external input
          |
          v
Parse / Validate
          |
          v
Result<ValidDomain, ParseIssue>
          |
          v
Immutable domain values
          |
          v
Generic map / fold / compose
          |
          v
Immutable output / explicit effects
```

Generics link types; validation admits only domain-valid data; immutable values curb aliasing mutations; pure functions aid testing and composition. These are **complementary layers**, none replacing all others.

## 21. Trade-offs: Performance, Readability, and API Design

Generics are a type-modeling tool; **they are not automatically faster** than monomorphic code. Performance analysis must distinguish algorithmic complexity, boxing, allocation, input layouts, JIT optimizations, and runtime behavior.

### 21.1. Boxed generics vs. primitive streams

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3);

int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sum); // 6
```

`List<Integer>` stores boxed wrappers; `mapToInt` switches to `IntStream` downstream. When starting from `int[]`:

```java
int[] raw = {1, 2, 3};
int sum = java.util.Arrays.stream(raw).sum();
```

source representations differ. Never declare "generics are always slow" or "primitive streams are always faster" without measuring realistic workloads. In hot paths spanning millions of items, boxing and cache locality **can** weigh heavily.

### 21.2. Java erasure maintains one shared implementation

`List<String>` and `List<Integer>` avoid duplicating `List` classes manually. When primitive specialization is required, libraries supply dedicated types like `IntStream`. Whether the compiler/JIT inlines calls or eliminates allocations depends on the runtime—never assume `<T>` carries zero cost.

### 21.3. Overly broad generics can obscure business intent

```java
// Very general, forcing callers to guess policy:
// <T, R> R process(T data, Function<T, R> processor)
```

When an operation is genuinely `validateOrder` or `parseInvoice`, a clearly named domain API is **far easier to read and test** than an abstract `process` helper. Generic functions shine when **the algorithm genuinely repeats independently of concrete types**, not when stripping domain vocabulary.

### 21.4. Descriptive type parameter names reveal data flow

```java
static <Request, Response> java.util.List<Response> executeAll(
    java.util.List<Request> requests,
    java.util.function.Function<? super Request, ? extends Response> execute
) {
    return requests.stream().map(execute).toList();
}
```

Naming `Request` and `Response` clarifies intent. Note also that if `execute` performs side effects, parallelizing this loop is unsafe, and `Stream.toList()` permits `null` elements in Java 17 unlike `List.copyOf`.

### 21.5. When should you write a generic method?

Consider generalizing when:

1. **The exact same algorithm** spans multiple types.
2. Input-output type relationships can be compiler-enforced.
3. Behavior callbacks separate cleanly from traversal/aggregation.
4. Overloads would otherwise duplicate substantial logic.
5. Null, exception, mutability, and concurrency contracts remain clear.

Avoid forcing generics onto single-domain operations or code tightly coupled to type-specific methods lacking natural interfaces.

## 22. Standalone Program Testing Generic Java Laws

A compact test harness verifies **value equalities** for `map`, identity, composition, `filter`, and `fold` on concrete inputs. While finite checks do not prove universal validity, they show how algebraic laws translate into executable tests.

Create `GenericLawsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;

public final class GenericLawsDemo {
    private GenericLawsDemo() {}

    static <A, B> List<B> map(
        List<A> source,
        Function<? super A, ? extends B> fn
    ) {
        List<B> result = new ArrayList<>(source.size());
        for (A item : source) {
            result.add(fn.apply(item));
        }
        return List.copyOf(result);
    }

    static <T> List<T> filter(
        List<T> source,
        Predicate<? super T> rule
    ) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            if (rule.test(item)) {
                result.add(item);
            }
        }
        return List.copyOf(result);
    }

    static <T, R> R foldLeft(
        List<T> source,
        R initial,
        BiFunction<? super R, ? super T, ? extends R> step
    ) {
        R result = initial;
        for (T item : source) {
            result = step.apply(result, item);
        }
        return result;
    }

    static <A, B, C> Function<A, C> compose(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second
    ) {
        return value -> second.apply(first.apply(value));
    }

    static void same(Object actual, Object expected, String label) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                label + ": expected=" + expected +
                ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        List<Integer> data = List.of(1, 2, 3, 4);

        // Law: map(identity, xs) == xs by value.
        same(
            map(data, Function.identity()),
            data,
            "map identity"
        );

        Function<Integer, Integer> plusTwo = x -> x + 2;
        Function<Integer, String> describe = x -> "n=" + x;

        // Law: map(g, map(f, xs)) == map(g ∘ f, xs).
        List<String> separate = map(map(data, plusTwo), describe);
        List<String> joined = map(
            data, compose(plusTwo, describe)
        );
        same(separate, joined, "map composition");

        // Filtering preserves element type.
        same(
            filter(data, x -> x % 2 == 0),
            List.of(2, 4),
            "filter even"
        );

        // Fold uses an accumulator type distinct from elements.
        int chars = foldLeft(
            List.of("a", "java", "fp"),
            0,
            (total, word) -> total + word.length()
        );
        same(chars, 7, "fold length");

        // Empty list preserves identity law cleanly.
        same(
            map(List.<String>of(), Function.identity()),
            List.of(),
            "map empty"
        );

        System.out.println("ALL GENERIC LAW CHECKS PASSED");
    }
}
```

Run with Java 17:

```bash
javac GenericLawsDemo.java
java GenericLawsDemo
```

Expected output:

```text
ALL GENERIC LAW CHECKS PASSED
```

### 22.1. Why isn't this a general proof?

Tests run on selected concrete values; they do not exhaustively check every `T`, input, and callback. Laws like map identity and composition rest on mathematical structure backed by implementation tests.

Because `List.copyOf` rejects `null`, these checks verify laws within **the domain of non-null mapper outputs**. Switching to a collector permitting `null` requires updating the contract and tests.

### 22.2. Additional test cases worth adding

- Empty `List.of()`, singleton lists, and multi-element lists.
- Mappers changing element types.
- Inputs with duplicates where encounter order matters.
- Boundary numbers triggering overflow in arithmetic steps.
- Null policies when inputs or mapper outputs may be `null`.
- Failure propagation across `Result<T,E>`.
- Mutable-element aliasing if outputs promise deep immutability.
- Sequential vs. parallel map divergence under stateful callbacks.

### 22.3. Property-based tests need reproducible seeds and clear laws

Generate `Integer` lists from a deterministic seed to verify map identity, composition, and filtering laws. On failure, record **the seed and shrunk input** for reproduction. Property-based testing widens coverage, yet never replaces explicit contracts for types, nulls, and effects.

## 23. Common Mistakes When Writing Generic Code

| Mistake | Problem | Fix |
| --- | --- | --- |
| Using `Object` instead of `<T>` when output matches input | Loses type relationship, forces casts | `<T> T identity(T)` |
| Adding `<T>` when `T` appears once needlessly | Verbose signature adding no constraint | `List<?>` or `Object` where suitable |
| Using raw `List` | Unchecked calls, heap pollution | `List<T>`, `List<?>` |
| Casting `(T) value` unchecked | Delayed runtime `ClassCastException` | Bounds, factories, or checked type tokens |
| Assuming `List<Integer>` extends `List<Number>` | Breaks write type safety | Invariance; use role-based wildcards |
| Using `? extends T` on a list needing `add(T)` | Concrete subtype unknown for writes | `? super T` for consumers |
| Using `? super T` then reading elements as `T` | Only `Object` guaranteed | Read as `Object` or adjust API |
| Scattering wildcards everywhere | Complex inference, poor readability | Named `<T>` when linking multiple sites |
| Requiring `Comparable<T>` instead of supertype support | Excludes valid subclasses | `Comparable<? super T>` |
| Assuming bounds verify comparator laws | Implementations may violate transitivity | Test ordering axioms/contracts |
| Thinking `List.copyOf` deep-freezes elements | Mutable element aliases leak | Immutable items or value conversion |
| Writing `new T()` in Java | No universal constructor/runtime class for `T` | `Supplier<? extends T>` |
| Writing `new T[n]` | Generic array creation forbidden | `IntFunction<T[]>` or `List<T>` |
| Checking `instanceof List<String>` | Erased type arguments aren't reifiable | `List<?>` plus element checks |
| Overloading `List<String>` vs. `List<Integer>` | Identical erased signatures | Distinct method names or callbacks |
| Treating generics as runtime schema validation | Java/TS erase types at runtime | Parse/validate at boundaries |
| Assuming generic methods are always pure | Side effects may still exist | Inspect callbacks and state |
| Assuming generic methods are always total | Nulls, empty inputs, errors still occur | `Optional`/`Result`/validation |
| Calling `Optional<T>` a null-holding box | `Optional.of(null)` throws | `ofNullable` and explicit null policy |
| Assuming `Result<T,E>` catches all exceptions | Only models intentional `Err` returns | Explicit exception-conversion boundaries |
| Calling `map` with a `Result`-returning callback | Produces `Result<Result<T,E>,E>` | Use `flatMap` to flatten context |
| Assuming correctly typed `map` guarantees Functor laws | Types don't check behavior alone | Test identity/composition laws |
| Assuming `forall T. List<T>->List<T>` forces identity | Allows reverse, empty, drop, duplicate | Distinguish parametricity from specific laws |
| Overlooking boxing in `List<Integer>` | Extra memory/CPU overhead | Primitive streams/arrays when measured |
| Naming vague generic helpers `process` | Obscures business meaning | Clear domain-named APIs |
| Mixing parse failures with monetary overflow | Blurs error contracts | Distinct error policies and exact math |
| Benchmarking generic code without equivalent validation | Compares mismatched contracts | Benchmark equal semantics |
| Trusting generic Java records for deep immutability | Final fields still hold references | Defensive copying and clear ownership |
| Ignoring Java's lack of direct HKT `F<_>` | Conceptual signatures won't compile directly | Use concrete contexts or justified encodings |
| Silencing warnings with `@SuppressWarnings("unchecked")` | Masks type design flaws | Narrow casts and validate boundaries |
| Assuming inference always picks intended `T` | Target types and overloads affect inference | Read compiler diagnostics, add type witnesses |

## 24. Practice Exercises with Solutions

Exercises progress from generic declarations, type relationships, wildcards, and bounds to practical FP patterns. Snippets use standard Java types; wrap standalone fragments in a class with imports to run. Examples marked **does not compile** are compiler-analysis questions rather than runnable code.

### Exercise 1 — What is a generic method?

```java
static <T> T echo(T value) {
    return value;
}
```

**Question:** What does `<T>` mean, and what is the return type of `echo("A")`?

**Answer:** `<T>` declares the method's type parameter. The `T` before the method name and `T` on the parameter share the same type variable. For `echo("A")`, the compiler infers `T = String`, so the result assigns directly to `String` without casting.

### Exercise 2 — `Object` vs. generics

```java
static Object weak(Object value) { return value; }
static <T> T strong(T value) { return value; }
```

**Answer:** `weak` returns static type `Object`, dropping the concrete link to the input type. `strong` preserves the `T -> T` input-output link at compile time. Neither copies deeply nor enforces non-null.

### Exercise 3 — Method vs. class type parameters

```java
record Holder<T>(T value) {
    <R> Holder<R> map(
        java.util.function.Function<? super T, ? extends R> f
    ) {
        return new Holder<>(f.apply(value));
    }
}
```

**Question:** Where are `T` and `R` declared?

**Answer:** `T` belongs to **`record Holder`**; `R` belongs to the **generic method `map`**, since mapping can produce a `Holder` of a different type.

### Exercise 4 — Static method inside a generic class

```java
class Box<T> {
    // static T make(T value) { return value; }
}
```

**Question:** Why is the commented line invalid and how do you fix it?

**Answer:** Static methods cannot access the class's instance type parameter `T`. Write `static <U> U make(U value) { return value; }`, declaring a method-level type parameter.

### Exercise 5 — Two independent type parameters

```java
static <A, B> java.util.Map.Entry<A, B> pair(A a, B b) {
    return java.util.Map.entry(a, b);
}
```

**Question:** What types does `pair("score", 10)` bind?

**Answer:** `A=String`, `B=Integer` by inference, returning `Map.Entry<String,Integer>`. Note that `Map.entry` forbids null keys or values per its factory contract.

### Exercise 6 — Is a generic method always total?

```java
static <T> T first(java.util.List<T> items) {
    return items.get(0);
}
```

**Question:** Does this work for every valid `List<T>`?

**Answer:** No, it throws `IndexOutOfBoundsException` on empty lists. Generics connect **element types**, not emptiness checks. Return `Optional<T>` or throw a clear contextual error when empty.

### Exercise 7 — `List<?>` or `<T>`?

```java
static <T> int size(java.util.List<T> values) {
    return values.size();
}
```

**Question:** What shorter signature works here?

**Answer:** `static int size(List<?> values)`. No named `T` is needed when the method only reads size and never connects the element type elsewhere.

### Exercise 8 — Type inference in `choose`

```java
static <T> T choose(boolean flag, T left, T right) {
    return flag ? left : right;
}
```

**Question:** Must both arguments have the exact same runtime class?

**Answer:** No. The compiler can infer a **common supertype** compatible with both expressions and context. `T` describes static type compatibility, not identical runtime classes.

### Exercise 9 — Generic map input and output

```java
static <A, B> java.util.List<B> map(
    java.util.List<A> source,
    java.util.function.Function<? super A, ? extends B> fn
) {
    return source.stream().map(fn).toList();
}
```

**Question:** What type does `map(List.of("a","abcd"), String::length)` return?

**Answer:** `List<Integer>`, with `A=String` and `B=Integer` (`int` boxed as needed). Its contents are `[1,4]`.

### Exercise 10 — Why does `filter` preserve `T`?

```java
static <T> java.util.List<T> filter(
    java.util.List<T> source,
    java.util.function.Predicate<? super T> test
) {
    return source.stream().filter(test).toList();
}
```

**Answer:** Filtering only **keeps or drops** existing elements without transforming them into another type, so output stays `List<T>`. `? super T` allows predicates accepting supertypes.

### Exercise 11 — Folding with an accumulator differing from elements

**Prompt:** Use `foldLeft` to sum string lengths in `List<String>`.

**Answer:**

```java
int total = foldLeft(
    java.util.List.of("a", "java", "fp"),
    0,
    (sum, text) -> sum + text.length()
);
System.out.println(total); // 7
```

`T` is `String` and `R` is `Integer`. `BiFunction<R,T,R>` handles distinct accumulator and element types cleanly.

### Exercise 12 — `zipWith` on mismatched lengths

```java
java.util.List<String> a = java.util.List.of("A", "B");
java.util.List<Integer> b = java.util.List.of(10, 20, 30);
```

**Question:** What does Section 7's `zipWith(a,b,(x,n)->x+n)` return?

**Answer:** `[A10,B20]`, because our implementation takes the shorter length. This is an **explicit implementation policy**, not dictated by generics.

### Exercise 13 — Bounded `<T extends Comparable<? super T>>`

**Question:** Why does `maximum(List.of(3,8,2))` compile?

**Answer:** `Integer` implements compatible `Comparable`, satisfying the bound so `compareTo` can be called. Types lacking `Comparable` are rejected unless the caller supplies a comparator or key extractor.

### Exercise 14 — Bounds do not guarantee valid ordering

A class implements `Comparable<ThisType>` using a live clock or mutable state inside `compareTo`. Will `maximum` always return a consistent maximum?

**Answer:** No. Bounds prove **the method exists**, not consistent ordering semantics. Provide a contract-compliant, ideally pure and deterministic ordering.

### Exercise 15 — Java generic invariance

```java
java.util.List<Integer> ints = new java.util.ArrayList<>();
// java.util.List<Number> nums = ints; // Does not compile.
```

**Question:** Why?

**Answer:** Otherwise callers using `nums` could insert `Double` into a list intended for `Integer`s. Java makes `List<Integer>` and `List<Number>` invariant to prevent heap pollution.

### Exercise 16 — Adding to `? extends Number`?

```java
static double sum(java.util.List<? extends Number> values) {
    double total = 0;
    for (Number x : values) total += x.doubleValue();
    return total;
}
```

**Question:** Can you call `values.add(3.14)`?

**Answer:** No. The list might actually be `List<Integer>`, making adding `Double` unsafe. You may read elements as `Number`. Note that `values.add(null)` compiles yet may break non-null collections; avoid calling `add`.

### Exercise 17 — Reading from `? super Integer`

```java
static void writeTwo(
    java.util.List<? super Integer> destination
) {
    destination.add(1);
    destination.add(2);
}
```

**Question:** If you call `destination.get(0)`, what type does the compiler guarantee?

**Answer:** Only `Object`. The list could be `List<Integer>`, `List<Number>`, or `List<Object>`. `? super Integer` here exists for **writing `Integer` values**.

### Exercise 18 — PECS in copying

**Prompt:** Write a signature copying `T` elements from a source list into a destination list, allowing `List<Integer>` into `List<Number>`.

**Answer:**

```java
static <T> void copy(
    java.util.List<? extends T> source,
    java.util.List<? super T> destination
) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Source **produces `T`** → `extends`; destination **consumes `T`** → `super`. This intentionally mutates `destination`, so it is not a pure function.

### Exercise 19 — Why use a wildcard capture helper?

```java
static void swap(java.util.List<?> values) {
    // Disallowed directly:
    // values.set(0, values.get(1));
}
```

**Answer:** Each wildcard expression captures an unknown type separately unless named. A helper `private static <T> void swapCaptured(List<T> values)` binds both `get` and `set` to the **exact same captured element type `T`**.

### Exercise 20 — `new T()` in Java

```java
// Invalid:
// static <T> T make() { return new T(); }
```

**Answer:** Java lacks a universal constructor for `T` and erases type parameters. Accept `Supplier<? extends T> factory` and call `factory.get()`, documenting exception/null contracts if any.

### Exercise 21 — Generic arrays

```java
// Invalid:
// static <T> T[] newArray(int size) {
//     return new T[size];
// }
```

**Answer:** Generic array creation is disallowed because arrays carry reified runtime types while generics are erased. Accept `IntFunction<T[]>` (like `String[]::new`) or use `List<T>`.

### Exercise 22 — Why is `instanceof List<String>` invalid?

**Answer:** `List<String>` is not reifiable with its element argument at runtime. Check `instanceof List<?>` first, then validate elements individually if runtime element confirmation is needed.

### Exercise 23 — Raw types and heap pollution

```java
java.util.List<String> words = new java.util.ArrayList<>();
java.util.List raw = words;
raw.add(123);
```

**Answer:** Raw `List` bypasses element checking, placing an `Integer` inside what typed code believes is `List<String>`. Reading later and casting implicitly to `String` throws `ClassCastException`. Avoid raw types in new code.

### Exercise 24 — Inferring `compose` type parameters

Given `Function<String,Integer> parse` and `Function<Integer,Boolean> positive`, what type does `compose(parse,positive)` return?

**Answer:** `Function<String,Boolean>`, with `A=String`, `B=Integer`, `C=Boolean`. The intermediate `Integer` connects both stages via `B`.

### Exercise 25 — Mapping a generic record

```java
record Box<T>(T value) {
    <R> Box<R> map(
        java.util.function.Function<? super T, ? extends R> f
    ) {
        return new Box<>(f.apply(value));
    }
}
```

**Prompt:** Transform `Box<String>` into `Box<Integer>` holding string length.

**Answer:**

```java
Box<String> word = new Box<>("functional");
Box<Integer> length = word.map(String::length);
System.out.println(length.value()); // 10
```

The compiler infers `R=Integer` (boxing `int`). Records do not guarantee deep immutability if `T` itself is mutable.

### Exercise 26 — Do free theorems force `List<T> -> List<T>` to be identity?

Does `<T> List<T> transform(List<T> input)` have to return `input` unchanged?

**Answer:** No. It can reverse elements, return an empty list, take a prefix, or duplicate elements structurally without inspecting `T`. Parametricity restricts **inspecting `T`**, without pinning down container-level reordering or filtering.

### Exercise 27 — Map identity law

```java
List<String> source = List.of("A", "B");
List<String> mapped = source.stream()
    .map(java.util.function.Function.identity())
    .toList();
```

**Question:** What can you assert?

**Answer:** `source.equals(mapped)` must be `true` by list value equality. Do not assert `source == mapped`, as no reference identity is promised. With mutable elements, both lists can still alias the same elements.

### Exercise 28 — `Result.map` vs. `Result.flatMap`

Suppose `parseInt: String -> Result<Integer,ParseIssue>` is followed by `validateInt: Integer -> Result<ValidInt,ParseIssue>`. Use `map` or `flatMap`?

**Answer:** Use **`flatMap`** to prevent `Result<Result<ValidInt,ParseIssue>,ParseIssue>` and keep `Result<ValidInt,ParseIssue>`. Use `map` when the callback returns a plain `R` instead of another `Result<R,E>`.

### Exercise 29 — Does sealed `Result` catch every exception?

```java
Result<Integer, ParseIssue> value = parseInt("123");
```

This is an illustrative expression with hypothetical domain APIs `parseInt`/`ParseIssue`. **Question:** If a callback inside `map` throws `ArithmeticException`, does `Result` automatically convert it to `Err`?

**Answer:** No. `Result<T,E>` does not wrap every callback in a try-catch. Only failures explicitly turned into `Result.Err` enter the `E` branch. Map expected exceptions explicitly where intended.

### Exercise 30 — Choosing the right generic API style

A team validates "valid identifiers" across several models. Two designs:

```java
// A. Bound requiring every model to implement Identified:
// static <T extends Identified> boolean valid(T value);

// B. Generic extractor:
// static <T> boolean valid(
//     T value, Function<? super T, String> getId
// );
```

**Question:** Which should you pick?

**Answer:** Both can fit depending on context:

- Choose **A** when a stable `Identified` domain interface belongs to your core and all models naturally implement it.
- Choose **B** when handling third-party DTOs or independent models that cannot share an interface; callers supply the extractor.

Either way, specify blank/null ID behavior and test thoroughly. Never add `<T>` just to make code look "generic" without a real reuse need.

## 25. Checklist for Designing and Testing Generic Functions

### 25.1. Picking the right abstraction

1. **Does the algorithm truly span multiple types?** Avoid genericizing single-type logic.
2. **Did you distinguish parametric, subtype, and ad-hoc polymorphism?** Each solves a different problem.
3. **Does each type parameter link two or more sites?** If not, `?` or a concrete interface may be clearer.
4. **Do type parameter names clarify data flow?** Use `T`, `K/V`, `A/B/R`, or descriptive names.
5. **Is `Object` mistakenly dropping input-output type relationships?** Preserve precision with `<T>`.
6. **Is `<T>` placed in the right scope?** Before the return type on methods.
7. **Do static methods declare their own type parameters?** They cannot use instance type parameters.
8. **Can generic classes/records hold mutable payloads?** Type parameters never make values immutable.
9. **Can traversal/coordination separate cleanly from behavior callbacks?** Ideal use case for generic HOFs.

### 25.2. Bounds, variance, and inference

10. **What capabilities of `T` are actually needed?** Use bounds/interfaces or callbacks instead of casts.
11. **Is `Comparable<? super T>` preferable?** Avoid overly strict `Comparable<T>`.
12. **Did you respect `List<Integer>` vs. `List<Number>` invariance?** Never assume container covariance.
13. **Does a parameter produce or consume `T`?** Apply PECS per parameter role.
14. **Are you trying to write `T` into `? extends T`?** Not allowed because concrete subtype is unknown.
15. **Are you reading `? super T` directly as `T`?** Only `Object` is guaranteed.
16. **Are named `<T>` parameters used when multiple arguments must match?** Wildcards cannot express shared identity.
17. **Is a wildcard capture helper needed?** Capture `<T>` privately for safe `get`/`set` swaps.
18. **Is type inference readable?** Add typed locals or witnesses rather than unchecked casts.
19. **Do outputs of one stage align with inputs of the next?** Composition requires type alignment.
20. **Would primitive functional interfaces help?** Weigh boxing vs. clarity.

### 25.3. Runtime behavior, errors, and generic limits

21. **Are you relying on reified type arguments at runtime?** Java erasure drops `List<String>` element arguments.
22. **Did you write `instanceof List<String>`?** Invalid; check `List<?>` and validate elements if needed.
23. **Are you trying `new T()` or `new T[n]`?** Pass factories (`Supplier` / `IntFunction`).
24. **Are raw types or unchecked casts lurking?** Eliminate or tightly isolate them to prevent heap pollution.
25. **Do overloads differ only by generic type arguments?** Erasure collides signatures.
26. **Is `T` mistakenly treated as non-null?** Reference `T` in Java allows `null`.
27. **Are empty-input and error policies explicit?** Generics do not make partial functions total.
28. **Is mapper null-return behavior documented?** `Stream.toList` and `List.copyOf` handle nulls differently.
29. **Are expected domain failures returned as typed errors?** `Result<T,E>` models failures cleanly.
30. **Do you mistakenly expect `Result.map`/`flatMap` to catch arbitrary exceptions?** Only explicit `Err` returns enter `E`.

### 25.4. Parametricity, FP, and laws

31. **Do you distinguish signature guarantees from explicit behavioral laws?** `List<T>->List<T>` need not be identity.
32. **Are Java's parametricity caveats respected?** Nulls, exceptions, reflection, and effects break strict theorems.
33. **Is `map` identity tested?** Define appropriate value equality.
34. **Is `map` composition tested?** Assume pure, total mappers in the tested domain.
35. **Do you mistake `map` for deep cloning?** Child object aliases persist if callbacks reuse references.
36. **Is sequential `fold` distinguished from parallel `reduce`?** Never parallelize non-associative steps arbitrarily.
37. **Are generic methods distinguished from higher-kinded polymorphism?** Java has no direct `F<_>`.
38. **Are Functor/Monad names backed by law tests?** Verify identity, composition, and associativity.
39. **Can caller callbacks introduce hidden side effects?** Generic signatures never enforce purity.
40. **Could mutable state/captures invalidate outputs?** Decide explicitly between snapshots and live data.

### 25.5. Data modeling, APIs, and practice

41. **Is payload ownership clear on generic records?** Constructors and accessors can leak mutable aliases.
42. **Can Success and Failure use a sum type?** Avoid two ambiguous nullable fields.
43. **Are `map` and `flatMap` chosen at the right nesting level?** Prevent accidental `Result<Result<...>>`.
44. **Are validated inputs held in immutable value objects?** Shrinks invalid state space and coupling.
45. **Are domain-named APIs preferred over vague generic wrappers?** Keep domain intent visible.
46. **Are empty, singleton, multi-item, duplicate, and ordering cases tested?** Types never validate specific datasets.
47. **Are overflow, null, and invalid inputs tested?** Keep unmodeled exceptions from turning into silent bad data.
48. **Are performance comparisons between boxed generics and primitives measured?** Benchmark before optimizing.
49. **Is TypeScript static checking distinguished from runtime validation?** JSON still needs decoders.
50. **Are non-compiler guarantees documented clearly?** Purity, thread safety, equality, ownership, latency, and error policies need explicit contracts.

## 26. Conclusion: Generalize Algorithms Without Losing Type Relationships

**Parametric polymorphism** lets functions and data types be parameterized by **type variables** rather than hardcoded to one type. Instead of duplicating `firstString`, `firstInteger`, and `firstOrder`, we write `<T> T first(List<T>)` and let the compiler preserve **the link between input element types and output types**.

This pairs naturally with FP:

```text
List<A> + Function<A,B>
          |
          v
        map
          |
          v
       List<B>

List<T> + Predicate<T>
          |
          v
        filter
          |
          v
        List<T>

List<T> + accumulator R + step(R,T)->R
          |
          v
        fold
          |
          v
           R

Result<T,E> + Function<T,R>
          |
          v
          map
          |
          v
       Result<R,E>
```

Each signature reveals **where data flows** and **what behavior callers supply**. With pure mappers and combiners, identity and composition laws hold cleanly and pipelines compose predictably.

Yet generics **are not a silver bullet**:

- `<T>` neither enforces non-null nor guarantees total execution on every input.
- `List<T>` is not automatically immutable, thread-safe, or deep-copied.
- Java erasure prevents reified runtime checks like `instanceof List<String>`.
- Bounds prove an operation exists, not that implementations obey domain laws.
- Generic functions can harbor side effects, exceptions, reflection, or unchecked casts that break parametricity.
- Naming a method `map` does not make a Functor, nor does `flatMap` guarantee a lawful Monad.

**Practical guideline:** use `<T>` to **link type positions**, `?` when the element type doesn't matter, **bounds** for required capabilities, **PECS wildcards** for producer/consumer flexibility, and **callbacks** when callers supply type-specific behavior. Validate untrusted external data at boundaries into immutable domain values, and model recoverable failures explicitly with `Result<T,E>`.

A strong generic API is not the one with the most angle brackets—it is the one that **preserves type precision, eliminates stray casts, models data flow truthfully, and stays easy to read and test**. That foundation prepares you for higher-order abstractions, Functor, Applicative, Monad, and disciplined functional design in production Java.
