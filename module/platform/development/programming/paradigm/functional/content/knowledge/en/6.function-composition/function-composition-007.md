# Partial Application and How It Differs from Currying

Suppose an application needs to evaluate submission results using three pieces of information: a **cohort policy**, a **bonus score**, and a **specific submission**. If every submission in the same batch shares the same policy and bonus, passing those two arguments repeatedly to every call creates unnecessary repetition. We can **fix some arguments ahead of time**, producing a function that only needs to receive the submission:

```java
import java.util.function.IntUnaryOperator;

static int addExact(int value, int bonus) {
    return Math.addExact(value, bonus);
}

// Partial application: fix bonus = 5.
static IntUnaryOperator addFive() {
    return value -> addExact(value, 5);
}

IntUnaryOperator configured = addFive();
System.out.println(configured.applyAsInt(70)); // 75
System.out.println(configured.applyAsInt(90)); // 95
```

This is **partial application**: we supply one or more arguments of a computation upfront and obtain a behavior that waits for the remaining unprovided arguments.

A related—but **not synonymous**—concept is **currying**: transforming a multi-parameter function into a **chain of functions each taking a single parameter**. For example:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    bonus -> value -> Math.addExact(value, bonus);

int total = curriedAdd.apply(5).apply(70);
System.out.println(total); // 75
```

Both examples can produce a function that adds 5, yet their mental models and type signatures differ. **Partial application is the operation of fixing arguments; currying is a shape transformation of a function.** Learners need to grasp this distinction clearly to apply function composition accurately, rather than calling every lambda returning a lambda "currying" or confusing every function factory with partial application.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. We use Java 17+ as the illustrative language, progressing from model definitions, closures, and invocation order to a lab exercise, testing, side-effect boundaries, and architectural trade-offs. These ideas also apply to JavaScript, Python, Haskell, Scala, or other languages with first-class functions, even though APIs and type representations differ.

## 1. Learning Objectives

After this lesson, you can:

1. Clearly distinguish **multi-parameter functions**, **higher-order functions**, **closures**, **partial application**, and **currying**.
2. Express the difference through function types: `(A,B) → C` versus `A → (B → C)`.
3. Fix the **first, second, or multiple arguments** upfront without necessarily currying the entire function.
4. Curry and uncurry `BiFunction<A,B,R>` using generic functions in Java.
5. Create a three-parameter curried version without confusing it with an ordinary value-returning function.
6. Distinguish **function creation time** from **the time remaining arguments are applied**.
7. Explain why Java evaluates method arguments **before calling the method**, even when the final result is a lambda.
8. Identify captured values in closures and distinguish **effectively final bindings** from **deep immutability**.
9. Use `Function`, `BiFunction`, `IntUnaryOperator`, `Predicate`, and `Comparator` to compose configured rules.
10. Check the order of `compose`/`andThen` and composition conditions at each layer of a curried function.
11. Detect side effects/exceptions when creating configuration, receiving subsequent arguments, or computing the final result.
12. Understand the limitations of partial application/currying with null, overloading, generic type inference, and primitive boxing.
13. Write a complete Java 17 program for multiple cohorts with equivalent results across three invocation forms.
14. Build JUnit 5 tests for value-based behavior, curry/uncurry laws, and preserving input objects unchanged.
15. Evaluate readability, allocation, lifecycle, thread safety, and choices among lambdas, strategy classes, or direct methods.

## 2. Distinguishing Three Concepts in One Example

Consider adding two integers:

```java
static int add(int a, int b) {
    return Math.addExact(a, b);
}
```

There are three ways to use it:

| Approach | Idea | Example |
| --- | --- | --- |
| **Direct invocation** | Provide all arguments and get the result | `add(2, 3)` → `5` |
| **Partial application** | Fix `a=2`, still waiting for `b` | `addTwo(3)` → `5` |
| **Currying** | Change representation into a function taking `a` and returning a function taking `b` | `curriedAdd(2)(3)` → `5` |

In Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

BiFunction<Integer, Integer, Integer> direct =
    Math::addExact;

// Partial application: fix the first parameter.
IntUnaryOperator addTwo =
    b -> Math.addExact(2, b);

// Currying: create the entire two-layer representation.
Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.addExact(a, b);

System.out.println(direct.apply(2, 3));   // 5
System.out.println(addTwo.applyAsInt(3));  // 5
System.out.println(curried.apply(2).apply(3)); // 5
```

**Observation:** identical final results **do not mean the function structure or API is the same**.

## 3. Mathematical Definition of Partial Application

Given:

\[
f : A\times B\rightarrow C.
\]

When fixing a value \(a_0\in A\), we obtain a new function:

\[
g : B\rightarrow C,\qquad g(b)=f(a_0,b).
\]

`g` is the result of **partial application** with argument `a_0`.

With three arguments:

\[
f:A\times B\times C\rightarrow D,
\]

we can fix any valid subset of arguments. For instance:

\[
g(b,c)=f(a_0,b,c)
\]

or:

\[
h(a,c)=f(a,b_0,c).
\]

The number of unfixed parameters can be one, two, or more. If all arguments are fixed, we obtain either the final value or a zero-argument function, depending on API design; typically, the term partial application is used when some arguments still remain to be supplied.

### Key Point

Partial application is the **act of binding values to parameter positions** to obtain a new computation. It **does not require** the original function to already be in curried form, and **does not force** fixing parameters strictly from left to right.

## 4. Mathematical Definition of Currying

Given a two-argument function:

\[
f:A\times B\rightarrow C,
\]

**currying** constructs the function:

\[
curry(f):A\rightarrow(B\rightarrow C).
\]

First passing `a` yields a function `B → C`; then passing `b` yields the final result:

\[
curry(f)(a)(b)=f(a,b).
\]

With three arguments:

\[
f:A\times B\times C\rightarrow D
\]

it is represented as:

\[
curry_3(f):A\rightarrow(B\rightarrow(C\rightarrow D)).
\]

This is a **structural transformation of function type** from multi-argument into a chain of unary functions.

### No Need to Apply Any Argument Immediately

We can define `curried` and pass it directly to another component **without fixing any value yet**:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.multiplyExact(a, b);

// Can still keep curried intact and pass it as behavioral data.
var multiplyByFour = curried.apply(4);
```

The step `curried.apply(4)` is **applying one argument to a curried function**. Creating the `curried` value beforehand is the **currying representation**.

## 5. Core Differences

| Question | Partial application | Currying |
| --- | --- | --- |
| What is the primary effect? | **Fix the values** of some arguments | **Reshape** a multi-argument function |
| Inputs to the operation | Original function + fixed values | Original function |
| Result | Function accepting the missing arguments | Chain of functions each taking one argument per stage |
| Requires fixing a value at creation? | Yes, at least one argument by intended use | No |
| Can middle/last parameters be fixed? | Yes | Normally applied directly in stage order |
| Must a full unary chain be created? | No | Yes, that is the meaning of the transformation |
| Uses closures? | Usually yes | Usually yes in Java representations |
| Automatically guarantees purity? | No | No |
| Can both be combined? | Yes | Yes |

**An easy phrase to remember:** *Currying changes the signature; partial application fills in part of the arguments.* The two techniques often go together, but do not replace each other's definitions.

## 6. Diagramming the Relationship Between Both Techniques

```mermaid
flowchart TD
  A["f: (A, B) → C"] -->|Currying| B["A → (B → C)"]
  A -->|Fix A = a0| D["B → C"]
  B -->|Partial application with a0| D
  B -->|Then apply b0| E["C"]
  D -->|Pass b0| E
```

There are **two paths** to the function `B → C`:

1. Directly bind parameter `A` of a two-parameter function.
2. Curry the function into `A → (B → C)` and then invoke the first layer with `a0`.

Under appropriate conditions (valid inputs, pure callbacks, and equivalent error handling), the two resulting functions are **equivalent by value** for all `b`. Java does not guarantee they are the same object or have the same runtime class name.

## 7. Partially Applying the First Parameter with `BiFunction`

A generic helper makes the bound argument position explicit:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A first) {
    Objects.requireNonNull(function, "function");
    return second -> function.apply(first, second);
}
```

Usage:

```java
BiFunction<String, String, String> decorate =
    (prefix, message) -> prefix + message;

Function<String, String> warn =
    bindFirst(decorate, "[WARN] ");

System.out.println(warn.apply("Disk nearly full"));
// [WARN] Disk nearly full
```

**Key takeaways:**

- `decorate` accepts **two** arguments when `apply` is called.
- `bindFirst` takes a **function** and a **fixed value**, then returns a new function.
- `warn` only requires `message`.
- `bindFirst` does not mutate the definition or type of `decorate`; it **creates a new behavioral instance**.

### Execution Timing

