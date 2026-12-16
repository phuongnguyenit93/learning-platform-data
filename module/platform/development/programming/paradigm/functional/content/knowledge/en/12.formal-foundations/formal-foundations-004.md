# Variable Renaming via Alpha-Conversion

In **Functional Programming**, a function is often understood as a transformation from inputs to outputs. When analyzing **pure functions**, higher-order functions, composition, or expression substitution, we need to know **which value** a variable name refers to. Two expressions can use different parameter names while still representing the same function. For instance, `x => x + 1` and `n => n + 1` have the same meaning in contexts without any special dependency on parameter names.

In **lambda calculus**, the operation of renaming a bound variable while preserving the relationship between variables and their declaration sites is called **alpha-conversion**. This is a core concept of the **Formal Foundations** chapter: to substitute expressions accurately, one must first understand *scope* and prevent a free variable from becoming accidentally bound (*variable capture*).

Alpha-conversion changes neither the value nor the algorithm of a function. It changes the **naming** while preserving the **variable-binding structure**. This requirement makes the operation subtler than finding and replacing an entire character string in source code.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **free variables** and **bound variables** in lambda expressions.
2. Determine the **scope of a binder** and recognize name **shadowing**.
3. Perform alpha-conversion correctly, using a sufficiently **fresh** new name to avoid variable capture.
4. Explain **alpha-equivalence** and distinguish it from **beta-reduction**.
5. Apply safe renaming when substituting expressions and reading code with nested functions.

## 1. Lambda Expressions and Variable Binding Rules

Pure lambda calculus has three basic expression forms:

```text
M ::= x          Variable
    | (M N)      Apply function M to argument N
    | (λx.M)     Function with parameter x and body M
```

The notation `λx.M` reads “function taking `x` and returning the result of expression `M`”. Examples:

```text
λx.x           Identity function
λx.(x y)       Function taking x and applying x to y
(λx.x) z       Applying the identity function to z
λx.λy.x        Function taking x and returning a function taking y, final result x
```

The examples `x`, `y`, and `z` here are **variable names**, not algebraic multiplication. The expression `(x y)` means *call x with argument y*. Lambda syntax conventionally uses left-associative function application (`a b c` is `((a b) c)`), while a lambda's body extends to the right unless bounded by parentheses.

In `λx.M`, the symbol `λx` is the **binder**, and `M` is the **scope** of that binder. An occurrence of variable `x` in `M` is bound by this binder provided it is not shadowed by an inner `λx` binder.

Example:

```text
λx. (x (λx. x))
     ^      ^
     |      |
     |      +-- Bound by the inner λx
     +--------- Bound by the outer λx
```

The two `x` characters in the body **do not point to the same binder**. To rename the outer parameter, we only rename the occurrences belonging to the outer binder.

## 2. Free and Bound Variables

An occurrence of a variable is **bound** if it lies within the scope of a matching binder. Conversely, that occurrence is **free** if no binder in the expression under consideration binds it.

Consider `λx.(x y)`:

- `x` in the body is a variable bound by `λx`.
- `y` is a free variable because there is no `λy` in the expression.

Yet in `λx.λy.(x y)`, both occurrences `x` and `y` are bound. The notion “free” must be evaluated **relative to the expression being analyzed**: a name can be free in a sub-expression yet become bound when that sub-expression is placed inside a larger expression.

### 2.1. Rules for Computing the Free Variable Set

Let `FV(M)` be the set of variable names occurring **free** in `M`. We have the recursive definition:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\ N) &= FV(M) \cup FV(N),\\
FV(\lambda x.M) &= FV(M) \setminus \{x\}.
\end{aligned}
\]

The last line states that after wrapping `M` in `λx`, occurrences of `x` that were free in `M` now become bound; other free names remain free.

| Expression | Free variable set | Explanation |
|---|---|---|
| `x` | `{x}` | No binder yet |
| `λx.x` | `∅` | `x` is bound by `λx` |
| `λx.(x y)` | `{y}` | Only `y` lacks a binder |
| `λx.λy.(x y)` | `∅` | Both `x` and `y` have binders |
| `(λx.x) y` | `{y}` | `λx` does not bind `y` outside it |
| `λx.((λx.x) x)` | `∅` | The two `x`s belong to two different binders |

An expression with `FV(M)=∅` is called a **closed term**. If free variables remain, the expression is an **open term**, and its meaning may depend on an environment supplying values for those free variables.

