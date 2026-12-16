# Fixed Points and How Recursion Is Represented

Recursion allows a computation to be described in terms of smaller versions of itself: factorials, tree traversal, parsing, list processing, or potentially infinite data streams. In functional programming, we can go beyond “writing a function that calls its own name”: **recursion can be expressed as the problem of finding a fixed point of an operator on functions**.

This lesson belongs to the **Formal Foundations** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, higher-order functions, composition, recursion, and lazy evaluation to two questions: Why can a self-referential definition have mathematical meaning? And how does a programming language implement that definition, especially when the language evaluates arguments eagerly (*eager / call-by-value*)?

After this lesson, learners should distinguish **fixed points of values** from **fixed points of operators on functions**, explain the equation `f = F(f)`, understand the role of `fix` and the `Y`/`Z` combinators, and recognize that **having a recursive representation does not mean every call terminates**.

## 1. From Named Recursion to an Equation

Consider factorial on non-negative integers:

\[
\operatorname{fact}(0)=1,\qquad
\operatorname{fact}(n)=n\cdot\operatorname{fact}(n-1)\quad(n>0).
\]

Written directly in TypeScript:

~~~ts
function factorial(n: bigint): bigint {
  if (n < 0n) {
    throw new RangeError("Factorial is only defined for n >= 0");
  }
  return n === 0n ? 1n : n * factorial(n - 1n);
}

console.log(factorial(5n)); // 120n
~~~

The `factorial` function calls itself. If we remove the name `factorial` from the body and replace it with a **function parameter** `recur`, we obtain a higher-order function:

~~~ts
type BigIntFn = (n: bigint) => bigint;

function factorialStep(recur: BigIntFn): BigIntFn {
  return (n: bigint): bigint => {
    if (n < 0n) {
      throw new RangeError("Factorial is only defined for n >= 0");
    }
    return n === 0n ? 1n : n * recur(n - 1n);
  };
}
~~~

`factorialStep` does not call `factorialStep` itself: it **accepts a candidate function and creates a new function**. Let us denote this operator by `F`:

\[
F(g)(n)=
\begin{cases}
1,& n=0,\\
n\cdot g(n-1),& n>0.
\end{cases}
\]

For any function `g`, `F(g)` handles the base step and delegates the recursive step to `g`. The factorial function must satisfy:

\[
\operatorname{fact}=F(\operatorname{fact}).
\]

This is a **fixed-point equation**: a function `f` is called a fixed point of `F` if applying `F` to `f` still yields `f` (in the sense of function equivalence over the observed domain).

> Distinguish: `f(x) = x` is an equation about an input value of a function; `F(f) = f` is an equation where **the unknown object is an entire function**. The operator `F` takes and returns functions.

## 2. Why Is the Fixed-Point View Useful?

Writing self-calling `factorial(n)` is intuitive, yet it mixes two things:

1. **The rule for one step of computation**: if `n = 0` return `1`; otherwise multiply `n` by the result for the smaller subproblem.
2. **How that rule is wired to itself**: the name `factorial` is used to continue recursing.

The `F` view separates these two parts:

~~~text
                         Rule for a single step
                                  |
                                  v
                    F(g) = function using g to continue
                                  ^
                                  |
                       find f such that F(f) = f
                                  |
                                  v
                       Complete recursive function
~~~

This is helpful when studying program semantics, building tree processors, describing *interpreters*, or verifying recursion laws. In production code, **there is no requirement to replace every named recursion with `fix`**; in many places, direct recursive calls are easier to read.

## 3. Expressing Fixed Points with the Higher-Order Function `fix`

We want a utility that takes operator `F` and returns a function `f` behaving like `F(f)`.

For single-argument functions, the recursive wiring can be built with a closure:

~~~ts
type Unary<A, B> = (input: A) => B;

function fix<A, B>(
  build: (self: Unary<A, B>) => Unary<A, B>
): Unary<A, B> {
  let implementation: Unary<A, B> | undefined;

  const self: Unary<A, B> = (input: A): B => {
    if (implementation === undefined) {
      throw new Error("Recursive call made before initialization finished");
    }
    return implementation(input);
  };

  implementation = build(self);
  return self;
}

const factorialViaFix = fix<bigint, bigint>(
  recur => n => {
    if (n < 0n) {
      throw new RangeError("Factorial is only defined for n >= 0");
    }
    return n === 0n ? 1n : n * recur(n - 1n);
  }
);

