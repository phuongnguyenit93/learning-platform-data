# Distinguishing Algebraic Structure, API Interface, and Concrete Implementation

When learning functional programming, we often encounter terms such as **Semigroup**, **Monoid**, **Functor**, and **Monad**. They sometimes appear alongside familiar methods like `concat`, `map`, `flatMap`, and `reduce`. That easily leads to three misconceptions: an object with a `concat` method is automatically a Monoid; an API named `map` definitely obeys Functor laws; or simply writing a `Monad` class guarantees correctness.

The key is distinguishing **three layers**:

1. **Algebraic structure** specifies the value set, operations, and **the laws that must hold**.
2. **API interface** describes how a program **accesses** the operations: function names, input/output types, and usage contract.
3. **Concrete implementation** decides how operations execute: where data lives, whether copying or mutation occurs, complexity, and side effects.

This lesson belongs to the **Algebra and Laws** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure-function thinking, immutability, higher-order functions, and composition with algebraic laws. As a result, learners can accurately evaluate a library or software design rather than jumping to conclusions from class names or function signatures.

## 1. Three Layers Describing the Same Computation

Start with the problem of summing payment amounts. We want addition to be reusable across many lists and aggregatable by group.

| Layer | Question that layer answers | Example |
| --- | --- | --- |
| **Algebraic structure** | What properties does the operation have? | Integer addition is associative with identity element `0`. |
| **API interface** | How does the program invoke the operation? | `combine(a, b): bigint`, `empty: bigint`. |
| **Concrete implementation** | How does the function compute and store data? | Uses the `+` operator with `bigint`; sums inside `reduce`. |

Relationship diagram:

~~~text
ALGEBRAIC STRUCTURE
  Operations + laws
           |
           | Represented in a program by
           v
API INTERFACE
  Function names + data types + contract
           |
           | Realized by one or more
           v
CONCRETE IMPLEMENTATION
  Algorithm + data representation + resource management
~~~

One API can have multiple implementations. One algebraic structure can appear through multiple APIs. And the same method name can carry different meanings across libraries. These relationships are not identity: **an API does not prove the laws, and an implementation must not claim to obey laws if it violates them in practice**.

## 2. What Is an Algebraic Structure?

An algebraic structure is defined by a **value domain** (often called the *carrier set*), **operations** on that domain, and **laws** that must hold. Laws allow us to transform expressions while preserving meaning.

### 2.1. Semigroup: Associative Combining

A **Semigroup** consists of a set `S` together with a binary operation \(\diamond:S\times S\to S\) that is **associative**:

\[
(a\diamond b)\diamond c
=
a\diamond(b\diamond c)
\quad\text{for all }a,b,c\in S.
\]

The type condition \(\diamond:S\times S\to S\) states that the result stays in the same domain—meaning the operation is **closed** on `S`.

Examples: string concatenation, list concatenation, and mathematical integer addition are all associative. Subtraction, however, is not:

\[
(10-4)-2=4,\qquad 10-(4-2)=8.
\]

If accumulation is not associative, we cannot arbitrarily change how elements are grouped and expect the result to remain unchanged.

### 2.2. Monoid: Semigroup with an Identity Element

A **Monoid** consists of a Semigroup and a value `e` such that:

\[
e\diamond a=a,\qquad a\diamond e=a
\quad\text{for all }a\in S.
\]

`e` is called the **identity element**. Two identity laws and one associativity law form the foundation of a Monoid.

| Domain and operation | Identity element | Example application |
| --- | --- | --- |
| Integers with addition | `0` | Total quantity, total amount |
| Integers with multiplication | `1` | Product of factors |
| Strings with concatenation | `""` | Joining text content |
| Lists with concatenation | `[]` | Combining data batches |
| Booleans with AND | `true` | All conditions pass |
| Booleans with OR | `false` | At least one condition passes |

No single identity element works for every operation. `0` is the identity for addition yet an absorbing element for multiplication. When the input collection is empty, a Monoid's `fold` can return the identity without throwing a business exception.

