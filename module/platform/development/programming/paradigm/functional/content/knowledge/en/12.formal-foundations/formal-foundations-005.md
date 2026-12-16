# Expression Substitution via Beta-Reduction

In **Functional Programming**, we frequently encounter expressions like `double(5)`, `map(f, items)`, or `compose(f, g)(x)`. When a function call is made, conceptually, **the argument is bound to the parameter of the function body**, and then the body is evaluated further. **Beta-reduction (β-reduction)** is the rule formalizing that substitution step in **lambda calculus**.

Beta-reduction is the foundation for reasoning about pure functions, composition, higher-order functions, and recursion. It also explains why we must distinguish **free variables** from **bound variables**, why substituting an expression into a function body must **avoid variable capture**, and why eager/lazy evaluation strategies affect termination, amount of work, and when side effects occur.

This lesson belongs to the **Formal Foundations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand the rule, practice reducing accurately, and connect it to software design, rather than merely memorizing symbol manipulations.

After this lesson, you will be able to:

- Read lambda calculus syntax and identify **scope**, **free variables**, and **bound variables**.
- Perform beta-reduction using **capture-avoiding substitution**.
- Use **alpha-conversion** to safely rename bound variables.
- Identify **redexes**, **normal forms**, non-terminating recursion, and the effects of evaluation strategies.
- Explain the relationship between beta-reduction, **referential transparency**, immutability, Functor/Monad, and side-effect boundaries in programming languages.

## 1. Lambda Calculus: A Minimal Model of Functions

Lambda calculus uses three basic expression forms:

| Construct | Notation | Meaning |
| --- | --- | --- |
| **Variable** | \(x\) | A variable name |
| **Function abstraction** | \(\lambda x.M\) | A function with parameter \(x\) and body \(M\) |
| **Function application** | \(M\;N\) | Apply function expression \(M\) to argument \(N\) |

With \(M\) and \(N\) as lambda expressions, the abstract syntax is:

\[
M,N ::= x \mid (\lambda x.M) \mid (M\;N).
\]

The expression **\(\lambda x.x\)** is the *identity* function: it takes a value and returns that exact value. The expression **\(\lambda x.\lambda y.x\)** is a curried two-argument function that returns the first argument.

Several reading conventions help avoid confusion:

1. **Application associates to the left**: `f x y` is understood as `((f x) y)`.
2. **A lambda body extends maximally to the right** if unparenthesized: `λx. x y` means `λx. (x y)`, not `(λx. x) y`.
3. **Multiple parameters are written concisely**: `λx.λy.M` is often written `λx y.M`.
4. **Pure lambda calculus does not come with built-in** numbers, addition, or `if` like practical languages. They can be encoded with functions or added by extending the system with primitive constants and operations.

Examples:

~~~text
λx.x                  -- identity function
λx.λy.x               -- select the first argument
(λx.x) a              -- apply identity to a
(λf.λx.f (f x)) g     -- take g, then build a function applying g twice
~~~

When reasoning, we care about **function structure and substitution rules**, not how many bytes must be allocated for each function at runtime.

## 2. The Beta-Reduction Rule

An expression in the form of **a lambda function applied directly to an argument**:

\[
(\lambda x.M)\;N
\]

is called a **beta-redex** (a position reducible via beta).

Reduction rule:

\[
\boxed{(\lambda x.M)\;N \;\longrightarrow_{\beta}\; M[x:=N]}
\]

Where \(M[x:=N]\) means **replace every *free* occurrence of \(x\) in \(M\) with \(N\)**, provided the substitution **does not cause any free variable in \(N\) to become unintentionally bound**.

Basic examples:

~~~text
(λx.x) a
    →β a

(λx.x x) f
    →β f f

(λx.λy.x) a
    →β λy.a
~~~

With built-in addition in an extended language:

~~~text
(λx.x + 3) 4
    →β 4 + 3       -- beta step: replace x with 4
    →  7           -- primitive addition computation step
~~~