console.log(factorialViaFix(0n)); // 1n
console.log(factorialViaFix(5n)); // 120n
~~~

The signature of `fix` reads:

\[
\mathrm{fix} : ((A\rightarrow B)\rightarrow(A\rightarrow B))
\rightarrow(A\rightarrow B).
\]

And the desired property is:

\[
\mathrm{fix}(F)\simeq F(\mathrm{fix}(F)),
\]

where \(\simeq\) refers to **observable behavioral equivalence**, not necessarily identical object identity in memory. For instance, `self === implementation` is not a necessary condition for this equivalence.

**Implementation mechanism:** `build(self)` receives an already-created `self` function, while `self` will invoke `implementation` once `implementation` is assigned. The closure links both sides. Here a local variable is initialized once; it never escapes as externally mutable state. With a pure `build` and deterministic calls, the recursive function's behavior can be pure, even though the implementation uses a local assignment.

An important precondition: `build` must **return a function without calling `self` immediately during construction**. The pattern `recur => n => ...` satisfies this: recursive calls only happen when a consumer actually calls the finished function. If `build` eagerly calls `self` before returning, `fix`'s guard branch will throw an error.

### Self-Checking the Equation

When `factorialViaFix` is called with `5n`, the function produced by the equivalent `factorialStep` requests `5n * self(4n)`; `self(4n)` continues invoking the body for `4n`; down until `self(0n)` returns `1n`. Thus both sides `f(5)` and `F(f)(5)` produce the same result.

Do not interpret this as the language solving an algebraic system ahead of time to precompute the entire value table of `f`. `fix` merely **constructs a self-calling computation structure**, and concrete values are computed when the function is called.

## 4. Fixed Points in Lambda Calculus: The Y Combinator

In **untyped lambda calculus**, recursion can be described without any variable name referring to the function itself. A famous expression is the **Y fixed-point combinator**:

\[
Y = \lambda F.(\lambda x.F(x\,x))(\lambda x.F(x\,x)).
\]

Here, \(\lambda x.E\) means a function taking `x` and evaluating `E`; `x\,x` is **self-application** of a function expression to itself.

Applying `Y` to an operator `F`, beta-reduction steps show:

\[
\begin{aligned}
YF
&= (\lambda x.F(x\,x))(\lambda x.F(x\,x))\\
&\longrightarrow_\beta
F((\lambda x.F(x\,x))(\lambda x.F(x\,x)))\\
&=F(YF).
\end{aligned}
\]

We obtain the equation `YF = F(YF)` under the appropriate reduction relation. Thus `Y` provides a **self-reference** mechanism solely from function application, without needing a pre-declared recursive function name.

Points to understand clearly:

- This formula belongs to **untyped lambda calculus**. The self-application expression `x x` cannot be typed in ordinary *simply typed lambda calculus* without extending the type system.
- `Y` is a formal description, **not advice to copy the raw expression into JavaScript**.
- Having a recursion mechanism in a formal language **does not guarantee** calls will terminate: a computation can keep expanding forever without producing a final value.

### Why Does Y Easily Fail Under Eager Argument Evaluation?

JavaScript/TypeScript primarily uses **call-by-value**: before calling a function, it evaluates argument expressions to values. With `YF`, reduction leads to `F(YF)`; yet to call `F`, this evaluation style tries to finish evaluating argument `YF` first. Computing `YF` again demands itself, causing an infinite evaluation loop even when `F` defines a base branch.

Under **normal-order** or *non-strict* evaluation, the self-referential argument can be deferred; computation only unfolds recursion in branches that actually need it. That is why evaluation strategy is crucial when discussing fixed-point combinators.

## 5. Deferring Self-Reference in Strict Languages: The Idea Behind Z

A variant commonly called the **Z combinator** delays the recursive call by wrapping it inside a function taking an argument:

\[
Z = \lambda F.
(\lambda x.F(\lambda v.(x\,x)\,v))
(\lambda x.F(\lambda v.(x\,x)\,v)).
\]

The crucial difference from `Y` is that the self-application sits **inside `\lambda v`**. In call-by-value, a lambda expression itself is already a value; the evaluator does not need to compute `(x x) v` until that deferred function is called.

If `F` has the form `recur => n => ...` and only calls `recur` after receiving `n`, the deferral mechanism allows handling the base branch and unfolding recursion on demand. This can be seen in the table:

| Mechanism | Where does self-reference appear? | Impact of call-by-value |
| --- | --- | --- |
| Classic `Y` | Argument `x x` needs immediate evaluation | Can expand infinitely before entering business body |
| `Z` (unary functions) | Inside `λv.(x x) v` | Defers self-application until recursive call |
| `fix` via closure in TypeScript | Inside `self(input)` | Runs when the user calls the returned function |

For a suitable `F`, `ZF` exhibits fixed-point behavior in the sense of functional equivalence (possibly requiring eta-equivalence), without necessarily creating **the exact same function object** as `F(ZF)`.

In real TypeScript, using `fix` with a closure as in Section 3 is simpler and easier to type-check than encoding `Z` directly with self-application. The shared underlying idea is **wiring the recursive loop lazily**, rather than forcing self-reference evaluation when constructing the function.

## 6. Which Solution Does Recursion Have? Why Do We Need the “Least Fixed Point”?

The equation `f = F(f)` is not enough to assert there is always a **single** meaningful solution. Take the identity operator:

\[
F(g)=g.
\]

Every function `g` is a fixed point of `F`. Therefore, “a fixed point” and “the fixed point chosen as a program's semantics” are not always the same concept.

In *domain theory*, we can examine **partial functions**: a function may produce results only for some inputs, while other inputs have no defined result yet (which can represent non-terminating computations).

Notation:

- \(\bot\) (*bottom*) is the “no result yet / no computational information” element in a semantic domain; **not identical** to JavaScript's `undefined` value.
- \(f\sqsubseteq g\) means information already defined in `f` is preserved by `g`; `g` may define additional results.
- \(F^0(\bot)=\bot\), \(F^1(\bot)=F(\bot)\), \(F^2(\bot)=F(F(\bot))\), etc.

Under suitable domain conditions, such as a **pointed \(\omega\)-CPO** and a **Scott-continuous** operator `F`, Kleene's fixed-point theorem yields:

\[
\operatorname{lfp}(F)
=\bigsqcup_{k\ge 0}F^k(\bot).
\]

Here \(\bigsqcup\) is the least upper bound of a chain of approximations carrying ever more information. \(\operatorname{lfp}\) is the **least fixed point** under the information ordering. Do not omit the continuity and domain-structure assumptions: not every arbitrary operator on every set obeys this formula.

### Observing Approximations of Factorial

Let `F` be the factorial-building operator from Section 1. Starting from the completely undefined function:

| Approximation | Inputs with results | Typical output |
| --- | --- | --- |
| \(h_0=\bot\) | No inputs yet | Undefined at every `n` |
| \(h_1=F(h_0)\) | `n = 0` | `h1(0) = 1` |
| \(h_2=F(h_1)\) | `n = 0, 1` | `h2(1) = 1` |
| \(h_3=F(h_2)\) | `n = 0, 1, 2` | `h3(2) = 2` |
| \(h_4=F(h_3)\) | `n = 0, 1, 2, 3` | `h4(3) = 6` |
| \(\bigsqcup_k h_k\) | All finite natural numbers | Mathematical factorial function |

The first step already produces a result at `0` because the base branch **does not need to call** `h0`. The next step defines `1` because it can use `h1(0)`; continuing this way, each application of `F` adds one meaningful level of recursion.

This is an intuitive formal interpretation: **a recursive definition can be understood as the information limit of finite unfoldings**. It also explains why base cases are essential for terminating computations.

## 7. Fixed Points Do Not Imply Termination

Consider the definition:

~~~ts
function forever(n: number): number {
  return forever(n);
}
~~~

Formally, it still describes a self-reference. Yet for any `n`, there is no base branch and no progress on the input. Executing it in JavaScript can lead to a stack overflow; in a partial-function semantic model, this function produces no numeric result and corresponds to \(\bot\) behavior.

Important distinctions:

- **A recursive definition can be written:** a way exists to wire a function call to itself.
- **Has semantic meaning:** theory can explain self-reference, including non-terminating cases.
- **Terminates on specific inputs:** in finitely many execution steps, the function actually returns a result.
- **Resource safety:** even mathematically terminating recursion can overflow the stack or exhaust memory at runtime.

### Proving Termination Using a Decreasing Measure

For factorial on non-negative integers, we can pick a **ranking function / variant** equal to `n` itself:

1. The domain of `n` is the set of non-negative integers, which has no infinite strictly decreasing chains.
2. The base branch `n = 0` makes no further recursive calls.
3. Each step `n > 0` calls `n - 1`, strictly smaller than `n` and still within the domain.