`bindFirst` returns a lambda. The `prefix + message` body of `decorate` only executes when `warn.apply("...")` is called, unless a factory is implemented eagerly—therefore, read the implementation, not just the helper name.

## 8. Partially Applying the Second Parameter

We do not always want to fix the first parameter. For subtraction:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
    Math::subtractExact;
```

There are two completely different behaviors:

- Fixing the **minuend** to 10: `10 - x`.
- Fixing the **subtrahend** to 10: `x - 10`.

Helper:

```java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B second) {
    java.util.Objects.requireNonNull(function, "function");
    return first -> function.apply(first, second);
}
```

Usage:

```java
Function<Integer, Integer> tenMinus =
    bindFirst(subtract, 10);

Function<Integer, Integer> minusTen =
    bindSecond(subtract, 10);

System.out.println(tenMinus.apply(3)); // 7
System.out.println(minusTen.apply(3)); // -7
```

**Do not confuse the first parameter with the second.** For non-commutative operations such as subtraction, division, string concatenation, query building, or threshold checks, fixing the wrong position alters business meaning.

## 9. Currying `BiFunction` with a General Helper

A general transformation:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R>
        Function<A, Function<B, R>> curry(
                BiFunction<A, B, R> function) {
    Objects.requireNonNull(function, "function");
    return first -> second ->
        function.apply(first, second);
}
```

Usage:

```java
BiFunction<Integer, Integer, Integer> multiply =
    Math::multiplyExact;

Function<Integer, Function<Integer, Integer>>
    curriedMultiply = curry(multiply);

int result = curriedMultiply.apply(4).apply(5);

System.out.println(result); // 20
```

`curry(multiply)` **has not fixed 4 or 5 yet**. It creates a two-stage structured computation. Calling `apply(4)` produces a multiply-by-4 function; calling `apply(5)` computes the final result.

### What Does the Signature Say?

```java
Function<Integer, Function<Integer, Integer>>
```

reads from left to right:

> Takes an Integer, returns a Function taking an Integer, returning an Integer.

This representation corresponds closely to the notation \(Integer \rightarrow (Integer \rightarrow Integer)\), not "a Function taking two Integers simultaneously."

## 10. Uncurrying: Converting Back to a Multi-Argument Function

A curried function can be converted back to `BiFunction`:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
        Function<A, Function<B, R>> curried) {
    Objects.requireNonNull(curried, "curried");
    return (first, second) ->
        curried.apply(first).apply(second);
}
```

Example:

```java
Function<Integer, Function<Integer, Integer>> add =
    a -> b -> Math.addExact(a, b);

BiFunction<Integer, Integer, Integer> binary =
    uncurry(add);

System.out.println(binary.apply(10, 20)); // 30
```

### Value-Equivalence Laws

For all valid `a,b` and pure function `f`:

\[
uncurry(curry(f))(a,b)=f(a,b).
\]

For a pure curried function `g`:

\[
curry(uncurry(g))(a)(b)=g(a)(b).
\]

These equalities refer to **observable results/behavior within the stated domain**, not `==` between lambda objects.

### Why Emphasize "Pure Functions"?

If a curried function performs an effect immediately in the `apply(a)` layer, uncurrying can shift **when the effect executes** relative to the calling API. The value model remains useful, but you cannot claim all execution schedules are equivalent when callbacks involve I/O or mutable state.

## 11. Partial Application Without Currying

A common way to create a function from a multi-argument method is to use a named factory:

```java
import java.util.function.Predicate;

static boolean meetsScore(
        int actualScore,
        int minimumScore) {
    return actualScore >= minimumScore;
}

// Fix the second parameter without creating nested Functions.
static Predicate<Integer> atLeast(int minimumScore) {
    return actual -> meetsScore(actual, minimumScore);
}
```

Usage:

```java
Predicate<Integer> pass = atLeast(70);

System.out.println(pass.test(75)); // true
System.out.println(pass.test(60)); // false
```

This is partial application of `minimumScore`, **without needing to declare** `Function<Integer,Function<Integer,Boolean>>`.

### Why Does This Distinction Matter in Design?

If the actual requirement is just to **create a predicate from a threshold**, the `Predicate<Integer>` interface is far easier to read than a long generic curried structure. Currying is a tool for when you need to **reshape a function and compose stage by stage**, not a mandatory ceremony before every partial application.

## 12. Currying Is Not Necessarily Meant for Building a Final Factory

Consider:

```java
import java.util.function.Function;

Function<String, Function<String, String>> join =
    prefix -> value -> prefix + value;
```

You can:

1. Pass `join` itself to another higher-order function.
2. Use `join.apply("[INFO] ")` to create a configured formatter.
3. Use `join.apply("[ERR] ").apply("Timeout")` to obtain a result.
4. Uncurry back to `BiFunction<String,String,String>` when a target API expects two arguments at once.

Currying is useful as a **function representation**; its end goal does not have to be keeping a long-lived configured closure.

## 13. Fixing Multiple Parameters from a Three-Parameter Function

Suppose:

\[
evaluate(policy, bonus, submission)
\]

takes three parameters and returns an evaluation decision.

We can fix:

- Only `policy`: waiting for `bonus,submission`.
- Only `bonus`: waiting for `policy,submission`.
- Both `policy` and `bonus`: only waiting for `submission`.

Java SE has no standard `TriFunction`. We can define one:

```java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}
```

Factory fixing the first parameter:

```java
import java.util.function.BiFunction;

static <A, B, C, R> BiFunction<B, C, R> bindFirst3(
        TriFunction<A, B, C, R> function,
        A fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (second, third) ->
        function.apply(fixed, second, third);
}
```

Fixing the second parameter:

```java
static <A, B, C, R> BiFunction<A, C, R> bindMiddle3(
        TriFunction<A, B, C, R> function,
        B fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (first, third) ->
        function.apply(first, fixed, third);
}
```

Fixing the last parameter:

```java
static <A, B, C, R> BiFunction<A, B, R> bindLast3(
        TriFunction<A, B, C, R> function,
        C fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (first, second) ->
        function.apply(first, second, fixed);
}
```

These helpers show that partial application can **choose which position to fix** without requiring the function to be reorganized into a unary chain.

## 14. Currying a Three-Parameter Function

Still using `TriFunction`, we can convert it into:

```java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C, R>
        Function<A, Function<B, Function<C, R>>>
        curry3(TriFunction<A, B, C, R> function) {
    Objects.requireNonNull(function, "function");

    return first -> second -> third ->
        function.apply(first, second, third);
}
```

The output type is:

\[
A\rightarrow (B\rightarrow (C\rightarrow R)).
\]

Simple example:

```java
TriFunction<String, String, String, String> format =
    (prefix, text, suffix) ->
        prefix + text + suffix;

var curried = curry3(format);

String value = curried.apply("[")
    .apply("Java")
    .apply("]");

System.out.println(value); // [Java]
```

### Combining Currying with Partial Application

```java
Function<String, Function<String, String>> withPrefix =
    curried.apply("[");
```

At this point, only the first parameter is fixed. Next:

```java
Function<String, String> withPrefixAndText =
    withPrefix.apply("Java");

System.out.println(withPrefixAndText.apply("]"));
// [Java]
```

If an application frequently needs to fix `prefix` **and** `suffix` while leaving `text` variable, a factory binding those two positions directly is usually clearer:

```java
static Function<String, String> surround(
        String prefix, String suffix) {
    return text -> prefix + text + suffix;
}
```

Left-to-right currying is **not directly convenient for fixing the first and last parameters while leaving the middle parameter open**.

## 15. Parameter Order Is a Design Decision

When choosing the signature:

```java
evaluate(policy, bonus, submission)
```

we place the two configuration parameters before the varying input. This is convenient for partial application and prefix-style currying.

Conversely:

```java
evaluate(submission, policy, bonus)
```

may feel convenient for direct calls in certain APIs, yet if curried in that order, the caller must pass the submission first before receiving a function awaiting policy/bonus.

### A Useful Heuristic

For functions that are frequently curried:

- Put **stable context/configuration** in the early parameters.
- Put **frequently varying data** in the last parameter.
- Do not sacrifice domain semantics solely for positional convenience; positional binding helpers can handle alternative cases.
- For parameters sharing the same type like `String,String,String`, name them specifically and test argument ordering.

**Currying does not dictate the best business parameter order.** API design must still follow real usage patterns.

## 16. Closure: The Common Mechanism for Remembering Arguments

Both partial application and currying via lambdas in Java typically rely on **closures**.

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator increaseBy(int amount) {
    return n -> Math.addExact(n, amount);
}
```

The lambda retains `amount` from its lexical environment. In Java, captured local variables must be **final or effectively final**.

### Capturing Primitives or Immutable Values

```java
IntUnaryOperator add3 = increaseBy(3);
IntUnaryOperator add7 = increaseBy(7);
```

