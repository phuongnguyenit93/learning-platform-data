# Higher-Order Functions: Accepting or Returning Functions

In functional programming, **a function is a value that can be passed around**: a call can accept another function to decide how data is processed, or create a new function for later use. A function that has **at least one parameter that is a function** or **returns a function** is called a **higher-order function** (**HOF**).

This idea appears frequently in Java via `Function`, `Predicate`, `Consumer`, `Supplier`, `Comparator`, `Stream.map`, `Stream.filter`, `Optional.map`, and callback-taking APIs. Beyond concise lambda syntax, higher-order functions help us **separate a general algorithm from specific rules**, compose small transformations, reduce code duplication, and make boundaries around inputs, outputs, side effects, and error handling explicit.

This lesson sits in the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content connects pure-function thinking, immutable data, higher-order functions and composition, recursion, and lazy evaluation, as well as reasoning about side effects and trade-offs when applying functional style in real-world Java software.

> **Example language:** Java 17 or higher to conveniently use `record`. Standard functional interfaces were introduced in Java 8. Short code blocks are **standalone** examples unless explicitly noted as part of the same class; complete examples in the application section can be placed in a single Java 17 file. A function passed via a functional interface object is **not automatically verified by Java to be a pure function**.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately identify a higher-order function: **taking a function**, **returning a function**, or **both**.
2. Distinguish higher-order functions from ordinary functions that only take data values.
3. Describe how Java uses **functional interfaces**, lambdas, and method references to represent behavior as a value.
4. Explain the signatures of `Function<T,R>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>`, `BiFunction<T,U,R>`, and `UnaryOperator<T>`.
5. Build generic functions that accept callbacks and **factory functions that return callbacks**.
6. Understand closures, **captured variables**, the *final/effectively final* rule, evaluation timing, and the lifetime of captured data.
7. Use `Function.compose`, `Function.andThen`, partial application, and currying with the correct direction and types.
8. Design callbacks that preserve purity when appropriate, and spot mutation/aliasing, I/O, and hidden errors.
9. Distinguish callbacks that run **immediately**, **lazily/deferred**, or **possibly multiple times**, especially in Streams and concurrent APIs.
10. Write tests for HOFs, function factories, and composition laws; weigh readability, boxing, allocation, and complexity.

## 2. What Is a Higher-Order Function?

Conceptually, an ordinary function might have the type:

\[
f:A\rightarrow B.
\]

A HOF that **accepts a function** might have the type:

\[
H:(A\rightarrow B)\rightarrow C,
\]

or accept both data and a function:

\[
H:\operatorname{List}(A)\times(A\rightarrow B)
\rightarrow\operatorname{List}(B).
\]

A HOF that **returns a function** might have the type:

\[
K:C\rightarrow(A\rightarrow B).
\]

For example, `map` accepts a function `A -> B` to transform every element; `multiplier(3)` returns a new function `x -> 3*x`.

~~~text
Function accepting a function:
  data A ------------+
                     |
  callback A -> B ---+---> HOF ---> result B

Function returning a function:
  config C ---> functionFactory ---> function A -> B
                                       |
                                 apply to A
                                       |
                                       v
                                       B
~~~

**Core indicator:** a **function** is part of the **interface** (parameter or return value) of the computation, not merely a helper call made internally inside the implementation.

## 3. How Does an Ordinary Function Differ from a HOF?

~~~java
static int square(int x) {
    return x * x;
}
~~~

`square` takes an integer and returns an integer. It is **not a HOF** merely because its body might call other methods.

~~~java
import java.util.function.IntUnaryOperator;

static int applyToFour(IntUnaryOperator operation) {
    return operation.applyAsInt(4);
}

int result = applyToFour(x -> x * x); // 16
~~~

`applyToFour` **is a HOF**, because its input `operation` is a function represented via `IntUnaryOperator`.

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator multiplyBy(int factor) {
    return x -> factor * x;
}

IntUnaryOperator triple = multiplyBy(3);
System.out.println(triple.applyAsInt(4)); // 12
~~~

`multiplyBy` **is a HOF**, because its return value is a function. This is also an example of a **closure**: the returned function remembers `factor`.

## 4. How Does Java Represent "Functions as Values"?

Java does not have direct function-type syntax like `int -> int` as some functional languages do. Instead, Java uses a **functional interface**: an interface with exactly **one abstract method intended as a lambda target** (excluding certain methods corresponding to `Object`).

~~~java
@FunctionalInterface
interface IntegerRule {
    int apply(int input);
}
~~~

Now we can create a behavioral value:

~~~java
IntegerRule doubleIt = x -> x * 2;
IntegerRule increment = x -> x + 1;

System.out.println(doubleIt.apply(5)); // 10
System.out.println(increment.apply(5)); // 6
~~~

A lambda can be assigned to a compatible **target type**:

~~~java
java.util.function.Function<String, Integer> length =
    String::length;
~~~

`String::length` is a **method reference**, behaviorally equivalent to `s -> s.length()`. Java **does not automatically turn an arbitrary method declaration into a function object**; a lambda or method reference requires a functional interface target context.

### What Does `@FunctionalInterface` Do?

The `@FunctionalInterface` annotation asks the compiler to check that the interface still meets SAM (*single abstract method*) requirements. The annotation is not required for an interface to actually be a functional interface, but it helps protect the contract during maintenance.

## 5. Key Standard Functional Interfaces

| Interface | Abstract method | Common meaning |
|---|---|---|
| `Function<T,R>` | `R apply(T value)` | Transformation `T -> R` |
| `UnaryOperator<T>` | `T apply(T value)` | Same-type transformation `T -> T` |
| `Predicate<T>` | `boolean test(T value)` | Condition `T -> boolean` |
| `Supplier<T>` | `T get()` | Creates/supplies a value `() -> T` |
| `Consumer<T>` | `void accept(T value)` | Accepts a value, returns no value |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | Two-parameter transformation |
| `BiPredicate<T,U>` | `boolean test(T a, U b)` | Two-parameter condition |
| `BinaryOperator<T>` | `T apply(T a, T b)` | Combines two values of the same type |
| `Runnable` | `void run()` | Action with no parameters |

Primitive variants such as `IntUnaryOperator`, `IntPredicate`, `ToLongFunction<T>`, `IntFunction<R>`, and `LongBinaryOperator` avoid unnecessary boxing in many numeric operations.

**Choose by semantics**, not arbitrarily. A condition should use `Predicate<T>`, a transformation should use `Function<T,R>`; if a call has no result and mainly produces effects, `Consumer<T>` expresses the contract more clearly than `Function<T,Void>`.

## 6. HOF Taking `Function`: Customizing Algorithms Without Duplicating Code

Suppose we want to apply a transformation to every string in a list.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> transformAll(
    List<T> input,
    Function<? super T, ? extends R> transform
) {
    List<R> output = new ArrayList<>(input.size());
    for (T item : input) {
        output.add(transform.apply(item));
    }
    return List.copyOf(output);
}
~~~

Using the same HOF with two callbacks:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

List<Integer> lengths =
    transformAll(names, String::length);

List<String> emphasized =
    transformAll(names, s -> s + "!");

System.out.println(lengths);    // [2, 4, 3]
System.out.println(emphasized); // [An!, Bình!, Chi!]
~~~

`transformAll` decides **how to traverse and collect**; the callback decides **how each element is transformed**. There is no need to write one loop for string lengths and a separate loop for appending exclamation marks.

**Limitation of the example:** `List.copyOf` rejects `null` elements. The current contract requires callbacks to return non-null results; if `null` is valid, choose a different container/policy. `List.copyOf` does not deep-copy mutable result objects.

## 7. Why Are Generics `<T,R>` Important?

With the signature:

~~~java
static <T, R> List<R> transformAll(
    List<T> input,
    Function<? super T, ? extends R> transform
);
~~~

we express three things:

1. `T` is the source element type.
2. `R` is the result type.
3. The transformation **is supplied from outside**, not hardcoded inside the HOF.

~~~text
List<String> + Function<String,Integer>
                  |
                  v
              List<Integer>

List<Integer> + Function<Integer,String>
                  |
                  v
              List<String>
~~~

### Meaning of `? super T` and `? extends R`

This applies generic variance rules:

- `Function<? super T,...>` can **consume** objects of type `T` or a supertype.
- `Function<...,? extends R>` can **produce** type `R` or a subtype.

Example:

~~~java
import java.util.function.Function;

Function<Object, String> describe =
    obj -> "value=" + obj;

List<String> result =
    transformAll(List.of(1, 2, 3), describe);
~~~

The HOF still works because `describe` accepts any `Integer` through `Object`. For simple applications, `Function<T,R>` is also enough, yet appropriate wildcards make generic reusable APIs more flexible.

## 8. HOF Taking `Predicate`: Passing a Selection Policy

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> items,
    Predicate<? super T> condition
) {
    List<T> selected = new ArrayList<>();
    for (T item : items) {
        if (condition.test(item)) {
            selected.add(item);
        }
    }
    return List.copyOf(selected);
}
~~~

