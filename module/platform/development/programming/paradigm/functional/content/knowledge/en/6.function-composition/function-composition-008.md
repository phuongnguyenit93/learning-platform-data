# Reordering Parameters for Convenient Specialization and Reuse

In data-processing programs, we frequently apply the **same rule** to many values: filtering a list by a threshold, normalizing multiple strings with a shared configuration, calculating prices for multiple products under the same discount rate, or validating multiple requests against one policy. A two-parameter function can do the job, yet **parameter order** strongly affects how convenient it is to create a specialized function upfront and pass it into `map`, `filter`, `reduce`, or a composition pipeline.

For example, the following two APIs express the same mathematical relation:

```java
static boolean eligible(int minAge, int actualAge) {
    return actualAge >= minAge;
}

static boolean eligibleDataFirst(int actualAge, int minAge) {
    return actualAge >= minAge;
}
```

When called directly with both arguments, either version is easy to read if parameter names are clear. Yet when we want to **fix the threshold 18 upfront** to create an `IntPredicate` reused across thousands of ages, `eligible(minAge, actualAge)` puts configuration first so specialization flows naturally left to right. The data-first signature still works, though it often needs **parameter reordering** (*flip*) or a helper that **binds the second argument upfront** (*bind second*) to compose in the same way.

This is the topic of this lesson in the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. Functional programming emphasizes **pure functions, immutable data, higher-order functions, composition, and reasoning about side effects**. Reordering parameters is not a variable-renaming trick to shorten code; it is an **API design choice to separate policy from data and build reusable functions**. This lesson also clarifies when changing order can alter meaning, errors, execution timing, or reasoning.

The main examples use **Java 17** with `Function`, `BiFunction`, `Predicate`, and primitive functional interfaces; **TypeScript** comparisons highlight curried function types and *data-last* API design. No external functional programming libraries are required to understand or run the examples. Short snippets assume variables and helpers were declared in their respective sections; standalone programs with `public class` specify their filenames explicitly.

## Learning Objectives

After this lesson, you can:

1. Distinguish **parameter reordering**, **partial application**, **currying**, and **function composition**.
2. Explain why **configuration-first, data-last** is typically convenient for specializing a function.
3. Write and apply `flip` for `BiFunction<A,B,R>` in Java without swapping parameter types incorrectly.
4. Write `bindFirst` and `bindSecond` to derive a `Function` from a `BiFunction`.
5. Convert a two-argument function to curried form `A -> (B -> R)` and understand how to flip a curried function.
6. Use `Function.compose` and `andThen` to assemble pipelines from specialized functions.
7. Distinguish **data-first**, **data-last**, and **dual APIs** based on intended usage.
8. Recognize **non-commutative** operators: swapping arguments does not mean reversing the result or altering the rule.
9. Verify the `flip(flip(f))` law and bind/curry equivalences through tests.
10. Design factories for `Predicate`s, transformers, and validators sharing an immutable configuration.
11. Explain why **reordering parameters does not make side effects disappear**.
12. Analyze closure creation timing, value/reference capture, exceptions, and expression evaluation order.
13. Understand trade-offs around readability, generic types, allocation, caching, and interfaces in Java.
14. Complete a Java 17 case study on **pricing policy specialization** with correctness checks.

## 1. Mathematical Model: A Two-Input Function Has Two "Roles"

Consider the function:

\[
f : A \times B \to R.
\]

Two arguments may play symmetric roles, yet in real APIs they usually have **asymmetric roles**. For instance:

- `A` is configuration, `B` is a data record.
- `A` is a minimum threshold, `B` is the number under test.
- `A` is a locale, `B` is a string to normalize.
- `A` is a pricing rule, `B` is an order line.

We want to choose an `a : A` upfront and produce:

\[
f_a : B \to R,\qquad f_a(b)=f(a,b).
\]

This is **specialization** by fixing one parameter. The result no longer needs two inputs at the call site: it only needs the value currently being processed.

```text
f(config, data) -> result
       |
   fix config
       |
       v
  specialized(data) -> result
       |
       +-> use in map
       +-> use in filter
       +-> wire into pipeline
       +-> reuse across many data items
```

### 1.1. Why Not Simply Pass the Full Function Every Time?

We can certainly write:

```java
List<Integer> ages = List.of(16, 18, 21);
List<Integer> accepted = ages.stream()
    .filter(age -> eligible(18, age))
    .toList();
```

However, in an application where multiple pipelines share the same threshold, creating a specialized function turns the **policy into a named value**:

```java
import java.util.function.IntPredicate;

IntPredicate adult = age -> eligible(18, age);
```

We can then pass `adult` into `filter`, UI predicates, or orchestration layers without repeating `18`. This is not necessarily a speed optimization; the main benefit is **expressing a fixed dependency directly as a new function**.

### 1.2. "Choosing a Parameter First" Does Not Require It to Be on the Left

If an API is ordered as `f(data, config)`, we can still specialize `config` by **binding the second argument upfront**. Reordering parameters simply arranges the signature to make specialization more ergonomic, especially in languages or libraries that **curry parameters from left to right**.

### 1.3. Do Not Confuse "Input" with "Data Flowing Through a Pipeline"

Mathematically, both `config` and `data` are function inputs. The name *data-last* is an **API convention**: placing the value that varies per item **at the end** so earlier parameters can be fixed when building a pipeline. It does not mean `config` is a global constant or exempt from testing.

## 2. Four Related Yet Distinct Operations

| Operation | Conceptual Type | What Changes | Example |
| --- | --- | --- | --- |
| **Flip** | `(A,B)->R` to `(B,A)->R` | **Positional order** of parameters | `flip(subtract)(2,10) = subtract(10,2)` |
| **Partial application** | Fix one or more arguments | Reduces arguments still needed when calling | `greaterThan(18) -> age -> age > 18` |
| **Currying** | `(A,B)->R` to `A->(B->R)` | How **multiple parameters split into multiple calls** | `curry(f)(a)(b)` |
| **Composition** | `A->B` and `B->C` to `A->C` | Connects **output of earlier function** to **input of next** | `parse.andThen(validate)` |

These operations work together, but do not substitute for one another:

```text
Original function:
    f(A, B) -> R

Flip:
    flipped(B, A) -> R

Curry:
    curried(A) -> (B -> R)

Bind first:
    bindFirst(f, a) -> (B -> R)

Bind second:
    bindSecond(f, b) -> (A -> R)

Composition:
    g : X -> A
    h : A -> R
    h ∘ g : X -> R
```

### 2.1. A Flip Alone Does Not Produce a Unary Function

`flip(f)` is still a **two-argument** function. To pass it into `map`/`filter`, you usually still need **partial application** to fix the configuration.

### 2.2. Currying Does Not Implicitly Reorder Parameters

`curry(f)(a)(b)` still passes `a` to the **first position** of `f` and `b` to the **second position**. If you want to pass `b` first, you must **flip before or after currying** according to the corresponding types.

### 2.3. Composition Is Not Multi-Argument Invocation

`f.andThen(g)` is only valid if `f`'s output matches `g`'s input. It does not automatically supply configuration to `f`. We typically **specialize multi-argument functions first**, then **compose the resulting single-argument functions**.

## 3. Java: `flip` for `BiFunction`

Java's `BiFunction<A,B,R>` represents a function receiving two arguments in the order `A` then `B`:

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

System.out.println(subtract.apply(10, 3)); // 7
```

A `flip` helper produces a function that **accepts both arguments in reversed order** while invoking the original function with arguments in their proper slots:

```java
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> BiFunction<B, A, R> flip(
    BiFunction<A, B, R> function
) {
    Objects.requireNonNull(function, "function");
    return (b, a) -> function.apply(a, b);
}
```

Note the signature:

- Input to `function`: `A` first, `B` second.
- Input to the new function: `B` first, `A` second.
- Output: still `R`.
- The lambda `(b, a) -> function.apply(a, b)` **routes each value back to its original position** rather than swapping the internal meaning of the original function.

### 3.1. Non-Commutative Example: Subtraction

```java
BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

BiFunction<Integer, Integer, Integer> reversed =
    flip(subtract);

System.out.println(subtract.apply(10, 3)); // 7
System.out.println(reversed.apply(3, 10)); // 7
System.out.println(reversed.apply(10, 3)); // -7
```

We must **pass arguments in the swapped order** to `reversed`. Do not assume `flip(subtract).apply(10,3)` equals `subtract.apply(10,3)`; that only happens by coincidence for commutative operations.

### 3.2. Different-Type Example: Order Checked by the Compiler

```java
import java.util.function.BiFunction;

BiFunction<Integer, String, String> prefixN =
    (times, text) -> text.repeat(times);

BiFunction<String, Integer, String> textFirst =
    flip(prefixN);

System.out.println(prefixN.apply(3, "ha"));    // hahaha
System.out.println(textFirst.apply("ha", 3)); // hahaha
```

When `A` and `B` have distinct types, the compiler catches many positional mistakes. When both share a type, such as subtracting two `Integer`s, **the type checker does not know "left" from "right"**; clear variable names and tests are essential.

### 3.3. Double-Flip Law

For a two-argument function and values `a`, `b`:

\[
\operatorname{flip}(\operatorname{flip}(f))(a,b)=f(a,b).
\]

This law describes the **return value and the invocation behavior of the original function after receiving arguments**. If **argument-producing expressions** themselves have side effects, changing expression order at the call site can change behavior before `f` runs; see Section 14.

## 4. Java: Binding the First or Second Argument Upfront

You do not always need `flip` before specializing. Two helpers suffice:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
    BiFunction<A, B, R> function,
    A fixedA
) {
    Objects.requireNonNull(function, "function");
    return b -> function.apply(fixedA, b);
}

static <A, B, R> Function<A, R> bindSecond(
    BiFunction<A, B, R> function,
    B fixedB
) {
    Objects.requireNonNull(function, "function");
    return a -> function.apply(a, fixedB);
}
```

### 4.1. Example: Checking Minimum Length

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> hasMinLength =
    (minimum, text) -> text.length() >= minimum;

Function<String, Boolean> lengthAtLeast8 =
    bindFirst(hasMinLength, 8);

System.out.println(lengthAtLeast8.apply("Functional")); // true
System.out.println(lengthAtLeast8.apply("Java"));       // false
```

The order `(minimum, text)` allows fixing the **rule** upfront and applying it across many `text` values. If the original function has the shape `(text, minimum)`, we can `bindSecond` the threshold or `flip` and then `bindFirst`:

```java
BiFunction<String, Integer, Boolean> dataFirst =
    (text, minimum) -> text.length() >= minimum;

