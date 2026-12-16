# Free Variables, Bound Variables, and Name Scope

In functional programming, we often view a program as a combination of functions and expressions. Yet to understand a function accurately, we need to know where each variable name **is declared**, **by which construct it is bound**, and **within what scope it may be referenced**. The three foundational concepts are **free variable**, **bound variable**, and **scope**.

These concepts originate from lambda calculus, and at the same time explain many real-world behaviors in JavaScript/TypeScript, Haskell, Scala, and other languages supporting higher-order functions: which variables a closure captures, why parameter renaming must be done carefully, when replacing one expression with another changes program meaning, and why reading external state can affect purity.

**Lesson focus:** distinguish an *occurrence of a variable name* from the *declaration site that binds that name*. An expression can contain both **free** and **bound** occurrences of the very same name. To draw conclusions, examine **syntactic structure and scope**, not merely character strings.

## Learning Objectives

After this lesson, you will be able to:

1. Identify free variables and bound variable occurrences in lambda expressions, even with nested functions and colliding parameter names.
2. Compute the free variable set `FV(M)` using recursive rules over expression structure.
3. Explain **lexical scope**, **shadowing**, and **closures**, while distinguishing a variable that is free *relative to an inner function* from a variable bound *in the enclosing program*.
4. Verify the correctness of bound-variable renaming (*alpha-renaming*) and *capture-avoiding substitution*.
5. Trace a *beta-reduction* step without accidentally altering name bindings.
6. Apply these principles when writing, reading, and refactoring code in a functional programming style.

## 1. From Variable Names to Name Bindings

Consider two TypeScript expressions:

```ts
const square = (x: number): number => x * x;

const taxRate = 0.1;
const addTax = (amount: number): number =>
  amount * (1 + taxRate);
```

In `square`, every use of `x` in the function body is bound by the function's own parameter `x`. In `addTax`, `amount` is bound by the parameter; `taxRate` is looked up in the **outer environment** of the function expression.

Therefore, when examining just the function expression `(amount) => amount * (1 + taxRate)`:

- `amount` is a **bound variable** in that expression.
- `taxRate` is a **free variable** of that function expression.

When examining **the entire program containing `const taxRate = 0.1`**, the name `taxRate` has its declaration site in the enclosing scope. “Free” is a concept **relative to the expression under consideration**, not “undeclared anywhere”.

Key terms to remember:

| Term | Meaning |
| --- | --- |
| **Variable occurrence** | A place where a variable name appears when the expression uses its value |
| **Binder** | A construct that declares a name and determines which occurrences belong to that name, e.g., `λx.` or a function parameter |
| **Scope** | The portion of an expression where a binder is in effect |
| **Bound occurrence** | A variable occurrence linked to a binder inside the expression under consideration |
| **Free occurrence** | An occurrence not within the scope of any matching binder inside the expression under consideration |
| **Shadowing** | An inner binder declaring the same name as an outer binder and taking precedence when resolving occurrences inside its scope |

In a function, the parameter name itself is **not** a value read; it is the **binding declaration site**. When saying `x` “is bound”, we usually refer to **the occurrences of `x` in the function body** bound by that binder.

## 2. The Minimal Language of Lambda Calculus

To focus on names and scope, untyped lambda calculus uses three expression forms:

```text
M, N ::= x             // Variable
      | (M N)           // Apply function M to argument N
      | (λx. M)         // Function with parameter x, body M
```

Where:

- `x` is a variable name, such as `x`, `y`, `f`.
- `(M N)` is **application**: using `M` as a function with argument `N`.
- `λx. M` is a **lambda abstraction**: creating a function with parameter `x` and body `M`.

Examples:

| Lambda calculus | Approximate meaning in TypeScript |
| --- | --- |
| `λx. x` | `(x) => x` |
| `λx. λy. x` | `(x) => (y) => x` |
| `(λx. x) y` | `((x) => x)(y)` |
| `λf. λx. (f x)` | `(f) => (x) => f(x)` |

In lambda expressions, **`λx.` binds the name `x` within its body `M`**. A variable can appear multiple times in the body and all belong to the same binder, unless shadowed by a closer `λx.` binder.

Common reading conventions: function application associates to the left, so `f x y` is understood as `((f x) y)`; the body after `λx.` extends to the right according to parentheses, so `λx. x y` is `λx. (x y)`. In potentially confusing examples, this lesson writes extra parentheses.

