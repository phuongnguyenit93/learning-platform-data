# Lambda Calculus and Its Role in Modeling Computation with Functions

**Lambda calculus** (**λ-calculus**) is a very compact formal model for expressing computation through **function definition, function application, and variable substitution**. From these three basic constructs, the model helps explain how expressions are reduced, why functions can be values, the difference between evaluation strategies, and the reasoning foundations of functional programming.

This lesson belongs to the **Formal Foundations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is not to memorize every theoretical proof, but to be able to read lambda expressions, perform some reduction steps accurately on your own, and understand how this model connects to **pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation**, as well as why real-world programs need ways to represent side effects.

After this lesson, learners will be able to:

- Read the three basic syntactic forms of lambda calculus and distinguish **free variables** from **bound variables**.
- Perform α-conversion (*alpha conversion*), β-reduction (*beta reduction*), and recognize η-equivalence (*eta equivalence*) in appropriate cases.
- Explain why **avoiding variable capture** is a mandatory condition for correct substitution.
- Distinguish eager evaluation, normal-order evaluation, and lazy evaluation; see examples of non-termination.
- Connect formal concepts to function types, closures, currying, composition, data encodings, and software design.

## 1. Why Do We Need a Formal Model for Function-Based Computation?

A program can have variables, loops, objects, data types, I/O, and many libraries. When studying the **nature of computation**, we want a minimal system to separate what belongs to the meaning of an expression from what only belongs to the syntax or runtime mechanics of a specific language.

Lambda calculus introduces the idea: **every computation step can be studied through applying a function to an argument**. In the pure untyped version (*untyped lambda calculus*), the core model does not need built-in `+` operators, mutable variables, or `for` statements.

For example, instead of describing “assign `x = 5` then compute `x + 1`”, we can think of a function taking an input `x`, then applying that function to `5`. When we want to express arithmetic or data structures in pure lambda calculus, we must add conventions to encode them as functions (see the Church encoding section).

| Goal | What lambda calculus clarifies |
| --- | --- |
| Describing computation | A computation is a sequence of applying and reducing function expressions. |
| Explaining variable *scope* | Which variable belongs to which function's parameter, and which comes from the outer environment. |
| Studying evaluation | When an argument is computed; why one strategy may terminate while another does not. |
| Reasoning about programs | When two expressions are equivalent under the chosen system of rules. |
| Language design | Serves as the foundation for lambda expressions, higher-order functions, function types, type systems, and valid optimizations. |

**Scope:** This lesson focuses on **pure lambda calculus** as the core model. JavaScript/TypeScript is used as the illustrative language, but JavaScript also has state, exceptions, I/O, and many behaviors that the core model does not represent directly.

## 2. Only Three Syntactic Forms

A lambda expression (denoted `M`, `N`) can be described by the grammar:

```text
M ::= x             Variable
    | (M N)         Function application
    | (λx. M)       Function abstraction
```

- **Variable:** `x`, `y`, `z` are names used in expressions.
- **Abstraction:** `λx. M` is a function taking parameter `x` with body `M`. It has not yet been applied to an argument.
- **Application:** `M N` means taking expression `M` as a function and applying it to argument `N`.

Examples:

```text
x                       -- variable
λx. x                   -- identity function
λx. λy. x               -- takes x, returns a function taking y and returning x
(λx. x) z               -- applies the identity function to z
(λf. λx. f x) g a       -- passes a function g and then a value a
```

### Expression Reading Conventions

1. **Application associates to the left:** `f x y` means `((f x) y)`, not `f (x y)`.
2. **The body of λ extends to the right:** `λx. x y` means `λx. (x y)` under standard conventions.
3. **Multiple parameters are shorthand syntax:** `λx. λy. M` may be written as `λx y. M` in some texts, though the core syntax only needs one parameter at a time.
4. **Parentheses determine grouping:** `(λx. x) y` is an application of a function; `λx. (x y)` is a *definition* of a function.

Reading small examples:

```text
(λx. x) a              -- application: identity function receives a
(λx. λy. x) a b        -- applied sequentially to a then b
```

Comparison with TypeScript:

```ts
const identity = <T>(x: T): T => x;

const keepFirst = <A>(x: A) =>
  <B>(_: B): A => x;

identity("FP");             // "FP"
keepFirst("first")("second"); // "first"
```

The form `λx. λy. x` corresponds to the idea of **currying**: instead of a function taking two parameters at once, we use a function that takes the first parameter and then **returns a function** taking the next parameter. In JavaScript, the two forms have different call syntax: `f(a)(b)` and `f(a, b)`.

## 3. Free Variables, Bound Variables, and Scope

In `λx. M`, occurrences of `x` in the body `M` managed by this lambda are called **bound variables**. Variables that appear but are **not bound by any enclosing λ** are **free variables**.

Examples:

```text
λx. x                     -- x is bound; no free variables
λx. y                     -- x is a parameter; y is free
λx. (x y)                 -- x is bound; y is free
λx. (λy. x y)             -- both x and y are bound
(λx. x) y                 -- x is bound on the left; y is free on the right
```

The notation `FV(M)` denotes the set of free variables of `M`:

\[
FV(x) = \{x\}
\]

\[
FV(M\,N) = FV(M) \cup FV(N)
\]

\[
FV(\lambda x.M) = FV(M) \setminus \{x\}
\]

For instance:

\[
FV(\lambda x.x\,y) = \{y\}
\]

**A closed term** has no free variables. For example, `λx. x` is a closed term; `λx. x y` is an open term because `y` remains free.

### Reading Scope from Inside Out

```text
λx. (λx. x) x
```

The two `λx` symbols **bind two different regions**. The `x` inside the inner `λx. x` belongs to the **innermost** lambda, while the `x` at the end belongs to the outer lambda. This is **shadowing** (name shadowing). To avoid confusion, we can rename the inner parameter:

```text
λx. (λz. z) x
```

Renaming this way preserves meaning if we only replace the exact occurrences bound by the lambda being renamed.

In practical languages, this principle corresponds to **lexical scope**. A closure can hold references to variables from its outer environment; however, a JavaScript closure can also reference mutable state, unlike a pure lambda expression.

## 4. Three Important Rules: α, β, and η

### 4.1. α-conversion: Renaming Bound Variables

We are allowed to rename a lambda's parameter, provided it **does not change the binding structure** or accidentally capture free variables.

\[
\lambda x.x \equiv_{\alpha} \lambda z.z
\]

Both expressions represent the identity function. Whether the name is `x` or `z` does not alter the function's behavior.

However, we cannot arbitrarily rename:

```text
λx. λy. x
```

to

```text
λy. λy. y
```

because the variable occurrences would end up bound by a different lambda; the result is no longer “keep the first argument” as originally intended. A safe renaming choice is:

```text
λa. λb. a
```

### 4.2. β-reduction: Function Application by Substitution

**β-reduction** is the central computation rule:

\[
(\lambda x.M)\;N \longrightarrow_{\beta} M[x := N]
\]

Here, `M[x := N]` means **replacing free occurrences of `x` in `M` with `N`, in a way that avoids variable capture**.

Examples:

```text
(λx. x) a
→β a
```

```text
(λx. λy. x) a b
→β (λy. a) b
→β a
```

Substitution operates on the **body of the lambda being applied**, without arbitrarily replacing variables of the same name outside that scope.

### 4.3. η-conversion: Equivalence by Function Usage

**η-equivalence** expresses a principle of **extensional expansion/reduction of function behavior** in suitable contexts:

\[
\lambda x.(f\,x) \equiv_{\eta} f
\quad \text{when } x \notin FV(f)
\]

The expression `λx. f x` simply takes `x` and passes it straight to `f`, so it is behaviorally equivalent to `f` provided `x` does not occur free in `f`.

**Do not apply** this rule if `x` occurs free in `f` or if the language/observation model under consideration does not permit such extensional equivalence reasoning. In real programs with effects or function identity checks, creating a new wrapper can have observable differences.

