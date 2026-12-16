# Conceptually Encoding Values and Choices Using Functions

In most programming languages, we are familiar with built-in values like `true`, `false`, integers, pairs, or data variants. Yet if we start from a very minimal model containing only **functions**, **parameters**, and **function application**, can we represent those values?

One of the key answers from the formal foundations of *Functional Programming* is: **we can encode a value by the very way it selects or combines actions supplied by the caller**. For example, instead of storing a boolean bit, we can represent “true” as a function that always picks the first choice and “false” as a function that always picks the second choice.

This approach is commonly introduced through **Church encoding** in lambda calculus. The goal of this lesson is not to replace `boolean`, `number`, or application data structures with abstract functions. We use function encodings to explore three questions more deeply:

1. **What is a value?** Can a value be recognized through how it behaves when used?
2. **What is a choice?** Can conditionals, data patterns, and processing branches be expressed by passing functions?
3. **What is computation?** Can transformations be built from pure functions, using composition and function application, without mutating external state?

After this lesson, you will be able to read simple lambda expressions, derive branch selection yourself, construct pairs, represent natural numbers via iteration counts, understand how a multi-case data type is “decoded” by selecting a handler function, and clearly distinguish **mathematical meaning** from **eager/lazy evaluation in implementation languages**.

## 1. The Minimal Toolkit: Variables, Functions, and Function Application

In basic untyped **lambda calculus**, expression syntax can be described using three forms:

\[
e ::= x \mid (\lambda x.e) \mid (e_1\ e_2)
\]

Where:

- `x` is a variable.
- `λx.e` is a function taking argument `x` with body `e`.
- `(e₁ e₂)` is the application of function `e₁` to argument `e₂`.

Example:

\[
I = \lambda x.x
\]

`I` is the **identity function**, returning the exact value passed in. Application is written with whitespace instead of parentheses pairs:

\[
(\lambda x.x)\ a \;\longrightarrow_{\beta}\; a
\]

This arrow denotes one step of **beta-reduction** (*β-reduction*): replacing free occurrences of the parameter in the function body with the corresponding argument, obeying rules to avoid variable capture.

### Syntax of Multi-Parameter Functions

We can describe a function that selects its first parameter:

\[
K = \lambda x.\lambda y.x
\]

By convention, `λx.λy.x` means `λx.(λy.x)`; each step takes one argument. Successive applications group **from left to right**:

\[
K\ a\ b = ((K\ a)\ b)
\]

Therefore:

\[
((\lambda x.\lambda y.x)\ a)\ b
\;\longrightarrow_{\beta}\;(\lambda y.a)\ b
\;\longrightarrow_{\beta}\;a
\]

This is **currying**: a multi-parameter function can be described as a chain of functions taking one parameter at a time.

~~~ts
const keepFirst = <A, B>(first: A) =>
  (_second: B): A => first;

const chooseFirst = keepFirst("left");

console.assert(chooseFirst("right") === "left");
~~~

TypeScript examples in this lesson illustrate the behavior of lambda expressions; TypeScript itself has a type system, numbers, memory, and evaluation rules that differ from pure lambda calculus.

### Parameter Renaming and Avoiding Capture

Two functions `λx.x` and `λz.z` differ only in **bound variable names**; they are equivalent under *α-equivalence*. When substituting variables during beta-reduction, we sometimes must rename parameters so meaning does not change:

\[
(\lambda x.\lambda y.x)\ y
\;\longrightarrow_{\beta}\; \lambda z.y
\]

Here `z` is a fresh name to prevent the free `y` in the argument from being accidentally bound by `λy`. Writing `λy.y` mechanically changes meaning: the result is no longer a constant function holding `y` from the outer environment.

In practical programming languages, compilers or runtimes manage variable scope and closures; programmers usually do not perform manual variable substitution. Still, understanding this point helps read formal transformations accurately.

## 2. Booleans as Selection Functions

With only functions, we can define the two boolean values by two ways of picking arguments:

\[
\begin{aligned}
\operatorname{TRUE} &= \lambda t.\lambda f.t \\
\operatorname{FALSE} &= \lambda t.\lambda f.f
\end{aligned}
\]