**The beta step** is the *expression substitution* step; the subsequent arithmetic computation is a different kind of execution rule, often called **delta-reduction (δ-reduction)** in systems with primitive constants and operators. Distinguishing the two steps helps read a formal transformation sequence accurately.

### 2.1. Example with Higher-Order Functions and Currying

Consider the expression:

\[
((\lambda f.\lambda x.f(f\;x))\;g)\;a.
\]

We reduce step by step:

~~~text
((λf.λx.f (f x)) g) a
→β (λx.g (g x)) a         -- substitute g into free positions of f
→β g (g a)                -- substitute a into free position of x
~~~

This is how a higher-order function creates a new function by **composition**. If `g` increments by one and `a = 3`, the result is `5`; specifically, the numeric addition step belongs to the semantics of function `g`, not pure beta rules.

## 3. Scope, Bound Variables, and Free Variables

To substitute correctly, one must first know **which lambda binds which variable name**.

In `λx.M`, the notation `λx` binds matching occurrences of `x` **within body M**. A variable occurrence not bound by a corresponding lambda is called a **free variable**.

Examples:

~~~text
λx.x                 -- x is bound
λx.x y               -- x is bound, y is free
λx.λy.x y            -- both x and y are bound
λx.λx.x              -- x in the innermost body is bound by the innermost λx
(λx.x) y             -- y is free; x in the function is bound
~~~

The free variable set is defined recursively:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\;N) &= FV(M)\cup FV(N),\\
FV(\lambda x.M) &= FV(M)\setminus\{x\}.
\end{aligned}
\]

Examples:

\[
FV(\lambda x.x\;y)=\{y\},
\qquad
FV((\lambda x.x)\;y)=\{y\},
\qquad
FV(\lambda x.\lambda y.x\;y)=\varnothing.
\]

The concept of **free variable** is tied to **context**. In a real program, a function's free variable may correspond to a value held by a **closure** from an outer scope. In formal lambda calculus, free variables are names not bound by the expression under consideration itself.

### 3.1. Shadowing: An Inner Lambda Hides an Outer Name

~~~text
λx.λx.x
    ^  ^
    |  +-- x in body is bound by the inner λx
    +----- outer λx no longer affects that x
~~~

Therefore:

~~~text
(λx.λx.x) a
→β λx.x
~~~

We must not substitute `a` for `x` inside `λx.x`, because those `x`s are **not free relative to the outer lambda's body**. This is a scoping rule, not an arbitrary exception.

## 4. Alpha-Conversion: Renaming Bound Variables

Before reducing an expression, we may need to **rename a parameter** to avoid collision. This renaming operation is **alpha-conversion (α-conversion)**.

\[
\lambda x.M \;\equiv_{\alpha}\; \lambda z.M[x:=z]
\]

provided \(z\) is a **fresh, suitable** name and the renaming affects only occurrences bound by `λx` itself; it must not capture free variables or replace variables bound by an inner lambda of the same name.

Valid examples:

~~~text
λx.x            ≡α λz.z
λx.λy.x         ≡α λp.λy.p
λx.λx.x         ≡α λz.λx.x
~~~

Example that is **not alpha-equivalent**:

~~~text
λx.y      ≠α λy.y
~~~

The left expression has `y` **free**; the right expression has `y` **bound**. Renaming `x` to `y` here alters the expression's meaning.

Two alpha-equivalent expressions differ only in the **names of bound variables**. In most lambda calculus reasoning, these expressions are considered to have the same meaning.

## 5. Capture-Avoiding Substitution: Do Not Let Variables Be "Captured"

The most important challenge when performing beta-reduction is **avoiding variable capture**. If an argument containing a free variable is substituted underneath a lambda of the same name, that variable can unexpectedly become bound.

Consider:

\[
(\lambda x.\lambda y.x)\;y.
\]

If we *naively* replace `x` with `y`:

~~~text
(λx.λy.x) y
→ wrong: λy.y
~~~

In the original argument, `y` is a **free variable**. After the wrong substitution, `y` gets bound by `λy` in the result. The function was supposed to return the **value of `y` supplied from outside**, whereas `λy.y` is the **identity function** accepting a new value. The two behaviors are completely different.