Usage:

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> even = select(numbers, n -> n % 2 == 0);
List<Integer> large = select(numbers, n -> n > 3);

System.out.println(even);  // [2, 4, 6]
System.out.println(large); // [4, 5, 6]
~~~

`select` does not need to know what "even number" or "greater than 3" means. It only knows **how to apply a condition**.

**When should you not silently `filter`?** If this is a data-import step that needs per-row error reporting, `Predicate` only says **keep/drop** and cannot convey rejection reasons. When labeled errors are needed, the callback should return a type such as `Result<T,E>` or an evaluation object holding status and reason.

## 9. HOF Taking `BiFunction`: Combining Two Values

~~~java
import java.util.function.BiFunction;

static <A, B, R> R combineValues(
    A left,
    B right,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    return combine.apply(left, right);
}
~~~

Usage:

~~~java
int added = combineValues(10, 5, Integer::sum);

String label = combineValues(
    "Count", 3,
    (title, count) -> title + ": " + count
);

System.out.println(added); // 15
System.out.println(label); // Count: 3
~~~

This is a HOF because it **accepts a function**; not every HOF needs a collection or Stream.

## 10. `Supplier` and `Consumer`: Input Without Output, Output Without Input

`Supplier<T>` represents a call taking no arguments and returning `T`:

~~~java
import java.util.function.Supplier;

static <T> T obtain(Supplier<T> supplier) {
    return supplier.get();
}

String greeting = obtain(() -> "Hello");
~~~

`Consumer<T>` accepts a value and returns nothing:

~~~java
import java.util.function.Consumer;

static <T> void deliver(
    T item,
    Consumer<? super T> handler
) {
    handler.accept(item);
}

deliver("Saved", System.out::println);
~~~

Both `obtain` and `deliver` are HOFs. Yet their side-effect semantics **differ**:

- A `Supplier` might return a pure constant, or read a file/clock/RNG.
- A `Consumer` might log, update an object, send an HTTP request, or merely observe data.
- Java types only describe the **shape of the call**, without verifying purity.

In real systems, specify **how many times, when, on which thread, and how errors propagate** for callbacks.

## 11. HOF Returning a Function: Function Factory

Instead of passing a rule into an existing algorithm, we can **construct a rule from configuration**:

~~~java
import java.util.function.Function;

static Function<String, String> withPrefix(String prefix) {
    return value -> prefix + value;
}

Function<String, String> orderId =
    withPrefix("ORDER-");

System.out.println(orderId.apply("17")); // ORDER-17
System.out.println(orderId.apply("18")); // ORDER-18
~~~

`withPrefix` is a HOF **because it returns `Function<String,String>`**. The returned function is a **closure** that remembers `prefix` for future calls.

### Two Distinct Points in Time

~~~text
T₁: withPrefix("ORDER-") -> creates and returns a function.

T₂: orderId.apply("17") -> executes the created function.
~~~

Once `withPrefix` completes, the local parameter `prefix` is no longer in scope in the usual sense, yet the **captured value** remains referenced by the returned function object.

## 12. Function Factory from an Immutable Policy

~~~java
import java.util.function.LongUnaryOperator;

record DiscountPolicy(int percent) {
    DiscountPolicy {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "percent must be in [0,100]"
            );
        }
    }
}

static LongUnaryOperator discountUsing(DiscountPolicy policy) {
    return cents -> {
        if (cents < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        long reduction = Math.multiplyExact(
            cents, policy.percent()
        ) / 100;
        return Math.subtractExact(cents, reduction);
    };
}
~~~

Usage:

~~~java
LongUnaryOperator tenPercent =
    discountUsing(new DiscountPolicy(10));

System.out.println(tenPercent.applyAsLong(1_000)); // 900
~~~

`DiscountPolicy` is an immutable value object containing only an integer; the returned function uses a **determined value** instead of reading a mutable `globalDiscountRate` variable.

**Arithmetic note:** because `cents * percent` can overflow `long`, the example uses `Math.multiplyExact` to fail fast rather than silently producing an incorrect number. For real monetary calculations or large numeric domains, decide on rounding, `BigDecimal`/`BigInteger`, or error-typed results. Do not let "function returning function" distract from arithmetic constraints.

## 13. Closures: Which Environment Does a Function Remember?

In Java:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addOffset(int offset) {
    return value -> value + offset;
}
~~~

`offset` is a **captured local variable**. When called:

~~~java
IntUnaryOperator plusFive = addOffset(5);
IntUnaryOperator plusNine = addOffset(9);

System.out.println(plusFive.applyAsInt(3)); // 8
System.out.println(plusNine.applyAsInt(3)); // 12
~~~

The two closures have **different configurations** and are passed/held as independent behavioral values.

### `final` and Effectively Final

A local variable captured in a lambda must be `final` or **effectively final** (never reassigned after initialization).

~~~java
int offset = 5;
IntUnaryOperator add = value -> value + offset;

// offset = 6; // Does not compile once offset is captured.
~~~

Writing the `final` keyword is not strictly required; the essential rule is that code **does not reassign the variable**. This is Java's rule for local variables; **it does not mean the object pointed to by that reference becomes immutable**.

## 14. Capturing a Mutable Reference: Effectively Final Is Not Enough

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> source = new ArrayList<>(List.of("A"));
Supplier<Integer> sizeLater = () -> source.size();

System.out.println(sizeLater.get()); // 1
source.add("B");
System.out.println(sizeLater.get()); // 2
~~~

The local variable `source` **is not reassigned**, so capturing it is legal. However, the captured `ArrayList` object **is still mutable**. Two calls with the same empty argument list return different results.

This is a **hidden dependency inside the closure**, similar to reading a mutable global variable. It can also cause data races if multiple threads mutate/read the list without synchronization.

To take a fixed snapshot:

~~~java
List<String> capturedSnapshot = List.copyOf(source);
Supplier<Integer> stableSize = capturedSnapshot::size;

source.add("C");
System.out.println(stableSize.get()); // Still 2.
~~~

`List.copyOf` snapshots only the structure; since the example uses immutable `String` elements, the result is meaningfully stable. If elements are mutable and the callback reads their properties, **deep immutability** must be enforced.

## 15. Closures Can Extend Data Lifetimes

A function factory does not need to store source code physically, yet the returned callback object can retain **references to captured data**.

~~~java
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> memberOf(List<String> allowed) {
    List<String> snapshot = List.copyOf(allowed);
    return snapshot::contains;
}
~~~

`memberOf` returns a predicate that stays stable even if the original source is later modified. In exchange:

- `snapshot` stays reachable as long as the callback stays alive.
- A long-cached callback can indirectly retain a large collection.
- Each call to `contains` on a list can require \(O(n)\) linear search.
- If frequent lookups are needed, capture `Set.copyOf(allowed)` instead of a list, depending on duplicate and equality rules.

**Immutability is not free in memory:** check how long the callback lives and how much data it retains.

## 16. Composing Two Functions: `andThen` and `compose`

Given:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

the composition is:

\[
(g\circ f)(x)=g(f(x)).
\]

In Java, `Function.andThen` runs the left-hand function **first**, followed by the supplied function:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper =
    value -> value.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
    trim.andThen(upper).andThen(length);

System.out.println(pipeline.apply("  xin chào  ")); // 8
~~~

`"xin chào"` has 8 `char` values in this example. `String.length()` counts **UTF-16 code units**, not user-perceived grapheme clusters in every language; if counting user-visible characters is required, use a different Unicode contract.

`compose` runs the **argument function first**:

~~~java
Function<String, String> sameNormalization =
    upper.compose(trim);

System.out.println(
    sameNormalization.apply("  abc  ")
); // ABC
~~~

### Seeing Execution Order Clearly

~~~text
trim.andThen(upper) : input -> trim -> upper
upper.compose(trim) : input -> trim -> upper
~~~

**Do not misread the direction:** `f.andThen(g)` and `g.compose(f)` express the same execution order.

## 17. Composition Has Algebraic Laws

For pure, total, type-matching functions:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

This is the **associativity law** of function composition. Example:

~~~java
import java.util.function.Function;

Function<Integer, Integer> plusTwo = x -> x + 2;
Function<Integer, Integer> timesThree = x -> x * 3;
Function<Integer, String> label = x -> "value=" + x;

Function<Integer, String> leftGrouped =
    plusTwo.andThen(timesThree).andThen(label);

Function<Integer, String> rightGrouped =
    plusTwo.andThen(timesThree.andThen(label));

System.out.println(leftGrouped.apply(4));  // value=18
System.out.println(rightGrouped.apply(4)); // value=18
~~~

Note that Java provides:

~~~java
Function<Integer, Integer> identity = Function.identity();
int unchanged = identity.apply(7); // 7
~~~

The identity function satisfies:

\[
f\circ id=f=id\circ f
\]

in terms of **value behavior** over the appropriate domain. Do not use `==` between two lambda objects to check mathematical identity.

### Warning When Callbacks Have Effects

If a callback logs, mutates state, or reads a mutable source, composition laws must be interpreted over **observable behavior including effects and exceptions**, not merely return values. Changing **call order or call count** while optimizing a pipeline is forbidden if it breaks the effect contract.

## 18. Writing a Generic HOF for Composition

We can write our own HOF that takes **two functions** and **returns a function**:

~~~java
import java.util.function.Function;

static <A, B, C> Function<A, C> pipe(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    return input -> second.apply(first.apply(input));
}
~~~

Usage:

~~~java
Function<String, Integer> trimThenLength =
    pipe(String::trim, String::length);

System.out.println(trimThenLength.apply("  ABC  ")); // 3
~~~

`pipe` **simultaneously**:

1. **Accepts functions** `first` and `second`.
2. **Returns a function** `input -> ...`.

The output type `B` of `first` must be compatible with the input type `B` of `second`. The compiler helps enforce this rule.

### Do You Always Need a Custom `pipe`?

No. `Function.andThen` and `compose` already cover most cases. Create a custom helper only if it genuinely improves the API—for instance, enforcing a module-wide convention or standardizing an error policy. A generic helper that merely renames `andThen` can make code harder to follow.

## 19. Partial Application: Fixing Some Parameters

*Partial application* turns a multi-parameter calculation into a new function where **some parameters are already fixed**.

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
    BiFunction<? super A, ? super B, ? extends R> operation,
    A fixedA
) {
    return b -> operation.apply(fixedA, b);
}
~~~

