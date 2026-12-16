# Currying: Representing Multi-Input Functions as Chains of Single-Input Functions

A fee-calculation function might need two inputs: a **fixed fee** and a **pre-fee amount**. Normally we call `calculate(fee, amount)`. Yet if a processing stream only accepts a `Function<Amount,Result>`, how do we turn a two-input calculation into a pre-configured function ready to pass to `map`? **Currying** is one answer: transforming a multi-parameter function into a **chain of functions, each taking one parameter**.

Currying is not merely syntactic sugar. It makes explicit **which input is supplied first and which arrives later**, enabling specialized composable functions. However, in practical languages like Java, functions can throw exceptions, cause side effects, capture mutable references, and allocate objects; therefore, reshaping a function does not guarantee purity and does not erase all differences in execution timing.

This lesson belongs to the **Function Composition** chapter in the **FUNCTIONAL_PROGRAMMING** module, focusing on functional thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, along with Functor/Monad structures. Here, currying is viewed as a **function-interface shape transformation** that aids design and composition; it is not a special built-in Java type.

**Learning objectives:** After this lesson, you can define and read curried types; convert `BiFunction<A,B,R>` ↔ `Function<A,Function<B,R>>`; explain how closures retain already-supplied arguments; distinguish currying from partial application and composition; write two- and three-argument curried functions in Java 17; use bound functions with Streams and callback APIs; analyze validation, exceptions, side effects, evaluation order, aliasing, and performance; verify conversion laws and apply currying in design.

> **Key takeaway:** For pure computations defined on valid domains, `f(a,b)` and `curry(f)(a)(b)` yield the same **result value**. Currying changes **invocation shape**, not the underlying business essence of f. When effects or mutable dependencies exist, check *when each stage executes*.

## 1. Reading a Two-Argument Function as a Function Chain

A familiar function:

~~~java
static int add(int a, int b) {
    return Math.addExact(a, b);
}

int result = add(3, 4); // 7
~~~

In the curried model, we create a function taking `a`, which returns **another function** taking `b`:

~~~java
import java.util.function.Function;

static Function<Integer, Function<Integer, Integer>>
curriedAdd() {
    return a -> b -> Math.addExact(a, b);
}
~~~

Usage:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        curriedAdd();

Function<Integer, Integer> addThree = add.apply(3);

System.out.println(addThree.apply(4)); // 7
System.out.println(add.apply(10).apply(5)); // 15
~~~

The two `apply` calls do not mean “calling a two-argument function”. The first call **returns a function**; the second call produces the integer.

~~~text
add = a -> (b -> a+b)
          |
          +-- apply(3) -> b -> 3+b
                              |
                              +-- apply(4) -> 7
~~~

We can view `addThree` as an operation pre-supplied with its first parameter. It no longer needs to know how `a` was obtained; it just waits for `b`.

## 2. Mathematical Model: From Cartesian Product to Function Returning Function

Given a function:

\[
f:A\times B\rightarrow C,
\]

currying constructs a function:

\[
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

Defined by value:

\[
\operatorname{curry}(f)(a)(b)=f(a,b).
\]

Conversely, **uncurrying** converts the chained function back into a function taking a pair of arguments:

\[
\operatorname{uncurry}(g):A\times B\rightarrow C,
\]

with:

\[
\operatorname{uncurry}(g)(a,b)=g(a)(b).
\]

For total pure functions and comparison **by result across all arguments**, these two transformations are inverses:

\[
\operatorname{uncurry}(\operatorname{curry}(f))=f,
\]

\[
\operatorname{curry}(\operatorname{uncurry}(g))=g.
\]

The `=` here denotes **equivalence in behavior/value mapping** (*extensional equality*), not requiring two function objects in Java to be the same instance or return `true` from `equals`.

In Java, pairs `(A,B)` are typically represented either by two parameters of `BiFunction` or by a `record Pair<A,B>`. Do not confuse a **function taking a `Pair`** with a **function returning a function**: both can carry two-input data, yet their calling interfaces differ.

## 3. Types of Intermediate Results

Observe:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        a -> b -> Math.addExact(a, b);
~~~

Types are read from outside in:

| Expression | Type | Meaning |
| --- | --- | --- |
| `add` | `Function<Integer,Function<Integer,Integer>>` | Takes a, returns function taking b |
| `add.apply(3)` | `Function<Integer,Integer>` | Function with a=3 fixed |
| `add.apply(3).apply(4)` | `Integer` | Result after receiving both inputs |

With `Function<A,Function<B,R>>`, the inner `Function` **is not an automatic execution chain**, but a **genuine function value** returned from the first stage. Callers can store it, compose it with other functions, or call it multiple times.

### Why Are the Two `apply` Arguments Not Interchangeable?

With subtraction:

~~~java
Function<Integer, Function<Integer, Integer>> minus =
        a -> b -> a - b;

System.out.println(minus.apply(10).apply(3)); // 7
System.out.println(minus.apply(3).apply(10)); // -7
~~~

Argument order is governed by **the signature and currying definition**, never becoming commutative automatically. Swapping order only on commutative operations like addition can hide bugs.

## 4. How Do Currying, Partial Application, and Function Composition Differ?

These three techniques are often mentioned together, yet are not synonymous:

| Concept | Action | Result |
| --- | --- | --- |
| **Currying** | Turns `f(A,B)->R` into `A->(B->R)` | A chain of single-argument functions |
| **Partial application** | Fixes one or more arguments ahead of time | A function waiting for remaining arguments |
| **Composition** | Connects `f:A->B`, `g:B->C` | Function `g∘f:A->C` |
| **Closure** | Function plus its captured environment | A function value remembering bound inputs |

Intuitive example:

~~~text
f(a,b) = a - b

Currying:
  curry(f) = a -> b -> a - b

Partial application:
  subtractFromTen = curry(f)(10)
                  = b -> 10 - b

Composition:
  g(x) = x*2
  h(x) = x+1
  g(h(x)) = (x+1)*2
~~~

*Currying* describes **function shape**. *Partial application* describes **supplying arguments early**. *Composition* describes **feeding one function's output into the next function's input**. In Java, all three are often implemented using lambdas/closures, which is an overlap of mechanism, not of concepts.

## 5. Closures Are the Mechanism Letting Stage One Remember Arguments

When calling:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        a -> b -> a + b;

Function<Integer, Integer> plusFive = add.apply(5);
~~~

The function `b -> a+b` references `a`, which is not declared among its own parameters. The name `a` is resolved from the **lexical environment** where the inner function was created. `plusFive` is thus a closure **retaining a=5**.

~~~text
Currying is the transformation:
  (a,b) -> result
    into
  a -> (b -> result)

A closure is what retains a so that b -> result can run later.
~~~

A curried function can be created once and its first stage called for many distinct `a` values, each producing a subsequent function with its own context.

### Captures Local References Without Deep-Copying Objects

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<List<String>, Function<String, Boolean>> contains =
        values -> target -> values.contains(target);

List<String> mutable =
        new ArrayList<>(List.of("A"));

Function<String, Boolean> predicate =
        contains.apply(mutable);

mutable.add("B");

System.out.println(predicate.apply("B")); // true
~~~

Parameter `values` is a reference to a mutable List; the closure holds that reference, **not a deep copy of the collection**. If the goal is a predicate fixed to data at configuration time, take a snapshot:

~~~java
Function<List<String>, Function<String, Boolean>> fixedContains =
        values -> {
            List<String> snapshot = List.copyOf(values);
            return target -> snapshot.contains(target);
        };
~~~

This copy isolates the **List structure**, not deep-copying elements. For immutable `String` this suffices; for mutable items a domain snapshot is needed.

## 6. Two Forms for Taking Two Inputs in Java

Java 17 typically uses two types:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

// Single call taking both a and b:
BiFunction<Integer, Integer, Integer> direct =
        (a, b) -> a + b;

// First call takes a, returns a Function taking b:
Function<Integer, Function<Integer, Integer>> curried =
        a -> b -> a + b;
~~~

Usage:

~~~java
System.out.println(direct.apply(2, 3));          // 5
System.out.println(curried.apply(2).apply(3));   // 5
~~~

`BiFunction<A,B,R>` **does not** have an `apply(a)` method returning `Function<B,R>`. To fix `a` ahead of time, write an adapter or define a curried function directly.

### Do Not Confuse With `Function<Pair<A,B>,R>`

~~~java
record Pair<A, B>(A first, B second) {}

Function<Pair<Integer, Integer>, Integer> pairAdd =
        pair -> pair.first() + pair.second();

System.out.println(
        pairAdd.apply(new Pair<>(2, 3)) // 5
);
~~~

Here we pass **one Pair value** into **one call**. This can be handy when storing a command object or sending data across an API, yet it does not produce a reusable intermediate function `b -> ...` like currying does.

## 7. Writing a General `curry` Adapter

Instead of writing manually for addition, define a utility:

~~~java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<? super A, ? super B, ? extends R> f
) {
    Objects.requireNonNull(f, "f");
    return a -> b -> f.apply(a, b);
}
~~~

