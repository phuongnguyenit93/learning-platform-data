# Reduction Order, Termination, and Non-Terminating Expressions

An expression may have a path to compute an answer, yet a program can fail to find that answer if it picks an unsuitable **order of evaluation**. To understand this phenomenon, functional programming uses formal models such as **lambda calculus**: a program is viewed as an expression, computation is a sequence of **reduction steps**, and the result is an expression requiring no further reduction under the rules considered.

Within the **Formal Foundations** chapter of the **FUNCTIONAL_PROGRAMMING** module, this lesson analyzes **reduction order, termination conditions, and non-terminating expressions**. These concepts explain differences between eager and lazy evaluation, reasoning about pure functions, recursion, side effects, and trade-offs when designing software in a functional style.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Recognize lambda expressions, **redexes**, and **beta-reduction** steps, including why variables must be renamed during substitution.
- Distinguish **normal form**, **weak head normal form**, termination of a single strategy, and termination across all reduction paths.
- Compare **normal order**, **call-by-value**, **call-by-name**, and **call-by-need** on the same expression.
- Explain why an expression can have a **normal form** while a strategy computes forever without finishing.
- Identify self-looping expressions, non-progressing recursion, skippable work, and infinite data generated on demand.
- Apply this knowledge to decide when to pass values, pass deferred functions, memoize results, control side effects, and verify termination conditions.

## 2. Lambda Calculus: Computation Is Expression Reduction

In **untyped lambda calculus**, expressions have three basic forms:

\[
M ::= x \mid (\lambda x.M) \mid (M\ N)
\]

Where:

- `x` is a **variable**.
- `λx.M` is a **lambda function** taking parameter `x` with body `M`.
- `(M N)` is **application** of function `M` to argument `N`.

Pure lambda calculus has no built-in integers, addition, loops, or I/O. Arithmetic examples in this lesson are understood as an **extended language for illustration**, while examples using only variables, lambdas, and application are pure original lambda calculus expressions.

### Beta-Reduction and Redexes

A **beta-redex** (*reducible expression*) is an application whose left-hand side is a lambda function:

\[
(\lambda x.M)\ N
\]

Beta-reduction replaces variable `x` in `M` with argument `N`:

\[
(\lambda x.M)\ N \;\longrightarrow_{\beta}\; M[x := N]
\]

Examples:

```text
(λx. x) z
   →β z

(λx. x) (λy. y)
   →β λy. y

(λx. λy. x) a
   →β λy. a
```

The notation `M[x := N]` does not mean simple string find-and-replace; it denotes **capture-avoiding substitution**.

### Free Variables, Bound Variables, and Alpha-Conversion

In `λx.x`, the occurrence of `x` in the function body is bound to `λx`. In `λx.y`, `y` is a **free variable** because no enclosing lambda binds it.

Consider:

```text
(λx. λy. x) y
```

If we naively replace `x` with `y`, we could mistakenly write `λy.y`. There, the originally free `y` in the argument was accidentally bound by the inner lambda, altering the expression's meaning.

The correct way is to **rename the bound variable** before substituting (*alpha-conversion*):

```text
(λx. λy. x) y
   =α (λx. λz. x) y
   →β λz. y
```

The name `z` is picked fresh to avoid collision. The result `λz.y` still contains `y` free as before.

**Foundational point:** When studying reduction strategies, we assume semantically correct substitution preserving variable scope; we do not use naive textual replacement.

## 3. Reduction Steps, Reduction Sequences, and Normal Forms

A **reduction step** transforms expression `M` into `N`, written:

\[
M \rightarrow N
\]

A **reduction sequence** consists of zero, one, or more steps:

\[
M \rightarrow M_1 \rightarrow M_2 \rightarrow \cdots
\]

**Beta-normal form** is an expression containing **no beta-redexes whatsoever** that can be reduced further, including inside lambda bodies.

```text
(λx. x) a
    →β a
```

Here, `a` is a normal form. However, the following expression is **not yet** in beta-normal form:

```text
λx. ((λy. y) x)
```

Because the redex `((λy.y) x)` still remains inside the body:

```text
λx. ((λy. y) x)
    →β λx. x
```