Example:

~~~java
BiFunction<String, String, String> join =
    (prefix, value) -> prefix + value;

Function<String, String> withTicketPrefix =
    bindFirst(join, "TICKET-");

System.out.println(withTicketPrefix.apply("007")); // TICKET-007
~~~

`join` remains a two-parameter operation. `bindFirst` returns a single-parameter function with `fixedA` already bound.

### Connection to Function Factories

`withPrefix(prefix)` from earlier is itself a **directly written form of partial application**, because the new function remembers the `prefix` parameter.

**This does not mean Java already ran the prefix logic when creating the function:** string concatenation happens when the callback's `apply` is called.

## 20. Currying Differs from Partial Application

*Currying* converts a multi-parameter function into a **chain of single-parameter functions**.

\[
f:(A,B)\rightarrow C
\]

is converted into:

\[
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> operation
) {
    return a -> b -> operation.apply(a, b);
}
~~~

Example:

~~~java
BiFunction<Integer, Integer, Integer> add =
    Integer::sum;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    curry(add);

Function<Integer, Integer> addTen = curriedAdd.apply(10);

System.out.println(addTen.apply(5));  // 15
System.out.println(curriedAdd.apply(3).apply(4)); // 7
~~~

| Concept | Transformation | Key note |
|---|---|---|
| Currying | `(A,B)->C` into `A->(B->C)` | Changes function type shape |
| Partial application | Fixes one or more parameters | Yields a function with fewer parameters |
| Closure | Function that can carry captured environment | Environment may be immutable or mutable |
| Composition | Connects `A->B` and `B->C` | Result is `A->C` |

Currying and partial application often go together: after currying, calling `curriedAdd.apply(10)` performs **partial application** to obtain `addTen`.

## 21. Functions Returning `Predicate` from Configuration

A practical scenario is creating filter conditions from parameters:

~~~java
import java.util.function.Predicate;

record Employee(String name, int age, String team) {}

static Predicate<Employee> olderThan(int minimumAge) {
    return employee -> employee.age() > minimumAge;
}

static Predicate<Employee> inTeam(String team) {
    return employee -> team.equals(employee.team());
}
~~~

Usage:

~~~java
List<Employee> employees = List.of(
    new Employee("An", 30, "Platform"),
    new Employee("Bình", 22, "Platform"),
    new Employee("Chi", 35, "Data")
);

Predicate<Employee> seniorPlatform =
    olderThan(25).and(inTeam("Platform"));

List<Employee> selected = employees.stream()
    .filter(seniorPlatform)
    .toList();

System.out.println(selected.size()); // 1
System.out.println(selected.get(0).name()); // An
~~~

Here, `olderThan(25)` and `inTeam("Platform")` **return functions**, while `Predicate.and` **takes another predicate and returns a new predicate**. This forms a clean chain of connected HOFs.

### Boolean Rules and Short-Circuiting

`Predicate.and` and `Predicate.or` express conditional combinations and **short-circuit** by contract: `and` does not test the second predicate if the first is `false`; `or` does not test the second if the first is `true`.

With pure predicates, this is a natural way to express logic. With predicates containing side effects, **how many times a callback runs** can depend on the outcome of preceding predicates.

## 22. `UnaryOperator` Factory: Creating Configured Transformations

~~~java
import java.util.function.UnaryOperator;

static UnaryOperator<String> normalizedWithPrefix(
    String prefix
) {
    String safePrefix =
        java.util.Objects.requireNonNull(prefix, "prefix");

    return value ->
        safePrefix + value.trim().toUpperCase(
            java.util.Locale.ROOT
        );
}
~~~

Usage:

~~~java
UnaryOperator<String> productCode =
    normalizedWithPrefix("SKU-");

System.out.println(productCode.apply(" a-12 ")); // SKU-A-12
~~~

`UnaryOperator<T>` is a specialization of `Function<T,T>`, suitable when **input and output share the same type**.

**Note:** `safePrefix` is an immutable `String` being captured; if a mutable `StringBuilder` were passed and captured directly, results could change over time and the purity contract would weaken.

## 23. HOF Accepting a Callback and Returning a Callback: Decorator Pattern

A *decorator* takes an original function and returns a new function with added behavior:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, R> Function<A, R> requireNonNullResult(
    Function<? super A, ? extends R> original
) {
    Objects.requireNonNull(original, "original");
    return input -> Objects.requireNonNull(
        original.apply(input),
        "callback returned null"
    );
}
~~~

Usage:

~~~java
Function<String, Integer> safeLength =
    requireNonNullResult(String::length);

System.out.println(safeLength.apply("abc")); // 3
~~~

Decorators can be used to:

- Check for non-null results.
- Measure latency in the observability layer.
- Apply retry policies with appropriate idempotency conditions.
- Add tracing at system boundaries.
- Standardize error contracts.

**Purity distinction:** a null-checking decorator writes no external state; a logging/metrics decorator **has side effects**. Wrapping a pure function in an I/O decorator does not keep the resulting function pure.

## 24. How Many Times Does a HOF Invoke a Callback?

A HOF must clearly state **callback invocation behavior** when it matters.

~~~java
import java.util.function.Supplier;

static <T> T chooseOnce(
    boolean chooseFirst,
    Supplier<T> first,
    Supplier<T> second
) {
    return chooseFirst ? first.get() : second.get();
}
~~~

With `chooseOnce`:

- Exactly **one** supplier is called once during normal execution.
- The other supplier **is not called**.
- Creating the lambdas does not mean both inner values have been computed.

~~~java
String value = chooseOnce(
    true,
    () -> "primary",
    () -> {
        throw new IllegalStateException("unused");
    }
);

System.out.println(value); // primary
~~~

If the two `Supplier<T>` parameters were replaced by two precomputed `T` values when calling the method, Java would evaluate both argument expressions under Java's eager semantics; that is a different contract.

### Invocation Schedule Must Be Treated as Part of Design

For callbacks with I/O or mutation, ask:

1. Is the callback called 0, 1, or many times?
2. Is it called again on retry?
3. Can it run concurrently?
4. If it throws an exception, does the HOF catch, translate, retry, or halt?
5. Is the callback stored to be called later?

Never leave API users guessing.

## 25. HOFs and Lazy Evaluation

Some HOFs **call callbacks immediately**, while others **defer**:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .map(number -> number * 10);

// map builds an intermediate pipeline; results do not need to be computed yet.

List<Integer> result = pipeline.toList();
System.out.println(result); // [10, 20, 30]
~~~

Streams execute many intermediate operations **lazily**. Depending on the terminal operation, the runtime may optimize or short-circuit:

~~~java
long count = List.of(1, 2, 3).stream()
    .map(value -> value * 10)
    .count(); // 3
~~~

`count` can compute the result from the source size **without executing the mapper** when the element count is known and the transformation does not change cardinality.

**Consequence:** never put mandatory business actions like sending emails or recording audit logs inside `map` or `peek` and assume the callback is guaranteed to run for every element. Pure transformation functions can be optimized away/skipped without altering the value result.

## 26. HOF Taking a Producer Should Not Call `Supplier` Twice

Anti-pattern:

~~~java
// Anti-pattern if the supplier reads the clock, random, or I/O:
// static <T> T getTwiceAndChoose(Supplier<T> source) {
//     T first = source.get();
//     T second = source.get();
//     return second;
// }
~~~

If callers understand `Supplier<T>` as "supplying a single consistent value," they may be surprised if the callback is invoked twice and reads two different values.

