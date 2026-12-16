# Laws as the Basis for Refactoring and Parallel Processing

In **Functional Programming**, one piece of code can be replaced by another when we prove that both express **the same computation** under well-defined conditions. The basis for this reasoning is **algebraic laws**: equations describing how operations combine, how identity values behave, and how transformations compose.

These laws are not merely of mathematical interest. They answer very practical design questions:

- Can a large dataset be split into parts, aggregated per part, and merged back into a final result?
- Can computations be regrouped, pipeline steps reordered, or two `map` passes fused into one?
- When can parts of a computation run concurrently while still producing the right result?
- Why can an optimization that is valid for integers fail for floating-point numbers?
- Why do callbacks that write logs, read the clock, or mutate shared variables break transformations that seem obvious?

This lesson belongs to the **Algebra and Laws** section of the **FUNCTIONAL_PROGRAMMING** module. The focus is on using purity, immutable data, higher-order functions, `fold`, and laws related to Functor/Monad to **reason before refactoring or parallelizing**. Examples use TypeScript; when discussing monetary amounts, we prefer `bigint` to illustrate exact integer addition.

## 1. Algebraic Laws Are Behavioral Contracts

A law has the form:

\[
\text{expression}_1 \equiv \text{expression}_2
\]

The symbol `≡` here means **equivalent with respect to what the program is allowed to observe**. In a pure-function model with deterministic inputs, we normally only need to inspect the **result value**. In real programs, however, observables also include errors, mutated state, log order, API call counts, and whether the computation terminates.

For example, with mathematical integer addition:

\[
(a+b)+c = a+(b+c)
\]

We can **regroup** without changing the sum. Conversely:

\[
(a-b)-c \ne a-(b-c)
\]

for many values of `a`, `b`, `c`. Hence subtraction cannot be regrouped arbitrarily.

In software design, a law has three components:

1. **Set of values**: integers, strings, lists, statistics objects, or another data type.
2. **Operations**: `+`, string concatenation, merging statistics, function composition, `map`, `flatMap`.
3. **Applicability conditions**: valid inputs, pure functions, no numeric overflow, no hidden dependencies, and well-defined result ordering requirements.

Code that "looks algebraically right" is not guaranteed safe to refactor if applicability conditions are violated. **Laws are evidence permitting a transformation, not a license to ignore side effects or runtime characteristics.**

## 2. Three Commonly Confused Properties: Associativity, Identity, and Commutativity

Consider a binary operation:

\[
\oplus : M \times M \rightarrow M
\]

Here `M` is the input/output value set; the operation must be **closed** on this set, meaning combining two values in `M` always yields a value in `M`.

### 2.1. Associativity

An operation is associative if:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Meaning: **parentheses may be moved**, i.e., grouping of operations may change. For example:

~~~ts
const a = 10n;
const b = 20n;
const c = 30n;

console.assert((a + b) + c === a + (b + c));
console.assert(("a" + "b") + "c" === "a" + ("b" + "c"));
~~~

Strings are also associative under concatenation: `("a" + "b") + "c"` and `"a" + ("b" + "c")` both produce `"abc"`. However, this is only **grouping**; the order of elements remains `a`, `b`, `c`.

### 2.2. Identity Element

A value `e` is a two-sided identity of `⊕` if:

\[
e \oplus a = a = a \oplus e
\]

Examples:

- Integers with addition: `e = 0`.
- Integers with multiplication: `e = 1`.
- Strings with concatenation: `e = ""`.
- Lists with concatenation: `e = []`.
- Booleans with `AND`: `e = true`; with `OR`: `e = false`.

The identity is especially important when input data is **empty** or a parallel partition **has no elements**.

### 2.3. Commutativity

An operation is commutative if:

\[
a \oplus b = b \oplus a
\]

Meaning: **the positions of two operands may be swapped**. `bigint` addition is commutative; string concatenation is not:

~~~ts
console.assert(5n + 8n === 8n + 5n);
console.assert("F" + "P" !== "P" + "F");
~~~

This is the crucial distinction: **splitting into groups for parallel computation typically requires associativity; merging groups in arbitrary order additionally requires commutativity** (or a mechanism to restore the original order).

