# Referential transparency and expression substitution

In functional programming, one of the most important mental checks is to ask:

> **Can I replace an expression with the value it denotes, or vice versa, without changing the observable behavior of the program?**

If yes, within the defined context and observation criteria, the expression is **referentially transparent** (abbreviated **RT**). This property is the foundation of **substitution reasoning**, **equational reasoning**, function composition, problem decomposition, code refactoring, memoization, and many optimizations.

Example with a side-effect-free function:

```java
static int square(int x) {
    return x * x;
}

int total = square(3) + square(3);
```

Because `square(3)` always denotes the value `9` under the stated assumptions, we can reason:

```text
square(3) + square(3)
    = 9 + square(3)
    = 9 + 9
    = 18
```

The key point is not some mantra that "pure functions are always faster", but that **each transformation step preserves observable meaning**.

Conversely:

```java
static int next() {
    return ++counter; // counter: shared state, illustrative example.
}
```

With `counter` initially `0`, the expression `next() + next()` increments the variable twice and produces `3` under left-to-right sequential execution (`1 + 2`). We cannot replace both calls with the same number `1` while preserving behavior. That is a classic example of **state dependence and side effects breaking substitution**.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. It uses Java 8+ as the primary example language while presenting a general model suitable for functional programming: **pure functions, immutable data, higher-order functions, composition, lazy evaluation, recursion, Functor/Monad**, and especially **how to reason about side effects**.

**Scope and caveat:** Many RT definitions are stated in a pure language model where values and observable behavior are cleanly defined. Java has exceptions, reference identity, floating-point numbers, threads, and resources; therefore, an equational transformation that holds mathematically is **not enough** to conclude it is always valid in every Java context. This lesson will continually state assumptions to avoid equating mathematical truth with real program equivalence.

## Learning objectives

After this lesson, learners will be able to:

1. Interpret **referential transparency** via substituting an expression with an equivalent value/result in appropriate contexts.
2. Distinguish **pure function**, **determinism**, **immutability**, **absence of visible side effects**, and **RT**.
3. Apply **equational reasoning** to prove or refactor a computation without executing the program at every step.
4. Identify causes that break substitution: mutable state, I/O, time, randomness, reference identity, exceptions, and re-evaluation.
5. Distinguish **substituting by value** from **re-evaluating** an expression, especially with lazy/eager evaluation.
6. Understand that **observable equivalence** differs from `==` on references or comparing only part of a result.
7. Explain the safety preconditions of **common-subexpression elimination**, memoization, caching, and parallelism.
8. Design APIs that push effects to boundaries using **explicit input passing**, immutable value objects, and result types.
9. Test purity/RT using repeated calls, input snapshots, law checks, and non-mutation checks.
10. Recognize practical limits of expression substitution in Java such as overflow, floating-point, `null`, object identity, exceptions, and concurrency.

## 1. Core definition: substituting without changing meaning

A common phrasing:

> An expression is **referentially transparent** if it can be replaced with the value it denotes without **changing the observable behavior** of the program.

Symbolically, if an expression `e` evaluates to value `v` in the domain under consideration, then:

\[
e \simeq v
\]

and in **valid contexts** `C[ ]` that can contain that expression:

\[
C[e] \simeq C[v]
\]

The symbol `\simeq` denotes **observational equivalence**, not necessarily that two objects share the same memory identity.

Example:

```java
static int add(int a, int b) {
    return a + b;
}

int price = add(40, 2);
```

If the addition domain is valid and there are no external effects:

```text
add(40, 2)   ≃ 42

2 * add(40, 2)  ≃ 2 * 42
```

**Important condition:** the meanings of `e`, `v`, and `C` must be evaluated under **the same language model and the same input conditions**. If changing evaluation order introduces a new exception, alters I/O counts, or changes observable identity, it cannot be called equivalent.

### Do not confuse referential transparency with "references in Java"

The word *referential* in RT **does not mean** "talking about pointers or object references". It refers to the fact that **an expression can be replaced by what it refers to (its meaning)**. In Java, conversely, `==` on object references tests identity, not a general criterion for RT.

## 2. Why is RT more than a coding trick?

If a computation can be replaced with its result, we can:

- **Reason locally:** understand `calculateSubtotal(input)` from inputs and rules without spinning up a database.
- **Compose:** place one computation inside another.
- **Refactor:** extract an expression into a small function or inline it back while keeping semantics intact.
- **Memoize:** compute once and reuse the result when domain and policy permit.
- **Optimize:** eliminate common subexpressions, split steps, and parallelize independently within valid bounds.
- **Test:** use `input → output` tables, check algebraic laws, and compare different ways of transforming the same data.
- **Explain:** prove formulas/properties without simulating every statement and every mutable variable.

RT **does not automatically prove** that a computation meets business requirements. A pure function can still compute the wrong formula:

```java
static long discount(long cents) {
    return cents * 2; // Pure, yet may violate policy.
}
```

Purity makes **calculation bugs isolated and reproducible**; it does not replace specifications and business tests.

## 3. Two contrasting examples: pure function and stateful function

Pure example on an appropriate numeric domain:

```java
static int triple(int n) {
    return n * 3;
}

int a = triple(5); // 15
int b = triple(5); // 15
```

Both calls can be understood via the same result `15`, because the function uses only `n`.

Stateful example:

```java
final class TicketGenerator {
    private int current = 0;

    int next() {
        current++;
        return current;
    }
}

TicketGenerator generator = new TicketGenerator();

int a = generator.next(); // 1
int b = generator.next(); // 2
```

Identical call syntax, yet output depends on **call history**. Besides returning a number, `next()` mutates the `current` field.

| Property | `triple(5)` | `generator.next()` |
| --- | --- | --- |
| Output depends on explicit arguments? | Yes | Not sufficient |
| Do two calls always yield the same result? | Yes, in the same domain | No |
| Mutates state outside the computation? | No | Yes |
| Can every call be replaced with the same value? | Yes in suitable contexts | No |
| Easy to cache without changing semantics? | Usually yes | No, if increasing IDs are required |

If we want an **explicit state transition**, we can turn history into an input:

```java
static int nextValue(int current) {
    return current + 1;
}

int first = nextValue(0);  // 1
int second = nextValue(1); // 2
```

`nextValue` is functional in nature, yet **who stores and updates the actual state** remains a separate responsibility at the system boundary.

## 4. How are RT and pure functions related?

A *pure function* is usually described by two properties:

1. **Output is determined by explicit inputs**, with fixed environment/domain assumptions; no hidden dependencies on mutable state, time, randomness, or I/O.
2. **No observable side effects** such as mutating external data, printing output, writing files, making network calls, or updating a database.

When these conditions hold in a consistent computation model, **function calls can be reasoned about via substitution** and are a primary source of RT.

Do not invert this into syntactic rules:

- `static` does not guarantee purity.
- `final` does not guarantee deep object immutability.
- `record` does not automatically make nested elements immutable.
- Lambda/`Function<T,R>` does not guarantee a pure callback.
- An instance method on an immutable value object can still be pure.
- A pure function may throw errors for invalid inputs; state **the domain over which substitution is considered**.

Example of an instance method with functional behavior:

```java
final class Money {
    private final long cents;

    Money(long cents) {
        this.cents = cents;
    }

    long cents() {
        return cents;
    }

    Money add(Money other) {
        return new Money(
            Math.addExact(cents, other.cents)
        );
    }
}
```

When `Money` is used as a value, `add` does not mutate the original object. However, when clients **observe reference identity** of the new object (using `==`), the equivalence question must be stated more carefully; this lesson clarifies that below.

## 5. Determinism is not enough for purity

A function can always return the same value yet still **not be referentially transparent** if it causes side effects:

```java
static int answer() {
    System.out.println("Computing the answer");
    return 42;
}
```

Every call to `answer()` returns `42`. Yet:

```java
int x = answer() + answer();
```

prints the message **twice**. Replacing both calls with `42 + 42` eliminates two output lines.