Type parameters explained:

- `A`: first-stage argument type.
- `B`: second-stage argument type.
- `R`: final result type.
- `? super A`, `? super B`: the function can accept supertypes of the inputs.
- `? extends R`: the function can return a subtype of R.

A simpler version uses `BiFunction<A,B,R>` if wildcards are not yet needed:

~~~java
static <A, B, R> Function<A, Function<B, R>> simpleCurry(
        BiFunction<A, B, R> f
) {
    return a -> b -> f.apply(a, b);
}
~~~

Subtraction example:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
        (left, right) -> left - right;

var curriedSubtract = curry(subtract);

System.out.println(
        curriedSubtract.apply(10).apply(3)
); // 7
~~~

**Timing subtlety:** `curry(f)` only builds an adapter. Calling `.apply(a)` returns another function, while `f.apply(a,b)` happens **when the second stage is called**. Validation/side effects inside `f` have not run when only `a` is supplied. Watch out when migrating code that throws or has effects.

## 8. Writing `uncurry` to Return to `BiFunction`

Reverse direction:

~~~java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
        Function<? super A, ? extends Function<? super B, ? extends R>> f
) {
    Objects.requireNonNull(f, "f");
    return (a, b) -> f.apply(a).apply(b);
}
~~~

Example:

~~~java
Function<Integer, Function<Integer, Integer>> multiply =
        a -> b -> a * b;

BiFunction<Integer, Integer, Integer> directMultiply =
        uncurry(multiply);

System.out.println(directMultiply.apply(6, 7)); // 42
~~~

In `uncurry`, `f.apply(a)` runs **every time** `directMultiply.apply(a,b)` is called, not when the adapter is created. If the first stage allocates resources or increments a counter, behavior may differ from a manually cached inner function.

### Testing the Law by Result

~~~java
BiFunction<Integer, Integer, Integer> f =
        (a, b) -> a - b;

BiFunction<Integer, Integer, Integer> roundTrip =
        uncurry(curry(f));

for (int a = -5; a <= 5; a++) {
    for (int b = -5; b <= 5; b++) {
        if (!f.apply(a, b).equals(roundTrip.apply(a, b))) {
            throw new AssertionError("Round-trip mismatch");
        }
    }
}
~~~

The check compares **values**, not `f == roundTrip` or `f.equals(roundTrip)`. Correctness across a finite test range is not a formal proof for all integers.

## 9. A Practical Style: Binding the First Argument

Once curried, partial application is a single `apply(a)` call:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> prepend =
        (prefix, text) -> prefix + text;

Function<String, Function<String, String>> curriedPrepend =
        curry(prepend);

Function<String, String> logLabel =
        curriedPrepend.apply("[LOG] ");

System.out.println(logLabel.apply("started"));
// [LOG] started
~~~

If you do not want every caller to deal with curried structure, provide a helper:

~~~java
static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> f,
        A value
) {
    return b -> f.apply(value, b);
}
~~~

Both `bindFirst(f,a)` and `curry(f).apply(a)` serve the same goal of **creating a single-remaining-argument function**. Yet `bindFirst` does not force exposing curried types across the whole API.

## 10. Not Every Operation Fixes the First Argument

With subtraction `a-b`, there are two distinct ways to bind:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> a - b;

Function<Integer, Integer> subtractFromTen =
        b -> subtract.apply(10, b);

Function<Integer, Integer> subtractTen =
        a -> subtract.apply(a, 10);

System.out.println(subtractFromTen.apply(3)); // 7
System.out.println(subtractTen.apply(3));     // -7
~~~

**Bind first** fixes `a`; **bind second** fixes `b`. This order is especially significant for subtraction, division, positional formatting, policies, and data inputs.

Utility:

~~~java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f,
        B value
) {
    return a -> f.apply(a, value);
}
~~~

Do not name a helper `subtractTen` when its actual behavior is `10 - x`. Accurate API names like `subtractFromTen` prevent confusion far better than saving a few lambda characters.

## 11. Currying for Three Inputs

A three-argument function has the form:

\[
f:A\times B\times C\rightarrow R.
\]

Curried form:

\[
\operatorname{curry}_3(f):
A\rightarrow(B\rightarrow(C\rightarrow R)).
\]

Each stage takes one input:

~~~java
import java.util.function.Function;

Function<String, Function<String, Function<String, String>>>
joinThree =
        first -> second -> third ->
                first + "/" + second + "/" + third;

String path = joinThree.apply("users")
        .apply("42")
        .apply("profile");

System.out.println(path); // users/42/profile
~~~

Intermediate functions can be saved for reuse:

~~~java
Function<String, Function<String, String>> underUsers =
        joinThree.apply("users");

Function<String, String> underUser42 =
        underUsers.apply("42");

System.out.println(underUser42.apply("settings"));
// users/42/settings
~~~

Already-supplied stages are retained by closures. If captured values are immutable, the same input sequence produces the same result when the original expression is pure.

## 12. Custom `TriFunction` and `curry3` Adapter

Java 17 provides `Function` and `BiFunction`, yet **does not provide a standard `TriFunction<A,B,C,R>` in `java.util.function`**. We declare it ourselves:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A a, B b, C c);
}
~~~

Converting to curried form:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C, R>
Function<A, Function<B, Function<C, R>>> curry3(
        TriFunction<A, B, C, R> f
) {
    Objects.requireNonNull(f, "f");
    return a -> b -> c -> f.apply(a, b, c);
}
~~~

~~~java
TriFunction<String, String, String, String> formatter =
        (a, b, c) -> a + " | " + b + " | " + c;

var curriedFormatter = curry3(formatter);

System.out.println(
        curriedFormatter.apply("2026")
                .apply("12")
                .apply("07")
); // 2026 | 12 | 07
~~~

Reverse direction:

~~~java
static <A, B, C, R> TriFunction<A, B, C, R> uncurry3(
        Function<A, Function<B, Function<C, R>>> f
) {
    return (a, b, c) -> f.apply(a).apply(b).apply(c);
}
~~~

The type `Function<A,Function<B,Function<C,R>>>` grows longer as argument counts increase. A `record Configuration` or domain class with named fields can be easier to understand. Currying is most useful when **specialized functions are genuinely needed**, not because every three-parameter function must be turned into three layers.

## 13. Function Composition After Pre-Supplying a Parameter

Currying converts a multi-argument operation into a **single-argument function**, matching the type needed for `Function.andThen` and `compose`:

~~~java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> add =
        a -> b -> Math.addExact(a, b);

Function<Integer, Integer> plusTwo = add.apply(2);

Function<Integer, String> display =
        plusTwo.andThen(value -> value + " units");

System.out.println(display.apply(8)); // 10 units
~~~

Here there are **two operations**:

1. `add.apply(2)` is partial application, fixing `a=2`.
2. `plusTwo.andThen(...)` is composition, passing the **numeric result** of the previous function into the display function.

Mathematically:

\[
h(b)=g(\operatorname{curry}(f)(a)(b)).
\]