Function<String, Boolean> ruleA =
    bindSecond(dataFirst, 8);

Function<String, Boolean> ruleB =
    bindFirst(flip(dataFirst), 8);

System.out.println(ruleA.apply("Functional")); // true
System.out.println(ruleB.apply("Functional")); // true
```

### 4.2. A Useful Relationship

In terms of values for corresponding inputs:

\[
\operatorname{bindSecond}(f,b)
=\operatorname{bindFirst}(\operatorname{flip}(f),b).
\]

This is why `flip` and partial application frequently appear together. However, **you do not always need an extra wrapper via `flip`**: `bindSecond` directly is often more readable in Java.

### 4.3. Binding a Parameter Does Not Eliminate the Dependency

`bindFirst(f, config)` simply creates a closure holding `config`. If `config` is a mutable object and another component retains an alias to mutate it, the specialized callback can return different results over time. To obtain a **fixed rule**, specialize with **immutable values or an appropriate snapshot**.

## 5. Currying and Left-to-Right Specialization

Currying transforms:

\[
f : (A,B)\to R
\quad\longrightarrow\quad
\operatorname{curry}(f):A\to(B\to R).
\]

Java example:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<A, B, R> function
) {
    Objects.requireNonNull(function, "function");
    return a -> b -> function.apply(a, b);
}
```

### 5.1. Fixing Config First

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> minimumLength =
    (min, text) -> text.length() >= min;

Function<Integer, Function<String, Boolean>> curried =
    curry(minimumLength);

Function<String, Boolean> minFive =
    curried.apply(5);

System.out.println(minFive.apply("Hello")); // true
System.out.println(minFive.apply("Hi"));    // false
```

Advantage: the specialized function has type `String -> Boolean` and fits straight into a pipeline expecting a single-argument function.

### 5.2. A Curried Function That Put Data First

If you curry:

```java
BiFunction<String, Integer, Boolean> dataFirst =
    (text, min) -> text.length() >= min;

Function<String, Function<Integer, Boolean>> curriedDataFirst =
    curry(dataFirst);
```

then `curriedDataFirst.apply("Hello")` fixes the **string `"Hello"`**, leaving `Integer -> Boolean`. That is less suitable than the previous arrangement if the goal is to fix **one threshold** and test multiple strings.

Reordering parameters shapes **which argument is naturally specialized**:

```java
Function<Integer, Function<String, Boolean>> configFirst =
    curry(flip(dataFirst));

Function<String, Boolean> minFive =
    configFirst.apply(5);
```

### 5.3. Currying Does Not Always Improve Java APIs

In Java, `Function<A,Function<B,R>>` can feel verbose, introduce chained `apply` calls, and add reading indirection compared to a two-parameter method. If callers only ever pass full arguments `f(a,b)`, keeping a `BiFunction` or multi-parameter method is sensible. Currying pays off when **callers genuinely need to receive or reuse partially configured functions**.

## 6. TypeScript: Expressing Parameter Order and Currying Cleanly in Types

TypeScript allows writing multi-argument functions, curried functions, and higher-order functions with relatively concise syntax. Consequently, it is a great environment to see the ergonomic benefits of **data-last**.

### 6.1. Two API Forms Equivalent When Fully Applied

```ts
type Article = {
  id: string;
  priceCents: number;
};

const pricedAtLeastDataFirst = (
  article: Article,
  minCents: number
): boolean => article.priceCents >= minCents;

const pricedAtLeastConfigFirst = (
  minCents: number,
  article: Article
): boolean => article.priceCents >= minCents;

const item: Article = { id: "A", priceCents: 1500 };
console.log(pricedAtLeastDataFirst(item, 1000)); // true
console.log(pricedAtLeastConfigFirst(1000, item)); // true
```

### 6.2. Currying a Config-First Function for Reuse

```ts
const pricedAtLeast = (minimum: number) =>
  (article: Article): boolean =>
    article.priceCents >= minimum;

const premium = pricedAtLeast(1000);

const products: Article[] = [
  { id: "A", priceCents: 1500 },
  { id: "B", priceCents: 700 },
  { id: "C", priceCents: 2500 },
];

const selected = products.filter(premium);
console.log(selected.map(x => x.id)); // ["A", "C"]
```

`premium` has type `(article: Article) => boolean` with **minimum = 1000** held inside. There is no need to write a new lambda `article => pricedAtLeastConfigFirst(1000,article)` in every pipeline.

### 6.3. Generic `flip` for Uncurried Functions

```ts
function flip<A, B, R>(
  function2: (a: A, b: B) => R
): (b: B, a: A) => R {
  return (b, a) => function2(a, b);
}

const dataFirst = (
  article: Article,
  minimum: number
) => article.priceCents >= minimum;

const configFirst = flip(dataFirst);
console.log(configFirst(1000, products[0])); // true
```

The return type guarantees the new parameter order is `B, A`. When the two arguments differ in type, TypeScript catches swapped calls easily; when both are `number`, only clear naming, tests, and contracts protect the semantics.

### 6.4. Currying and Binding in TypeScript

```ts
function curry2<A, B, R>(
  function2: (a: A, b: B) => R
): (a: A) => (b: B) => R {
  return a => b => function2(a, b);
}

const configFirstCurried = curry2(flip(dataFirst));
const premiumAgain = configFirstCurried(1000);

console.log(premiumAgain(products[0])); // true
console.log(premiumAgain(products[1])); // false
```

### 6.5. Flipping a Curried Function Directly

Here the helper's input is a **function returning a function**:

```ts
function flipCurried<A, B, R>(
  f: (a: A) => (b: B) => R
): (b: B) => (a: A) => R {
  return b => a => f(a)(b);
}

const subtract = (left: number) =>
  (right: number): number => left - right;

const fromRight = flipCurried(subtract);
console.log(subtract(10)(3));   // 7
console.log(fromRight(3)(10)); // 7
```

`flipCurried` **does not share the same input type** as `flip` for uncurried binary functions; do not confuse `f(a)(b)` with `f(a,b)` when designing utilities.

## 7. Data-First, Data-Last, and Dual APIs

No language rule forces every function to accept configuration first. The goal is choosing an **order convenient for how callers are expected to use the function**.

| Common Need | Ergonomic Form | Rationale |
| --- | --- | --- |
| Direct invocation with data in hand | `evaluate(data, config)` or `evaluate(config,data)` | Clear naming matters more than dogma |
| Building a processor once from config | `makeEvaluator(config) -> data -> result` | Specialize and reuse |
| Chaining transformations | `map(fixedTransform)`, `filter(fixedRule)` | Remaining function accepts a single value |
| Following data-last convention | `transform(config)(data)` | Config placed upfront for currying |
| Supporting both direct calls and composition | Direct method + factory or overload | Caller picks the appropriate entry point |

### 7.1. Data-First API

```ts
function increaseByDataFirst(value: number, amount: number) {
  return value + amount;
}

console.log(increaseByDataFirst(10, 5)); // 15
```

Advantage: the **value being operated on** appears first, which is ergonomic for direct calls and helper libraries that supply data in the first slot. Limitation: with left-to-right currying, fixing `amount` is not the initial step.

### 7.2. Data-Last Curried API

```ts
const increaseBy = (amount: number) =>
  (value: number): number => value + amount;

const plusFive = increaseBy(5);
console.log([1, 2, 3].map(plusFive)); // [6, 7, 8]
```

This form is especially effective when leading parameters represent **policy, configuration, or transformation rules**, and the trailing value flows through a pipeline.

### 7.3. Dual-Entry APIs

A library can provide both direct invocation and a factory:

```java
import java.util.function.IntUnaryOperator;

final class PriceMath {
    private PriceMath() {}

    static int increase(int value, int amount) {
        return Math.addExact(value, amount);
    }

    static IntUnaryOperator increaseBy(int amount) {
        return value -> increase(value, amount);
    }
}
```

`increase(value, amount)` is clear for one-off calls. `increaseBy(amount)` creates a specialized function suited for pipelines. **You do not have to convert the whole API to currying** if a small factory expresses the intent cleanly.

### 7.4. Avoid Ambiguous Overloads

In Java, two methods with the same name and parameter types but **swapped semantic roles** cannot coexist as overloads:

```java
// Both signatures below are (int, int) and cannot coexist
// under the same name in one class:
//
// int adjust(int amount, int base);
// int adjust(int base, int amount);
```

Java resolves overloads by **parameter types and their order**, not parameter names. If both positions share type `int`, use explicit method names such as `increaseBy`, `withMinimum`, or a domain value object.

### 7.5. Do Not Confuse Data-Last APIs with Reordering Pipeline Stages

Putting data last in `transform(config)(data)` helps specialize configuration; it **does not mean reversing the order of transformation stages**. If a pipeline runs `sanitize` then `parse`, flipping those stages to `parse` then `sanitize` may fail type-checking or alter semantics.

## 8. Composing After Specialization

Once configuration is fixed, we obtain a single-argument function that can be chained with `compose` or `andThen`.

### 8.1. Java Example: Normalize, Validate, and Label

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> normalize =
    raw -> raw.strip().toUpperCase(Locale.ROOT);

Function<String, Boolean> hasAtLeast3 =
    text -> text.length() >= 3;

Function<Boolean, String> label =
    ok -> ok ? "VALID" : "TOO_SHORT";

Function<String, String> pipeline = normalize
    .andThen(hasAtLeast3)
    .andThen(label);

System.out.println(pipeline.apply("  fp ")); // TOO_SHORT
System.out.println(pipeline.apply(" Java ")); // VALID
```

This is the composition:

\[
\operatorname{label}\circ
\operatorname{hasAtLeast3}\circ
\operatorname{normalize}.
\]

Each stage has **one input and one output**; the output type of each stage matches the input type of the next.

### 8.2. `compose` and `andThen` Read in Opposite Directions

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> addThree = x -> x + 3;