```text
Numeric value:
  answer() + answer() = 84

Observable behavior:
  2 console prints.

Replaced with:
  42 + 42 = 84

Observable behavior:
  No console prints.
```

The two programs have the same **return value** yet **are not equivalent in I/O**.

Therefore:

\[
\text{same numeric result} \not\Rightarrow \text{RT}
\]

If an observer cares only about the number and intentionally ignores the console, the two programs may be equivalent under a narrow observation. Yet in ordinary software design, **logs, I/O, state changes, and errors** can be part of the behavior that must be preserved.

## 6. No data writes can still hide dependencies

A computation that only **reads** external state may write nothing yet still fail to produce stable results from its inputs.

### Time

```java
static long nowMillis() {
    return System.currentTimeMillis();
}
```

Two calls can return different numbers.

### Randomness

```java
static double sample() {
    return Math.random();
}
```

The result is not determined by explicit parameters.

### Mutable configuration

```java
static long calculate(long amount) {
    return amount * currentMultiplier; // mutable field outside the function.
}
```

For the same `amount`, `currentMultiplier` can change.

### Reading infrastructure state

```java
static long currentBalance(String accountId) {
    return database.readBalance(accountId);
}
```

This is pseudocode: `database` is an assumed infrastructure dependency. The balance can differ between two calls even with the same `accountId`.

**Common solution:** separate **reading the world** into an effectful action, then pass the retrieved result into a pure function:

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

The caller obtains `now` via a `Clock` or time source at the boundary; the decision `expired(deadline, now)` itself can be reasoned about from explicit inputs.

## 7. From execution history to input data

An imperative program may carry hidden state:

```java
final class Counter {
    private int value;

    int increment() {
        value++;
        return value;
    }
}
```

To reason by substitution, we represent **before/after state** as data:

```java
final class Step {
    final int output;
    final int nextState;

    Step(int output, int nextState) {
        this.output = output;
        this.nextState = nextState;
    }
}

static Step increment(int state) {
    int next = Math.addExact(state, 1);
    return new Step(next, next);
}
```

Then:

```text
increment(0) -> (output = 1, state = 1)
increment(1) -> (output = 2, state = 2)
```

The function does not mutate a `Counter`; the new state is **returned as a value**.

Distinguish two concepts:

- **Pure state transition:** `S -> (A, S)`, describing the output and new state.
- **Effectful state storage:** where actual state is persisted in a database, session, or owned mutable object.

This is a stepping stone toward the *State Monad*: state-changing effects can be **modeled as computations that take and return state**, allowing transitions to be composed by laws instead of hiding everything in mutation.

## 8. Substitution is not mere text replacement

In lambda calculus and functional models, *substitution* is a rule-governed operation respecting **free variables, scope, and variable binding**. One must not mechanically replace text in a way that alters where a variable is bound.

Mathematical example:

\[
(\lambda x.\ x+1)(4) \longrightarrow 4+1 \longrightarrow 5
\]

This is *beta reduction* — replacing parameter `x` with argument `4` in the function body when substitution is valid.

However, with colliding variable names, **variable capture** must be avoided. Consider:

\[
(\lambda x.\ \lambda y.\ x+y)(y)
\]

If substituted mechanically, one might wrongly write `λy. y+y`, causing `y`—which was **free** in the argument—to be **captured** by the inner *lambda*.

Correct substitution must rename the bound variable first (*alpha conversion*):

\[
\lambda z.\ y+z
\]

where `z` is a fresh non-colliding name. Two lambda expressions differing only in bound variable names can be **alpha-equivalent**.

In Java, the compiler manages scopes and capture rules, yet when refactoring manually or writing macros/code generation, thinking in terms of **capture-avoiding substitution** remains essential.

## 9. Step-by-step equational reasoning example

Given a pricing formula over a valid `long` domain:

```java
static long subtotal(long unitPrice, int quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}

static long delivery(long subtotal) {
    return subtotal >= 100_000L ? 0L : 15_000L;
}

static long grandTotal(long price, int quantity) {
    long sub = subtotal(price, quantity);
    return Math.addExact(sub, delivery(sub));
}
```

With `price = 20_000`, `quantity = 3`:

```text
grandTotal(20_000, 3)

= let sub = subtotal(20_000, 3)
  in sub + delivery(sub)

= let sub = 60_000
  in sub + delivery(sub)

= 60_000 + delivery(60_000)

= 60_000 + 15_000

= 75_000
```

Each step can be justified **locally**, without tracking a database or global variables.

If `delivery` is changed to:

```java
static long delivery(long subtotal) {
    return remoteShippingApi.quote(subtotal);
}
```

`remoteShippingApi` is an assumed dependency; the new operation involves I/O and may depend on time or service state. Even though the signature remains `long -> long`, **pure substitution reasoning is no longer valid by default**.

### An arithmetic limitation

Transformations such as:

\[
(a+b)+c = a+(b+c)
\]

hold for mathematical integers, yet in Java one must consider data types and error policies. With wraparound `int` addition per Java rules, expressions containing only pure `int` additions remain associative under **arithmetic modulo \(2^{32}\)**; whereas using `Math.addExact` can cause **different groupings of additions to throw exceptions at different steps**.

Do not blindly import every algebraic law of unbounded integers into Java while ignoring domains, overflow, or error observations.

## 10. Distinguishing substitution from re-evaluation

Consider:

```java
int v = square(3);
int total = v + v;
```

If `square(3)` is pure and cheap, we can reason about the value `9`. Yet operationally, replacing a binding with the expression:

```java
int total = square(3) + square(3);
```

can increase **the number of evaluations** from one to two. Both forms can still yield **the same functional result** if the computation is pure and no exceptions or resource limits create a difference in the observation model.

In real programs, **runtime, allocations, OOM, or deadlines** may also be observed. Therefore, when applying an optimization, state clearly **at what level semantic equivalence is being preserved**, rather than assuming evaluation count never matters.

### With effects, the difference is not just performance

```java
int v = next();
int total = v + v;
```

is not equivalent to:

```java
int total = next() + next();
```

The first calls `next()` **once**, the second calls it **twice**. If `next()` updates state, the difference affects both the result and the final state.

**Conclusion:** substitution works best when expressions are **pure, stable, and have clear evaluation domains**, whereas **evaluating once vs. multiple times** must be handled separately when effects or resource constraints are involved.

## 11. Evaluation order: pure functions do not make Java a lazy language

Java normally evaluates method arguments **before calling the method**.

```java
static int expensive() {
    System.out.println("expensive ran");
    return 10;
}

static int chooseFirst(int first, int second) {
    return first;
}

int result = chooseFirst(1, expensive());
// expensive still runs, even though chooseFirst ignores the second parameter.
```

That differs from an API accepting `Supplier<Integer>`:

```java
static int chooseFirst(
    int first,
    java.util.function.Supplier<Integer> second
) {
    return first;
}

int result = chooseFirst(1, () -> expensive());
// The supplier body does not run unless someone calls get().
```

Here `expensive` has an effect so we can observe the difference in evaluation timing.

When applying substitution reasoning in a **strict/eager** language like Java, one must not arbitrarily eliminate evaluation of an argument that has effects or can throw exceptions. A rewrite valid at the mathematical result level may not preserve I/O or exceptions at the Java level.

## 12. Observation context and what "equivalence" means

Suppose two expressions return the same number:

```java
int a = 20 + 22;
int b = calculate();
```

If `calculate()` both returns `42` and writes to a database, the two expressions are **not equivalent** when the database is considered.

Observations can include:

| Observation kind | Examples |
| --- | --- |
| Return value | `42`, `Some(42)`, `Result.ok(...)` |
| Exceptions or errors | Exception type, occurrence, failure timing |
| Accessible mutation | Object fields, passed-in lists, shared variables |
| I/O | Files, network, database, console, audit |
| Order of effects | Send email before or after commit? |
| Object identity | `a == b` on Java references |
| Liveness/termination | Returns vs. infinite loop |
| Resource/time (when modeled) | Timeouts, OOM, deadlines, system cost |