| Operation on an appropriate value set | Associative? | Identity | Commutative? |
| --- | --- | --- | --- |
| `bigint` addition | Yes | `0n` | Yes |
| `bigint` multiplication | Yes | `1n` | Yes |
| String concatenation | Yes | `""` | No |
| List concatenation | Yes | `[]` | No |
| Boolean `AND` | Yes | `true` | Yes |
| Boolean `OR` | Yes | `false` | Yes |
| Standard subtraction | No | No two-sided identity | No |

This table states laws **on the indicated value domains**, not claiming every computational representation shares these properties. For instance, JavaScript's `number` uses IEEE 754 floating-point and requires accounting for rounding error, analyzed later.

## 3. Semigroup and Monoid: Sufficient Structure to Merge Results

Two common concepts:

- **Semigroup**: a set `M` with a closed, **associative** operation `⊕`.
- **Monoid**: a semigroup with an additional **identity element** `e`.

Here, `⊕` need not be numeric addition. It can be set union, list concatenation, merging statistics, or composing transformations.

We describe a monoid with an interface:

~~~ts
type Monoid<M> = Readonly<{
  empty: M;
  combine: (left: M, right: M) => M;
}>;

const bigintAddition: Monoid<bigint> = {
  empty: 0n,
  combine: (left, right) => left + right,
};

const stringConcat: Monoid<string> = {
  empty: "",
  combine: (left, right) => left + right,
};
~~~

This is only a **program signature**; TypeScript does not automatically prove `combine` is associative or `empty` is an identity. An object matching type `Monoid<M>` can still violate the laws if the callback subtracts, mutates external state, or picks the wrong `empty` value.

Example folding an array with a monoid:

~~~ts
function foldMonoid<M>(
  values: readonly M[],
  monoid: Monoid<M>
): M {
  return values.reduce(
    (acc, value) => monoid.combine(acc, value),
    monoid.empty
  );
}

console.assert(
  foldMonoid([2n, 3n, 5n], bigintAddition) === 10n
);
console.assert(
  foldMonoid(["F", "P", "!"], stringConcat) === "FP!"
);
console.assert(foldMonoid([], bigintAddition) === 0n);
~~~

**Why is a monoid useful?** Because it supplies the exact two pieces needed to aggregate discrete data:

1. **How to merge two results** (`combine`).
2. **The result when there is no data** (`empty`).

With law-abiding operations, we can compute per part and merge back. Source data may be an array, tree, event stream, or batches spread across multiple machines.

## 4. From Sequential Fold to Chunked Fold

Suppose we have a validated list of order amounts, each a non-negative number of cents:

~~~ts
const amounts: readonly bigint[] = [
  125n, 240n, 315n, 620n,
];

const sumBigints = (values: readonly bigint[]): bigint =>
  values.reduce((total, value) => total + value, 0n);

console.assert(sumBigints(amounts) === 1300n);
~~~

We can split the array into two parts:

~~~ts
const left = amounts.slice(0, 2);  // [125n, 240n]
const right = amounts.slice(2);    // [315n, 620n]

const leftTotal = sumBigints(left);   // 365n
const rightTotal = sumBigints(right); // 935n

console.assert(leftTotal + rightTotal === 1300n);
~~~

By associativity and identity of `bigint` addition:

\[
\operatorname{sum}(xs \mathbin{+\!\!+} ys)
= \operatorname{sum}(xs) + \operatorname{sum}(ys)
\]

where `xs ++ ys` denotes **concatenating two lists**, and `+` on the right is summing totals. This is a **homomorphism**: the aggregation preserves the concatenation structure of the source data.

More generally, for list concatenation `++` and target monoid `(M, \oplus, e)`:

\[
\begin{aligned}
h([]) &= e\\
h(xs \mathbin{+\!\!+} ys) &= h(xs)\oplus h(ys)
\end{aligned}
\]

When these two laws hold, we can fold each chunk independently and combine chunk results. **When a chunk is empty, its result is `e`, so it does not alter the final total.**

### Generic Chunking