The two behaviors use separate configuration values without needing a global `currentAmount` variable.

### Capturing a Mutable Object

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> permittedBy(List<String> input) {
    return input::contains;
}
```

If the caller modifies the contents of `input`, the predicate can return different results for the same String. Even though the `input` variable is never reassigned, **the List contents are unprotected**.

Snapshot-oriented fix:

```java
static Predicate<String> permittedBy(List<String> input) {
    List<String> stable = List.copyOf(input);
    return stable::contains;
}
```

This works well when elements are immutable `String` values. If the List holds mutable JavaBeans, `List.copyOf` only copies the structure; you also need a policy for element value snapshots and read consistency.

## 17. "Currying" Does Not Turn an Effectful Function Pure

Consider:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> auditedJoin =
    (a, b) -> {
        System.out.println("Joining");
        return a + b;
    };

Function<String, Function<String, String>> curriedAudited =
    curry(auditedJoin);
```

Currying changes the call form:

```java
String result = curriedAudited.apply("A").apply("B");
```

but it still prints `Joining` when the underlying callback executes. **No mathematical rule makes I/O disappear when wrapped in a lambda.**

Similarly, partial application can bind a `Repository` or `Clock` and return a function that triggers I/O. "Injecting dependencies as arguments" makes dependencies **more explicit**, but does not make the computation pure.

## 18. Pure Functions and Observable Equivalence Laws

In a mathematical model without side effects:

\[
curry(f)(a)(b)=f(a,b).
\]

When testing Java code, we must also account for:

- Same result **by `equals` or arithmetic**, not necessarily same object identity.
- Same errors or input domain when validation is present.
- Whether the same invocation order and call count hold when side effects exist.
- Which steps are lazy and which are evaluated eagerly.
- Whether captured mutable variables change during execution.

### Two Functions with the Same Result but Different Effect Timing

```java
import java.util.function.Function;

static Function<Integer, Integer> eagerConfigured(int amount) {
    System.out.println("Configured now");
    return n -> Math.addExact(n, amount);
}

static Function<Integer, Integer> lazyConfigured(int amount) {
    return n -> {
        System.out.println("Called later");
        return Math.addExact(n, amount);
    };
}
```

For integer values, both can return the same output for the same input, yet their observable behavior differs:

- `eagerConfigured(5)` prints immediately when the factory is called.
- `lazyConfigured(5)` prints when `apply` is called.

Therefore, **value-level equivalence of currying/partial application** is not proof that two effectful implementations match in all observations.

## 19. Argument Evaluation Timing in Java

Java uses **call-by-value evaluation**, left-to-right in a method call. When writing:

```java
static int expensive() {
    System.out.println("compute argument");
    return 5;
}

static java.util.function.IntUnaryOperator addBy(int amount) {
    return n -> Math.addExact(n, amount);
}

var rule = addBy(expensive());
```

`expensive()` runs **before** `addBy` receives the value 5, even if `rule` is only invoked later.

### Distinguishing Lazy Closures from Lazy Inputs

```java
var rule = addBy(5); // Only fixes the integer parameter.
int result = rule.applyAsInt(10); // Performs the addition.
```

A factory can defer the **main computation** until the returned function is invoked, yet it cannot defer expressions already used to compute **arguments passed into the factory**.

If you want to defer an expensive calculation, an API can accept a `Supplier<T>`, but that establishes a **new contract**: when the supplier is invoked, how many times it runs, whether it is cached, and whether it has side effects must all be clarified.

## 20. Effects Can Appear at Each Layer of a Curried Function

A curried function can execute actions at the **first stage**, **second stage**, or **final stage**, depending on where statements are placed:

```java
import java.util.function.Function;

Function<String, Function<Integer, Integer>> example =
    prefix -> {
        System.out.println("Stage 1: " + prefix);

        return number -> {
            System.out.println("Stage 2: " + number);
            return prefix.length() + number;
        };
    };

Function<Integer, Integer> configured =
    example.apply("Hi");       // Prints "Stage 1: Hi"

int value = configured.apply(5);
// Prints "Stage 2: 5"; value = 7.
```

Type-wise, this is indeed a function `String → (Integer → Integer)`. Yet the first stage **performs logging**, so you cannot claim that rearranging argument application timing is harmless.

### Example: Applying the Same Closure Twice

```java
Function<Integer, Integer> fixed = example.apply("X");
int first = fixed.apply(10);
int second = fixed.apply(20);
```

The first stage runs only **once for the call that creates `fixed`**, whereas the second stage runs each time `apply` is invoked. If you refactor the architecture to call `example.apply("X")` anew each time, the number of stage-one log lines changes.

**Evaluation rule:** you must know exactly which code executes when **curry/factory is called**, when **each parameter is bound**, and when **the final function is called**. Do not infer from the notation \(A\rightarrow(B\rightarrow C)\) that all parts of the computation are deferred equally.

## 21. Which Layer Do `compose` and `andThen` Apply To?

In Java:

```java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> combined = f.andThen(g);
```

is an illustrative type pattern where `A`, `B`, and `C` represent concrete types.

`f.andThen(g)` means running `f` and then applying `g` to the result. With a curried function:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.addExact(a, b);
```

When calling `andThen` on the **outer function**:

```java
Function<Integer, Boolean> hasInnerFunction =
    curried.andThen(inner -> inner != null);
```

we are transforming the **result of the outer stage**, which is a `Function`, rather than transforming the final integer result.

### To Transform the Final Result: Compose After Binding

```java
Function<Integer, Integer> addFive = curried.apply(5);

Function<Integer, String> display =
    addFive.andThen(value -> "Result: " + value);

System.out.println(display.apply(10)); // Result: 15
```

Or wrap the final stage:

```java
Function<Integer, Function<Integer, String>> displayCurried =
    a -> curried.apply(a)
        .andThen(value -> "Result: " + value);
```

Keeping intermediate types explicit helps prevent the mistake of "thinking you composed onto the final value when you actually composed onto a function object."

## 22. Generic Helpers Do Not Replace a Proper Type Model

A generic helper like:

```java
static <A, B, R> java.util.function.Function<B, R>
        bindFirst(
            java.util.function.BiFunction<A, B, R> f,
            A fixed) {
    return second -> f.apply(fixed, second);
}
```

is very convenient when many functions have different types. However, generics lengthen signatures, and at certain call sites Java needs a **target type** to infer types.

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, Integer, String> format =
    (message, count) -> message.repeat(count);

Function<Integer, String> repeatHello =
    bindFirst(format, "Hi");

System.out.println(repeatHello.apply(3)); // HiHiHi
```

### `var` Does Not Infer Types for Bare Lambdas

```java
// Does not compile because a lambda needs a target functional interface:
// var add = (int a, int b) -> a + b;
```

A target type is required:

```java
BiFunction<Integer, Integer, Integer> add =
    Math::addExact;
```

With deeply nested curried functions, you can declare a named interface as a type alias or extract intermediate variables to keep code readable. Java lacks short type-alias declarations found in some functional languages, but specialized functional interfaces can clarify the domain when needed.

### Avoid Casting Generics Down to `Object`

```java
// Very easy to lose type safety if Object is used everywhere:
// Function<Object, Object> step = ...;
```

Prefer `Function<Submission,Decision>` or a named business type. Partial application is valuable precisely because it **preserves type information for unprovided arguments**.

## 23. Primitive Specialization and Boxing

`BiFunction<Integer,Integer,Integer>` uses the `Integer` wrapper. For frequent integer processing, Java provides specialized functional interfaces:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntBinaryOperator add =
    Math::addExact;

IntUnaryOperator plusSeven =
    right -> add.applyAsInt(7, right);
```

`plusSeven` is a partial application of addition, without creating a `Function<Integer,Function<Integer,Integer>>` structure that could cause boxing across stages.

### Trade-Offs

- `Function<A,B>` and `BiFunction<A,B,R>` are general and flexible.
- `IntUnaryOperator`, `IntBinaryOperator`, `LongUnaryOperator`, etc. reduce boxing overhead in many situations.
- Generic Java-style currying can be verbose and allocate extra callable objects.
- The JIT can optimize away many lambdas/allocations, but **there is no guarantee across every JVM and workload**.

Do not choose primitive specialization solely out of an assumption that boxing is always expensive. Measure when performance matters significantly, while preserving code clarity.

## 24. Fixing a Structured Configuration Instead of Many Loose Parameters

When several related values belong together, you do not have to bind each primitive via a long function chain:

```java
record EmailPolicy(
        String sender,
        String subjectPrefix,
        boolean uppercaseSubject) {}