In mathematics and FP models, we generally try to **exclude external effects** from the core, or **model them as values**. Equivalence then becomes easier to state.

**Memory allocation, method calls, or stack frames alone are not "side effects" in a business sense.** Unobservable implementation details can differ while results remain equivalent under the chosen model.

## 13. Immutable data helps substitution, yet is not sufficient on its own

An immutable object cannot be modified after creation, giving computations that receive it a more stable data source.

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point move(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}
```

`move` does not mutate `this`; in a **coordinate value** model, the output can be reasoned about from inputs and addition.

However:

```java
final class Box {
    final java.util.List<String> items;

    Box(java.util.List<String> items) {
        this.items = items;
    }
}
```

`final` **does not** make the list immutable. If the caller keeps a reference and calls `items.add(...)`, a method reading `box.items.size()` returns a different result after the mutation.

To create a structural snapshot:

```java
this.items = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(items)
);
```

This copies the list structure; it **does not deep-copy mutable elements**.

**Remember the distinction:** immutability supports data stability; RT also requires **no hidden effects and equivalence within the observation context**.

## 14. Reference identity and value equality: a subtle Java trap

Consider:

```java
final class UserId {
    final String value;

    UserId(String value) {
        this.value = value;
    }
}

UserId first = new UserId("u-1");
UserId second = new UserId("u-1");
```

Both objects hold the same `value` data, yet:

```java
System.out.println(first == second); // false
```

Because `==` on object references checks **same reference**, not internal data.

Now look at the expression:

```java
new UserId("u-1")
```

If two object allocations are replaced with **a single saved and reused instance**, a program observing `==` can change behavior. Hence **allocating objects with observable identity** is a boundary to weigh when discussing RT in Java.

### Value-based comparison

For **value object** types designed with proper `equals`/`hashCode`, we can compare data meaning instead of identity. In Java 17+, `record UserId(String value) {}` provides value-based component comparison, yet still **does not automatically make mutable fields deeply immutable**.

Example:

```java
String a = new String("FP");
String b = new String("FP");

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
```

**Do not interpret every `new` allocation as a pure function in all Java contexts.** In a public API, whether callers can observe identity or mutation determines whether newly allocated objects can be treated as equivalent values.

## 15. Aliasing: two names pointing to the same mutable object

A common reason "same input" still produces different results is **aliasing** — multiple variables holding references to the same object.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> first = new ArrayList<>(
    Arrays.asList(10, 20)
);
List<Integer> second = first;

int before = first.size(); // 2
second.add(30);
int after = first.size();  // 3
```

`first` and `second` are two names for **one list**. A method:

```java
static int count(List<Integer> values) {
    return values.size();
}
```

does not directly mutate the list, yet two calls to `count(first)` at different times can differ if **the same input object changed state**.

This does not prove `count` is a write-effecting operation; it shows that **the assumption of input stability** is necessary when reasoning with RT. If an input is interpreted as an immutable value, one must **ensure it is genuinely stable**.

### Fixing with independent snapshots when appropriate

```java
List<Integer> snapshot =
    java.util.Collections.unmodifiableList(
        new ArrayList<>(first)
    );
```

After copying, structural edits to `first` do not affect `snapshot`'s structure. However:

- Copying `List<T>` creates only a **shallow** copy.
- If `T` is a mutable object, inner elements can still change.
- If `first` is mutated concurrently **during the copy**, a consistent snapshot is not guaranteed.
- Data need not always be copied wholesale if the system already uses an appropriate immutable/persistent data structure model.

**Goal of immutability:** enable reasoning by **value** rather than by object mutation history.

## 16. Exceptions and partial functions: substitution requires a defined domain

Consider a function:

```java
static int reciprocalScaled(int x) {
    return 100 / x;
}
```

For `x != 0`, the result is defined without mutation or I/O:

```text
reciprocalScaled(5) -> 20
```

For `x == 0`, Java throws `ArithmeticException`. Mathematically, this is a **partial function** if only normal return values are considered. In Java programming, it also has **exceptional behavior**.

We can say the function is **pure over the domain `x != 0`**, or choose a typed result model to **make failure explicit**:

```java
static java.util.OptionalInt reciprocalScaled(int x) {
    return x == 0
        ? java.util.OptionalInt.empty()
        : java.util.OptionalInt.of(100 / x);
}
```

Then the return value takes the form:

```text
x = 5  -> OptionalInt[20]
x = 0  -> OptionalInt.empty
```

From an equational reasoning standpoint, **a result type representing all expected branches** makes laws easier to state.

### Is throwing an exception always "impure"?

Do not answer with an absolute rule without stating the model. In some formal semantics, **a computation that always throws the same exception without external effects** can still be modeled consistently, yet **replacing it with a normal value** is wrong; changing evaluation order can also change which exception is observed.

In Java application design, when a failure branch is **expected**, returning `Optional`, `Result<T,E>`, or a domain error type usually makes the contract clearer than letting exceptions hide inside a transformation chain.

## 17. Non-termination is also part of semantics

Consider pseudocode:

```java
static int neverReturns() {
    while (true) {
        // Non-terminating loop.
    }
}
```

We cannot simply replace `neverReturns()` with an integer if the program can observe **that it never returns a result**.

In logic and programming-language theory, *termination* or *divergence* (non-termination) can be part of an expression's semantics. A transformation turning a program from **non-terminating** into **returning a result** is not standard observational equivalence.

### Eager evaluation sharpens the difference

```java
static int first(int a, int b) {
    return a;
}

// The call below cannot complete because the second argument must be evaluated:
int value = first(1, neverReturns());
```

Conversely, an expression using a thunk:

```java
static int first(
    int a,
    java.util.function.Supplier<Integer> b
) {
    return a;
}

int value = first(1, () -> neverReturns());
// value = 1 because the supplier is never called.
```

This shows that in a strict language, **one must not eliminate evaluating an arbitrary argument** solely because the mathematical output of the function does not use that argument.

With `Stream` and `Supplier`, evaluation is **deferred**, so assumptions about evaluation timing must also be stated explicitly.

## 18. Floating-point: the same mathematical formula does not guarantee the same machine result

Addition on mathematical real numbers is associative:

\[
(a+b)+c = a+(b+c)
\]

Yet IEEE 754 `double` has **finite rounding**, so one cannot assume regrouping additions produces the same result.

Java example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Explanation: `a+b` cancels cleanly to `0.0` in this example, then adds `1.0`; whereas `b+c` rounds to roughly `-1e16`, and adding `a` yields `0.0`.

The two expressions differ **not because of side effects**, but because **mathematical algebraic laws do not carry over intact to machine arithmetic**.

### NaN and signed zero

Java `double` also has:

- `NaN`: `Double.NaN == Double.NaN` is `false`.
- Positive and negative zero: `0.0 == -0.0` is `true`, yet some operations distinguish the sign.
- Infinities and overflow/underflow.
- Operation order/grouping rules and math libraries with specific contracts.

Therefore, when stating **"two values are equivalent"**, pick the standard: approximate math equality, `Double.compare`, raw bits, numerical tolerance, or a domain data policy.

**RT does not mean freely rewriting floating-point operations using infinite-precision real algebra.** It only supports replacing expressions that are **genuinely equivalent under the semantics in question**.

## 19. Closures can hide mutable state

A `Function<Integer,Integer>` in Java does not guarantee purity.

```java
import java.util.function.Function;

final class Multiplier {
    int factor = 2;

    Function<Integer, Integer> operation() {
        return x -> x * factor;
    }
}

Multiplier source = new Multiplier();
Function<Integer, Integer> f = source.operation();

int first = f.apply(10); // 20

source.factor = 3;

int second = f.apply(10); // 30
```

The lambda holds a reference path to `source`; the `factor` field can change. Although the type looks like `Integer -> Integer`, the output also depends on **state outside parameter `x`**.