The right approach is to **rename the inner parameter before substituting**:

~~~text
(λx.λy.x) y
≡α (λx.λz.x) y     -- rename bound y to fresh z
→β λz.y             -- substitute y for x; y remains free
~~~

The correct result is **\(\lambda z.y\)**. `z` is a fresh name that causes no collision in the expression. One can pick another fresh name, such as `t`, and the result **\(\lambda t.y\)** is still alpha-equivalent.

### 5.1. Recursive Substitution Rules

The notation \(M[x:=N]\) represents **capture-avoiding substitution**. With \(y\ne x\), we have:

| Case | Rule |
| --- | --- |
| Encountering the variable to replace | \(x[x:=N]=N\) |
| Encountering another variable | \(y[x:=N]=y\) |
| Encountering function application | \((M\;P)[x:=N]=(M[x:=N])\;(P[x:=N])\) |
| Encountering lambda binding x itself | \((\lambda x.M)[x:=N]=\lambda x.M\) |
| Encountering lambda binding y ≠ x and \(y\notin FV(N)\) | \((\lambda y.M)[x:=N]=\lambda y.(M[x:=N])\) |
| Encountering lambda binding y ≠ x but \(y\in FV(N)\) | Rename `y` to a suitable fresh variable, then continue substituting |

In the last case, pick a **fresh** \(z\) that does not collide with relevant variables, then perform:

\[
(\lambda y.M)[x:=N]
\;\equiv_{\alpha}\;
\lambda z.\big(M[y:=z]\big)[x:=N],
\]

where changing `y` to `z` must **only rename occurrences bound by the lambda under consideration**. Simply put: **do not mistakenly rename variables belonging to an inner lambda**.

Note: if `x` does not occur free in the body being substituted into, substitution does not change the result; renaming can be skipped.

### 5.2. An Example with Multiple Scope Layers

~~~text
(λx.λy.λz.x y) y

≡α (λx.λu.λz.x u) y
→β λu.λz.y u
~~~

Before substituting, the middle lambda's name `y` must be renamed to `u` to avoid capturing the free `y` from the argument. The name `z` does not collide so it is preserved. The result is a two-parameter function with body **`y u`**, in which `y` remains free.

Practical rule of thumb: **identify free variables in the argument, then check the lambdas enclosing the substitution site**. If there is a name collision, alpha-conversion is required first.

## 6. Step-by-Step Beta-Reduction: Picking Redexes and Executing

An expression may contain multiple reducible positions. When solving exercises, use a consistent procedure:

1. **Locate a redex**: find `(λx.M) N`, i.e., a lambda directly applied to an argument.
2. **Determine the scope** of `x`; note inner lambdas and free variables of `N`.
3. **Alpha-convert if needed** to avoid variable capture.
4. **Substitute free occurrences of x** in `M` with `N`.
5. **Repeat** for the next redex until reaching the desired result or recognizing that the process does not terminate.

Example:

~~~text
((λx.λy.x y) (λz.z)) a
→β (λy.(λz.z) y) a
→β (λz.z) a
→β a
~~~

In the first step, the entire **`λz.z`** is substituted into `x`. In the next step, we apply the new function to `a`. Finally, the identity function returns `a`.

### 6.1. Not Every Application Is a Beta-Redex

~~~text
f x                 -- not yet a beta-redex: f does not appear as a lambda
(λx.x) y            -- is a beta-redex
((λx.x) f) y        -- contains beta-redex (λx.x) f inside
λz.((λx.x) z)       -- contains a beta-redex in the function body
~~~

An expression with **no beta-redexes anywhere** is called a **beta-normal form**. For example, **`λx.x`** and **`f a`** (with `f` and `a` as variables) contain no beta-redexes; the expression **`λz.((λx.x) z)`** still has a redex in its body.

### 6.2. No Need to Substitute Only a "Final Value" Immediately

Beta-reduction substitutes **an expression**, not necessarily an already-evaluated result. Consider:

~~~text
(λx.x x) ((λy.y) a)
→β ((λy.y) a) ((λy.y) a)
~~~

The step above is a valid beta-reduction under outermost reduction: the unreduced argument was substituted into **two positions**, creating two syntactic copies. We could also reduce the argument first and then perform:

~~~text
(λx.x x) ((λy.y) a)
→β (λx.x x) a
→β a a
~~~

In pure lambda calculus, both sequences can lead to **`a a`**. In a runtime, *copying an expression* versus *evaluating and sharing the result* impacts performance and can alter behavior if the argument carries side effects.

## 7. Evaluation Strategies: What Does Reduction Order Change?

Beta-reduction describes **valid transformation steps**, while an **evaluation strategy** determines **which redex is chosen first**. Two common strategies in theoretical discussions:

| Strategy | Idea | Key note |
| --- | --- | --- |
| **Normal-order** (leftmost, outermost first) | Reduce the leftmost outermost redex first, even if arguments are not yet evaluated | If a beta-normal form exists in pure lambda calculus, this strategy will find it |
| **Applicative-order** (argument/innermost first) | Attempt to reduce arguments before applying the function | May loop infinitely even when outermost reduction produces a result |

This describes reduction strategies in lambda calculus. When talking about real **runtimes**, the terms usually used are **call-by-value**, **call-by-name**, and **call-by-need**; they are not strictly equivalent to “reduce every position to normal form” because runtimes usually evaluate only the parts needed for the program.

### 7.1. Classic Example: Non-Terminating Argument

Let:

\[
\Omega=(\lambda x.x\;x)(\lambda x.x\;x).
\]

Reducing \(\Omega\) yields **itself**:

~~~text
(λx.x x) (λx.x x)
→β (λx.x x) (λx.x x)
→β ...
~~~

Thus, \(\Omega\) has no beta-normal form. Consider:

\[
(\lambda x.a)\;\Omega.
\]

**Outermost reduction**:

~~~text
(λx.a) Ω
→β a          -- x is unused in the body
~~~

**Argument-first reduction**:

~~~text
(λx.a) Ω
→ attempt to reduce Ω
→ Ω
→ Ω
→ ...         -- never reaches the outer function call
~~~

This example demonstrates an expression that **has a normal form**, yet an argument-first strategy may still fail to find the result.

### 7.2. Call-by-Value, Call-by-Name, and Call-by-Need

| Model | General behavior |
| --- | --- |
| **Call-by-value** | Evaluates arguments to values before entering the function body. |
| **Call-by-name** | Defers arguments; each time an argument is needed, the argument expression may be re-evaluated. |
| **Call-by-need** | Defers and **shares/memoizes** the evaluation result to avoid recomputing the same expression. |

**JavaScript/TypeScript** primarily uses call-by-value for regular function calls; **Haskell** uses non-strict evaluation following a call-by-need approach. Expressions are evaluated by Haskell only as far as needed, rather than automatically normalizing every function body completely.

For pure computations, different strategies can yield the same result when they all terminate. However, they can differ dramatically in time, memory, and the ability to return finite answers from infinite structures.

### 7.3. Distinguishing Normal Form and Weak Head Normal Form

**Normal form** has no beta-redexes anywhere. Lazy runtimes typically only need **weak head normal form (WHNF)**, meaning knowing the outermost structure of a value, such as a lambda or a constructor, without needing to compute all inner fields yet.

Haskell example:

~~~haskell
value = Just (1 + 2)
~~~

To know that `value` has the **Just** constructor, the runtime does not yet have to compute `1 + 2`. Only when printing the number inside is the addition demanded. Thus, **evaluating a value** and **reducing an entire expression to normal form** are two different goals.

## 8. Normalization and Equivalence

In pure lambda calculus, an expression is called **normalizing** if there exists **at least one finite sequence of beta-reductions** bringing it to beta-normal form.

Not every expression is normalizing. For example, \(\Omega\) above does not terminate. The existence of beta-reduction is **not proof that every program halts**.