Thus, mathematically, the factorial definition terminates on all non-negative integers. With TypeScript executing on a standard call stack, overly large inputs can still cause stack errors before finishing; a mathematical termination proof does not automatically solve machine limits.

### Distinguishing Correctness via Induction

To prove `factorial(n) = n!`, we can use induction on `n`: true at `0`; assuming true for `n-1`, the recursive branch returns `n * (n-1)! = n!`. This proof differs from testing a few inputs with `console.log`; testing is useful, yet does not replace a general proof.

## 8. Recursion, Folds, and Design-Level Choices

Many recursive algorithms over lists can be expressed using a **fold**, a higher-order function that hides iteration/recursion behind a small interface.

Summing example:

~~~ts
const sum = (values: readonly number[]): number =>
  values.reduce((acc, value) => acc + value, 0);

console.log(sum([2, 3, 4])); // 9
console.log(sum([]));        // 0
~~~

Mathematical form of a list fold:

\[
\operatorname{foldr}(c,z,[])
=z,
\]

\[
\operatorname{foldr}(c,z,x::xs)
=c(x,\operatorname{foldr}(c,z,xs)).
\]

This is also recursion with a base branch and an inductive step, yet callers of `foldr` supply only the **combining rule** `c` and **initial value** `z`. Picking `z` properly determines the meaning of an empty list.

In real applications, prefer domain-meaningful traversals when they suffice: `map`, `filter`, `reduce`, `some`, `find`, or tree folds. `fix` is most useful when wanting to model recursive loops as first-class entities that can be passed, altered, or studied—for example, writing a small interpreter or building a library for recursive structures.

### A Fold Example on Binary Trees

~~~ts
type Tree<T> =
  | { kind: "leaf"; value: T }
  | { kind: "branch"; left: Tree<T>; right: Tree<T> };

function foldTree<T, R>(
  tree: Tree<T>,
  onLeaf: (value: T) => R,
  onBranch: (left: R, right: R) => R
): R {
  if (tree.kind === "leaf") return onLeaf(tree.value);
  return onBranch(
    foldTree(tree.left, onLeaf, onBranch),
    foldTree(tree.right, onLeaf, onBranch)
  );
}

const example: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 2 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 3 },
    right: { kind: "leaf", value: 4 }
  }
};

const treeSum = foldTree(example, value => value, (a, b) => a + b);
console.log(treeSum); // 9
~~~

`foldTree` is a way to reuse **the recursive shape of a tree**; arguments `onLeaf` and `onBranch` pick the meaning of the fold. Callers do not have to repeat the logic of traversing each branch.

## 9. Lazy Recursion and Generating Infinite Structures

In lazy evaluation contexts, we can describe an infinite structure by **generating the next part on demand**, provided each element can be produced in finitely many steps. This property is called **productivity**, distinct from requiring the entire computation to terminate.

Illustrative example of a natural-number sequence:

~~~ts
function* naturals(start = 0): Generator<number, void, unknown> {
  let current = start;

  while (true) {
    yield current;
    current += 1;
  }
}

const numbers = naturals();
console.log(numbers.next().value); // 0
console.log(numbers.next().value); // 1
console.log(numbers.next().value); // 2
~~~

This generator never finishes on its own, yet each `next()` call can return an element in finitely many steps. In languages with lazy lists, an infinite sequence of `1`s can be written as an equation:

\[
\mathrm{ones}=1:\mathrm{ones}
\]

where `:` constructs a list cell with head `1` and a deferred tail. The equation's fixed point is an infinite list; consumers demand only a finite prefix. **Productivity** requires each recursive round to supply a piece of output before recursing further, often described via *guarded corecursion*.

Warning: operations that try to collect **all** output, such as `[...naturals()]`, will not terminate and can keep consuming memory. Furthermore, JavaScript generators are stateful iterators with local mutable state; they are tools to illustrate on-demand evaluation, not synonymous with shared/memoized immutable lists across all functional languages.

## 10. Trade-Offs and Limits of Recursive Representations

| Representation | Advantages | Limitations to know |
| --- | --- | --- |
| Named recursion | Clear, close to mathematical formulas, easy to debug | Call stack can grow with depth |
| `fix` via closure | Separates single-step rule from self-reference mechanism | More abstract; must ensure `build` does not call `self` during initialization |
| `Y` combinator | Illustrates recursion in untyped lambda calculus | Cannot be dropped verbatim into call-by-value and expected to work |
| `Z` combinator or deferral | Explains self-reference in strict languages | Hard to read and hard to type when encoded directly |
| Specialized fold | Avoids rewriting recursive traversal on structures | Only fits when computation matches that fold shape |
| Loop or trampoline | Can control stack depth | Requires explicit state structures or trampolines |