### Capturing the value at closure creation time

```java
final class Multiplier {
    int factor = 2;

    Function<Integer, Integer> operation() {
        int snapshotFactor = factor;
        return x -> x * snapshotFactor;
    }
}
```

Now each created `Function` **uses the same captured multiplier**. For each `Function` instance, `f.apply(x)` is stable with respect to input `x` (within the valid arithmetic domain), regardless of later changes to `factor`.

**Semantic trade-off:** the first version uses the factor **at call time**; the second uses the factor **at creation time**. The two designs cannot be called equivalent if the business requires live configuration updates.

### Effectively final does not mean immutable object

Java only allows lambdas to capture `final` or *effectively final* local variables:

```java
final int[] shared = {2};

Function<Integer, Integer> f =
    x -> x * shared[0];

shared[0] = 3;
```

The variable `shared` is never reassigned, yet **the array contents are modified**. Thus `f.apply(10)` can return `20` and then `30`.

## 20. Function composition and step-by-step reasoning

With pure transformations:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> uppercase =
    s -> s.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
```

We have a pipeline:

```java
Function<String, Integer> normalizedLength =
    trim.andThen(uppercase).andThen(length);

int result = normalizedLength.apply("  fp  ");
// 2
```

Reasoning:

```text
normalizedLength("  fp  ")

= length(uppercase(trim("  fp  ")))
= length(uppercase("fp"))
= length("FP")
= 2
```

Composition is written:

\[
(g \circ f)(x) = g(f(x))
\]

If `f`, `g`, `h` are functions with matching types and no unintended effects, we can use **associativity of composition**:

\[
h \circ (g \circ f) \simeq (h \circ g) \circ f
\]

Only the **grouping** changes, not the order of application.

### Do not infer commutativity

Look at two functions:

```java
Function<Integer, Integer> addThree = x -> x + 3;
Function<Integer, Integer> doubleIt = x -> x * 2;
```

```text
doubleIt(addThree(5)) = 16
addThree(doubleIt(5)) = 13
```

**Composition is not commutative in general.** RT permits replacing **equivalent expressions**, not reversing arbitrary steps merely because both steps are pure.

## 21. Higher-order functions preserve purity when components cooperate

A higher-order function accepting another function:

```java
static <A, B> java.util.List<B> mapList(
    java.util.List<A> input,
    java.util.function.Function<? super A, ? extends B> f
) {
    java.util.List<B> out = new java.util.ArrayList<>();

    for (A a : input) {
        out.add(f.apply(a));
    }

    return out;
}
```

With stable `input`, appropriate elements, and a pure callback, `mapList` constructs a result from the received data. It uses **local mutation** on `out`, yet if `out` is not exposed before completion and does not mutate the input, this can be an unobservable implementation detail under the result value model.

However:

```java
mapList(numbers, n -> {
    database.save(n);
    return n * 2;
});
```

The callback has a DB effect, so **the pipeline is no longer pure** just because `mapList` is named "map".

**The purity of a composition depends on the purity of its actual components**, not on an interface named `Function`.

## 22. Stream pipelines and value-based reasoning opportunities

A simple pipeline:

```java
List<Integer> result = numbers.stream()
    .filter(n -> n > 0)
    .map(n -> n * n)
    .collect(java.util.stream.Collectors.toList());
```

where `numbers` is a `List<Integer>` not mutated during traversal.

If the predicate and mapper are pure, we can easily describe it:

```text
For each number n in source:
  if n > 0
    include n*n in the result
```

This is independent of whether the implementation uses a loop, a sequential Stream, or an appropriate optimization strategy.

### Lazy streams do not prove callbacks are pure

Intermediate stream operations are usually *lazy*: `map` does not necessarily execute when the pipeline is declared, but on demand from the terminal operation.

```java
Stream<Integer> pipeline = numbers.stream()
    .map(n -> n * 2);
```

Some terminal operations and source-size information may allow the runtime to optimize and **skip executing unnecessary callbacks** to determine the result. Hence putting mandatory audit/logging inside `map` or `peek` creates an unreliable design.

### On parallel streams

With pure callbacks that do not depend on mutable shared state, processing branches can be computed more independently:

```java
List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .collect(java.util.stream.Collectors.toList());
```

That **does not guarantee speedup**; overhead, source size, numeric operations, and encounter-order requirements still matter.

If a callback uses a global counter or writes into a shared `ArrayList`, substitution reasoning and parallel safety can break. RT **helps reduce synchronization points**, yet does not automatically manage transactions, cancellation, or races on mutable source data.

## 23. Common-subexpression elimination: compute once instead of many times

A common optimization is **common-subexpression elimination (CSE)**: when two expressions are equivalent, reuse the result of one computation instead of evaluating repeatedly.

Example:

```java
static long expensivePure(long x) {
    return Math.multiplyExact(x, x);
}
```

Before:

```java
long total =
    expensivePure(123L) + expensivePure(123L);
```

After:

```java
long part = expensivePure(123L);
long total = part + part;
```

For inputs in the valid domain, both produce the same functional result, yet the latter **calls the function only once**. Compilers/JITs can perform similar optimizations when proven safe under Java semantics, though one must not assume the compiler **always** does so.

### When computations must not be merged

```java
long total = System.currentTimeMillis()
    + System.currentTimeMillis();
```

Two calls can return different values. Merging into one read and doubling changes semantics.

Similarly:

```java
int a = generator.next();
int b = generator.next();
```

intentionally produces **two distinct IDs**. Merging into `int a = generator.next(); int b = a;` is not equivalent.

**Criterion:** optimization requires not just identical types and textual expressions, but **the same meaning at the point of use**.

## 24. Memoization: conditional reuse of prior results

Memoization caches outputs by inputs:

```text
f(x) first time  → compute and store
f(x) next time   → return stored value
```

This is a favorable optimization for **pure functions** because the same input denotes the same result.

A naive recursive Fibonacci example:

```java
static long fib(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}
```

This function recomputes many subproblems. Memoization can reduce runtime for valid `n` in the non-overflowing domain, yet cache scope, keys, memory bounds, and concurrency must be decided.

### Crucial preconditions

- **Inputs determine output:** do not cache `currentBalance(userId)` like a pure function if DB data changes without a freshness policy.
- **Stable keys:** do not use mutable objects as cache keys when `equals/hashCode` can change.
- **Appropriate values:** if mutable objects are returned, callers might mutate **the shared value in the cache**.
- **Cache lifetime:** unbounded caches can retain excessive inputs and outputs unnecessarily.
- **Thread safety:** if multiple threads request the same key, specify "at most once", "possibly multiple computations", or a locking policy.
- **Exceptions:** cache failures or retry? Both choices have different error/resource semantics.

**RT supports reasoning about caching, yet does not design the cache for us.**

### Does memoization break purity?

A memoizer typically **mutates an internal cache**. If mutation is encapsulated, never exposed, and all calls observe equivalent pure values, caching can be treated as an **implementation optimization preserving value semantics**. Under a broader observation model covering time, memory, resource errors, or object identity, assumptions must be revisited.

Do not conclude a function suddenly becomes "absolutely mathematically pure" merely because a cache is hidden in a `private` field.

## 25. Lazy evaluation does not mean memoization

In Java, `Supplier<T>` typically expresses **a formula computed on demand**, not a cache:

```java
java.util.function.Supplier<Integer> compute =
    () -> expensiveCalculation();