## 3. Identifying Free and Bound Variables

### 3.1. Simple Example

```text
λx. (x y)
```

Binder `λx.` has scope `(x y)`. The occurrence of `x` in the body is bound by `λx.`; meanwhile `y` has no `λy.` binder anywhere in the expression, so `y` is **free**.

```text
       binder λx
          |
          v
        λx. (x y)
             | |
             | +--- y is free
             +----- x is bound by λx
```

Similarly, `λx. x` has **no free variables**. However, `λx. y` still has free variable `y`, even though it declares an unused parameter `x`.

### 3.2. Computing the Free Variable Set `FV(M)`

The notation `FV(M)` (*free variables*) denotes the **set of names having at least one free occurrence in expression `M`**. For the three basic syntactic forms:

\[
\begin{aligned}
FV(x) &= \{x\}\\
FV(M\ N) &= FV(M)\cup FV(N)\\
FV(\lambda x.\,M) &= FV(M)\setminus\{x\}
\end{aligned}
\]

Explanation:

1. A standalone variable `x` is free in expression `x` itself because there is no binder inside that expression.
2. In an application `(M N)`, the set of free variables is the **union** of both sides.
3. In `λx. M`, binder `λx.` binds the free occurrences of `x` in `M`, so we remove `x` from `FV(M)`.

**Note:** `FV` is a **set**, not an occurrence counter. `FV((x x)) = {x}`, even though the name `x` is used twice.

Examples:

| Expression `M` | `FV(M)` | Explanation |
| --- | --- | --- |
| `x` | `{x}` | No binder yet |
| `λx. x` | `∅` | `x` is bound |
| `λx. y` | `{y}` | `x` is unused, `y` is free |
| `λx. (x y)` | `{y}` | `x` is bound, `y` is free |
| `(λx. x) x` | `{x}` | `x` on the right of the application lies **outside** `λx`'s scope |
| `λx. λy. (x y)` | `∅` | Both `x` and `y` are bound |
| `λx. (x (λx. x))` | `∅` | Two binders with the same name, each binding its own body |
| `(λx. (x y)) (λy. (y z))` | `{y, z}` | `y` is free on the left, bound on the right; `z` is free |

An expression with `FV(M) = ∅` is called a **closed term**. An expression with free variables is called an **open term**. “Closed” refers solely to name bindings; it does **not** guarantee the expression will terminate when executed. In untyped lambda calculus, there are still closed terms that do not terminate.

### 3.3. A Name Can Have Both Free and Bound Occurrences

Consider:

```text
(λx. x) x
```

`x` inside the body of `λx. x` is bound. Yet `x` on the right side of the application lies **outside the scope** of `λx.` and is a free occurrence. Thus the entire expression has `FV = {x}`.

This explains why one should not conclude “variable `x` is bound throughout the whole program” just from seeing a `λx`: we must examine **each individual occurrence**.

## 4. Nested Scopes and Shadowing

In nested lambda expressions, the binder **nearest to the occurrence whose scope covers that occurrence** determines the name binding.

```text
λx. ((λx. x) x)
```

The occurrences of `x` are read as follows:

- `x` in the body of the **inner** `λx` is linked to the inner binder.
- `x` in the argument of `(λx. x) x` is linked to the **outer** `λx` binder.
- There are no free occurrences of `x` in **this entire** expression.

The inner binder `λx` **shadows** the outer binder within its own scope. Having the same name does not mean the two binders represent the same variable.

Another example:

```text
λx. (λy. (x (λx. (x y))))
```

Analyzing from inside out:

1. `x` in the innermost `λx. (x y)` belongs to the **innermost** `λx` binder.
2. `y` in `(x y)` belongs to the middle-layer `λy` binder.
3. The outermost `λx` binder is shadowed in the body of the innermost `λx` binder; in this example, the outermost parameter `x` has no uses at all.
4. The entire expression is closed: `FV = ∅`.

Similar rules appear in real languages: function parameters, local variables, `let` declarations, and *pattern matching* branches can all create new scopes. However, **the exact scope of each syntactic construct** must be read according to that language's specification.

### Distinguishing Non-Recursive `let` and `letrec`

In a functional language using non-recursive `let` syntax:

```text
let x = M in N
```

The name `x` is bound in `N` but is **not** bound by that `let` inside `M`. Therefore, in this model:

\[
FV(\mathrm{let}\ x=M\ \mathrm{in}\ N)
=FV(M)\cup(FV(N)\setminus\{x\}).
\]

For example, `let x = y in x` has free variable `y`, and does not have free variable `x`.

Conversely, `letrec` or suitable recursive declaration forms allow the declared name to be in scope **within its own defining expression**, enabling recursive functions to be described. This is a difference in scoping rules, not merely syntax. **Do not mechanically apply this abstract `let` rule to JavaScript's `let`**: JavaScript's `let` declaration has block scope and its own *temporal dead zone* rules.

## 5. Renaming Bound Variables: Alpha-Equivalence

In pure lambda calculus, the actual **name** of a bound variable matters less than the **binding relationship** between binders and occurrences.

Examples:

```text
λx. x
λz. z
```

These two expressions differ as character strings but share the same binding structure: “take one parameter and return that very parameter”. They are **alpha-equivalent**, written `λx. x ≡α λz. z`.

Similarly:

```text
λx. λy. (x y)
  ≡α
λa. λb. (a b)
```

In both, the variable in the first function application position points to the **outer parameter**, and the second points to the **inner parameter**.

However, not every renaming is safe:

```text
λx. λy. x
```

If we arbitrarily rename the outermost `x` to `y`, we might mistakenly write:

```text
λy. λy. y           // NOT alpha-equivalent to the original expression
```

In the new expression, `y` in the body is bound by the **innermost** `λy` binder; previously, `x` in the body belonged to the **outermost** binder. We have altered the binding meaning.

The right way to rename is to pick a **fresh** name that avoids collision, for example:

```text
λx. λy. x
  ≡α
λa. λy. a
```

Practical rule: when renaming a binder, rename **precisely the occurrences belonging to that binder**, without touching free occurrences or occurrences belonging to other binders; the new name must not accidentally capture variables. Compilers, AST transformers, and refactoring tools must preserve this condition.

### An Advanced Perspective: De Bruijn Indices

To avoid having to distinguish names like `x`, `y`, many formal representations use **de Bruijn indices**: `0` points to the nearest enclosing binder, `1` points to the binder one level outside it, and so on. Under this convention:

```text
λx. λy. y   →   λ. λ. 0
λx. λy. x   →   λ. λ. 1
```

Two alpha-equivalent expressions, when converted to the appropriate index representation, share the exact same structure, eliminating renaming issues. On the flip side, substitution with indices requires **index shifting** when crossing binders.

## 6. Substitution and the Risk of Variable Capture

A fundamental computation step in lambda calculus is **beta-reduction**:

\[
(\lambda x.\,M)\ N \longrightarrow_\beta M[x:=N].
\]

The notation `M[x := N]` means **replace all free occurrences of `x` in `M` with expression `N`**, while **preserving existing name bindings**. Correct substitution is called **capture-avoiding substitution**.

### 6.1. Collision-Free Example

```text
((λx. (x x)) (λz. z))
    →β
((λz. z) (λz. z))
```

We replace the two occurrences of parameter `x` in the body with argument `λz. z`. Both copies of the argument are closed terms; no free variable gets accidentally captured by another binder.

### 6.2. Error-Prone Example: Free Variable Captured

Consider:

```text
((λx. (λy. x)) y)
```

In the whole expression, `y` in the **argument** is free. If we just “replace the letter `x` with the letter `y`” in the body, we get:

```text
λy. y               // WRONG: the argument's free y was captured by λy
```

This result is the identity function, whereas the original expression describes a function returning the value of `y` **from the outer environment**, regardless of what the new function's parameter is.

We need to rename the binder `λy` in the body to a *fresh name* such as `z` first:

```text
((λx. (λy. x)) y)
    ≡α
((λx. (λz. x)) y)
    →β
λz. y               // CORRECT: y remains free
```

Verify with the free variable set: before reduction, the whole application has `FV = {y}`; the correct result `λz. y` also has `FV = {y}`. The wrong result `λy. y` has `FV = ∅`. The disappearance of a free variable in this example shows that we changed the expression's meaning.

An example with both outer and inner parameters:

```text
((λx. λy. (x y)) y)
  ≡α
((λx. λz. (x z)) y)
  →β
λz. (y z)
```

In the result, `z` is bound by the lambda; `y` remains free just as when it was supplied in the argument.

### 6.3. Structural Substitution Rules