Different languages and runtimes have different *tail-call optimization* rules. **Do not assume** JavaScript/TypeScript optimizes every tail recursion into a loop. For very large depths, loops, iterative folds, or trampolines may be more suitable. A trampoline turns the next call step into a value representing work, and then a driver loop executes those steps without growing stack depth on every step.

Memoization can reduce redundant computations in some recursive functions (e.g., naive Fibonacci), at the cost of cache memory and managing data lifetimes. If a function has side effects like logging, API calls, or mutating globals, pure expression substitution laws no longer apply directly; fixed-point wiring still connects calls, yet reasoning about outcomes must account for side effects.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “A fixed point is an input `n` such that `f(n) = n`.” | In this lesson, a fixed point is a **function `f`** satisfying `F(f) = f`. |
| “Finding a fixed point guarantees the program terminates.” | False. Recursion may lack a base branch or fail to make progress toward a base branch. |
| “`fix` precomputes all values of the recursive function.” | False. It wires calls to the computation rule; results are computed on call. |
| “Every operator has a unique fixed point.” | False. Domains, ordering, and assumptions matter; there may be many or none under a model. |
| “`Y` runs identically across all evaluation strategies.” | False. Call-by-value and non-strict evaluation differ in how self-application is evaluated. |
| “`Z` guarantees every recursion runs correctly and halts.” | False. It helps defer self-application in suitable situations; it does not prove termination. |
| “Pure functions cannot be recursive.” | False. Pure recursion can compute results solely from inputs without touching external state. |
| “Recursion on infinite structures is always useless.” | Not necessarily. Lazy structures can yield finite prefixes when defined productively. |

## 12. Self-Check Exercises

**Exercise 1 — Finding the operator on functions.** Write the operator `F(g)(n)` corresponding to summing numbers from `0` to `n`, where `sumTo(0) = 0` and `sumTo(n) = n + sumTo(n - 1)` for `n > 0`. Identify the base branch and the desired fixed point.

**Exercise 2 — Using `fix`.** Apply the `fix` function from Section 3 to write `sumToViaFix` on non-negative integers. What does `sumToViaFix(4)` evaluate to? State the condition to avoid infinite recursion.

**Exercise 3 — Approximations from \(\bot\).** For the factorial operator, on which inputs does `F²(⊥)` return values? Why can `F³(⊥)` return `2` at `n = 2`?

**Exercise 4 — Y vs. Z.** In a call-by-value language, why does passing the result of self-application directly to `F` easily lead to an infinite loop? What does the `λv` part in `Z` solve, and what does it **not** guarantee?

**Exercise 5 — Recursion or fold?** One program needs to sum elements in a finite list, while another needs to traverse a recursive syntax structure made of multiple node kinds. When does `reduce` or a specialized `foldTree` reduce complexity compared to hand-written recursive functions?

**Exercise 6 — Termination and productivity.** Contrast `forever(n) = forever(n)` with the `naturals()` generator from Section 9 regarding ability to supply values to consumers. Why is converting an infinite generator into a complete array still problematic?

**Reference hints:** Exercise 1: `F(g)(n) = (n === 0 ? 0 : n + g(n - 1))`, and `sumTo = F(sumTo)`. Exercise 2: `fix<number, number>(recur => n => n === 0 ? 0 : n + recur(n - 1))` after validating `n` is a non-negative integer, result `10`. Exercise 3: `F²(⊥)` defines `0!` and `1!`; the third step uses `1!` to compute `2!`. Exercise 4: `λv` defers the self-application call until an argument is supplied; it does not guarantee termination. Exercise 5: folds fit when the problem follows the structure's exact combining shape without needing custom recursive branch management. Exercise 6: `forever` supplies no results, while `naturals` supplies each element, yet there is no “finite complete array” to materialize.

---

**Takeaway:** Recursion can be written as **finding a function `f` such that `F(f) = f`**. `fix` turns a single-step rule into a recursive function; the `Y` combinator shows self-reference emerging from untyped lambda calculus, while `Z` illustrates the role of deferral in strict languages. The **least fixed point** helps explain recursion's meaning via information approximations, while proving termination, productivity, and memory/stack limits remain distinct questions when implementing programs.