**Be careful:** calling `add.andThen(...)` directly on `add` passes **`Function<Integer,Integer>`** (the *first stage*'s output) to the next function, not the final `Integer` result. With nested generics, know **which stage** you are composing onto.

## 14. Usage in Streams: Pre-Configure, Process Many Items

Example calculating fees using a finalized policy:

~~~java
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

record Order(String id, long amountCents) {}
record FeePolicy(long feeCents) {}

BiFunction<FeePolicy, Order, Long> total =
        (policy, order) -> Math.addExact(
                order.amountCents(),
                policy.feeCents()
        );

FeePolicy snapshot = new FeePolicy(2_000L);

Function<Order, Long> addFee =
        curry(total).apply(snapshot);

List<Long> totals = List.of(
        new Order("A", 5_000L),
        new Order("B", 8_000L)
).stream()
        .map(addFee)
        .toList();

System.out.println(totals); // [7000, 10000]
~~~

`Stream.map` expects `Function<Order,Long>`, while `total` originally is `BiFunction<FeePolicy,Order,Long>`. Currying and supplying policy yields a callback **matching the signature**.

If used only once, a direct lambda `order -> total.apply(snapshot,order)` can also be clear. Currying shines when reusing pre-configured functions or constructing pipelines multiple times.

## 15. Input Order Determines Reusability

Compare:

~~~java
BiFunction<FeePolicy, Order, Long> policyFirst =
        (policy, order) ->
                order.amountCents() + policy.feeCents();

BiFunction<Order, FeePolicy, Long> orderFirst =
        (order, policy) ->
                order.amountCents() + policy.feeCents();
~~~

After currying:

~~~text
curry(policyFirst)
  : FeePolicy -> (Order -> Long)

curry(orderFirst)
  : Order -> (FeePolicy -> Long)
~~~

If processing thousands of orders under **one policy**, placing policy first is convenient. If testing multiple policies against **one Order**, placing order first can be more convenient.

When parameters share the same type, the Java compiler struggles to catch swapped arguments:

~~~java
BiFunction<String, String, String> wrap =
        (prefix, text) -> prefix + text;

System.out.println(wrap.apply("body", "[P] "));
// body[P]  — compiles, yet reverses business order.
~~~

For non-commutative operations such as subtraction, division, or prefix/suffix, tests must verify **argument order**, not only equal-value cases.

## 16. Partial Application Does Not Automatically Snapshot Mutable References

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<List<String>, Function<String, Boolean>> contains =
        source -> candidate -> source.contains(candidate);

List<String> source = new ArrayList<>(List.of("A"));
Function<String, Boolean> live = contains.apply(source);

source.add("B");

System.out.println(live.apply("B")); // true
~~~

The closure holds a reference to the mutable List; it **does not copy the list**.

To freeze the structure right **at the first stage**:

~~~java
Function<List<String>, Function<String, Boolean>> fixed =
        source -> {
            List<String> snapshot = List.copyOf(source);
            return candidate -> snapshot.contains(candidate);
        };
~~~

With `List<String>`, immutable elements make structural copying sufficient; for mutable elements it is not enough. When the source is mutated concurrently during copying, copying alone also cannot guarantee atomicity without a synchronization protocol.

## 17. Errors and Validation Can Appear at Different Stages

A curried function:

~~~java
Function<Integer, Function<Integer, Integer>> subtract =
        left -> right -> Math.subtractExact(left, right);
~~~

only performs subtraction once `right` is supplied. Yet we can validate the first input as soon as it is provided:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

static Function<Integer, IntUnaryOperator>
validatedSubtract() {
    return left -> {
        if (left < 0) {
            throw new IllegalArgumentException(
                    "left must be non-negative");
        }
        return right -> Math.subtractExact(left, right);
    };
}
~~~

`validatedSubtract().apply(-1)` throws **immediately at stage one**.

If checking at the final stage:

~~~java
Function<Integer, Function<Integer, Integer>> deferred =
        left -> right -> {
            if (left < 0) {
                throw new IllegalArgumentException(
                        "left must be non-negative");
            }
            return Math.subtractExact(left, right);
        };
~~~

`deferred.apply(-1)` still returns a Function and only throws upon `apply(right)`. Both forms can yield the same results on valid inputs, **yet differ in when failures are detected**. Prefer validating policy/config when creating the callback, and validating item data when items enter the callback, per application contract.

## 18. Currying Does Not Mean Full Lazy Evaluation of Arguments

Because `curry(f)(a)` returns a function, the **body `f(a,b)`** has not run before `b` arrives. However, the expression used to produce `a` is still **evaluated by Java before calling `apply`**:

~~~java
import java.util.function.Function;

static int expensiveInput() {
    System.out.println("Creating a");
    return 10;
}

Function<Integer, Function<Integer, Integer>> add =
        a -> b -> a + b;

Function<Integer, Integer> plusA =
        add.apply(expensiveInput());
// Prints "Creating a" immediately.

System.out.println(plusA.apply(5)); // 15
~~~

To defer obtaining a, represent it as a thunk/Supplier:

~~~java
import java.util.function.Supplier;

Supplier<Integer> sourceA = () -> expensiveInput();

Function<Integer, Integer> deferredA =
        b -> sourceA.get() + b;
~~~

Now `expensiveInput()` runs **each time** the inner Function is called, unless memoization is added. Currying and **lazy input evaluation** are not the same property.

## 19. Side Effects Still Persist After Currying

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiFunction;

AtomicInteger calls = new AtomicInteger();

BiFunction<Integer, Integer, Integer> f =
        (a, b) -> {
            calls.incrementAndGet();
            return a + b;
        };

var curried = curry(f);
var plusTwo = curried.apply(2);
// calls == 0: f.apply not yet called.

int result = plusTwo.apply(3);
// calls == 1.
~~~

If `f` writes logs, queries a database, or mutates state, `curry(f)` still carries those effects **at the final stage**. A closure that already fixed `a` can be invoked many times, so the number of effect executions depends on how many times the callback is called.

**Currying does not turn a side-effecting function into a pure function.** When purity is needed, separate decision logic on immutable inputs from I/O, or model errors and effects with explicit contracts.

## 20. Value Equivalence and Practical Limitations

~~~text
(A × B -> R)    <---->    (A -> (B -> R))
     f                        curry(f)
~~~

For total pure functions, both sides can be compared **by result value across all inputs**. In Java, additional conditions apply:

| Property | Total pure function | Java function with effects/exceptions |
| --- | --- | --- |
| Result once all arguments provided | Equal by curry definition | Must consider inputs and errors |
| Object identity | Not part of algebraic laws | `==`/`equals` of lambdas do not represent function equality |
| Validation timing | No exceptions | May happen at different stages |
| Mutable state | None | Captures can read state at call time |
| I/O timing | None | Runs only when the stage containing I/O executes |
| Null | Modeled in domain | Can trigger NPE at different points |
| Resource lifetime | Not an issue in pure model | Callback may run after resources close |

For instance, `uncurry(curry(f))` with a simple adapter invokes `f.apply(a,b)` once per outer call, yet an application might **cache the inner Function**, add first-stage validation, or read a live policy. Do not use value equivalence laws to ignore differences in timing, lifetimes, and side effects.

## 21. Self-Contained Java 17 Example: A Fee-Calculation Pipeline via Currying

Problem: an application takes a list of orders and a fee policy. We want to:

- Keep the **fee-calculation core** as a pure function taking both arguments.
- Convert it into a curried function to **supply the policy once**.
- Pass the inner function `Order -> Receipt` into `Stream.map`.
- Represent the policy as an **immutable value object**.
- Verify the `curry/uncurry` round-trip law with concrete values.
- Show clearly that **same function with different policies** yields different results, while a configured callback does not silently switch policies.

Save as **`CurryingWorkshopDemo.java`**, Java 17 compatible:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class CurryingWorkshopDemo {
    private CurryingWorkshopDemo() {}

    public record Order(String id, long amountCents) {
        public Order {
            Objects.requireNonNull(id, "id");

            if (id.isBlank() || amountCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid order"
                );
            }
        }
    }

    public record FeeSchedule(
            long fixedFeeCents,
            String revision
    ) {
        public FeeSchedule {
            Objects.requireNonNull(revision, "revision");

            if (fixedFeeCents < 0L || revision.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid fee schedule"
                );
            }
        }
    }

    public record Receipt(
            String orderId,
            long totalCents,
            String ruleRevision
    ) {}

    // Pure core: uses only the two supplied input values.
    static Receipt price(
            FeeSchedule schedule,
            Order order
    ) {
        Objects.requireNonNull(schedule, "schedule");
        Objects.requireNonNull(order, "order");

        long total = Math.addExact(
                order.amountCents(),
                schedule.fixedFeeCents()
        );

        return new Receipt(
                order.id(), total, schedule.revision()
        );
    }

    // A x B -> R  converted into  A -> (B -> R).
    static <A, B, R> Function<A, Function<B, R>> curry(
            BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return a -> b -> f.apply(a, b);
    }

    // A -> (B -> R)  converted into  A x B -> R.
    static <A, B, R> BiFunction<A, B, R> uncurry(
            Function<A, Function<B, R>> f
    ) {
        Objects.requireNonNull(f, "f");
        return (a, b) -> f.apply(a).apply(b);
    }

    // Partial application: fix the first argument.
    static <A, B, R> Function<B, R> bindFirst(
            BiFunction<A, B, R> f,
            A a
    ) {
        Objects.requireNonNull(f, "f");
        return b -> f.apply(a, b);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        FeeSchedule v1 = new FeeSchedule(
                2_000L, "v1"
        );

        FeeSchedule v2 = new FeeSchedule(
                3_000L, "v2"
        );

        List<Order> orders = List.of(
                new Order("A", 5_000L),
                new Order("B", 8_000L)
        );

        // Specify type explicitly for method reference.
        BiFunction<FeeSchedule, Order, Receipt> direct =
                CurryingWorkshopDemo::price;

        // First stage takes policy and returns per-Order callback.
        Function<FeeSchedule, Function<Order, Receipt>> curried =
                curry(direct);

        Function<Order, Receipt> priceV1 =
                curried.apply(v1);

        Function<Order, Receipt> priceV2 =
                curried.apply(v2);

        // Use single-parameter callback with Stream.map.
        List<Receipt> v1Receipts = orders.stream()
                .map(priceV1)
                .toList();

        check(v1Receipts.equals(List.of(
                new Receipt("A", 7_000L, "v1"),
                new Receipt("B", 10_000L, "v1")
        )), "Pipeline uses v1 policy");

        // Two distinct callbacks retain distinct policies.
        Receipt firstV1 = priceV1.apply(orders.get(0));
        Receipt firstV2 = priceV2.apply(orders.get(0));

        check(firstV1.equals(
                new Receipt("A", 7_000L, "v1")
        ), "Retains v1");

        check(firstV2.equals(
                new Receipt("A", 8_000L, "v2")
        ), "Retains v2");

        // Round-trip back to BiFunction.
        BiFunction<FeeSchedule, Order, Receipt> roundTrip =
                uncurry(curried);

        for (FeeSchedule fee : List.of(v1, v2)) {
            for (Order order : orders) {
                check(
                        direct.apply(fee, order).equals(
                                roundTrip.apply(fee, order)
                        ),
                        "Value-based uncurry(curry(f)) law"
                );
            }
        }

        // bindFirst has the same meaning as curry(f).apply(a).
        Function<Order, Receipt> viaBind =
                bindFirst(direct, v1);

        check(viaBind.apply(orders.get(0)).equals(
                priceV1.apply(orders.get(0))
        ), "bindFirst matches on test input");

        System.out.println(
                "PASS: currying, uncurrying, partial application"
        );
        System.out.println(v1Receipts);
        // [Receipt[orderId=A, totalCents=7000, ruleRevision=v1],
        //  Receipt[orderId=B, totalCents=10000, ruleRevision=v1]]
    }
}
~~~