**Note on domain:** `number` in JavaScript does not coincide with idealized real numbers. Due to rounding, floating-point addition can fail exact associativity. For instance, `(1e16 + -1e16) + 1` is `1`, whereas `1e16 + (-1e16 + 1)` can be `0`. For exact integer addition examples below, we use `bigint`, whose addition and multiplication do not round like `number`.

## 3. An API Interface Describes Only the Shape of Operations

We can bring the Monoid concept into TypeScript via an interface:

~~~ts
interface Monoid<T> {
  readonly empty: T;
  combine(left: T, right: T): T;
}
~~~

This interface states that:

- There is an `empty` value of type `T`.
- There is a `combine` function taking two `T` values and returning a `T` value.

**TypeScript checks only type signatures**; it does not prove the three Monoid laws. An object structurally satisfying `Monoid<T>` can still combine wrongly or specify an invalid `empty`.

Example implementing `bigint` addition:

~~~ts
const bigintAddition: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b
};
~~~

And an addition implementation with the wrong identity:

~~~ts
const misleadingAddition: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a + b
};

// Matches the API shape, yet violates the identity law:
console.log(misleadingAddition.combine(
  misleadingAddition.empty, 5n
)); // 6n, not 5n.
~~~

Variable names, interface names, and successful compilation **do not make an operation law-abiding**. Laws belong to *behavior on the data domain*, not to types alone.

### 3.1. One Structure, Multiple APIs

The same `bigint` addition can be exposed through:

~~~ts
const add = (a: bigint, b: bigint): bigint => a + b;

const sum = (items: readonly bigint[]): bigint =>
  items.reduce(add, 0n);
~~~

Or via an object like `bigintAddition` above. Whether the API is a standalone function, an object method, or a parameter to a higher-order function, the algebraic structure remains **integer addition with identity `0`**.

### 3.2. Same API, Multiple Algebraic Structures

A single interface can represent different Monoids:

~~~ts
const bigintMultiplication: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a * b
};

const stringConcat: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b
};

const booleanAll: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b
};

const booleanAny: Monoid<boolean> = {
  empty: false,
  combine: (a, b) => a || b
};
~~~

Reusing an interface does not mean values are interchangeable. Each implementation has its own domain, identity, and combining law. Usage sites must choose the right **business semantics**.

## 4. A Concrete Implementation Also Has Operational Characteristics

Take `stringConcat` as an example. At the algebraic level, what matters are character order and the concatenation laws:

\[
(a+b)+c = a+(b+c),\quad ""+a=a=a+"".
\]

At the implementation level, a system might use:

- Direct string concatenation.
- A buffer of string chunks joined once.
- A tree-like structure (*rope*) to organize long segments.

These approaches can yield the same observable result yet **differ in allocation, memory, and time costs**. A valid optimization must preserve the properties promised by the API, including element order when concatenation is non-commutative.

Further distinctions:

- **Immutability:** Does the API mutate input objects?
- **Purity:** Does the result depend solely on arguments, avoiding observable side effects?
- **Performance:** How does cost scale with data size?
- **Error semantics:** On invalid inputs, does it throw, return `Result`, or ignore?

These questions are not fully settled by naming something `Monoid` or typing `combine`. Algebraic laws are normally stated within a **specific domain and chosen equivalence relation**; error handling and side effects require separate contracts.

## 5. Using Laws to Write a Generic Fold

Given a Monoid, we can implement a fold function without knowing the internals of the combining operation:

~~~ts
function foldMap<A, M>(
  items: readonly A[],
  map: (item: A) => M,
  monoid: Monoid<M>
): M {
  return items.reduce(
    (acc, item) => monoid.combine(acc, map(item)),
    monoid.empty
  );
}

type Order = Readonly<{
  id: string;
  customerId: string;
  paid: boolean;
  amountVnd: bigint;
}>;

const orders: readonly Order[] = [
  { id: "O1", customerId: "An",  paid: true,  amountVnd: 150_000n },
  { id: "O2", customerId: "Lan", paid: false, amountVnd: 200_000n },
  { id: "O3", customerId: "An",  paid: true,  amountVnd: 75_000n },
  { id: "O4", customerId: "Lan", paid: true,  amountVnd: 90_000n }
];

const revenue = foldMap(
  orders,
  order => order.paid ? order.amountVnd : 0n,
  bigintAddition
);