### Weak Head Normal Form Is Not Beta-Normal Form

In many practical languages, programs only need to reduce far enough to **reveal the outermost structure** of a value. In pure lambda calculus, a lambda function at the top position is already a **weak head normal form** (*WHNF*), even if its body is not yet fully evaluated:

```text
λx. ((λy. y) x)
```

This expression has a lambda at the outermost position so it has reached WHNF; yet to reach full beta-normal form, we must reduce further inside the function to `λx.x`.

| Concept | What is required? | Example |
| --- | --- | --- |
| Reduction step | Apply one computation rule | `(λx.x) a → a` |
| Beta-normal form | No beta-redexes remain anywhere | `λx.x` |
| Weak head normal form | Outermost structure is revealed, e.g., a lambda | `λx.((λy.y) x)` |
| Termination under a strategy | That strategy takes finitely many steps to reach its specified result | Call-by-value finishes computing a value |
| Non-termination | A reduction process extends infinitely without reaching the evaluation target | Expression `Ω` in the next section |

Because languages have varying value and exception rules, the word “terminates” in practical programming should specify: terminates **successfully**, halts due to an **exception**, gets **canceled**, or stops due to **exhausting resources**.

## 4. A Non-Terminating Expression: Omega

Consider the expression in untyped lambda calculus:

\[
\Omega = (\lambda x.x\ x)\;(\lambda x.x\ x)
\]

Each time we reduce the outermost redex, we get **back the exact original expression**:

```text
Ω
= (λx. x x) (λx. x x)
   →β (λx. x x) (λx. x x)
   →β (λx. x x) (λx. x x)
   →β ...
```

`Ω` makes no structural progress; it has no beta-normal form. It is the formal example of **divergence**: computation looping endlessly without reaching a normal form.

In a programming language with recursion, a similar situation can be created:

```ts
// Illustrative only; do not call this function.
function loopForever(): never {
  return loopForever();
}
```

In an abstract resource-unbounded model, that call never reaches a result. On a real JavaScript runtime, this style of recursion typically causes a **stack overflow** and terminates with an error, so it is not completely identical to an infinite beta-reduction sequence.

More importantly, a computation **may diverge if demanded**, yet a larger expression containing it **can still compute a result** if the strategy skips that part.

## 5. Same Expression, Two Reduction Orders

Consider:

\[
(\lambda x.1)\ \Omega
\]

The function `λx.1` does not use parameter `x`. There are two natural choices:

### 5.1. Reduce Outermost First

We select the outermost beta-redex:

```text
(λx. 1) Ω
    →β 1
```

The result is reached immediately. Argument `Ω` **need not be computed** because variable `x` does not appear in the function body.

This is the intuition behind **normal order**: pick the *leftmost-outermost* redex first when performing full beta normalization.

### 5.2. Reduce Argument First

If the strategy requires computing argument `Ω` before applying the function, the process keeps looping:

```text
(λx. 1) Ω
    → (λx. 1) Ω
    → (λx. 1) Ω
    → ...
```

The argument never reaches a required value, so the outer function application never runs. This is the intuition behind **call-by-value** in a pure language with an argument-first rule.

**Exact conclusion:** The expression `(λx.1) Ω` **has beta-normal form `1`**; however, an argument-first reduction strategy can continue infinitely and fail to find it.

This proves that the two questions below are distinct:

1. **Does there exist a reduction sequence reaching a normal form?**
2. **Does the strategy currently used actually reach that normal form?**

One cannot deduce the answer to question 2 solely from question 1.

## 6. Common Evaluation Strategies

| Strategy | Core idea | Evaluates argument before applying function? | Shares argument result? |
| --- | --- | --- | --- |
| **Call-by-value (CBV)** | Evaluates argument to a value per language rules, then applies function | Yes | Argument is already evaluated to a value |
| **Call-by-name (CBN)** | Substitutes unevaluated argument into function body; evaluates only when body actually uses it | No | Not necessarily; may recompute repeatedly |
| **Call-by-need** | Like CBN, but memoizes the result of a demanded computation | No, until needed | Yes, via sharing mechanism |
| **Normal order** | Reduces leftmost, outermost beta-redex first; may continue under lambdas to reach full normal form | No | Not by default |