~~~ts
function chunkArray<A>(
  items: readonly A[],
  size: number
): readonly (readonly A[])[] {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError("Chunk size must be a positive integer");
  }

  const chunks: A[][] = [];
  for (let i = 0; i < items.length; i += size) {
    chunks.push(items.slice(i, i + size));
  }
  return chunks;
}

const chunks = chunkArray(amounts, 2);
const partials = chunks.map(sumBigints);
const combined = sumBigints(partials);

console.assert(combined === sumBigints(amounts));
console.assert(combined === 1300n);
~~~

This example only **partitions the work** into chunks; it does not yet run in parallel. Running concurrently or distributedly requires a separate execution scheduler. What matters is knowing **why chunking is valid**, rather than merely hoping the final total matches.

### Regrouping Differs from Reordering

String concatenation is also a monoid. We can merge in chunks if **chunk order is preserved**:

~~~ts
const pieces = ["A", "B", "C", "D"];

const sequential = pieces.join("");
const orderedChunks = ["A" + "B", "C" + "D"];

console.assert(orderedChunks.join("") === sequential); // "ABCD"
console.assert(orderedChunks.reverse().join("") !== sequential);
~~~

In this example, `reverse` mutates the local `orderedChunks` array to illustrate changing order. In real pure logic, avoid relying on shared mutation; `[...orderedChunks].reverse()` can be used to create a copy. String concatenation is **associative yet not commutative**, so chunks cannot be merged in arbitrary completion order.

## 5. `foldMap`: Turning Each Element into a Mergeable Value

In practice, input elements and aggregated results often have **different types**. An order contains an ID, status, and amount; what needs merging is only the amount of paid orders.

`foldMap` separates two steps:

1. `map` each element of type `A` into an intermediate result of type `M`.
2. `combine` those intermediate results using a monoid.

~~~ts
function foldMap<A, M>(
  items: readonly A[],
  toSummary: (item: A) => M,
  monoid: Monoid<M>
): M {
  return items.reduce(
    (acc, item) => monoid.combine(acc, toSummary(item)),
    monoid.empty
  );
}

type Order = Readonly<{
  id: string;
  paid: boolean;
  amountCents: bigint;
}>;

const orders: readonly Order[] = [
  { id: "A", paid: true, amountCents: 125n },
  { id: "B", paid: false, amountCents: 500n },
  { id: "C", paid: true, amountCents: 315n },
];

const paidTotal = foldMap(
  orders,
  (order) => order.paid ? order.amountCents : 0n,
  bigintAddition
);

console.assert(paidTotal === 440n);
~~~

Unpaid orders map to the **identity `0n`**, so they contribute nothing to the sum. This is a classic example of data-transformation thinking: choose the quantity to aggregate, then apply a law-abiding combining operation.

In real code, ensure `amountCents` has been validated and that refunds/fees follow business rules. The fold merely combines according to the supplied rules; it does not understand the business concept of "revenue" by itself.

### The Same Structure Merges Multiple Statistics

We can compute **total** and **count** in a single pass:

~~~ts
type Stats = Readonly<{
  sumCents: bigint;
  count: bigint;
}>;

const statsMonoid: Monoid<Stats> = {
  empty: { sumCents: 0n, count: 0n },
  combine: (a, b) => ({
    sumCents: a.sumCents + b.sumCents,
    count: a.count + b.count,
  }),
};

const allStats = foldMap(
  orders,
  (order): Stats => order.paid
    ? { sumCents: order.amountCents, count: 1n }
    : statsMonoid.empty,
  statsMonoid
);

console.assert(allStats.sumCents === 440n);
console.assert(allStats.count === 2n);
~~~

`Stats` forms a **product monoid**: both fields use `bigint` addition, so the merge rule for the whole object is also associative and has an identity.

Why not take the **average of each chunk and then average the averages**? Because chunks can have different sizes:

~~~text
Chunk A: [10, 20]       → average 15, has 2 elements
Chunk B: [100]          → average 100, has 1 element

Average of two averages: (15 + 100) / 2 = 57.5  (wrong)
Overall average: (10 + 20 + 100) / 3 = 43⅓
~~~

To compute an average accurately when splitting into chunks, **merge pairs `(sum, count)` first and divide only at the end**. To represent exact currency fractions, keep numerator `sumCents` and denominator `count` as `bigint`; convert to floating-point or formatted currency per rounding rules only at the display boundary.