console.log(revenue); // 315000n
console.log(foldMap([], (n: bigint) => n, bigintAddition)); // 0n
~~~

`foldMap` is a **generic API**. It does not itself prove the combining operation obeys the laws; it **assumes** the caller-supplied `monoid` honors the contract. Thanks to that, the same algorithm works for summing money, joining IDs, or checking logic.

At the law level, if \(\diamond\) is associative with identity `e`, we have:

\[
\operatorname{fold}([x_1,\dots,x_n]) =
e\diamond x_1\diamond\dots\diamond x_n.
\]

For the empty list:

\[
\operatorname{fold}([])=e.
\]

In particular, if `xs` and `ys` are two lists preserving element order, then:

\[
\operatorname{fold}(xs \mathbin{+\!\!+} ys)
=
\operatorname{fold}(xs)\diamond\operatorname{fold}(ys).
\]

This law allows aggregating by batch and then **merging batch results**, provided the merge preserves the order of the original sequence.

### Caution: Associativity Differs from Commutativity

\[
(a\diamond b)\diamond c = a\diamond(b\diamond c)
\]

does not imply

\[
a\diamond b=b\diamond a.
\]

For example, string concatenation is associative yet not commutative: `"AB" + "CD"` differs from `"CD" + "AB"`.

Therefore, **changing grouping** can be valid with a Monoid, whereas **swapping elements or groups** usually requires commutativity too. If running in parallel and merging results in non-deterministic order, associativity alone cannot justify claiming identical outputs.

## 6. When the Same Meaning Has Multiple Implementations

Suppose we want statistics for paid order count and revenue. We can define a Monoid on statistics records:

~~~ts
type PaidStats = Readonly<{
  count: bigint;
  totalVnd: bigint;
}>;

const paidStatsMonoid: Monoid<PaidStats> = {
  empty: { count: 0n, totalVnd: 0n },
  combine: (a, b) => ({
    count: a.count + b.count,
    totalVnd: a.totalVnd + b.totalVnd
  })
};

const toPaidStats = (order: Order): PaidStats =>
  order.paid
    ? { count: 1n, totalVnd: order.amountVnd }
    : { count: 0n, totalVnd: 0n };

const stats = foldMap(orders, toPaidStats, paidStatsMonoid);

console.log(stats); // { count: 3n, totalVnd: 315000n }
~~~

Three-layer breakdown of this example:

| Layer | Content |
| --- | --- |
| Algebraic structure | Componentwise addition on pairs `(count, total)`; identity is `(0, 0)`. |
| API interface | `Monoid<PaidStats>`, `foldMap`, `toPaidStats`. |
| Concrete implementation | Allocates a new `Readonly` object on `combine`, iterates array with `reduce`. |

This is a **product Monoid**: if each component has a Monoid, we can combine pairs field by field. This structure computes sum and count in one pass without mixing unrelated business responsibilities into the same accumulator.

It can also be implemented with local mutation to reduce allocations:

~~~ts
function summarizePaidImperative(
  input: readonly Order[]
): PaidStats {
  let count = 0n;
  let totalVnd = 0n;

  for (const order of input) {
    if (order.paid) {
      count += 1n;
      totalVnd += order.amountVnd;
    }
  }

  return { count, totalVnd };
}
~~~

Both functions produce **the same result by value** on valid inputs. One leverages Monoid and `foldMap` for composition, while the other mutates local variables; that is an **implementation decision**, and does not alter the addition laws of the stats record. The second function can still be pure at its boundary because it mutates neither inputs nor external state.

### `Readonly` Does Not Automatically Create Deep Immutability

In TypeScript, `Readonly<T>` is a type-check-time constraint, not a runtime object-freezing mechanism. If `T` contains a `Map`, array, or nested objects, an API returning `Readonly<T>` can still leak mutable state if another reference to that object exists.

For example, using the same `Map` as a seed and calling `set` inside `combine` can cause a later fold's result to depend on an earlier fold. An API that "looks like a Monoid" yet has such side effects must be evaluated separately for laws, equivalence relations, and reuse safety.

## 7. Functor: The Name `map` Differs from the Laws of `map`

