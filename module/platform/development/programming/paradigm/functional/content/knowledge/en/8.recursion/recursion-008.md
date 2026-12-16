# Trampolines to Control Computation Steps Without Growing the Stack

In functional programming, recursion is a natural way to describe processing lists, trees, state, or iterative algorithms. However, a mathematically valid recursive definition **does not automatically run safely on very deep inputs on the JVM**. Every standard Java method call creates a *stack frame*; Java 17 does not guarantee **tail-call optimization (TCO)**. A computation spanning hundreds of thousands of steps can throw `StackOverflowError` even when the logic merely carries an accumulator from one step to the next.

A **trampoline** is a technique that turns the process of "one function calling the next" into **a sequence of computation steps represented as data**. Instead of recursing immediately, the function returns a description of the "next step" (often held inside a `Supplier`); a **driver loop** receives each step and executes them one by one until a result arrives. After each step, the prior call can finish, so the number of stack frames used for orchestration **does not grow with the number of steps**.

Core idea:

```text
Direct recursion:
f(n) -> f(n-1) -> f(n-2) -> ... -> result
        nested calls retain the call stack

Trampoline:
f(n) -> More(thunk for n-1) -> returns
driver.run:
  step 1 -> More(thunk)
  step 2 -> More(thunk)
  ...
  step k -> Done(result)
        each step is invoked by the same loop
```

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module, emphasizing pure functional thinking, immutable data structures, higher-order functions, side effects, and trade-offs when applying functional style in Java. The focus is on understanding the **mechanism and limitations of trampolines** rather than forcing every recursion into a chain of lambdas at all costs.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **regular recursion**, **tail recursion**, **TCO**, and **trampoline**.
2. Explain why tail recursion in Java can still overflow the stack.
3. Model computation state using two variants: **`Done(result)`** and **`More(thunk)`**.
4. Understand why `More` must **defer** the next call instead of evaluating recursion eagerly upon construction.
5. Build a **driver loop** that runs steps without calling itself recursively.
6. Convert functions such as summing 1 to n, factorial, and mutually recursive even/odd checks to a trampoline.
7. Distinguish the **Java call stack**, **heap-allocated thunk objects**, **continuation structures**, and **memory for input data**.
8. Recognize that converting non-tail recursion to a trampoline requires **restructuring the algorithm or representing continuations**.
9. Explain the relationship to **continuation-passing style (CPS)** without assuming naive CPS is stack-safe.
10. Know why a recursively implemented `flatMap` can break stack safety even when `run` uses a loop.
11. Distinguish a **synchronous, sequential** trampoline from async scheduling, parallelism, and non-blocking I/O.
12. Specify error reporting, early cancellation, step budgets, and infinite-loop handling explicitly.
13. Evaluate closure allocation overhead, garbage collection, and runtime cost.
14. Write a complete Java 17 program using a typed, stack-safe trampoline for large step counts.
15. Test equivalence on small domains, boundary outputs, and non-overflowing behavior on deep inputs.
16. Choose among trampolines, loops, explicit stacks, divide-and-conquer, and other designs according to the problem.

## 2. Why Can Recursion Fill Up the Call Stack?

Consider the computation:

\[
S(n)=1+2+\dots+n.
\]

A direct implementation:

```java
static long sumRecursive(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    if (n == 0) {
        return 0L;
    }

    return Math.addExact(n, sumRecursive(n - 1));
}
```

With `sumRecursive(4)`, calls nest:

```text
sumRecursive(4)
  waiting for sumRecursive(3)
    waiting for sumRecursive(2)
      waiting for sumRecursive(1)
        waiting for sumRecursive(0)
        returns 0
      returns 1
    returns 3
  returns 6
returns 10
```

At each level, Java must retain information about the waiting call. Stack space used by this recursion is roughly \(O(n)\). If `n` is very large, `StackOverflowError` can occur **before computation finishes**.

**This is not a mathematical flaw in recursion.** It is a constraint of an execution model with finite call stack capacity.

### Separate Cost of Arithmetic

`Math.addExact` detects `long` overflow. Do not confuse two causes of failure:

- **Stack overflow:** too many nested calls.
- **Arithmetic overflow:** numeric result exceeds representation bounds.

A trampoline avoids the first cause for the driver chain, but does not automatically handle the second.

## 3. Tail Recursion and Tail Position

A call is a **tail call** when its result is returned directly, with no remaining computation to perform after it on the current branch.

Not in tail position:

```java
return Math.addExact(n, sumRecursive(n - 1));
```

After `sumRecursive` returns, it still has to **add n**, so the child call is not the final operation.

Switching to an accumulator:

```java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }

    return sumTail(
        n - 1,
        Math.addExact(acc, n)
    );
}
```

This time the `sumTail` call is the final operation on the branch.

### Tail-Recursive Is Not Guaranteed Stack-Safe in Java

A compiler/runtime with TCO can reuse the stack frame for tail calls under appropriate conditions. **Java 17/JVM does not guarantee this optimization**, so `sumTail(1_000_000,0)` still risks `StackOverflowError`.

Trampolining is a way to **turn tail calls into data steps** so a driver loop manages execution instead of relying on JVM optimization.

## 4. Four Concepts Not to Conflate

| Concept | What is it? | Automatically avoids growing Java stack? |
| --- | --- | --- |
| **Recursion** | Function directly or indirectly calls itself | No |
| **Tail recursion** | Recursive call is in tail position | No, if the runtime does not optimize it |
| **Tail-call optimization** | Compiler/runtime reuses or eliminates eligible stack frames | Depends on runtime and semantics |
| **Trampoline** | Returns computation steps and executes them in a loop | Yes for **steps properly managed by the driver**, not guaranteed for arbitrary code inside thunks |

A function can still recurse deeply **inside a thunk**. In that case, an outer looping driver cannot save the stack. Safety requires **all deep step transitions involved** to be deferred rather than directly nesting Java calls.

### A Quick Mnemonic

> **Tail recursion** describes call position; **TCO** describes runtime optimization; **trampoline** describes how step execution is orchestrated.

## 5. "Computation Steps Are Data": Done and More

Instead of returning the final result directly from each call, the function returns **one of two variants**:

```text
Bounce<T> =
    Done(value: T)
  | More(next: () -> Bounce<T>)
```

- **`Done`:** computation finished, carrying the final value.
- **`More`:** not finished, carrying a **thunk** (zero-argument function) that produces the **next step** when invoked.

This is a **sum type** (algebraic data type) with two cases. `More` does not contain the `T` result; it contains **a description of how to continue**.

### Why `Supplier<Bounce<T>>`?

In Java, `Supplier<X>` has a `get()` method returning `X`. Holding a `Supplier<Bounce<T>>` gives us a zero-argument callable for the driver to invoke **when its turn arrives**.

The type:

\[
Bounce<T> \cong T + (() \rightarrow Bounce<T>)
\]

describes the mechanism precisely: **completed with a T**, or **a deferred step leading to the next Bounce<T>**.

## 6. How a Trampoline Works

```mermaid
flowchart TD
    A["Start with Bounce<T>"] --> B{"Done or More?"}
    B -->|Done| C["Return result T"]
    B -->|More| D["Call thunk.get()"]
    D --> E["Receive new Bounce<T>"]
    E --> B
```

Notice the arrow looping from **`More` back to the loop condition**, rather than from a running Java method into **a new Java call holding the old stack frame**.

### Do Not Chain `get().get().get()` Calls

A program could manually call a few thunks directly, but that is not a general orchestration model. A trampoline uses a **driver** to execute an unbounded number of steps without hardcoding call depth in source code.

## 7. Using Sealed Interfaces in Java 17

An ADT representation can use:

```java
import java.util.function.Supplier;

sealed interface Bounce<T>
        permits Done, More {}

record Done<T>(T value) implements Bounce<T> {}

record More<T>(Supplier<Bounce<T>> thunk)
        implements Bounce<T> {
    More {
        java.util.Objects.requireNonNull(thunk);
    }
}
```

Example of a completed step:

```java
Bounce<Integer> finished = new Done<>(42);
```

Example of an incomplete step:

```java
Bounce<Integer> suspended =
    new More<>(() -> new Done<>(42));
```

Crucial point: `More`'s constructor receives a **lambda**. It does not invoke the lambda right away; calling `get()` is the driver's responsibility.

### Immutability Does Not Fully Imply Purity

`record More<T>(Supplier<...>)` holds a final reference to a `Supplier`. Yet the `Supplier` might capture a mutable bean or perform I/O. **Immutability of the wrapper does not guarantee purity of the deferred computation**.

A trampoline suited for a functional core should use thunks with clear value-based logic rather than uncontrolled dependence on external mutable state.

## 8. Driver Loop: The Key to Stack Safety

Inside a driver, we hold a **local variable** for the current state:

```java
// Pseudocode illustrating the mechanism:
Bounce<T> current = initial;

while (current is More) {
    current = current.thunk().get();
}

return current.value();
```

This is **pseudocode**, not valid Java syntax. In the lab section, we will build a working Java 17 implementation without unchecked generic casts.

### Why Does the Loop Matter?

Suppose step k returns a `More` containing a thunk for step k+1.