### Why Is This Example Meaningful?

| Component | Responsibility | Important property |
| --- | --- | --- |
| `FeeSchedule` | Holds fee policy + revision | Immutable value object after validation |
| `Order` | Invoice data | Immutable value object |
| `price(schedule,order)` | Pricing rule | Pure in non-overflowing domain |
| `curry(direct)` | Reshapes interface | Does not alter pricing rule |
| `curried.apply(v1)` | Creates specialized function | Closure captures v1 |
| `orders.stream().map(priceV1)` | Applies same rule across orders | Composes with single-parameter API |
| `uncurry(curried)` | Restores two-parameter interface | Compare results, not object identity |

`price` uses `Math.addExact`: if the sum exceeds `long` range, it throws `ArithmeticException`. This is a business precondition/error policy to be specified, **not a flaw caused by currying**. Real payment apps may need typed monetary amounts, currencies, rounding, and appropriate arithmetic policies.

### Why Not Store a Global Policy Inside `price`?

If `price` reads `Config.currentSchedule()`, the same Order could yield different results over time. By accepting `FeeSchedule` explicitly, we can build `priceV1` and `priceV2` to verify exact revisions. Currying **encapsulates an input value** without making it a global variable.

## 22. Testing `curry`/`uncurry` Laws by Value

There are two main laws:

\[
\operatorname{uncurry}(\operatorname{curry}(f))(a,b)
=f(a,b).
\]

And for `g:A -> (B -> R)`:

\[
\operatorname{curry}(\operatorname{uncurry}(g))(a)(b)
=g(a)(b).
\]

Because Java lambdas lack mathematical equality, tests must **invoke both sides on test data**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> Math.subtractExact(a, b);

Function<Integer, Function<Integer, Integer>> curried =
        a -> b -> Math.subtractExact(a, b);

for (int a = -20; a <= 20; a++) {
    for (int b = -20; b <= 20; b++) {
        int direct = subtract.apply(a, b);

        int roundTrip1 =
                CurryingWorkshopDemo
                        .uncurry(CurryingWorkshopDemo
                                .curry(subtract))
                        .apply(a, b);

        int roundTrip2 =
                CurryingWorkshopDemo
                        .curry(CurryingWorkshopDemo
                                .uncurry(curried))
                        .apply(a)
                        .apply(b);

        if (direct != roundTrip1 || direct != roundTrip2) {
            throw new AssertionError(
                    "Round-trip mismatch for a=" + a
                            + ", b=" + b
            );
        }
    }
}
~~~

Above, `subtract` and `curried` intentionally share the **same formula**; thus all three values can be compared directly. If `g` were a different function, `curry(uncurry(g))` must be compared **against `g(a)(b)`**, not necessarily against `subtract`.

Running a finite sample catches bugs, yet **does not prove all inputs**. In module practice labs, jqwik can generate bounded `a`/`b`, or custom generators for value objects like `Order` and `FeeSchedule`.

## 23. Testing Order With a Non-Commutative Operation

If only testing addition, reversing `a` and `b` still gives the same answer. Test at least one **non-commutative** operation:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
        (left, right) -> left - right;

var curried = CurryingWorkshopDemo.curry(subtract);

int actual = curried.apply(10).apply(3);

if (actual != 7) {
    throw new AssertionError(
            "Curry argument order was reversed"
    );
}
~~~

Similarly, string concatenation `prefix+content` or path construction `host+"/"+resource` catches swapped arguments. Name stages clearly during code reviews when parameters share the same type.

## 24. Testing Execution Timing and Validation

A test can verify that the original `BiFunction` **has not been called when only the first parameter is passed**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiFunction;

AtomicInteger invoked = new AtomicInteger();

BiFunction<Integer, Integer, Integer> operation =
        (a, b) -> {
            invoked.incrementAndGet();
            return a + b;
        };

var curried = CurryingWorkshopDemo.curry(operation);

var waitingForB = curried.apply(10);

if (invoked.get() != 0) {
    throw new AssertionError(
            "Operation ran before receiving b");
}

int result = waitingForB.apply(5);

if (result != 15 || invoked.get() != 1) {
    throw new AssertionError(
            "Operation must run exactly once");
}
~~~

**This tests how the adapter uses the callback**, intentionally using `AtomicInteger` as an observation fixture. It is not a purity test of a business function.

If `curry` itself is designed as a side-effect-free utility, a side-effecting callback in a test checks **invocation timing**, without turning side effects into the default contract for all curried functions.

## 25. Typed Errors and Result: Currying Does Not Handle Failures Automatically

A computation can receive invalid inputs and return an **error as a value**:

~~~java
sealed interface Result<T>
        permits Ok, Err {}

record Ok<T>(T value)
        implements Result<T> {}

record Err<T>(String message)
        implements Result<T> {}
~~~