This is a general lesson: to merge distributed results, find an **intermediate state with an associative law**; the final output itself does not necessarily have a valid merge rule.

## 6. Concurrency or Parallelism Grounded in Laws

With `foldMap` and a monoid, we can describe aggregation in three stages:

~~~mermaid
flowchart LR
    A["Source data"] --> B["Split into chunks"]
    B --> C1["Aggregate chunk 1"]
    B --> C2["Aggregate chunk 2"]
    B --> C3["Aggregate chunk 3"]
    C1 --> D["Merge results"]
    C2 --> D
    C3 --> D
    D --> E["Final result"]
~~~

An asynchronous orchestration illustration can be written as:

~~~ts
async function aggregateChunks<A, M>(
  chunks: readonly (readonly A[])[],
  calculateChunk: (chunk: readonly A[]) => Promise<M>,
  monoid: Monoid<M>
): Promise<M> {
  const partials = await Promise.all(
    chunks.map((chunk) => calculateChunk(chunk))
  );
  return foldMonoid(partials, monoid);
}

// Illustrating tasks that can run concurrently:
const result = await aggregateChunks(
  chunkArray(amounts, 2),
  async (chunk) => sumBigints(chunk),
  bigintAddition
);

console.assert(result === 1300n);
~~~

`Promise.all` awaits the Promises returned by `calculateChunk`; chunk calls can **overlap in time** if they perform I/O or dispatch work to workers. However, `async (chunk) => sumBigints(chunk)` still runs synchronously on the calling JavaScript thread; **adding `async`/`Promise.all` alone does not parallelize CPU addition across multiple cores**. True CPU parallelism requires worker threads, Web Workers, separate processes, or a distributed compute system.

Semantically, splitting and merging still require these conditions:

- **No elements dropped or duplicated** during chunking.
- `calculateChunk` performs the same law-abiding aggregation on stable data.
- `combine` is associative and `empty` is the identity.
- If combining is non-commutative, **chunk results must be merged in the intended order**.
- Side effects, errors, cancellation, and retries must have explicit policies outside the pure computation layer.

`Promise.all` returns the `partials` array in **input Promise order**, even when tasks finish in a different order. Thus folding left-to-right can still preserve chunk order. If we updated a shared accumulator as soon as each task settled, merge order would depend on the scheduler and produce wrong results for string or list concatenation.

### Must Combining Always Be Commutative?

**No**, provided the system preserves the logical order of the data. With string concatenation, chunks `["AB", "CD"]` can be computed independently and merged into `"ABCD"`. For a system that yields chunk results in **arbitrary completion order**, one of two approaches is needed:

1. Use a commutative combining operation when the problem allows it.
2. Attach position/order identifiers to parts and sort into the right order before combining.

In both cases, **associativity** lets us freely change parentheses or use a balanced reduction tree. **Commutativity** is what allows reordering operands.

### Overhead of Chunking

Splitting into too many tiny chunks can increase allocation, serialization, worker startup, and result-merging overhead. Some problems only benefit when datasets are large enough or per-element work is heavy enough. Algebraic laws **guarantee transformation meaning**, not automatic speedup; measure in practice to pick chunk sizes and worker counts.

## 7. Functor Laws: Basis for Fusing `map` Steps

A **Functor** provides a `map` operation transforming values inside a context while preserving the context's shape. Two familiar laws:

**Identity law:**

\[
\operatorname{map}(\operatorname{id}, fa) \equiv fa
\]

**Composition law:**

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv \operatorname{map}(g\circ f,fa)
\]

For standard JavaScript arrays, we can see:

~~~ts
const xs = [1, 2, 3];
const f = (n: number): number => n + 2;
const g = (n: number): number => n * 5;

const twoMaps = xs.map(f).map(g);
const oneMap = xs.map((n) => g(f(n)));

console.assert(
  JSON.stringify(twoMaps) === JSON.stringify(oneMap)
);
console.assert(
  JSON.stringify(xs.map((n) => n)) === JSON.stringify(xs)
);
~~~