int a = doubleIt.andThen(addThree).apply(5); // 13
int b = doubleIt.compose(addThree).apply(5); // 16
```

`doubleIt.andThen(addThree)` runs `doubleIt` first, then `addThree`. `doubleIt.compose(addThree)` runs `addThree` first, then `doubleIt`. **This changes the order of functions in a pipeline**, unlike `flip` (which changes argument positions of one function).

### 8.3. Wiring a Config-First Factory into a Pipeline

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> minLength =
    (min, text) -> text.length() >= min;

Function<String, Boolean> rule = bindFirst(minLength, 5);

Function<String, String> normalize =
    String::strip;

Function<String, Boolean> validate =
    normalize.andThen(rule);

System.out.println(validate.apply(" Java ")); // false (4 chars)
System.out.println(validate.apply(" Kotlin ")); // true (6 chars)
```

Specialization yields `Function<String,Boolean>`, allowing it to connect cleanly after `Function<String,String>`. Leaving `BiFunction<Integer,String,Boolean>` as is would let `andThen` post-process its output, but **would not turn it into `Function<String,Boolean>`**; the threshold still has to be supplied.

### 8.4. Output Types Govern Composition Compatibility

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Boolean> positive = value -> value > 0;

Function<String, Boolean> validPositive =
    parse.andThen(positive);

System.out.println(validPositive.apply("12")); // true
```

Replacing `positive` with `Function<LocalDate,Boolean>` causes Java to reject the composition because `Integer` is not `LocalDate`. Reordering parameters cannot fix a **type mismatch between two connected stages**; a meaningful conversion step is required.

## 9. Primitive Functional Interfaces: Avoiding Unnecessary Boxing

Java's `Function<Integer,Boolean>` and `BiFunction<Integer,Integer,Integer>` rely on **wrapper objects**. For primitive operations, the JDK provides dedicated interfaces:

- `IntPredicate`: `int -> boolean`.
- `IntUnaryOperator`: `int -> int`.
- `IntBinaryOperator`: `(int,int) -> int`.
- `ToIntFunction<T>`: `T -> int`.
- `BiPredicate<A,B>`: `(A,B) -> boolean`.

### 9.1. A Simple Factory Can Be Clearer Than Generic `BiFunction`

```java
import java.util.function.IntPredicate;

static IntPredicate atLeast(int minimum) {
    return actual -> actual >= minimum;
}

IntPredicate adult = atLeast(18);
System.out.println(adult.test(21)); // true
```

In Java, **placing configuration upfront in a factory** is often sufficient for specialization. You do not always need to pass through `BiFunction<Integer,Integer,Boolean>` and then `curry`/`flip`.

### 9.2. With `IntBinaryOperator`, Preserve Operand Order

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

static IntBinaryOperator flipInt(IntBinaryOperator f) {
    return (b, a) -> f.applyAsInt(a, b);
}

static IntUnaryOperator bindIntFirst(
    IntBinaryOperator f,
    int fixedFirst
) {
    return second -> f.applyAsInt(fixedFirst, second);
}

IntBinaryOperator subtract = (a, b) -> a - b;
IntUnaryOperator subtractFrom100 =
    bindIntFirst(subtract, 100);

System.out.println(subtractFrom100.applyAsInt(30)); // 70
```

Primitive interfaces avoid boxing at functional boundaries, though **they do not guarantee every pipeline using them will be substantially faster**; JIT behavior, data, and workload determine the outcome. Choose clear types and benchmark if the path is hot.

### 9.3. `BiPredicate` When a Binder Should Return a `Predicate`

```java
import java.util.Objects;
import java.util.function.BiPredicate;
import java.util.function.Predicate;

static <A, B> Predicate<B> fixFirst(
    BiPredicate<A, B> predicate,
    A first
) {
    Objects.requireNonNull(predicate, "predicate");
    return second -> predicate.test(first, second);
}
```

Example:

```java
BiPredicate<Integer, String> minLen =
    (minimum, value) -> value.length() >= minimum;

Predicate<String> longerThan7 = fixFirst(minLen, 8);

List<String> result = List.of("ab", "functional", "java")
    .stream()
    .filter(longerThan7)
    .toList();

System.out.println(result); // [functional]
```

`Predicate<String>` plugs directly into `Stream.filter` without unboxing the boolean result of a `Function<String,Boolean>`.

## 10. Choosing Parameter Order by **Role and Lifecycle**

A useful guideline: when parameters belong to two groups with **different rates of change**, consider grouping the ones that **change less often or are shared** into a factory so per-item data arrives later.

```text
Policy (chosen once for the batch)
   |
   v
specialize(policy)
   |
   v
Function<Item, Output>
   |
   +---- item 1 ----> output 1
   +---- item 2 ----> output 2
   +---- item 3 ----> output 3
```

### 10.1. "Stable for a Batch" Differs from "System-Wide Constant"

A policy might change every hour, yet **must stay consistent within a single quote**. A factory can capture a snapshot of the policy at the start of the batch. Subsequent requests build a fresh factory with the newer revision. Data-last does not require policies to be globally eternal; it encourages **explicitly choosing when the policy is pinned**.

### 10.2. Example: Pre-Configuring a Function Across Many Rows

```java
record NormalizationRule(boolean trim, boolean upper) {}

static java.util.function.Function<String, String> normalizerFor(
    NormalizationRule rule
) {
    return input -> {
        String text = rule.trim() ? input.strip() : input;
        return rule.upper()
            ? text.toUpperCase(java.util.Locale.ROOT)
            : text;
    };
}
```

`NormalizationRule` is a record holding two booleans, making it suitable as an immutable configuration value. Calling `normalizerFor(rule)` produces a function shared across many strings. That is cleaner than repeatedly passing two flags on every transformation, especially when passing the function into `map`.

### 10.3. Parameter Order Alone Does Not Define Effects

If `rule` is a mutable class and the lambda reads its fields on every call, a config-first factory can still act as a **live reader**. Switching from `apply(data,rule)` to `apply(rule,data)` does not turn that class into an immutable snapshot. When purity is required, control the **actual data being captured**.

## 11. Non-Commutativity: Reordering Parameters Is Not a Harmless Swap

Many operations are **non-commutative**, meaning:

\[
f(a,b) \ne f(b,a)
\]

in general. `flip` does not assert they are equal; it builds an **interface accepting arguments in the opposite order**:

\[
\operatorname{flip}(f)(b,a)=f(a,b).
\]

### 11.1. Subtraction and Division

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

System.out.println(subtract.apply(10, 2));       // 8
System.out.println(subtract.apply(2, 10));       // -8
System.out.println(flip(subtract).apply(2, 10)); // 8
```

With division, you must also consider **division by zero**, integer truncation, and overflow in `Integer.MIN_VALUE / -1`. Swapping order changes which operand is the **divisor**, so you cannot call a flipped invocation "equivalent" unless arguments are supplied in the corresponding order.

### 11.2. `startsWith` and `contains`

```java
import java.util.function.BiFunction;

BiFunction<String, String, Boolean> startsWith =
    (text, prefix) -> text.startsWith(prefix);

System.out.println(startsWith.apply("functional", "fun")); // true
System.out.println(startsWith.apply("fun", "functional")); // false

BiFunction<String, String, Boolean> prefixFirst =
    flip(startsWith);

System.out.println(prefixFirst.apply("fun", "functional")); // true
```

Putting `prefix` first makes sense when specializing **a reusable prefix**:

```java
import java.util.function.Function;

Function<String, Boolean> beginsFun =
    bindFirst(prefixFirst, "fun");

System.out.println(beginsFun.apply("function")); // true
System.out.println(beginsFun.apply("compiler")); // false
```

### 11.3. Comparisons and Relation Direction

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Boolean> greaterThan =
    (left, right) -> left > right;

System.out.println(greaterThan.apply(10, 3));        // true
System.out.println(flip(greaterThan).apply(3, 10)); // true
```

In code:

- `greaterThan(a,b)` checks `a > b`.
- `flip(greaterThan)(b,a)` also checks `a > b`.
- `flip(greaterThan)(a,b)` checks `b > a`.

Those three expressions must never be mixed up.

### 11.4. `Comparator` Already Has an Intent-Revealing API for Reversal

```java
import java.util.Comparator;

Comparator<Integer> ascending = Integer::compare;
Comparator<Integer> descending = ascending.reversed();

System.out.println(ascending.compare(2, 5) < 0);  // true
System.out.println(descending.compare(2, 5) > 0); // true
```

For reversing comparison order, `Comparator.reversed()` expresses intent far more clearly than writing a generic `flip` just to invert a comparator. Prefer specialized APIs with clear named contracts when available.

### 11.5. Correctness Laws Do Not Guarantee Identical Performance

`flip(flip(f))` yields the same observable results for matching inputs, yet two wrappers may allocate extra function objects or interact differently with the JIT. This is a **semantic law of function transformations**, not a guarantee of identical bytecode or runtime.

## 12. What If a Function Takes Three Parameters?

In practice, many functions accept `locale`, `policy`, and `data`. With three parameters, there are **multiple permutations**, not just a single `flip`.

```java
static String render(
    String locale,
    String style,
    String input
) {
    return "[" + locale + "/" + style + "] " + input;
}
```

Suppose we need a renderer for locale `"vi"` and style `"compact"`. The clearest option is often a factory:

```java
import java.util.function.Function;

static Function<String, String> rendererFor(
    String locale,
    String style
) {
    return input -> render(locale, style, input);
}

Function<String, String> compactVi =
    rendererFor("vi", "compact");

System.out.println(compactVi.apply("Hóa đơn"));
// [vi/compact] Hóa đơn
```

### 12.1. Grouping Configuration into a Value Object

As configuration parameters grow, a named record is usually easier to maintain than a multi-layer `curry` chain:

```java
import java.util.Objects;
import java.util.function.Function;

record RenderConfig(String locale, String style) {
    RenderConfig {
        Objects.requireNonNull(locale, "locale");
        Objects.requireNonNull(style, "style");
    }
}

static Function<String, String> forConfig(
    RenderConfig config
) {
    Objects.requireNonNull(config, "config");
    return input -> render(
        config.locale(), config.style(), input
    );
}
```

The contract is now:

\[
\operatorname{forConfig} : \mathrm{Config}
\to(\mathrm{Data}\to\mathrm{Result}).
\]

It explicitly represents **all fixed context** as one immutable value before accepting varying data. Furthermore, adding a new configuration property does not force updating positional argument orders at every factory call site.

### 12.2. Do Not Build a Permutation Library When Only an API Is Needed

In theory, you could write `swap12`, `rotate`, `curry3`, or `partial3` helpers. Yet the combinatorial count and generic types quickly obscure code. For business APIs, **naming a factory after its purpose** such as `formatterFor(locale,style)` is usually better.

