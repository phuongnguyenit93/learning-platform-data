# Variables, Lambda Expressions, and Function Application

## Learning Objectives

**Lambda calculus** is a compact formal model for studying functions and computation. Behind anonymous functions, higher-order functions, function composition, and many Functional Programming principles lie three basic components: **variables**, **lambda abstractions**, and **function application**.

After this lesson, learners will be able to:

- Read, write, and analyze lambda expressions using accurate syntax.
- Distinguish **free** and **bound** variables, and determine variable scope.
- Interpret function application as **argument substitution** (beta reduction) without accidental variable capture.
- Recognize **alpha renaming**, **beta reduction**, and **eta reduction** along with their relevant conditions.
- Connect the formal model to anonymous functions, closures, currying, and higher-order functions in TypeScript/JavaScript.
- Explain why evaluation strategies and side effects influence program behavior, even when lambda expressions look simple.

## 1. The Three Building Blocks of Lambda Calculus

In pure **untyped lambda calculus**, the set of expressions is defined recursively:

```text
M, N ::= x          -- Variable
       | (λx.M)     -- Function abstraction
       | (M N)      -- Function application
```

Where:

| Construct | Example | Meaning |
| --- | --- | --- |
| **Variable** | `x`, `y`, `f` | A name referencing a value or parameter within the appropriate scope |
| **Abstraction** | `λx.x` | A function taking one argument named `x` and returning that argument |
| **Application** | `(λx.x) a` | Using a function expression with argument expression `a` |

The notation `λx.M` is read as “a function taking `x`, with body `M`”; the dot separates the parameter from the body. Both the function and the argument in `M N` are **expressions**: the function may be the result of another computation, and the argument may also be a function.

Three rules suffice to build large expressions recursively:

```text
x                            -- A variable
λx.x                         -- Identity function
λx.λy.x                      -- Function taking x then y, returning x
(λx.x) y                     -- Applying the identity function to y
(λf.λx.f (f x)) (λn.n)       -- Higher-order function taking another function
```

Basic lambda calculus does **not** come with built-in numbers, strings, loops, objects, addition, or I/O. They can be encoded using functions or added in an extended language. When this lesson writes `x + 1`, we are using an extension with numbers and addition for illustration, not claiming `+` is primitive lambda calculus syntax.

### 1.1. Parenthesis Conventions

Two expression reading conventions are crucial:

1. **Application is left-associative**: `f a b` means `((f a) b)`, not `f (a b)`.
2. **A lambda body extends as far to the right as possible**: `λx.x y` means `λx.(x y)`, not `(λx.x) y`.

```text
f a b c                = (((f a) b) c)

λx.λy.x y              = λx.(λy.(x y))

(λx.x) y               = (λx.x) applied to y

λx.x y                 = function taking x and applying x to y
```

When you need to clarify boundaries between functions and arguments, add parentheses even if syntax rules allow omitting them.

## 2. Free Variables, Bound Variables, and Scope

An **abstraction** `λx.M` introduces parameter `x` active within body `M`. Occurrences of `x` within this scope are called **bound occurrences**. Names not bound by a corresponding abstraction inside the expression are **free variables**.

```text
λx. x y
    ^ ^
    | └── y is free (no enclosing λy)
    └──── x is bound by λx

λx.λy. x y
        ^ ^
        | └── y is bound by λy
        └──── x is bound by λx
```

A name can appear both free and bound in the same expression. Therefore, one must examine **each individual occurrence** alongside its enclosing scope, rather than merely looking at the name.

### 2.1. Free Variable Set

Let `FV(M)` denote the set of free variables of expression `M`. We define:

```text
FV(x)       = {x}
FV(M N)     = FV(M) ∪ FV(N)
FV(λx.M)    = FV(M) \ {x}
```

Examples:

| Expression | Free variables | Interpretation |
| --- | --- | --- |
| `x` | `{x}` | No lambda binds `x` |
| `λx.x` | `{}` | `x` is bound |
| `λx.y` | `{y}` | `x` is an unused parameter; `y` remains free |
| `λx.x y` | `{y}` | `x` is bound; `y` is free |
| `(λx.x) x` | `{x}` | The outer `x` argument lies outside the scope of `λx` |
| `λx.λy.x (y z)` | `{z}` | Only `z` is free |

An expression with no free variables is called a **closed term**. For instance, `λx.x` is closed, whereas `λx.x y` is an **open term** because `y` is still free.

### 2.2. Name Shadowing