| Rule | Easy-to-remember meaning | Example |
| --- | --- | --- |
| α | Safely rename a bound parameter | `λx.x ≡α λy.y` |
| β | Apply a function by substituting the argument into the body | `(λx.x) z →β z` |
| η | Remove/add a parameter-forwarding wrapper when valid | `λx.f x ≡η f` if `x` is not free in `f` |

## 5. Why Must Variable Capture Be Avoided?

This is the subtlest mistake when performing β-reduction manually.

Consider the expression:

```text
(λx. λy. x) y
```

We want to apply the function on the left to the **free argument `y`** on the right. If we naively replace `x` with `y` in the body, we might mistakenly write:

```text
λy. y                -- WRONG
```

Because the `y` just introduced gets **bound** by `λy`, changing the meaning. To substitute correctly, **rename the inner bound variable first**:

```text
(λx. λy. x) y
≡α (λx. λz. x) y
→β λz. y             -- CORRECT: y remains free
```

The general procedure when substituting `N` into body `M` is:

1. Identify the occurrences of the parameter variable to be replaced.
2. Check whether any free variable of argument `N` collides with a variable name bound by an inner lambda.
3. If there is a risk of collision, α-rename the inner lambda before substituting.
4. Perform substitution in valid regions; stop when encountering a lambda that rebinds the exact name being substituted.

Some interpreter implementations replace variable names with **de Bruijn indices** instead of human-readable names to avoid α-equivalence and scope management errors. This is an expression-representation implementation technique and does not change the core meaning of the lesson.

## 6. From Transformations to Results: Normal Form

An expression contains a **redex** (*reducible expression*) if it contains a reducible construct, such as `(λx.M) N` under β-reduction.

An expression is in **β-normal form** when **no β-redex remains** inside it. For example:

```text
(λx. x) a           -- contains a β-redex
a                   -- no β-redex left (normal form)
```

Some expressions can be reduced in multiple different orders. Consider:

```text
(λx. x) ((λy. y) a)
```

We can reduce the inner part first:

```text
(λx. x) ((λy. y) a)
→β (λx. x) a
→β a
```

Or reduce the outer part first:

```text
(λx. x) ((λy. y) a)
→β (λy. y) a
→β a
```

**Confluence** (associated with the Church–Rosser theorem) states that if an expression can reduce to two different expressions, those branches can still continue reducing to a common expression (up to α-equivalence, where appropriate). Therefore, if an expression has a normal form, that normal form is unique up to α-renaming.

However, confluence **does not mean every evaluation strategy terminates**. A strategy might get stuck reducing an unnecessary part even when another order finds a normal form.

### The Non-Terminating Expression Ω

Let:

\[
\Omega = (\lambda x.x\,x)(\lambda x.x\,x)
\]

Reducing one step yields itself again:

```text
(λx. x x) (λx. x x)
→β (λx. x x) (λx. x x)
→β ... forever
```

In untyped lambda calculus, Ω is a standard example of a **non-terminating computation**, meaning it has no β-normal form. It reminds us that being able to *write* an expression does not imply every input yields a finite result.

## 7. Lambda Calculus and Evaluation Strategies: Eager, Normal Order, Lazy

Suppose:

```text
(λx. a) Ω
```

The function body **does not use** parameter `x`; it simply returns `a`. Different strategies give different outcomes regarding **termination**.

- **Applicative order / call by value (eager intuition):** attempts to evaluate argument `Ω` before applying the function. Since `Ω` does not terminate, the entire computation never finishes.
- **Normal order (reduce the leftmost, outermost redex first):** applies the outer function first to obtain `a` without evaluating `Ω`.
- **Call by need (lazy with sharing):** also avoids computing unused arguments; if an expression is demanded multiple times, its result can be memoized and reused.