### 12.3. A Subtle Bug Masked When Parameters Share the Same Type

```java
static boolean between(
    int minimum,
    int maximum,
    int value
) {
    return value >= minimum && value <= maximum;
}
```

All three are `int`. Accidentally calling `between(value,minimum,maximum)` **still compiles**, yet produces wrong semantics. A domain type:

```java
record IntRange(int minimum, int maximum) {
    IntRange {
        if (minimum > maximum) {
            throw new IllegalArgumentException("Invalid range");
        }
    }

    boolean contains(int value) {
        return value >= minimum && value <= maximum;
    }
}
```

allows clear specialization via `new IntRange(10,20)::contains` without memorizing the positions of three integers. **A composable API is one where parameter roles are explicit**, not necessarily one with the most `flip` helpers.

## 13. When Turning Code into a Closure, Check Value vs. Reference Capture

A risky example when configuration is a mutable object:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

AtomicInteger minimum = new AtomicInteger(10);

IntPredicate live = value -> value >= minimum.get();

System.out.println(live.test(15)); // true
minimum.set(20);
System.out.println(live.test(15)); // false
```

`minimum` is a **reference that is never reassigned**, yet the `AtomicInteger`'s state changes. The specialized function `live` **does not fix the threshold by value**; it only fixes the **access path to the threshold source**.

### 13.1. Creating a True Snapshot

```java
final int fixedMinimum = minimum.get();
IntPredicate fixed = value -> value >= fixedMinimum;

minimum.set(30);
System.out.println(fixed.test(15)); // false (keeps threshold 20)
```

Because `fixedMinimum` is a local primitive, the callback retains the **value 20** read earlier. When `minimum` becomes 30, `fixed` continues comparing against 20.

### 13.2. A Structural Snapshot Is Not Necessarily a Deep Snapshot

```java
import java.util.List;
import java.util.function.Function;

final class MutableRule {
    int minimum;

    MutableRule(int minimum) {
        this.minimum = minimum;
    }
}

List<MutableRule> rules = List.of(new MutableRule(10));
List<MutableRule> snapshot = List.copyOf(rules);

Function<Integer, Boolean> test =
    value -> value >= snapshot.get(0).minimum;

rules.get(0).minimum = 20;

System.out.println(test.apply(15)); // false
```

`List.copyOf` makes the List structure unmodifiable, yet it retains references to the **MutableRule** instances. If an immutable policy is needed, switch to a record holding primitive values such as `record MinRule(int minimum)`, or copy/validate nested fields according to contract.

### 13.3. Do Not Confuse Caching a Function with Caching Data

If a factory builds callbacks from mutable objects, caching the callback does not make it an immutable function. For instance, caching by `policyId` when the callback reads live policy data can cause return values to drift between calls, or **cached results** to go stale. Distinguish:

- Caching a **function bound to a policy snapshot**: normally stable when the snapshot is immutable.
- Caching a **function reading a live policy**: valid when intended, though repeated calls with the same input may differ.
- Caching **results per input**: requires keys or invalidation covering every datum affecting the output.

## 14. Reordering Parameters and Evaluation Order of Effectful Expressions

In Java, argument expressions in a method call are evaluated **from left to right**. A proper `flip` calls the underlying function with **already-received values in the new order**, yet if the **expressions producing those arguments** have side effects, evaluation timing changes when call-site order is swapped.

### 14.1. Comparing Two Calls That Appear Equivalent

```java
import java.util.function.BiFunction;

static int printAndReturn(String label, int value) {
    System.out.println(label);
    return value;
}

BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

int first = subtract.apply(
    printAndReturn("A", 10),
    printAndReturn("B", 3)
);
// Prints A, then B. Result is 7.

int second = flip(subtract).apply(
    printAndReturn("B", 3),
    printAndReturn("A", 10)
);
// Prints B, then A. Result is still 7.
```

At the level of **values passed into `subtract`**, both compute `10 - 3`. However, the log order of **A/B** differs. If those expressions send requests, write to a DB, or mutate shared state, swapping argument expressions can alter the entire program's outcome.

### 14.2. Currying Separates Two Evaluations Across Time

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    curry((Integer a, Integer b) -> a - b);

Function<Integer, Integer> subtractFrom10 =
    curried.apply(printAndReturn("capture A", 10));

// Other code can run here.

int output =
    subtractFrom10.apply(printAndReturn("supply B", 3));
```

The first argument is evaluated during **specialization**, while the second is evaluated when **calling the specialized function**. This is beneficial when pinning policy upfront, yet it is also an observable timing shift if arguments perform I/O or throw exceptions.

### 14.3. Mathematical Laws Require Appropriate Assumptions

Writing:

\[
\operatorname{bindFirst}(f,a)(b)=f(a,b)
\]

expresses an equality **in terms of return value and `f`'s internal behavior given the same `a,b`**. To reason that rewriting an application expression is harmless, you must also consider:

- When `a` and `b` are **evaluated**.
- Whether they contain **references to mutable data**.
- Whether **exceptions** occur earlier or later.
- Whether **side effects** occur before `f` receives its values.
- Whether the callback is invoked or short-circuited.

In FP, pure functions and immutable data make these laws straightforward to apply; with effects, stricter contracts are needed.

## 15. Validation and Exceptions: When Should Config Be Checked?

Reordering and currying often bring an important shift: **configuration is known early**, so it can be validated **once** when building the specialized function.

### 15.1. Fail-Fast Factory

```java
import java.util.function.IntPredicate;

static IntPredicate minimumAge(int minimum) {
    if (minimum < 0 || minimum > 150) {
        throw new IllegalArgumentException(
            "Invalid minimum age"
        );
    }
    return age -> age >= minimum;
}
```

Contract:

- On invalid config, the exception is thrown immediately when `minimumAge(minimum)` is called.
- On success, every `test` invocation relies on the already-validated threshold.
- If `age` has its own constraints, they can be checked inside the callback or upstream per business layer.

### 15.2. Deferred Validation

```java
static IntPredicate minimumAgeDeferred(int minimum) {
    return age -> {
        if (minimum < 0 || minimum > 150) {
            throw new IllegalArgumentException(
                "Invalid minimum age"
            );
        }
        return age >= minimum;
    };
}
```

This version lets you **construct the callback** with a bad threshold and only **throws when the callback runs**. If the callback sits inside a lazy Stream and the terminal operation skips traversal, the error might never surface as expected.

### 15.3. Error Timing Is Part of the API

Two designs cannot be declared "completely equivalent" if one throws at **initialization** while the other throws during **data processing**. For configuration factories, fail-fast is typically advantageous because:

- Policy errors are detected before processing thousands of records.
- Validation does not repeat on every item.
- Specialized callbacks can depend on verified invariants.

However, if lazy loading or failing only when a resource is actually used is a design requirement, error timing must be specified clearly. No single rule says "earlier validation is universally right" in all scenarios.

### 15.4. Immutability Keeps Validation Valid

If `minimum` is a captured primitive, nothing elsewhere can alter it back to an unvalidated state. If a factory holds **a mutable object** after validating it, the caller can mutate that object into an invalid state before the next invocation. Copy needed fields, use immutable value objects, or enforce proper ownership rules.

## 16. Specialization in Lazy Streams: Keeping One Rule Across a Batch

Specialized functions are often passed into a Stream:

```java
import java.util.List;
import java.util.function.IntPredicate;

IntPredicate adult = atLeast(18);

List<Integer> ages = List.of(15, 18, 21);
int[] selected = ages.stream()
    .mapToInt(Integer::intValue)
    .filter(adult)
    .toArray();
// selected is [18, 21].
```

Here `adult` captures the primitive threshold 18; even though the Stream processes elements lazily when terminal `toArray()` runs, the policy remains unchanged. Still, **lazy Streams** carry their own caveats.

### 16.1. Do Not Place Business Side Effects Inside a Mapper

```java
import java.util.List;

long n = List.of("A", "B", "C").stream()
    .map(value -> {
        System.out.println("transform " + value);
        return value.toLowerCase(java.util.Locale.ROOT);
    })
    .count();
```

`count()` can deduce the count directly from the `List` source **without executing the mapper** if the pipeline cannot change element count. Converting the mapper into curried or data-last form does not force the callback to run once per element.

When you must **write to a database, audit, or send emails**, place effects at an orchestration boundary with explicit error, retry, and transaction contracts. For **data transformation**, pure mappers and result-returning terminals are appropriate.

### 16.2. A Batch Can Accidentally Span Multiple Policy Versions

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger currentMinimum = new AtomicInteger(10);

List<Integer> values = List.of(9, 15, 21);

var liveRule = (java.util.function.IntPredicate)
    value -> value >= currentMinimum.get();
```

If another component modifies `currentMinimum` while elements are filtered, each predicate call can observe **a different threshold**. `AtomicInteger` prevents torn numeric reads, yet does not guarantee **every item sees the same version**.

To pin a single version:

```java
final int minimumAtStart = currentMinimum.get();
java.util.function.IntPredicate fixedRule =
    value -> value >= minimumAtStart;

int[] result = values.stream()
    .mapToInt(Integer::intValue)
    .filter(fixedRule)
    .toArray();
```

Specializing the policy once and reusing it for the batch creates a clean boundary for testing and explaining outputs.

### 16.3. Do Not Confuse Parameter Order with Result Order

Reordering a function's parameters **does not** cause `parallelStream()` to preserve or discard output order by any new rule. The source's encounter order, intermediate operations, and terminal operation dictate the ordering contract. For example, `map(...).toList()` on an ordered List preserves encounter order in output even if elements compute in parallel; `forEach` in parallel mode makes no order guarantee for actions.

### 16.4. Do Not Reuse a Consumed Stream

Reusing a **specialized function** is valid:

```java
java.util.function.Function<String, Boolean> minFive =
    text -> text.length() >= 5;