```text
λx. (λx. x) x
         ^    ^
         |    └── Bound by the outer λx
         └─────── Bound by the inner λx
```

The two `λx` symbols introduce **two different parameters**. Within the body of the inner lambda, the new name `x` shadows the outer lambda's `x`. Thus:

```text
λx.(λx.x) x
≡α λa.(λb.b) a
```

The second renaming clearly shows which parameter each variable references. In TypeScript/JavaScript, nested function parameters also have lexical scope and can shadow outer names.

## 3. Lambda Expressions as Abstraction

**Abstraction** describes a computation parameterized over a variable without yet supplying an argument. Examples:

```text
λx.x                   -- Identity: returns its argument
λx.λy.x                -- Returns the first argument
λf.λx.f x              -- Takes f and creates a function applying f to x
λf.λg.λx.f (g x)       -- Composes f and g
```

The expression `λx.M` has one parameter at the outermost layer. A multi-argument function can be represented by **nested lambdas**, each application accepting one argument. This is the basis of *currying*.

### 3.1. Connection to Arrow Functions

```ts
const identity = <T>(x: T): T => x;

const first = <A>(x: A) =>
  <B>(_y: B): A => x;

const compose = <A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B,
) => (x: A): C => f(g(x));

identity(7);                      // 7
first("left")(999);               // "left"
compose((x: number) => x * 2,
        (x: number) => x + 1)(3); // 8
```

Conceptual correspondence:

```text
λx.x                  ↔  x => x
λx.λy.x               ↔  x => y => x
λf.λg.λx.f (g x)      ↔  f => g => x => f(g(x))
```

The `↔` sign here refers to **function patterns**. TypeScript/JavaScript additionally have data types, exceptions, objects, mutable state, and side effects; one should not equate every JavaScript program with pure lambda calculus.

### 3.2. Closures and Lexical Scope

When a function is created inside another function, it can **retain access to variables from its defining environment**. This is a *closure*:

```ts
function makeAdder(base: number) {
  return (amount: number): number => base + amount;
}

const addTen = makeAdder(10);

addTen(5); // 15
addTen(2); // 12
```

The returned function can still use `base` even after the `makeAdder(10)` call has finished. The value `base` belongs to the lexical environment where the function was defined.

Note that closures **do not automatically guarantee immutability or purity**:

```ts
let bonus = 1;
const addBonus = (n: number): number => n + bonus;

addBonus(5); // 6
bonus = 20;
addBonus(5); // 25
```

The result of `addBonus(5)` depends on external state at call time. To build transformations that are easy to reason about, prefer passing dependencies as arguments or encapsulating **immutable values** with clear semantics.

## 4. Application: Passing Arguments into Functions

**Application** is an expression `M N`, meaning apply `M` to `N` when `M` represents a function. The core transformation rule is **beta reduction**:

```text
(λx.M) N   →β   M[x := N]
```

`M[x := N]` means: inside `M`, replace **free occurrences of x** with expression `N`, while avoiding unintended changes to variable bindings.

Simple examples:

```text
(λx.x) a
→β a

(λx.λy.x) a
→β λy.a

(λx.x x) (λz.z)
→β (λz.z) (λz.z)
→β λz.z
```

In the last example, argument `λz.z` is substituted at **both positions** where `x` appears. This rule describes expression-level substitution; it does not assert that every runtime must physically copy a function twice.

### 4.1. Multi-Argument Application and Currying

```text
((λx.λy.x) a) b
→β (λy.a) b
→β a
```

Thus, `λx.λy.x` is a function that **takes x and returns a function taking y**. The first call returns a function; only the second call returns the final result.

```ts
const add = (a: number) => (b: number): number => a + b;

const addFive = add(5);  // Apply the first argument
addFive(3);              // 8: apply the second argument
add(5)(3);               // 8
```

Distinction:

- **Currying:** representing a multi-parameter computation as a chain of single-parameter functions.
- **Partial application:** supplying a subset of arguments to a function and receiving a function awaiting the remaining arguments.

The two concepts are closely related, but not identical: one can partially apply a curried function, or use partial application utilities on a regular multi-parameter function.

### 4.2. Higher-Order Functions and Composition via Application

```text
B = λf.λg.λx.f (g x)

B f g x
= (((B f) g) x)
→β f (g x)
```

`B` is a composition *combinator*. It takes two functions and returns a new function. This mechanism—**functions as values that can be passed and returned**—forms the formal foundation for higher-order functions and composition.

## 5. Substitution Must Avoid Variable Capture