```mermaid
flowchart TD
    A["(λx. a) Ω"] --> B{"Choose strategy"}
    B --> C["Eager: evaluate Ω first"]
    C --> D["Ω → Ω → ... non-terminating"]
    B --> E["Normal order / lazy: inspect outer function"]
    E --> F["Substitute Ω for x in a: no x present"]
    F --> G["Result: a"]
```

In **pure untyped lambda calculus**, normal-order reduction has a remarkable property: **if a β-normal form exists, normal order will find it**. That does not mean every expression has a normal form (Ω is a counterexample), nor does it mean normal order always saves work or memory.

In **call by name**, an argument used multiple times may be computed multiple times. **Call by need** typically shares the evaluation result to avoid repetition; that is the key difference between the two approaches commonly grouped together as “lazy”.

TypeScript example:

```ts
function expensive(): number {
  console.log("expensive was called");
  return 10;
}

const keep = (first: number, second: number): number => first;

// JavaScript evaluates the second argument before calling keep.
keep(5, expensive());  // Prints log even though second is unused.

const keepDeferred = (
  first: number,
  second: () => number
): number => first;

keepDeferred(5, () => expensive()); // Does not print log.
```

This is merely the **thunk** technique to simulate deferral. The JavaScript body of a program can have side effects; in pure lambda calculus, evaluation is modeled via expression reduction, with no built-in concept of `console.log`.

**Terminology caution:** normal-order reduction is a strategy that reduces even inside lambdas to find a β-normal form; whereas practical programming languages usually stop when they reach a **value** according to their operational rules, which may not reduce under lambdas. Do not equate “normal order” with every detail of a specific lazy runtime.

## 8. Encoding Data Using Only Functions: Church Encoding

If we only have variables, functions, and application, how do we represent `true`, `false`, or natural numbers? **Church encoding** shows that many data types can be **described by how they behave when passed other functions**.

### 8.1. Booleans by Choosing One of Two Values

```text
TRUE  = λt. λf. t
FALSE = λt. λf. f

IF = λb. λt. λf. b t f
```

Applying `TRUE` to `x`, then `y`, returns `x`; `FALSE` returns `y`. With `IF TRUE x y`, pure reduction steps produce `x`:

```text
IF TRUE x y
→β TRUE x y
→β x
```

With `IF FALSE x y`, the result is `y`. We do not need a primitive `if` statement to **represent selection** in this model.

When translating this idea to JavaScript, watch out for **eager evaluation**. If the two branches involve expensive computations or side effects, pass **deferred functions** instead of precomputed results:

```ts
type Choice<T> = (whenTrue: () => T) => (whenFalse: () => T) => T;

const churchTrue = <T>(): Choice<T> =>
  onTrue => _onFalse => onTrue();

const churchFalse = <T>(): Choice<T> =>
  _onTrue => onFalse => onFalse();

churchTrue<number>()(
  () => 10
)(
  () => { throw new Error("Unused branch"); }
); // 10: the skipped branch does not run.
```

Here, thunks reflect the need to defer branches in JavaScript; original Church booleans are lambda expressions that need no language library to express choice.

### 8.2. Natural Numbers via Number of Function Applications

A **Church numeral** represents a natural number `n` by taking a function `f`, taking an initial value `x`, and applying `f` exactly `n` times to `x`:

```text
ZERO = λf. λx. x
ONE  = λf. λx. f x
TWO  = λf. λx. f (f x)
```

Example:

```text
TWO successor 0
→ successor (successor 0)
→ 2
```

In this example, `successor` and `0` are an **external** interpretation used to observe the number of applications; the Church numeral itself remains a function.

Written in TypeScript:

```ts
type ChurchNat = <T>(f: (value: T) => T) =>
  (initial: T) => T;

const zero: ChurchNat = <T>(_f: (value: T) => T) =>
  (initial: T) => initial;

const successor = (n: ChurchNat): ChurchNat =>
  <T>(f: (value: T) => T) =>
  (initial: T) => f(n(f)(initial));

const one = successor(zero);
const two = successor(one);

const toNumber = (n: ChurchNat): number =>
  n(value => value + 1)(0);

toNumber(zero); // 0
toNumber(one);  // 1
toNumber(two);  // 2
```