Example integer division checking zero:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Result<Integer>> divide =
        (numerator, denominator) -> {
            if (denominator == 0) {
                return new Err<>("Cannot divide by 0");
            }
            return new Ok<>(numerator / denominator);
        };

Function<Integer, Function<Integer, Result<Integer>>> curried =
        CurryingWorkshopDemo.curry(divide);

var divideTen = curried.apply(10);

System.out.println(divideTen.apply(2)); // Ok[value=5]
System.out.println(divideTen.apply(0)); // Err[message=...]
~~~

Currying only changes the type from `(A,B)->Result<R>` to `A->(B->Result<R>)`. It **does not turn Result into another calculation**, does not accumulate errors, and does not replace `flatMap` when chaining fallible steps.

In real business code, use typed error codes/fields/sources instead of generic messages if users or operations must identify root causes. When computations involve multiple dependent steps, handle `Result` appropriately; do not blindly `get` the success branch.

## 26. Null, Generics, and Exceptions Need Explicit Contracts

`Function<A,B>` and `BiFunction<A,B,R>` **do not automatically guarantee non-null parameters**. With:

~~~java
Function<String, Function<String, String>> combine =
        prefix -> content -> prefix + content;
~~~

Java string concatenation can convert `null` into the string `"null"`, which is rarely the intended contract. Better to **validate at appropriate boundaries**:

~~~java
import java.util.Objects;
import java.util.function.Function;

Function<String, Function<String, String>> safePrefix =
        prefix -> {
            Objects.requireNonNull(prefix, "prefix");

            return content -> {
                Objects.requireNonNull(content, "content");
                return prefix + content;
            };
        };
~~~

`safePrefix.apply(null)` fails immediately during configuration; `safePrefix.apply("A").apply(null)` fails when processing content.

### Checked Exceptions

`Function.apply` and `BiFunction.apply` declare no checked exceptions, so lambdas used directly must handle checked exceptions according to the interface or convert them into Result/appropriate exceptions:

~~~java
// Invalid if readFile throws IOException uncaught:
// Function<Path, String> read = Files::readString;
~~~

Do not assume `curry` bypasses SAM signature limits. To compose file reads, use a `ThrowingFunction`/`Result` adapter with a clear contract or keep I/O in the outer shell.

### Type Inference and Primitives

For method references with complex generics, the compiler may need a **target type**:

~~~java
BiFunction<Integer, Integer, Integer> add =
        Math::addExact;

Function<Integer, Function<Integer, Integer>> curried =
        CurryingWorkshopDemo.curry(add);
~~~

`Function<Integer,...>` uses boxed `Integer`, which can incur boxing/unboxing. When throughput is very high and primitive integers dominate, specialized interfaces like `IntBinaryOperator` and `IntUnaryOperator` can fit better, even though Java lacks built-in primitive currying.

## 27. Currying `BiPredicate`: Configuring Filters

Not every multi-input function returns a computed value object. `BiPredicate<A,B>` is a two-parameter function returning `boolean`, fitting a parameterized rule:

~~~java
import java.util.Objects;
import java.util.function.BiPredicate;
import java.util.function.Function;
import java.util.function.Predicate;

static <A, B> Function<A, Predicate<B>> curryPredicate(
        BiPredicate<? super A, ? super B> rule
) {
    Objects.requireNonNull(rule, "rule");
    return a -> b -> rule.test(a, b);
}
~~~

Application:

~~~java
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Predicate;

record Limit(long minimumCents) {}
record Invoice(String id, long totalCents) {}

BiPredicate<Limit, Invoice> eligible =
        (limit, invoice) ->
                invoice.totalCents() >= limit.minimumCents();

Predicate<Invoice> selected =
        curryPredicate(eligible)
                .apply(new Limit(10_000L));

List<Invoice> result = List.of(
        new Invoice("A", 5_000L),
        new Invoice("B", 12_000L),
        new Invoice("C", 20_000L)
).stream()
        .filter(selected)
        .toList();

System.out.println(result);
// [Invoice[id=B, totalCents=12000],
//  Invoice[id=C, totalCents=20000]]
~~~

Here `BiPredicate<Limit,Invoice>` represents the **general rule**, whereas `Predicate<Invoice>` is the **configured rule**. If limit is an immutable record, the callback can safely retain it by value.

### No Need to Curry Every `BiPredicate` in the System

If a rule is called only once, `invoice -> eligible.test(limit,invoice)` can be easier to read. Currying is especially valuable when filters are **repeatedly configured, composed, or passed through multiple API layers**.

## 28. Primitive Specialization to Reduce Boxing

`Function<Integer,Function<Integer,Integer>>` represents `int` via `Integer`. On hot paths executing huge numbers of calculations, boxing/unboxing can add overhead. Java provides primitive functional interfaces:

~~~java
import java.util.Objects;
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.IntUnaryOperator;

static IntFunction<IntUnaryOperator> curryInt(
        IntBinaryOperator operation
) {
    Objects.requireNonNull(operation, "operation");

    return a -> b -> operation.applyAsInt(a, b);
}
~~~

~~~java
IntBinaryOperator subtract =
        Math::subtractExact;

IntFunction<IntUnaryOperator> curried =
        curryInt(subtract);

IntUnaryOperator subtractFromTen =
        curried.apply(10);

System.out.println(
        subtractFromTen.applyAsInt(3)
); // 7
~~~

This is still currying in the exact same sense:

~~~text
(int, int) -> int
     |
     v
int -> (int -> int)
~~~

**Do not conclude primitive specialization is always faster** across every workload. The JIT can inline or eliminate allocations for some lambdas, while actual bottlenecks may lie in I/O, parsing, GC, or data structures. When performance matters, benchmark with appropriate tools (such as JMH) and representative data after verifying correctness.

## 29. Currying With `Option`/`Result` and Contextual Composition

A function returning `Optional<R>` can still be curried:

~~~java
import java.util.Optional;
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, Optional<String>> lookup =
        (namespace, key) -> {
            if (namespace.isBlank() || key.isBlank()) {
                return Optional.empty();
            }
            return Optional.of(namespace + ":" + key);
        };

Function<String, Function<String, Optional<String>>> curried =
        curry(lookup);

Function<String, Optional<String>> withinOrders =
        curried.apply("orders");

System.out.println(withinOrders.apply("A-12"));
// Optional[orders:A-12]
~~~

Here `Optional` describes a **potentially absent result**, while currying describes **how inputs are supplied per stage**. The two properties are orthogonal.

If failures need reasons, `Result<T,E>` fits better than `Optional.empty()`. Similarly, with `CompletableFuture<R>`, a curried function can return a Future at the final stage; it **does not replace `thenCompose` or completion rules**.