A HOF that obtains the value exactly once:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <T, R> R useOneValue(
    Supplier<? extends T> source,
    Function<? super T, ? extends R> transform
) {
    T value = source.get();
    return transform.apply(value);
}
~~~

~~~java
int length = useOneValue(
    () -> "Java",
    String::length
);
System.out.println(length); // 4
~~~

The HOF takes **two callbacks with distinct roles**: one produces a value, and the other transforms that value. This design also clarifies **order**: call the supplier once, then the mapper once on success.

## 27. HOFs and Error Handling: `Function` Has No Checked `throws`

`Function<T,R>.apply` does not declare checked exceptions:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

// DOES NOT COMPILE directly without handling IOException:
// List<String> contents = paths.stream()
//     .map(Files::readString)
//     .toList();
~~~

Approaches include:

- Perform I/O in the **imperative shell**, converting contents into value objects for the core.
- Define a custom functional interface with `throws IOException` if the contract is an I/O operation.
- Return an error-carrying type (`Result<T,E>`) if failures must be represented as data for the caller to compose.
- Use unchecked exceptions when that is an explicit API contract—never "swallow" checked exceptions with `null` or an ambiguous default value.

Custom interface example:

~~~java
@FunctionalInterface
interface CheckedFunction<T, R> {
    R apply(T value) throws IOException;
}

static <T, R> List<R> mapChecked(
    List<T> input,
    CheckedFunction<? super T, ? extends R> mapper
) throws IOException {
    List<R> output = new java.util.ArrayList<>();
    for (T item : input) {
        output.add(mapper.apply(item));
    }
    return List.copyOf(output);
}
~~~

Calling `mapChecked(paths, Files::readString)` can be valid when `paths` is a `List<Path>`. If one read fails, the function **stops and propagates `IOException` out**; partial results in the local list are not returned. However, I/O effects that already occurred **do not automatically roll back**. The function is still a **HOF**, though not a pure function when the mapper performs I/O.

## 28. `Function<T,R>` Does Not Automatically Handle `Optional` or `Result`

Signature:

~~~java
Function<String, Integer> parsePort =
    Integer::parseInt;
~~~

This function can throw `NumberFormatException` on bad input, even though the `Function` type only mentions returning `Integer`.

A parsing function representing **the absence of a normal value**:

~~~java
import java.util.OptionalInt;

static OptionalInt tryParsePort(String text) {
    try {
        int port = Integer.parseInt(text);
        return port >= 1 && port <= 65535
            ? OptionalInt.of(port)
            : OptionalInt.empty();
    } catch (NumberFormatException ex) {
        return OptionalInt.empty();
    }
}
~~~

The example intentionally treats every invalid-port case as an **absent** value. If the caller needs to know reasons like `NOT_NUMBER`, `OUT_OF_RANGE`, etc., return a **typed/labeled error** structure such as `Result<Port,PortError>`.

### HOFs vs. Error APIs

A HOF can accept `Function<A,Optional<B>>` or `Function<A,Result<B,E>>`; you must use **the right `map`/`flatMap` for the context** when composing, rather than discarding errors via `Optional.empty()` or throwing arbitrary exceptions.

**Higher-order functions** are a way of **accepting/returning functions**; **Functors/Monads** are abstractions with specific laws for mapping/chaining contextual computations. The two concepts are related, not identical.

## 29. Case Study: A Pricing Rule Built from Configuration

Suppose a system calculates **promotional quotes** from a list of orders. Requirements:

1. Select only orders that are approved and meet a minimum threshold.
2. Compute discounts according to a percentage policy.
3. Leave original orders unchanged: quoting must not mutate source objects.
4. Allow **pre-building a processing function** for a 10% campaign and applying it across multiple batches.
5. Make it easy to swap the selection condition or discount function without rewriting loops.

Conceptual components:

~~~text
Promotion policy (immutable)
     |
     +----> eligibleFor(policy)
     |         -> Predicate<Order>
     |
     +----> quoteWith(policy)
               -> Function<Order,QuotedOrder>

Predicate<Order> + Function<Order,QuotedOrder>
                |
                v
       buildBatchProcessor(...)
                |
                v
    Function<List<Order>,List<QuotedOrder>>
                |
             apply(batch)
                |
                v
         List<QuotedOrder>
~~~

This illustrates both **HOFs accepting functions** and **HOFs returning functions** in the same design.

## 30. Input, Policy, and Result Data Types

In the example:

~~~java
record Order(String id, long subtotalCents, boolean approved) {}

record Promotion(int percent, long minimumCents) {}

record QuotedOrder(
    String id,
    long originalCents,
    long finalCents
) {}
~~~

These records serve as **value objects** without setters. In the complete example, constructors validate:

- ID is non-null and non-blank.
- `subtotalCents >= 0`.
- `0 <= percent <= 100`.
- `minimumCents >= 0`.

The `long` type represents **smallest currency units** (cents), avoiding `double` for money; rounding is documented explicitly.

**Clear output modeling:** `QuotedOrder` keeps both original and discounted amounts rather than overwriting the input order's `subtotalCents` field, avoiding mixing up "original amount" with "calculated quote."

## 31. Complete Java 17 Code: `PromotionPipelineDemo`

The block below can be placed in a file named `PromotionPipelineDemo.java`. It contains all imports, types, HOFs, and a `main` method to run standalone.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Predicate;

public final class PromotionPipelineDemo {
    private PromotionPipelineDemo() {}

    record Order(String id, long subtotalCents, boolean approved) {
        Order {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || subtotalCents < 0) {
                throw new IllegalArgumentException("invalid order");
            }
        }
    }

    record Promotion(int percent, long minimumCents) {
        Promotion {
            if (percent < 0 || percent > 100
                    || minimumCents < 0) {
                throw new IllegalArgumentException(
                    "invalid promotion"
                );
            }
        }
    }

    record QuotedOrder(
        String id,
        long originalCents,
        long finalCents
    ) {}

    // HOF returning a predicate function based on captured policy.
    static Predicate<Order> eligibleFor(Promotion promotion) {
        Objects.requireNonNull(promotion, "promotion");
        return order -> order.approved()
            && order.subtotalCents() >= promotion.minimumCents();
    }

    // HOF returning a transformation function without mutating Order.
    static Function<Order, QuotedOrder> quoteWith(
        Promotion promotion
    ) {
        Objects.requireNonNull(promotion, "promotion");
        return order -> {
            BigInteger original =
                BigInteger.valueOf(order.subtotalCents());
            BigInteger reduction = original
                .multiply(BigInteger.valueOf(promotion.percent()))
                .divide(BigInteger.valueOf(100));
            BigInteger afterDiscount =
                original.subtract(reduction);

            return new QuotedOrder(
                order.id(),
                order.subtotalCents(),
                afterDiscount.longValueExact()
            );
        };
    }

    // HOF accepting Predicate and Function to process a batch.
    static <A, B> List<B> transformSelected(
        List<A> items,
        Predicate<? super A> keep,
        Function<? super A, ? extends B> transform
    ) {
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(keep, "keep");
        Objects.requireNonNull(transform, "transform");

        return items.stream()
            .filter(keep)
            .map(transform)
            .toList();
    }

    // HOF that both accepts two functions and returns a batch-processing function.
    static <A, B> Function<List<A>, List<B>> buildBatchProcessor(
        Predicate<? super A> keep,
        Function<? super A, ? extends B> transform
    ) {
        Objects.requireNonNull(keep, "keep");
        Objects.requireNonNull(transform, "transform");
        return items -> transformSelected(items, keep, transform);
    }

    public static void main(String[] args) {
        List<Order> batch = List.of(
            new Order("A", 1_000, true),
            new Order("B", 400, true),
            new Order("C", 500, false),
            new Order("D", 1_500, true)
        );

        Promotion tenPercent = new Promotion(10, 500);

        Function<List<Order>, List<QuotedOrder>> campaign =
            buildBatchProcessor(
                eligibleFor(tenPercent),
                quoteWith(tenPercent)
            );

        List<QuotedOrder> quotes = campaign.apply(batch);
        quotes.forEach(System.out::println);

        // Same function factory, reusing the policy on another batch.
        List<QuotedOrder> next = campaign.apply(List.of(
            new Order("E", 2_000, true)
        ));
        System.out.println(next);
    }
}
~~~

Main output:

~~~text
QuotedOrder[id=A, originalCents=1000, finalCents=900]
QuotedOrder[id=D, originalCents=1500, finalCents=1350]
[QuotedOrder[id=E, originalCents=2000, finalCents=1800]]
~~~

Orders `B` (below minimum) and `C` (not approved) **do not** appear. The order `A` then `D` is preserved because the source is a `List` with an encounter order and the pipeline does not alter that order.

### Rounding Rule

Here the discount is computed as:

\[
discount=\left\lfloor\frac{originalCents\times percent}{100}\right\rfloor.
\]

`BigInteger` ensures the multiplication does not overflow; `divide(100)` for non-negative values truncates to the integer part per the exercise policy; the discounted result remains within the `long` range when inputs are valid and `percent` is `0–100`.