`TRUE` takes two choices and returns the first choice; `FALSE` takes two choices and returns the second choice. It is **selection behavior** itself that defines the meaning of “true” and “false”.

We can define conditionals entirely via function application:

\[
\operatorname{IF} = \lambda b.\lambda t.\lambda f.\;b\ t\ f
\]

For the true condition:

\[
\begin{aligned}
\operatorname{IF}\ \operatorname{TRUE}\ A\ B
&= \operatorname{TRUE}\ A\ B \\
&= ((\lambda t.\lambda f.t)\ A)\ B \\
&\longrightarrow_{\beta}(\lambda f.A)\ B\\
&\longrightarrow_{\beta} A
\end{aligned}
\]

Similarly, `IF FALSE A B` reduces to `B`.

**Key insight:** a boolean here does not need to be stored as a bit; it “carries” how to select a result when applied to two possibilities.

### Illustration in TypeScript

~~~ts
type ChurchBool = <T>(whenTrue: T) => (whenFalse: T) => T;

const churchTrue: ChurchBool =
  <T>(whenTrue: T) => (_whenFalse: T): T => whenTrue;

const churchFalse: ChurchBool =
  <T>(_whenTrue: T) => (whenFalse: T): T => whenFalse;

const ifChurch = <T>(
  condition: ChurchBool,
  whenTrue: T,
  whenFalse: T
): T => condition(whenTrue)(whenFalse);

console.assert(ifChurch(churchTrue, "Yes", "No") === "Yes");
console.assert(ifChurch(churchFalse, "Yes", "No") === "No");
~~~

The type `ChurchBool` can be understood as a function **polymorphic in the result type**: the caller provides two values of the same type `T` and receives a value of type `T`. In the pure model, the two standard choices are taking the first or the second value. TypeScript is not a formal proof system guaranteeing every self-claimed term of this type satisfies the laws; it also has casts, exceptions, and effects.

### Logical Operations Need Only Combine Selection Functions

From the definitions above, we can build:

\[
\begin{aligned}
\operatorname{NOT}\ p &= p\ \operatorname{FALSE}\ \operatorname{TRUE}\\
\operatorname{AND}\ p\ q &= p\ q\ \operatorname{FALSE}\\
\operatorname{OR}\ p\ q &= p\ \operatorname{TRUE}\ q
\end{aligned}
\]

~~~ts
// Using ChurchBool, churchTrue, and churchFalse defined above.
const churchNot = (p: ChurchBool): ChurchBool =>
  <T>(yes: T) => (no: T) => p(no)(yes);

const churchAnd = (p: ChurchBool, q: ChurchBool): ChurchBool =>
  p(q)(churchFalse);

const churchOr = (p: ChurchBool, q: ChurchBool): ChurchBool =>
  p(churchTrue)(q);

const toBoolean = (p: ChurchBool): boolean => p(true)(false);

console.assert(toBoolean(churchNot(churchTrue)) === false);
console.assert(toBoolean(churchAnd(churchTrue, churchFalse)) === false);
console.assert(toBoolean(churchOr(churchFalse, churchTrue)) === true);
~~~

The example proves that logical meaning can be **composed from pure functions**. Built-in `!`, `&&`, or `||` operators are not required to express selection behavior formally.

## 3. What Does Eager Evaluation Change When Encoding Conditionals?

In lambda calculus, how an expression reduces depends on the **evaluation strategy**. Regular JavaScript is a strict (*eager / call-by-value*) language for function arguments: expressions passed into a function are evaluated before the function can choose.

~~~ts
let calls = 0;

function costly(): number {
  calls += 1;
  return 99;
}

const picked = ifChurch(churchTrue, 7, costly());

console.assert(picked === 7);
console.assert(calls === 1); // The unchosen branch still ran.
~~~

Here `churchTrue` indeed selects `7`, yet `costly()` **was already called** before `ifChurch` received all its arguments. If `costly()` calls an API, logs, or throws an error, side effects or failures can still occur.

To simulate **evaluating only the selected branch** in JavaScript, pass two **thunks** (zero-parameter functions), and only invoke the thunk after selecting:

~~~ts
const chooseLazy = <T>(
  condition: ChurchBool,
  whenTrue: () => T,
  whenFalse: () => T
): T => condition(whenTrue)(whenFalse)();

let calls = 0;
const chosen = chooseLazy(
  churchTrue,
  () => 7,
  () => {
    calls += 1;
    return 99;
  }
);

console.assert(chosen === 7);
console.assert(calls === 0);
~~~

In the expression `condition(whenTrue)(whenFalse)()`, the encoded boolean value selects only **one function**; the final `()` executes the chosen function.

**Note:** wrapping a side effect in a thunk does not make it pure. It merely **defers** the side effect until the thunk is called. If someone calls the thunk multiple times, the effect can happen multiple times. When stating logical laws or optimizing transformations, distinguish *the selected value* from *when computations producing those values are evaluated*.

## 4. Pairs Encoded as a Function Accepting a Selector

Without a built-in `Pair<A, B>` type, one can still “bundle” two values by creating a function that takes a **selector**:

\[
\operatorname{PAIR} = \lambda a.\lambda b.\lambda s.\;s\ a\ b
\]

When needing the first or second component, simply supply the corresponding selector functions:

\[
\begin{aligned}
\operatorname{FIRST} &= \lambda p.\;p\ \operatorname{TRUE}\\
\operatorname{SECOND} &= \lambda p.\;p\ \operatorname{FALSE}
\end{aligned}
\]

Example:

\[
\begin{aligned}
\operatorname{FIRST}\ (\operatorname{PAIR}\ a\ b)
&= (\lambda s.\;s\ a\ b)\ \operatorname{TRUE}\\
&\longrightarrow_{\beta} \operatorname{TRUE}\ a\ b\\
&\longrightarrow_{\beta} a
\end{aligned}
\]

Similarly, `SECOND` returns `b`. This is the **Church encoding of a pair**: instead of a memory cell holding two fields, a pair is seen as a function that knows how to hand both components to a handler.

### Typed Illustration

With TypeScript, when the two components have **different types**, we can make the selector a function taking `A` then `B` and returning `R`:

~~~ts
type ChurchPair<A, B> =
  <R>(select: (first: A) => (second: B) => R) => R;

const makeChurchPair = <A, B>(
  first: A,
  second: B
): ChurchPair<A, B> =>
  <R>(select: (a: A) => (b: B) => R): R =>
    select(first)(second);

const firstOf = <A, B>(pair: ChurchPair<A, B>): A =>
  pair((a: A) => (_b: B) => a);

const secondOf = <A, B>(pair: ChurchPair<A, B>): B =>
  pair((_a: A) => (b: B) => b);

const entry = makeChurchPair(2026, "functional");

console.assert(firstOf(entry) === 2026);
console.assert(secondOf(entry) === "functional");
~~~

We do not use `churchTrue` directly as the selector in the TypeScript example because the earlier `ChurchBool` type takes two values of **the same type `T`**, whereas components of `ChurchPair<A, B>` may have different types. The functions `firstOf`/`secondOf` model the exact selector meaning from the untyped lambda encoding, with clearer type declarations.

### Function Pairs vs. Regular Records

| Representation | Access method | Benefits | Trade-offs |
| --- | --- | --- | --- |
| `{ first, second }` | Read properties | Easy to understand, debug, serialize to JSON | Relies on built-in data structures |
| `ChurchPair<A, B>` | Pass callback handling both components | Demonstrates the idea “data is how it is used” | Many closures, less intuitive, hard to serialize |

In real applications, `{ first, second }` is usually the clearer choice. Church encoding holds its greatest value as a **tool for understanding the basis of algebraic data and handler functions**.

## 5. General “Choice”: Encoding One of Two Cases

Booleans choose between **two pre-existing results**; a sum type chooses between **two cases that can carry different data**. For instance, an operation might return:

- `Left(error)`: failure with a message.
- `Right(value)`: success with data.

In TypeScript's explicit representation:

~~~ts
type Result<E, A> =
  | Readonly<{ kind: "error"; error: E }>
  | Readonly<{ kind: "ok"; value: A }>;