A **Functor** describes mapping functions over values inside a context, governed by two primary laws. For a structure `F<A>`, `map` has the shape:

\[
\operatorname{map}:(A\to B)\to(F<A>\to F<B>).
\]

The laws are:

**Identity law:**

\[
\operatorname{map}(\mathrm{id},fa)=fa.
\]

**Composition law:**

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
=
\operatorname{map}(g\circ f,fa).
\]

Here \(\mathrm{id}(x)=x\); \((g\circ f)(x)=g(f(x))\). Equality is interpreted as **content/observational equivalence of the structure**, without requiring two calls to return the same object reference.

Array example:

~~~ts
const xs = [1, 2, 3];

const id = <T>(x: T): T => x;
const double = (x: number): number => x * 2;
const asLabel = (x: number): string => "N" + x;

const identityResult = xs.map(id); // [1, 2, 3]
const successive = xs.map(double).map(asLabel);
const composed = xs.map(x => asLabel(double(x)));

console.log(successive); // ["N2", "N4", "N6"]
console.log(composed);   // ["N2", "N4", "N6"]
~~~

`Array.prototype.map` behaves consistently with the Functor laws on standard arrays **when mapping functions are pure** and equality is judged by elements/structure appropriately.

**Counterexample:** we can easily define a method named `map` that violates the laws:

~~~ts
function brokenMap<A, B>(
  input: readonly A[],
  f: (value: A) => B
): B[] {
  return input.map(f).reverse();
}

console.log(brokenMap([1, 2, 3], id)); // [3, 2, 1]
~~~

`brokenMap(xs, id)` altered order and therefore **does not equal** `xs` as an ordered list. Having the right method name and output type is not enough to be a law-abiding Functor.

### Side Effects Alter How Laws Evaluate

If callback `f` logs, reads the clock, or mutates state, the two expressions in the composition law can differ in **order or count of observed side effects**. Thus Functor laws are normally stated for **pure functions** within an appropriate equivalence model. Do not treat laws as permission to rewrite effectful code without inspecting execution behavior.

## 8. Monad: A `flatMap` API Still Needs Computation-Chaining Laws

For contexts like arrays, a **Monad** allows chaining functions whose outputs remain inside that context. Instead of just mapping `A → B`, the binding operation has the form:

\[
\operatorname{flatMap}:M<A>\times(A\to M<B>)\to M<B>.
\]

Monad is typically described with `of` (or `pure`/`return`) and `flatMap` (or `bind`), obeying three laws:

1. **Left identity:** \(\operatorname{flatMap}(\operatorname{of}(a),f)=f(a)\).
2. **Right identity:** \(\operatorname{flatMap}(ma,\operatorname{of})=ma\).
3. **Associativity:** \(\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)=\operatorname{flatMap}(ma,x\mapsto\operatorname{flatMap}(f(x),g))\).

JavaScript arrays provide `flatMap`; choosing `of(a) = [a]`:

~~~ts
const ofArray = <T>(value: T): T[] => [value];

const f = (n: number): number[] => [n, n + 1];
const g = (n: number): string[] => [String(n), String(n * 10)];

const leftIdentity = ofArray(2).flatMap(f); // [2, 3]
const direct = f(2);                        // [2, 3]

const ma = [1, 2];
const rightIdentity = ma.flatMap(ofArray);  // [1, 2]

const leftAssociate = ma.flatMap(f).flatMap(g);
const rightAssociate = ma.flatMap(
  n => f(n).flatMap(g)
);

console.log(leftIdentity); // [2, 3]
console.log(direct);       // [2, 3]
console.log(rightIdentity);// [1, 2]
console.log(leftAssociate);// ["1","10","2","20","2","20","3","30"]
console.log(rightAssociate);// Same sequence in matching order.
~~~

The example shows both groupings of `flatMap` yield the same output sequence when sequence-producing functions are pure. **Having `flatMap` is an interface cue**, while actually being a Monad requires checking the laws on the chosen domain and semantics. Do not assume every API returning `Promise`, `Result`, or `List` is automatically law-abiding across all implementations and effect types.

**Functor** emphasizes context-preserving mapping; **Monad** emphasizes chaining subsequent computations that depend on prior values. They describe different structures and laws, even when many libraries expose both `map` and `flatMap` on one API.