**Do not treat this as a universal financial rule.** Production systems may need different rounding policies, taxes, currencies, discount caps, and many additional business rules.

## 32. Separating Both HOF Directions in the Case Study

Classification of each function:

| Method | Accepts a function? | Returns a function? | Role |
|---|---|---|---|
| `eligibleFor(Promotion)` | No | Yes (`Predicate<Order>`) | Creates condition |
| `quoteWith(Promotion)` | No | Yes (`Function<Order,QuotedOrder>`) | Creates calculation |
| `transformSelected(List,Predicate,Function)` | Yes | No | Traverses, filters, and maps |
| `buildBatchProcessor(Predicate,Function)` | Yes | Yes | Builds reusable workflow |
| `campaign.apply(batch)` | Not a factory | No | Invokes the created function |

**Important point:** A **function object** can be stored in a variable and applied multiple times. Calling **`apply`** on that object **does not define a new HOF**. A HOF is a method whose **parameter or return types include a function**.

## 33. Why Can the Example Pipeline Be Reasoned About as a Pure Transformation?

Over the **valid input domain**:

- `Promotion` is a record containing only two integers and is immutable.
- `Order` contains a `String` and primitives, with no mutable child references.
- `eligibleFor` only reads the supplied input.
- `quoteWith` only computes with `BigInteger`, constructing a new `QuotedOrder`.
- `transformSelected` does not mutate the source list or the orders.
- `Stream.toList()` returns an unmodifiable result list.

Given the same stable batch and the same promotion, results can be compared **by value** using `record.equals` and `List.equals`.

However:

- If a callback passed into `buildBatchProcessor` is a lambda that writes to a DB or reads the clock, the workflow **is no longer pure**.
- `Order`/`Promotion` constructors can throw exceptions on invalid inputs; distinguish **values on the valid domain** from error representation if total functions are desired.
- Callbacks could be swapped by callers for a function that does not return the same value across invocations.

**HOFs allow plugging in behavior; they do not prove every plugged-in behavior is safe.**

## 34. Testing Both Function-Taking and Function-Returning Methods

Place these checks in `PromotionPipelineDemo`:

~~~java
static void verifyFactories() {
    Promotion policy = new Promotion(10, 500);
    Order approved = new Order("A", 1_000, true);

    Predicate<Order> eligibility = eligibleFor(policy);
    Function<Order, QuotedOrder> quote = quoteWith(policy);

    if (!eligibility.test(approved)) {
        throw new AssertionError("eligibility error");
    }

    QuotedOrder result = quote.apply(approved);
    QuotedOrder expected = new QuotedOrder("A", 1_000, 900);
    if (!expected.equals(result)) {
        throw new AssertionError("factory result error");
    }
}

static void verifyBatchProcessor() {
    Promotion policy = new Promotion(10, 500);
    List<Order> orders = List.of(
        new Order("A", 1_000, true),
        new Order("B", 400, true),
        new Order("C", 700, false)
    );

    Function<List<Order>, List<QuotedOrder>> operation =
        buildBatchProcessor(
            eligibleFor(policy),
            quoteWith(policy)
        );

    List<QuotedOrder> first = operation.apply(orders);
    List<QuotedOrder> second = operation.apply(orders);

    if (!first.equals(second)) {
        throw new AssertionError("non-deterministic result");
    }
    if (!first.equals(List.of(
            new QuotedOrder("A", 1_000, 900)
        ))) {
        throw new AssertionError("unexpected batch output");
    }
    if (orders.size() != 3
            || orders.get(0).subtotalCents() != 1_000) {
        throw new AssertionError("source modified");
    }
}
~~~

In real projects, use JUnit and also test **boundaries**:

- `subtotalCents == minimumCents`.
- `percent == 0` and `percent == 100`.
- `subtotalCents == 0` when `minimum` is `0`.
- `subtotalCents == Long.MAX_VALUE` to avoid overflow bugs.
- Empty input.
- Impure callbacks to confirm whether the contract allows/forbids side effects.

## 35. Testing Composition Laws on Real Inputs

With three pure functions:

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;
Function<Integer, String> h = x -> "v=" + x;
~~~

We check:

~~~java
Function<Integer, String> left =
    f.andThen(g).andThen(h);
Function<Integer, String> right =
    f.andThen(g.andThen(h));

for (int x = -100; x <= 100; x++) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("composition associativity");
    }
}
~~~

Checking equivalence over 201 values is not a **general mathematical proof**. Yet it is a useful regression test; add property-based testing to generate many in-domain inputs, overflow/exception bounds, and error branches where applicable.

### Do Not Test Using Reference Identity

~~~java
Function<Integer, Integer> a = x -> x + 1;
Function<Integer, Integer> b = x -> x + 1;

// a == b does not test whether two functions share semantics!
~~~

`Function.equals` also **has no contract** checking whether two functions yield equal outputs for every input. For lambdas like these, compare **behavior on test datasets** or prove laws from definitions.

## 36. HOFs in `Stream`, `Optional`, and `Comparator`

Familiar APIs express HOFs through their signatures:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

List<String> codes = List.of("BBB", "A", "CC");

List<Integer> lengths = codes.stream()
    .map(String::length)                  // Takes Function.
    .toList();                            // [3, 1, 2]

Optional<String> firstLong = codes.stream()
    .filter(code -> code.length() > 2)    // Takes Predicate.
    .findFirst();                         // Optional[BBB]

Comparator<String> byLength =
    Comparator.comparingInt(String::length);
    // Factory taking ToIntFunction and returning Comparator.

List<String> ordered = codes.stream()
    .sorted(byLength)
    .toList();                            // [A, CC, BBB]
~~~

`Comparator.comparingInt` is also a **HOF returning a behavioral object**. The comparator can then be passed into `sorted` or `List.sort`.

### Comparators Can Be Composed

~~~java
Comparator<String> byLengthThenLexicographic =
    Comparator.comparingInt(String::length)
        .thenComparing(Comparator.naturalOrder());
~~~

`thenComparing` takes another comparator and returns a new comparator, yet sorting a mutable list with `List.sort` can still mutate that list. **Using a HOF does not make mutation vanish automatically.**

## 37. HOFs with `reduce` and Associativity

`Stream.reduce` is a HOF because it takes a combining function:

~~~java
int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

For reductions that may be split and combined in parallel, the operator must satisfy appropriate **identity** and **associativity** laws.

~~~java
int difference = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Subtraction is **not** a reduction operation with a proper identity element and associativity:

\[
(10-3)-2=5\ne10-(3-2)=9.
\]

Depending on how chunks are split and merged, the reduction result can vary. A HOF lets you pass a combining function, yet **the caller is responsible for ensuring the laws** required by the API.

### Mutable Reduction

Do not pass the same mutable `ArrayList` as the identity of `reduce` and mutate it inside the accumulator; for building mutable containers, use `collect` with a supplier creating isolated state, an accumulator, and a contract-compliant combiner.

## 38. HOFs with `Comparator`: Contracts Go Beyond Syntax

A comparator must satisfy requirements such as sign antisymmetry, transitivity, and compatibility with the expected ordering.

Anti-pattern:

~~~java
Comparator<Integer> bad = (a, b) -> a - b;
~~~

`a - b` can overflow `int`, breaking the ordering.

Better:

~~~java
Comparator<Integer> good = Integer::compare;
~~~

HOFs like `Comparator.comparing`, `thenComparing`, and `sorted` produce very clean code, **but cannot compensate for mathematical bugs inside the callback**.

### HOFs and Domain Correctness

A function passed to an API does not just need to be **Java type-correct**. It may need contracts for **no side effects**, **associativity**, **ordering**, **determinism**, **thread safety**, or **idempotency** depending on context. Always read the **semantics of the callback-accepting API**, not just its signature.

## 39. HOFs and Recursive Structures

An ordinary recursive function:

~~~java
static int sum(int[] values, int index) {
    return index >= values.length
        ? 0
        : values[index] + sum(values, index + 1);
}
~~~

We can factor out the combination step into a **function parameter**:

~~~java
import java.util.function.IntBinaryOperator;

static int foldFrom(
    int[] values,
    int index,
    int initial,
    IntBinaryOperator combine
) {
    if (index >= values.length) {
        return initial;
    }
    return combine.applyAsInt(
        values[index],
        foldFrom(values, index + 1, initial, combine)
    );
}
~~~

~~~java
int total = foldFrom(
    new int[] {1, 2, 3},
    0,
    0,
    Integer::sum
); // 6
~~~

**Important note:** this is a **right fold** (combining an element with the recursive result from the tail), not a general `left fold` for every operator. Java does not guarantee tail-call optimization; very large inputs can cause `StackOverflowError`. In production, loops or `Stream.reduce` are more appropriate when stack depth must be bounded.

HOFs separate the combination rule from traversal, yet **do not automatically solve memory/recursion-depth issues**.

## 40. HOFs in Interface Design and Dependency Injection

Instead of a service depending directly on a concrete implementation:

~~~java
// No need to depend directly on a payment gateway
// just to check a calculation rule.
~~~