> **Note:** Saying “variable `x` is bound” is often shorthand. More precisely, we examine **each individual occurrence** of `x`. The same name can have both bound occurrences and free occurrences in a large expression.

## 3. Alpha-Conversion: Renaming the Exact Variables Belonging to a Binder

The basic renaming operation:

\[
\lambda x.x \;\equiv_\alpha\; \lambda z.z.
\]

The symbol `≡α` means two expressions are **alpha-equivalent**: they differ only in the naming of bound variables. When choosing the new name `z`, both the binder `λx` and **every occurrence bound by that binder** must be renamed to `z`.

An example with a free variable:

\[
\lambda x.(x\ y)
\;\equiv_\alpha\;
\lambda z.(z\ y).
\]

`y` must remain unchanged: it is a **free variable**, not part of the parameter `x` being renamed.

### 3.1. Formulation and Fresh-Name Condition

Conceptually:

\[
\lambda x.M \;\equiv_\alpha\; \lambda z.M',
\]

where `M'` is formed by renaming **the occurrences of `x` bound by this `λx`** to `z`, and the renaming **does not alter the binding relationship of any variable occurrence**.

A **simple condition, safe enough for manual renaming**, is to pick a name `z` **that does not appear anywhere in the body `M`** (a *fresh* name relative to the body). Doing so avoids capturing free variables and prevents colliding with an inner binder of the same new name. This is a conservative condition, yet easy to apply. Alpha-renaming algorithms can use subtler conditions if they handle nested binders accurately at the same time.

Practical steps:

1. **Identify the binder to rename**, e.g., the outer `λx`.
2. **Mark the binder's scope** and pinpoint the exact occurrences bound by that binder.
3. **Choose a new name not appearing in the body** to ensure safety.
4. **Rename the binder and the marked occurrences**; leave free variables and inner shadowing binders untouched.
5. **Re-verify the binding structure**, rather than just comparing character strings.

### 3.2. Example with Shadowing

Consider:

```text
Before:
λx. ((λx.x) x)

Rename outer binder x → outer:
λouter. ((λx.x) outer)
```

The inner `λx.x` is an **independent** identity function with its own binder named `x`. Renaming the inner `x` to `outer` as well via blind string replacement is no longer “renaming the outer binder” as described.

If desired, we can separately rename the **inner binder** next:

```text
λouter. ((λx.x) outer)
      ≡α
λouter. ((λinner.inner) outer)
```

The final result still preserves two independent binding relationships. This case also demonstrates that **a variable name is not the identity of a binder**: identity is determined by binding position and scope.

## 4. Variable Capture: Why Arbitrary Renaming Breaks Semantics

**Variable capture** occurs when a variable occurrence that was originally **free** becomes **bound** by a binder after a transformation, or when an occurrence originally belonging to one binder gets mistakenly attached to another binder.

### 4.1. Capturing a Free Variable

The expression:

\[
\lambda x.(x\ y)
\]

has `FV = {y}`. If we naively rename `x` to `y`:

\[
\lambda x.(x\ y)
\quad\not\equiv_\alpha\quad
\lambda y.(y\ y).
\]

The originally free variable `y` is now bound by the new binder `λy`. We have changed the **meaning** of the expression while only manipulating names. The difference is visible via the free variable set:

```text
FV(λx.(x y)) = {y}
FV(λy.(y y)) = ∅
```

This is an **invalid** renaming.

### 4.2. Colliding with an Inner Binder

Consider:

```text
Originally:
λx.λy.x

Wrong rename x → y:
λy.λy.y
```

In the original expression, the final result comes from the **outer parameter**. In the second expression, the innermost `y` is bound by the **inner `λy`** binder, so the final function takes from the inner parameter. Both expressions have empty free variable sets, yet they are **not alpha-equivalent**.

The right way to rename is to pick a genuinely fresh name:

```text
λx.λy.x
     ≡α
λz.λy.z
```

Or if we genuinely want the outer binder to be named `y`, rename the inner binder first:

```text
λx.λy.x
     ≡α
λx.λz.x
     ≡α
λy.λz.y
```

The key point here is **renaming binder by binder under collision-avoidance conditions**, not permanently banning a name that has appeared elsewhere. We can rename related binders first to clear the way for the next step.

### 4.3. Invariants of Alpha-Conversion

A valid alpha-conversion preserves:

- The positions and structure of **function applications** and **lambda abstractions**.
- The binder to which every **bound** occurrence points.
- The identity of **free variables** and hence the `FV` set of the entire expression.