Let `[x := N]M` denote the capture-avoiding substitution of `N` for free occurrences of `x` in `M`. We have the main cases:

\[
\begin{aligned}
[x:=N]x &= N,\\
[x:=N]y &= y \quad (y\ne x),\\
[x:=N](M\ P) &= ([x:=N]M)\ ([x:=N]P),\\
[x:=N](\lambda x.\,M) &= \lambda x.\,M.
\end{aligned}
\]

Pay attention to the last case: when encountering a **new** `λx.`, occurrences of `x` in that binder's body belong to the new binder; hence, substitution for `x` from the outer environment must **stop at this binder**.

When encountering `λy. M` with `y ≠ x`:

- If `y ∉ FV(N)`, we can keep the binder: `[x := N](λy. M) = λy. ([x := N]M)`.
- If `y ∈ FV(N)`, we must prevent `λy` from capturing free `y` variables that may appear in `N`. A safe way is to **alpha-rename** binder `y` to a fresh name `z` (not colliding with relevant names), then continue substituting.

This is why the substitution engine in an interpreter or compiler must operate on a **syntax tree with binding structure**, rather than plain string replacement.

## 7. Lexical Scope and Closures in JavaScript/TypeScript

In real languages, a function expression can contain names that are free **relative to the expression itself**, yet still run because those names are resolved in the **lexical environment** where the function was created.

Example:

```ts
function makeAdder(base: number): (value: number) => number {
  return (value: number) => base + value;
}

const add10 = makeAdder(10);

console.log(add10(7));  // 17
console.log(add10(12)); // 22
```

In the **returned** function expression `(value) => base + value`:

- `value` is bound by the inner function's parameter.
- `base` is a free variable **relative to the inner function**.
- However, `base` is bound by `makeAdder`'s parameter in the outer scope.

When `makeAdder(10)` returns, the inner function still has access to **the `base` binding belonging to the call that created it**. A function paired with the environment needed to resolve its free names is called a **closure**. This is the foundation for higher-order functions, configuring a function with parameters (*partial application*), and many functional API designs.

### 7.1. Lexical Scope Differs from Caller-Based Name Lookup

```ts
const rate = 2;

function multiply(value: number): number {
  return value * rate;
}

function run(): number {
  const rate = 100;
  return multiply(3);
}

console.log(run()); // 6, not 300
```

`multiply` looks up `rate` based on **where the function was declared in source code**, where `rate` equals `2`, rather than looking up the local `rate` variable of `run` that calls it. This is called **lexical/static scoping**. Some other models or languages have **dynamic scoping**, where the calling environment can participate in name resolution; that is **not** JavaScript's lexical variable resolution rule.

### 7.2. Closures Store Bindings, Not Necessarily Value Snapshots

```ts
function makeRateReader(): () => number {
  let rate = 0.1;

  const read = () => rate;
  rate = 0.2;

  return read;
}

const readRate = makeRateReader();
console.log(readRate()); // 0.2
```

The `read` function retains access to the **mutable binding** `rate`. In the example, the value changed before returning the closure. Closures do not by default copy all values at function creation time.

We can even create shared state that changes actively:

```ts
function makeCounter() {
  let count = 0;

  return () => {
    count += 1;
    return count;
  };
}

const next = makeCounter();
next(); // 1
next(); // 2
```

`count` is a free variable **relative to the returned lambda**, yet is bound by the declaration inside `makeCounter`. This closure has internal state that mutates across calls. Therefore, **having a closure or free variables does not prove a function is pure**.

### 7.3. Shadowing in Real Languages

```ts
const name = 'outer';

function show(name: string): string {
  const render = (suffix: string) => name + suffix;
  return render('!');
}

show('inner'); // 'inner!'
```

In `render`, `suffix` is bound by the inner function's own parameter; `name` is bound by `show`'s parameter. The outermost `name` declaration is **shadowed** and not used here.

One boundary to remember: **name scope** and **when a value can be read** are two distinct questions. JavaScript `let`/`const` have a *temporal dead zone*: a name may already be in block scope, yet accessing it before initialization throws a `ReferenceError`.

## 8. Computing Free Variables on an AST in TypeScript

Computing `FV` can be implemented directly as recursion over an abstract syntax tree (AST). The following example intentionally supports only the three forms of lambda calculus, making the correspondence between the mathematical definition and code clear:

```ts
type Term =
  | Readonly<{ kind: 'var'; name: string }>
  | Readonly<{ kind: 'app'; fn: Term; arg: Term }>
  | Readonly<{ kind: 'lam'; param: string; body: Term }>;

function freeVariables(term: Term): Set<string> {
  switch (term.kind) {
    case 'var':
      return new Set([term.name]);

    case 'app':
      return new Set([
        ...freeVariables(term.fn),
        ...freeVariables(term.arg),
      ]);

    case 'lam': {
      const result = freeVariables(term.body);
      result.delete(term.param);
      return result;
    }
  }
}

// Expression: (λx. (x y)) z
const example: Term = {
  kind: 'app',
  fn: {
    kind: 'lam',
    param: 'x',
    body: {
      kind: 'app',
      fn: { kind: 'var', name: 'x' },
      arg: { kind: 'var', name: 'y' },
    },
  },
  arg: { kind: 'var', name: 'z' },
};

console.log([...freeVariables(example)].sort()); // ['y', 'z']
```

Notable points:

1. `var` contributes its own name to the free variable set.
2. `app` takes the union of free variable sets from the function side and the argument side.
3. `lam` computes the free variable set of the body, then removes the parameter bound by that binder.
4. `result.delete(...)` mutates a `Set` **freshly created locally** by the recursive call; it does not mutate the input AST or shared state. The function can still exhibit pure behavior when observed externally on immutable inputs.

This example only computes the set of **free names**. A real code analysis tool needs to track **binder identifiers** and individual occurrence locations as well, because two declarations of `x` in nested scopes are distinct bindings despite identical spelling.

## 9. Why Do Names and Scope Matter in Functional Programming?

### 9.1. Distinguishing Explicit Dependencies from Environmental Dependencies

```ts
let discount = 0.1;

const finalPrice = (price: number): number =>
  Math.round(price * (1 - discount));

finalPrice(100); // 90
discount = 0.2;
finalPrice(100); // 80
```

`discount` is a free variable relative to the function expression; moreover, it is a **mutable** variable in the outer environment. Thus, the same argument `100` can return two different values across calls. This is a source of difficulty when reasoning about *purity* and *referential transparency*.

To make the dependency explicit, pass `discount` as a parameter:

```ts
const finalPrice = (
  price: number,
  discount: number,
): number => Math.round(price * (1 - discount));

finalPrice(100, 0.1); // 90
finalPrice(100, 0.2); // 80
```

However, **not every free variable causes side effects**. A closure reading a fixed immutable constant, or closing over a pre-supplied immutable value, can still behave purely. What must be evaluated is **what data the variable points to, whether that data can mutate, and whether the function performs I/O**.

### 9.2. Checking Correctness When Refactoring Functions

When extracting an expression into a standalone function, names that previously had binders in the surrounding code can become **free variables of the new function**. We can:

- Turn them into explicit parameters, making the function easier to test and reuse.
- Intentionally let a closure capture necessary configuration values.
- Avoid accidentally retaining references to long-lived or unexpectedly mutable state.

`FV(M)` analysis helps identify the dependencies an extracted function needs to accept or capture. This is also the basis for **closure conversion** in compilers: transforming a function with free variables into a representation consisting of function code plus an environment containing the needed variables.

### 9.3. Connection to Recursion, Composition, and Lazy Evaluation

In recursive functions, the function name requires a binding mechanism allowing self-reference; forms like `letrec` and *fixed-point* operators are formal ways to describe that idea.

In **function composition** and higher-order functions, a function passed across many call layers still obeys the **lexical environment in which it was created**, rather than automatically picking up same-named variables in later callers.

In **lazy evaluation**, a thunk may have to carry an environment for the free variables of the deferred expression. If those variables mutate before the first evaluation, the moment evaluation is forced can affect the result when the program allows mutable state. Call-by-need also shares computed results; both issues depend on accurately determining the name environment and its lifetime.