We can accept a calculation strategy:

~~~java
import java.util.function.Function;

record Invoice(long cents) {}

static long calculateTotal(
    Invoice invoice,
    Function<Invoice, Long> rule
) {
    return rule.apply(invoice);
}
~~~

~~~java
long total = calculateTotal(
    new Invoice(1_000),
    invoice -> invoice.cents() + 100
);
~~~

This is **dependency injection via functions**, well-suited when the dependency is **a small, clear behavior**. Not every large dependency should be forced into `Function<Object,Object>`. If there are multiple business operations, resource lifecycles, retries, transactions, or several related methods, a **dedicated interface** can make more sense.

### Passing an Object, a Function, or a Read-Only Environment

All three approaches can be reasonable:

- Precomputed data parameters: simplest for a **functional core**.
- Functional interface: suitable for **a single transformation rule** or strategy choice.
- A read-only environment object: suitable when many dependencies belong to one context, though mutability of nested objects must be checked.

Pick the approach that makes the **contract easiest to read**, rather than forcing lambda style at any cost.

## 41. HOFs and Memoization: Remembering a Function's Results

*Memoization* is a classic example of a HOF that **takes a function and returns a function**. When an expensive pure computation is called repeatedly with the same input, the returned function can use a cache to avoid recomputing:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

static <A, B> Function<A, B> memoize(
    Function<? super A, ? extends B> original
) {
    Objects.requireNonNull(original, "original");
    Map<A, B> cache = new ConcurrentHashMap<>();
    return input -> cache.computeIfAbsent(
        Objects.requireNonNull(input, "input"),
        key -> Objects.requireNonNull(
            original.apply(key), "result"
        )
    );
}
~~~

Example:

~~~java
Function<Integer, Integer> expensive = n -> n * n;
Function<Integer, Integer> cached = memoize(expensive);

System.out.println(cached.apply(12)); // 144
System.out.println(cached.apply(12)); // 144
~~~

**Conditions for semantically safe caching:**

- Inputs have stable `equals`/`hashCode` while stored in the cache.
- The original function yields the **same observable result** for the same input.
- Outputs are not mutated unexpectedly or copied per contract.
- Retaining the cache stays within memory budgets, or an eviction policy exists.
- `null` and exceptions have explicit policies. The example above **rejects `null`** and does not cache failures or `null`.

### Value-Level Purity vs. Implementation State

The callback `cached` has **internal mutable cache state**, so you should not claim it is "stateless" at the implementation level. However, if the cache is completely encapsulated, keys/values are stable, and callers observe only outputs, you can preserve **value equivalence** with the original function.

`ConcurrentHashMap.computeIfAbsent` has its own contract regarding concurrency, mapping functions, and reentrancy; do not put a non-idempotent I/O call inside the callback just because the cache uses a thread-safe map. An unbounded cache like the example can also retain many keys/values in the heap longer than expected.

## 42. Callbacks Can Be Re-invoked Under Contention or Retries

`AtomicReference.updateAndGet` accepts `UnaryOperator<T>`, making it a HOF:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> balance =
    new AtomicReference<>(100);

balance.updateAndGet(current -> current + 10);
System.out.println(balance.get()); // 110, assuming no other writers.
~~~

When multiple threads contend, the update callback of `updateAndGet` **can be called again** if the previous compare-and-set attempt failed. Therefore:

~~~java
// ANTI-PATTERN:
// balance.updateAndGet(current -> {
//     paymentGateway.charge(10); // Can be called multiple times!
//     return current + 10;
// });
~~~

The passed transformation should **have no business side effects** and be safe to recompute.

In HTTP retries, transactions, job scheduling, or event handling, HOFs may also invoke callbacks **multiple times** per their protocols. Never apply one blanket assumption across all APIs: `chooseOnce` above calls only one branch; `Stream.map` is lazy; `AtomicReference.updateAndGet` retries under CAS.

**Reading the callback contract** is an essential part of HOF design.

## 43. Functions Are Not Automatically Thread-Safe

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger();
Function<Integer, Integer> countingSquare = value -> {
    counter.incrementAndGet();
    return value * value;
};
~~~

This is a side-effecting callback, even though incrementing `AtomicInteger` is thread-safe. The callback's return value is still the square, yet **how many times the counter increments depends on callback executions**; overall observable logic is no longer pure.

Even more dangerous:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * n)
    .forEach(output::add); // ANTI-PATTERN: shared ArrayList.
~~~

Parallel execution can cause data races, lost items, or unexpected ordering. Use instead:

~~~java
List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * n)
    .toList();
~~~

With a `List` source having encounter order, `toList` preserves result ordering, without **guaranteeing per-element callback execution order**.

**Conclusion:** a HOF taking a callback is only safe in parallel when **source, callback, accumulator, side effects, and API contracts** all align. Having a higher-order function does not automatically allow safe multithreading.

## 44. HOFs in Events and Scheduling: Callbacks Can Live Very Long

An event handler registered today might run at a completely different time:

~~~java
import java.util.function.Consumer;

static Consumer<String> labeledHandler(String label) {
    return value -> System.out.println(label + ": " + value);
}

Consumer<String> auditHandler =
    labeledHandler("AUDIT");

// A hypothetical EventBus may retain auditHandler to invoke later.
~~~

`labeledHandler` returns a console-printing callback, so the **function factory** can compute purely when creating the callback, while the **returned callback** has side effects when executed. Do not confuse:

- **Creating a function.**
- **Running that function.**
- **Storing the function to call later.**
- **Unregistering the function** to release references.

### Memory Leaks Through Retained Callbacks

If an event bus keeps a listener indefinitely, the listener can keep alive an entire captured object graph: services, caches, lists, or UI components. Choose an explicit lifecycle: register, use, unregister, and clean up properly.

**Closure trade-off:** a callback can look short at the call site while carrying a **large environment invisible in its signature**.

## 45. Functions Returning Functions and Readable API Design

A curried API such as:

~~~java
Function<Integer, Function<Integer, Integer>> add =
    a -> b -> a + b;
~~~

is very handy when frequently fixing the first parameter:

~~~java
Function<Integer, Integer> addFive = add.apply(5);
~~~

But if code always supplies both arguments at once:

~~~java
int result = add.apply(5).apply(7);
~~~

then an `IntBinaryOperator` or `add(int a, int b)` method can be **easier to read**. Currying is not an end in itself.

### Domain-Meaningful Function Names

Compare:

~~~java
Function<String, String> f = withPrefix("INV-");
~~~

with:

~~~java
Function<String, String> invoiceIdFormatter =
    withPrefix("INV-");
~~~

In production code, names reflecting **business semantics** help readers understand what the callback does, especially when passed across layers. HOFs reduce duplication when applied thoughtfully; deeply nested generic lambda chains can have the opposite effect and hurt maintainability.

## 46. When to Use HOFs vs. Loops or Interfaces?

| Situation | Usually appropriate form | Reason |
|---|---|---|
| Simple mapping | `stream().map(f)` or `transformAll` | Separates traversal mechanism from transformation |
| Configured filtering | `Predicate<T>` factory | Creates and reuses named policies |
| Small swappable operation | `Function<T,R>`, `UnaryOperator<T>` | Low boilerplate |
| Multi-step workflow with errors/I/O | Domain interface or functional core + shell | Clear effect and error boundaries |
| Complex stateful multi-branch algorithm | Explicit loop, state machine | Easier debugging of `break`/`continue` and resources |
| Multiple methods sharing a protocol | Dedicated interface | More meaningful contract than one lambda |
| Policy reused long-term | Function factory capturing immutable values | Avoids reading mutable global variables |
| Parallel task distribution | HOF + pure/contract-compliant callbacks | Avoids shared mutation |
| Returning multiple validation errors | `Result`/`Validation` type instead of single `Predicate` | Avoids losing error details |

### Do Not Turn Every Line into a HOF

~~~java
int amount = 5 * 10;
~~~

There is no need for:

~~~java
int amount = applyOnce(5, n -> n * 10);
~~~

when the abstraction adds nothing to the contract or reusability. The goal is not to write the maximum number of lambdas, but to **model genuine points of variation in the design**.

## 47. Reading a HOF API: Five Questions

When encountering a signature:

~~~java
static <A, R> R execute(
    A input,
    Function<? super A, ? extends R> callback
);
~~~

do not look only at the types. Ask:

1. **Frequency:** is the callback called once, multiple times, or possibly zero times?
2. **Timing:** is it called immediately or stored to run later?
3. **Order:** if there are multiple callbacks or elements, is order guaranteed?
4. **Context:** which thread calls it; can it run concurrently or be retried?
5. **Errors and resources:** where do exceptions go; are close/rollback/idempotency managed?

If you are designing the API, **document this contract clearly** in JavaDoc and tests, especially when callbacks have side effects or perform I/O.

## 48. Testing Callback Invocation Counts

In tests, a mutable counter can be used **intentionally** to verify how many times a HOF promised to invoke a callback:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