The composition law allows replacing **two passes and an intermediate array** with a single `map` pass over `g(f(x))`. On ordinary arrays, element results match when `f` and `g` are pure, deterministic, and total over all relevant elements.

**Important precondition:** Functor laws govern **the structural values**, not `===` reference identity of allocated arrays. JavaScript also has sparse arrays, getters, Proxies, throwing callbacks, and arrays mutated during iteration; do not apply this optimization unconditionally to arbitrary array objects.

### Counterexample When Callbacks Have Side Effects

~~~ts
const eventsSeparate: string[] = [];
const a = [1, 2].map((n) => {
  eventsSeparate.push("f" + n);
  return n + 1;
}).map((n) => {
  eventsSeparate.push("g" + n);
  return n * 2;
});

const eventsFused: string[] = [];
const b = [1, 2].map((n) => {
  eventsFused.push("f" + n);
  const intermediate = n + 1;
  eventsFused.push("g" + intermediate);
  return intermediate * 2;
});

console.assert(JSON.stringify(a) === JSON.stringify(b));
console.assert(eventsSeparate.join(",") === "f1,f2,g2,g3");
console.assert(eventsFused.join(",") === "f1,g2,f2,g3");
~~~

Both results are `[4, 6]`, yet **the observable order of logs differs**. If callbacks access shared state or throw exceptions, the difference can directly alter final outcomes or business workflows.

Furthermore, with two functions that can throw, fusion can also change **which element fails first and when**, even without logging. Therefore, reasoning about observational equivalence generally requires **pure, total** functions over the processed data domain.

## 8. Filter and Composition Laws: Where Does Correctness Come From?

For pure predicates `p` and `q` on a standard array, we have:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
\equiv \operatorname{filter}(\lambda x.\,p(x)\land q(x),xs)
\]

TypeScript illustration:

~~~ts
const values = [1, 2, 3, 4, 5, 6];
const isEven = (n: number): boolean => n % 2 === 0;
const aboveTwo = (n: number): boolean => n > 2;

const separate = values.filter(isEven).filter(aboveTwo);
const fused = values.filter((n) => isEven(n) && aboveTwo(n));

console.assert(separate.join(",") === "4,6");
console.assert(fused.join(",") === "4,6");
~~~

This law can reduce passes and intermediate array allocations. However, `filter(isEven).filter(aboveTwo)` invokes `isEven` on **all elements** before `aboveTwo` begins; the fused version interleaves both callbacks for each qualifying element. If a predicate logs, reads external state, or throws, the two forms may not be equivalent.

Not every `map`/`filter` pair can swap places. For example:

~~~ts
const original = [1, 2, 3];

const output = original
  .map((n) => n * 2)
  .filter((n) => n > 2); // [4, 6]
~~~

To filter before doubling, one must **also transform the condition** from `2n > 2` to `n > 1` on the appropriate input domain. Moving `filter(n => n > 2)` directly before doubling produces a different result. Lawful refactoring requires proving **equivalence between two pipelines**, not guessing from method names.

## 9. Monad Laws and Why They Support Refactoring Step Chains

In contextual data types such as `Option` or `Result`, a processing step can return a **value inside a context** instead of a plain value. `flatMap` (also called `bind`) connects such steps—for example, a step returning `Result<B>` given `A`.

Three fundamental laws are commonly used for reasoning:

**Left identity**

\[
\operatorname{flatMap}(\operatorname{of}(a),f) \equiv f(a)
\]

**Right identity**

\[
\operatorname{flatMap}(m,\operatorname{of}) \equiv m
\]

**Associativity**

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\equiv
\operatorname{flatMap}(m,\lambda x.\operatorname{flatMap}(f(x),g))
\]

In these expressions, `of` lifts a value into the context, while `f` and `g` are functions returning the **same kind of context**. Associativity says we can **regroup dependent steps** while preserving program meaning in the model under consideration.

Example using a discriminated-union `Result`:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ofResult = <A>(value: A): Result<A> =>
  ({ ok: true, value });

function flatMapResult<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  return result.ok ? next(result.value) : result;
}

const parsePositive = (value: number): Result<number> =>
  Number.isSafeInteger(value) && value > 0
    ? ofResult(value)
    : { ok: false, error: "Positive integer required" };