1. Driver calls `thunk.get()`.
2. The thunk performs **one unit** of work and **returns the next Bounce**.
3. The thunk completes; its stack frame returns to the driver.
4. The driver reassigns the local variable `current`.
5. The driver repeats.

There is no `f(n)` waiting on `f(n-1)` waiting on `f(n-2)` on the call stack.

### A Subtle Point

There may be \(10^6\) steps, yet during each iteration the driver holds **only one running step**, provided code inside the step does not itself recurse deeply. **Stack memory for the orchestration chain** stays \(O(1)\) relative to step count; heap and total runtime are not necessarily \(O(1)\).

## 9. Thunk: Deferral Is Mandatory

**Wrong:** constructing `More` while still executing recursion eagerly:

```java
// Conceptually wrong, does not defer the recursive call:
static Bounce<Long> wrong(long n, long acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    Bounce<Long> alreadyComputed =
        wrong(n - 1, Math.addExact(acc, n));

    return new More<>(() -> alreadyComputed);
}
```

`wrong` calls itself before constructing `More`. For large `n`, it still overflows the stack.

**Correct:** keep the next call inside the `Supplier`:

```java
static Bounce<Long> sumStep(long n, long acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    return new More<>(() ->
        sumStep(n - 1, Math.addExact(acc, n))
    );
}
```

Here `sumStep(n-1,...)` **runs only when the driver calls `thunk.get()`**.

### Contrast with Eager Argument Evaluation

`new More<>(() -> sumStep(...))` defers the lambda body. But if you write:

```java
long nextAcc = Math.addExact(acc, n);
return new More<>(() -> sumStep(n - 1, nextAcc));
```

the addition `nextAcc` executes **immediately in the current step**; only the call to `sumStep` is deferred. Both designs can be valid, though **arithmetic error timing** and thunk creation costs differ. Be clear about what sits **outside vs. inside the lambda**.

## 10. Trampoline for Summing 1 to n

Transforming:

```text
sumTail(n, acc)
  if n == 0 -> acc
  if n > 0  -> sumTail(n-1, acc+n)
```

into:

```text
sumBounce(n, acc)
  if n == 0 -> Done(acc)
  if n > 0  -> More(() -> sumBounce(n-1, acc+n))
```

Example `sumBounce(4,0)`:

```text
More(() -> sumBounce(3,4))
More(() -> sumBounce(2,7))
More(() -> sumBounce(1,9))
More(() -> sumBounce(0,10))
Done(10)
```

Each step expresses the **remaining work**, without implicitly retaining a chain of stack frames.

### Return Value Remains Unchanged

On valid inputs without overflow:

\[
run(sumBounce(n,0))=\sum_{k=1}^{n} k.
\]

A trampoline changes the **execution strategy**, and should never change the computed value.

## 11. Trampoline Does Not Improve Algorithmic Complexity

`sumBounce` still traverses `n` steps:

- Time: \(O(n)\).
- Auxiliary stack space for orchestration: \(O(1)\) with respect to `n` under a proper iterative driver.
- Can allocate up to \(O(n)\) `More`/closure objects **in total allocations**, though older steps become GC-eligible rather than all coexisting.
- Live heap at any moment depends on closure captures, runtime, GC, and associated data structures.

By contrast, for `long` inputs and proper arithmetic rules, the formula:

\[
S(n)=\frac{n(n+1)}{2}
\]

runs in \(O(1)\) high-level operations within controlled numeric bounds. If you only need the sum of a sequence, that can be a better algorithmic solution than a trampoline.

**Trampolines solve stack consumption, not mathematical algorithmic complexity.**

## 12. Factorial with BigInteger: Values Not Limited by `long`

Factorial:

\[
n!=n(n-1)\dots 2\cdot1,\qquad 0!=1.
\]

Direct pure recursion:

```java
static java.math.BigInteger factorialDirect(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    if (n == 0) {
        return java.math.BigInteger.ONE;
    }

    return java.math.BigInteger.valueOf(n)
        .multiply(factorialDirect(n - 1));
}
```

This is right for small `n`, but the recursive call is not in tail position and has \(O(n)\) stack depth.

### Accumulator

```java
import java.math.BigInteger;

static Bounce<BigInteger> factorialStep(
        int n, BigInteger acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    return new More<>(() ->
        factorialStep(
            n - 1,
            acc.multiply(BigInteger.valueOf(n))
        )
    );
}
```

`BigInteger` is immutable, so `acc.multiply(...)` returns a new value. No shared accumulator needs mutation.

### Large-Number Cost Still Remains

For very large `n`, the digit count of \(n!\) grows rapidly; multiplying large integers consumes time and heap. A trampoline cannot give factorial **constant total memory**—it only controls the **call stack of step transitions**.

## 13. Mutual Recursion: Even / Odd

Two functions can call each other:

\[
even(0)=true,\qquad odd(0)=false
\]

\[
even(n)=odd(n-1),\qquad odd(n)=even(n-1).
\]

Direct code:

```java
static boolean evenDirect(long n) {
    return n == 0 || oddDirect(n - 1);
}

static boolean oddDirect(long n) {
    return n != 0 && evenDirect(n - 1);
}
```

**Note:** these direct versions are only meaningful as illustrations for `n≥0`; for negative `n`, they have no matching base case and behave erroneously or fail to terminate. Public APIs must validate first.

Trampoline:

```java
static Bounce<Boolean> evenStep(long n) {
    if (n == 0) {
        return new Done<>(true);
    }
    return new More<>(() -> oddStep(n - 1));
}

static Bounce<Boolean> oddStep(long n) {
    if (n == 0) {
        return new Done<>(false);
    }
    return new More<>(() -> evenStep(n - 1));
}
```

The `evenStep → oddStep → evenStep` transitions all live **inside thunks**. The driver executes each one and returns to the loop. This demonstrates that trampolines work not only for **self-recursion**, but also handle **mutual recursion** via the same mechanism.

### Properties to Preserve

For \(n\ge0\):

\[
run(evenStep(n))=\text{true}\iff n\bmod 2=0.
\]

\[
run(oddStep(n))=\neg run(evenStep(n)).
\]

Do not use this in production to test parity when `n % 2` or bitwise operations are clearer and \(O(1)\). This example illustrates multiple functions returning deferred steps.

## 14. Non-Tail Recursion: A Different Problem

Consider Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2).
\]

Recursive implementation:

```java
static long fibDirect(int n) {
    if (n <= 1) {
        return n;
    }

    return Math.addExact(
        fibDirect(n - 1),
        fibDirect(n - 2)
    );
}
```

At each node, **two child branches** must be computed and added. You cannot simply write:

```java
return new More<>(() -> fibDirect(n - 1));
```

because that **drops the `n-2` branch and the addition**.

### Solution When the Computation Can Change Form

Fibonacci can be rewritten with accumulators:

```text
fibTail(steps, a, b)
  if steps == 0 -> Done(a)
  if steps > 0  -> More(
      () -> fibTail(steps-1, b, a+b))
```

This replaces branching recursion with **a linear sequence of states** and computes Fibonacci in \(O(n)\) additions instead of exponential calls.

### What If the Formula Cannot Be Easily Rewritten?

For ASTs, parser trees, or algorithms with multiple steps awaiting child results, you must explicitly represent **pending work** using *continuations* or *explicit frames/worklists*, letting the driver advance step by step. A simple `Done/More` trampoline **does not automatically make arbitrary recursion stack-safe**.

## 15. What Is a Continuation?

A **continuation** describes "what happens next after the current step returns a result."

In this example:

```java
return 1 + countNodes(left) + countNodes(right);
```

while processing `left`, the program still needs to:

1. Obtain the count for `left`;
2. Obtain the count for `right`;
3. Add 1 and both results.

With direct recursion, the Java **call stack** quietly holds that pending work. To remove reliance on stack frames, we must **reify the remaining work as data**, such as a node in a `Deque<Frame>` or an immutable `Pending` list.

### Model

```text
Implicit call stack:
  wait for right
  wait for addition
  wait to return result

Explicit continuation:
  Frame(remainingRight, partialLeft, parentFrame)
```

A trampoline does not erase the need to store continuations; it only **moves where and how they are stored** so they do not depend on the Java stack.

## 16. CPS (Continuation-Passing Style) and the Stack Trap

CPS adds a parameter saying "what to do with the result."

Instead of:

```java
static long square(long n) {
    return Math.multiplyExact(n, n);
}
```

one might sketch:

```java
static <R> R squareCps(
        long n,
        java.util.function.LongFunction<R> continuation) {
    return continuation.apply(
        Math.multiplyExact(n, n)
    );
}
```

However, **passing continuations as lambdas is not enough to avoid stack overflow**. Consider a chain like:

```java
// Anti-pattern illustration: k nests across every level.
static Bounce<Long> naiveCps(
        long n,
        java.util.function.LongUnaryOperator k) {
    if (n == 0) {
        return new Done<>(k.applyAsLong(0));
    }

    return new More<>(() ->
        naiveCps(
            n - 1,
            result -> k.applyAsLong(
                Math.addExact(n, result)
            )
        )
    );
}
```

The driver steps down to the base case with a steady call stack, **but** when `k.applyAsLong(0)` is invoked, thousands of nested continuations call each other **directly**, still overflowing the stack.