```

A function:

```java
static java.util.function.Function<String, String>
        subjectFor(EmailPolicy policy) {
    java.util.Objects.requireNonNull(policy, "policy");
    String prefix = java.util.Objects.requireNonNull(
        policy.subjectPrefix(), "subjectPrefix"
    );

    return title -> prefix + (
        policy.uppercaseSubject()
            ? title.toUpperCase(java.util.Locale.ROOT)
            : title
    );
}
```

Here the factory receives an `EmailPolicy` record and returns a `Function<String,String>`. This is a **function factory**, which can be viewed as fixing the policy for a known operation, even if no explicit multi-argument original function was defined beforehand.

### When Should It Be Called Partial Application?

If an underlying function exists:

```java
static String formatSubject(
        EmailPolicy policy,
        String title) {
    return policy.subjectPrefix() + (
        policy.uppercaseSubject()
            ? title.toUpperCase(java.util.Locale.ROOT)
            : title
    );
}
```

then:

```java
static java.util.function.Function<String, String>
        subjectFor(EmailPolicy policy) {
    return title -> formatSubject(policy, title);
}
```

is a clear expression of partial application on the `policy` parameter.

**Conceptual distinction:** do not label every lambda-returning factory "partial application" unless it carries the meaning of "fixing part of an operation's inputs." In practice, however, a factory may perform validation/normalization and bind the policy in the same step.

## 25. Validation: At Bind Time or Evaluation Time?

Suppose a discount policy has a valid rate from 0 to 100. There are two approaches:

```java
import java.util.function.LongUnaryOperator;

static LongUnaryOperator discountWith(int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Bad percent");
    }
    return price -> {
        if (price < 0) {
            throw new IllegalArgumentException("Bad price");
        }
        // Illustrative formula; overflow must be checked on wide domains.
        return price - (price * percent / 100L);
    };
}
```

Or push validation into the original function:

```java
static long discounted(long price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid input");
    }
    return price - (price * percent / 100L);
}

static LongUnaryOperator discountWithLateValidation(int percent) {
    return price -> discounted(price, percent);
}
```

With `discountWith(150)`, the first approach fails **immediately when creating the function**. With `discountWithLateValidation(150)`, the factory still returns a lambda; the error only surfaces when `applyAsLong` is called.

### Should We Validate Early?

- If the policy was just entered by a user and configuration errors need immediate feedback, **validating at creation time** is very useful.
- In generic transformations like `curry(f)`, the helper lacks domain knowledge to validate per-stage values; errors are usually raised by the original function when finally applied.
- If a check requires data not yet available, it can only execute at the stage where all inputs are present.
- If the policy is a value object already validated in its constructor, the factory may only need `requireNonNull`.

### Arithmetic Warning

Both discount examples here only illustrate **validation timing**, not production monetary formulas: `price * percent` can overflow `long`. For money, use bounded domains or exact arithmetic with explicit rounding/scale policies.

## 26. Null, Optional, and Typed Errors

A general partial application helper syntactically allows binding `null` if unchecked:

```java
static <A, B, R> java.util.function.Function<B, R>
        bindFirst(
            java.util.function.BiFunction<A, B, R> f,
            A first) {
    java.util.Objects.requireNonNull(f, "f");
    return second -> f.apply(first, second);
}
```

If `first` is null, the helper returns a structurally valid closure; the underlying callback may reject null at runtime.

You should clarify the contract:

- **Is null a configuration error?** Check immediately at bind time.
- **Is null a valid business value?** Allow and document it explicitly.
- **Is absence an expected branch?** Use `Optional<T>` or an appropriate ADT.
- **Is failure an expected scenario to surface?** Return `Result/Either` instead of throwing an exception.

### `Optional.map` Does Not Curry the Mapper

```java
java.util.Optional<String> maybe =
    java.util.Optional.of("Java");

var normalized = maybe.map(String::toUpperCase);
```

`Optional.map` **takes a higher-order function** to transform a value within a context. It does not perform partial application or currying itself. However, a mapper **already configured via partial application** can be passed into `map`:

```java
java.util.function.Function<String, String> addPrefix =
    bindFirst(
        (java.util.function.BiFunction<String, String, String>)
            (prefix, value) -> prefix + value,
        "[COURSE] "
    );

var labeled = maybe.map(addPrefix);
```

Equivalence of consecutive `map` calls requires pure callbacks and compliance with context laws; never assume every callback passed to `map` is side-effect-free.

## 27. Configuring by Tenant, Cohort, or Request Context

A multi-cohort application may have two passing-score policies:

```java
record Policy(String group, int passingScore) {}

Policy standard = new Policy("standard", 70);
Policy advanced = new Policy("advanced", 85);
```

Instead of mutating a global variable `currentPassingScore` and then processing:

```java
// Avoid: static int currentPassingScore;
```

we construct:

```java
java.util.function.IntPredicate passesStandard =
    score -> score >= standard.passingScore();

java.util.function.IntPredicate passesAdvanced =
    score -> score >= advanced.passingScore();
```

Each rule holds its own policy; it does not have to ask what the "current cohort" is on every invocation.

### Snapshots Differ from Dynamic Configuration

If the advanced policy changes from 85 to 90, the closure capturing the old record **does not update automatically**. That can be **correct** if evaluating a batch of submissions against a consistent snapshot. If the application requires always using the latest policy, an explicit refresh/versioning mechanism is needed.

**Do not solve this by letting every callback query the database during grading** if a batch evaluation requires consistency. Decide when to capture the policy and how to persist result versions according to domain requirements.

## 28. Order and Side Effects in Composition

In the pure functional model:

\[
g\circ f
\]

means running \(f\) and passing the result into \(g\). For callbacks with effects, invocation order and call count must be preserved accurately.

```java
import java.util.function.Function;

Function<Integer, Integer> stepOne = n -> {
    System.out.println("One");
    return n + 1;
};

Function<Integer, Integer> stepTwo = n -> {
    System.out.println("Two");
    return n * 2;
};

int result = stepOne.andThen(stepTwo).apply(3);
```

Output:

```text
One
Two
```

The value is `result = 8`. Reversing the order to `stepTwo.andThen(stepOne)` changes both the result and the log order.

### Currying/Partial Application and I/O

A factory can bind a `Repository` and return `Function<Id,Entity>`. Formally, that resembles DI, yet the callback still **reads external state**. It is not a pure computation simply because `Repository` is captured and the method returns `Function`.

Separation:

```text
[Shell] read policy / data from DB
        |
        v
[Value] Policy + Submission snapshot
        |
        v
[Pure core] evaluate(policy, bonus, submission)
        |
        v
[Value] Decision
        |
        v
[Shell] persist result / audit / notify
```

Currying and partial application fit well inside the **pure core** to configure behavior; the infrastructure layer still needs separate transactions, retries, idempotency, and error handling.

## 29. Concurrency, Retention, and Mutable Configuration

A closure capturing only primitives/Strings/immutable records with a pure callback **is usually easy to share for concurrent invocation**. Still, concurrency guarantees depend on both the captured data and how references are published under the Java Memory Model.

### Trap: Capturing a MutableMap

```java
java.util.Map<String, Integer> thresholds =
    new java.util.HashMap<>();

thresholds.put("advanced", 85);

java.util.function.Predicate<Integer> pass =
    value -> value >= thresholds.get("advanced");
```

If another thread modifies the map or removes the key, the same input can yield a different result or throw an exception. It is unsafe to assume a shared `HashMap` can be read/written concurrently without synchronization.

Capturing the configuration value:

```java
int fixedThreshold = thresholds.get("advanced");

java.util.function.Predicate<Integer> stablePass =
    value -> value >= fixedThreshold;