In contextual composition (Functor, Applicative, Monad), note that a **curried function** can serve as a **`Function` value inside a context**. Yet combining arguments that are themselves wrapped in contexts still requires the context's own operators, not merely manual `apply` calls.

## 30. Memoization at the First Stage: Benefits and Risks

A natural desire is caching the inner function to avoid recreating it:

~~~text
curry(f)(policy1) -> Function<Order,Receipt>
curry(f)(policy1) -> reuse old Function<Order,Receipt> ?
~~~

If `policy1` is an immutable value object and `f` is pure, caching a specialized function per policy can make sense. Yet distinguish:

1. **Caching the closure**: storing the policy-bound `Order -> Receipt` object.
2. **Caching results**: storing `Receipt` keyed by both policy and Order.

The two caches have **different keys and semantics**.

For example, caching results solely by `orderId` while omitting `policyRevision` or other affecting attributes can cause a new policy to reuse stale results. Caching a callback by a **mutable policy object** lets the callback observe mutated state, making the cache betray the name “fixed policy”.

### Do Not Accidentally Keep Large Objects Alive Forever

A closure retains the policy object, which may reference more data than needed. Putting closures into a global cache extends these reference lifetimes. You can:

- Use a small `FeeSchedule` snapshot instead of an entire repository/service.
- Bound cache size, TTL, and eviction policy.
- Avoid capturing requests containing tokens or sensitive data if only a version code is needed.
- Never assume “callback hasn't been called” means captured objects are garbage-collected.

**Currying enables retaining an inner function**; it does not implement memoization, memory management, or valid cache invalidation on its own.

## 31. Design Trade-Offs: When Does Currying Make Code More Readable?

| Situation | Currying often helps | When to consider alternatives |
| --- | --- | --- |
| Processing many records under one config | Bind config then pass `Function<Item,R>` | Single call, direct lambda is clearer |
| Building filters from policy | `Policy -> Predicate<Item>` | Policy has many variants, make a class |
| Building formatters | Bind locale/template then map data | Formatting has hidden I/O/state to isolate |
| 2–3 parameter functions | Type signatures stay readable | 5–7 nested generic levels hard to track |
| Needing callback reuse | Store bound function | Callback retains live/large resources |
| Writing functional library APIs | Supports stage-by-stage invocation | Public OOP API familiar with `BiFunction` |
| Config needs early validation | Validate in first stage | Error timing across stages becomes unclear |
| Hot-path optimization | Consider primitive interfaces | Without benchmarks, boxing/closures are unpredictable |

Another option: use a config record and a clearly named method:

~~~java
record FormatOptions(
        String prefix,
        String suffix
) {}

static String format(
        FormatOptions options,
        String value
) {
    return options.prefix() + value + options.suffix();
}
~~~

Then if a callback is needed:

~~~java
FormatOptions options =
        new FormatOptions("[", "]");

Function<String, String> bracketed =
        value -> format(options, value);
~~~

**The value of currying lies in composition and passing behavior**, not forcing every method into a long `apply` chain.

## 32. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Currying means composing f and g.” | Currying changes function shape; composition feeds output into input. |
| “Currying means an argument is already supplied.” | Currying creates staged functions; partial application actually fixes arguments. |
| “`Function<Pair<A,B>,R>` is identical to curried form.” | Both carry input info, yet have different types and call styles. |
| “A curried function only needs one input for the whole calculation.” | Each stage takes one, yet the whole chain still needs all inputs. |
| “`BiFunction.apply(a)` returns a Function.” | `BiFunction.apply` requires both a and b. |
| “Currying swaps argument order arbitrarily.” | Standard adapters keep order a then b; swapping is a different operation. |
| “Currying makes f pure.” | Side effects, state, and I/O of f still run when f executes. |
| “Currying automatically makes Java lazy.” | Java still evaluates argument expressions before calling `apply`. |
| “The first stage always runs f's validation.” | A simple curry utility only wraps f; f's validation runs at the final stage. |
| “Capturing an object means deep-copying.” | Closures can hold references to the same mutable object. |
| “Two lambdas are equal if they return the same result in one test.” | Java function objects have no general value equality. |
| “`uncurry(curry(f)) == f` must hold under `==`.” | The law is result equivalence, not object identity. |
| “Currying handles checked exceptions automatically.” | `Function`/`BiFunction` signatures still declare no checked exceptions. |
| “Currying is memoization.” | No; holding a callback does not cache outputs. |
| “Calling `andThen` on the outer Function transforms the final result.” | The outer Function returns a Function; `andThen` operates on that stage. |
| “Currying every function makes code more FP.” | Can harm API readability without a specific composition goal. |
| “Primitive Function boxing is never noticeable.” | Measure under real workload; primitive interfaces exist if needed. |
| “Partial application on mutable policy always fixes the policy.” | It fixes the reference; mutable data inside can still change. |
| “Testing addition passing is enough for order.” | Use non-commutative operations to catch swapped a/b. |
| “Currying replaces error/async handling.” | Result, Optional, and Future still keep their own contracts. |

## 33. Checklist When Designing APIs With Currying

1. **What inputs does the original function take?** Are order and meaning of each parameter clear?
2. **Is there a goal to build single-parameter callbacks?** If not, currying may be unnecessary.
3. **Which arguments are stable to bind upfront?** Policy, locale, unit, or config?
4. **Which arguments arrive later in a pipeline?** Order, item, event, or request?
5. **Are stage types readable?** Use aliases/records/interfaces if generics nest too deeply.
6. **Is uncurrying needed at legacy boundaries?** Adapters should preserve argument order.
7. **How pure is the original function?** Does it invoke I/O, clock, random, or mutate state?
8. **Does the closure retain mutable objects or a large `this`?** Is a snapshot needed?
9. **When should validation occur?** Config at stage one, item data at later stages?
10. **Are there checked exceptions or Results?** Currying does not solve errors automatically.
11. **Is there laziness or async execution?** Callbacks may run long after creation.
12. **Are synchronization/transactions needed?** Live policies and state changing between stages?
13. **Should round-trip laws be tested?** Compare results over a representative domain.
14. **Are order tests using non-commutative operations?** Avoid only adding two numbers.
15. **Is performance a real concern?** Benchmark before optimizing allocations/boxing.
16. **Should callbacks be cached?** Define keys, lifetimes, and memory retention.
17. **Do API users understand which stage is returned?** Examples and method names must be clear.
18. **Is a simpler solution available?** Direct lambdas or config records are sometimes better.

## 34. Practice Exercises