## 9. Testing Laws Differs from Checking Function Signatures

A type checker can confirm `combine` returns the right type; it cannot confirm associativity across all inputs. Testing therefore needs two layers: **business example tests** and **law tests**.

Example finite-sample test suite for the `bigint` addition Monoid:

~~~ts
function checkMonoidOnSamples<T>(
  m: Monoid<T>,
  samples: readonly T[],
  equal: (a: T, b: T) => boolean
): boolean {
  for (const a of samples) {
    if (!equal(m.combine(m.empty, a), a)) return false;
    if (!equal(m.combine(a, m.empty), a)) return false;

    for (const b of samples) {
      for (const c of samples) {
        const left = m.combine(m.combine(a, b), c);
        const right = m.combine(a, m.combine(b, c));
        if (!equal(left, right)) return false;
      }
    }
  }
  return true;
}

console.log(
  checkMonoidOnSamples(
    bigintAddition,
    [-10n, 0n, 1n, 7n, 100n],
    (a, b) => a === b
  )
); // true

console.log(
  checkMonoidOnSamples(
    misleadingAddition,
    [0n, 1n, 7n],
    (a, b) => a === b
  )
); // false
~~~

This is **sample testing**, not a mathematical proof for the entire `bigint` domain. *Property-based testing* can generate diverse data to search for counterexamples, yet even a large test suite still rests on contracts and reasoning about the value domain.

For `PaidStats`, two objects with different references yet identical fields should be considered equal by value:

~~~ts
const equalStats = (a: PaidStats, b: PaidStats): boolean =>
  a.count === b.count && a.totalVnd === b.totalVnd;

const sampleStats: PaidStats[] = [
  { count: 0n, totalVnd: 0n },
  { count: 1n, totalVnd: 5n },
  { count: 2n, totalVnd: 12n }
];

console.log(
  checkMonoidOnSamples(
    paidStatsMonoid,
    sampleStats,
    equalStats
  )
); // true
~~~

Comparing two `PaidStats` objects with `===` checks **reference identity**, not value-level laws. Defining the equivalence relation is an essential part of evaluating laws.

## 10. Situations That Look Right by API Yet Are Structurally Wrong

### 10.1. Computing Averages by "Merging Averages"

~~~ts
const combineAverage = (a: number, b: number): number =>
  (a + b) / 2;

console.log(combineAverage(combineAverage(2, 4), 10)); // 6.5
console.log(combineAverage(2, combineAverage(4, 10))); // 4.5
~~~

The two results differ because this operation is **not associative**. It is unsuitable as a Monoid aggregation operator on standalone average values. The solution is storing **sum and count**, combining componentwise via addition and dividing at the end, like `PaidStats` in section 6.

### 10.2. Using an Identity Element from the Wrong Domain

If a task finds `max` over negative integers and uses seed `0`, the list `[-8, -3]` returns `0`, even though `0` is not in the set and is not the true maximum. An optional type like `number | null` can represent the empty case, or an appropriate identity can be chosen after defining the **exact data domain**.

### 10.3. Implementation with Side Effects

~~~ts
let calls = 0;

const countingCombine: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => {
    calls++;
    return a + b;
  }
};
~~~

For **returned numeric values**, addition remains associative. Counting invocations, however, is an observable side effect. If regrouping or an optimization skips calls in another context, side-effect behavior can differ. Hence, a contract permitting algebraic transformations must state **purity and side-effect assumptions** clearly, or explicitly model effects.

### 10.4. Mutable Data Structures and Shared Seeds

~~~ts
const shared: string[] = [];

const unsafeArrayConcat: Monoid<string[]> = {
  empty: shared,
  combine: (a, b) => {
    a.push(...b);
    return a;
  }
};

const first = foldMap(["A"], x => [x], unsafeArrayConcat);
const second = foldMap([], x => [x], unsafeArrayConcat);

console.log(first);  // ["A"]
console.log(second); // ["A"] - affected by the previous call.
~~~