boolean a = minFive.apply("hello");
boolean b = minFive.apply("hi");
```

However, a **Stream after a terminal operation** cannot be consumed a second time. To apply the same rule to two sources, open **two new Streams** and reuse `minFive` or the corresponding `Predicate`.

## 17. Controlling Cost and Clarity

Reordering parameters and creating closures typically incur tiny overhead inside rich processing pipelines, yet they are not strictly "free" under every implementation.

### 17.1. Potential Costs to Measure

- Extra closures or wrappers for `flip`, `curry`, and `bindFirst`.
- Boxing/unboxing when using `BiFunction<Integer,...>` instead of primitive interfaces.
- Repeated validation checks if configuration is not separated properly.
- Retaining references to large objects longer because a callback captures them.
- Unnecessary copies if a large config snapshot is duplicated per item.
- Indirect call overhead versus a tight direct loop on a tiny hot path.

The JIT can inline wrappers and eliminate certain allocations under favorable conditions. Do not infer speed from **syntactic brevity** or assume currying/flip always causes high overhead.

### 17.2. Specialize at the Right Layer

```java
// Usually sensible design:
// Policy fixedPolicy = readPolicyOnce();
// Function<Line, Output> calculate = calculatorFor(fixedPolicy);
// List<Output> outputs = lines.stream()
//     .map(calculate)
//     .toList();
```

Versus:

```java
// Anti-pattern if calculatorFor validates/copies heavy config:
// List<Output> outputs = lines.stream()
//     .map(line -> calculatorFor(policy).apply(line))
//     .toList();
```

The latter recreates the function and repeats validation/copying **per item**. When the policy is stable across a batch, create it once outside the pipeline. This is a sound way to **separate setup work from per-element work**, rather than a blanket promise of faster execution on every JVM.

### 17.3. Do Not Force All Code into Nested `apply` Expressions

```java
// Readable when callers just need one computation:
// Money result = price(policy, item);
//
// Harder to read with no clear gain:
// Money result = curry(priceFunction).apply(policy).apply(item);
```

If a helper is used only once and never enters a composition pipeline, a well-named direct method is easier to maintain. FP aims for **clear data and rules**, not maximizing lambda density.

### 17.4. Performance Rules Come After Correctness Rules

A meaningful benchmark must compare identical **inputs, outputs, validation, exceptions, and mutability contracts**. You cannot drop validation in a curried variant and claim it beats a two-argument API. Replacing checked `long` arithmetic with overflowing arithmetic for speed **changes the semantics**.

## 18. Java 17 Case Study: Pinning a Pricing Policy Across Many Order Lines

### 18.1. Problem Statement

A cart-pricing service supports two invocation styles:

1. **Direct:** compute `price(policy, line)` for a single line.
2. **Specialized:** select `Policy` once, build `Function<Line,PricedLine>`, and pass it to `map` for batch processing.

A legacy API may be written `priceDataFirst(line,policy)`, while the team wants to specialize functions **by policy**. We will demonstrate both `bindFirst` on a config-first API and `flip` on a data-first API.

Data requirements:

- `Policy` has `version >= 0` and a discount percentage in **basis points** from 0 to 10000.
- `Line` contains a non-blank SKU, non-negative unit cents, and positive quantity.
- Original price is `unitCents × quantity`.
- Line discount is `floor(originalCents × discountBps / 10000)`; arithmetic uses `long` and `Math.*Exact` to detect overflow.
- Payable amount for the line is `original - discount`.
- A quote applies **one policy version** to all lines and returns a `Quote` holding an unmodifiable list.
- Never mutate inputs or read clocks/databases inside core functions.

### 18.2. Standalone Program

Create `ParameterOrderPricingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class ParameterOrderPricingDemo {
    private ParameterOrderPricingDemo() {}

    record Policy(long version, int discountBps) {
        Policy {
            if (version < 0 ||
                discountBps < 0 || discountBps > 10_000) {
                throw new IllegalArgumentException(
                    "Invalid pricing policy"
                );
            }
        }
    }

    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }

        long originalCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record PricedLine(
        String sku,
        long originalCents,
        long discountCents,
        long payableCents
    ) {
        PricedLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                originalCents < 0 ||
                discountCents < 0 ||
                payableCents < 0 ||
                Math.addExact(discountCents, payableCents)
                    != originalCents) {
                throw new IllegalArgumentException(
                    "Invalid priced line"
                );
            }
        }
    }

    record Quote(
        long policyVersion,
        List<PricedLine> lines,
        long totalCents
    ) {
        Quote {
            if (policyVersion < 0) {
                throw new IllegalArgumentException(
                    "Invalid policy version"
                );
            }
            lines = List.copyOf(lines);
            long calculated = 0L;
            for (PricedLine line : lines) {
                calculated = Math.addExact(
                    calculated, line.payableCents()
                );
            }
            if (calculated != totalCents) {
                throw new IllegalArgumentException(
                    "Quote total mismatch"
                );
            }
        }
    }

    // Config-first: Policy in an easy-to-bind position.
    static PricedLine price(Policy policy, Line line) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(line, "line");

        long original = line.originalCents();
        long scaled = Math.multiplyExact(
            original, (long) policy.discountBps()
        );
        long discount = scaled / 10_000L;
        long payable = Math.subtractExact(
            original, discount
        );

        return new PricedLine(
            line.sku(), original, discount, payable
        );
    }

    // Same result, but legacy API is data-first.
    static PricedLine priceDataFirst(
        Line line,
        Policy policy
    ) {
        return price(policy, line);
    }

    static <A, B, R> BiFunction<B, A, R> flip(
        BiFunction<A, B, R> function
    ) {
        Objects.requireNonNull(function, "function");
        return (b, a) -> function.apply(a, b);
    }

    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixed
    ) {
        Objects.requireNonNull(function, "function");
        return second -> function.apply(fixed, second);
    }

    static Function<Line, PricedLine> pricingFor(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        BiFunction<Policy, Line, PricedLine> original =
            ParameterOrderPricingDemo::price;

        return bindFirst(original, policy);
    }

    static Function<Line, PricedLine> pricingFromDataFirst(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        BiFunction<Line, Policy, PricedLine> dataFirst =
            ParameterOrderPricingDemo::priceDataFirst;

        // Reorder (Line,Policy) to (Policy,Line),
        // then fix Policy.
        return bindFirst(flip(dataFirst), policy);
    }

    static Quote quote(
        Policy policy,
        List<Line> source
    ) {
        Objects.requireNonNull(policy, "policy");
        List<Line> input = List.copyOf(source);

        // Factory is invoked once for the batch.
        Function<Line, PricedLine> calculate =
            pricingFor(policy);

        List<PricedLine> priced = input.stream()
            .map(calculate)
            .toList();

        long sum = 0L;
        for (PricedLine item : priced) {
            sum = Math.addExact(
                sum, item.payableCents()
            );
        }
        return new Quote(
            policy.version(), priced, sum
        );
    }

    public static void main(String[] args) {
        Policy p7 = new Policy(7L, 1_000); // 10% off.
        Line book = new Line("BOOK", 1_000L, 2);
        Line pen = new Line("PEN", 250L, 2);

        PricedLine direct = price(p7, book);
        PricedLine viaFactory =
            pricingFor(p7).apply(book);
        PricedLine viaFlip =
            pricingFromDataFirst(p7).apply(book);

        if (!direct.equals(viaFactory) ||
            !direct.equals(viaFlip)) {
            throw new AssertionError(
                "Parameter-order mismatch"
            );
        }

        List<Line> mutableBasket = new ArrayList<>();
        mutableBasket.add(book);
        mutableBasket.add(pen);

        Quote first = quote(p7, mutableBasket);
        System.out.println(first.policyVersion()); // 7
        System.out.println(first.totalCents());     // 2250

        Policy p8 = new Policy(8L, 2_000); // 20% off.
        mutableBasket.add(
            new Line("ERASER", 100L, 1)
        );

        Quote second = quote(p8, mutableBasket);
        System.out.println(second.policyVersion()); // 8
        System.out.println(second.totalCents());     // 2080

        // Older quote version is unaffected by basket mutations.
        if (first.totalCents() != 2250L ||
            first.lines().size() != 2) {
            throw new AssertionError(
                "Old quote unexpectedly changed"
            );
        }

        // Result list structure is unmodifiable.
        try {
            first.lines().clear();
            throw new AssertionError("Quote should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Success: quote structure cannot be modified.
        }

        System.out.println("PASS");
    }
}
```

### 18.3. How to Run and Expected Output

With JDK 17, in the directory containing the file:

```bash
javac ParameterOrderPricingDemo.java
java ParameterOrderPricingDemo
```

Main output lines:

```text
7
2250
8
2080
PASS
```

Version 7's two lines total `2000 + 500 = 2500` cents originally; a 10% per-line discount yields `1800 + 450 = 2250`. Version 8 adds `100` cents from the eraser for `2600` cents originally; 20% off produces `2080`.

### 18.4. Why Does This Case Study Highlight **Parameter Order**?

```text
Config-first:
  price(policy, line)
       |
  bindFirst(price, policy)
       |
       v
  Function<Line,PricedLine>
       |
  lines.stream().map(function).toList()

Data-first:
  priceDataFirst(line, policy)
       |
    flip(...)
       |
  (policy, line) -> PricedLine
       |
  bindFirst(..., policy)
       |
       v
  Function<Line,PricedLine>