Distinguish **full-normalizing normal order** from **weak-evaluating call-by-name**. Call-by-name generally **does not reduce inside lambda bodies** once an outermost function is obtained, so it can stop at WHNF before reaching full beta-normal form.

### 6.1. Call-by-Value

Illustrative example:

```text
(λx. x + 1) (2 × 3)
  → (λx. x + 1) 6
  → 6 + 1
  → 7
```

Argument `2 × 3` is computed before being passed into the function. This is how most regular function calls in JavaScript/TypeScript work: argument expressions are evaluated before the function body executes.

CBV is advantageous when needing a clear execution model, predictable side effects, and multiple uses of a value without recomputing the argument. However, CBV can do **wasted work** when a parameter is unused.

### 6.2. Call-by-Name

Example:

```text
(λx. x + x) (2 × 3)
  → (2 × 3) + (2 × 3)
  → 6 + (2 × 3)
  → 6 + 6
  → 12
```

CBN substitution avoids computing **unused** arguments, yet when a parameter is used multiple times, the argument expression can be **duplicated and recomputed**.

In practical languages, CBN implementations do not necessarily copy text literally; the example above illustrates the semantic cost that can arise when result sharing is absent.

### 6.3. Call-by-Need

Call-by-need defers like CBN but **shares the result of the first evaluation**. Picture it as:

```text
(λx. x + x) expensive
    x ↦ thunk(expensive)

First time x is needed: compute expensive, store result v
Next time x is needed: reuse v
Result: v + v
```

This behavior resembles how **lazy languages with sharing** organize computation. It avoids recomputation, at the cost of managing thunk evaluation state, data lifetimes, and cache memory.

**Do not equate call-by-need with arbitrary memoization of all functions.** Call-by-need refers to references to **the same shared expression** reusing its result, typically under pure semantics. General memoization can cache results by arguments and have its own cache policies.

### 6.4. Normal Order and the Guarantee of Finding a Normal Form

A key theorem of pure lambda calculus: **if an expression has a beta-normal form, the normal-order strategy will find that normal form** via a finite reduction sequence.

The theorem does **not** claim:

- Every expression has a beta-normal form.
- Every reduction strategy terminates.
- Weak-evaluating call-by-name always computes deeply to beta-normal form.
- Changing evaluation order in a program with I/O, exceptions, or state can be done without changing behavior.

The theorem's scope is pure beta-reduction rules with capture-avoiding substitution. When extending to real languages, semantics and observable effects must be re-examined.

## 7. Weak Normalization, Strong Normalization, and Confluence

To avoid using “termination” too vaguely, theory distinguishes:

- **Weak normalization (WN):** There exists **at least one** finite reduction sequence reaching a normal form.
- **Strong normalization (SN):** **Every** reduction sequence terminates; no infinite reduction sequence exists.
- **Divergence under a strategy:** A specified strategy produces a non-terminating process, even though the expression may have a normal form under another strategy.

| Expression | Has beta-normal form? | WN? | SN? | Reason |
| --- | --- | --- | --- | --- |
| `(λx.x) a` | `a` | Yes | Yes | One simple redex, no self-loop |
| `(λx.1) Ω` | `1` | Yes | No | Has a path skipping `Ω`, yet also has a path reducing `Ω` forever |
| `Ω` | No | No | No | Every reduction returns to itself |

In the first row, `a` can be a free variable; the SN claim applies to the pure lambda expression exactly as written, without assuming `a` stands for an arbitrary diverging expression.

### Confluence Does Not Imply Termination

Lambda calculus possesses **confluence** (often associated with the Church–Rosser theorem): if the same expression reduces along two different paths, in principle the two branches can continue reducing to beta-equivalent expressions.

Notable corollary: **if an expression has a beta-normal form, that normal form is unique up to bound-variable renaming** (*alpha-equivalence*).

Yet **confluence does not mean every reduction terminates**. For `(λx.1) Ω`, one path finds `1`; another path can keep reducing `Ω` forever. Confluence concerns the consistency of results that can rejoin, while termination concerns whether a process stops.