This behavior leaks mutation through the shared seed; `empty` is no longer a stable neutral value across invocations. Algebraic equations can break when observed through state or when two variables alias the same object. For lists, an immutably safe implementation can use `readonly T[]` and `[...a, ...b]`, or a *persistent data structure*.

## 11. When Designing a Library or Module, Where Should Laws Live?

A clean design can conceptually separate into three parts:

**Contract definition.** Document the laws via docs, naming, and type modeling. For example: `combine` must be associative and `empty` must be a two-sided identity under value equality.

**Domain-specific implementations.** Provide `bigintAddition`, `stringConcat`, `paidStatsMonoid` with clearly named semantics; document policies on `null`, errors, mutation, and data scale.

**Algorithms using the contract.** Write `foldMap` and batch aggregations against the laws rather than against internal storage details of each implementation. This allows swapping implementations without rewriting every algorithm, as long as the new implementation upholds the guarantees API users expect.

Not every project needs a generic `Monoid` interface. If there is only a single money-summing function, a pure `sumAmounts` function with documented empty-list behavior may be easier to maintain. Algebraic structures pay off clearly when **multiple computations genuinely share laws**, needing intentional grouping or generalization.

### Checklist for Evaluating a New API

1. **Define domain and equivalence relation:** which values are valid, and when are two results considered "equal"?
2. **List operations and laws:** which laws are mandatory, versus merely method names or expected behavior?
3. **Inspect the implementation:** do mutation, I/O, arithmetic error, empty cases, or errors alter meaning?
4. **Write counterexamples and law tests:** empty sets, single elements, multiple elements, boundary values, and different groupings.
5. **Apply only rewrites permitted by the laws:** associativity permits regrouping; commutativity is required for reordering; purity is required for substitutional reasoning.
6. **Measure actual cost:** algebraic laws do not imply a function already has optimal time or space complexity.

## 12. Applied Exercises

**Exercise 1 — Three layers.** A library has a function `merge(a, b)` concatenating two lists, a `ListMerger` class, and an array-backed implementation. Identify which part is the algebraic structure, which is the API, and which is the implementation. Do the laws need to change if switching from arrays to ropes?

**Exercise 2 — Find counterexamples.** Consider `combine(a, b) = a - b`, `empty = 0`. Prove with concrete values that the `Monoid<number>` interface is insufficient to make subtraction a Monoid.

**Exercise 3 — Lawful Functor.** A class `Box<T>` has a `map` method that always returns `Box(f(value))` without mutating its input. State the two laws to test. If `map(identity)` always adds `1` to numeric values, which law is violated?

**Exercise 4 — Batch report merging.** With `PaidStats` and `paidStatsMonoid`, compute statistics for two halves of `orders` and merge them via `combine`. Why must count and total match folding the entire list? What needs attention if the combining operation is ordered string concatenation?

**Exercise 5 — Monad.** Given `ofArray(a) = [a]` and `flatMap` on arrays, check left identity, right identity, and associativity with `f(n) = [n, n + 1]`. Is having a method named `flatMap` enough to make another structure a Monad?

**Exercise 6 — Laws and execution.** Can money addition using `number` be regrouped without discrepancy in all cases? If not, propose a better representation when exact integer currency sums are required, and distinguish mathematical requirements from performance requirements.

**Reference answers:** Exercise 1: list concatenation with associativity and empty identity is the structure; `merge`/`ListMerger` is the interface; array or rope is the implementation. Exercise 2: `(10-4)-2=4` yet `10-(4-2)=8`; also `a-0=a` yet `0-a` does not equal `a` in general. Exercise 3: identity and composition; adding `1` breaks the identity law. Exercise 4: componentwise addition is associative with an identity; string concatenation must preserve order. Exercise 5: all three Monad laws must be verified behaviorally; an API name is insufficient. Exercise 6: `number` has rounding; `bigint` for integer currency units is one choice when domain and integration allow.

---

**Takeaway:** **Algebraic structure is operations plus laws; API is how you invoke them and the contract; implementation is how execution runs.** TypeScript can check API shapes, yet cannot automatically prove Semigroup, Monoid, Functor, or Monad laws. To exploit grouping, refactoring, and reuse safely, define the data domain, equivalence relation, truly satisfied laws, and any side effects or rounding errors that could alter observable behavior.