```

This snippet reads one value and captures a primitive; to be safe while **capturing during concurrent writes**, proper synchronization or atomic snapshotting is still required.

### Trap: Retaining Requests Too Long

If a globally cached lambda captures an entire `RequestContext` holding a body, token, or ORM session, the closure's strong reference keeps them reachable. Capture only the **small configuration values needed**, rather than retaining a mutable or sensitive object graph just to avoid passing an argument.

### Updaters Can Retry

APIs such as `AtomicReference.updateAndGet` may invoke the callback multiple times when CAS fails. If a curried or partially applied callback sends emails or mutates external state, retries can duplicate effects. A **pure function over snapshots** is the safe choice for updaters.

## 30. Performance and Readability: Which Technique When?

| Need | Usually Clearer Approach |
| --- | --- |
| One-off call with 2–3 arguments | Direct method |
| Creating a reusable rule from a threshold | Factory returning `Predicate` |
| Binding first/second argument of `BiFunction` | `bindFirst` / `bindSecond` helper |
| Using a unary-function chain API | `curry` |
| Binding two non-adjacent positions | Named factory or positional bind helper |
| Composing multiple single-argument steps | `andThen`, `compose` |
| Processing primitives in large loops | `IntUnaryOperator` or specialized interface |
| Rules with multiple operations/metadata | Strategy class or domain service |
| I/O, retries, transactions | Service/port in the imperative shell |
| Dynamically changing policies | Explicit versioned snapshot/refresh |

### Do Not Overuse Deeply Nested Functions

```java
Function<A, Function<B, Function<C, Function<D, R>>> f = ...;
```

is a **symbolic signature example**, not standalone code with declared types A/B/C/D/R. In Java projects, type depth quickly makes compiler error messages hard to read. A `Policy` record and a `Function<Input,Output>` are usually clearer when parameters belong to the same configuration.

### Performance

- Creating closures/lambdas has JVM-dependent costs; the JIT may optimize them, but zero allocation is not guaranteed.
- Generic `Function<Integer,Integer>` may box; primitive specializations help when workloads warrant them.
- Binding config once can reduce repeated parsing/validation, though caching functions extends reference lifetimes.
- Do not optimize before measuring. In I/O-heavy workflows, network/database latency typically dwarfs lambda overhead.
- Most importantly, **never alter effect, validation, or transaction semantics just to eliminate a few small objects**.

## 31. Java 17 Lab: One Evaluation, Three Invocation Forms

We will design a **submission evaluation** feature governed by each cohort's policy. Each evaluation needs:

- `Policy`: cohort name, minimum passing score, maximum score, and policy revision.
- `bonus`: non-negative bonus points for the evaluation batch.
- `Submission`: submission ID and raw score.

The output is a `Decision` containing submission ID, cohort, policy revision, raw score, score after bonus (capped at max score), and pass status.

### Domain Formula

For valid values:

\[
finalScore=\min(maxScore,\ rawScore+bonus).
\]

Then:

\[
passed=(finalScore\ge passingScore).
\]

`Math.addExact` arithmetic detects `int` overflow instead of silently wrapping around.

### Three Desired Forms

1. **Direct:**

   `evaluate(policy, bonus, submission)`.

2. **Partial application:**

   Fix `policy` and `bonus` to obtain `Function<Submission,Decision>`.

3. **Currying:**

   `curried.apply(policy).apply(bonus).apply(submission)`.

All three must **return the same `Decision` by value** on valid inputs, even though stage-by-stage invocation and function signatures differ.

## 32. Complete Java 17 Code

Create `CurryingAndPartialLab.java` in a Java 17+ project with the following content.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public class CurryingAndPartialLab {

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    record Policy(
            String cohort,
            int passingScore,
            int maxScore,
            long revision) {

        Policy {
            cohort = Objects.requireNonNull(
                cohort, "cohort"
            ).strip();

            if (cohort.isEmpty()
                    || maxScore <= 0
                    || maxScore > 100
                    || passingScore < 0
                    || passingScore > maxScore
                    || revision < 0) {
                throw new IllegalArgumentException(
                    "Invalid scoring policy"
                );
            }
        }
    }

    record Submission(
            String id,
            int rawScore) {

        Submission {
            id = Objects.requireNonNull(id, "id").strip();

            if (id.isEmpty() || rawScore < 0) {
                throw new IllegalArgumentException(
                    "Invalid submission"
                );
            }
        }
    }

    record Decision(
            String submissionId,
            String cohort,
            long policyRevision,
            int rawScore,
            int finalScore,
            boolean passed) {}

    // Domain computation: Policy, bonus, Submission -> Decision.
    static Decision evaluate(
            Policy policy,
            int bonus,
            Submission submission) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(submission, "submission");

        if (bonus < 0) {
            throw new IllegalArgumentException(
                "Negative bonus"
            );
        }

        if (submission.rawScore() > policy.maxScore()) {
            throw new IllegalArgumentException(
                "Score above policy maximum"
            );
        }

        int boosted = Math.addExact(
            submission.rawScore(), bonus
        );

        int bounded = Math.min(
            boosted, policy.maxScore()
        );

        return new Decision(
            submission.id(),
            policy.cohort(),
            policy.revision(),
            submission.rawScore(),
            bounded,
            bounded >= policy.passingScore()
        );
    }

    // Partial application: fix the first of 3 parameters.
    static <A, B, C, R> BiFunction<B, C, R> bindFirst3(
            TriFunction<A, B, C, R> f,
            A fixedFirst) {
        Objects.requireNonNull(f, "f");

        return (second, third) ->
            f.apply(fixedFirst, second, third);
    }

    // Partial application: fix the first of 2 parameters.
    static <A, B, R> Function<B, R> bindFirst2(
            BiFunction<A, B, R> f,
            A fixedFirst) {
        Objects.requireNonNull(f, "f");

        return second ->
            f.apply(fixedFirst, second);
    }

    // Can fix the middle parameter without currying.
    static <A, B, C, R> BiFunction<A, C, R> bindMiddle3(
            TriFunction<A, B, C, R> f,
            B fixedMiddle) {
        Objects.requireNonNull(f, "f");

        return (first, third) ->
            f.apply(first, fixedMiddle, third);
    }

    // Reshape (A,B,C)->R into A->B->C->R.
    static <A, B, C, R>
            Function<A, Function<B, Function<C, R>>>
            curry3(TriFunction<A, B, C, R> f) {
        Objects.requireNonNull(f, "f");

        return first -> second -> third ->
            f.apply(first, second, third);
    }

    // Reshape back.
    static <A, B, C, R> TriFunction<A, B, C, R>
            uncurry3(
                Function<A, Function<B, Function<C, R>>>
                    curried) {
        Objects.requireNonNull(curried, "curried");

        return (first, second, third) ->
            curried.apply(first)
                .apply(second)
                .apply(third);
    }

    static Policy standard() {
        return new Policy(
            "standard", 70, 100, 7L
        );
    }

    static Policy advanced() {
        return new Policy(
            "advanced", 85, 100, 2L
        );
    }

    static List<Submission> sampleSubmissions() {
        return List.of(
            new Submission("S-1", 68),
            new Submission("S-2", 89),
            new Submission("S-3", 99)
        );
    }

    public static void main(String[] args) {
        Policy standard = standard();
        Policy advanced = advanced();
        Submission one = new Submission("S-1", 68);
        Submission almostMaximum =
            new Submission("S-3", 99);

        // 1. No parameters bound: direct call.
        TriFunction<Policy, Integer, Submission, Decision>
            direct = CurryingAndPartialLab::evaluate;

        Decision directDecision =
            direct.apply(standard, 5, one);

        // 2. Partial: fix policy then bonus.
        BiFunction<Integer, Submission, Decision>
            afterPolicy = bindFirst3(
                direct, standard
            );

        Function<Submission, Decision> partial =
            bindFirst2(afterPolicy, 5);

        // 3. Curry the structure first, then apply.
        Function<Policy,
            Function<Integer,
                Function<Submission, Decision>>> curried =
                    curry3(direct);

        Function<Submission, Decision> viaCurry =
            curried.apply(standard).apply(5);

        Function<Submission, Decision> viaAdvanced =
            curried.apply(advanced).apply(5);

        // 4. Uncurry back to the three-parameter form.
        TriFunction<Policy, Integer, Submission, Decision>
            restored = uncurry3(curried);

        // 5. Fix the MIDDLE parameter without currying.
        BiFunction<Policy, Submission, Decision>
            fiveBonus = bindMiddle3(direct, 5);

        System.out.println(directDecision.equals(
            partial.apply(one)
        )); // true

        System.out.println(directDecision.equals(
            viaCurry.apply(one)
        )); // true

        System.out.println(directDecision.equals(
            restored.apply(standard, 5, one)
        )); // true

        System.out.println(directDecision.equals(
            fiveBonus.apply(standard, one)
        )); // true

        System.out.println(partial.apply(one).finalScore());
        // 73

        System.out.println(viaCurry.apply(one).passed());
        // true

        System.out.println(viaAdvanced.apply(one).passed());
        // false

        System.out.println(
            viaCurry.apply(almostMaximum).finalScore()
        ); // 100

        // Compose on the FINAL RESULT layer.
        Function<Submission, String> display =
            partial.andThen(decision ->
                decision.submissionId()
                + "=" + decision.finalScore()
                + ":" + (decision.passed()
                    ? "PASS"
                    : "FAIL")
            );

        System.out.println(display.apply(one));
        // S-1=73:PASS

        // Map once then sort Decisions, without recomputing
        // Decision inside each Comparator.compare call.
        List<Decision> ranked =
            sampleSubmissions()
                .stream()
                .map(partial)
                .sorted(
                    Comparator.comparingInt(
                        Decision::finalScore
                    ).reversed()
                     .thenComparing(
                         Decision::submissionId
                     )
                )
                .toList();

        System.out.println(
            ranked.stream()
                .map(Decision::submissionId)
                .toList()
        ); // [S-3, S-2, S-1]

        System.out.println(one.rawScore()); // 68
        System.out.println(directDecision.policyRevision());
        // 7
    }
}
```