int first = compute.get();
int second = compute.get();
```

If `expensiveCalculation()` is heavy yet pure, both value results match, yet the CPU may pay the cost **twice**.

Memoization is an additional decision:

```text
Lazy:        not run before needed.
Memoized:    once run, result can be reused.
Lazy+memo:   computed on first need, stored for later needs.
```

### `Optional.orElse` and `orElseGet`

```java
String value = optional.orElse(expensiveFallback());
```

The argument to `orElse` is evaluated **before the call**, even when `Optional` holds a value.

```java
String value = optional.orElseGet(
    () -> expensiveFallback()
);
```

`orElseGet` calls the supplier only when `Optional` is empty, yet **does not memoize the fallback** across separate calls.

In both snippets, `optional` is `Optional<String>` and `expensiveFallback()` is a hypothetical function.

**Conclusion:** use lazy when you want to avoid **not-yet-needed** work, and use caching when you want to avoid **repeating already-needed** work; they address two different needs.

## 26. Functor laws clarify substitution in context

If a type `F<A>` has `map`, we expect the Functor laws over valid functions.

**Identity:**

\[
map(id,fa) \simeq fa
\]

**Composition:**

\[
map(g,map(f,fa)) \simeq map(g\circ f,fa)
\]

With `Optional` in Java 8:

```java
Optional<String> word = Optional.of("fp");

Optional<Integer> first = word
    .map(String::trim)
    .map(String::length);

Optional<Integer> second = word
    .map(s -> s.trim().length());

// Both contain 2.
```

This relationship is a form of **equational reasoning in context**: we do not need to write `if (x != null)` manually across a transformation chain.

### Java Optional and callbacks returning `null`

A subtle limitation: Java `Optional.map` treats a mapper returning `null` by producing `Optional.empty()`.

```java
Function<String, String> f = s -> null;

Function<String, String> g =
    s -> s == null ? "fallback" : s;

Optional<String> left = Optional.of("x")
    .map(f)
    .map(g);

Optional<String> right = Optional.of("x")
    .map(f.andThen(g));