~~~

If encoded with functions, instead of storing `kind` and using `switch`, we return a function that **picks the handler** for the right case:

\[
\begin{aligned}
\operatorname{LEFT}\ a &= \lambda l.\lambda r.\;l\ a \\
\operatorname{RIGHT}\ b &= \lambda l.\lambda r.\;r\ b
\end{aligned}
\]

Here `l` is the handler for the left case, and `r` is the handler for the right case. The final result is obtained by calling the matching handler with the inner value.

~~~ts
type ChurchEither<L, R> =
  <T>(onLeft: (value: L) => T) =>
    (onRight: (value: R) => T) => T;

const makeLeft = <L, R>(value: L): ChurchEither<L, R> =>
  <T>(onLeft: (v: L) => T) =>
    (_onRight: (v: R) => T): T => onLeft(value);

const makeRight = <L, R>(value: R): ChurchEither<L, R> =>
  <T>(_onLeft: (v: L) => T) =>
    (onRight: (v: R) => T): T => onRight(value);

const success: ChurchEither<string, number> =
  makeRight<string, number>(42);

const failure: ChurchEither<string, number> =
  makeLeft<string, number>("Invalid input");

const describe = (result: ChurchEither<string, number>): string =>
  result(
    (error) => "Error: " + error
  )(
    (value) => "Value: " + value
  );

console.assert(describe(success) === "Value: 42");
console.assert(describe(failure) === "Error: Invalid input");
~~~

Intuitively, `ChurchEither<L, R>` works like a **`switch` turned into a function**: the encoded value decides which handler gets invoked. Handling both cases becomes part of the interface for using the value.

This exemplifies a broader principle: **a multi-variant data type can be viewed as the way its variants are eliminated/consumed** (*elimination rule*). The user must supply a corresponding handler function for each case.

### The Missing-Value Case: Option

The `Option<A>` type typically has two cases: `None` and `Some(A)`. We can also encode it by selecting between two handlers:

~~~ts
type ChurchOption<A> =
  <R>(onNone: () => R) =>
    (onSome: (value: A) => R) => R;

const none = <A>(): ChurchOption<A> =>
  <R>(onNone: () => R) =>
    (_onSome: (value: A) => R): R => onNone();

const some = <A>(value: A): ChurchOption<A> =>
  <R>(_onNone: () => R) =>
    (onSome: (value: A) => R): R => onSome(value);

const showOption = (option: ChurchOption<number>): string =>
  option(
    () => "No number"
  )(
    (value) => "Number: " + value
  );

console.assert(showOption(none<number>()) === "No number");
console.assert(showOption(some(7)) === "Number: 7");
~~~

Similar to encoding conditionals with thunks, the handlers here are **functions**, so `onSome` is not executed when the value is `None` and vice versa. Still, constructing the handlers themselves and any effects outside their bodies follow JavaScript's evaluation rules.

## 6. Natural Numbers as the Number of Function Applications

A surprising idea in Church encoding is that **natural numbers do not have to be stored as digits or bits**. Instead, a number `n` can be represented by **the action of applying a function `f` exactly `n` times to an initial value `x`**:

\[
\begin{aligned}
\overline{0} &= \lambda f.\lambda x.x \\
\overline{1} &= \lambda f.\lambda x.f\ x \\
\overline{2} &= \lambda f.\lambda x.f\ (f\ x) \\
\overline{3} &= \lambda f.\lambda x.f\ (f\ (f\ x))
\end{aligned}
\]

The notation `\overline{n}` distinguishes **the Church encoding of n** from ordinary machine integers. This encoding represents the meaning “repeat a transformation `n` times”.

For example, choosing `f(x) = x + 1` and initial value `0`:

\[
\overline{3}\ (\lambda x.x+1)\ 0
\;\longrightarrow_{\beta}^{*}\;
((0+1)+1)+1 = 3
\]

Or choosing `f(x)` as appending `"!"` to a string:

\[
\overline{3}\ (\lambda s.s+\texttt{"!"})\ \texttt{""}
= \texttt{"!!!"}
\]

The exact same Church value `3` expresses **three applications**, regardless of whether the specific transformation increments numbers or concatenates strings.