A foundational property is **Church–Rosser / confluence**: if a pure expression can reduce along two different paths, those intermediate results can be reduced further to reach a common result, up to alpha-equivalence when appropriate.

~~~text
            M
           / \
          /   \
         v     v
        M1     M2
          \   /
           v v
            P
~~~

Important corollary: **if a beta-normal form exists, it is unique up to alpha-equivalence**. This does not mean every evaluation order terminates; one strategy may get stuck in an infinite reduction sequence.

### 8.1. Alpha, Beta, and Eta Are Not the Same

Three names that appear often in formal foundations:

| Rule | Example | Meaning |
| --- | --- | --- |
| **Alpha (α)** | `λx.x ≡α λy.y` | Valid renaming of bound variables |
| **Beta (β)** | `(λx.M) N →β M[x:=N]` | Function application via substitution |
| **Eta (η)** | `λx.f x →η f` if `x ∉ FV(f)` | Simplification reflecting viewing a function by its application behavior |

Eta-reduction relies on **extensionality**: two functions are equivalent when they produce the same result for every appropriate argument. In practical languages with effects, differences in expression evaluation timing, exception timing, and I/O interactions can make eta-like transformations **fail to preserve observable behavior**. One should not mechanically apply formal rules of pure systems to arbitrary code with side effects.

## 9. Beta-Reduction and Referential Transparency

**Referential transparency** is the idea that an expression can be replaced with its value without changing the program's meaning in the same context. When all computations are pure, transforming and composing expressions using lambda calculus becomes a powerful way to reason about programs.

Example with pure computation in TypeScript:

~~~typescript
const increment = (n: number): number => n + 1;
const twice = (f: (n: number) => number) =>
  (x: number): number => f(f(x));

const result = twice(increment)(3); // 5
~~~

Conceptually:

~~~text
twice(increment)(3)
→β ((x) => increment(increment(x)))(3)
→β increment(increment(3))
→  increment(4)
→  5
~~~

The `→β` notation here illustrates **reasoning by substitution**, whereas actual JavaScript execution has function call semantics, closure references, and corresponding integer arithmetic steps. When `increment` is a pure function and the input is fixed, we can easily verify the result without needing an external environment.

### 9.1. Why Side Effects Make Arbitrary Substitution Unsafe

Consider a call using random numbers:

~~~typescript
const duplicateSum = (x: number): number => x + x;

const a = duplicateSum(Math.random());
~~~

In JavaScript, **Math.random()** is called once to obtain the value passed to `x`. If we directly substitute the argument expression into every place `x` is used:

~~~typescript
// Not behaviorally equivalent to a:
const b = Math.random() + Math.random();
~~~

`b` invokes the random source **twice**; `a` invokes it **once**. Beta-reduction in **pure lambda calculus** does not directly model the state and effects of `Math.random()` in this way. If syntactic substitution is treated as an arbitrary optimization in a call-by-value language with effects, we can alter observable results.

Another example:

~~~typescript
const ignore = (_: number): number => 42;
const result = ignore(console.log("side effect") as unknown as number);
~~~

JavaScript must evaluate arguments before calling the function, so the log statement still executes even though the parameter is unused. A transformation like:

~~~text
(λx.42) N →β 42
~~~

can skip `N` in pure lambda calculus or under a lazy strategy, but is **not equivalent to skipping evaluation of an effectful argument in JavaScript**. When moving from theory to real code optimization, the language's evaluation strategy and effect model must be respected.

## 10. Connection to Immutable Data and Function Composition

Beta-reduction is easy to reason about because each function application expresses a **relationship between input and result expression**, without requiring mutation of global variables. This underpins many FP techniques:

- **Pure functions** ensure substitutions match reasoning about results without simulating external effects.
- **Immutable data** prevents passed-in values from being unexpectedly mutated while other functions use them.
- **Higher-order functions** accept or return functions; beta-reduction allows each layer of application to be interpreted clearly.
- **Function composition** describes data flow through successive applications.
- **Recursion** can be expressed using self-reference and fixed points, while raising the question of whether reduction terminates.
- **Lazy evaluation** allows reducing only the parts needed to return an observable result, such as a finite prefix of an infinite sequence.