```mermaid
flowchart TB
  A["(λx. 1) Ω"] -->|"Outer reduction"| B["1 — normal form"]
  A -->|"Inner reduction in Ω"| C["(λx. 1) Ω"]
  C -->|"Loops inside Ω"| C
```

The diagram illustrates the two reduction choices; the self-loop arrow depicts repeatedly picking the non-progressing redex inside `Ω`.

## 8. From the Lambda Model to JavaScript/TypeScript

JavaScript/TypeScript uses **CBV evaluation for regular arguments**: argument expressions are evaluated before calling the function. This holds even when the function body ignores the argument.

To avoid hanging the program in examples, let us use an **exception** instead of an infinite loop to observe which parts run:

```ts
function fail(): never {
  throw new Error("Argument was evaluated");
}

function chooseFirst<A, B>(first: A, _second: B): A {
  return first;
}

// chooseFirst(42, fail());
// If uncommented, fail() throws before chooseFirst's body runs.

const chosen = true ? 42 : fail();
console.log(chosen); // 42; fail() does not run
```

**An exception is not divergence**: it stops execution along an error path. Still, the example demonstrates that **where a computation sits** determines whether it runs.

If needing to defer an argument, pass a **thunk**:

```ts
type Thunk<T> = () => T;

function chooseFirstLazy<A, B>(
  first: Thunk<A>,
  _second: Thunk<B>,
): A {
  return first();
}

const safe = chooseFirstLazy(
  () => 42,
  () => fail(),
);

console.log(safe); // 42
```

Here, two **function values** were created and passed in; `fail`'s body sits inside the second thunk and is never invoked.

### Distinguish Conditional Syntax from Function Calls

In JavaScript:

```ts
const token: string | null = "abc";

const result = token ?? fail();
// result = "abc", fail() is not called

const ready = false && fail();
// ready === false, fail() is not called
```

The operators `??`, `&&`, `||`, and `? :` have their own **short-circuit evaluation rules**. That does not turn JavaScript function calls in general into call-by-name or call-by-need.

In code with side effects, the program must preserve **observable ordering**. Converting a CBV expression into a deferred form can skip logs, state updates, exceptions, or I/O that previously ran. This is not merely a performance optimization; it can be a **semantic change**.

## 9. Termination of Recursion: Finding a Decreasing Measure

Functional programming often uses recursion to express computations instead of loops with mutable variables. However, writing a recursive function **does not automatically prove the function terminates**.

A common reasoning approach is to find a **decreasing measure**:

1. That measure takes values in a set that cannot decrease infinitely, such as natural numbers.
2. Every recursive call moves toward a **smaller subproblem**.
3. There is a **base case** that stops recursion.

### Example: Summing a List

Defined on an immutable list:

\[
\operatorname{sum}([]) = 0
\]

\[
\operatorname{sum}(x::xs) = x + \operatorname{sum}(xs)
\]

Here, `x::xs` means head element `x` prepended to tail `xs`. Each step uses a shorter tail, so list length is a decreasing measure.

```ts
type List =
  | { readonly kind: "nil" }
  | { readonly kind: "cons"; readonly head: number; readonly tail: List };

function sumList(list: List): number {
  if (list.kind === "nil") {
    return 0;
  }
  return list.head + sumList(list.tail);
}

const example: List = {
  kind: "cons",
  head: 2,
  tail: {
    kind: "cons",
    head: 5,
    tail: { kind: "nil" },
  },
};

console.log(sumList(example)); // 7
```

For a **finite, acyclic list**, the count of `cons` nodes decreases with each call. That explains why recursion **terminates in the mathematical model**.

On a real runtime, an overly long list can cause a stack overflow before finishing; theoretical termination and running within machine resource limits are two separate issues.

### Wrong Example: No Progress

```ts
// Illustrative only, do not run.
function countDownWrong(n: number): number {
  if (n === 0) return 0;
  return countDownWrong(n); // n does not change
}
```

A call with `n !== 0` makes no progress toward the base case. Moreover, even when writing `n - 1`, we still must check the **input domain**: for `n < 0`, decrementing `n` never reaches `0`.

A sound version requires specifying non-negative inputs and decrementing toward 0:

```ts
function countDown(n: number): number {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("n must be a non-negative safe integer");
  }

  // Iterative form avoids recursive call stack growth for large inputs.
  while (n > 0) {
    n -= 1;
  }

  return n;
}

console.log(countDown(3)); // 0
```

Invalid input cases are **explicitly rejected**; the loop only considers values whose measure `n` strictly decreases to `0`. Rejecting invalid inputs is a design choice and differs from returning a mathematical value for every arbitrary input.

## 10. Total Functions, Partial Functions, and Limits of Termination Proofs

A **total function** in the mathematical sense produces a defined output for every input in its **declared domain**. A **partial function** may be undefined for some inputs, e.g., due to non-termination.

Example:

\[
f(n) = n + 1 \quad (n \in \mathbb{N})
\]

is total on natural numbers in mathematics.

Conversely, defining “get the first element of a list” without specifying the empty-list case is only partial if the domain is **all lists**. We can turn it into a total function by returning an optional type:

```ts
type Option<T> =
  | { readonly kind: "none" }
  | { readonly kind: "some"; readonly value: T };

function first<T>(values: readonly T[]): Option<T> {
  return values.length === 0
    ? { kind: "none" }
    : { kind: "some", value: values[0]! };
}

console.log(first([]));       // { kind: "none" }
console.log(first([10, 20])); // { kind: "some", value: 10 }
```

The function handles all data cases per contract. In a real runtime, there are still memory limits, environmental limits, exceptions, and operational conditions; thus “total” in data-type reasoning is not a promise that a system can never fail.

### Why Can't We Automatically Determine Whether Every Program Terminates?

The **halting problem** tells us there is no general algorithm that can decide accurately for **every program and every input** of a sufficiently expressive computation model whether the program will halt.

From this:

- We cannot expect a linter or compiler to always prove that every loop and every recursion in a Turing-complete language terminates.
- We can use **checkable yet restricted mechanisms**: structural recursion, type systems limiting recursion power, interactive theorem provers, or decreasing measures.
- Failing to prove termination **does not mean** we have proven the program diverges.

An important theoretical example is **pure simply typed lambda calculus without general recursion**: well-typed expressions in this model enjoy **strong normalization**. Yet once we add fixed-point operators, general recursion, or equivalently expressive features, non-terminating expressions can be written.

This is a design trade-off: language systems with strong termination guarantees typically restrict certain ways of expressing computation; pragmatic languages permitting general recursion require extra discipline and program-level verification.

## 11. Infinite Yet Useful: Productivity

**A data structure can represent an infinite sequence while a program consuming a finite segment of it still terminates.**

This concept is called **productivity**: the computation can supply the next piece of output when requested, instead of getting stuck forever before producing an observable result.

A generator in JavaScript is an easy-to-see example:

```ts
function* naturals(): Generator<bigint> {
  let n = 0n;

  while (true) {
    yield n;
    n += 1n;
  }
}

function take<T>(count: number, values: Iterable<T>): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("count must be a non-negative safe integer");
  }

  const result: T[] = [];
  if (count === 0) return result;

  for (const value of values) {
    result.push(value);
    if (result.length === count) break;
  }

  return result;
}

const prefix = take(5, naturals());
// [0n, 1n, 2n, 3n, 4n]
```

`naturals()` can generate unbounded values on demand, yet `take(5, ...)` requests only five elements and stops. We do not need to wait for “the entire sequence of natural numbers” to finish computing.

Distinction:

- **Termination:** does the queried computation finish after finitely many steps?
- **Productivity:** for corecursive structures or lazy streams, can the system keep supplying successive observable pieces of output?

A generator containing a loop that never executes `yield` while the caller waits on `next()` is an example of **non-productive** behavior for that request. Having generator syntax does not automatically guarantee productivity.

## 12. Evaluation Order and Side Effects

Pure beta-reduction reasoning relies on the property that an expression can be replaced with an equivalent expression without changing observable behavior. With I/O and state, skipping or repeating an expression can alter the program.

```ts
const events: string[] = [];

function logAndReturn(): number {
  events.push("Executed");
  return 99;
}

function ignore(_value: number): number {
  return 1;
}

const answer = ignore(logAndReturn());

console.log(answer); // 1
console.log(events); // ["Executed"]
```