### Solutions

- Reify continuations into **data frames** consumed one by one by the driver; or
- Use a trampoline supporting `flatMap`/`Bind` with a **genuinely stack-safe interpreter**; or
- Refactor the algorithm into tail recursion with an accumulator when the math allows.

This is a critical boundary between **writing CPS callbacks** and **building a genuinely stack-safe continuation execution engine**.

## 17. Direct Loop vs. Trampoline

Sometimes the best answer in Java is just `while`:

```java
static long sumLoop(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    long acc = 0L;

    while (n > 0) {
        acc = Math.addExact(acc, n);
        n--;
    }

    return acc;
}
```

Advantages:

- No call stack growth;
- Little or no per-step `More`/`Supplier` allocation;
- Easy to read for a small loop;
- Easy to profile and debug.

### When a Trampoline Pays Off

- You want to model a **multi-step computation protocol** as values.
- **Multiple mutually recursive functions** should share one driver.
- You want a single control point for **step budgets, cancellation, tracing, or scheduling**.
- You want a declarative recursive style without relying on TCO.
- You want to extend an interpreter/DSL/continuation into an explicit **stepping machine**.

### Avoid Forcing Trampolines

If a simple `for`/`while` expresses intent more clearly, introducing ADTs, closures, and a driver merely to avoid a loop makes the code unnecessarily complex and slower.

## 18. A Trampoline Is Not Asynchronous Programming

A simple driver:

```java
while (!current.isDone()) {
    current = current.advance();
}
```

runs **synchronously** on the current thread. It does **not**:

- Spawn another thread;
- Yield control to an event loop;
- Turn file/DB/network reads into non-blocking operations;
- Distribute computation across multiple cores;
- Provide backpressure or network-level cancellation.

### What If a Thunk Performs Blocking I/O?

```java
return new More<>(() -> {
    var response = blockingHttpClient.call();
    return new Done<>(response);
});
```

This is **application pseudocode**, not runnable Java SE: `blockingHttpClient` is undefined. Inside `thunk.get()`, the thread remains **blocked** until I/O finishes.

Trampolines address **call stack depth**, not thread responsiveness during I/O waits.

### Time-Sliced Schedulers

One can build an advanced scheduler that executes a batch of steps before yielding, but that requires its own task/thread/event-loop management, cancellation, and error policies. `Done/More` is a **potential building block**, not those capabilities out of the box.

## 19. Distinguishing Stack Frames from Heap Data

In discussions about trampolines, the word "stack" can mean two distinct things:

1. **Java call stack:** region storing active method invocations. Too deep a call stack causes `StackOverflowError`.
2. **Explicit stack / worklist:** data structures such as `Deque<Frame>` or immutable linked lists allocated on the heap to remember unfinished work.

A trampoline shrinks the **call stack**, yet for tree algorithms needing to remember unvisited branches, we still store a **worklist**.

```text
Direct tree recursion:
Java call stack:
  visit(root)
    visit(left)
      visit(left.left)
        ...

Trampoline + explicit worklist:
Java call stack:
  driver -> nextStep -> return

Heap:
  Pending(nodeA, Pending(nodeB, Pending(...)))
```

### No Magic Information Erasure

To traverse a branching tree without losing data, the algorithm must remember pending branches. Moving that information from the call stack to the heap **still uses memory**. The difference lies in **control, allocation behavior, and resource limits**.

## 20. Immutable Worklist Representation for Trees

Suppose a binary tree:

```text
IntTree =
    Tip
  | Branch(value, left, right)
```

We use a list of pending tasks:

```text
Work =
    NoWork
  | WorkItem(tree, rest)
```

This is also a recursive type. `WorkItem` holds a tree to inspect along with the remaining work.

### Each Step Processes One Work Item

If `Work` is empty → `Done(count)`.

If the head of `Work` is `Tip` → discard this item and return `More` for the rest.

If the head of `Work` is `Branch` → increment count, prepend `left` and `right` onto `Work`, and return `More`.

```mermaid
flowchart TD
  A["WorkItem(tree, rest)"] --> B{"Is Tree a Tip?"}
  B -->|Yes| C["More(() -> step(rest, count))"]
  B -->|No, Branch| D["Push left + right onto Work"]
  D --> E["More(() -> step(newWork, count+1))"]
  F["NoWork"] --> G["Done(count)"]
```

The driver remains **unaware** of what kind of tree is processed: it only loops through `More` until `Done`. Tree logic lives in `step`.

### Why Immutability Helps

Each new `Work` can be constructed from fresh `WorkItem`s sharing the old `rest` tail without mutating it. This lets states be modeled and step-tested as values, at the trade-off of object allocations.

## 21. Prerequisites for a Genuinely Stack-Safe Driver

A `while`-based driver is necessary, but not sufficient. Verify:

- **Do not call `step(n-1)` eagerly before constructing `More`.**
- **Do not invoke `run(...)` inside a thunk** on every step, which nests drivers.
- **Do not use `flatMap`/`map` implementations that recurse deeply when unwrapping.**
- **Do not build continuation chains that eventually invoke one another via Java stack frames.**
- **Do not invoke another deep recursive operation** (like `serializeTree`) inside a step on very deep structures unchecked.
- **Do not invoke auto-generated `toString`/`equals`/`hashCode`** on extremely deep record graphs while tracing if they recurse too.
- **Can the source data contain cycles?** If so, track `visited` or define stopping rules.
- **Does the driver enforce a step budget?** Otherwise, non-terminating computations run forever.

### Verification Question

> When the driver calls `More.advance()`, does that call **return the next Bounce within a bounded stack depth that does not grow with prior step counts**?

If the answer is **yes for every step**, the trampoline is grounded to achieve stack safety for its orchestration chain.

## 22. The Naive `flatMap` Trap

Because `Bounce<T>` represents a computational context, you may want to write:

```java
// API idea, not yet a stack-safe implementation:
Bounce<B> flatMap(
    Bounce<A> source,
    Function<A, Bounce<B>> continuation
)
```

A common mistake is writing `flatMap` recursively to "unwrap" steps:

```java
// Anti-pattern pseudocode:
flatMap(More(next), f) =
    More(() -> flatMap(next(), f))

flatMap(Done(value), f) =
    f(value)
```

This pseudocode works for **one bind layer**, but if `flatMap` is nested or chained deeply, execution can build nested `flatMap` invocations or hard-to-control continuation allocation. **Never advertise a `flatMap` as stack-safe merely because it wraps calls in `More`.**

### Want a Stack-Safe Trampoline Monad?

A full design typically adds a `Bind(source, continuation)` variant or an **execution machine holding an explicit continuation stack**. The interpreter must **loop rather than call the interpreter recursively** upon encountering nested `Bind`s.

Conceptually:

```text
Trampoline =
    Pure(value)
  | Suspend(thunk)
  | Bind(source, continuation)

run:
  current = initial
  pending = explicit stack of continuations
  while true:
    if Pure -> apply next pending continuation or return result
    if Suspend -> step to next thunk
    if Bind -> push continuation onto pending, enter source
```

This is **conceptual pseudocode**, not a guaranteed Java implementation. Building a genuinely stack-safe generic `flatMap` requires careful type handling, call ordering, and a continuation stack; within the scope of this lesson, the `Done/More` model with explicit drivers and state machines is easier to verify.

## 23. Trampolines and Functor/Monad: Proper Relationship

In functional programming:

- **Functor:** maps a function over a value inside a context while keeping the context structure, typically via `map`.
- **Monad:** composes computations whose results determine the next computation, typically via `flatMap`/`bind`.
- **Trampoline:** a data structure describing **a computation split into multiple steps** together with an interpreter that runs them.

A trampoline can expose a Functor/Monad API, yet the names `map`/`flatMap` **do not prove** stack safety on their own. You must examine the interpreter's **implementation** and side-effect rules/constraints.

### Separate Two Aspects

1. **Value semantics:** applying `map`/`flatMap` yields equivalent result values.
2. **Execution strategy:** running a chain of one million `Bind` steps without growing the call stack.

An API can succeed at (1) while failing at (2). That distinction matters when selecting a trampoline library.

## 24. Step Budgets: Handling Non-Terminating Computations

A trampoline might receive a thunk that always returns `More`:

```java
static Bounce<Integer> forever() {
    return new More<>(() -> forever());
}
```

The driver never reaches `Done`. Even though the call stack stays flat, the program can burn CPU forever and allocate endlessly.

### Step Budget

A safer driver can accept `maxSteps`:

```text
steps = 0
while current is not Done:
    if steps >= maxSteps:
        report StepLimitExceeded
    current = current.advance()
    steps++
return current.result()
```

**Step budget** counts how many times the driver is allowed to transition from **More to the next step**, not necessarily the number of data nodes or machine operations. Each thunk may perform arbitrarily much work; thus, the budget is an **orchestration limit**, not an accurate CPU timer.

### Contract Edge Cases to Specify

- `maxSteps=0` and input is already `Done` → return the result immediately.
- `maxSteps=0` and input is `More` → reject before invoking the thunk.
- Result requires one million steps → budget must allow at least one million transitions.
- When hitting the limit, report an explicit failure rather than returning partial progress as a valid result.

## 25. Early Cancellation Is a Separate Contract