```

Both paths yield **a function specialized by policy**. There is no business requirement forcing a full rewrite of legacy data-first APIs if an adapter like `pricingFromDataFirst` works cleanly. In Java, a well-named factory is often friendlier than making callers assemble `flip` and `bindFirst` themselves.

### 18.5. Limitations and Trade-Offs

- `List.copyOf(source)` creates a **structural** snapshot, assuming no concurrent thread mutates the source during copying; `Line` and `PricedLine` hold only immutable components.
- There is no **database transaction**, unique quote ID, inventory check, or expiration timestamp; those are separate requirements.
- `Math.multiplyExact(original,discountBps)` can overflow on the intermediate product even when the final mathematical discount fits in `long`; this is the chosen **fail-loudly** policy. Complex currency systems require `BigDecimal`/`BigInteger` models and explicit rounding rules.
- Passing a policy into a `Function` does not make a mutable policy thread-safe; this example uses an immutable record validated in its constructor.
- Results are reproducible for the provided policy snapshot; if a service loads live policies elsewhere, **version selection timing** must still be defined.

## 19. Testing `flip`, Currying, and Partial Application Laws

Testing only a single example can miss argument-swapping bugs, especially when both arguments share the same type. Verify **algebraic relationships** across multiple values.

### 19.1. Three Important Laws

For valid inputs and pure functions:

**Law 1 — Double Flip:**

\[
\operatorname{flip}(\operatorname{flip}(f))(a,b)=f(a,b).
\]

**Law 2 — Bind and Original Function:**

\[
\operatorname{bindFirst}(f,a)(b)=f(a,b),
\]

\[
\operatorname{bindSecond}(f,b)(a)=f(a,b).
\]

**Law 3 — Curry and Original Function:**

\[
\operatorname{curry}(f)(a)(b)=f(a,b).
\]

These laws safeguard **changing how arguments are supplied without altering the return value**. They do not guarantee callbacks run at the same time in side-effecting programs, nor do they guarantee identical performance.

### 19.2. Standalone Java 17 Law Test Program

Create `ParameterOrderLawsDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class ParameterOrderLawsDemo {
    private ParameterOrderLawsDemo() {}

    static <A, B, R> BiFunction<B, A, R> flip(
        BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return (b, a) -> f.apply(a, b);
    }

    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> f,
        A a
    ) {
        Objects.requireNonNull(f, "f");
        return b -> f.apply(a, b);
    }

    static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f,
        B b
    ) {
        Objects.requireNonNull(f, "f");
        return a -> f.apply(a, b);
    }

    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return a -> b -> f.apply(a, b);
    }

    static void assertEqual(
        Object actual,
        Object expected,
        String description
    ) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                description + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        // Non-commutative and A != B by type.
        BiFunction<String, Integer, String> repeat =
            (text, times) -> text.repeat(times);

        for (String text : List.of("", "a", "xy")) {
            for (int times : List.of(0, 1, 3)) {
                String expected = repeat.apply(text, times);

                assertEqual(
                    flip(flip(repeat)).apply(text, times),
                    expected,
                    "flip twice"
                );

                assertEqual(
                    bindFirst(repeat, text).apply(times),
                    expected,
                    "bind first"
                );

                assertEqual(
                    bindSecond(repeat, times).apply(text),
                    expected,
                    "bind second"
                );

                assertEqual(
                    curry(repeat).apply(text).apply(times),
                    expected,
                    "curry"
                );

                assertEqual(
                    bindFirst(flip(repeat), times).apply(text),
                    expected,
                    "flip then bind first"
                );
            }
        }

        // Verify associativity of composing three pure functions.
        Function<Integer, Integer> addTwo = x -> x + 2;
        Function<Integer, Integer> doubleIt = x -> x * 2;
        Function<Integer, String> show = x -> "#" + x;

        Function<Integer, String> left =
            addTwo.andThen(doubleIt).andThen(show);

        Function<Integer, String> right =
            addTwo.andThen(doubleIt.andThen(show));

        for (int input : List.of(-3, 0, 5)) {
            assertEqual(
                left.apply(input),
                right.apply(input),
                "composition grouping"
            );
        }

        System.out.println("ALL LAW CHECKS PASSED");
    }
}
```

Run with JDK 17:

```bash
javac ParameterOrderLawsDemo.java
java ParameterOrderLawsDemo
```

The goal is to safeguard the **value contract** of helpers. The program does not measure throughput and cannot replace tests covering exception or side-effect timing in real applications.

### 19.3. Which Values Should Property-Based Tests Generate?

Once deterministic tests exist, seeded generation can exercise:

- Two parameters of **different types**, e.g. `(String,Integer)`.
- Two parameters of the **same type in non-commutative operations**, e.g. subtraction.
- Empty elements, Unicode strings, length boundaries, and `times=0`.
- Partial functions with restricted domains (e.g. division) and explicit exception policies.
- Functions returning immutable value objects compared with `equals`.

If inputs can overflow or the base function has side effects, reason explicitly about **observable equivalence** and errors. Never treat algebraic laws as a license to reorder side effects.

### 19.4. Testing Error Timing of Specialized APIs

In Section 15, `minimumAge(-1)` must throw immediately when constructing the callback. That tests **when the error is thrown**, distinct from testing `rule.test(age)`. Keep tests for both phases whenever refactoring factories or parameter orders.

## 20. TypeScript: Building Pipelines from Data-Last Factories

A concise TypeScript pattern has each factory return a single-input transformation:

```ts
type Product = {
  sku: string;
  priceCents: number;
};

const minPrice = (minimum: number) =>
  (product: Product): boolean =>
    product.priceCents >= minimum;

const addTax = (rate: number) =>
  (cents: number): number =>
    Math.round(cents * (1 + rate));

const toPrice = (product: Product): number =>
  product.priceCents;

function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): (value: A) => C {
  return value => second(first(value));
}

const taxedPrice = pipe2(toPrice, addTax(0.08));

const products: Product[] = [
  { sku: "A", priceCents: 1000 },
  { sku: "B", priceCents: 500 },
  { sku: "C", priceCents: 2000 }
];

const selected = products
  .filter(minPrice(1000))
  .map(taxedPrice);

console.log(selected); // [1080, 2160]
```

Here:

1. `minPrice(1000)` specializes a `Predicate` for the threshold.
2. `addTax(0.08)` specializes the rate; its result is `number -> number`.
3. `pipe2(toPrice, addTax(0.08))` creates `Product -> number`.
4. `filter` and `map` accept **single-parameter functions** without knowing configuration details.

**Arithmetic caveat:** JavaScript's `number` uses floating-point representation and `Math.round` follows JS rounding rules, which does not automatically guarantee exact monetary math across all amounts and tax rates. The example above strictly demonstrates **API shape and composition**, not a production financial implementation. Real money handling requires explicit policies for integer cents, safe-integer bounds, currencies, rounding, and errors.

### 20.1. Where Is Data-Last, and When Does Data Arrive?

`minPrice(1000)` and `addTax(0.08)` are **configuration selection** steps. They produce reusable callbacks ready for incoming records. Each element of `products` is the **final data** supplied to each transformation.

### 20.2. Rewrite the Original API or Just Write an Adapter?

Given existing code:

```ts
const hasMinPrice = (
  product: Product,
  minimum: number
) => product.priceCents >= minimum;
```

we can write an adapter:

```ts
const minPriceFromDataFirst = (minimum: number) =>
  (product: Product) => hasMinPrice(product, minimum);
```

There is no need to refactor every existing caller of `hasMinPrice(product,minimum)`. Adapters let legacy APIs and pipeline style coexist as long as they share the **same validation policy and semantics**.

### 20.3. Avoid Recreating a Factory Inside Each Element

```ts
// Potentially wasteful if factory validates/copies heavy config:
const result = products.map(product =>
  addTax(0.08)(product.priceCents)
);

// Select config once:
const tax8 = addTax(0.08);
const result2 = products.map(product =>
  tax8(product.priceCents)
);
```

Both produce the same outcome in this pure-helper example. Yet if a factory builds lookup indices, validates/copies large configs, or allocates objects, specializing outside the pipeline avoids repeated setup work. If the factory has side effects, changing invocation timing/count becomes a **behavioral change** that demands a design review rather than just an optimization.

## 21. Common Misconceptions and Implementation Pitfalls

| Misconception | Reality to Remember |
| --- | --- |
| "`flip` reverses the computed value into an opposite result." | It swaps **incoming argument positions**, then routes them back to original slots when calling `f`. |
| "`flip(f)(a,b)` always equals `f(a,b)`." | Only true for certain operations; usually false for subtraction or comparison. |
| "`flip` and `curry` are the same." | Flip swaps order; curry converts call structure into multiple single-argument functions. |
| "Partial application is the same as composition." | Partial application fixes arguments; composition feeds one function's output into another's input. |
| "Data-last means data is not an input." | Data is still an input, just placed conveniently for pipelining. |
| "Config-first is always superior to data-first." | Depends on direct call frequency, specialization needs, libraries, and ergonomics. |
| "Currying a data-first function automatically fixes config." | Currying binds the **leftmost parameter first**; use flip/bind-second if config is on the right. |
| "Every binary function should become `Function<A,Function<B,R>>`." | In Java, a direct method or named factory is often more readable. |
| "Reordering a function's parameters reorders pipeline stages." | `flip` is distinct from `compose`/`andThen`. |
| "`compose` and `andThen` run stages in the same direction." | `compose(before)` runs `before` first; `andThen(after)` runs `after` last. |
| "Same-typed parameters are semantically protected by the compiler." | The compiler cannot distinguish the business roles of two `int`s or two `String`s. |
| "`List.copyOf` deep-copies every nested config object." | It snapshots structure only; mutable elements stay aliased. |
| "Capturing a config reference fixes configuration state." | A fixed reference can still point to a mutable object modified elsewhere. |
| "`AtomicInteger` makes callbacks pure." | It provides atomic state semantics; values can still change over time. |
| "Turning a factory into a lambda preserves error timing." | Validation may run at creation time or callback invocation time. |
| "`flip` cannot alter side-effect order." | Call-site argument expressions can be evaluated in a different order. |
| "`flip(flip(f))` guarantees identical runtime." | Semantic laws do not guarantee identical JIT behavior, allocations, or speed. |
| "Putting logic inside a lambda makes it a pure function." | Side effects and external state persist regardless of lambda syntax. |
| "`Stream.map` definitely invokes the mapper per element." | Intermediate operations are lazy; `count` may skip mappers when unnecessary. |
| "Calling a factory inside every callback is always cheap." | Setup may repeat unnecessarily; inspect factory cost and purity. |
| "For three parameters, write all permutation helpers." | Grouping config in a value object or named factory is usually clearer. |
| "Reversing a `Comparator` should use `flip` everywhere." | `Comparator.reversed()` states intent and contract cleanly. |
| "Parameter order can be changed on a whim." | Public APIs require consistency, readability, and a migration path. |
| "Replacing data-first with data-last preserves error semantics." | Config evaluation and validation timing can shift. |
| "A single coinciding test value proves `flip` is correct." | Test non-commutative functions and distinct-type parameters. |
| "Putting policy first guarantees a quote uses one version." | Only when policy is pinned as an **immutable snapshot** for the batch. |
| "Faster JMH numbers justify removing validation." | No; benchmarks must preserve the full contract. |
| "Returning a closure from a service is lifecycle-harmless." | Callbacks can retain large receivers/configs long-term; mind resource ownership. |
| "Flip can fix any type mismatch in composition." | Connected outputs/inputs must type-match; swapping a BiFunction's inputs may not help. |
| "Converting every API to one style is the end goal." | The goal is sound semantics, easy specialization, composability, and maintainability. |

## 22. Practice Exercises with Solutions

The exercises progress from reading function types, reordering parameters, and specialization to API design and reasoning about side effects. Snippets assume standard imports (`java.util.function.*`, `java.util.*`) and the `flip`/`bindFirst`/`bindSecond`/`curry` helpers defined in sections 3–5 unless the prompt asks you to implement them. Do not merge snippets with duplicate names into a single file; complete standalone runnable programs appear in sections 18 and 19.

### Exercise 1 — Identify the Roles of Two Parameters

```java
static boolean containsAtLeast(
    int minimum,
    String text
) {
    return text.length() >= minimum;
}
```

**Question:** If you want a function checking whether strings have length at least 8, which parameter should be fixed?

**Answer:** Fix `minimum = 8`, leaving `String text` as the varying input. You can write:

```java
Predicate<String> minEight =
    text -> containsAtLeast(8, text);