### Model Implementation in TypeScript

~~~ts
type ChurchNat = <T>(step: (value: T) => T) => (seed: T) => T;

const zero: ChurchNat =
  <T>(_step: (value: T) => T) => (seed: T): T => seed;

const successor = (n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    step(n(step)(seed));

const one = successor(zero);
const two = successor(one);
const three = successor(two);

const toNumber = (n: ChurchNat): number =>
  n((value: number) => value + 1)(0);

console.assert(toNumber(zero) === 0);
console.assert(toNumber(one) === 1);
console.assert(toNumber(three) === 3);

const exclamations = three(
  (text: string) => text + "!"
)("");

console.assert(exclamations === "!!!");
~~~

Here `successor` takes a Church numeral `n` and builds the next number by adding **one more `step` call**. The body uses the same value `n` as an iterator without accessing any internal integer.

### Addition and Multiplication as Composition of Iterations

The sum `m + n` can be understood as “repeat `n` times and then repeat `m` more times”:

\[
\operatorname{ADD} =
\lambda m.\lambda n.\lambda f.\lambda x.\;
m\ f\ (n\ f\ x)
\]

The product `m \times n` can be understood as “repeat `m` times a transformation that itself repeats `n` times”:

\[
\operatorname{MUL} =
\lambda m.\lambda n.\lambda f.\;
m\ (n\ f)
\]

~~~ts
// Uses ChurchNat, zero, one, two, three, and toNumber from above.
const add = (m: ChurchNat, n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    m(step)(n(step)(seed));

const multiply = (m: ChurchNat, n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    m(n(step))(seed);

console.assert(toNumber(add(one, two)) === 3);
console.assert(toNumber(multiply(two, three)) === 6);
console.assert(toNumber(multiply(zero, three)) === 0);
~~~

From a functional perspective, `ADD` and `MUL` need no machine integer addition/multiplication algorithms; they are described via **application** and **composition**. In the TypeScript code, the `+` operator appears only in the `toNumber` **decoding** step so we can compare results against regular numbers.

### Limitations of Natural Number Encoding

Church numeral `n` can require `n` function applications to decode. In JavaScript, each function call has overhead and can hit **call stack limits** for large numbers or deeply nested compositions. This is a great theoretical representation for understanding the meaning of numbers and iteration, yet **not an efficient replacement for `number`, `bigint`, or arithmetic libraries** in applications.

## 7. Lists as a Fold Packaged Inside a Function

A list can be described by two constructors:

\[
\operatorname{List}(A) = \operatorname{Nil}\mid
\operatorname{Cons}(A,\operatorname{List}(A))
\]

To consume a list, we usually need **how to handle an empty list** and **how to combine the head element with the result of the rest**. This is the exact meaning of `foldRight`.

The Church encoding of a list carries the ability to “fold” itself:

\[
\begin{aligned}
\operatorname{NIL} &= \lambda c.\lambda z.z\\
\operatorname{CONS}\ h\ t &= \lambda c.\lambda z.\;c\ h\ (t\ c\ z)
\end{aligned}
\]

Where:

- `c` is the function combining a head element with the folded result of the tail.
- `z` is the result for the empty list.
- `t c z` uses the same rule `c` and value `z` to fold the tail.

A typed illustration in TypeScript:

~~~ts
type ChurchList<A> =
  <R>(onCons: (head: A) => (foldedTail: R) => R) =>
    (onNil: R) => R;

const emptyList = <A>(): ChurchList<A> =>
  <R>(_onCons: (head: A) => (tail: R) => R) =>
    (onNil: R): R => onNil;

const prepend = <A>(
  head: A,
  tail: ChurchList<A>
): ChurchList<A> =>
  <R>(onCons: (head: A) => (tail: R) => R) =>
    (onNil: R): R =>
      onCons(head)(tail(onCons)(onNil));

const list = prepend(
  1,
  prepend(2, prepend(3, emptyList<number>()))
);

const sum = list<number>(
  (head) => (foldedTail) => head + foldedTail
)(0);

const values = list<readonly number[]>(
  (head) => (foldedTail) => [head, ...foldedTail]
)([]);

console.assert(sum === 6);
console.assert(values.join(",") === "1,2,3");
~~~

The `list` value here **is a function that knows how to fold itself according to the provided rule**. Unlike an array where `list[0]` can be read, a Church list exposes as its primary interface *how to consume the list*. Operations like `map` or `filter` on lists can also be expressed via suitable folds.

The TypeScript snippet uses eager evaluation, so in `prepend` the call `tail(onCons)(onNil)` is evaluated before `onCons(head)` is applied to it. Do not treat this snippet as an infinite stream processed lazily by default. Large lists can also incur stack, closure-allocation, and intermediate-array costs.

### Connection to Folds on Recursive Structures

Both Church encoding of lists and `foldTree` on trees share the same pattern:

~~~text
Data value
      │
      ├── provides handling for the base case
      │
      └── provides combination for the recursive case
                         │
                         ▼
                     Result R
~~~

For lists, the rules are typically `onNil` and `onCons`. For binary trees, the rules might be `onLeaf` and `onBranch`. Formally, those rules are close to the concept of an **algebra** for folding, and encoding data with functions makes the relationship between **data constructors** and **data elimination/evaluation** clearly visible.

## 8. Choosing Handler Functions Corresponding to Pattern Matching

When a language has **algebraic data types**, we often write:

~~~ts
type Payment =
  | Readonly<{ kind: "cash"; amountCents: number }>
  | Readonly<{ kind: "card"; lastFour: string }>
  | Readonly<{ kind: "failed"; reason: string }>;

function explainPayment(payment: Payment): string {
  switch (payment.kind) {
    case "cash":
      return "Cash: " + payment.amountCents;
    case "card":
      return "Card ending in " + payment.lastFour;
    case "failed":
      return "Failed: " + payment.reason;
  }
}
~~~

An alternative perspective is that **each value knows which handler to invoke**, with handlers supplied by the caller. For example, these three variants can be described by three functions:

\[
\begin{aligned}
\operatorname{CASH}\ a &= \lambda c.\lambda k.\lambda e.\;c\ a\\
\operatorname{CARD}\ b &= \lambda c.\lambda k.\lambda e.\;k\ b\\
\operatorname{FAILED}\ r &= \lambda c.\lambda k.\lambda e.\;e\ r
\end{aligned}
\]

Here `c`, `k`, `e` are three handlers corresponding to cash payment, card payment, and failure. This function-based representation shifts branch selection responsibility onto the encoded data. In standard TypeScript, `switch` performs the selection while each branch computes the result.

What both approaches share is: **the set of valid cases must be clearly defined**, and the user supplies a handling rule for each case. As a result, we avoid implicit conventions like “`-1` means failure”, “empty string means nonexistent”, or silently ignoring certain operations.

Encodings can differ in representation and implementation. Church encoding, Scott encoding, and language algebraic data types are **not synonyms**, even though all can express data through selection and handling. This lesson focuses on Church encoding as an easily observable functional model.

## 9. Laws That Help Reason About Encodings

When designing a function-based representation, we need to know whether the operations produce the intended meaning. Several basic laws can be checked:

**Booleans**

\[
\begin{aligned}
\operatorname{TRUE}\ a\ b &= a\\
\operatorname{FALSE}\ a\ b &= b\\
\operatorname{NOT}\ \operatorname{TRUE} &= \operatorname{FALSE}\\
\operatorname{AND}\ \operatorname{TRUE}\ q &= q
\end{aligned}
\]

**Pairs**

\[
\begin{aligned}
\operatorname{FIRST}(\operatorname{PAIR}\ a\ b) &= a\\
\operatorname{SECOND}(\operatorname{PAIR}\ a\ b) &= b
\end{aligned}
\]

**Natural numbers**

\[
\begin{aligned}
\operatorname{ADD}\ \overline{0}\ n &= n\\
\operatorname{ADD}\ (\operatorname{SUCC}\ m)\ n
&= \operatorname{SUCC}(\operatorname{ADD}\ m\ n)\\
\operatorname{MUL}\ \overline{0}\ n &= \overline{0}
\end{aligned}
\]

**Lists**

\[
\begin{aligned}
\operatorname{fold}\ c\ z\ \operatorname{NIL} &= z\\
\operatorname{fold}\ c\ z\ (\operatorname{CONS}\ h\ t)
&= c\ h\ (\operatorname{fold}\ c\ z\ t)
\end{aligned}
\]

These are **laws describing the behavior of values**. Thanks to them, we can prove transformations without knowing how data is laid out in memory.

### The Role of β-Reduction and η-Equivalence

`β-reduction` performs function application via parameter substitution. Another formal rule is **η-equivalence**:

\[
\lambda x.\;f\ x \;\equiv_{\eta}\; f
\quad\text{when } x \text{ does not occur free in } f
\]

Intuitively, “take `x` and pass it to `f`” does not alter the essence of function `f` if no extra work is done. In pure contexts, transformations like β/η form the foundation for **equational reasoning**.

However, when bringing an expression into an eager language with exceptions, state mutation, function object identity, or I/O timing, one must also check **what an observer can distinguish**. Laws at the pure-model level do not grant automatic permission to reorder or omit runtime effects.

## 10. “Functions Are Data” Does Not Mean “No More Data”

Church encoding suggests that in a tiny model of computation, **the behavior of data can be specified entirely through functions**. Yet this should not be misread as:

- “Every real language's data types are implemented using Church encoding.”
- “Data encoded as functions is certainly faster, more memory-efficient, or safer than regular data.”
- “Every function object is pure because it represents data.”
- “Representing a choice as a function guarantees the unchosen branch never runs.”

In real programs, records and tagged unions usually express intent better because they have **explicit field names**, support JSON decoding, debugging, data validation, and cross-system interoperability. A function encoding a value is still a closure at runtime; it can retain outer references, read mutable state, or perform side effects if a programmer writes it that way.

### Trade-Offs Between Function Encodings and Explicit Data

| Aspect | Function encoding | Explicit data types |
| --- | --- | --- |
| How used | Pass handler functions to the value | Read fields, `switch`, pattern matching |
| Conceptual learning | Clarifies selection laws, composition, folds, and expressiveness of functions | Clarifies structure and business type constraints |
| Performance | Can create many closures and function calls | Usually close to optimal runtime representation |
| Inspection / debugging | Must call a “decoder” to view meaning | Easy to inspect fields directly |
| Storage / transport | Functions cannot go directly into standard JSON | Records, arrays, unions serialize easily to data |
| Purity | Can be pure if closure and handlers are pure | Can be pure if data is immutable and processing has no effects |

Hence, the value of Church encoding lies in **understanding how data operations arise from functions**, not turning it into a mandatory rule for production engineering.

## 11. Connection to Functor, Monad, and Software Design

When data is viewed as something that **accepts processing**, higher-order functional concepts become more natural:

- `map` says we want to transform values *inside* a structure while preserving the structure's shape.
- `fold` says we want to **eliminate the structure** by providing handling rules for each constructor.
- `flatMap` (or `bind`) chains steps where each next step returns a value in the same kind of context.

For instance, with `Option<A>`, `map` can apply a transformation when `Some(A)` is present and keep `None` untouched. With `Either<E, A>`, `flatMap` can pass a successful result to the next step, or forward the failure. **Functor** and **Monad** generalize these operational patterns and must satisfy specific laws; they are **not identical** to Church encoding.

Function encoding helps show why a **value can dictate how processing continues**. For example, success and failure handlers are both functions, while an `Either` value determines which handler runs. This idea can clarify error-handling API design, data-processing pipelines, and business branches.

One boundary to keep separate is **describing computation** versus **executing effects**. In a functional program, pure transformation functions can be organized with `map`/`fold`/`flatMap`, while reading files, querying databases, and writing results should be orchestrated with clear contracts. One should not put data-writing behavior into a representation's callback merely because that callback is named `map` or `fold`.

## 12. When Should You Use Function-Encoding Thinking?

Several situations where this model is especially useful:

1. **Reading lambda calculus and type theory literature.** You can reduce `TRUE`, `FALSE`, Church numerals, and Church pairs yourself and see why they represent familiar values.
2. **Designing algebraic data types.** You recognize that each variant needs a handler; `Result` types can make error branches explicit in contracts.
3. **Reasoning about function composition.** Church numeral addition and multiplication reveal the deep tie between repetition and composition.
4. **Understanding fold operations.** Church lists show a list can be viewed through all ways of folding it, rather than solely via `head`/`tail` pointers.
5. **Spotting side effects when changing evaluation.** Passing a callback instead of a value can defer work; one must check how invoking that callback affects state and errors.

### Signs Not to Use Church Encoding Directly in Business Code

When exchanging JSON data between services, inspecting structures in debuggers, processing large arrays efficiently, caching results, or optimizing random access, explicit data structures are usually more convenient.

When UI states clearly need “loading”, “success”, “failure”, or “empty”, use meaningful field names and variants. You can still **apply the ideas of function encoding** through handlers, pattern matching, reducers, and processor functions to keep business flows transparent.

## 13. Test-Driven Practice Exercises

The following exercises can be solved in TypeScript or by hand-reducing lambda expressions. For TypeScript, use the definitions from the corresponding sections of the lesson.

### Exercise 1 — Reducing a Selection

Reduce step by step:

\[
((\lambda x.\lambda y.y)\ \texttt{"A"})\ \texttt{"B"}
\]

Explain why the result is `"B"`. Then change the function to `λx.λy.x` and determine the new result.

### Exercise 2 — Building XOR from Encoded Booleans

Write `churchXor(p, q)` using `churchTrue`, `churchFalse`, `churchAnd`, `churchOr`, `churchNot`, or purely using function selection. Check the truth table:

| `p` | `q` | `XOR(p, q)` |
| --- | --- | --- |
| False | False | False |
| False | True | True |
| True | False | True |
| True | True | False |

Hint: `XOR(p, q) = p(¬q)(q)`. Check which callbacks need to be pure if swapping evaluation rules while keeping identical observable behavior.

### Exercise 3 — Heterogeneous Pairs

Create `makeChurchPair("Lesson", 12)`. Use `firstOf` and `secondOf` to retrieve the string and number. Also write `swapPair` taking a `ChurchPair<A, B>` and returning `ChurchPair<B, A>` without using arrays or objects to store the two values.

A self-check: `firstOf(swapPair(pair))` must equal `secondOf(pair)` and vice versa.

### Exercise 4 — Church Numerals and Iteration

Use `zero`, `successor`, `add`, `multiply` to build `four` and `six`; verify with `toNumber`. Then use `four` with `(s: string) => s + "a"` and initial value `""`. The result must be `"aaaa"`.

Answer: what happens to the call count when `step` logs? Why can `multiply` alter the count and ordering of effects compared to ordinary arithmetic code?

### Exercise 5 — Option as Handlers

Write `getOrElse(option, fallback)` for `ChurchOption<A>`. Design it so `fallback` is a thunk `() => A`, invoked only when the value is `None`. Use a counter to verify the `Some` case does not invoke the thunk.

### Exercise 6 — Church Lists and Folds

Build the Church list corresponding to `[2, 4, 6]`. Write two folds: compute the sum (result `12`) and build the string `"2-4-6"`. For string concatenation, determine the role of the tail result so no trailing `"-"` is appended after the last element.

Self-evaluate your solution by three criteria: reducing selected functions correctly, mutating no shared data, and not confusing **encoded values** with **effects occurring when executing handlers**.

## Takeaways

**Encoding values with functions** shows that data can be represented through **how it responds to supplied handler functions**. Booleans choose between two values; pairs pass two components to a selector; `Either` and `Option` pick the handler matching the data case; Church numerals repeat a transformation; Church lists provide a fold. All are built from parameters, function application, and composition.

These examples reinforce thinking in terms of **pure functions, immutable data, higher-order functions, composition, and equational reasoning** in Functional Programming. When applying them in real languages, keep clear boundaries between **mathematical model**, **runtime representation**, **evaluation strategy**, and **side effects**. Use function encoding to grasp principles; choose the data types and tools best suited to clarity, safety, and software performance.