**Limitation of the example:** JavaScript's `number` has representation, precision, and machine resource limits. Church encoding demonstrates the ability to **represent information with functions**, not that it is an optimal way to store numbers in production applications.

### 8.3. Pairs, Lists, and Data Structures

A pair can be represented by the idea “take a selector function, then pass both components to that function”:

```text
PAIR = λa. λb. λchoose. choose a b

FIRST  = λpair. pair (λa. λb. a)
SECOND = λpair. pair (λa. λb. b)
```

For example, `FIRST (PAIR x y)` reduces to `x`.

In principle, we can also build other structures from encodings based on function behavior. However, **being encodable** does not mean building real-world programs without data types, optimized structures, or runtime support. Church encoding mainly helps clarify that **functions can serve as both algorithms and data representations**.

## 9. Composition, Higher-Order Functions, and Currying

Lambda calculus naturally expresses **higher-order functions**: a function can take or return another function, because syntactically every value can be represented as a lambda expression.

**Composition** of two functions `f` and `g` can be written:

\[
COMPOSE = \lambda f.\lambda g.\lambda x. f\,(g\,x)
\]

Derivation:

```text
COMPOSE f g x
→β (λg. λx. f (g x)) g x
→β (λx. f (g x)) x
→β f (g x)
```

In the lines above, `f`, `g`, `x` on the outside are values/expression names passed in; we reuse the letter `x` for intuitive readability. For expressions with colliding free variables, **capture-avoiding α-renaming** must be performed as learned.

A readable TypeScript version:

```ts
const compose = <A, B, C>(
  f: (value: B) => C,
  g: (value: A) => B
): ((value: A) => C) =>
  (value: A) => f(g(value));

const trim = (text: string) => text.trim();
const length = (text: string) => text.length;

const meaningfulLength = compose(length, trim);
meaningfulLength("  lambda  "); // 6
```

`compose` takes two **functions as arguments** and returns a **new function**, so it is a higher-order function. The lambda calculus model gives us a way to describe and reason about the `f(g(x))` structure before worrying about a specific language's syntax.

### Purity, Immutable Data, and Substitutability

In **pure lambda calculus**, β-reduction operates by substituting expressions, not relying on statements that mutate external state. Thus, this model is very well suited for learning **referential transparency** (the ability to replace an expression with an equivalent value while preserving the meaning of the computation).

However, **not every function written with `=>` syntax is a pure function**:

```ts
let offset = 1;

const addOffset = (x: number): number => x + offset;
addOffset(5); // 6

offset = 10;
addOffset(5); // 15
```

This function depends on mutable external state; replacing a call with a previously computed result can change behavior. To reason easily in lambda calculus style, pass `offset` as a parameter and avoid mutating shared data:

```ts
const add = (offset: number) =>
  (value: number): number => value + offset;

const addTen = add(10);
addTen(5); // 15
```

This example connects **lambda calculus → currying → closure → pure function**. Purity is not an automatic property of the label “functional programming”; it depends on actual behavior and the observation environment.

## 10. Recursion, Fixed Points, and Differences Between Typed and Untyped Systems

A lambda expression **cannot assign a name to itself** in the core syntax. So how do we express recursion?

In **untyped** lambda calculus, one formal approach uses a **fixed-point combinator**, such as the `Y` combinator:

\[
Y = \lambda f.(\lambda x.f(x\,x))(\lambda x.f(x\,x))
\]

Its key property under β-equivalence is:

\[
Y\,F \;=_{\beta}\; F\,(Y\,F)
\]

Intuition: `Y F` produces a value **defined in terms of itself**, allowing a recursive function to be expressed from “a recipe that takes the recursive function as a parameter”.

Conceptual example (using pseudocode for conditionals, not pure lambda calculus):

```text
F = λrecur. λn.
      if n == 0 then 1
      else n * recur(n - 1)

factorial = Y F
```