### Why Is This a "Runnable" Example?

- Uses only Java SE 17: `record`, lambdas, functional interfaces, `Stream.toList`, and `Math.addExact`.
- `TriFunction` is defined directly inside the class with no external library dependencies.
- Records use compact constructors for validation.
- `Policy` and `Submission` are value objects containing Strings and primitives.
- All computations reside in `evaluate`, requiring no database, logger, or network.
- Output `Decision` is a record compared by value using `equals`.
- The configured function does not mutate `Policy` or `Submission`.
- The program demonstrates binding the first parameter, binding the middle parameter, currying, and uncurrying.

## 33. Explaining Results and Types at Each Step

### Type Table

| Variable | Type | Fixed Information |
| --- | --- | --- |
| `direct` | `TriFunction<Policy,Integer,Submission,Decision>` | No parameters fixed |
| `afterPolicy` | `BiFunction<Integer,Submission,Decision>` | Policy fixed |
| `partial` | `Function<Submission,Decision>` | Policy and bonus fixed |
| `curried` | `Function<Policy,Function<Integer,Function<Submission,Decision>>>` | Only reshaped |
| `viaCurry` | `Function<Submission,Decision>` | Policy and bonus applied in the curried chain |
| `fiveBonus` | `BiFunction<Policy,Submission,Decision>` | Only middle bonus fixed |
| `restored` | `TriFunction<Policy,Integer,Submission,Decision>` | No parameters fixed; restored to multi-argument form |

### Manual Calculation

With `Policy("standard",70,100,7)`, bonus `5`, and `Submission("S-1",68)`:

\[
boosted=68+5=73,\quad finalScore=\min(73,100)=73.
\]

Because \(73\ge 70\), the result is `passed=true`. Using the `advanced` policy with threshold 85 still yields `finalScore` 73, but `passed=false`.

With `Submission("S-3",99)`:

\[
boosted=99+5=104,\quad finalScore=\min(104,100)=100.
\]

Calls via `direct`, `partial`, `viaCurry`, and `restored` all execute the same **domain computation `evaluate`** on identical values, returning equal `Decision` instances.

### Sorting

For the three submissions under `standard` and bonus 5:

| ID | Raw Score | Boosted and Capped Score |
| --- | ---: | ---: |
| S-1 | 68 | 73 |
| S-2 | 89 | 94 |
| S-3 | 99 | 100 |

Sorting descending by final score yields the ID list `[S-3, S-2, S-1]`. On tied final scores, ascending ID acts as the tie-breaker.

### Domain Limitations of the Example

This example illustrates function structure and scoring rules, not a complete or fair educational grading workflow: a production system requires appeal policies, score adjustment permissions, audit trails, agreement on rounding/maximum caps, and criteria versioning.

## 34. JUnit 5 Tests for Partial Application and Currying

JUnit 5 is a dependency **outside Java SE**. The tests below assume the same package as `CurryingAndPartialLab`; adjust visibility and imports if your project uses a different package.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.BiFunction;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class CurryingAndPartialLabTest {

    private final CurryingAndPartialLab.TriFunction<
        CurryingAndPartialLab.Policy,
        Integer,
        CurryingAndPartialLab.Submission,
        CurryingAndPartialLab.Decision> direct =
            CurryingAndPartialLab::evaluate;

    @Test
    void directPartialAndCurriedHaveSameValue() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        BiFunction<
            Integer,
            CurryingAndPartialLab.Submission,
            CurryingAndPartialLab.Decision> afterPolicy =
                CurryingAndPartialLab.bindFirst3(
                    direct, policy
                );

        Function<
            CurryingAndPartialLab.Submission,
            CurryingAndPartialLab.Decision> partial =
                CurryingAndPartialLab.bindFirst2(
                    afterPolicy, 5
                );

        var curried =
            CurryingAndPartialLab.curry3(direct);

        var viaCurry =
            curried.apply(policy).apply(5);

        var expected = direct.apply(
            policy, 5, submission
        );

        assertEquals(expected, partial.apply(submission));
        assertEquals(expected, viaCurry.apply(submission));
        assertEquals(73, expected.finalScore());
        assertTrue(expected.passed());
    }

    @Test
    void bindingMiddleParameterWorksWithoutCurrying() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-2", 89);

        var fixedBonus =
            CurryingAndPartialLab.bindMiddle3(direct, 5);

        assertEquals(
            direct.apply(policy, 5, submission),
            fixedBonus.apply(policy, submission)
        );
    }

    @Test
    void uncurryRestoresBehaviorOnValidInputs() {
        var policy = CurryingAndPartialLab.advanced();
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        var curried =
            CurryingAndPartialLab.curry3(direct);

        var restored =
            CurryingAndPartialLab.uncurry3(curried);

        assertEquals(
            direct.apply(policy, 5, submission),
            restored.apply(policy, 5, submission)
        );
    }

    @Test
    void differentPoliciesRemainIndependent() {
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);
        var curried =
            CurryingAndPartialLab.curry3(direct);

        var standardRule =
            curried.apply(
                CurryingAndPartialLab.standard()
            ).apply(5);

        var advancedRule =
            curried.apply(
                CurryingAndPartialLab.advanced()
            ).apply(5);

        assertTrue(standardRule.apply(submission).passed());
        assertFalse(advancedRule.apply(submission).passed());
        assertEquals(68, submission.rawScore());
    }

    @Test
    void finalScoreIsCappedAtPolicyMaximum() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-3", 99);

        var rule = CurryingAndPartialLab
            .curry3(direct)
            .apply(policy)
            .apply(5);

        assertEquals(
            100,
            rule.apply(submission).finalScore()
        );
    }

    @Test
    void invalidScoreAndBonusAreRejected() {
        var policy = new CurryingAndPartialLab.Policy(
            "restricted", 70, 80, 3L
        );

        var aboveMax =
            new CurryingAndPartialLab.Submission("S-2", 89);

        assertThrows(
            IllegalArgumentException.class,
            () -> direct.apply(policy, 5, aboveMax)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> direct.apply(
                CurryingAndPartialLab.standard(),
                -1,
                new CurryingAndPartialLab.Submission(
                    "S-1", 68
                )
            )
        );
    }

    @Test
    void overflowIsDetectedRatherThanWrapped() {
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        assertThrows(
            ArithmeticException.class,
            () -> direct.apply(
                CurryingAndPartialLab.standard(),
                Integer.MAX_VALUE,
                submission
            )
        );
    }

    @Test
    void compositionAppliesToTheFinalStage() {
        var rule = CurryingAndPartialLab
            .curry3(direct)
            .apply(CurryingAndPartialLab.standard())
            .apply(5);

        var display = rule.andThen(
            decision -> decision.submissionId()
                + "=" + decision.finalScore()
        );

        assertEquals(
            "S-1=73",
            display.apply(
                new CurryingAndPartialLab.Submission(
                    "S-1", 68
                )
            )
        );
    }
}
```

### What Do the Tests Verify?

1. Partial application and currying yield the same `Decision` for valid inputs.
2. The middle parameter can be bound **without** currying.
3. Uncurrying preserves the value semantics of the original computation.
4. Policies for cohorts A and B remain independent and do not mutate inputs.
5. Maximum score capping works properly.
6. Invalid inputs, invalid bonuses, and arithmetic overflow are caught.
7. `andThen` is applied to the `Decision` result layer rather than mistakenly to a `Function` layer.

These tests **have not been executed locally** as part of authoring this material; they are examples for learners to add to a JUnit 5 project. When running them for real, configure the appropriate dependencies and Java version.

## 35. Testing Curry/Uncurry Laws Across Many Values

A way to test in JUnit without an external property-based library:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.BiFunction;
import org.junit.jupiter.api.Test;

class CurryLawsTest {
    @Test
    void curryAndUncurryAgreeForAddition() {
        BiFunction<Integer, Integer, Integer> add =
            Math::addExact;

        var curried = curry(add);
        var restored = uncurry(curried);

        for (int a = -20; a <= 20; a++) {
            for (int b = -20; b <= 20; b++) {
                assertEquals(
                    add.apply(a, b),
                    curried.apply(a).apply(b)
                );
                assertEquals(
                    add.apply(a, b),
                    restored.apply(a, b)
                );
            }
        }
    }
}
```

Here `curry`/`uncurry` are the two generic helpers defined in sections 9–10; to run this test standalone, place them in the test class or in an imported utility class. This test code **illustrates the laws**, whereas the runnable program in section 32 uses `curry3`/`uncurry3`.

### General Property Form

For pure `f`:

\[
\forall a,b:\quad curry(f)(a)(b)=f(a,b).
\]

For pure `g:A\rightarrow(B\rightarrow C)`:

\[
\forall a,b:\quad curry(uncurry(g))(a)(b)=g(a)(b).
\]