Because JavaScript evaluates arguments before calling `ignore`, the message is logged even though the parameter is ignored.

If replaced with a thunk:

```ts
const events: string[] = [];

function logAndReturn(): number {
  events.push("Executed");
  return 99;
}

function ignoreLazy(_compute: () => number): number {
  return 1;
}

const answer = ignoreLazy(() => logAndReturn());

console.log(answer); // 1
console.log(events); // []
```

Both programs return the same **number** yet differ in **side-effect trace**. Hence one cannot apply arbitrary transformations based solely on final values, unless side effects are outside the behavior to preserve.

Similarly, with **unshared call-by-name**, an effectful computation may run multiple times if the parameter is used multiple times; with **call-by-need**, it may run only once. In practice, functional-style systems often **isolate effects**, e.g., representing I/O actions as data and executing them at program boundaries, or using abstractions to control execution order.

**Functional programming does not require everything to be lazy.** Using pure functions, immutable data, and composition still yields benefits in CBV languages. Evaluation order is a semantic choice to understand clearly, not a scorecard for how “functional” code is.

## 13. Costs and Trade-Offs of Deferring Computation

Evaluation strategies solve different problems; no strategy is universally best.

| Aspect | Eager evaluation / CBV | Lazy evaluation with sharing / call-by-need |
| --- | --- | --- |
| Unused argument | May perform redundant work | Can be skipped |
| Argument used multiple times | Value is already ready | Computed first time and reused if shared properly |
| Error timing | Usually surfaces when evaluating arguments before the call | May only surface when the result is forced |
| I/O ordering | Usually clear per language execution rules | Needs explicit effect model, avoiding dependence on forcing time |
| Memory | May create intermediate data early | Thunks and caches may retain references longer |
| Performance | Easier to predict for small computations | Beneficial when skipping expensive branches, but has management overhead |
| Infinite values | Cannot materialize fully eagerly | Can consume finite prefixes if computation is productive |

The benefit of laziness usually comes from **avoiding unrequested work**, such as finding a matching item early, skipping fallback computations, or consuming only a prefix of a data stream. Yet deferral can also introduce:

- **Thunk creation and invocation overhead**, plus cache checks.
- **Longer memory retention** if thunks hold references to large structures or cached results.
- **Harder-to-predict error timing** and side-effect timing if effects are not isolated.
- **Harder-to-pinpoint bottlenecks** if long computation chains trigger late.

In software design, measure actual program costs and avoid applying laziness to every step merely because expressions look concise.

### Example: Caching the Result of a Synchronous Thunk

```ts
function once<T>(compute: () => T): () => T {
  let cache: { value: T } | undefined;

  return () => {
    if (cache === undefined) {
      cache = { value: compute() };
    }
    return cache.value;
  };
}

let calls = 0;

const getReport = once(() => {
  calls += 1;
  return { rows: [1, 2, 3] };
});

const firstReport = getReport();
const secondReport = getReport();

console.log(calls); // 1
console.log(firstReport === secondReport); // true
```

This is a simple simulation of **deferring and then sharing a value**. If `compute` throws an error, `cache` remains unassigned and the next call retries. This pattern does not cover asynchronous computation, re-entrancy while computing, error caching policies, or concurrent tasks; those cases require dedicated conventions and implementations.

## 14. How to Analyze an Expression at Risk of Non-Termination

When evaluating a complex expression, follow this procedure:

1. **Identify execution semantics.** Does the language use CBV, CBN, call-by-need, or local short-circuit rules?
2. **Separate redexes and skippable branches.** Which parts must be computed to produce the outermost result?
3. **Locate base cases.** For recursion, find the decreasing measure and the input domain over which that decrease holds.
4. **Check whether a full value or partial observation is needed.** A function or lazy stream may provide initial parts while internal computations remain incomplete.
5. **Distinguish mathematical termination from runtime halting.** Stack overflows, exceptions, timeouts, and out-of-memory errors have different semantics.
6. **Assess side effects and costs.** Does deferring or recomputing an expression alter logs, I/O, state, or exception timing?
7. **Optimize only after understanding correctness.** When a transformation can alter behavior, add necessary effect boundaries, conditions, or proofs.