The substitution notation `M[x := N]` is not simple string search-and-replace. If `N` contains a free variable whose name matches a lambda enclosing the substitution site, naive substitution can **capture** that free variable and turn it into a bound variable.

Example:

```text
(λx.λy.x) y
```

If we replace `x` with `y` purely textually, we get `λy.y`. This result is **wrong**: `y` in the original argument was a free variable, whereas in `λy.y` it gets bound by the new lambda.

The right approach is to **rename the bound parameter to a fresh name** before substituting:

```text
(λx.λy.x) y
≡α (λx.λz.x) y        -- z is a fresh name, no collision
→β λz.y               -- y remains free
```

The result `λz.y` has free variable `y`, preserving the meaning of the input expression.

### 5.1. Capture-Avoiding Substitution Rules

Substitution can be described by four cases:

```text
x[x := N]            = N
y[x := N]            = y                 when y ≠ x

(P Q)[x := N]        = (P[x := N]) (Q[x := N])

(λx.P)[x := N]       = λx.P              because x is bound by this lambda
```

For `(λy.P)[x := N]` when `y ≠ x`:

- If `y ∉ FV(N)`, we can substitute inside: `λy.(P[x := N])`.
- If `y ∈ FV(N)`, we must pick a new name `z` that causes no collision, alpha-convert `λy.P` into an alpha-equivalent expression using `z`, **and then** substitute `N` for `x`.

In formal implementations, a “new name” must truly be **fresh** relative to the relevant names; expression-processing tools often use representations such as *De Bruijn indices* or unique identifiers to minimize confusion. Learners can solve manually via explicit renaming.

### 5.2. Closed Terms and Open Contexts

```text
λx.x               -- Closed: FV = {}
λx.x y             -- Open: FV = {y}
(λx.λy.x) y        -- Open: FV = {y}
```

Open terms can still be studied; their meaning depends on an **environment** providing values for free variables. Closed terms need no external environment to resolve variable names, yet may still fail to terminate when evaluated in untyped lambda calculus.

## 6. Three Transformations: Alpha, Beta, and Eta

| Transformation | Main pattern | Meaning | Key condition |
| --- | --- | --- | --- |
| **Alpha (α)** | `λx.M ≡α λz.M[x := z]` | Rename bound variables | `z` must be fresh and renaming must not cause capture |
| **Beta (β)** | `(λx.M) N →β M[x := N]` | Function application via argument substitution | Substitution must avoid capture |
| **Eta (η)** | `λx.F x →η F` | Remove a wrapper function that only forwards its argument | `x ∉ FV(F)`, in a suitable function model |

Alpha example:

```text
λx.x          ≡α λu.u
λx.λy.x       ≡α λa.λb.a
```

However, `λx.y` and `λy.y` are **not** alpha-equivalent: the first expression has `y` free, while the second has no free variables.

Beta example:

```text
(λf.λx.f x) g
→β λx.g x
```

Eta example:

```text
λx.f x
→η f                    when x does not occur free in f
```

One must not reduce `λx.x x` to `x` via eta, because `x` appears in the part playing the role of `F`. Furthermore, eta embodies **behavioral function equivalence** under appropriate semantics; when moving to languages with effects, function identity checks, or different evaluation strategies, treating two expressions as freely interchangeable requires verification under that language's semantics.

## 7. Step-by-Step Transformation of a Compound Expression

Consider the following higher-order expression, using integer addition as an extension for clear output:

```text
TWICE = λf.λx.f (f x)
INC   = λn.n + 1

((TWICE INC) 3)
```

Transforming via beta reduction:

```text
((λf.λx.f (f x)) (λn.n + 1)) 3

→β (λx.(λn.n + 1) ((λn.n + 1) x)) 3

→β (λn.n + 1) ((λn.n + 1) 3)

→β (λn.n + 1) (3 + 1)

→  (λn.n + 1) 4

→β 4 + 1

→  5
```

At each beta step, a function expression is **applied to an argument**. Computing `3 + 1` or `4 + 1` is an arithmetic evaluation rule of the extension, not a beta rule of pure lambda calculus.

The analogous problem in TypeScript:

```ts
const twice = <A>(f: (value: A) => A) =>
  (value: A): A => f(f(value));

const increment = (n: number): number => n + 1;

twice(increment)(3); // 5
```

The `twice` function illustrates a **higher-order function**; `increment` is a pure function given the numeric type and addition rule of the example; calls are **composed** into a larger computation.

## 8. Expression Form and Evaluation Strategy Are Two Different Things