Preserving `FV` is a **necessary but not sufficient condition**. For example, `λx.λy.x` and `λx.λy.y` are both closed (no free variables), yet differ in which binder the innermost occurrence references; they are not alpha-equivalent.

## 5. Alpha-Equivalence Is an Equivalence Relation

Alpha-conversion describes **a single safe renaming step**; **alpha-equivalence** describes the property that two expressions can be transformed through one or more safe renaming steps to share the same binding structure.

Example:

```text
λx.λy.(x y)
    ≡α
λa.λy.(a y)
    ≡α
λa.λb.(a b)
```

The first and last expressions differ only in naming. By contrast:

```text
λx.λy.(x y)
λa.λb.(b a)
```

are not alpha-equivalent, because the first applies the **outer parameter to the inner parameter**, while the second does the reverse.

Alpha-equivalence has the three familiar properties of an equivalence relation:

1. **Reflexivity:** `M ≡α M`.
2. **Symmetry:** if `M ≡α N` then `N ≡α M`.
3. **Transitivity:** if `M ≡α N` and `N ≡α P` then `M ≡α P`.

In theoretical reasoning, alpha-equivalent expressions are typically treated as different ways of writing the **same function structure**, ensuring parameter name choices do not affect transformation outcomes.

### 5.1. Looking Through De Bruijn Indices

A representation that avoids dependence on bound variable names uses **de Bruijn indices**. With the convention that index `0` is the nearest binder and `1` is the binder one layer outside it, we have:

```text
λx.λy.(x y)   ↔   λ.λ.(1 0)
λa.λb.(a b)   ↔   λ.λ.(1 0)

λx.λy.(y x)   ↔   λ.λ.(0 1)
```

The first two expressions have the same index structure, so they are alpha-equivalent. The third differs in the order of binder references. De Bruijn indices are useful in compilers and expression processors because they eliminate having to pick fresh variable names when comparing structures. However, when implementing substitution on indices, one must handle **index shifting** properly to preserve scope.

## 6. Alpha-Conversion and Beta-Reduction: An Important Relationship

Alpha-conversion **only renames**. **Beta-reduction** is function application by substituting an argument into a function body:

\[
(\lambda x.M)\ N \;\longrightarrow_\beta\; M[x := N].
\]

The notation `M[x := N]` means replacing **free occurrences of `x` in `M`** with expression `N`. For substitution to be valid, variables **free in `N` must remain free**, unless an intentional enclosing context structure already binds them. This is called **capture-avoiding substitution**.

Simple example:

```text
(λx.x) z
   →β z
```

No alpha-conversion is needed because there is no risk of colliding with an inner binder. Now consider the case:

\[
(\lambda x.\lambda y.x)\ y.
\]

The outer argument is the **free** variable `y`. If we simply replace the string `x` with `y` in the body, we get `λy.y`, and the free `y` has been captured. That result is wrong.

We rename the inner binder `λy` to a fresh name `λz` first:

```text
(λx.λy.x) y
     ≡α
(λx.λz.x) y
     →β
λz.y
```

In the result `λz.y`, variable `y` remains free. This preserves the meaning “a function taking an arbitrary argument and returning the value of `y` from the outer environment”.

### 6.1. Example with Function Application in the Body

```text
(λx.λy.(x y)) y
```

Naive substitution gives a **wrong** result:

```text
λy.(y y)       -- Wrong: the argument's y was captured.
```

Correct substitution:

```text
(λx.λy.(x y)) y
     ≡α
(λx.λz.(x z)) y
     →β
λz.(y z)
```

`z` is just the new parameter, while the free `y` stays intact. The result means “take `z`, then apply `y` (the function provided from outside) to `z`”.

In real-world languages, expression substitution also relates to **lexical scope**. Compilers, interpreters, macro expanders, and AST transformation tools must preserve this rule to avoid producing programs with altered meanings.

## 7. Capture-Avoiding Substitution Rules

Suppose we need to compute `M[x := N]`. We can state the recursive rules:

**Variable case:**

\[
x[x:=N] = N,\quad
y[x:=N] = y \quad (y \ne x).
\]

**Function application case:**

\[
(P\ Q)[x:=N] = (P[x:=N]\ Q[x:=N]).
\]

**Lambda with binder matching the variable to replace:**

\[
(\lambda x.P)[x:=N] = \lambda x.P.
\]