const double = (value: number): Result<number> =>
  ofResult(value * 2);

const left = flatMapResult(
  flatMapResult(ofResult(3), parsePositive),
  double
);

const right = flatMapResult(
  ofResult(3),
  (value) => flatMapResult(parsePositive(value), double)
);

console.assert(JSON.stringify(left) === JSON.stringify(right));
~~~

In this example, each pure step returns a `Result`, and errors propagate without running later steps. Changing the parenthesization of the `flatMap` chain does not change the result. When a library provides `map`/`flatMap` that **violates these laws**, users lose predictable refactoring guarantees.

The Monad laws do not mean "every callback can run in parallel." `flatMap` typically models **dependence** of the next step on the previous step's value, so dependent steps cannot be arbitrarily reordered or executed concurrently. To run **independent** tasks in parallel, one needs an interface and laws tailored to combining independent computations, along with explicit policies for effects and errors.

## 10. Function Composition Is a Monoid, Yet Order Still Matters

Given pure functions from `A` to `A`:

\[
f:A\to A,\qquad g:A\to A,\qquad h:A\to A
\]

**Composition** is associative:

\[
(f\circ g)\circ h = f\circ(g\circ h)
\]

The identity function `id(x)=x` is the identity element:

\[
f\circ id = id\circ f = f
\]

Example:

~~~ts
type Endo<A> = (value: A) => A;

function compose<A>(f: Endo<A>, g: Endo<A>): Endo<A> {
  return (value) => f(g(value));
}

const identity = <A>(value: A): A => value;
const plusTwo: Endo<number> = (n) => n + 2;
const timesThree: Endo<number> = (n) => n * 3;
const minusOne: Endo<number> = (n) => n - 1;

const leftGroup = compose(compose(plusTwo, timesThree), minusOne);
const rightGroup = compose(plusTwo, compose(timesThree, minusOne));

console.assert(leftGroup(5) === rightGroup(5));
console.assert(compose(identity, plusTwo)(5) === plusTwo(5));
console.assert(compose(plusTwo, identity)(5) === plusTwo(5));

// Reordering is a different matter:
console.assert(compose(plusTwo, timesThree)(5) === 17);
console.assert(compose(timesThree, plusTwo)(5) === 21);
~~~

Function composition is **not commutative in general**. Associativity lets us group a pipeline into smaller functions while preserving execution order; it **does not** permit freely swapping business steps.

For pure, terminating functions, this is a powerful tool for modular organization. For I/O functions or callbacks reading external state, associativity of creating closures alone does not prove that rescheduling execution or optimizing effects is valid.

## 11. Cases That Break a "Mathematically Valid" Refactoring

### 11.1. Floating-Point Numbers Are Not Strictly Associative

JavaScript uses IEEE 754 binary floating-point numbers for `number`. With values of vastly different magnitudes, rounding can alter results under regrouping:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

const groupedLeft = (a + b) + c;
const groupedRight = a + (b + c);

console.assert(groupedLeft === 1);
console.assert(groupedRight === 0);
console.assert(groupedLeft !== groupedRight);
~~~

In mathematical real arithmetic, both groupings are equal. In machine arithmetic, `b+c` loses the `1` contribution due to representation spacing around `1e16`. Consequently, **a parallel `number[]` sum can differ in trailing digits from a sequential sum** when the reduction tree changes.

Options depending on the problem: use `bigint` for integers, use decimals with explicit rules for money, use compensated summation algorithms, or set an **approximate** comparison criterion if the business allows. Even when reducing error, never claim float addition becomes strictly associative.

### 11.2. Subtraction and Division Are Not Associative

~~~ts
console.assert((20 - 7) - 3 === 10);
console.assert(20 - (7 - 3) === 16);

console.assert((24 / 4) / 2 === 3);
console.assert(24 / (4 / 2) === 12);
~~~

Merging groups via subtraction or division is fundamentally wrong. For such problems, one can sometimes find an **alternative associative summary state**: e.g., sum and count for averages, or parameter pairs for composing linear transformations. Design an appropriate merge rather than forcing laws onto the original operator.