An expression can contain multiple positions that can be beta-reduced (*redexes*). An **evaluation strategy** decides which position is reduced first and when an argument needs to be computed.

Consider:

```text
K = λa.λb.a

Ω = (λx.x x) (λx.x x)

K 42 Ω = ((λa.λb.a) 42) Ω
```

`Ω` is an expression **without a beta-normal form**: reducing it recreates the exact same structure and loops forever.

- **Call by name** (prioritizes outer application and does not force unused arguments): `K 42 Ω →β (λb.42) Ω →β 42`. Argument `Ω` does not need evaluation.
- **Call by value** (evaluates arguments to values before applying): when preparing to apply `(λb.42) Ω`, the program attempts to evaluate `Ω` and fails to terminate.
- **Call by need** also defers argument computation until needed, while typically **memoizing the result** to avoid repeatedly evaluating arguments used multiple times.

This example demonstrates a difference in **termination** even though the function expression and application are written identically. In JavaScript, regular function arguments are evaluated before the function body runs; using arrow lambda syntax does not automatically make a call lazy.

An explicit way to defer an argument in JavaScript is using a **thunk**:

```ts
const returnFirst = <A, B>(firstValue: A, _second: B): A =>
  firstValue;

const returnFirstDeferred = <A, B>(
  firstValue: A,
  _second: () => B,
): A => firstValue;

const fail = (): number => { throw new Error("Not needed"); };

// returnFirst(42, fail());          // Throws before entering the function.
returnFirstDeferred(42, () => fail()); // 42; fail is never called.
```

A thunk defers computation but **does not memoize by default**. A language's lazy evaluation mechanism must be examined independently of lambda syntax.

### 8.1. Distinguishing Formal Reduction from Real Execution

- In pure lambda calculus, we study expression transformations under formal rules.
- At runtime, a function may be represented by a closure and an environment; the program does not necessarily copy the function body text upon calling.
- **Full beta reduction** in theory can reduce inside lambda bodies. Many practical languages use strategies that do not reduce inside a function body until the function is called.
- Different evaluation algorithms may take different execution steps while yielding the same result under suitable conditions. Do not infer from the `→β` rule that there is only one execution order.

## 9. Purity, Immutable Data, and Side Effects

Classical lambda calculus is a **pure** model: transformations are based on expression structure and do not inherently read/write files, access the network, or mutate shared data. This aligns closely with functional programming goals: breaking programs into transformations that can be reasoned about without tracking side-effect history.

However, lambda notation **does not automatically make real code pure**:

```ts
let counter = 0;

const incrementCounter = (): number => {
  counter += 1;
  return counter;
};

incrementCounter(); // 1
incrementCounter(); // 2
```

The function above takes no arguments yet produces results depending on external state and mutates that state. To reason about it as a value transformation, turn state into **explicit inputs and outputs**:

```ts
type Counter = Readonly<{ value: number }>;

const increment = (previous: Counter): Counter => ({
  value: previous.value + 1,
});

const initial: Counter = { value: 0 };
const afterOne = increment(initial);
const afterTwo = increment(afterOne);

initial.value;  // 0
afterOne.value; // 1
afterTwo.value; // 2
```

The `increment` function describes an immutable data transformation at the TypeScript API level. `Readonly` is only checked at compile time, so to protect runtime immutability when data has multiple shared references, additional ownership rules, encapsulation, or persistent/immutable data structures are needed.

In applications with I/O, one can organize a **pure computation core** into small functions and let an outer layer orchestrate reading data, saving results, and emitting notifications. This connects formal foundations to software design goals of testability and composability.

## 10. Typed Lambda Calculus and the Meaning of Function Types

**Untyped** lambda calculus permits writing `λx.x x`; self-application is syntactically valid. In **simply typed lambda calculus**, parameters are annotated with types and applications must satisfy typing constraints.

Conceptually:

```text
x : A ⊢ x : A

If, in a context with x : A, body M has type B:
λx:A.M : A → B

If f : A → B and a : A:
f a : B
```

In TypeScript:

```ts
const id = <T>(value: T): T => value;

const lengthOf = (text: string): number => text.length;

id("abc");           // "abc"
lengthOf("abc");     // 3
// lengthOf(123);     // Type check error.
```

A function type `A → B` means “takes a value of type `A`, returns a value of type `B`”; higher-order functions can have types like `(A → B) → C` or `(A → A) → A → A`. In pure simply typed lambda calculus with finite simple types, the self-application expression `x x` cannot be typed under standard function typing rules; consequently, the looping expression `Ω` from the previous section does not belong to the valid terms of this system.