static void verifyChooseOnce() {
    AtomicInteger firstCalls = new AtomicInteger();
    AtomicInteger secondCalls = new AtomicInteger();

    Supplier<String> first = () -> {
        firstCalls.incrementAndGet();
        return "primary";
    };
    Supplier<String> second = () -> {
        secondCalls.incrementAndGet();
        return "backup";
    };

    String value = chooseOnce(true, first, second);

    if (!value.equals("primary")
            || firstCalls.get() != 1
            || secondCalls.get() != 0) {
        throw new AssertionError("callback contract violated");
    }
}
~~~

Here **the test uses a side effect** to **observe the HOF's invocation mechanism**. That does not mean business callbacks should abuse mutable state.

Another useful group of tests checks:

- The HOF does not invoke the mapper on an empty list.
- If the mapper throws an exception, does the HOF propagate it?
- Functions returned by factories keep their old configuration after a mutable source changes.
- Callbacks are not unexpectedly called multiple times under retries or CAS.
- Results of pure callbacks do not depend on evaluation order for law-abiding operations.

## 49. Property-Based Testing for Function Factories

For `withPrefix`:

~~~java
import java.util.function.Function;

static void verifyPrefixLaw(String prefix, String value) {
    Function<String, String> formatter = withPrefix(prefix);
    String actual = formatter.apply(value);
    String expected = prefix + value;

    if (!expected.equals(actual)) {
        throw new AssertionError("prefix law failed");
    }
}
~~~

Generate many `(prefix, value)` pairs (non-null per the chosen contract), including empty strings, Unicode characters, spaces, long strings, and delimiters.

Other properties:

~~~text
pipe(identity, f)(x) == f(x)
pipe(f, identity)(x) == f(x)

compose(f, g)(x) == g(f(x))

curry(add).apply(a).apply(b) == add.apply(a,b)
~~~

**Do not compare by function object identity.** Compare outputs and behavior per contract; if a callback has side effects, properties must consider effects as well, not only return values.

## 50. Performance: Abstraction Is Not Guaranteed to Be "Free"

The strength of HOFs lies in modularity and composition; actual runtime performance depends on Java/JIT, data size, boxing, allocations, and whether callbacks can be inlined.

Things to examine:

- **Boxing/unboxing:** `Function<Integer,Integer>` can add overhead compared to `IntUnaryOperator` in large numeric loops.
- **Lambda capture:** callbacks remembering state may carry references and extend lifetimes.
- **Object allocation:** creating callbacks inside loops can increase allocation; the JIT may optimize some cases, without universal guarantees.
- **Function chains:** many layers of `andThen`/`compose` can increase call depth, though the JVM may optimize.
- **Stream vs. loop:** Streams give a clean data-processing DSL; loops can win on hot paths or stateful logic that is awkward in Streams.
- **Parallel:** pure callbacks unlock safer parallelism, yet splitting/merging and scheduling add overhead.
- **Error modeling:** allocating many `Result`/`Optional` objects has cost, which should be evaluated after preserving the error contract.

### How to Measure?

Use JMH for microbenchmarks with proper warm-up, measuring throughput and allocation rate while verifying correctness on the same workload—do not draw conclusions from a single `System.nanoTime()` check.

**Do not turn a clear API into hard-to-maintain code based on a guess that HOFs are slower.** Optimize only when profiling reveals a bottleneck and semantics are preserved.

## 51. Common Anti-Patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| Treating any method calling a helper as a HOF | Confuses the definition | Inspect parameter types and return type |
| Writing callbacks accepting `Object` with multi-layer casts | Loses type safety | `Function<T,R>` and explicit generics |
| Using `Function<T,Void>` for actions | Ambiguous contract | `Consumer<T>` when no result is returned |
| Assuming lambdas are always pure | May mutate or do I/O | Inspect captures and side effects |
| Capturing a mutable `List` and calling repeatedly | Results change through alias | Clear snapshot/ownership |
| Treating effectively final as an immutable object | Only forbids reassigning the variable | Protect mutable payloads |
| Checking `a == b` to test lambda equivalence | Identity is not semantic equivalence | Test by behavior |
| Using `map` to send mandatory emails | Callback may be lazy/optimized away | Separate shell to execute effects |
| Putting I/O inside a CAS callback | CAS can retry | Keep computation callbacks pure |
| `parallelStream().forEach(list::add)` | Shared mutable state / race | Collect or synchronize properly |
| Assuming `Function.apply` supports checked `IOException` | API does not declare `throws` | Adapter or typed error |
| Hiding all errors with `Optional.empty()` | Loses failure cause | `Result`/`Either` when errors matter |
| Currying every two-parameter method | Harder to read | Use when partial application helps |
| Caching functions depending on clock/mutable config | Stale results | Memoize only valid domains, handle invalidation |
| Keeping listeners indefinitely with large captures | Retained memory grows | Lifecycle/unregister |
| Passing subtraction into parallel `reduce` | Not associative | Choose a law-compliant combiner |
| Adding a HOF for an obvious multiplication | Boilerplate with no value | Write the calculation directly |

## 52. Practice Exercises

**Exercise 1 — Definition.** When is a function called a *higher-order function*? Which feature in its parameter/return types identifies it?

**Exercise 2 — Classification.** Among `square(int)`, `applyToFour(IntUnaryOperator)`, and `multiplyBy(int): IntUnaryOperator`, which methods are HOFs? Give the specific reason for each.

**Exercise 3 — Lambda and method reference.** Write two equivalent forms representing a `Function<String,Integer>` computing `String.length()`.

**Exercise 4 — Target type.** Why does Java need a functional interface context to interpret the lambda `s -> s.length()`? What does `@FunctionalInterface` protect?

**Exercise 5 — HOF taking `Function`.** Write `mapList(List<T>, Function<? super T,? extends R>)` returning a result list. Test with input `["A","BB","CCC"]` and callback `String::length`.

**Exercise 6 — HOF taking `Predicate`.** Write `select` returning positive even numbers from `[-2,-1,0,1,2,3,4]`.

**Exercise 7 — `Supplier`.** Given `chooseOnce(true, first, second)`. If `first.get()` succeeds, must `second.get()` be called? Why does passing a `Supplier` differ from passing two precomputed values?

**Exercise 8 — `Consumer`.** Write HOF `deliver(T, Consumer<T>)`. Why is `Consumer` more suitable than `Function<T,Void>` when you only want to log a message?

**Exercise 9 — Function returning function.** Write `withSuffix(String suffix): Function<String,String>`, then create `withDot = withSuffix(".")` and apply it to `"A"`.

**Exercise 10 — Closure.** With `offset=5` and lambda `x -> x+offset`, which variable is captured? If `offset=6` is assigned after creating the lambda, what happens in Java?

**Exercise 11 — Capturing a mutable alias.** A `Supplier<Integer>` returns `items.size()` and captures an `ArrayList`. Why can two calls with the same empty parameter list return two different results?

**Exercise 12 — Snapshot in closure.** Change the factory in Exercise 11 to use a `List.copyOf(items)` snapshot when elements are immutable `String` values. What happens to the output after elements are added to the source?

**Exercise 13 — `compose` and `andThen`.** Given `f(x)=x+2`, `g(x)=3x`, compute `f.andThen(g).apply(4)` and `f.compose(g).apply(4)`. Are they equal?

**Exercise 14 — Generic composition.** Write the signature of a HOF taking `Function<A,B>` and `Function<B,C>` and returning `Function<A,C>`.

**Exercise 15 — Partial application.** A `BiFunction<String,String,String>` joins two strings. Bind the prefix `"INV-"` and produce a `Function<String,String>`.

**Exercise 16 — Currying.** Convert a `BiFunction<Integer,Integer,Integer>` adding two numbers into `Function<Integer,Function<Integer,Integer>>`, then create `addTen`.

**Exercise 17 — Predicate factory.** Write a factory returning `Predicate<Employee>` with a fixed age threshold; combine it with a team condition using `and`.

**Exercise 18 — Decorator.** Write a HOF taking `Function<A,R>` and returning a new function that checks for a non-null result. Does it need to invoke the original function upon creation?

**Exercise 19 — `Result`/`Optional`.** With callback `String -> Optional<Integer>`, why can a pipeline using `Optional.map` produce `Optional<Optional<Integer>>`? Which API flattens the nested `Optional` layer?

**Exercise 20 — Checked exceptions.** Why does `paths.stream().map(Files::readString)` not fit `Function<Path,String>` directly? Give two alternative designs.

**Exercise 21 — Callbacks and lazy evaluation.** Why should `Stream.map(emailGateway::send)` not be used to guarantee sending an email for every element, especially when the terminal operation is `count()`?

**Exercise 22 — Retries and concurrency.** Why should the callback of `AtomicReference.updateAndGet` be pure or at least safe to recompute? Give a counterexample involving external system effects.

**Exercise 23 — Reduce.** Why does subtraction fail the associativity requirement for a parallel reduction? Give a three-number counterexample.