```

In a curried factory, having `minimum` first makes partial application convenient.

### Exercise 2 — What Does `flip` Do?

```java
BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

BiFunction<Integer, Integer, Integer> reverse =
    flip(subtract);
```

**Question:** What is `reverse.apply(2,10)`?

**Answer:** `8`, because `reverse.apply(2,10)` invokes `subtract.apply(10,2)`. Meanwhile `reverse.apply(10,2)` equals `-8`. Subtraction is not commutative.

### Exercise 3 — Type of `flip`

If `f` has type `BiFunction<String,Integer,Boolean>`, what is the type of `flip(f)`?

**Answer:** `BiFunction<Integer,String,Boolean>`. The two argument types swap positions; the result type `Boolean` stays unchanged.

### Exercise 4 — What Type Remains After `bindFirst`?

```java
BiFunction<Integer, String, Boolean> longEnough =
    (min, value) -> value.length() >= min;

Function<String, Boolean> f = bindFirst(longEnough, 5);
```

**Question:** What does `f.apply("abcd")` return? What does `f.apply("abcde")` return?

**Answer:** `false` and `true`, respectively. `min=5` is fixed; `value` remains the input of the specialized function.

### Exercise 5 — `bindSecond` on a Data-First API

```java
BiFunction<String, Integer, Boolean> longEnough =
    (value, min) -> value.length() >= min;
```

**Question:** Create a `Function<String,Boolean>` checking min=5 without using `flip`.

**Answer:**

```java
Function<String, Boolean> minFive =
    bindSecond(longEnough, 5);
```

This directly binds the **second parameter** without creating an argument-swapping wrapper.

### Exercise 6 — How Do Bind and Flip Relate?

**Question:** Which two expressions give identical results on every valid `String`?

```java
Function<String, Boolean> a =
    bindSecond(longEnough, 5);
Function<String, Boolean> b =
    bindFirst(flip(longEnough), 5);
```

**Answer:** `a.apply(text) == b.apply(text)` by the argument-binding law. `flip` turns `(String,Integer)` into `(Integer,String)`, and `bindFirst` then fixes `5`.

### Exercise 7 — What Does Currying Change?

Given `BiFunction<Integer,String,Boolean> valid`, what is the type of `curry(valid)`?

**Answer:** `Function<Integer,Function<String,Boolean>>`. The outer function takes an `Integer` and returns a function taking a `String` and returning `Boolean`. Currying does not change the semantic order of the two inputs.

### Exercise 8 — Currying Data-First Does Not Yield Config-First

```java
BiFunction<String, Integer, Boolean> lengthAtLeast =
    (value, min) -> value.length() >= min;
```

**Question:** Does `curry(lengthAtLeast).apply("Hello")` hold data or configuration?

**Answer:** It holds **data** (`"Hello"`) and returns `Function<Integer,Boolean>`. To fix `minimum`, use `curry(flip(lengthAtLeast)).apply(5)` or `bindSecond(lengthAtLeast,5)`.

### Exercise 9 — Specializing a `BiPredicate`

```java
BiPredicate<Integer, String> valid =
    (min, value) -> value.length() >= min;
```

**Question:** Create a `Predicate<String>` with threshold 3 for `Stream.filter`.

**Answer:**

```java
Predicate<String> atLeast3 =
    value -> valid.test(3, value);

List<String> kept = List.of("a", "abc", "abcd")
    .stream()
    .filter(atLeast3)
    .toList();
// [abc, abcd]
```

You can also use the `fixFirst` helper from Section 9 to avoid boilerplate when multiple predicates need bound arguments.

### Exercise 10 — Do `compose` and `andThen` Run in the Same Direction?

```java
Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> addThree = x -> x + 3;
```

**Question:** What are `doubleIt.andThen(addThree).apply(5)` and `doubleIt.compose(addThree).apply(5)`?

**Answer:** `13` and `16`. `andThen` doubles first then adds; `compose` adds first then doubles.

### Exercise 11 — How Does `flip` Differ from `compose`?

**Question:** If `f:(A,B)->R` and `g:X->A`, why cannot `flip(f)` alone produce `X->R`?

**Answer:** `flip(f)` still requires **two inputs** of types `B,A`. To produce `X->R`, you must either supply `B` or an appropriate mapper, and wire `g` into slot `A`. Composition requires output/input type alignment; flip only reorders argument slots.

### Exercise 12 — TypeScript Data-Last

Convert:

```ts
const beginsWith = (text: string, prefix: string) =>
  text.startsWith(prefix);
```

into a form that **fixes prefix first** and processes multiple strings.

**Answer:**

```ts
const startsWith = (prefix: string) =>
  (text: string) => text.startsWith(prefix);

const beginsFun = startsWith("fun");
console.log(["function", "java", "functional"]
  .filter(beginsFun));
// ["function", "functional"]
```

### Exercise 13 — Recomputing a Non-Commutative Example

```java
BiFunction<Integer, Integer, Boolean> greater =
    (a, b) -> a > b;
```

**Question:** What are `greater.apply(10,3)`, `flip(greater).apply(3,10)`, and `flip(greater).apply(10,3)`?

**Answer:** `true`, `true`, and `false`, respectively. Passing arguments in swapped order to the flipped function preserves the same `a>b` relation.

### Exercise 14 — Three Parameters of the Same Type

```java
static boolean between(int minimum, int maximum, int value) {
    return value >= minimum && value <= maximum;
}
```

**Question:** Why is `between(value,minimum,maximum)` dangerous even though the compiler raises no error?

**Answer:** All three parameters have type `int`, so the compiler cannot verify **roles**. Use `record IntRange(minimum,maximum)` with `contains(value)`, or a factory `within(min,max)` returning `IntPredicate` with validation to prevent ordering bugs.

### Exercise 15 — Snapshotting Config at Function Creation

```java
AtomicInteger minimum = new AtomicInteger(10);
IntPredicate live = x -> x >= minimum.get();

final int fixedMinimum = minimum.get();
IntPredicate fixed = x -> x >= fixedMinimum;

minimum.set(20);
```

**Question:** What are `live.test(15)` and `fixed.test(15)`?

**Answer:** `false` and `true`. `live` reads the current state 20; `fixed` keeps the primitive snapshot 10. Parameter order and specialization do not confer purity if the callback reads mutable state.

### Exercise 16 — `List.copyOf` and Nested Aliases

A factory stores `List<MutableRule> rulesSnapshot = List.copyOf(rules)` and reads `rulesSnapshot.get(0).minimum`. The caller mutates `rules.get(0).minimum`. Can the callback see the change?

**Answer:** Yes. `List.copyOf` does not deep-copy `MutableRule`; both lists hold references to the same element. Use immutable value objects or copy relevant fields for a deep value snapshot.

### Exercise 17 — Curried Functions Can Shift Error Timing

**Prompt:** A factory receives a negative minimum, yet validates only inside the returned `value -> ...` lambda. If the callback is constructed and never invoked, will an error appear?

**Answer:** Not necessarily. When validation lives **inside the callback**, the error surfaces only when the callback actually executes; if the callback sits in a lazy Stream whose terminal operation skips it, validation may not happen. If invalid config must fail immediately, validate **before `return`** inside the factory.

### Exercise 18 — Side Effects in Argument Expressions

```java
BiFunction<Integer, Integer, Integer> f =
    (a, b) -> a - b;
```

**Question:** Will `f.apply(logAndReturn("A",10), logAndReturn("B",3))` and `flip(f).apply(logAndReturn("B",3), logAndReturn("A",10))` always produce the same log order?

**Answer:** No. Java evaluates arguments left-to-right; the first logs `A` then `B`, while the flipped call logs `B` then `A`. Both return 7 arithmetically if the helper returns the given values, yet the effect ordering differs.

### Exercise 19 — Why Can't `map` Guarantee Auditing?

```java
long count = items.stream()
    .map(item -> {
        audit(item);
        return item;
    })
    .count();
```

**Answer:** A mapper is a lazy intermediate operation; when `count` can read size directly from the source, it may skip calling the mapper. Rewriting the mapper in curried or config-first form does not change that guarantee. Auditing requires a mechanism with explicit execution, failure, retry, and idempotency contracts.

### Exercise 20 — Batch-Level Specialization

A pipeline handles 10,000 records, and each `calculatorFor(policy)` call parses a policy JSON and builds lookup tables. Should the factory be called inside `map` or before the pipeline?

**Answer:** If the policy is stable across the batch, **validate/parse and create the calculator once**, then pass the calculator into `map`. This avoids repeating setup; still compare under the exact same contract and measure if cost is a bottleneck. If the policy must stay live per item, building once changes semantics—decide the contract first.

### Exercise 21 — Distinguishing Holding a Version vs. Holding a Reference

A `PolicyStore` wraps `AtomicReference<Policy>`, where `Policy` is an immutable record. When generating a quote, should the callback call `store.get()` per item, or read `Policy policyAtStart = store.get()` once?

**Answer:** If each quote must be consistent, read **one `Policy` snapshot at the start of the call** and construct `pricingFor(policyAtStart)`. Reading per item allows rules to shift mid-map. Publishing/committing policies and saving quotes to the DB still carry their own contracts.

### Exercise 22 — Applying Two APIs to the Same Outcome

In `ParameterOrderPricingDemo`, with `Policy(7,1000)` and `Line("BOOK",1000,2)`, what payable cents do `price(policy,line)`, `pricingFor(policy).apply(line)`, and `pricingFromDataFirst(policy).apply(line)` return?

**Answer:** All three return `1800` cents (original `2000`, 10% discount `200`). This tests equivalence across direct, bind-first, and flip-then-bind forms. It does not permit switching policy versions mid-quote.

### Exercise 23 — Arithmetic Overflow Is Part of the Contract

**Question:** If `originalCents × discountBps` overflows `long`, what does `price` in the case study do?

**Answer:** `Math.multiplyExact` throws `ArithmeticException` instead of silently wrapping negative. That is the example's policy; if a monetary system must handle larger magnitudes, pick appropriate numeric types/algorithms and rounding rules. Never switch to unchecked multiplication solely for faster benchmarks.

### Exercise 24 — Testing `flip(flip(f))`

**Prompt:** Why test both `(String,Integer)` and integer subtraction `(Integer,Integer)`?

**Answer:** Distinct types let the compiler catch positional errors. Identical types with a non-commutative operation let tests catch **semantic order swaps** invisible to the compiler. Test multiple `(a,b)` pairs rather than only equal pairs.

### Exercise 25 — Direct Method or Currying?

A `calculate(config,data)` method is invoked only once inside one controller, with no pipeline or callback sharing. Must we wrap it in `curry(calculate)`?

**Answer:** No. Direct invocation with a clear name is simpler. Currying/partial application pays off when **part of the input should be fixed to form a reusable or composable function**; do not introduce nested function layers merely for FP style.

### Exercise 26 — TypeScript Generic Flip

Given:

```ts
const join = (text: string, times: number) =>
  text.repeat(times);