All arithmetic and `if` in this example are **illustrative syntax**; to reduce them to pure lambda calculus, those operations must be encoded. At the same time, an appropriate evaluation strategy must be chosen: directly implementing `Y` in eager JavaScript in lambda syntax can loop endlessly before even doing the intended work. In eager languages, a different way of organizing recursion or a suitable combinator variant (like `Z`) is usually needed.

**Computability does not mean always terminating.** Untyped lambda calculus is expressive enough to represent general computable functions, including computations that may not terminate. Therefore, an arbitrary problem does not gain a guaranteed halting solution on all inputs merely by changing syntax into functions.

### What Does a Type System Change?

**Simply typed lambda calculus** attaches types to variables/functions and constrains application:

\[
\frac{\Gamma \vdash f : A \to B \quad \Gamma \vdash x : A}
{\Gamma \vdash f\,x : B}
\]

Reading: if in typing context `Γ`, `f` has type `A → B` and `x` has type `A`, then `f x` has type `B`.

Thanks to type constraints, many nonsensical expressions caused by ill-typed applications are rejected early. In **pure simply typed lambda calculus** (without general recursion operators), every well-typed expression has **strong normalization**: every β-reduction sequence terminates. That is a formal result of that specific model.

Do not infer that in a language “with TypeScript”, “with static types”, or “that is functional”, every program terminates: TypeScript allows infinite loops, non-terminating recursion, I/O, and exceptions; many typed languages intentionally support general recursion. Runtime capabilities and provable properties of a formal system are different matters.

## 11. What Lambda Calculus Explains and What It Does Not Directly Explain

| Topic | Pure lambda calculus model | In real-world software |
| --- | --- | --- |
| Functions, application, higher-order functions | Present directly | Closures, callbacks, functions returning functions |
| Currying, composition | Expressed via λ and application | Functional APIs, data pipelines |
| Substitution, variable scope | Has clear rules | Lexical scope, compilers, analysis tools |
| Numbers, booleans, pairs | Can be encoded using functions | Usually use more efficient types and representations |
| Recursion | Expressible via fixed points in untyped systems | Self-calling functions, named recursion, loops |
| Lazy/eager | Studied through reduction strategies | Strict/lazy runtimes, iterators, thunks |
| Mutable state | No primitive state-mutation operators | Variables, memory, caches, UI |
| I/O, network, time, randomness | No primitive effects in the pure core | Needs effect models or runtime/FFI |
| Errors, non-termination | Can analyze non-terminating reductions | Exceptions, timeouts, resource errors, result handling |

When building functional applications, we typically:

1. Use a **pure computation core** to describe transformations from inputs to outputs.
2. Put **data and validity conditions** into explicit types/values (e.g., `Option`, `Result`).
3. Place **I/O and side effects** at controllable boundaries, with clear contracts on errors and execution order.
4. Choose **eager or lazy** based on data needs, performance, and when side effects should be observed.

Concepts like **Functor** and **Monad** can be viewed as structures adding laws for **mapping and chaining computations within a context**. Lambda calculus provides the language to express the higher-order functions, application, and composition behind APIs like `map` or `flatMap`; however, it is **not sufficient** to concretely define every Functor/Monad or automatically handle I/O. Additional data types, operations, and corresponding laws are required.

## 12. Common Mistakes When Learning Lambda Calculus

| Misconception | Correction |
| --- | --- |
| “`λx. M` has already run the function and produced a result.” | It is a **function-creating expression**; an application `(...) N` is needed to form a β-redex. |
| “`f x y` means `f (x y)`.” | Application associates to the left: `(f x) y`. |
| “Renaming every `x` to `y` is always valid.” | Only rename **bound variables** and occurrences in the right scope; variable capture must be avoided. |
| “Substituting an argument into the body is just find-and-replace on strings.” | Substitution must be **capture-avoiding**, which may require α-conversion. |
| “Every expression has a normal form.” | Ω is a non-terminating expression. |
| “Confluence guarantees every reduction terminates.” | Confluence is the property that reduction branches can rejoin; it does not guarantee termination. |
| “Normal order and eager only differ in speed.” | They can differ even in **termination** for the same untyped expression. |
| “Having `=>` means a JavaScript function is pure.” | JavaScript functions can read/mutate state and cause side effects. |
| “A Church numeral is the same as JavaScript's `number` type.” | A Church numeral is a **function encoding application count**; JavaScript `number` is a runtime numeric representation. |
| “With static types, all programs halt.” | Strong normalization is proven for formal systems with specific restrictions, not for every typed language. |