An application may want to abort processing when a user cancels or a request expires.

With the driver:

```java
while (!current.isDone()) {
    if (cancelSignal.getAsBoolean()) {
        throw new java.util.concurrent.CancellationException(
            "Trampoline cancelled"
        );
    }

    current = current.advance();
}
```

This is a **design snippet**, assuming `cancelSignal` of type `BooleanSupplier` and `current` of type `Bounce<T>` with `isDone/advance` as in the lab.

### Key Limitations

- Signal checks only occur **between two steps**. If one thunk runs slowly or blocks on I/O, cancellation **cannot interrupt that thunk midway**.
- If the signal is read across threads, use a **proper synchronization primitive** like `AtomicBoolean` or `volatile`, not an unsynchronized mutable boolean.
- Cancelling a pure computation with no external writes only discards wasted work. If a thunk has performed I/O, **cancellation does not automatically undo side effects**.
- If resumption is needed, define a continuation state with an explicit contract and ownership checks; do not assume arbitrary `Supplier`s can be safely serialized or replayed.

## 26. Errors and Exceptions Inside Thunks

A thunk can throw an exception:

```java
return new More<>(() ->
    sumStep(n - 1, Math.addExact(acc, n))
);
```

If `Math.addExact` overflows, the driver receives `ArithmeticException` when invoking the thunk. Stack safety **does not make computations succeed automatically**.

### Common Error Sources

| Source | Example | Phase |
|---|---|---|
| **Validation** | `n<0` | Before creating `Bounce` or in the initial step |
| **Arithmetic/domain** | `Math.addExact` overflow | Inside a thunk |
| **Control** | Step budget/cancellation | Driver |
| **Infrastructure** | DB/HTTP inside thunk | Inside thunk, though no longer pure |

### Exception or Result?

You can design:

```text
Outcome<T> =
    Completed(value: T)
  | InvalidInput(reason)
  | ArithmeticFailure(details)
  | BudgetExceeded(steps)
  | Cancelled
```

A `sealed interface Outcome<T>` turns errors into **values**; the driver can return `Outcome` rather than throwing exceptions. That aligns with `Result/Either` thinking, though it requires defining failure cases explicitly and preserving root causes.

In the lab, we throw exceptions for validation/budget because the focus is the **trampoline mechanism**, and tests verify specific error branches. Not every exception must be wrapped into a monad.

## 27. Trampolines and Callbacks with Side Effects

A thunk might log, increment counters, or emit events. In that case, invocation counts, ordering, and retry semantics matter.

Example:

```java
static Bounce<Integer> loggingStep(int n) {
    if (n == 0) {
        return new Done<>(0);
    }

    return new More<>(() -> {
        System.out.println("step " + n);
        return loggingStep(n - 1);
    });
}
```

If the driver runs to `Done`, logs appear as `n,n-1,...,1` once per transition. However, if it:

- Stops due to budget;
- Cancels mid-way;
- Calls `run` twice on the same `Bounce`;
- Retries the whole computation after failure;

then the number of log lines can differ.

### Do Not Confuse a Thunk with an "Exactly-Once Task"

`Supplier<Bounce<T>>` does **not guarantee single invocation** by API contract. A driver typically invokes each `More` once per run, yet callers can retain references or re-run them. If thunks trigger payments, emails, or audits, appropriate idempotency or transaction protocols are required.

**Good design:** keep value computations inside the pure core trampoline, returning **data results/commands**. Let the shell perform I/O under its own policy.

## 28. Correctness: Proving via State Invariants

A trampoline is easy to verify when every state satisfies a clear invariant.

Consider `sumStep(n, acc)` starting at `(N, 0)`. At every step:

\[
acc+\sum_{k=1}^{n}k=\sum_{k=1}^{N}k
\]

in exact integer arithmetic, barring overflow.

Transition step:

\[
(n,acc)\rightarrow(n-1,acc+n)
\]

preserves the invariant, because:

\[
acc+n+\sum_{k=1}^{n-1}k
=acc+\sum_{k=1}^{n}k.
\]

When \(n=0\), the remaining sum is 0, so `acc` is the exact desired result.

### Three Verification Conditions

1. **Valid initialization:** `(N,0)` satisfies the invariant.
2. **Preservation:** every `More` transitions to a state still satisfying the invariant.
3. **Termination:** for \(N\ge0\), every step decreases `n` by one down to 0.

Trampolines do not alter this proof; they only change **how the steps execute**. That is why you should design clean, explainable pure state transitions before adding logging, cancellation, or optimization.

## 29. Constant Call Stack Does Not Mean O(1) Heap

Several distinct claims must be separated:

- **True under proper design:** the driver does not keep a call stack proportional to the number of `More` steps.
- **Not automatically true:** the program uses zero extra memory as step count grows.
- **Not automatically true:** the computation completes in finite time.
- **Not automatically true:** huge inputs never numerically overflow.
- **Not automatically true:** all thunks are side-effect-free.
- **Not automatically true:** state is saveable/serializable merely because `Bounce` is a record.

### Heap Cost Sources

```text
[Driver state]
    |
    +-- current Bounce
    +-- Supplier / captured values
    +-- Pending worklist on heap (when processing trees)
    +-- intermediate BigInteger / collections / AST
    +-- logging/tracing/cancellation metadata
```

A well-written trampoline allows **old step objects to become unreachable** once the driver advances, letting GC reclaim them. But if thunks capture entire histories or nested continuation structures, retained heap can still grow with depth. **Analyzing closure captures and object lifetimes is essential.**

## 30. Is Re-Running a Bounce Safe?

If a `More` holds a pure thunk over immutable values, calling it multiple times returns value-equivalent `Bounce`s. However, the `Supplier` interface **does not enforce** this.

```java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Bounce<Integer> state = new More<>(
    () -> new Done<>(counter.incrementAndGet())
);
```

Running `state` twice yields 1 and 2. Trampolining does not turn a stateful thunk into a pure computation.

### Classification for System Design

- **Replayable pure description:** steps touch only immutable values and can safely recompute results.
- **One-shot computation:** steps depend on streams, connections, transactions, or single-use resources.
- **Effectful computation:** requires defined retry, idempotency, timing, and ownership policies.

Never label a computation "resumable/replayable" unless that property is explicitly designed.

## 31. Thread Safety and Data Publication

A pure trampoline computation over immutable values **can be used across contexts** without mutating shared state. However, that does not automatically make every `Supplier` safe to run concurrently.

Risk example:

```java
List<String> mutable = new java.util.ArrayList<>();

Bounce<Integer> state = new More<>(
    () -> new Done<>(mutable.size())
);
```

If another thread modifies the `List` while the thunk reads it, the outcome depends on external state. On an unsynchronized `ArrayList`, concurrent read/write has no consistent snapshot guarantee.

### Safe Publication

When passing a `Bounce` across threads, establish an appropriate happens-before relationship (queues/concurrent structures/`volatile`/`synchronized`...) and ensure captured values are safely constructed. Having `record` final fields **does not make referenced objects immutable**.

### Parallel Execution?

A simple trampoline has **one current state** and **one driver**; executing steps concurrently across threads violates sequential state ordering. Parallelism requires modeling independent tasks, merge operations, and explicit scheduling policies—not dropping `parallelStream` onto thunks.

## 32. Reading Traces to Understand Execution Timing

Suppose:

```java
static Bounce<Integer> countdown(int n) {
    if (n == 0) {
        return new Done<>(0);
    }

    return new More<>(() -> countdown(n - 1));
}
```

Calling `countdown(3)` **only constructs the initial state**, without executing all steps. If a driver counts steps:

| Iteration | Current Before Step | Thunk Produces Next State |
|---|---|---|
| Initial | `More(countdown(2))` | Not run yet |
| 1 | `More(countdown(2))` | `More(countdown(1))` |
| 2 | `More(countdown(1))` | `More(countdown(0))` |
| 3 | `More(countdown(0))` | `Done(0)` |
| Done | `Done(0)` | Returns 0 |

**Driver step count:** 3 (matching `n`). `Done` does not count as a step transition against the budget in our lab contract.

### Testing n = 0

`countdown(0)` immediately returns `Done(0)`; a driver with `maxSteps=0` still returns 0 without running any thunk.

## 33. Cases Where a Trampoline Cannot Help

1. **Recursion happening inside one step:** a thunk calls a deep recursive method.
2. **Nested continuations:** at the end, a chain of a thousand callbacks calls itself synchronously.
3. **Heavy single-step work:** each thunk executes a long computation or blocking I/O.
4. **Cyclic graphs without stopping rules:** steps loop forever without producing `Done`.
5. **Exponential-state algorithms:** trampolines do not fix algorithmic complexity.
6. **Heap exhaustion:** input/output/continuation memory can still run out.
7. **Stack overflow outside the trampoline:** deep recursion inside a logger, serializer, comparator, or `record.toString`.
8. **Arithmetic errors:** `Math.*Exact` still throws on overflow.
9. **I/O failures:** DB/network calls do not magically succeed by stepping.
10. **Data races:** shared mutable captures still race.

**A trampoline is a tool to control *call depth*, not a universal fix for complexity, semantic bugs, or operational reliability.**

## 34. Java 17 Lab: Designing a Working Trampoline