Do not descend inside because `λx` has **shadowed** the outer `x`: none of the occurrences of `x` it binds are free variables needing substitution.

**Lambda with a differently named binder:** for `y ≠ x`,

- If `y ∉ FV(N)`, we can keep the binder `λy` and continue substituting in the body:

  \[
  (\lambda y.P)[x:=N] = \lambda y.(P[x:=N]).
  \]

- If `y ∈ FV(N)`, we must **rename binder `y` to a fresh `z`** before substituting, because free `y` variables in argument `N` risk being captured.

A conceptual algorithm description:

```text
substitute(term, targetName, replacement):
  if term is Var(name):
    if name == targetName: return replacement
    else: return term

  if term is Apply(left, right):
    return Apply(
      substitute(left, targetName, replacement),
      substitute(right, targetName, replacement)
    )

  if term is Lambda(param, body):
    if param == targetName:
      return term

    if param not in FV(replacement):
      return Lambda(
        param,
        substitute(body, targetName, replacement)
      )

    choose freshName not appearing in body,
      replacement, or names to avoid
    renamedBody = rename occurrences bound by param
                  to freshName, respecting shadowing
    return Lambda(
      freshName,
      substitute(renamedBody, targetName, replacement)
    )
```

This is **pseudocode**, not directly runnable TypeScript code. The final branch can skip renaming if `targetName` is already known not to occur free in `body`, though the form above still expresses a safe approach when `freshName` is chosen properly. Real compilers often use variable identities or binder management mechanisms rather than relying purely on name-string matching.

Two things are very easy to get wrong when writing the algorithm yourself:

1. Must rename **only the occurrences belonging to the binder under consideration**; skip regions shadowed by an inner lambda of the same name.
2. The new name must avoid both **free variables that could be captured** and **nested binders that could accidentally capture the renamed occurrences**. Picking a name unused across all involved expressions is a simple, safe strategy.

## 8. From Lambda Calculus to TypeScript Code

In TypeScript, function parameters and names inside nested functions also follow **lexical scope**. A corresponding example:

```ts
const tax = 2;

const calculate = (factor: number) =>
  (value: number) =>
    factor * value + tax;

const renamed = (multiplier: number) =>
  (amount: number) =>
    multiplier * amount + tax;

console.log(calculate(3)(4)); // 14
console.log(renamed(3)(4));   // 14
```

The two function expressions differ only in the names of their bound parameters: `factor`/`multiplier` and `value`/`amount`. The variable `tax` is read from the outer scope and is **not** changed into a new parameter name.

If we rename `factor` to `tax` without handling collisions:

```ts
const tax = 2;

const broken = (tax: number) =>
  (value: number) =>
    tax * value + tax;

console.log(broken(3)(4)); // 15, differs from 14.
```

In the `broken` example, the new parameter named `tax` **shadows** `tax` from the outer scope. The final occurrence of `tax` now points to the parameter instead of the outer variable; behavior is altered. This is a form of **variable capture/shadowing** analogous to the error in lambda calculus.

> The two TypeScript snippets above are **separate examples**; if placed in the same file, there is no need to declare `const tax = 2` a second time. In real exercises, replace the parameter name and corresponding references inside the same definition, rather than duplicating the whole declaration block.

### 8.1. Is Alpha-Conversion Just a Rename Refactor?

Conceptually, a safe local parameter rename is an example close to alpha-conversion. However, **practical programming languages have many mechanisms that observe names** that pure lambda calculus does not model:

- **Export** names, APIs, named arguments, JSON keys, and data contracts may be part of an external interface.
- Reflection, debugging, stack traces, serialization, or macros may inspect certain declaration name information.
- JavaScript has special cases like `eval`; renaming tools must obey the exact scoping rules of the language.

Therefore, one should not infer that *every character-level rename in source code is harmless*. Alpha-conversion is a formal statement about **bound variables in an expression model and preserved binding relationships**. Renaming real code requires additional checks for APIs, tooling, and language-specific rules.

## 9. Distinguishing Alpha, Beta, and Eta

Three concepts often appear side by side in the formal foundations of functional programming:

| Transformation | Example | Meaning |
|---|---|---|
| **Alpha (α)** | `λx.x ≡α λy.y` | Rename **bound** variables while preserving binding structure |
| **Beta (β)** | `(λx.x) z →β z` | Function application via **capture-avoiding substitution** |
| **Eta (η)** | `λx.(f x) ≡η f` with `x ∉ FV(f)` | Expresses extensional function equivalence in a suitable model |