## 13. Exercises and Sample Solutions

### Exercise 1 — Identifying Syntactic Forms

Identify which are abstractions and which are applications; rewrite with explicit parentheses:

```text
a. λx. x
b. (λx. x) y
c. f g h
d. λx. f x
```

**Suggested answer:** `a` is an abstraction; `b` is an application; `c = ((f g) h)` is a chain of applications; `d = λx.(f x)` is an abstraction with an application in its body.

### Exercise 2 — Free Variables

Find `FV` for the expressions:

```text
a. λx. x z
b. λx. λy. x y
c. (λx. x) y
```

**Answer:**

```text
FV(λx. x z)       = {z}
FV(λx. λy. x y)   = {}
FV((λx. x) y)     = {y}
```

### Exercise 3 — β-reduction and Variable Capture

Reduce `(λx. λy. x y) y` by one step correctly.

**Solution:** Since the free argument `y` risks being captured by the inner lambda, α-rename first:

```text
(λx. λy. x y) y
≡α (λx. λz. x z) y
→β λz. y z
```

Do not return `λy. y y`, as that strips the outer `y` of its freeness.

### Exercise 4 — Eager and Normal Order

Given `Ω = (λx. x x)(λx. x x)`, compare how `(λz. k) Ω` reduces under both strategies.

**Answer:** Under call by value with eager intuition, the program attempts to compute `Ω` and does not terminate. Under normal order, the outer function reduces first: `(λz. k) Ω →β k`, so it terminates without evaluating `Ω`.

### Exercise 5 — Reading Church Numerals

State the result of:

```text
TWO f x
```

and the meaning of:

```text
SUCCESSOR TWO
```

**Answer:** `TWO f x` reduces to `f (f x)`, meaning apply `f` twice. `SUCCESSOR TWO` represents the Church numeral three: applying `f` three times to the initial value.

### Exercise 6 — Connecting to Application Code

Analyze the TypeScript snippet:

```ts
const addTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

const withTax = addTax(0.1);
withTax(100); // 110
```

**Answer:** `addTax` is a higher-order function because it returns a function; the code uses currying, closure, and step-by-step function application. Assuming valid numeric parameters and ignoring floating-point precision details per business rules, this computation mutates no external state. This input–output reasoning aligns with the pure function model; using `=>` syntax **does not automatically** prove other callbacks are pure.

## 14. Checklist When Applying Formal Knowledge

When reading or designing a function-based expression, ask six questions:

1. **Are we defining a function or applying a function?** Are parentheses and application order clear?
2. **Which scope does each variable belong to?** Are there free variables, shadowing, or risks of capture when renaming/substituting?
3. **Which steps can be reduced?** Use α for safe renaming, β for application, and η under suitable conditions.
4. **Does the computation terminate?** Are there self-calling branches or non-terminating arguments? How do eager/lazy strategies affect it?
5. **Are functions pure and data immutable?** Does anything read or mutate external state such that replacing calls with values is unsafe?
6. **Which model are we analyzing?** Pure untyped lambda calculus, a typed system, or JavaScript/TypeScript with effects? Only draw conclusions valid for that model.

**Key takeaway:** Lambda calculus shows that **function definition + function application + rule-governed variable substitution** suffice to study fundamental aspects of computation. Formal concepts like α, β, η, scope, normal form, and evaluation strategies are tools that help programmers explain accurately what happens when functions are passed, called, and composed, thereby designing computation layers that can be reasoned about clearly in real software.