Each type system has its own scope: practical languages can add generics, unions, recursive types, and other mechanisms. TypeScript is a richer language and type system than the formal example shown here.

## 11. Using Combinators to Visualize Functions as Values

A **combinator** is a **closed** lambda expression (containing no free variables). Several classic combinators:

| Name | Definition | Behavior |
| --- | --- | --- |
| **I** | `λx.x` | Identity: returns the argument unchanged |
| **K** | `λx.λy.x` | Discards the second argument |
| **B** | `λf.λg.λx.f (g x)` | Composes two functions |
| **S** | `λf.λg.λx.(f x) (g x)` | Applies two transformations to the same input and combines via `f x` |

Example with `B`:

```text
B f g a
→β f (g a)
```

When studying Functor and Monad in later lessons, familiarity with **higher-order functions**, **application**, and **composition** will help you read `map` and `flatMap` transformations. However, an arbitrary lambda expression is not enough to form a Functor or Monad: those abstractions also require appropriate types/shapes and **composition laws** that must hold.

## 12. Common Reasoning Errors

1. **Misreading application:** `f a b` is `(f a) b`; this associativity differs from `f (a b)`.
2. **Assuming `λx.x y` equals `(λx.x) y`:** the first is a function, the second is an application.
3. **Confusing free and bound variables:** the right-hand `x` in `(λx.x) x` is a free variable.
4. **Arbitrary variable renaming:** `λx.y` cannot be alpha-converted to `λy.y`, as that changes bindings.
5. **Raw textual substitution:** `(λx.λy.x) y` must reduce to an alpha-equivalent form of `λz.y`, not `λy.y`.
6. **Assuming every expression terminates:** `Ω` is a counterexample in untyped lambda calculus.
7. **Assuming `=>` implies pure or lazy:** JavaScript functions can still cause side effects and normal function arguments are still evaluated eagerly.
8. **Assuming closed in lambda calculus means closed in every runtime context:** lambda calculus uses free variables as a formal notion; runtime closures can carry environments and system-dependent data.

## 13. Practice Exercises

**Exercise 1 — Syntax Parsing.** Add full parentheses to `f x y` and `λx.f x y`. Explain why the two expressions have different outer structural forms.

**Exercise 2 — Scope.** Find the set of free variables for each expression:

```text
a) λx.x z
b) λx.λy.x (y z)
c) (λx.x) x
d) λx.(λx.x) y
```

**Exercise 3 — Avoiding Capture.** Reduce `(λx.λy.x y) y`. Rename the bound variable before substituting and indicate which variable remains free.

**Exercise 4 — Beta Reduction.** Reduce:

```text
((λf.λx.f (f x)) (λn.n * 2)) 3
```

Assume multiplication is a primitive arithmetic operation of the extended language.

**Exercise 5 — Currying and Closure.** Write a TypeScript function that first accepts a percentage rate and returns a function applying that rate to a number; explain which argument the closure retains.

**Exercise 6 — Evaluation Strategy.** With `K 42 Ω`, explain why call by name can return `42` while call by value fails to terminate. Does this conclusion apply to a normal JavaScript function receiving `Ω` as an argument?

### Guiding Answers

- **Exercise 1:** `f x y = ((f x) y)`; `λx.f x y = λx.((f x) y)`. The first expression is an application, the second is an abstraction.
- **Exercise 2:** a) `{z}`; b) `{z}`; c) `{x}`; d) `{y}`.
- **Exercise 3:** Rename `λy.x y` to `λz.x z` first: `(λx.λz.x z) y →β λz.y z`. Variable `y` remains free.
- **Exercise 4:** The doubling function is applied twice: `3 → 6 → 12`, resulting in `12`.
- **Exercise 5:** Example: `const scale = (rate: number) => (amount: number) => amount * rate / 100;`. The returned closure retains `rate`.
- **Exercise 6:** Call by name can skip unused arguments, while call by value forces argument evaluation; regular JavaScript evaluates argument expressions before entering the function body.

## Conclusion

**Variables** allow referencing parameters or values in context; **lambda expressions** create functions by binding variables; **function application** uses functions with arguments and is formally described via beta reduction. Free variables, scope, and alpha renaming ensure substitutions preserve meaning. From these three constructs, we can build higher-order functions, currying, and composition; when moving to practical languages, we must also consider types, evaluation strategies, immutability, and side effects to design software that is easy to reason about.