Here the condition `x ∉ FV(f)` is critical for eta: if `f` depends on the new lambda's `x`, removing the lambda can change meaning. Eta-equivalence also requires caution when moving to execution languages with side effects, non-termination, or observable differences between function values and expressions.

**Alpha** does not run functions and does not substitute arguments into bodies. Its role is to enable **beta** and other transformations to proceed without corrupting scope.

## 10. Comprehensive Example: Analyzing Before Renaming

Consider the expression:

\[
M = \lambda x.\big((\lambda y.(x\ y))\ z\big).
\]

Let us analyze in four steps:

**Step 1 — Find binders:** there is an outer `λx` and an inner `λy`. `x` in the body of `λy` is still bound by the outer binder; `y` is bound by the inner binder.

**Step 2 — Find free variables:** `z` has no binder in `M`. Therefore:

\[
FV(M) = \{z\}.
\]

**Step 3 — Safe renaming:** choose `a` for `x` and `b` for `y`:

```text
λx.((λy.(x y)) z)
      ≡α
λa.((λy.(a y)) z)
      ≡α
λa.((λb.(a b)) z)
```

The free variable set remains `{z}`. The binder relationship of every variable occurrence stays unchanged.

**Step 4 — Inner beta-reduction:** apply `(λb.(a b))` to `z`:

```text
λa.((λb.(a b)) z)
           →β
λa.(a z)
```

The expression after beta means “take a function `a`, and apply it to `z` from the outer environment”. The prior alpha-renaming produced no new value; it merely made the binding relationships easier to track.

## 11. Self-Check Exercises

### Exercise 1 — Free Variable Sets

Compute `FV` for each expression:

1. `λx.(x z)`
2. `λx.λy.(x y)`
3. `(λx.x) x`
4. `λx.((λx.x) y)`

### Exercise 2 — Valid or Invalid Renaming?

Given `M = λx.(x y)`. Determine whether the following transformations are valid alpha-conversions, and explain:

1. `λx.(x y) ≡α λa.(a y)`
2. `λx.(x y) ≡α λy.(y y)`
3. `λx.(x y) ≡α λa.(x y)`

### Exercise 3 — Collision with Inner Lambda

Is `λx.λy.x` alpha-equivalent to `λy.λy.y`? Write a valid renaming so that the outer binder takes the name `y`.

### Exercise 4 — Capture-Avoiding Beta-Reduction

Reduce:

```text
(λx.λy.(x y)) y
```

Explain why `λy.(y y)` is the wrong result.

### Exercise 5 — Distinguishing Alpha and Beta

Between the following two transformations, which is alpha and which is beta?

```text
A. λx.(x z)    → λt.(t z)
B. (λx.x) z    → z
```

<details>
<summary>Answers and explanations</summary>

1. **Exercise 1:** `{z}`, `∅`, `{x}`, and `{y}` respectively. In item 3, `λx` only binds `x` inside its own body, not the `x` standing outside in the application.
2. **Exercise 2:** (1) valid because `a` is fresh and `y` remains free; (2) invalid because free `y` is captured; (3) invalid because the binder was renamed without renaming the `x` occurrence it binds.
3. **Exercise 3:** not alpha-equivalent. One can rename `λx.λy.x ≡α λx.λz.x ≡α λy.λz.y`, with `z` as a fresh name.
4. **Exercise 4:** rename `λy` to `λz` first to get `(λx.λz.(x z)) y`, then beta-reduce to `λz.(y z)`. In the wrong result `λy.(y y)`, the `y` that was free in the argument gets bound by the new lambda.
5. **Exercise 5:** A is alpha-conversion (renaming the binder and corresponding variable); B is beta-reduction (substituting the argument into the identity function's body).

</details>

## Takeaways

- **Alpha-conversion** renames **bound variables** without altering the relationship between variable occurrences and binders.
- **Free variables** must preserve their identity. When renaming, always determine scope and watch for **shadowing** in nested lambdas.
- Picking a **fresh** new name is a safe way to avoid **variable capture** during manual renaming.
- **Alpha-equivalence** states that two expressions differ only in the names of their bound variables; having the same free variable set is **not sufficient** to prove alpha-equivalence.
- **Beta-reduction** substitutes arguments into bodies and requires **capture-avoiding substitution**; alpha-conversion is often applied before beta to avoid variable capture.
- These formal rules help us reason accurately about **pure functions**, closures, higher-order functions, and program transformations in functional programming style.