```

**Question:** What is the type of `flip(join)` and how must it be called to produce `"hahaha"`?

**Answer:** Type `(times: number, text: string) => string`; call `flip(join)(3,"ha")`. Do not call `flip(join)("ha",3)` because the order has been swapped.

### Exercise 27 — Composition Associativity Law

Given pure functions `f:A->B`, `g:B->C`, and `h:C->D` total on the domain under test, do `f.andThen(g).andThen(h)` and `f.andThen(g.andThen(h))` yield the same result?

**Answer:** Yes, by associativity of function composition on values: both compute `h(g(f(x)))`. That **does not** permit arbitrarily reordering stages into `g(f(...))`, nor does it guarantee identical runtime cost.

### Exercise 28 — API Choice for a Filter with a Changing Threshold

An application has an alert threshold updated by operators. Some screens need the **latest threshold on every render**, whereas an end-of-day report export needs a **fixed threshold per report run**. Should both share a single closure reading global state?

**Answer:** Not without separating semantics. Screens can use a **live reader** with a concurrency contract. Reports should take a single policy snapshot/version, construct a specialized `Predicate` for the run, and record the version alongside the report. Parameter order organizes the factory, while **choosing live vs. snapshot** governs stability.

### Exercise 29 — Two Same-Typed Parameters with Distinct Roles

Given `transfer(int fromAccountId, int toAccountId)`, should we automatically flip it to conform to "data-last"?

**Answer:** No. These are two **domain arguments denoting source and destination**, not config/data suited for specialization. An arbitrary `flip` risks reversing transfer direction. Use named domain types, command objects, and explicit validation; never apply positional conventions mechanically.

### Exercise 30 — Writing a Safe Factory

**Prompt:** Write `startsWithPrefix(String prefix)` returning `Predicate<String>`; reject null prefix, keep prefix unchanged, and treat null input strings as `false`. Use it to filter a List.

**Answer:**

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static Predicate<String> startsWithPrefix(String prefix) {
    String fixed = Objects.requireNonNull(
        prefix, "prefix"
    );
    return value -> value != null && value.startsWith(fixed);
}

Predicate<String> startsFun = startsWithPrefix("fun");

List<String> selected =
    List.of("functional", "java", "function")
        .stream()
        .filter(startsFun)
        .toList();

System.out.println(selected);
// [functional, function]
```

The `null` policy for **prefix** is enforced in the factory; the `null` policy for **data** runs when testing values. Because `String` is immutable, capturing `fixed` requires no deep copy.

## 23. Checklist for Designing Easily Specializable and Composable Functions

### 23.1. Choosing Roles and Parameter Order

1. **What role does each parameter play?** Separate config/policy from data items being processed.
2. **Which inputs remain stable across a batch?** Those are specialization candidates.
3. **Is the function called directly or passed into pipelines?** Do not force every API into a single call style.
4. **Does the current order make binding config awkward?** Consider `bindSecond`, `flip`, or a named factory.
5. **Do parameters share types despite different meanings?** Use clear names or domain value objects to prevent accidental swaps.
6. **Are there more than two config parameters?** Consider grouping them into an immutable `Config`.
7. **Is backward compatibility needed for an older API?** Write an adapter instead of rushing to rewrite all call sites.
8. **Does the standard library already have a specialized method?** Prefer `Comparator.reversed()` over unnecessary abstractions.
9. **Does the factory name clearly state which parameter is fixed?** E.g., `minimumLength(8)`, `pricingFor(policy)`.

### 23.2. Ensuring Correctness of `flip` and Currying

10. **Does `flip` return `BiFunction<B,A,R>`?** Argument types must genuinely swap.
11. **Does `flip`'s body invoke `f.apply(a,b)`?** Do not invert the underlying logic arbitrarily.
12. **Are non-commutative operations tested?** Use subtraction, comparisons, and prefixes.
13. **Are mixed-type parameters tested?** Helps catch swapped positions.
14. **Is `flip(flip(f))` tested?** Matching inputs must yield matching outputs.
15. **Are `bindFirst` and `bindSecond` tested?** Results must match calling the original function with the fixed argument.
16. **Are `curry(f)(a)(b)` and `flipCurried` clearly distinguished?** Their call syntax and types differ.
17. **Are `compose`/`andThen` reasoned about properly?** Do not confuse swapping parameters with reordering stages.
18. **Do stage outputs and inputs align in type?** Flip does not fix arbitrary type mismatches.

### 23.3. Checking Captured Data and Effects

19. **Is config validated at the right moment?** Declare fail-fast vs. deferred behavior explicitly.
20. **Is config a primitive/immutable value or a mutable reference?** Capture does not automatically deep-copy.
21. **Can any alias still mutate config?** Avoid hidden mutable dependencies.
22. **Are nested mutable objects inside a List/Map snapshot?** `List.copyOf` only protects structure.
23. **Does a batch require one consistent policy version?** Capture a snapshot once at the batch boundary.
24. **Can the callback run lazily or short-circuit?** Keep mandatory side effects out of intermediate `map`.
25. **Can the callback execute concurrently?** Specialized functions should satisfy non-interference/thread-safety per contract.
26. **Do argument expressions have side effects?** Swapping call-site order changes evaluation order.
27. **Do exceptions depend on creation vs. invocation time?** Test both timings.
28. **Does the factory hold long-lived resource handles?** Avoid callbacks touching closed resources.
29. **Does caching key on captured config/version?** Never cache outputs solely by data if policy affects results.
30. **Does a callback shared across requests retain mutable state?** Review ownership and concurrency.

### 23.4. API Quality, Performance, and Maintainability

31. **Can a domain factory replace an overly long `apply` chain?** Prioritize readability.
32. **Did you choose an appropriate `BiFunction`, `BiPredicate`, or primitive interface?** Curb unnecessary boxing.
33. **Are you recreating a factory per item despite stable config?** Hoist setup out of `map` when beneficial.
34. **Did adding an adapter alter validation?** Preserve the exact error and output contract.
35. **Do performance comparisons keep identical semantics?** Never strip validation, overflow checks, or required copies.
36. **Is data-first/data-last order documented briefly?** API consumers need to know parameter order.
37. **Do tests verify backward compatibility?** Direct and specialized paths must match on valid domains.
38. **Is every added abstraction justified by measurable benefit?** Avoid complexity solely for style.
39. **Does a factory-created closure retain large objects too long?** Mind lifetimes and cleanup.
40. **Are magic constants consolidated into named configs?** Config/value objects beat scattered literals in pipelines.

### 23.5. Testing and Deployment

41. **Are empty inputs and boundary values tested?** Especially for filters, reductions, and value ranges.
42. **Are overflow and edge-case arithmetic tested?** Never allow silent wraparound bugs.
43. **Is invalid config at factory creation time tested?** Verify documented failure timing.
44. **Are post-creation alias mutations tested?** Distinguish live readers from snapshots.
45. **Is single-version batch consistency tested?** Do not rely on syntactic config-first position alone.
46. **Are result collections tested for immutability via accessors?** Enforce immutable outputs if promised.
47. **Are direct calls and adapters/flips tested against identical data?** Protect semantics during refactoring.
48. **Is the reason for parameter order documented?** Explain concrete specialization benefits for maintainers.

## 24. Conclusion: Reordering to Turn Configuration into a Reusable Function

In function composition, **parameter order is an API design decision**. When configuration parameters come first, we can fix them and produce a function that only needs **each element's data**. Specialized functions plug smoothly into `map`, `filter`, `andThen`/`compose` pipelines, callbacks, and orchestration layers expecting cleanly typed operations.

Key operations to distinguish:

```text
f(a, b)             // Full two-argument call.

flip(f)(b, a)       // Reorder incoming parameter positions.

curry(f)(a)(b)      // Split into two single-argument invocations.

bindFirst(f, a)(b)  // Fix the first argument.

bindSecond(f, b)(a) // Fix the second argument.

f.andThen(g)(x)     // Chain functions: g(f(x)).
```

None of these operations replaces the others. `flip` does not make subtraction commutative; currying does not automatically make a data-first function config-first; function composition does not supply configuration to a `BiFunction`.

**Java practice:** a well-named factory such as `pricingFor(policy)` or `minimumLength(8)` is often all you need. General helpers like `flip`, `bindFirst`, and `curry` shine when building reusable function combinators, though you should not force simple direct calls into hard-to-read `apply` chains.

**TypeScript practice:** the `(config) => (data) => result` shape is concise and idiomatic, especially with `array.filter`, `array.map`, and pipeline helpers. Still, the same crucial check applies: **is the captured policy an immutable value or a reference to mutable state?**

Ultimately, a sound parameter-order choice must pair with **explicit contracts for purity, mutation, validation, errors, and evaluation timing**. If reordering parameters changes I/O sequence, mixes policy revisions mid-batch, or skips validation checks, it is no longer a safe semantic refactoring.

**Core takeaway:** design functions so **shared configuration can be specialized upfront**, then compose single-input transformations over data. Reorder parameters only when doing so genuinely improves clarity and reuse while **preserving business meaning**. Combining the flexibility of higher-order functions with the discipline of immutable data and pure functions builds software that is both adaptable and easy to reason about.