### 11.3. Callbacks Depending on Time, Randomness, or Shared State

~~~ts
let nextId = 0;

const createId = (): number => {
  nextId += 1;
  return nextId;
};

const ids = [1, 2, 3].map(() => createId());
// Output depends on call count and callback execution order.
~~~

If elements are processed across multiple workers, ID assignment via a shared counter can change or race. Rather than assuming `map` is pure, separate ID allocation from data transformation or use a distributed-safe ID generation strategy.

### 11.4. Merging Results in Completion Order

~~~ts
const labels = ["chunk-1", "chunk-2", "chunk-3"];

// Correct when source order must be preserved:
const expected = labels.join("|");

// Wrong if this order is merely worker completion order:
const finishedOrder = ["chunk-3", "chunk-1", "chunk-2"];

console.assert(expected !== finishedOrder.join("|"));
~~~

If merging an unordered set, set union works; if constructing a document, event history, or ordered request sequence, preserve the logical order of each chunk.

### 11.5. Exceptions, Lazy Evaluation, and Early Stopping

Replacing `xs.map(f).map(g)` with `xs.map(x => g(f(x)))` can change **which element fails first**, because the former runs all `f` calls before any `g` call, whereas the latter runs `f` and `g` per element. If a step throws, not all outputs are computed.

Similarly, converting an eager pipeline to a lazy iterator can cause callbacks to run only when data is consumed, or not at all if stopped early. For pure code, that can be an optimization. For callbacks recording transactions, sending notifications, or closing resources, that is a **behavioral change** requiring explicit design.

## 12. Testing Laws with Properties Instead of Just a Few Examples

Algebraic laws are typically stated for **all valid values**. Testing a few fixed cases only finds certain counterexamples without proving the law. Still, *property-based testing* is very effective at catching buggy `combine` implementations.

### 12.1. Three Basic Checks for a Monoid

~~~ts
function assertMonoidLaws<M>(
  monoid: Monoid<M>,
  samples: readonly M[],
  equal: (a: M, b: M) => boolean
): void {
  for (const a of samples) {
    console.assert(equal(monoid.combine(monoid.empty, a), a));
    console.assert(equal(monoid.combine(a, monoid.empty), a));

    for (const b of samples) {
      for (const c of samples) {
        const left = monoid.combine(monoid.combine(a, b), c);
        const right = monoid.combine(a, monoid.combine(b, c));
        console.assert(equal(left, right));
      }
    }
  }
}

assertMonoidLaws(
  bigintAddition,
  [0n, 1n, -3n, 100000000000n],
  (a, b) => a === b
);

assertMonoidLaws(
  stringConcat,
  ["", "A", "bc"],
  (a, b) => a === b
);
~~~

This snippet uses a small sample set and `equal` comparisons. In production systems, include boundary values, empty arrays, large numbers, Unicode data, and edge values permitted by the data domain.

### 12.2. Testing the Partition-Merge Law

For an aggregation function `h` and a combining operation `combine` with identity `empty`, we can test:

~~~ts
const source = [10n, 20n, 30n, 40n];

for (let cut = 0; cut <= source.length; cut += 1) {
  const first = source.slice(0, cut);
  const second = source.slice(cut);

  const whole = sumBigints(source);
  const byParts = sumBigints(first) + sumBigints(second);

  console.assert(whole === byParts);
}
~~~

The cases `cut=0` and `cut=source.length` are crucial because one chunk is empty. Aggregations with the wrong initial value often fail here.

A property-based testing library can generate many arrays and split points automatically, yet the author must still define the **valid data domain** and **equivalence relation under test**. For example, strict `===` cannot be used to claim floating-point addition is associative.

### 12.3. A Counterexample Must Prompt Reviewing the Contract

If three values `a,b,c` cause `combine(combine(a,b),c)` to differ from `combine(a,combine(b,c))`, do not "patch" it by deleting that test case. Examine:

- Is the operation genuinely associative on the **input domain**?
- Does the chosen data type introduce rounding error, overflow, or special values?
- Does `combine` mutate arguments or depend on external state?
- Must invalid inputs be excluded, or should a different result representation be chosen?

Testing laws is a tool for catching design flaws in a system's composability, not just checking function syntax.