The lab demonstrates five scenarios:

1. **Sum 1..n:** converts tail recursion into `More` steps.
2. **Factorial:** uses `BigInteger` and an immutable accumulator.
3. **Mutually recursive even/odd:** two functions yield steps to each other without nesting stack frames.
4. **Fibonacci:** turns branching recursion into a state machine with two accumulators.
5. **Counting a deep binary tree:** uses an **explicit worklist** for the two-branch problem, rather than mistaking wrapping old recursion in a thunk for stack elimination.

The driver also supports:

- `maxSteps`: limits next-step invocations;
- `BooleanSupplier`: cancellation between steps;
- `null` checks on returned states;
- typed `Done<T>` results;
- no recursion inside the driver itself.

### API Shape

```text
Bounce<T>
  isDone(): boolean
  advance(): Bounce<T>       valid only for More
  result(): T                valid only for Done

Done<T>(value)
More<T>(Supplier<Bounce<T>>)

run(initial, maxSteps, cancelSignal) -> T
```

Calling `advance`/`result` on the wrong variant throws a programming error. This polymorphic design lets the Java 17 driver run **without unchecked casts** from `More<?>` to `More<T>`.

## 35. Complete Program: `TrampolineLab.java`

Create `TrampolineLab.java`, requiring Java 17 or higher:

```java
import java.math.BigInteger;
import java.util.Objects;
import java.util.concurrent.CancellationException;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;

public class TrampolineLab {

    // ===== 1. Step representation types =====

    sealed interface Bounce<T> permits Done, More {
        boolean isDone();
        Bounce<T> advance();
        T result();
    }

    record Done<T>(T value) implements Bounce<T> {
        Done {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public boolean isDone() {
            return true;
        }

        @Override
        public Bounce<T> advance() {
            throw new IllegalStateException(
                "Done has no next step"
            );
        }

        @Override
        public T result() {
            return value;
        }
    }

    record More<T>(
            Supplier<Bounce<T>> thunk)
            implements Bounce<T> {

        More {
            Objects.requireNonNull(thunk, "thunk");
        }

        @Override
        public boolean isDone() {
            return false;
        }

        @Override
        public Bounce<T> advance() {
            return Objects.requireNonNull(
                thunk.get(),
                "Thunk returned null"
            );
        }

        @Override
        public T result() {
            throw new IllegalStateException(
                "More has no final result"
            );
        }
    }

    static final class StepLimitExceeded
            extends RuntimeException {

        StepLimitExceeded(long maxSteps) {
            super("Step budget exceeded: " + maxSteps);
        }
    }

    // ===== 2. Stack-safe driver =====

    static <T> T run(
            Bounce<T> start,
            long maxSteps) {
        return run(start, maxSteps, () -> false);
    }

    static <T> T run(
            Bounce<T> start,
            long maxSteps,
            BooleanSupplier cancelSignal) {

        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(
            cancelSignal, "cancelSignal"
        );

        if (maxSteps < 0L) {
            throw new IllegalArgumentException(
                "Negative step budget"
            );
        }

        Bounce<T> current = start;
        long steps = 0L;

        while (!current.isDone()) {
            // Check cancellation before executing step.
            if (cancelSignal.getAsBoolean()) {
                throw new CancellationException(
                    "Computation cancelled"
                );
            }

            // Do not invoke thunk once budget is exhausted.
            if (steps >= maxSteps) {
                throw new StepLimitExceeded(maxSteps);
            }

            // Thunk runs and RETURNS before the next loop iteration.
            current = current.advance();
            steps++;
        }

        return current.result();
    }

    // ===== 3. Sum from 1 to n =====

    private static Bounce<Long> sumStep(
            long remaining,
            long accumulator) {

        if (remaining == 0L) {
            return new Done<>(accumulator);
        }

        return new More<>(() ->
            sumStep(
                remaining - 1L,
                Math.addExact(
                    accumulator, remaining
                )
            )
        );
    }

    static long sumTo(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(sumStep(n, 0L), n);
    }

    // ===== 4. Factorial =====

    private static Bounce<BigInteger> factorialStep(
            int remaining,
            BigInteger accumulator) {

        if (remaining == 0) {
            return new Done<>(accumulator);
        }

        return new More<>(() ->
            factorialStep(
                remaining - 1,
                accumulator.multiply(
                    BigInteger.valueOf(remaining)
                )
            )
        );
    }

    static BigInteger factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(
            factorialStep(n, BigInteger.ONE),
            n
        );
    }

    // ===== 5. Mutually recursive even / odd =====

    private static Bounce<Boolean> evenStep(long n) {
        if (n == 0L) {
            return new Done<>(true);
        }

        return new More<>(() -> oddStep(n - 1L));
    }

    private static Bounce<Boolean> oddStep(long n) {
        if (n == 0L) {
            return new Done<>(false);
        }

        return new More<>(() -> evenStep(n - 1L));
    }

    static boolean isEven(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(evenStep(n), n);
    }

    static boolean isOdd(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(oddStep(n), n);
    }

    // ===== 6. Fibonacci with accumulated state =====

    private static Bounce<BigInteger> fibStep(
            int remaining,
            BigInteger current,
            BigInteger next) {

        if (remaining == 0) {
            return new Done<>(current);
        }

        return new More<>(() ->
            fibStep(
                remaining - 1,
                next,
                current.add(next)
            )
        );
    }

    static BigInteger fibonacci(int n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(
            fibStep(
                n,
                BigInteger.ZERO,
                BigInteger.ONE
            ),
            n
        );
    }

    // ===== 7. Immutable binary tree =====

    sealed interface IntTree
            permits EmptyTree, Node {}

    record EmptyTree() implements IntTree {}

    record Node(
            int value,
            IntTree left,
            IntTree right) implements IntTree {

        Node {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    // Worklist is an immutable recursive ADT.
    sealed interface Work
            permits NoWork, WorkItem {}

    record NoWork() implements Work {}

    record WorkItem(
            IntTree tree,
            Work rest) implements Work {

        WorkItem {
            Objects.requireNonNull(tree, "tree");
            Objects.requireNonNull(rest, "rest");
        }
    }

    private static Bounce<Long> countTreeStep(
            Work pending,
            long count) {

        if (pending instanceof NoWork) {
            return new Done<>(count);
        }

        WorkItem item = (WorkItem) pending;
        IntTree tree = item.tree();

        if (tree instanceof EmptyTree) {
            // Skip Empty and advance to remaining work.
            return new More<>(() ->
                countTreeStep(item.rest(), count)
            );
        }

        Node node = (Node) tree;

        // Prepend left before right onto worklist.
        Work next = new WorkItem(
            node.left(),
            new WorkItem(
                node.right(),
                item.rest()
            )
        );

        return new More<>(() ->
            countTreeStep(
                next,
                Math.addExact(count, 1L)
            )
        );
    }

    static long treeSize(
            IntTree root,
            long maxSteps) {

        Objects.requireNonNull(root, "root");

        return run(
            countTreeStep(
                new WorkItem(
                    root,
                    new NoWork()
                ),
                0L
            ),
            maxSteps
        );
    }

    static IntTree sampleTree() {
        // Root 1, left 2, right 3; 3 has left child 4.
        return new Node(
            1,
            new Node(
                2, new EmptyTree(), new EmptyTree()
            ),
            new Node(
                3,
                new Node(
                    4, new EmptyTree(), new EmptyTree()
                ),
                new EmptyTree()
            )
        );
    }

    static IntTree deepTree(int depth) {
        if (depth < 0) {
            throw new IllegalArgumentException(
                "Negative depth"
            );
        }

        IntTree tree = new EmptyTree();

        // Build deep skewed tree iteratively.
        for (int i = 0; i < depth; i++) {
            tree = new Node(
                i,
                tree,
                new EmptyTree()
            );
        }

        return tree;
    }

    public static void main(String[] args) {
        System.out.println(sumTo(1_000_000L));
        // 500000500000

        System.out.println(
            factorial(100).toString().length()
        );
        // 158 digits

        System.out.println(isEven(1_000_001L));
        // false

        System.out.println(isOdd(1_000_001L));
        // true

        System.out.println(
            fibonacci(1000).toString().length()
        );
        // 209 digits

        System.out.println(
            treeSize(sampleTree(), 100L)
        );
        // 4 nodes

        IntTree deep = deepTree(30_000);

        System.out.println(
            treeSize(deep, 100_000L)
        );
        // 30000

        // Done needs no step transition.
        System.out.println(
            run(new Done<>(42), 0L)
        );
        // 42

        // More requires at least one unit of budget.
        try {
            run(
                new More<>(() -> new Done<>(42)),
                0L
            );
        } catch (StepLimitExceeded expected) {
            System.out.println("step limit");
        }
        // step limit
    }
}
```

### Why Does the Driver Avoid Growing the Call Stack?

The driver invokes `advance()` to retrieve the next state. `advance()` invokes `thunk.get()`, the thunk performs **one step** and **returns**. `advance()` finishes before the next loop iteration. There is no chain of Java calls `sumStep(n)` waiting on `sumStep(n-1)`.

The wrappers `sumTo`, `factorial`, `fibonacci`, and `treeSize` invoke `run` **once** at the entry point. Each internal step returns `More` or `Done` without nesting calls to `run`.