This is **behavioral equality over values**, without requiring two functions to share references or serialization.

### Be Careful with Exception Domains

If `f=Math::addExact`, you cannot pick arbitrary `int` values and assume an `int` result always exists; overflow can occur. Property tests must:

- Generate inputs within a non-overflowing domain, or
- Specify requirements for **equivalent exceptions** on overflowing inputs.

In the test above, `a,b∈[-20,20]`, so overflow cannot occur.

### What About Side-Effecting Functions?

If `f` is changed to a function incrementing a counter, the callback flow runs repeatedly as the test compares multiple representations, causing the counter to vary by call count. Do not mistakenly conclude the law is broken simply because **the test calls each representation multiple times against shared mutable state**; equally, never use value laws to claim effectful programs are completely equivalent.

## 36. Refactoring Journey for a Real Use Case

An initial service:

```java
for (Submission submission : submissions) {
    Decision decision = evaluate(
        currentPolicy,
        currentBonus,
        submission
    );
    results.add(decision);
}
```

If `currentPolicy` and `currentBonus` remain stable for the entire batch, you can write:

```java
TriFunction<Policy, Integer, Submission, Decision> evaluateF =
    CurryingAndPartialLab::evaluate;

BiFunction<Integer, Submission, Decision> stage =
    CurryingAndPartialLab.bindFirst3(
        evaluateF, policySnapshot
    );

Function<Submission, Decision> configured =
    CurryingAndPartialLab.bindFirst2(
        stage, bonusSnapshot
    );

List<Decision> results = submissions.stream()
    .map(configured)
    .toList();
```

This snippet assumes a context where `Policy`, `Submission`, `Decision`, `TriFunction`, `policySnapshot`, `bonusSnapshot`, and `submissions` are properly declared, rather than being a standalone file.

### What Actually Improved?

- The grading context is **captured once** and applied consistently across many submissions.
- The pipeline only needs a `Function<Submission,Decision>`.
- Tests can pass different inputs into the same configured rule.
- No global variable or hidden-state service access is needed inside the callback.
- DB persistence and auditing steps can live **after the pipeline**, instead of being interleaved inside `map`.

### Is Currying Strictly Necessary?

No. If you only want an evaluator configured by policy + bonus:

```java
static Function<Submission, Decision> evaluatorFor(
        Policy policy, int bonus) {
    return submission -> evaluate(
        policy, bonus, submission
    );
}
```

This pattern is often **easier to read** than chaining multiple generic helpers. Currying pays off when an API or structure demands providing parameters stage by stage, multiple call sites reuse distinct intermediate functions, or you need to manipulate a chain of unary functions.

### Boundaries of Refactoring

If `currentPolicy` is a mutable entity or must be reloaded per element under real-time requirements, switching to a snapshot can **alter business semantics**. Before refactoring, decide clearly on batch consistency requirements and how the policy revision is recorded in results.

## 37. Common Mistakes When Distinguishing Partial Application and Currying

| Mistake / Misconception | Why It Is Wrong | Accurate Statement |
| --- | --- | --- |
| "Partial application and currying are the same thing" | One binds values; the other changes function shape | Distinguish operation from structure |
| "Partial application must bind the first parameter" | Can bind middle or last parameters | `bindSecond`, `bindMiddle3` |
| "Currying requires already binding a value" | You can curry without invoking any stage | `curry(f)` still waits for all arguments |
| "The original function is mutated after partial application" | Helper returns a new closure without altering original | `g(b)=f(a0,b)` |
| "A lambda returning a lambda is always partial application" | Original arguments might not have been fixed | Examine input semantics |
| "Currying always makes a program pure" | Callbacks can still do I/O or mutation | Audit effects at every stage |
| "`BiFunction` and nested `Function` have the same signature" | `apply(a,b)` differs from `apply(a).apply(b)` | Convert via curry/uncurry |
| "Calling `curry` executes `f` immediately" | Helper may only construct lambdas | Inspect implementation and effects |
| "Passing `expensive()` is lazy because the factory returns a lambda" | Java evaluates arguments before the method call | Separate configuration evaluation |
| "Binding null is always rejected" | Generic helpers can capture null | Specify null/validation contract |
| "Currying may reorder parameters arbitrarily" | Stage order remains tied to parameter meaning | Design API and test thoroughly |
| "`andThen` on the outer Function runs after the final result" | Outer returns intermediate Function | Compose on the final stage |
| "Using `final List` makes a closure immutable" | List remains mutable through aliases | Snapshot/deep values |
| "A DI repository is a pure function" | Repository still reads external state | Shell/port and pure core |
| "`==` proves two lambdas are equivalent" | Identity is not semantics | Test output across inputs |
| "Curry/uncurry pairs always have identical side effects" | Execution timing/paths can differ | Value laws assume purity |
| "Currying always improves performance" | Can introduce boxing/nested closures | Benchmark the workload |
| "Every `map` invocation is guaranteed to run" | Streams are lazy / short-circuit / optimize | Do not hide auditing in `map` |
| "Having a function factory removes the need for transactions" | Closures do not solve DB concurrency | Use versioned writes/transactions |
| "Same policy record means latest version" | Snapshots can become stale | Store revision / refresh policy |

## 38. Checklist for Selecting and Implementing the Technique

### Semantics

- [ ] Is there a multi-parameter base function whose arguments we want to **fix partially**?
- [ ] Do we truly want to **reshape the signature** into unary functions, or is a simple factory sufficient?
- [ ] Which arguments are known early, and which vary on each invocation?
- [ ] Do we need to bind first/middle/last parameters; is parameter order semantically clear?
- [ ] Are there tests verifying direct, partial, and curried forms agree on valid data?
- [ ] For non-commutative functions, are there tests preventing parameter-order swaps?

### Data and Effects

- [ ] Are captured values immutable, without retaining mutable Lists/Maps/beans via aliases?
- [ ] Does the factory run any I/O, clock, random, logging, or validation eagerly?
- [ ] Does the final callback harbor hidden effects through getters, repositories, or services?
- [ ] In Streams, does the logic avoid relying on how many times `map`/`peek` executes?
- [ ] When a policy changes, are configured rules refreshed or intentionally pinned to an old revision?
- [ ] Is there a boundary checking stale data/versions when writing results?
- [ ] Are thread safety and safe publication clear for callbacks and captured data?
- [ ] Does the closure retain requests/connections/secrets longer than necessary?

### API and Maintainability

- [ ] Is a type like `Function<A,Function<B,R>>` readable for the team?
- [ ] Would `IntUnaryOperator` or `BiFunction` express the intent more clearly?
- [ ] Can a named domain method replace a chain of generic helpers?
- [ ] Are configuration errors separated from input/overflow errors?
- [ ] Are null, invalid arguments, overflow, and boundary results tested?
- [ ] Have boxing/closure costs been measured if actually a bottleneck?
- [ ] Is **policy data** persisted for audit/versioning instead of attempting to serialize lambdas?

## 39. Practice Exercises

### Exercise 1 — Definitions

Explain why `Function<Integer,Function<Integer,Integer>>` represents a curried function, whereas `IntUnaryOperator addFive` is only a partially applied function.

### Exercise 2 — Fixing the First Parameter

Given `BiFunction<Integer,Integer,Integer> sum=Math::addExact`, write a helper call creating a `Function<Integer,Integer>` that adds 12.

### Exercise 3 — Fixing the Second Parameter

Given `subtract(a,b)=a-b`, create the function `x -> x - 7` **without** rewriting subtraction inside a custom callback.

### Exercise 4 — Comparing Two Positions

What values do `bindFirst(subtract,10)` and `bindSecond(subtract,10)` return when given input 3?

### Exercise 5 — Currying Without Binding

Explain why after calling `curry(add)`, we cannot yet say that the argument 5 has been fixed.

### Exercise 6 — Currying a BiFunction

Write the type and usage of generic `curry` to transform `BiFunction<String,String,String>` into `Function<String,Function<String,String>>`.

### Exercise 7 — Uncurrying

From `Function<String,Function<Integer,String>>`, recreate `BiFunction<String,Integer,String>` using the `uncurry` helper.

### Exercise 8 — Currying Three Parameters

Given `TriFunction<String,String,String,String> surround` returning `prefix + text + suffix`, invoke it through `curry3` to produce `"[Java]"`.

### Exercise 9 — Binding the Middle Parameter

Given `evaluate(policy,bonus,submission)`, create a `BiFunction<Policy,Submission,Decision>` with bonus fixed at 5.

### Exercise 10 — Type Order

Explain the difference between `Function<A,Function<B,R>>` and `Function<B,Function<A,R>>`. Can parameters be swapped automatically?

### Exercise 11 — Composing onto the Final Stage