```

Here:

```text
left  = Optional.empty
right = Optional["fallback"]
```

Thus one must not apply **Functor composition unconditionally** to Java functions that may return `null` and then treat `null` as a valid input. Laws must be understood over **domains of type-valid callbacks**, typically favoring functions that **do not return `null`**, have no side effects, and do not rely on mutable state.

**This is a limitation of Java Optional's contract**, not a flaw in equational reasoning itself.

## 27. Monads and substitution across potentially failing steps

A function:

```java
static Optional<Integer> parsePositive(String raw) {
    try {
        int value = Integer.parseInt(raw);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

`parsePositive` turns a string into `Optional<Integer>`. In this example, expected failure is modeled as **absence of a value**; if the business needs a failure reason, a more structured error type must be used.

With `Optional<String> input`:

```java
Optional<Integer> parsed =
    input.flatMap(MyClass::parsePositive);
```

`MyClass` is a hypothetical class containing `parsePositive`.

`flatMap` composes computations of the form:

```text
A -> Optional<B>
B -> Optional<C>
```

without producing `Optional<Optional<B>>` and without manual checks at every layer.

### Monad laws on a valid pure domain

**Left identity:**

\[
pure(a)\mathbin{>>=}f \simeq f(a)
\]

**Right identity:**

\[
m\mathbin{>>=}pure \simeq m
\]

**Associativity:**

\[
(m\mathbin{>>=}f)\mathbin{>>=}g
\simeq
m\mathbin{>>=}(\lambda x.f(x)\mathbin{>>=}g)
\]

These three laws govern **grouping and substituting expressions**. They do not say you can **arbitrarily reorder two steps**, and they require callbacks to obey contracts regarding `null`, exceptions, side effects, etc.

### Monad is not an automatic shield for side effects

The name `flatMap` does not make a database-writing callback pure. In FP libraries with types representing I/O, we typically **construct a value describing an action** and hand **execution timing** to a runtime/interpreter; there we must distinguish **building a description** from **executing an effect**. Java `Optional` itself does not represent such an IO runtime.

## 28. Functional core, imperative shell: pushing effects outside

In real applications, databases, networks, clocks, and logs cannot be avoided. A useful structure is:

- **Functional core:** receives prepared data and returns results/decisions without performing I/O itself.
- **Imperative shell:** reads input from the outside world, decides when to invoke the core, and executes required actions.

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Shell: receive request"]
    B --> C["Read DB, clock, config"]
    C --> D["Validated data snapshot"]
    D --> E["Pure function / functional core"]
    E --> F["Value / Decision / Error"]
    F --> G["Shell: write DB, log, response"]
```

Example of a promotion rule depending on active dates:

```java
static boolean promotionActive(
    java.time.Instant startsAt,
    java.time.Instant endsAt,
    java.time.Instant now
) {
    return !now.isBefore(startsAt)
        && now.isBefore(endsAt);
}
```

This decides from **three given timestamps** without reading the clock itself. The shell can do:

```java
java.time.Instant now = clock.instant();

boolean active = promotionActive(
    promotion.startsAt(),
    promotion.endsAt(),
    now
);
```

`clock` and `promotion` are assumed dependencies/values. Reading the clock and data is **performed at the boundary**; the `active` decision is reproducible for the same snapshot.

### This does not make I/O disappear

A service can read the same ID at two moments and see two different DB states. Extracting a core only tells us **where nondeterminism lives**. Consistency, transactions, idempotency, authorization, and retries remain necessary at execution boundaries.

**RT is a reasoning tool for the value part; it is not an excuse to omit distributed-system obligations.**

## 29. Reasoning example from a small rule to a use case

Suppose a pricing system:

```text
Unit price = 20_000 cents
Quantity = 3
Free shipping threshold = 100_000 cents
Shipping fee below threshold = 15_000 cents
```

Mathematical rules:

\[
subtotal(p,q) = p \times q
\]

\[
shipping(s,t,f) =
\begin{cases}
0, & s \ge t \\
f, & s < t
\end{cases}
\]

\[
total(p,q,t,f) =
subtotal(p,q) + shipping(subtotal(p,q),t,f)
\]

With the given inputs:

```text
subtotal(20_000, 3) = 60_000

shipping(60_000, 100_000, 15_000)
  = 15_000

total(20_000, 3, 100_000, 15_000)
  = 60_000 + 15_000
  = 75_000
```

Notably, **no step needs to read the outside environment**. `subtotal(...)` can be replaced with `60_000` in steps sharing the same inputs while continuing the derivation.

When code reads unit price from a DB:

```text
lookupUnitPrice(sku)     -- has I/O, not RT by default
subtotal(unitPrice, qty) -- calculation on fetched data
shipping(sub, policy)    -- calculation on fetched policy
saveQuote(quote)         -- has I/O
```

we keep **the path of side effects** transparent while being able to test pricing rules independently.

## 30. Complete Java 8 program: substitutable price calculation

The following program belongs in `ReferentialTransparencyDemo.java`, using Java 8+. It creates a **value object** for inputs, applies pure functions to compute a quote, and uses `Clock` at the boundary to attach an issuance timestamp.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class ReferentialTransparencyDemo {

    static final class QuoteInput {
        final long unitPriceCents;
        final int quantity;
        final long freeShippingThresholdCents;
        final long deliveryFeeCents;

        QuoteInput(
            long unitPriceCents,
            int quantity,
            long freeShippingThresholdCents,
            long deliveryFeeCents
        ) {
            if (
                unitPriceCents < 0 ||
                quantity <= 0 ||
                freeShippingThresholdCents < 0 ||
                deliveryFeeCents < 0
            ) {
                throw new IllegalArgumentException(
                    "Invalid quote input"
                );
            }

            this.unitPriceCents = unitPriceCents;
            this.quantity = quantity;
            this.freeShippingThresholdCents =
                freeShippingThresholdCents;
            this.deliveryFeeCents = deliveryFeeCents;
        }
    }

    static final class Quote {
        final long subtotalCents;
        final long shippingCents;
        final long totalCents;

        Quote(
            long subtotalCents,
            long shippingCents,
            long totalCents
        ) {
            this.subtotalCents = subtotalCents;
            this.shippingCents = shippingCents;
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Quote)) return false;
            Quote other = (Quote) obj;

            return subtotalCents == other.subtotalCents
                && shippingCents == other.shippingCents
                && totalCents == other.totalCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                subtotalCents,
                shippingCents,
                totalCents
            );
        }

        @Override
        public String toString() {
            return "Quote{subtotal=" + subtotalCents
                + ", shipping=" + shippingCents
                + ", total=" + totalCents + "}";
        }
    }

    // Pure: computes only from received numbers, no I/O.
    static long subtotal(long unitPrice, int quantity) {
        return Math.multiplyExact(unitPrice, quantity);
    }

    // Pure: selects according to received policy.
    static long shipping(
        long subtotal,
        long threshold,
        long fee
    ) {
        return subtotal >= threshold ? 0L : fee;
    }

    // Pure on valid non-overflowing QuoteInput domain.
    static Quote calculate(QuoteInput input) {
        Objects.requireNonNull(input);

        long sub = subtotal(
            input.unitPriceCents,
            input.quantity
        );
        long ship = shipping(
            sub,
            input.freeShippingThresholdCents,
            input.deliveryFeeCents
        );
        long total = Math.addExact(sub, ship);

        return new Quote(sub, ship, total);
    }

    static final class IssuedQuote {
        final Quote quote;
        final Instant issuedAt;

        IssuedQuote(Quote quote, Instant issuedAt) {
            this.quote = Objects.requireNonNull(quote);
            this.issuedAt = Objects.requireNonNull(issuedAt);
        }
    }

    // Shell: depends on clock; does not claim purity.
    static final class QuoteService {
        private final Clock clock;

        QuoteService(Clock clock) {
            this.clock = Objects.requireNonNull(clock);
        }

        IssuedQuote issue(QuoteInput input) {
            Quote quote = calculate(input);
            Instant now = clock.instant();

            return new IssuedQuote(quote, now);
        }
    }

    private static void check(
        boolean condition,
        String explanation
    ) {
        if (!condition) {
            throw new AssertionError(explanation);
        }
    }

    public static void main(String[] args) {
        QuoteInput input = new QuoteInput(
            20_000L,
            3,
            100_000L,
            15_000L
        );

        Quote first = calculate(input);
        Quote second = calculate(input);

        check(first.equals(second),
            "Pure calculation changed its value");

        check(first.subtotalCents == 60_000L,
            "Wrong subtotal");
        check(first.shippingCents == 15_000L,
            "Wrong shipping");
        check(first.totalCents == 75_000L,
            "Wrong total");

        long left = calculate(input).totalCents;
        long right = 75_000L;

        check(left == right,
            "Substitution changed the result");

        Clock fixed = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        QuoteService service = new QuoteService(fixed);
        IssuedQuote issued = service.issue(input);

        check(issued.quote.equals(first),
            "Shell changed pure price");
        check(
            issued.issuedAt.equals(
                Instant.parse("2026-01-01T00:00:00Z")
            ),
            "Unexpected timestamp"
        );

        System.out.println(first);
        // Quote{subtotal=60000, shipping=15000, total=75000}

        System.out.println("Checks passed");
    }
}
```

### Why does this illustrate RT?

- `QuoteInput` contains stable data (`long`, `int`) and its constructor checks basic invariants.
- `subtotal`, `shipping`, and `calculate` do not read time, make network calls, or mutate input.
- Two calls to `calculate(input)` have **equivalent `Quote` values via `equals`**.
- `calculate(input).totalCents` can be replaced with `75_000L` in situations known to have the same input.
- `QuoteService.issue` **is not called a generally pure function** because it reads `clock.instant()`.
- Using `Clock.fixed` in tests makes **time controllable**, yet does not automatically make every production `QuoteService` pure.

### A nuance about identity

Each `calculate(input)` call allocates a **new `Quote` object**:

```java
Quote first = calculate(input);
Quote second = calculate(input);

// Do not expect:
// first == second
```

The test code **intentionally compares values**. If a client contract requires observing reference identity, two new objects are not equivalent by default in all Java contexts. This is why **`equals`** must not be treated as complete proof of RT in every situation.

## 31. Testing RT: same input, same result is not enough

A simple check:

```java
Quote a = calculate(input);
Quote b = calculate(input);

assert a.equals(b);
```

can detect a function changing its output on the same snapshot. Yet it does not prove the function **has no side effects**: an implementation logging on every call can still return two equal `Quote` instances.

Check multiple dimensions:

1. **Values:** same immutable inputs produce the same observable result.
2. **No input mutation:** domain data or state before/after the call is unchanged.
3. **No hidden sources:** time, randomness, DB, global mutable state are not called from the core.
4. **Substitutability:** replacing a subexpression with its computed result preserves expected outputs and effects.
5. **Input domain:** boundary values, overflow, null, or errors are handled per contract.
6. **Composition:** composition/map/flatMap laws hold for valid callbacks.
7. **Concurrency if applicable:** using the same immutable input object across multiple threads causes no races in involved components.

### A test based on equivalence transformation

```java
long left =
    subtotal(2_000L, 3)
    + shipping(
        subtotal(2_000L, 3),
        10_000L,
        500L
    );

long sub = subtotal(2_000L, 3);
long right =
    sub + shipping(sub, 10_000L, 500L);

// left == right == 6500
```

This check directly tests **sharing a subexpression result**. Note that this is a non-overflowing case with clearly defined inputs.

### Property-based testing

Over a large value domain, valid data can be generated to test properties such as:

```text
subtotal(price, qty) >= 0 when price >= 0 and qty > 0,
if multiplication does not overflow.

total = subtotal + shipping in the non-overflowing domain.

calculate(input) produces the same value when input is stable.
```

These tests help uncover bugs, yet **are not a mathematical proof** that a function is side-effect-free or RT in every context.

## 32. Combining tests with dependency review

An anti-pattern:

```java
static int calculate(int x) {
    metrics.increment(); // Hidden side effect.
    return x * 2;
}
```

Test:

```java
calculate(3) == calculate(3)
```

can still return `true`, while the metrics counter incremented twice.

Therefore, beyond value testing, review:

- Does the function call `System.out`, loggers, metrics, telemetry, or HTTP/DB?
- Does it mutate `static` fields or singletons?
- Does it mutate inputs or nested elements?
- Does it call `Instant.now`, `System.nanoTime`, or `Math.random`?
- Does it depend on default locale, timezone, encoding, or environment configuration?
- Does it read files or system state?
- Does a closure capture `this` and mutable fields?
- Do callbacks received from callers carry a **pure contract**?
- Could exceptions or termination differ after refactoring?

If the goal is a **functional core**, telemetry/logging can be moved to the shell. If logging is a **business result that must be preserved**, model it in a return type, e.g., `(value, logEvents)`, rather than writing silently during calculation.

**Do not turn "the function is testable" into a claim that it is definitely pure.** A function with I/O can still be tested with fakes, yet that is **testability**, not RT.

## 33. Refactoring process using equational reasoning

When replacing a repeated expression with an intermediate variable or extracting a function:

1. **Write down the valid domain**: data types, nullability, overflow, edge conditions.
2. **List all observations**: values, exceptions, mutations, I/O, identity, ordering.
3. **Inspect dependencies** of the expression: does it receive all required inputs?
4. **Check evaluation count and order**: does it change from two evaluations to one, or from skipped to executed?
5. **Check mutable data**: do the calls genuinely share the same snapshot?
6. **Apply law-governed transformations**: substitution, composition, CSE, `map`, `flatMap`.
7. **Move effects to the boundary** when needed to clarify where laws apply.
8. **Write comparative tests** for outputs and effects, including edge cases.
9. **Measure performance separately** if the goal is CPU/memory optimization.
10. **Preserve the contract** with callers and external systems.

```mermaid
flowchart TD
    A["Repeated expression / hard-to-reason code"] --> B{"Hidden dependencies or I/O?"}
    B -->|Yes| C["Isolate effects at boundary or model as values"]
    B -->|No| D["Check domain and semantics"]
    C --> D
    D --> E{"Are observations preserved on substitution?"}
    E -->|No| F["Change design / keep original evaluation"]
    E -->|Yes| G["Refactor via equational laws"]
    G --> H["Test values and effects"]
    H --> I["Measure performance if needed"]
```

**If a rewrite fails to preserve identity, exceptions, or side effects per the contract**, do not force it as an identity by ignoring those observations.

## 34. Common reasoning pitfalls

| Misconception | Accurate understanding |
| --- | --- |
| "Same return value means RT." | I/O, mutation, exceptions, and relevant observations must also be checked. |
| "Deterministic definitely means pure." | It can always return `42` yet still write logs or to a DB. |
| "`static` is pure." | `static` methods can still read clock/DB or mutate global state. |
| "Lambdas are mathematical functions." | Java lambdas can capture mutable state or perform I/O. |
| "`final` means the whole object is immutable." | `final` does not make references deeply immutable. |
| "Two calls with syntactically identical arguments have the same input." | The input object may have mutated between calls. |
| "RT means identical object references." | RT is semantic equivalence, not `==` by default. |
| "`new` does not affect observations." | Allocation identity can be observed with `==`. |
| "Any expression can be replaced with a constant." | Only when the constant is an equivalent result on the valid domain/context. |
| "Pure functions always execute fast." | Pure functions can be very CPU/memory-intensive; RT enables conditional optimizations. |
| "Memoization is always safe." | Caches need stable inputs, complete keys, freshness, and concurrency policies. |
| "`Supplier` is memoized automatically." | `get()` usually re-executes the computation on every call. |
| "Pure functions allow reordering any steps." | Composition is associative, not commutative in general. |
| "Real-number laws always hold for `double`." | Floating-point rounding can break associativity. |
| "Every exception makes a function completely impure." | Depends on the model; specify the domain and error semantics. |
| "No side effects means always terminates." | Divergence remains an independent possibility. |
| "`Optional.map` obeys every law for null-returning functions." | Java `Optional` has special null handling; restrict the callback domain. |
| "`Stream.map` always invokes the callback for every element." | Certain terminal optimizations may skip unnecessary evaluations. |
| "Functional core removes the need for transactions." | The core makes decisions; the boundary still handles concurrency and consistency. |
| "Testing with the same input twice proves RT." | Hidden side effects can slip through; broader contract tests and review are needed. |

## 35. Substitution exercises and worked solutions

### Exercise 1. Evaluate a pure expression via substitution

Given:

```java
static int square(int n) {
    return n * n;
}

int result = square(4) + square(2);
```

Write the substitution steps.

**Solution:**

```text
square(4) + square(2)
= (4 * 4) + (2 * 2)
= 16 + 4
= 20
```

Within the numeric domain considered, both calls depend only on their arguments and have no side effects.

### Exercise 2. Do two expressions returning the same number have the same RT?

```java
static int number() {
    System.out.println("Called");
    return 5;
}
```

Compare `number() + number()` with `5 + 5`.

**Solution:** Both yield the numeric value `10`, yet the first program **prints two lines** while the second prints nothing. Since the console is a meaningful observation, they are not behaviorally equivalent.

### Exercise 3. How does a shared increment break substitution?

Suppose `counter = 0`:

```java
static int next() {
    return ++counter;
}

int a = next() + next();
```

Evaluated sequentially left-to-right, what is `a`? Can both calls be replaced with the same `1`?

**Solution:** The first call returns `1` and the second returns `2`, so `a = 3` and `counter = 2`. Replacing with `1 + 1` gives `2` and omits two mutations; not equivalent.

### Exercise 4. Is "read-only" enough for purity?

```java
static long ageInMillis(long createdAtMillis) {
    return System.currentTimeMillis() - createdAtMillis;
}
```

**Solution:** No. The function reads the system clock, so the same `createdAtMillis` at two instants can return different values.

One way to separate:

```java
static long ageInMillis(
    long createdAtMillis,
    long nowMillis
) {
    return nowMillis - createdAtMillis;
}
```

The caller fetches `nowMillis` at the boundary. Consider `long` overflow/domain limits when the time contract requires it.

### Exercise 5. Can reading a DB balance be memoized like a pure function?

```java
long balance = repository.currentBalance(accountId);
```

**Solution:** `currentBalance(accountId)` should not be treated as a pure calculation if balances can change. Caching is only sensible with an explicit **freshness, versioning, invalidation, and consistency policy**. The fetched balance can be turned into a **snapshot**, and a pure function can then make a specific business decision.

### Exercise 6. What if the function does not mutate, yet the input is mutable?

```java
static int size(List<Integer> list) {
    return list.size();
}
```

The same `list` reference is passed twice, while another thread appends an element between the calls.

**Solution:** The results can differ because **the state of the input object changed**. To reason by value, use a snapshot/immutability or proper synchronization. The signature alone does not ensure "same reference" means "same value".

### Exercise 7. What does aliasing mean?

```java
List<String> a = new ArrayList<>();
List<String> b = a;

b.add("X");
System.out.println(a.size());
```

**Solution:** Prints `1`. `a` and `b` are two names holding **the same reference**. Mutating through `b` changes what is observed through `a`.

### Exercise 8. Does comparing with `==` compare value meaning?

```java
String a = new String("hello");
String b = new String("hello");
```

Give the values of `a == b` and `a.equals(b)`.

**Solution:** `a == b` is `false`, while `a.equals(b)` is `true`. Both strings have identical contents yet distinct reference identities. When applying substitution in Java, know whether callers observe **contents** or **identity**.

### Exercise 9. Can two pure functions be swapped?

```java
static int addOne(int n) { return n + 1; }
static int twice(int n) { return n * 2; }
```

With `n=3`, compare `twice(addOne(n))` and `addOne(twice(n))`.

**Solution:**

```text
twice(addOne(3)) = twice(4) = 8
addOne(twice(3)) = addOne(6) = 7
```

Both functions may be pure, yet **they do not commute**. Associativity of composition does not permit reversing application order.

### Exercise 10. When is CSE safe?

```java
int x = cube(4) + cube(4);
```

where `cube` is a pure function with a valid result.

**Solution:** We can write:

```java
int part = cube(4);
int x = part + part;
```

to reduce computation count if there are no meaningful differences in effects or domain. Do not apply the same optimization blindly to `nextId()` or `System.currentTimeMillis()`.

### Exercise 11. Do eager and lazy evaluate the same number of times?

```java
Optional<String> existing = Optional.of("A");

String a = existing.orElse(expensiveFallback());
String b = existing.orElseGet(() -> expensiveFallback());
```

Assume `expensiveFallback()` logs once when executed. How many times does each expression invoke the fallback?

**Solution:** `orElse(...)` **evaluates the fallback** to pass it as an argument, so it runs once even though `Optional` has a value. `orElseGet(...)` does not run the supplier because `Optional` already holds a value. Both return `"A"` yet **differ in side effects**.

### Exercise 12. Is lazy memoized by default?

```java
Supplier<Integer> supplier =
    () -> expensivePureCalculation();

int x = supplier.get();
int y = supplier.get();
```

**Solution:** No. `Supplier` usually invokes the computation twice. To share the result, precompute it or use memoization with an appropriate policy. `x` and `y` can be equal even though the execution cost occurs twice.

### Exercise 13. Give a floating-point counterexample

Given:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
```

Why does `(a+b)+c` differ from `a+(b+c)`?

**Solution:** Floating-point addition rounds at intermediate steps. Here the left-hand side is `1.0` and the right-hand side is `0.0`. This is a **difference in machine arithmetic semantics**, not side effects.

### Exercise 14. What capture must lambda substitution avoid?

Consider:

\[
(\lambda x.\lambda y.x+y)(y)
\]

Why can we not simply substitute into `λy.y+y`?

**Solution:** The `y` in the argument was **free**, yet mechanical substitution causes the inner lambda to capture it. *Alpha-renaming* of the bound variable is needed, giving the equivalent result `λz.y+z` with a fresh `z`.

### Exercise 15. Can substitution be stated arbitrarily for invalid inputs?

```java
static int hundredOver(int x) {
    return 100 / x;
}
```

Can we conclude `hundredOver(x) ≃ 100 / x` for every `x`?

**Solution:** At the level of body expansion, both expressions describe the same Java operation in the same evaluation context. Yet we cannot conclude **there is always a numeric value** to substitute: `x=0` throws `ArithmeticException`. When reasoning with **normal return values**, restrict the domain to `x != 0` or model failure with a result type.

### Exercise 16. Can non-termination be replaced with a dummy value?

```java
static int loopForever() {
    while (true) {}
}
```

Can `loopForever()` be replaced with `0` in an eager call?

**Solution:** No. The original call never terminates; replacing it with `0` allows the program to finish. Liveness is an important observation.

### Exercise 17. What does RT in Streams require of callbacks?

```java
List<Integer> result = numbers.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());
```

What assumptions are needed to reason independently of scheduling?

**Solution:** Stable/non-interfering source; mapper does not mutate shared state and depends only on `n`; no hidden dependence on thread ordering; transformation obeys the contract on numeric types and observed values. `parallel` does not turn an I/O callback into a pure one.

### Exercise 18. Functor composition and `null`

Given:

```java
Function<String, String> f = s -> null;

Function<String, String> g =
    s -> s == null ? "fallback" : s;
```

Compare `Optional.of("x").map(f).map(g)` with `Optional.of("x").map(f.andThen(g))`.

**Solution:** The left-hand side is `Optional.empty()`, while the right-hand side is `Optional.of("fallback")` (printed as `Optional[fallback]`). `Optional.map` converts a `null` output into empty, so **restrict the callback domain** when applying general Functor laws.

### Exercise 19. Why does `flatMap` make reasoning across steps easier?

Given:

```java
Optional<String> rawId = Optional.of("5");
```

a function `parsePositive : String -> Optional<Integer>`, and `findUser : Integer -> Optional<User>`.

**Solution:**

```java
Optional<User> user = rawId
    .flatMap(MyClass::parsePositive)
    .flatMap(MyClass::findUser);
```

`MyClass` is a hypothetical class containing both methods. If the preceding step returns `empty`, the next step does not run. Composition reflects **the law of chaining potentially absent computations**, rather than creating `Optional<Optional<T>>`.

### Exercise 20. Does testing a result twice prove purity?

```java
assertEquals(calculate(5), calculate(5));
```

**Solution:** No. `calculate` could write files, increment metrics, or read external data while returning the same number. Inspect/design dependencies, side effects, mutable data, and domain contracts; value unit tests are only one piece of evidence.

### Exercise 21. Can default locale create a hidden dependency?

```java
static String normalize(String name) {
    return name.toLowerCase();
}
```

**Solution:** `String.toLowerCase()` with no arguments depends on the JVM's **default locale**; changing the environment locale can change output for certain characters. If a normalization policy independent of default locale is desired, consider:

```java
static String normalize(String name) {
    return name.toLowerCase(java.util.Locale.ROOT);
}
```

This still requires a clear contract on Unicode/case mapping, yet eliminates a common environment dependency.

### Exercise 22. Analyze a pricing use case with I/O

A program:

```text
1. Read price from database.
2. Compute amount = price × quantity.
3. Write result to database.
```

Split into shell and core.

**Solution:** Steps 1 and 3 are effects in the **imperative shell**. Step 2 can be a pure function `subtotal(price, quantity)` with explicit inputs. The shell must preserve transactions, ensure valid price/quantity, and control concurrent updates if required by the business.

### Exercise 23. Two equal values, different object references

A method allocates two new `Money` value objects with the same `cents`. Why might using `==` as a "pure function" test fail?

**Solution:** If each call returns a new object, `==` is normally `false` due to differing identities. Data-level tests can use proper `equals`. However, if clients **can observe identity** and depend on it, replacing two allocations with a single instance could alter behavior; state the equivalence scope.

### Exercise 24. Memoization and changing inputs

A cache remembers `getLatestPrice(sku)` until the application restarts. Real prices can change during the day. Should a cached lookup be declared equivalent to every live lookup?

**Solution:** No. Changes in the external source prevent lookup from being RT on `sku` alone. A snapshot/version/freshness contract, expiration time, or invalidation is required. Caching can be an **acceptable business/performance decision**, not a free substitution across all states.

## 36. Referential transparency analysis checklist

When evaluating an expression or wanting to refactor by substitution, ask:

1. **Which expression is under consideration?** `f(x)`, `map(f)`, `new Value(...)`, a command, or a whole use case?
2. **Which inputs determine the result?** Are there hidden dependencies on time, random, DB, locale, timezone, or config?
3. **Are the input objects genuinely stable?** Or are they mutating via aliases, other threads, or mutable fields?
4. **Are there observable side effects?** Files, console, metrics, audit, network, DB, or mutation?
5. **Is reference identity observable?** Do callers compare with `==` or rely on identity?
6. **Are there exceptions in the domain considered?** Can exception type or throw timing change?
7. **Are there nontermination, blocking, or timeouts?** Does removing/deferring an expression alter liveness?
8. **Which numeric semantics apply?** `int` overflow, `Math.addExact`, `double`, `BigDecimal`, rounding?
9. **Is substitution scope-valid?** Could variable capture or shadowing alter meaning?
10. **Does it change evaluation count?** From two calls to one, or vice versa?
11. **Does it change evaluation order?** Java eager, lazy `Supplier`, Stream, short-circuiting?
12. **How are results compared?** `equals`, fields, logs, new state, error data, identity?
13. **Should effects be modeled as values?** For example, `(newState, result)` or `Result<T,E>`?
14. **Should external sources be read at the boundary first?** Using snapshots instead of letting the core query directly?
15. **Can time/random/config be passed as arguments?** So decisions become reproducible?
16. **Do higher-order functions receive pure callbacks by contract?** Or do callbacks perform I/O?
17. **When applying Functor/Monad, do callbacks obey domain and laws?** Could `null` or exceptions break composition?
18. **Is caching used?** Are keys, lifetime, invalidation, concurrency, and mutable outputs handled?
19. **Are `get()`/`peek`/`forEach` misused for once-only side effects?** If so, separate the execution flow.
20. **Have both results and effects been verified?** A value test does not prove absence of side effects.
21. **Does immutability preserve business invariants?** Do value objects have clear valid-input and result contracts?
22. **Are optimizations permitted?** Do CSE, memoization, or parallelization preserve semantics and resource limits?
23. **Have performance costs been separated from functional correctness?** A value-correct substitution can still alter runtime.
24. **Are there transaction and concurrency constraints?** A pure core does not guarantee external data stays valid at write time.
25. **Can a step be explained via concrete substitution?** If not, locate the unclear dependency or effect.

## 37. Summary: using substitution as a design test

You can remember this lesson with three questions:

**Question 1 — Can I replace the expression with its result?** If not, ask what is lost: console output, mutation, time, errors, identity, ordering, or termination.

**Question 2 — What does the result depend on?** If it depends on the clock, database, randomness, or mutable objects, turn the needed data into explicit inputs or isolate effectful actions at the boundary.

**Question 3 — At what level am I preserving equivalence?** A transformation can preserve **values** while changing **performance**; preserve **object contents** while changing **identity**; or preserve output on a valid domain while changing **exceptions** outside the domain. State the claimed scope clearly.

**Conclusion:** **Referential transparency** is not merely a slogan to "write functions that don't change variables". It is **the criterion for substituting expressions without changing observable semantics**, giving functional programming a basis to decompose, compose, refactor, and test computations. **Pure functions** and **immutable data** make that condition easier to achieve; **lazy evaluation, higher-order functions, and Functor/Monad** expand composition power without removing side effects by themselves. In Java and real systems, one must also account for object identity, exceptions, overflow, concurrency, and I/O lifecycles. By **pushing side effects to the boundary and keeping internal transformations explicit about inputs and outputs**, we can reason about programs in verifiable substitution steps rather than tracking the entire mutation history of the surrounding world.