### Three Questions to Test Intuition

**Question A:** For `(λx.7) Ω`, does the expression have a beta-normal form? Does every strategy find it?

**Answer:** Yes, the beta-normal form is `7`. No: a strategy that reduces `Ω` first can loop infinitely. The expression is weakly normalizing but not strongly normalizing.

**Question B:** For `λx.((λy.y) x)`, when can computation be considered finished?

**Answer:** If only the outermost function is needed under a weak strategy, the expression is already in WHNF. If full beta-normal form is required, we must reduce inside to get `λx.x`.

**Question C:** Does changing a parameter of type `T` to `() => T` always preserve behavior?

**Answer:** No. Both when and how many times the computation runs change. If the expression has side effects, throws errors, or depends on environmental state, observable behavior can also change.

## 15. Practice Exercises

### Exercise 1 — Capture-Avoiding Renaming

Reduce:

```text
(λx. λy. x y) y
```

**Reference answer:**

```text
(λx. λy. x y) y
   =α (λx. λz. x z) y
   →β λz. y z
```

Do not write `λy.y y`, because then the argument's free `y` is captured by the inner binder.

### Exercise 2 — Identifying Redexes and Normal Forms

Given:

```text
λz. ((λx. x) ((λy. y) z))
```

Is the expression in WHNF? Is it in beta-normal form?

**Answer:** It is in WHNF because there is a lambda at the outermost position. It is not yet in beta-normal form because there are two beta-redexes inside. It can be reduced to `λz.z`.

### Exercise 3 — CBN and CBV

Consider:

```text
(λx. 5) ((λy. y) 10)
```

Write one reduction path following “outermost first” and one following “argument first”.

**Reference answer:**

```text
Outermost first:
(λx. 5) ((λy. y) 10) → 5

Argument first:
(λx. 5) ((λy. y) 10)
    → (λx. 5) 10
    → 5
```

Both terminate because the argument also has a normal form. The main difference is the skipped computation step in the outermost-first path.

### Exercise 4 — Non-Terminating Recursion

Consider:

```ts
// Do not call with negative inputs.
function reachZero(n: number): number {
  if (n === 0) return 0;
  return reachZero(n - 1);
}
```

What input domain condition suffices to argue the algorithm terminates, ignoring stack limits?

**Answer:** `n` must be a finite **non-negative** integer; each `n-1` step decreases the natural number down to `0`. In JavaScript, for very large numbers and practical resource limits, implementation constraints are also needed. Knowing only that `n` is `number` is insufficient.

### Exercise 5 — Distinguishing Termination and Productivity

A generator produces natural numbers continuously, while a program calls `take(3, naturals())`. Does the whole generator terminate? Does the `take` call terminate?

**Answer:** The generator can continue forever if values are continually requested; it has no natural endpoint. However, `take(3, ...)` terminates after receiving three elements, because the generator supplies each value after finite work.

### Exercise 6 — Side Effects When Deferring

Examine two snippets:

```ts
let logs = 0;

const sideEffect = () => {
  logs += 1;
  return 100;
};

const eager = ((ignored: number) => 5)(sideEffect());
// logs === 1

logs = 0;

const lazy = ((ignored: () => number) => 5)(sideEffect);
// logs === 0
```

Why do both yield the same numeric result yet are not behaviorally equivalent?

**Answer:** The first snippet calls `sideEffect()` during argument evaluation; the second merely passes the function without calling it. Incrementing `logs` is an observable side effect, so the conversion alters program semantics.

## 16. Key Takeaways

**Reduction order affects whether a program finds a result.** In pure lambda calculus, an expression can have a normal form while one reduction path still diverges. **Normal order** guarantees finding the beta-normal form if one exists; **call-by-value** computes arguments first; **call-by-name** defers but may repeat computation; **call-by-need** defers and shares results.

To reason about termination, specify the **evaluation strategy**, **input domain**, **base cases**, and **decreasing measure**. For infinite sequences, distinguish **total termination** from **the ability to produce partial results (productivity)**. When applying to real software, account for side effects, exceptions, memory, and resources: these factors determine whether a transformation that looks mathematically equivalent actually preserves program behavior.