A function `curriedAdd` has type `Function<Integer,Function<Integer,Integer>>`. Create a `Function<Integer,String>` whose first stage fixes adding 5 and then prepends `"Total: "`.

### Exercise 12 — Closure Capturing a List

A closure captures an `ArrayList<String>`; the caller adds elements after creation. Can the result for the same input change? How do you fix it?

### Exercise 13 — Effectively Final

Local variable `List<String> data` is never reassigned, yet the callback calls `data.add(x)`. Is it a pure function?

### Exercise 14 — Execution Timing

If `curry(f)` only returns lambdas without calling `f`, when does `f` execute in the expression `curry(f).apply(a).apply(b)`?

### Exercise 15 — Expensive Arguments

Does `addBy(expensive())` defer running `expensive` until `applyAsInt` is called? Why or why not?

### Exercise 16 — Validation

If factory `discountWith(150)` checks the policy immediately, when does the error occur? What if only the inner callback checks it?

### Exercise 17 — Scoring Rules

With a policy passing at 70/100, bonus 5, and raw score 68, what are the final score and pass status?

### Exercise 18 — Comparing Two Policies

With raw score 68, bonus 5, standard passing score 70, and advanced passing score 85, what are the respective `passed` results?

### Exercise 19 — Clamping Scores

With raw score 99, bonus 5, and maximum 100, why is the final score 100 rather than 104?

### Exercise 20 — Law Testing

Write a test checking that `uncurry(curry(f)).apply(a,b)` equals `f.apply(a,b)` across many small valid integers.

### Exercise 21 — Overflow

How does `evaluate(policy,Integer.MAX_VALUE,submissionRaw68)` behave when using `Math.addExact`?

### Exercise 22 — Concurrency

A closure has bound a policy but reads a mutable `HashMap` on every invocation. Can the overall behavior be treated as thread-independent?

### Exercise 23 — Lazy Streams

A callback created via partial application is passed into `Stream.map`. Can you rely on it to write audit records deterministically for every element inside the callback?

### Exercise 24 — Performance

When processing millions of `int` values, what should be evaluated between a curried `Function<Integer,Integer>` and a configured `IntUnaryOperator`?

### Exercise 25 — Architecture

A service loads a policy from DB, grades submissions, and saves results. Identify which part can be extracted into a pure snapshot-based `Function<Submission,Decision>` and which parts belong in the shell.

### Exercise 26 — Choosing a Technique

A three-parameter method is only called once. Should it be curried into three stages by default? Discuss pros and cons.

## 40. Exercise Solutions Guide

**Exercise 1.** `Function<Integer,Function<Integer,Integer>>` takes one Integer and returns a Function taking a second Integer: curried shape. `addFive` already holds one concrete argument and only awaits another integer: partially applied behavior. The two concepts are related, not identical definitions.

**Exercise 2.** `Function<Integer,Integer> add12=bindFirst(sum,12);`, where `bindFirst` takes a `BiFunction` and a fixed value. `add12.apply(3)=15`.

**Exercise 3.** Use `Function<Integer,Integer> minusSeven=bindSecond(subtract,7);`. This is partial application on the second parameter.

**Exercise 4.** `bindFirst(subtract,10).apply(3)=7`; `bindSecond(subtract,10).apply(3)=-7`. Subtraction is non-commutative.

**Exercise 5.** `curry(add)` only changes the shape to `A→(B→R)`. Only when `.apply(5)` is called is the value 5 bound to the first stage.

**Exercise 6.** `Function<String,Function<String,String>> curried=curry(join);`, invoked as `curried.apply("[INFO] ").apply("Ready")`. `join` is `BiFunction<String,String,String>`.

**Exercise 7.** `BiFunction<String,Integer,String> binary=uncurry(curried);`. Calling `binary.apply("x",3)` is equivalent to `curried.apply("x").apply(3)` on valid inputs when callbacks are pure.

**Exercise 8.** `curry3(surround).apply("[").apply("Java").apply("]")` → `"[Java]"`.

**Exercise 9.** `BiFunction<Policy,Submission,Decision> fixed=bindMiddle3(direct,5);` where `direct` has type `TriFunction<Policy,Integer,Submission,Decision>`.

**Exercise 10.** The two types receive parameters in opposite order. They cannot be swapped automatically without writing a conversion like `b -> a -> f.apply(a).apply(b)`; with side effects and evaluation timing, further analysis is needed.

**Exercise 11.** `Function<Integer,String> show=curriedAdd.apply(5).andThen(n -> "Total: "+n);`. Applying `andThen` to the bound function acts on the final integer value.

**Exercise 12.** Yes, mutating the List causes the callback to observe new state. Snapshot with `List.copyOf` when elements are immutable and copying occurs over a stable source; for mutable beans, perform a deep snapshot of relevant fields.

**Exercise 13.** Not pure: mutating the List is an observable side effect. Effectively final only forbids reassigning the captured local variable.

**Exercise 14.** When `apply(b)` is invoked at the final stage, provided the curry implementation only contains `return a -> b -> f.apply(a,b)`. However, factories or arguments might have earlier effects; read the actual code.

**Exercise 15.** No. Java evaluates `expensive()` before calling `addBy`. Returning a lambda from a factory does not make argument evaluation lazy.

**Exercise 16.** An eagerly validating factory throws when `discountWith(150)` is called. If validation is inside the callback, the function is created and only fails when `applyAsLong` runs.

**Exercise 17.** `68+5=73`, within max 100; since `73≥70`, `passed=true`.

**Exercise 18.** Both yield final score 73. Standard threshold 70 gives `true`; advanced threshold 85 gives `false`.

**Exercise 19.** The clamping formula `min(maxScore, rawScore+bonus)` gives `min(100,104)=100`.

**Exercise 20.** Loop over small `a,b` pairs, comparing `f.apply(a,b)` and `uncurry(curry(f)).apply(a,b)` with `assertEquals`. For checked arithmetic, pick a non-overflowing range or assert equivalent exceptions.

**Exercise 21.** `Math.addExact(68,Integer.MAX_VALUE)` overflows `int` and throws `ArithmeticException` instead of silently wrapping to a negative number.

**Exercise 22.** No. A mutable map can change underneath the closure; an immutable configuration snapshot with proper synchronization/safe publication is needed.

**Exercise 23.** No. `Stream.map` is a lazy intermediate operation; depending on the terminal operation and optimizations, the callback might not execute for every element. Mandatory auditing belongs in the shell as an explicit effect with a defined execution-count contract.

**Exercise 24.** Measure boxing/unboxing, allocation/closures, JIT behavior, throughput, GC, readability, and correctness. `IntUnaryOperator` can avoid boxing in primitive processing loops; do not guess benchmark outcomes without measuring.

**Exercise 25.** `[R]` loads the policy and submissions, snapshots and validates them; `[P]` uses `evaluate(policy,bonus,submission)` or a bound function; `[W]` persists and audits results. DB writes still require transactions/version checks under concurrent writers.

**Exercise 26.** Not by default. Currying can help when configuration arrives stage by stage or intermediate functions are reused, whereas a direct method is usually clearer, avoids extra generics, and is easier to debug for single-use calls.

## 41. Summary

**Partial application** and **currying** are closely related tools in function composition, yet they serve different purposes:

- **Partial application:** fixes one or more **argument values** of a computation ahead of time, producing a function awaiting the missing arguments. It can bind **first, middle, or last** parameters without currying the whole function.
- **Currying:** converts a multi-parameter function such as \(f:A\times B\rightarrow C\) into a chain of single-parameter functions \(A\rightarrow(B\rightarrow C)\). The transformation itself **does not require binding any value**.
- **Combining both:** once a function is curried, calling the initial stages with concrete arguments is one way to perform partial application; however, it is **not the only way** to partially apply a function.

In Java 17+, `BiFunction`, `Function`, custom `TriFunction`, closures, and helpers like `bindFirst`/`bindSecond`/`curry`/`uncurry` implement these patterns cleanly. `compose` and `andThen` must target the proper **type layer**: calling them on an outer function transforms intermediate Function objects, whereas formatting a final `Decision` or `Integer` requires composing **after binding the necessary arguments**.

Equivalence laws like \(uncurry(curry(f))(a,b)=f(a,b)\) hold most cleanly for **pure functions** on valid input domains. A lambda returning a lambda does not erase side effects, guarantee immutability of captured data, create database transactions, or alter Java's call-by-value argument evaluation. When policies come from a DB, clock, or mutable state, explicitly define snapshots, revisions, refresh timing, error handling, and the I/O layer's responsibilities.

**Final rule of thumb:** ask **"Am I reshaping a function or fixing some arguments? Which arguments already have values? Which steps run eagerly vs. when the function is called? Are captured values stable and pure according to the contract?"** Answering those four questions is the foundation for using partial application and currying **accurately, testably, and without over-engineering** in software design.