Composition example:

\[
(\lambda x.f(g\;x))\;a
\longrightarrow_{\beta} f(g\;a).
\]

A function author can reason from `g(a)` and then `f(...)`, provided values and calls meet the proper assumptions. In business systems, a common organization keeps data transformations in a **pure function core**, while placing file, database, HTTP, and clock reads/writes at an **effect-executing boundary layer**.

### 10.1. Does Beta-Reduction "Perform Variable Updates"?

**No.** The beta rule **replaces one expression with another expression**, not an assignment mutating memory slots. An interpreter might use an environment mapping variable names to values instead of copying syntax; in terms of pure semantics, both implementations can be designed to preserve the same result.

This explains why **immutable data** fits FP reasoning: once an expression has a clear meaning given its inputs, reusing it requires no tracking of shared state mutation history.

## 11. Where Functor and Monad Fit in the Formal Picture

**Beta-reduction** is the fundamental rule for **function application**. **Functor** and **Monad** are higher-level abstractions, useful when wanting to transform or chain computations inside a **context** such as `Maybe`, `List`, `Result`, or `IO`.

Haskell example:

~~~haskell
fmap (\x -> x + 1) (Just 2)
-- Just 3

Just 2 >>= (\x -> Just (x + 1))
-- Just 3
~~~

Conceptually, the lambda **`(\x -> x + 1)`** upon receiving `2` still uses function application rules to yield **`2 + 1`**. However:

- **Functor / fmap** describes **how to apply a function within a context** while preserving the context's structure.
- **Monad / bind (`>>=`)** describes **how to chain steps that return values in the same kind of context**.
- **Beta-reduction** does not itself define the meaning of `Just`, create an error-handling system, or explain I/O. Those abstractions have their own rules and algebraic laws.

In particular, **Monad does not mean side effects**: `Maybe` can be used completely purely; `IO` is a mechanism for representing external interactions in Haskell. Lambda theory is the basis for reading the functions passed to `fmap` or `>>=`, but does not replace understanding the laws and semantics of each abstraction.

## 12. Typical Errors When Performing Beta-Reduction

| Mistake | Wrong example | Fix |
| --- | --- | --- |
| **Ignoring variable scope** | `(λx.λx.x) a → λx.a` | Correct result is `λx.x`; the inner `x` is already bound by the innermost lambda. |
| **Capturing free variables** | `(λx.λy.x) y → λy.y` | Alpha-convert `λy` to `λz` first: result `λz.y`. |
| **Misreading application associativity** | Reading `f x y` as `f (x y)` | Default is `(f x) y`. |
| **Equating beta with numeric computation** | `(λx.x+1) 2 →β 3` in one step | The beta step yields `2+1`; the subsequent arithmetic step yields `3`. |
| **Thinking having a redex means it will halt** | Trying to compute \(\Omega\) to a result | \(\Omega\) reduces back to itself forever. |
| **Assuming every reduction order halts if an answer exists** | Trying to compute argument \(\Omega\) in `(λx.a) Ω` | Normal-order returns `a`; argument-first may not halt. |
| **Substituting effectful expressions like pure ones** | Duplicating `Math.random()` when substituting into `x+x` | Must preserve argument evaluation mechanics and number of effects triggered. |
| **Renaming free variables** | `λx.y ≡α λy.y` | Only rename bound variables when it does not cause capture. |

When encountering complex expressions, use full parentheses, note free variables explicitly, and rename bound variables as soon as a collision risk appears.

## 13. Practice: Reduce and Compare Yourself

### Exercise 1 — Identity and Shadowing

Perform beta-reduction:

~~~text
A. (λx.x) (λy.y)
B. (λx.λx.x) a
C. ((λx.λy.x) a) b
~~~

**Solution:**

~~~text
A. (λx.x) (λy.y)
   →β λy.y

B. (λx.λx.x) a
   →β λx.x

C. ((λx.λy.x) a) b
   →β (λy.a) b
   →β a