### Why Choose Polymorphic Methods?

Java 17 supports `sealed` and `record`, though runtime generic pattern matching has limits due to type erasure. A `Bounce<T>` interface with `isDone/advance/result` lets the driver **preserve `T`** without casting `More<?>` to `More<T>`. Only the driver calls `advance()` on `More` and `result()` on `Done`, guarded by `isDone()`.

### Why Does the Tree Part Need a Worklist?

A tree has **two branches to traverse**. Simply returning `new More<>(() -> countTreeStep(left,...))` drops the right branch. `WorkItem` keeps pending tasks **as heap data**, rather than inside recursive stack frames.

## 36. Lab Complexity and Step-Count Analysis

| Function | Time by Steps / Data Size | Additional Java Call Stack | Data and Allocations |
|---|---|---|---|
| `sumTo(n)` | \(O(n)\) | \(O(1)\) in `n` | `More`/thunk per step |
| `factorial(n)` | `n` big-integer multiplications | \(O(1)\) in `n` | New `BigInteger` per product |
| `isEven/isOdd(n)` | \(O(n)\) | \(O(1)\) in `n` | `More`/thunk per step |
| `fibonacci(n)` | `n` big-integer additions | \(O(1)\) in `n` | Two accumulated `BigInteger`s |
| `treeSize(tree,budget)` | \(O(n)\) for finite trees | \(O(1)\) for driver/steps | Worklist \(O(h)\) for DFS |
| `deepTree(depth)` | \(O(depth)\) | \(O(1)\) | \(O(depth)\) nodes |

The `factorial` and `fibonacci` rows do not claim \(O(n)\) bit complexity: **`BigInteger` addition/multiplication cost grows with digit count**. `treeSize` counts **node occurrences** along tree branches; if two branches share an object in a DAG, it can be counted twice.

### Budget for `treeSize`

A finite binary tree with \(n\) nodes and two child slots per node expands into \(n+1\) `Empty` cases. The number of `More` transitions in the lab is typically:

\[
n+(n+1)=2n+1.
\]

For `deepTree(30_000)`, \(60\,001\) transitions are needed. `maxSteps=100_000` is enough; this does **not** claim `treeSize` uses constant heap for all trees.

## 37. Why Is Counting a Deep Tree Still Stack-Safe?

Whenever a `Node` is processed:

1. Construct `WorkItem(left,WorkItem(right,rest))`.
2. Return `More(() -> countTreeStep(next,count+1))`.
3. The driver waits until the next iteration before invoking the thunk.
4. `countTreeStep(left)` and `countTreeStep(right)` never nest on the same Java stack.

`Work` stores pending branches on the heap. Under binary DFS, maximum pending frames scale with depth \(h\); on skewed trees, total nodes can be huge while the program still needs no correspondingly deep Java call stack.

### Limitations to State Clearly

- `countTreeStep` processes only **one worklist item** at a time.
- No nested `run` inside thunks.
- No deep recursive `tree.toString()` when tracing.
- No `visited` tracking because the lab constructs finite trees; cyclic graphs require dedicated handling.
- Trees with shared references are still counted by **occurrence**, not distinct identity.

A **local iterative DFS with `ArrayDeque`** can be faster and simpler for pure tree counting. A trampoline is helpful here because it models **continuations and step-by-step orchestration**.

## 38. Controlling Limits and Cancellation in the Lab

With the driver:

```java
run(new Done<>(42), 0L); // 42
```

No transitions are required, so a budget of 0 is valid.

```java
run(
    new More<>(() -> new Done<>(42)),
    0L
);
```

Throws `StepLimitExceeded` **before executing the thunk**.

### Cancellation Signal

```java
var cancelled =
    new java.util.concurrent.atomic.AtomicBoolean(true);

try {
    TrampolineLab.run(
        new TrampolineLab.More<>(
            () -> new TrampolineLab.Done<>(99)
        ),
        10L,
        cancelled::get
    );
} catch (java.util.concurrent.CancellationException expected) {
    // Thunk was never invoked because it was cancelled.
}
```

This snippet assumes placement in the same package as `TrampolineLab` to access package-private nested records.

### Chosen Cancellation Policy

`cancelSignal` is checked when `current` is **not Done**, at the top of the loop. If computation is already `Done` before the loop begins, the driver returns the result even if the cancellation signal is true. If you want "cancellation always takes precedence," adjust the contract and check order.

A blocking thunk cannot be interrupted midway by the driver via `BooleanSupplier` alone. Timeout/cancellation support at the blocking I/O layer is required.

## 39. JUnit 5: Testing Values, Budgets, and Depth

JUnit 5 is an external dependency outside Java SE. The example below lives in `TrampolineLabTest.java` in the **same package** as `TrampolineLab` to access package-private nested types.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

class TrampolineLabTest {

    @Test
    void doneNeedsNoStepBudget() {
        Long value = TrampolineLab.run(
            new TrampolineLab.Done<>(42L), 0L
        );

        assertEquals(42L, value.longValue());
    }