**Exercise 24 — Case study.** With `Promotion(10,500)`, order A is 1000 cents approved, B is 400 approved, C is 500 not approved, D is 1500 approved. Which quotes should `buildBatchProcessor` return?

**Exercise 25 — Pure or not?** `Function<Order,QuotedOrder>` is created from an immutable `Promotion`, while another callback reads `LocalDate.now()`. When is a call deterministic with respect to inputs? What needs to change for the clock-reading callback?

**Exercise 26 — Memoization.** Name three preconditions to check before memoizing a function, and two resource/semantic risks of an unbounded cache.

**Exercise 27 — Comparator.** Why can `(a,b)->a-b` be wrong as a `Comparator<Integer>`? Which API fixes it?

**Exercise 28 — Performance.** With 10 million integer transformations, why might you choose `IntUnaryOperator` instead of `Function<Integer,Integer>`? What should you measure before deciding?

**Exercise 29 — API design.** A function `execute(input,callback)` might run the callback on a worker thread after one hour. List what needs to be documented in the contract.

**Exercise 30 — Self-design.** Design a `Predicate<String>` factory `hasLengthAtLeast(int n)` and a HOF accepting `List<String>` and that predicate. Write tests for an empty list, threshold 0, and Unicode strings.

### Suggested Answers

1. A function accepting **at least one function** as a parameter or **returning a function** is a HOF; represented via functional interfaces in parameter/return positions in Java.
2. `square` is not a HOF, because it only takes/returns numbers. `applyToFour` accepts `IntUnaryOperator`, so it is a HOF. `multiplyBy` returns `IntUnaryOperator`, so it is a HOF.
3. `Function<String,Integer> f = s -> s.length();` and `Function<String,Integer> f = String::length;` (in two separate snippets/variables).
4. Lambdas require a target type to infer parameter/return types and the matching abstract method. `@FunctionalInterface` helps the compiler warn if the interface stops being a valid SAM.
5. Similar signature to `transformAll` in Section 6; result `[1,2,3]`.
6. `select(numbers, n -> n > 0 && n % 2 == 0)` gives `[2,4]`.
7. No. `chooseOnce` only invokes the selected branch. `Supplier` defers value creation; value-typed argument expressions are evaluated eagerly by Java before the method call.
8. `static <T> void deliver(T x, Consumer<? super T> c) { c.accept(x); }`; `Consumer` has `void accept(T)`, matching the no-output contract.
9. `static Function<String,String> withSuffix(String s) { return x -> x+s; }`. `withDot.apply("A")` gives `"A."`.
10. Captures `offset`. Reassigning the local after capture is rejected by the Java compiler because the variable is no longer effectively final.
11. The callback holds a reference to a mutable list; when items are added/removed via an alias, `size()` changes between calls.
12. The factory takes `List<String> snapshot = List.copyOf(items)` and returns `snapshot::size`; later mutations to the source list do not change the snapshot size.
13. `f.andThen(g)` yields \(3(4+2)=18\); `f.compose(g)` yields \(3\cdot4+2=14\). They are not equal.
14. `static <A,B,C> Function<A,C> pipe(Function<? super A,? extends B> f, Function<? super B,? extends C> g)`, returning `x -> g.apply(f.apply(x))`.
15. Use `bindFirst(join,"INV-")` or `value -> join.apply("INV-", value)`.
16. `a -> b -> add.apply(a,b)`; `addTen = curried.apply(10)`; `addTen.apply(5)` returns `15`.
17. `employee -> employee.age() > threshold`; combine with `olderThan(25).and(inTeam("Platform"))`.
18. Similar to `requireNonNullResult`; on creation it only captures `original`, invoking `original.apply` when the result is applied (per the illustrative decorator).
19. `map` wraps the mapper's result into another `Optional` layer; use `Optional.flatMap` when the mapper already returns an `Optional`.
20. `Function.apply` does not declare checked `IOException`. Perform I/O in the shell, or define `CheckedFunction<T,R>` with `throws` / callbacks returning labeled error types.
21. Lazy Streams may skip or not invoke mappers; terminal `count` sometimes computes from source size. Mandatory effects need separate execution with explicit delivery-count and error contracts.
22. CAS can fail and rerun the callback. `paymentGateway.charge()` inside the callback could charge multiple times even though only one update succeeds.
23. For example, `(10-3)-2=5` differs from `10-(3-2)=9`; subtraction is not associative.
24. Only A and D are selected; A produces `900` cents, D produces `1350` cents; B (below threshold) and C (unapproved) are excluded.
25. When policy/inputs are immutable and the callback computes solely from them, the result is deterministic on the valid domain. When time is needed, read the clock once in the shell and pass a `LocalDate` value to the callback.
26. Stable input keys, deterministic function, outputs not mutated/aliased improperly. Unbounded caches increase retained heap; hidden dependencies can yield stale results, or side-effecting mappers can cause concurrency bugs.
27. `a-b` can overflow `int`, breaking the comparator contract. Use `Integer.compare(a,b)` or `Integer::compare`.
28. Primitive variants avoid boxing/unboxing in many cases. Measure throughput, allocation rate, latency, JIT/warm-up, and correctness with JMH or suitable tools.
29. Specify whether the callback reference is retained, execution timing/thread, invocation/retry count, ordering, cancellation, exception handling, and lifetime of captured data/resources.
30. `static Predicate<String> hasLengthAtLeast(int n) { if (n < 0) throw new IllegalArgumentException(); return s -> s.length() >= n; }`; use `select(strings, hasLengthAtLeast(n))`. Test empty list, `n=0` keeping all strings, and note that `String.length()` counts UTF-16 code units rather than graphemes.

## 53. Higher-Order Function Design and Usage Checklist

1. **Definition:** Does the method truly accept/return a **function**, or merely call an ordinary helper?
2. **Target type:** Does the lambda/method reference have a suitable functional interface?
3. **Signature:** Do inputs/outputs and `<T,R>` generics accurately express the transformation?
4. **Right role:** Are `Predicate`, `Function`, `Supplier`, `Consumer`, or primitive specializations used properly?
5. **Type safety:** Are `Object`/unchecked casts used where generics could work?
6. **Factory:** Does the returned function retain the exact configuration parameters callers expect?
7. **Closure:** Does the callback capture immutable values or mutable aliases?
8. **Effectively final:** Is the rule against reassigning variables being confused with object immutability?
9. **Ownership:** Can captured objects be mutated elsewhere or retained too long?
10. **Purity:** Does the callback read the clock, global state, RNG, I/O, or mutate inputs?
11. **Composition:** Are `andThen`/`compose` used in the intended execution order?
12. **`map`/`flatMap`:** Does the mapper return a plain value or an `Optional`/`Result`/`Stream` context?
13. **Currying:** Is there a real use case for binding one parameter for reuse, or does it just hurt readability?
14. **Invocation schedule:** When, how many times, and on which thread does the callback run?
15. **Laziness:** Is code assuming `Stream.map` will always execute the callback?
16. **Exceptions:** Are checked/unchecked exceptions modeled cleanly in the contract?
17. **Retries:** Would re-running the callback send duplicate emails, payments, or state updates?
18. **Concurrency:** Are there shared mutable state, data races, ordering loss, or lifetime issues?
19. **Resources:** Does the callback retain files/sockets/connections without close/unregister mechanisms?
20. **Laws:** For `reduce`/comparators/collectors, does the callback satisfy the API's required laws?
21. **Testing:** Are outputs, exceptions, invocation counts, and reproducibility tested?
22. **Memoization:** Are keys/outputs stable and does the cache have an eviction/retention policy?
23. **Performance:** Are primitive functions, a loop, or benchmarks warranted before optimizing?
24. **Readability:** Does the HOF reduce duplication and express the variation point more clearly?

## 54. Summary

A **higher-order function** is a function that **takes a function as an input or returns a function as a result**. In Java, functional interfaces let us pass lambdas and method references as behavioral values: `Function` expresses transformations, `Predicate` expresses conditions, `Supplier` produces values, and `Consumer` handles actions returning no result. APIs like `Stream.map`, `filter`, `Comparator.comparing`, `Function.andThen`, and `reduce` all apply the idea of accepting/returning functions.

**HOFs that take functions** decouple algorithms from specific rules; **HOFs that return functions** create preconfigured operations via closures. Composition with `andThen`/`compose` connects `A -> B -> C` types; currying turns multi-argument functions into chains of single-argument functions; partial application fixes some parameters to produce reusable functions. The promotion case study combined both directions by creating `Predicate<Order>` and `Function<Order,QuotedOrder>` from a policy and passing them into a HOF that returned a batch-processing function.

However, **lambdas do not equal pure functions**. Closures can hold mutable aliases; callbacks can run lazily, in parallel, be skipped, or be re-executed; HOFs do not automatically ensure associativity of `reduce`, correctness of comparators, or resource safety. Good design **makes types, invocation contracts, and side effects explicit**, favors immutable data in the functional core, places I/O at boundaries, tests relevant laws, and applies HOFs where they **make intent clearer**—not on every line of code.