## 13. Decision Workflow Before Refactoring or Parallelizing

When preparing to replace a sequential computation with a merging pipeline, follow this sequence:

1. **Describe the exact result**: is the output a sum, average, ordered list, grouped report, or unordered set of values?
2. **Identify source data and merge state**: which parts can be computed independently? Must both sum and count, position indices, or policy versions be retained?
3. **State the laws**: is the combining operation closed, associative, and equipped with an identity? Is it commutative? If not, in what order must results be merged?
4. **Check purity**: do callbacks perform I/O, read counters, randomness, the clock, or mutate shared objects?
5. **Consider errors and termination**: can transformations throw, skip steps, or run only partially when lazy? Can a chunk be retried safely?
6. **Verify with properties and edge cases**: empty chunks, single elements, multiple partitions, balanced/skewed groups, large numbers, or unusual data.
7. **Measure performance**: only adopt workers, chunking, or fusion when real gains outweigh chunking, allocation, serialization, and coordination costs.

Thus parallelization decisions have two layers: **law-based correctness** and **operational efficiency**. A transformation can be correct yet slower due to execution overhead; it can also benchmark faster yet be wrong by dropping order or effects.

## 14. Practice Exercises

### Exercise 1 — Distinguish Associativity and Commutativity

Consider these operations: `bigint` addition, string concatenation, array concatenation, integer subtraction, and Boolean `AND`. Identify which are associative, which have an identity element, and which are commutative. For each non-commutative one, construct a counterexample to reordering.

### Exercise 2 — Merge Revenue and Order Count by Chunks

Using the `orders` data from section 5 and `statsMonoid`, compute total amount and paid order count. Split the list into chunks of size `1`, `2`, and `10`. For every split, the result must have `sumCents = 440n` and `count = 2n`. Explain why an empty chunk does not alter the result.

### Exercise 3 — Mistake When Merging Averages

Given `[10, 20, 100]`, split into `[10, 20]` and `[100]`. Compare averaging the two chunk means with computing via `(sum, count)`. Write a suitable `Monoid<Stats>` and identify the law guaranteeing the right result regardless of how chunks are split.

### Exercise 4 — Refactoring `map` and `filter`

For pure functions `f(n)=n+1` and `g(n)=n*3`, rewrite `xs.map(f).map(g)` as a single `map` and test with an empty array too. Then add logging callbacks and explain the difference in invocation order between the two versions. Likewise, inspect fusing two `filter` passes with `&&`.

### Exercise 5 — A "Fake" Monoid

~~~ts
const broken: Monoid<number> = {
  empty: 0,
  combine: (a, b) => a - b,
};
~~~

Use `assertMonoidLaws` to find counterexamples. Separately determine whether **left identity**, **right identity**, and **associativity** hold. Propose a different combining operation if the real business goal is summation.

### Exercise 6 — Preserving Order When Merging Concurrent Results

Suppose three workers produce `"AB"`, `"CD"`, and `"EF"`, yet finish in order `3,1,2`. Describe how to merge so the output is always `"ABCDEF"`. Explain why **associativity** of string concatenation is insufficient if you concatenate in completion order.

### Exercise 7 — Floats and Precision Requirements

Use `a=1e16`, `b=-1e16`, and `c=1` to demonstrate that two groupings of `number` addition give different results. If a system stores money, propose an appropriate representation and rounding policy to compute sums and distributed statistics defensibly.

## Takeaways

**Algebraic laws are the foundation for changing computation structure while preserving meaning.** **Associativity** lets you change grouping; an **identity element** handles empty data; **commutativity** lets you reorder operands. Semigroup and Monoid package those rules into aggregation contracts; `foldMap` and homomorphism properties show when data can be split into chunks, processed independently, and merged.

Functor laws support fusing `map` passes, Monad laws support regrouping context-dependent steps, and function-composition laws keep pipelines cleanly structured. However, **floating-point rounding, exceptions, lazy evaluation, effect ordering, and shared state** can prevent an optimization from preserving observational equivalence. Before refactoring or parallelizing, state the data domain, combining laws, order that must be protected, and side-effect boundaries; then verify correctness and measure performance on real data.