**Exercise 1 — Reading types.** Explain in words the type `Function<String,Function<Integer,Boolean>>`. After calling `apply("A")`, what type is the result?

**Exercise 2 — Writing curry.** Convert `BiFunction<Integer,Integer,Integer>` for addition into curried form both via lambda and via the `curry` utility.

**Exercise 3 — Partial application.** From `add(a,b)`, create `addSeven` taking only b. Distinguish the curry operation from partial application.

**Exercise 4 — Order.** Curry `subtract(a,b)=a-b`, then compute `subtract(10)(3)` and `subtract(3)(10)`. Why is addition insufficient to check order?

**Exercise 5 — Uncurry.** Write a function converting `Function<A,Function<B,R>>` back to `BiFunction<A,B,R>`; explain where the calls occur.

**Exercise 6 — Round-trip law.** With `f(a,b)=a*10+b`, check `uncurry(curry(f))(a,b)==f(a,b)` on representative pairs of numbers.

**Exercise 7 — Curried round-trip.** Given `g(a)(b)=a-b`, check `curry(uncurry(g))(a)(b)==g(a)(b)`.

**Exercise 8 — Three inputs.** Write `TriFunction<String,String,String,String>` constructing a path and curry it into three nested `Function`s.

**Exercise 9 — `bindSecond` behavior.** Create `subtractTen(a)=a-10` by fixing the second argument. Why does it differ from `subtractFromTen(b)=10-b`?

**Exercise 10 — Composition.** From a curried fee-adding function, extract the callback `amount -> amount+fee` and `andThen` it with a string formatter.

**Exercise 11 — Stream.** Compute post-fee amounts for a list of Orders using `Stream.map`. Use one immutable `FeeSchedule` for the whole list.

**Exercise 12 — Predicate.** Convert `BiPredicate<Limit,Invoice>` into `Limit -> Predicate<Invoice>` and use it to filter a list.

**Exercise 13 — Mutable closure.** Curry a `List<String>,String -> boolean` function, then add an element to the source List. Explain the behavior and how to snapshot.

**Exercise 14 — Eager vs. deferred.** Evaluate `add.apply(expensiveInput())`. Does `expensiveInput()` run before or after `apply(b)`? Rewrite using Supplier if deferral is desired.

**Exercise 15 — Validation.** Write `divideBy(numerator)` so non-negative numerator is checked at stage one and non-zero denominator at the final stage.

**Exercise 16 — Side effects.** A `BiFunction` increments an `AtomicInteger` when called. After `var stage = curry(f).apply(a)`, has the counter incremented? What about after `stage.apply(b)`?

**Exercise 17 — Result.** Curry `divide(numerator,denominator) -> Result<Integer>`, with a division-by-zero error. Why does currying not eliminate the error branch?

**Exercise 18 — Checked exceptions.** Why can't `Files::readString` be assigned directly to `Function<Path,String>` without handling checked IOException? Does currying change SAM signatures?

**Exercise 19 — Performance.** Compare `Function<Integer,Function<Integer,Integer>>` with `IntFunction<IntUnaryOperator>`. When should primitive specialization be considered?

**Exercise 20 — API design.** A system has a `PricePolicy` with 8 fields and processes many Orders. Choose among an 8-level `apply` chain, a policy record + once-curried `BiFunction`, or a regular method. State trade-offs.

**Exercise 21 — Late-running callbacks.** A mutable policy is read at the final stage after a 1-hour scheduler delay. Why can the result differ from the intended “policy at job creation time”? Propose snapshots/versions.

**Exercise 22 — Regression.** Write tests distinguishing `curry(subtract)(10)(3)=7` from a buggy adapter swapping order to -7; also test `curry/uncurry` by value.

### Reference Hints

1. Takes a String, returns a Function taking Integer and returning Boolean.
2. `a -> b -> a+b` or `curry((a,b)->a+b)` with clear target type.
3. `Function<Integer,Integer> addSeven = curry(add).apply(7)`; currying creates the chained form, `apply` fixes a.
4. 7 and -7; addition is commutative so it easily hides ordering bugs.
5. `(a,b)->g.apply(a).apply(b)`; first stage of g runs on each BiFunction call.
6. Compare results across chosen pairs, not lambda identity.
7. Compare `g.apply(a).apply(b)` with the two-way adapter on samples.
8. `a -> b -> c -> a+"/"+b+"/"+c`, each stage capturing prior values.
9. `a -> subtract.apply(a,10)` differs from `b -> subtract.apply(10,b)`.
10. After binding fee, `.andThen(value -> value+" cents")`.
11. `Function<Order,Long> fn=curry(total).apply(schedule)` then `orders.stream().map(fn)`.
12. `a -> b -> rule.test(a,b)`, supply Limit once then `filter`.
13. Captures List reference, not a snapshot; use `List.copyOf` at stage one to preserve structure.
14. `expensiveInput()` runs before `apply(a)`; Supplier defers until `get()`.
15. Check numerator at stage one, denominator at final stage, returning typed Result/error or throwing per contract.
16. Counter has not incremented after stage one of the standard adapter; increments when the final stage runs.
17. Final result still has both Ok and Err; handle Result separately.
18. `Function.apply` declares no checked IOException; needs an adapter or error model.
19. Primitives avoid some boxing, yet benchmark instead of guessing.
20. Policy record keeps invariants/naming; curry two params for `map` when helpful, no need for eight layers.
21. Immutable snapshot + revision and defined retry/commit semantics.
22. Use non-commutative operations, compare matching values, and keep regression tests locked in.

## 35. Summary: Currying Reshapes Functions for Easier Composition

~~~text
Original two-input function:
      f : (A, B) -> R
             |
             | curry
             v
      A -> (B -> R)
          |
  supply a / bind
          |
          v
        B -> R
          |
  composition / map / filter...
          |
          v
        R (when b arrives)
~~~

Currying turns a multi-input function into a **chain of single-input functions**, letting us **supply configuration upfront** and carry the remaining function to APIs expecting a single-parameter callback. Its inverse `uncurry` bridges back to APIs expecting `BiFunction`. In a model of total pure functions, both forms are **behaviorally equivalent**, without necessarily sharing Java object identity.

**Remember:** Currying **differs from partial application** (fixing arguments) and **differs from composition** (connecting one function's output into another), even though all three combine naturally. Closures retain received arguments, yet do not automatically deep-copy mutable objects. Java still evaluates argument expressions before calls, exceptions/side effects can happen at different stages, and transforming function types does not make computations pure. Choose parameter order based on **what is stable and what arrives later**, verify laws by **result values**, and avoid harming readability just to turn every call into an `apply` chain.