Concepts like **Functor** and **Monad** focus on mapping/chaining computations within a context; they do not replace name-binding rules. When used in a real language, callbacks and closures still need clear scoping just like any other function.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “A free variable is an undeclared variable.” | A free variable is defined **relative to the expression being examined**; it may be bound by an outer scope. |
| “If there is a `λx` somewhere, `x` is bound.” | One must check whether the **occurrence** lies within that binder's scope. |
| “Two functions with any parameter renaming are equivalent.” | They are alpha-equivalent only when binder-occurrence relationships are preserved without variable capture. |
| “To substitute a parameter, just find-and-replace strings.” | Formal substitution must avoid **variable capture** and stop at binders shadowing the same name. |
| “Closures always store a snapshot of values.” | Closures retain the necessary environment/bindings; bindings may point to mutable data. |
| “Having free variables means a function is impure.” | A function reading a fixed immutable value from a closure can still be pure. |
| “Renaming a local variable never changes behavior.” | Incorrect renaming can cause shadowing, variable capture, or alter name resolution. |
| “Closed terms always evaluate to a result.” | In untyped lambda calculus, closed terms can still fail to terminate. |

A subtle point: **free variable sets alone are insufficient to prove two expressions equivalent**. Two expressions can share `FV = {x}` while performing completely different computations. `FV` is a **name-dependency** analysis tool, not a general semantic-equivalence decision procedure.

## 11. Self-Check

### Exercise 1 — Identifying Free Variables

Compute `FV` for the expressions:

1. `λx. (x z)`
2. `(λx. x) (λy. y)`
3. `λx. ((λy. (x y)) z)`
4. `(λx. (x y)) (λy. (y z))`

**Suggested answers:**

1. `{z}`: `x` is bound.
2. `∅`: both lambdas are closed; their application is also closed.
3. `{z}`: `x` belongs to the outer binder, `y` belongs to the inner binder, and `z` in the argument is unbound.
4. `{y, z}`: `y` is free in the left lambda and bound in the right lambda; `z` is free.

### Exercise 2 — Distinguishing Same-Named Binders

For `λx. ((λx. x) x)`, identify the binder for each occurrence of `x` in the body.

**Suggested answer:** `x` in the body `(λx. x)` is bound to the **inner** binder; `x` as the application's argument is bound to the **outermost** binder. The entire expression has `FV = ∅`.

### Exercise 3 — Identifying Incorrect Renaming

Are the following two expressions alpha-equivalent?

```text
A = λx. λy. x
B = λy. λy. y
```

**Answer:** No. In `A`, the body points to the **outer** parameter; in `B`, the body points to the **inner** parameter. A valid renaming of `A` is `λa. λb. a`.

### Exercise 4 — Capture-Avoiding Beta-Reduction

Reduce `((λx. λy. (x y)) y)` by alpha-converting before substituting the argument.

**Answer:**

```text
((λx. λy. (x y)) y)
  ≡α ((λx. λz. (x z)) y)
  →β λz. (y z)
```

The `y` from the argument remains **free**; `z` is the parameter of the resulting function.

### Exercise 5 — Analyzing a Closure

```ts
function makeScale(factor: number) {
  return (value: number) => factor * value;
}

const triple = makeScale(3);
triple(4); // ?
```

**Question:** In the returned arrow function, which name is free? Which name is bound? Why is `factor` still usable after `makeScale` returns?

**Answer:** `value` is bound by the arrow function's parameter; `factor` is free **relative to that arrow function**, yet bound by `makeScale`'s parameter in the outer scope. The closure retains the `factor` binding corresponding to the `makeScale(3)` call. `triple(4)` returns `12`.

### Exercise 6 — Applying to Refactoring

A pricing function depends on an external mutable variable `let rate`. Rewrite it so the result depends solely on passed-in data; explain how that change relates to free variables.

**Suggested answer:** pass `rate` as a parameter to the pricing function. `rate` then becomes a name bound by the **function's own** parameter binder; two calls with the same `price` and `rate` yield the same result if the computation is pure. Any side effects to read configuration, if present, should sit at the calling layer, passing the retrieved rate into the computation core.

## 12. How to Quickly Read an Expression with Many Names

When encountering a confusing lambda expression or closure, do four things in order:

1. **Mark the scope being examined.** Are we computing free variables for the whole program, one function, or a sub-expression?
2. **Mark each binder.** For every `λx.`, function parameter, or local declaration, identify the body over which the name is active.
3. **Link each occurrence to the nearest active binder.** If no binder exists *inside the expression under examination*, it is a free occurrence.
4. **Verify transformation operations.** When renaming or substituting expressions, are these bindings preserved; is any free variable captured or altered in scope?

Understanding **free variables, bound variables, and name scope** helps us reason about programs as structured expressions rather than mere strings of text. This is the foundation for mastering closures, higher-order functions, recursion, lambda reduction, and techniques for building pure computation cores in software design.