~~~

In B, the inner `λx` **shadows** the outer lambda's name, so `a` is not substituted into that body. In C, the function selects the first argument.

### Exercise 2 — Detecting Variable Capture

Reduce:

~~~text
(λx.λy.x y) y
~~~

**Solution:**

~~~text
(λx.λy.x y) y
≡α (λx.λz.x z) y
→β λz.y z
~~~

The result is **`λz.y z`**, in which **`y` remains free**. The result `λy.y y` is wrong because it captured the argument's `y`.

### Exercise 3 — Function Applied Twice

Reduce the expression:

~~~text
((λf.λx.f (f x)) (λn.n + 1)) 2
~~~

**Solution:**

~~~text
((λf.λx.f (f x)) (λn.n + 1)) 2
→β (λx.(λn.n + 1) ((λn.n + 1) x)) 2
→β (λn.n + 1) ((λn.n + 1) 2)
→β (λn.n + 1) (2 + 1)
→δ (λn.n + 1) 3
→β 3 + 1
→δ 4
~~~

The `→δ` steps compute addition; the `→β` steps perform expression substitution.

### Exercise 4 — Free or Bound?

Compute the free variable sets of:

~~~text
A. λx. x y
B. (λx. x) (y z)
C. λx.λy. x (y z)
~~~

**Answer:**

~~~text
FV(A) = {y}
FV(B) = {y, z}
FV(C) = {z}
~~~

In C, both `x` and `y` are bound; only `z` is free. This is a skill to do quickly before alpha-conversion or complex argument substitution.

### Exercise 5 — Two Reduction Orders

Given \(\Omega=(\lambda t.t\;t)(\lambda t.t\;t)\). Compare:

~~~text
(λx.result) Ω
~~~

**Answer:** if choosing the **outermost beta-redex** first, the result is **`result`** in one step. If attempting to reduce \(\Omega\) first, the process loops infinitely. The conclusion is not "beta-reduction is contradictory", but rather that **redex selection order affects termination of the evaluation process**.

### Exercise 6 — Connecting to Real Programs

Look at the TypeScript code:

~~~typescript
const calculateTwice = (x: number): number => x + x;
const twicePure = calculateTwice(10);
const twiceRandom = calculateTwice(Math.random());
~~~

**Question:** can we substitute the argument into the function body like `x + x` and duplicate every occurrence of the argument expression?

**Suggested solution:** for `10`, substituting twice preserves the result because it is a pure value. For `Math.random()`, JavaScript execution evaluates the argument once and passes the computed value; replacing with `Math.random() + Math.random()` changes how many times the random source is called. When reasoning from beta-reduction to a language with effects, one must preserve call-by-value semantics or use explicit effect-representation mechanisms.

## 14. Self-Check Before Concluding a Transformation Is Valid

When needing to reduce or optimize an expression in the spirit of FP, check:

1. **Is it actually a redex?** Is a lambda really being applied to an argument?
2. **Are parentheses understood properly?** How do left-associative application and lambda body scope behave?
3. **Which variables are free and which are bound?** Do nested lambdas shadow variable names?
4. **Is there a capture risk when substituting?** If so, must alpha-convert with a suitable fresh name.
5. **Were only free occurrences of the parameter substituted?** Do not replace variables belonging to an inner lambda rebinding the same name.
6. **Are beta steps distinguished from primitive operations?** Addition is not the beta rule itself.
7. **Is the goal normal form or just an observable result?** Eager/lazy runtimes may not evaluate the same amount of expressions.
8. **Are there side effects, non-termination, or work duplication costs?** These determine whether a formal transformation is safe when turned into real code optimization.

**Beta-reduction** gives us a very small rule: apply a function by **substituting the argument into positions where the parameter occurs free**, while **avoiding variable capture**. From that rule emerges how we read higher-order functions, composition, and result reasoning in Functional Programming. When combined with **alpha-conversion**, knowledge of **evaluation strategies**, and **isolating side effects**, we can apply formal reasoning to real-world programs while preserving semantics and execution trade-offs.