    @Test
    void oneMoreRequiresOneBudgetUnit() {
        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(7)
            );

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.run(state, 0L)
        );

        Integer value = TrampolineLab.run(state, 1L);
        assertEquals(7, value.intValue());
    }

    @Test
    void sumsMatchSmallReferenceFormula() {
        for (long n = 0L; n <= 1000L; n++) {
            long expected = n * (n + 1L) / 2L;

            assertEquals(
                expected,
                TrampolineLab.sumTo(n)
            );
        }
    }

    @Test
    void oneMillionStepsProduceCorrectSum() {
        assertEquals(
            500_000_500_000L,
            TrampolineLab.sumTo(1_000_000L)
        );
    }

    @Test
    void factorialMatchesIndependentLoop() {
        BigInteger expected = BigInteger.ONE;

        for (int n = 0; n <= 100; n++) {
            if (n > 0) {
                expected = expected.multiply(
                    BigInteger.valueOf(n)
                );
            }

            assertEquals(
                expected,
                TrampolineLab.factorial(n)
            );
        }
    }

    @Test
    void evenAndOddMatchNumericParity() {
        for (long n = 0L; n < 100L; n++) {
            assertEquals(
                n % 2L == 0L,
                TrampolineLab.isEven(n)
            );

            assertEquals(
                n % 2L != 0L,
                TrampolineLab.isOdd(n)
            );
        }

        assertTrue(
            TrampolineLab.isEven(100_000L)
        );

        assertTrue(
            TrampolineLab.isOdd(100_001L)
        );
    }

    @Test
    void fibonacciMatchesAnIterativeReference() {
        BigInteger a = BigInteger.ZERO;
        BigInteger b = BigInteger.ONE;

        for (int n = 0; n <= 200; n++) {
            assertEquals(
                a,
                TrampolineLab.fibonacci(n)
            );

            BigInteger next = a.add(b);
            a = b;
            b = next;
        }

        assertEquals(
            209,
            TrampolineLab.fibonacci(1000)
                .toString()
                .length()
        );
    }

    @Test
    void treeSizeUsesWorklistForDeepTree() {
        assertEquals(
            4L,
            TrampolineLab.treeSize(
                TrampolineLab.sampleTree(), 100L
            )
        );

        int depth = 20_000;
        var deep = TrampolineLab.deepTree(depth);

        assertEquals(
            depth,
            TrampolineLab.treeSize(
                deep,
                2L * depth + 1L
            )
        );
    }

    @Test
    void zeroBudgetDoesNotRunThunk() {
        AtomicBoolean thunkRan = new AtomicBoolean();

        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> {
                    thunkRan.set(true);
                    return new TrampolineLab.Done<>(1);
                }
            );

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.run(state, 0L)
        );

        assertFalse(thunkRan.get());
    }

    @Test
    void cancellationIsCheckedBeforeNextThunk() {
        AtomicBoolean cancelled =
            new AtomicBoolean(true);

        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(123)
            );

        assertThrows(
            CancellationException.class,
            () -> TrampolineLab.run(
                state, 10L, cancelled::get
            )
        );
    }

    @Test
    void invalidInputsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.sumTo(-1L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.factorial(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.fibonacci(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.deepTree(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.isEven(-1L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.run(
                new TrampolineLab.Done<>(1),
                -1L
            )
        );
    }

    @Test
    void treeTraversalCanExhaustBudget() {
        var tree = TrampolineLab.sampleTree();

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.treeSize(tree, 2L)
        );
    }

    @Test
    void thunkReturningNullIsRejected() {
        TrampolineLab.Bounce<Integer> invalid =
            new TrampolineLab.More<>(() -> null);

        assertThrows(
            NullPointerException.class,
            () -> TrampolineLab.run(invalid, 1L)
        );
    }

    @Test
    void errorsInsideThunksRemainErrors() {
        TrampolineLab.Bounce<Long> invalid =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(
                    Math.addExact(Long.MAX_VALUE, 1L)
                )
            );

        assertThrows(
            ArithmeticException.class,
            () -> TrampolineLab.run(invalid, 1L)
        );
    }
}
```

### What Do These Tests Establish?

- `Done` returns a result without needing any step transition.
- `More` with budget 0 does not execute its thunk.
- Sum, factorial, even/odd, and Fibonacci match independent computation references over the chosen domains.
- Executing a large number of steps **does not retain stack frames proportional to step count** by design.
- Counting a deep tree does not recurse on the Java call stack.
- Cancellation and budgets are checked **between steps**.
- Null/overflow/validation conditions fail loudly instead of producing fabricated results.

### Not Complete Proof by Testing Alone

A finite test suite does not prove every thunk runs in constant stack depth. You must **inspect the implementation** to verify there are no direct recursive calls or hidden continuation chains. If someone later adds a deep `recursiveSerialize(tree)` call inside a thunk, the guarantee breaks even with an unchanged driver.

## 40. Properties to Verify with Property-Based Testing

### Computation Equivalence Laws

For `n` in a sufficiently small, non-overflowing range:

\[
run(sumStep(n,0))=sumLoop(n).
\]

Each computation can be compared against a simple iterative or formula reference **within the safe range of the numeric type**.

### Factorial Law

For \(n\ge1\):

\[
factorial(n)=n\times factorial(n-1).
\]

Using `BigInteger` prevents silent `long` overflow, though tests should bound `n` because value size grows.

### Fibonacci Law

\[
F(n+2)=F(n+1)+F(n)
\]

for \(n\ge0\), under `BigInteger` arithmetic.

### Even / Odd Law

\[
isEven(n)=\neg isOdd(n).
\]

Additionally, `isEven(0)=true` and `isOdd(0)=false`.

### Budget Laws

If a computation requires exactly \(k\) transitions to reach `Done`:

- Budget \(k\) suffices.
- Any budget \(b<k\) is rejected before executing transition \(b+1\).
- Budget does not alter the result **when sufficient**.
- A value already at `Done` needs zero budget.

### Tree Law

For a finite acyclic tree with immutable nodes:

\[
treeSize(Node(v,l,r))=
1+treeSize(l)+treeSize(r).
\]

Here `treeSize` counts **node occurrences along branches**; if a node is reachable via multiple paths, it can be counted multiple times.

### Generator Bounds

Generators producing trees/ASTs should **bound depth** and **node count**, avoiding giant structures just to verify small algebraic laws. Tests operating on `long` also need non-overflowing domains or must compare **matching error outcomes**.

## 41. From Old Recursion to Trampoline: Refactoring Workflow

### Step 1 — Identify the Goal

Is **call stack depth** genuinely the problem? If the bottleneck is CPU, DB, or heap, a trampoline will not fix it.

### Step 2 — Write the Invariant and Termination Condition

For example, `(remaining, accumulator)` for sums; `(n,a,b)` for Fibonacci; `(pending,count)` for trees.

### Step 3 — Classify the Recursion

- Simple tail recursion: convert to `More` or `while`.
- Mutual recursion: have all mutually calling branches **return thunks** rather than direct calls.
- Non-tail recursion: switch to accumulators or explicit continuations/worklists.
- Recursion needing laziness: clarify when thunks evaluate and whether short-circuiting applies.

### Step 4 — Model the Steps

Use `Done(result)` and `More(() -> nextState)`. Never do deep recursive work before building `More`.

### Step 5 — Write an Iterative Driver

The driver can count steps, measure performance, and enforce cancellation. However, **never embed business side effects** inside callbacks just because the driver offers a central coordination point.

### Step 6 — Test Values and Boundary Conditions

Compare against the prior implementation on small inputs; test base cases, negative `n`, overflow, domain errors, and resource caps.

### Step 7 — Test High Depth

Use inputs deep enough to detect stack regressions without making tests sluggish. Do not deliberately trigger `StackOverflowError` on broken recursion inside production tests.

### Step 8 — Measure Performance

Benchmark the trampoline against loops/explicit stacks on realistic workloads. Measure CPU, allocations, GC, retained heap, and latency.

### Step 9 — Inspect Concurrency and I/O

Distinguish replayable pure thunks, thunks holding mutable state, and thunks calling I/O capabilities. When retries/cancellation exist, effect policies must be explicit.

### Step 10 — Decide Whether the Abstraction Pays Off

For simple loops, `while` may be optimal in both readability and speed. A trampoline earns its keep when it provides a **controllable, composable, extensible sequential computation model** for a cohesive class of use cases.

## 42. Common Misconceptions

| Misconception | Better Understanding |
| --- | --- |
| "Tail recursion in Java is surely stack-safe" | JVM does not guarantee TCO |
| "Trampoline is automatic JVM TCO" | Trampoline is a **program design technique** |
| "Wrapping recursion in a lambda is enough" | The next call must genuinely be deferred |
| "`More(() -> run(next))` stays stack-safe" | Nesting driver calls grows the stack per step |
| "Trampolines solve all non-tail recursion" | Requires matching accumulators/continuations/worklists |
| "CPS always prevents stack overflow" | Directly nested continuation chains can still overflow |
| "Any `flatMap` returning `More` is stack-safe" | Must inspect how nested `Bind`s are interpreted |
| "O(1) call stack implies O(1) heap" | Worklists/thunks/data can occupy heap |
| "Trampoline turns naive Fibonacci into O(n)" | Only **switching to accumulator algorithm** reduces branching |
| "Trampoline makes I/O non-blocking" | A thunk can still run blocking I/O |
| "Trampoline runs multi-threaded automatically" | Sample driver is synchronous and sequential |
| "Trampoline comes with scheduling/cancellation built in" | Driver and policies must be designed explicitly |
| "Step budget equals CPU time" | Different thunks vary widely in work per step |
| "Cancelling between steps aborts any work" | Cannot interrupt a blocking thunk midway |
| "Replaying the same Bounce always yields the same result" | Suppliers may be stateful or effectful |
| "Records are deeply immutable" | Suppliers can capture mutable state |
| "`BigInteger` makes factorial O(1) space" | Number bit length grows with `n` |
| "Tree size on a DAG always counts distinct objects" | It may count occurrences multiple times |
| "Not recursing in the driver is enough" | Deep recursion can still hide inside a thunk |
| "`Math.addExact` prevents stack overflow" | It only detects arithmetic overflow |
| "Trampolines remove the need to test termination" | A chain of `More` steps can fail to terminate |
| "Holding old values means fresh DB data" | Snapshots can be stale; writes still need versioning/transactions |
| "Trampoline is always faster than a loop" | Closures/ADTs carry overhead; profiling is required |

## 43. Review Checklist for a Trampoline

### Mechanical Correctness

- [ ] Are `Done` and `More` distinguished by a clear type/contract?
- [ ] Does `More` hold a thunk **without computing recursion eagerly upon construction**?
- [ ] Does the driver use a loop and **avoid recursively calling `run`**?
- [ ] Does every thunk return the next `Bounce` before the driver advances?
- [ ] Is there any deep recursive call inside thunks or continuation callbacks?
- [ ] If using `flatMap`/`Bind`, is the interpreter stack-safe on deeply nested binds?
- [ ] For branching computations, is remaining work tracked properly in a worklist/continuation?
- [ ] Does the path to `Done` have a provable termination condition?

### Values, Errors, and Resources

- [ ] Are inputs validated (negative `n`, nulls, invalid paths)?
- [ ] Does arithmetic use appropriate numeric bounds and overflow policies?
- [ ] Are results tested against an independent computational reference?
- [ ] Is there a step budget/timeout/cancellation when computations might run indefinitely?
- [ ] Is it defined **which steps** the budget counts, and how `Done` behaves at budget 0?
- [ ] Are null thunk returns detected?
- [ ] Are depth/node bounds enforced to prevent heap exhaustion?
- [ ] Could tracing/logging invoke a deep recursive `toString` on data structures?
- [ ] Have allocation rates, GC pressure, and retained heap been measured?

### Side Effects and Operations

- [ ] Do thunks depend on I/O, clocks, randomness, mandatory logging, or mutable state?
- [ ] Could a thunk be invoked again on replay, driver re-runs, or retries?
- [ ] What can cancellation interrupt, and what **cannot** be interrupted midway?
- [ ] Do states need serialization for resumption, and are they truly replayable?
- [ ] Are proper synchronization primitives used when sharing signals across threads?
- [ ] Are transactions and DB consistency managed outside the trampoline?
- [ ] For cases needing just a simple loop, does the trampoline genuinely improve design?

## 44. Practice Exercises

### Exercise 1 — Why Stack Overflow?

Explain why `sumRecursive(n) = n + sumRecursive(n-1)` can throw `StackOverflowError` for large `n` despite being mathematically right.

### Exercise 2 — Tail Position

In `return sumTail(n-1,acc+n)`, is `sumTail` in tail position? What about `return n + sumTail(n-1,acc)`?

### Exercise 3 — TCO and JVM

Can we guarantee `sumTail(1_000_000,0)` will never overflow the stack on any Java 17 JVM? Why or why not?

### Exercise 4 — Done/More

In `Bounce<T> = Done(T) | More(Supplier<Bounce<T>>)`, what information does each branch carry?

### Exercise 5 — Deferred Thunk

Explain the difference between `new More<>(() -> next(n-1))` and computing `next(n-1)` beforehand and then wrapping it in `More`.

### Exercise 6 — Trace

For `sumStep(3,0)`, list the `More` and `Done` states in sequence along with the final value.

### Exercise 7 — Budget

How do `run(Done(5),0)` and `run(More(() -> Done(5)),0)` behave differently under the lab rules?

### Exercise 8 — Factorial

Write the accumulator states of `factorialStep(4,1)` until `Done`, and explain why `BigInteger` is needed for large `n`.

### Exercise 9 — Mutual Recursion

If `evenStep(n)` returns `More(() -> oddStep(n-1))`, why does the stack fail to grow with the number of back-and-forth transitions?

### Exercise 10 — Fibonacci

Describe the state invariant of `fibStep(remaining,a,b)`. Why do two accumulators avoid two-branch recursion?

### Exercise 11 — Non-Tail Recursion

Why can't `fib(n-1)+fib(n-2)` be turned into `More(() -> fib(n-1))` while preserving the result?

### Exercise 12 — Continuations

Contrast a continuation stored on the Java call stack with a heap-allocated `WorkItem`.

### Exercise 13 — CPS

Why can a chain `k = x -> previousK(x+1)` cause stack overflow when invoking the final continuation, even when constructed through `More`?

### Exercise 14 — Tree Worklist

A `Node` has `left` and `right`. Which items must go onto the worklist so neither branch is missed?

### Exercise 15 — Tree Cost

For a tree of 4 `Node`s where every node has 2 child slots and leaves are `Empty`, how many `More` transitions does the lab perform to finish counting?

### Exercise 16 — Distinct Object Counting

If the exact same immutable `Node` is used for both `left` and `right`, does the lab's `treeSize` count occurrences or distinct object identities?

### Exercise 17 — Cancellation

A cancel signal turns true while a thunk is performing blocking I/O. Can the driver abort that thunk immediately?

### Exercise 18 — Forever

A thunk always returns a new `More`. The call stack stays constant, yet what happens without a step budget?

### Exercise 19 — Errors

A thunk evaluates `Math.addExact(Long.MAX_VALUE,1)`. Does the trampoline compensate for overflow or throw an error?

### Exercise 20 — Replay

Why is a `More` capturing `AtomicInteger.incrementAndGet()` not a pure computation, even though the `More` record itself is immutable?

### Exercise 21 — FlatMap

To implement stack-safe `flatMap` over one million nested `Bind`s, what must the interpreter store and what must it avoid?

### Exercise 22 — Heap

A trampoline reduces Java call stack usage. Name two sources of heap usage that can still grow with problem size.

### Exercise 23 — Choosing a Solution

To sum 1 through one million once, when choosing among `n(n+1)/2`, `while`, and a trampoline, what criteria would you weigh?

### Exercise 24 — Testing

Give at least four independent tests demonstrating an implementation meets stack-safety, termination, value, and error contracts.

### Exercise 25 — Core/Shell Separation

An interpreter needs to load variables from a DB and emit a report after evaluation. Which parts belong as pure trampoline steps, and which belong in the shell?

### Exercise 26 — Refactoring

A recursive binary AST traversal frequently overflows the stack. Propose a refactoring **without merely wrapping the old recursive method in a thunk**.

## 45. Exercise Solutions Guide

**Exercise 1.** Every `sumRecursive` call waits for its child result to add `n`. Java keeps waiting frames on the call stack; depth scales with `n` and can exceed stack limits.

**Exercise 2.** `return sumTail(...)` is a tail call; `return n + sumTail(...)` is not because addition remains after the child returns.

**Exercise 3.** No. Java 17/JVM does not guarantee tail-call optimization. Even with tail-recursive syntax, an implementation can retain a frame per call.

**Exercise 4.** `Done` carries the final result of type `T`. `More` carries a zero-argument thunk that produces the next `Bounce<T>` state when executed.

**Exercise 5.** The lambda defers calling `next` until the driver calls `get`. Computing beforehand recurses immediately and still risks stack overflow.

**Exercise 6.** `More(sumStep(2,3))` → `More(sumStep(1,5))` → `More(sumStep(0,6))` → `Done(6)`. There are 3 step transitions.

**Exercise 7.** `Done(5)` is finished so it returns 5 without stepping. `More` is unfinished so budget 0 makes the driver throw `StepLimitExceeded` before running the thunk.

**Exercise 8.** `(4,1) → (3,4) → (2,12) → (1,24) → (0,24)`, ending at `Done(24)`. `BigInteger` avoids `long` overflow for large factorials, though heap/CPU costs remain.

**Exercise 9.** Each `evenStep/oddStep` only **returns a thunk**. The driver calls each thunk and returns to the loop, so prior even/odd frames never wait on the stack.

**Exercise 10.** State `(remaining,a,b)` keeps two consecutive Fibonacci numbers after processed steps; each step advances to `(remaining-1,b,a+b)`. Rather than computing two recursive branches and adding, state updates along a linear path.

**Exercise 11.** Because the formula needs both `fib(n-1)` and `fib(n-2)`. Keeping only one branch drops the addition and the other branch. Either switch to accumulators or use explicit continuations/worklists.

**Exercise 12.** Call-stack continuations are implicit runtime state for waiting calls. `WorkItem` represents remaining work as heap data stepped by the driver.

**Exercise 13.** Each continuation calls the prior continuation via a normal Java method call. When executing the final chain, frames nest again, even though **building** the chain was stack-safe.

**Exercise 14.** Both `left` and `right` must be placed in `Work`. In the lab, the new work is `WorkItem(left,WorkItem(right,rest))`, processing `left` first.

**Exercise 15.** With 4 `Node`s there are 5 `Empty` slots, totaling \(2\cdot4+1=9\) `More` transitions to process all items and reach `Done`.

**Exercise 16.** By **occurrences**: the same object can be counted multiple times across multiple branch paths. Counting distinct objects requires tracking visited by identity.

**Exercise 17.** No. The driver checks only between steps. A blocking thunk requires timeout/cancellation at the I/O API level or a different scheduler design.

**Exercise 18.** The driver runs indefinitely, consuming CPU and allocating objects. Flat stack usage does not imply termination; stopping conditions, budgets, or cancellation are still required.

**Exercise 19.** It throws `ArithmeticException` when the thunk executes `Math.addExact`. A trampoline does not alter arithmetic laws or mask errors.

**Exercise 20.** The callback reads and mutates a mutable counter, making results depend on invocation counts. Immutability of the `More` record does not make captured objects immutable or callbacks pure.

**Exercise 21.** The interpreter needs an **explicit continuation stack** for pending `Bind`s, avoiding direct recursive interpreter/continuation chains. Call ordering and actual stack safety on deep nested binds must be checked.

**Exercise 22.** Examples: input trees and pending `WorkItem`s; intermediate `BigInteger` values; closures capturing data; logs/tracing; output collections. The driver only bounds call frames, without erasing working data.

**Exercise 23.** Evaluate overflow/precision requirements, invocation frequency, readability, and performance. Exact formulas are usually fastest for sequence sums; `while` fits simple loops; trampolines fit coordinated step protocols.

**Exercise 24.** Test `Done` at budget 0, `More` at budget 0, small-domain equality against a reference, large step counts, mid-run cancellation, null/overflow failures, and inspect code to verify no deep recursion inside driver/thunks.

**Exercise 25.** The shell loads the `Env` snapshot and version, the core evaluates the AST purely as values across steps, and the shell persists/emits the report while handling transactions/versioning/idempotency. Do not query the DB inside arbitrary thunks while calling the computation pure.

**Exercise 26.** Use an explicit `Deque<Frame>` holding unvisited branches and intermediate results, or reify continuations into data variants driven iteratively. Refactoring to accumulators is also an option if applicable. **Never** write `More(() -> oldRecursive(ast))` because the old recursion still executes deeply within a single step.

## 46. Summary

A **trampoline** controls recursion by **turning the next call into a deferred value**, then running a **loop** to step through until `Done(result)` is reached. With properly designed steps—where each thunk returns the next `Bounce` in bounded stack depth without nesting drivers or continuations—**Java call stack depth for orchestration** stays independent of step count.

Distinguish four layers:

- **Recursion:** expresses a problem in terms of smaller cases.
- **Tail recursion:** places the recursive call in tail position, though Java does not guarantee TCO.
- **Trampoline:** turns tail calls into `More(thunk)`, executed by a driver loop.
- **Explicit continuations/worklists:** needed when logic retains pending work across branches or stages; waiting information moves from the call stack to the heap.

A trampoline **does not automatically fix algorithmic complexity**. It does not turn naive recursive Fibonacci linear without changing the recurrence, does not guarantee \(O(1)\) heap, does not make I/O non-blocking, adds no automatic scheduler/parallelism, and does not hide exceptions or overflow.

In pragmatic functional design, keep **state transitions over immutable values**, make thunk execution timing explicit, and avoid hidden side effects. The driver can centralize **step budgets, cancellation, and orchestration**, while databases, networking, mandatory logging, and transactions remain at the effect boundary with proper contracts. Whenever a simple `while` loop is already clear and efficient, avoid replacing it with a trampoline just to look "more functional."

**The single most important review question:** *"After a thunk finishes, does it return the next state before the driver iterates again, or does it still hold waiting Java calls inside?"* Answering that accurately, alongside controlling continuations, resources, and termination conditions, forms the foundation for using trampolines **properly and reliably**.
