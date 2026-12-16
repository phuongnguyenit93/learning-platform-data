# Homomorphisms and Structure Preservation Under Transformation

A data-transformation function can give the right result on each individual input yet **be incompatible with how inputs are combined**. This distinction is critical when splitting data into parts, optimizing pipelines, computing in parallel, or replacing a sequence of operations with an equivalent expression.

A **homomorphism** is a function that preserves the operations forming the structure under consideration. When source data has a combining operation and target data has a corresponding combining operation, a homomorphism lets us either **combine first then transform** or **transform each part then combine** while obtaining equivalent results as defined by the structure.

This lesson belongs to the **Algebra and Laws** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is reasoning at the language-model level: pure functions, immutable data, composition, folds, algebraic structures, and practical conditions for exploiting laws without changing program behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

- State precisely what **preserving the combining operation** and **preserving the identity element** mean in a monoid homomorphism.
- Distinguish a homomorphism from an arbitrary pure function, from associativity, and from commutativity.
- Prove examples such as **list length**, **sum**, **list mapping**, and **conditional counting** preserve concatenation.
- Construct `foldMap` from a mapping function and a combining operation satisfying appropriate laws.
- Explain why **average**, **taking a prefix**, **sorting then concatenating**, or boundary-dependent computations can fail to be homomorphisms under naive merges.
- Use summary states to design partitionable aggregations and check limits regarding ordering, floating-point numbers, side effects, duplicate data, and errors.
- Distinguish **Functor/Monad** laws from homomorphism laws with respect to a specific combining operation.

## 2. Algebraic Structure: Data Paired with Operations

In ordinary programming, we often describe a value by its type: `number`, `string`, `User[]`. In algebraic reasoning, **a data type is not enough**: we must also specify which operation on that type is being studied.

Examples:

| Value set | Combining operation | Identity element |
| --- | --- | --- |
| Mathematical integers | Addition `+` | `0` |
| Mathematical integers | Multiplication `×` | `1` |
| Character strings | String concatenation `++` | Empty string |
| Lists of elements of type `T` | List concatenation `++` | Empty list |
| Sets | Set union `∪` | Empty set |
| Boolean values | Logical AND `∧` | `true` |
| Boolean values | Logical OR `∨` | `false` |

A binary operation `⊕` is **associative** when:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

A value `e` is a **two-sided identity element** when:

\[
e \oplus x = x = x \oplus e
\]

If the operation is **closed** on the value set, associative, and has a two-sided identity element, the triple `(M, ⊕, e)` forms a **monoid**.

This structure is especially useful for aggregation: each chunk of data can produce a value in `M`, and those values are combined using `⊕`. Homomorphisms apply not only to monoids; groups, rings, vector spaces, and many other structures also have maps preserving their respective operations. This lesson uses **monoids** because they directly relate to `fold` and data in functional programming.

**Note on machine numbers:** Mathematical addition examples assume exact integers. With JavaScript `number`, overflowing the safe-integer range and floating-point rounding can break equations on arbitrary inputs. When exact integer addition examples are needed in TypeScript, this lesson uses `bigint`.

## 3. Definition of a Monoid Homomorphism

Given two monoids:

\[
(M, \oplus, e_M)
\qquad\text{and}\qquad
(N, \otimes, e_N)
\]

A function `h: M → N` is a **monoid homomorphism** when it satisfies **both**:

\[
\boxed{h(e_M) = e_N}
\]

and, for all `a, b ∈ M`:

\[
\boxed{h(a \oplus b) = h(a) \otimes h(b)}
\]

The second law states that two paths produce equal results:

1. Combine the source data with `⊕`, then apply `h`.
2. Apply `h` to each part, then combine the results with `⊗`.

```mermaid
flowchart TB
  A["Two source values a, b"] --> B["Combine source a ⊕ b"]
  A --> C["Transform separately h(a), h(b)"]
  B --> D["Transform h(a ⊕ b)"]
  C --> E["Combine target h(a) ⊗ h(b)"]
  D --> F["Equivalent results"]
  E --> F
```

Put concisely:

> **A homomorphism preserves structure, without requiring the representation to stay the same.** Data can change types, as long as how operations interact with the mapping obeys the laws.

For example, **list concatenation** on the source and **numeric addition** on the target are completely different. We can still have a homomorphism mapping list concatenation to addition if it preserves the two laws above.

### Not Every Pure Function Is a Homomorphism

For instance, `square(x) = x²` is a pure function on integers, yet it does **not** preserve addition:

\[
\operatorname{square}(2+3)=25
\]

whereas:

\[
\operatorname{square}(2)+\operatorname{square}(3)=4+9=13
\]

Because `25 ≠ 13`, squaring is **not** a homomorphism from the additive integer monoid to itself under addition.

A function can preserve **one** structure while failing to preserve **another**. Therefore, asking "is `h` a homomorphism?" is incomplete; one must ask **with respect to which source and target operations?**

## 4. Example 1: List Length Preserves Concatenation

Consider two monoids:

- Source: lists of values `T` with concatenation `++` and identity element `[]`.
- Target: non-negative integers with addition and identity element `0`.

Define `length` counting elements:

\[
\operatorname{length}([])=0
\]

\[
\operatorname{length}(xs ++ ys)
  = \operatorname{length}(xs)+\operatorname{length}(ys)
\]

The equation holds because the number of elements in two concatenated lists equals the sum of their individual element counts.

```ts
const first = ["Ha", "Linh"];
const second = ["Minh"];

const combinedFirst = first.concat(second).length;
const combinedAfter = first.length + second.length;

console.log(combinedFirst); // 3
console.log(combinedAfter); // 3
console.log([].length);     // 0
```

`length` turns a **list** structure into a **number** while preserving the relationship between concatenation and addition. It is a monoid homomorphism.

A practical application is counting records across multiple segments: counting each segment and adding the counts yields the same result as counting the concatenated list, provided data is partitioned cleanly once with no records added or lost.

### Character Count Is Not Always as Simple as List Length

In JavaScript, `string.length` counts **UTF-16 code units**, so adding lengths under string concatenation follows the code-unit structure. However, "user-perceived characters" (*grapheme clusters*) can depend on the boundary between two concatenated strings.

Hence, when claiming a "character count" function is a homomorphism, specify the exact **counting unit** and **concatenation rule**. A rule that holds for bytes or code units may fail for display grapheme clusters.

## 5. Example 2: List Sum and Conditional Filtering

For sequences of integers:

\[
\operatorname{sum}(xs++ys)
  =\operatorname{sum}(xs)+\operatorname{sum}(ys)
\]

and:

\[
\operatorname{sum}([])=0
\]

Therefore, `sum` is a homomorphism from **lists under concatenation** to **integers under addition**.

```ts
function sum(values: readonly bigint[]): bigint {
  return values.reduce((total, value) => total + value, 0n);
}

const a = [10n, 20n];
const b = [5n, 7n];

console.log(sum(a.concat(b))); // 42n
console.log(sum(a) + sum(b));   // 42n
console.log(sum([]));           // 0n
```

Monetary amounts in software can be stored as **integers in the smallest unit**, such as dong or cents, to avoid rounding error when adding binary floating-point decimals. `bigint` is one way to illustrate integer addition unconstrained by `Number.MAX_SAFE_INTEGER`; real applications also need currency policies, units, serialization, and system integration.

To sum only valid orders, each element can be **mapped to its contribution**:

```ts
type Order = Readonly<{
  id: string;
  paidVnd: bigint;
  confirmed: boolean;
}>;

function contribution(order: Order): bigint {
  return order.confirmed ? order.paidVnd : 0n;
}

function confirmedRevenue(orders: readonly Order[]): bigint {
  return orders.reduce(
    (total, order) => total + contribution(order),
    0n,
  );
}
```

Because each order contributes independently, the transformation from **order list** to **total confirmed revenue** still preserves list concatenation and addition. This is the basic form of `foldMap` discussed in the next section.

Distinguish carefully: `contribution` turns **one order** into a number. We have not called that function itself a homomorphism, because we have not defined an operation combining **two `Order` objects**. The homomorphism under study is `confirmedRevenue` on **lists of orders**.

## 6. `foldMap`: Building Homomorphisms from Mapping and Combining

Given a function `f: A → M` mapping elements into values of a monoid `(M, ⊕, e)`, define:

\[
\operatorname{foldMap}(f, [a_1,\dots,a_n])
  = e\oplus f(a_1)\oplus\dots\oplus f(a_n)
\]

When the combining operation on `M` is associative and `e` is the identity, `foldMap(f, \cdot)` is a homomorphism from **lists of `A` under concatenation** to **`M` under combining**:

\[
\operatorname{foldMap}(f, [])
  = e
\]

\[
\operatorname{foldMap}(f, xs++ys)
  =\operatorname{foldMap}(f,xs)\oplus
   \operatorname{foldMap}(f,ys)
\]

### Generic TypeScript Implementation

```ts
type Monoid<M> = Readonly<{
  empty: M;
  combine: (left: M, right: M) => M;
}>;

function foldMap<T, M>(
  values: readonly T[],
  toSummary: (value: T) => M,
  monoid: Monoid<M>,
): M {
  return values.reduce(
    (acc, value) => monoid.combine(acc, toSummary(value)),
    monoid.empty,
  );
}

const bigintSum: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b,
};

const words = ["pure", "fold", "map"];
const totalLength = foldMap(
  words,
  (word) => BigInt(word.length),
  bigintSum,
);

console.log(totalLength); // 11n
```

`foldMap` accepts any `toSummary` matching the types, yet to **reason as a pure homomorphism**, that function must yield stable results without side effects that alter behavior when partitioning or changing execution order.

**Note:** The `Monoid<M>` type definition only names the components. TypeScript **does not prove** `combine` is truly associative or `empty` is an identity. Laws are **semantic contracts** that implementers must uphold.

### Why Does the Law Hold?

It can be proved by structural induction on lists.

**Base case:** For `xs = []`:

\[
F([]++ys)=F(ys)=e\oplus F(ys)=F([])\oplus F(ys)
\]

**Inductive step:** Assume the law holds for `xs`. For a list with head element `a`:

\[
\begin{aligned}
F((a::xs)++ys)
&= f(a)\oplus F(xs++ys)\\
&= f(a)\oplus(F(xs)\oplus F(ys))\\
&= (f(a)\oplus F(xs))\oplus F(ys)\\
&= F(a::xs)\oplus F(ys).
\end{aligned}
\]

The re-parenthesization step uses **associativity** of `⊕`. The identity condition makes the empty-list case hold.

This is why `foldMap` is more than shorthand for `map` + `reduce`; it exposes the structure that enables **partitioned aggregation**.

## 7. Partitioning Data While Preserving Results

Suppose data is split into contiguous segments:

\[
xs = c_1 ++ c_2 ++ \dots ++ c_k
\]

From the homomorphism law:

\[
F(xs)=F(c_1)\oplus F(c_2)\oplus\dots\oplus F(c_k)
\]

We can compute each `F(c_i)` separately and merge them. Because the combining operation is associative, building a balanced reduction tree can reduce dependency depth.

```text
                 Source data
               [1, 2, 3, 4, 5, 6]
                /             \
            [1, 2, 3]       [4, 5, 6]
                |               |
              sum 6           sum 15
                 \             /
                       21
```

Example with `bigint`:

```ts
const sumBigInt = (xs: readonly bigint[]): bigint =>
  xs.reduce((acc, x) => acc + x, 0n);

const groups: readonly (readonly bigint[])[] = [
  [1n, 2n, 3n],
  [4n, 5n, 6n],
];

const partialSums = groups.map(sumBigInt); // [6n, 15n]
const combined = partialSums.reduce((a, b) => a + b, 0n);

console.log(combined); // 21n
```

**However, associativity alone does not suffice to reorder groups.** If the combining operation is not commutative, segment order must be preserved. For instance, string concatenation is associative yet:

```ts
const pieces = ["Learn ", "functional ", "programming"];
const ordered = pieces.reduce((a, b) => a + b, "");
const reordered = [pieces[2], pieces[0], pieces[1]]
  .reduce((a, b) => a + b, "");

console.log(ordered);   // "Learn functional programming"
console.log(reordered); // "programmingLearn functional "
```

A parallel system may finish groups in any order. If `⊕` is non-commutative, results **must not be merged in completion order** if original order is part of the meaning.

Additionally, correctness requires that groups **partition the input according to a well-defined rule**. Dropping a part or merging the same part twice cannot be fixed by homomorphism laws.

## 8. Example 3: `map` Preserves List Concatenation

For a pure function `f: A → B`, `map(f, xs)` produces a list of values `f(x)` in the exact order of `xs`.

Two laws:

\[
\operatorname{map}(f, [])=[]
\]

\[
\operatorname{map}(f, xs++ys)
=
\operatorname{map}(f, xs)++
\operatorname{map}(f, ys)
\]

Hence, with **list concatenation** on both sides, `map(f, \cdot)` is a monoid homomorphism from `List(A)` to `List(B)`.

```ts
const a = [1, 2];
const b = [3, 4];
const double = (n: number): number => n * 2;

const combinedFirst = a.concat(b).map(double);
const mappedFirst = a.map(double).concat(b.map(double));

console.log(combinedFirst); // [2, 4, 6, 8]
console.log(mappedFirst);   // [2, 4, 6, 8]
```

**Subtle point:** `double` does not need to be a homomorphism for any operation on **individual `number` elements**. The law above belongs to **list mapping** because each element is mapped independently and concatenation order is preserved.

At the same time, `map` also obeys the **Functor laws**:

\[
\operatorname{map}(id, xs)=xs
\]

\[
\operatorname{map}(g\circ f, xs)
=\operatorname{map}(g,\operatorname{map}(f,xs))
\]

The Functor laws preserve the **identity function and map composition**; the monoid homomorphism laws here preserve the **empty list and list concatenation**. They are **different laws**, even though both appear on list `map`.

### `flatMap` Remains Compatible with Concatenation

Suppose `f` returns **a list** for each element:

```ts
const expand = (n: number): number[] => [n, -n];

const a = [1, 2];
const b = [3];

const left = a.concat(b).flatMap(expand);
const right = a.flatMap(expand).concat(b.flatMap(expand));

console.log(left);  // [1, -1, 2, -2, 3, -3]
console.log(right); // [1, -1, 2, -2, 3, -3]
```

We have:

\[
\operatorname{flatMap}(f,xs++ys)
=
\operatorname{flatMap}(f,xs)++
\operatorname{flatMap}(f,ys)
\]

provided `f` is deterministic/stable and list results preserve order. When studying the **List Monad**, `flatMap` also has its own identity and associativity laws for `bind`. Do not conclude every Monad can merge under the same operation as lists; specify the exact structure and laws under study.

## 9. Example 4: All Elements / Exists an Element

Not every homomorphism maps a list to a number. For example, pick a pure predicate `p: A → boolean`.

The function answering "all elements satisfy `p`" corresponds to the Boolean **AND** monoid with identity `true`:

\[
\operatorname{all}_p([])=true
\]

\[
\operatorname{all}_p(xs++ys)
=\operatorname{all}_p(xs)\land\operatorname{all}_p(ys)
\]

Similarly, the function answering "an element exists satisfying `p`" corresponds to the Boolean **OR** monoid with identity `false`:

\[
\operatorname{any}_p([])=false
\]

\[
\operatorname{any}_p(xs++ys)
=\operatorname{any}_p(xs)\lor\operatorname{any}_p(ys)
\]

```ts
const isPositive = (n: number): boolean => n > 0;

const x = [1, 4];
const y = [7, -2];

const allCombined = x.concat(y).every(isPositive);
const allByParts = x.every(isPositive) && y.every(isPositive);

const anyCombined = x.concat(y).some(isPositive);
const anyByParts = x.some(isPositive) || y.some(isPositive);

console.log(allCombined === allByParts); // true
console.log(anyCombined === anyByParts); // true
console.log([].every(isPositive));       // true
console.log([].some(isPositive));        // false
```

These laws **hold for the Boolean return values** of a pure predicate. However, timing and number of predicate invocations can differ when splitting into groups or evaluating in parallel. If a predicate has side effects or can throw errors, changing execution strategy can alter observable behavior.

**Connection to laziness:** `every` and `some` can stop early, so they do not necessarily check every element. Being a homomorphism on results and using an evaluation strategy that avoids redundant work are two complementary aspects.

## 10. Averages Cannot Be Merged by Arbitrary Local Averages

The **arithmetic mean** of a non-empty sequence is generally not a homomorphism from lists under concatenation to numbers under a naive combining operation like "average of two averages."

Example:

- Group A = `[10, 20]` has mean `15`.
- Group B = `[30, 40, 50, 60]` has mean `45`.

Averaging the two local results:

\[
(15+45)/2 = 30
\]

whereas the mean of all six elements is:

\[
(10+20+30+40+50+60)/6=35
\]

The lost information is the **element count of each group**.

### Choosing the Right Target Structure

Instead of mapping each list to a **single average number**, map it to a pair:

\[
S(xs)=(\operatorname{sum}(xs),\operatorname{count}(xs))
\]

Define pair merging:

\[
(s_1,c_1)\otimes(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

with identity element:

\[
e=(0,0)
\]

When addition is exact, `S` preserves list concatenation:

\[
S(xs++ys)=S(xs)\otimes S(ys)
\]

Only after merging **all** states do we finalize the result:

\[
\operatorname{avg}(xs)=
\frac{S(xs).sum}{S(xs).count},
\qquad S(xs).count>0
\]

TypeScript example using small integers and dividing only at the end:

```ts
type Stats = Readonly<{
  sum: bigint;
  count: bigint;
}>;

const emptyStats: Stats = { sum: 0n, count: 0n };

function mergeStats(a: Stats, b: Stats): Stats {
  return {
    sum: a.sum + b.sum,
    count: a.count + b.count,
  };
}

function summarize(values: readonly bigint[]): Stats {
  return values.reduce(
    (acc, value) => mergeStats(acc, { sum: value, count: 1n }),
    emptyStats,
  );
}

const groups = [
  [10n, 20n],
  [30n, 40n, 50n, 60n],
];

const merged = groups.map(summarize).reduce(mergeStats, emptyStats);
// { sum: 210n, count: 6n }

const mean = merged.count === 0n
  ? null
  : Number(merged.sum) / Number(merged.count);

console.log(mean); // 35
```

Converting `bigint` to `number` in the final step can **lose precision if values are very large**. Here small numbers are used for illustration; production systems can keep results as fractions, use a decimal library, or define explicit rounding rules.

**Design principle:** When a desired final value lacks enough information to merge, find a **summary state** with an associative combining operation, and compute the final result only after merging.

## 11. When a Transformation Does Not Preserve the Chosen Structure

Many useful transformations are **not** homomorphisms for a specific pair of operations under consideration.

### 11.1. Taking a Prefix

Suppose `take2(xs)` returns at most the first two elements:

```ts
const a = [1, 2];
const b = [3];

const left = a.concat(b).slice(0, 2);       // [1, 2]
const right = a.slice(0, 2).concat(b.slice(0, 2));
// [1, 2, 3]
```

`take2(xs++ys)` **differs** from `take2(xs)++take2(ys)`. Taking a prefix does **not** preserve concatenation when target merging is plain concatenation.

However, if we pick a different target merge:

\[
a \otimes b = \operatorname{take2}(a++b)
\]

on the domain of lists of length at most two, with identity element `[]`, we can construct a mergeable **prefix summary**. Not being a homomorphism for one combining operation **does not mean** the problem can never be partitioned; the target structure may simply need adjustment.

### 11.2. Sorting Then Concatenating

```ts
const a = [3, 1];
const b = [2];

const left = a.concat(b).sort((x, y) => x - y);
// [1, 2, 3]

const right = a.slice().sort((x, y) => x - y)
  .concat(b.slice().sort((x, y) => x - y));
// [1, 3, 2]
```

`sort(xs++ys)` does not equal `sort(xs)++sort(ys)` in general. One can design a target combining operation that **merges two sorted lists** to obtain a suitable structure, provided comparisons, tie-breaking order, and validity conventions are well defined.

### 11.3. Transformations That Lose Boundary Context

Some computations depend on **boundaries between parts**: counting state transitions, recognizing patterns spanning two text blocks, or computing an order-sensitive hash. Aggregating independently while keeping only each group's final value can miss needed information.

For example, to count how many times a value changes between consecutive events, local state needs **group start**, **group end**, and **in-group transition count**. When merging two groups, check the left group's last element against the right group's first element to add any boundary transition.

What matters is finding a `mergeSummary` operation satisfying:

\[
\operatorname{summary}(xs++ys)
=
\operatorname{mergeSummary}(
\operatorname{summary}(xs),
\operatorname{summary}(ys))
\]

If this law holds for **all** valid `xs, ys` with an appropriate empty state, we have built a new homomorphism, even though the naive direct function could not be merged.

## 12. Composing Homomorphisms

Suppose we have two monoid homomorphisms:

\[
h:M\rightarrow N
\qquad\text{and}\qquad
g:N\rightarrow P
\]

then their **composition** `g ∘ h` is also a homomorphism, provided the source, intermediate, and target structures match.

Indeed:

\[
\begin{aligned}
(g\circ h)(a\oplus b)
&=g(h(a\oplus b))\\
&=g(h(a)\otimes h(b))\\
&=g(h(a))\star g(h(b))\\
&=(g\circ h)(a)\star(g\circ h)(b).
\end{aligned}
\]

The identity element is also preserved:

\[
(g\circ h)(e_M)=g(h(e_M))=g(e_N)=e_P.
\]

### Example: Taking Length Then Checking Parity

Take `length: List(A) → \mathbb{N}`, preserving concatenation as addition. Next, map each non-negative integer to its **remainder modulo 2**:

\[
parity(n)=n\bmod 2
\]

`parity` preserves addition as addition modulo 2:

\[
parity(a+b)
=
(parity(a)+parity(b))\bmod 2.
\]

Therefore, `parity(length(xs))` preserves list concatenation as addition modulo 2:

```ts
const parity = (length: number): 0 | 1 =>
  (length % 2) as 0 | 1;

const concatParity = <T>(items: readonly T[]): 0 | 1 =>
  parity(items.length);

const a = ["x", "y"];
const b = ["z"];

const combined = concatParity(a.concat(b)); // 1
const byParts = ((concatParity(a) + concatParity(b)) % 2);
// 1

console.log(combined === byParts); // true
```

The example uses practical array lengths within safe bounds; mathematically, the calculation is on natural numbers. **Composing homomorphisms** is a principle for designing multi-step pipelines that can be reasoned about via laws rather than solely by trial runs.

## 13. Commutativity, Idempotence, and Parallel Processing

Related laws must be kept clearly distinct:

| Property | Statement | Allows |
| --- | --- | --- |
| Associativity | `(a⊗b)⊗c=a⊗(b⊗c)` | Regrouping parentheses, building reduction trees |
| Commutativity | `a⊗b=b⊗a` | Reordering parts when merging |
| Idempotence | `a⊗a=a` | Merging the same value repeatedly without changing result |
| Homomorphism | `h(a⊕b)=h(a)⊗h(b)`, `h(e_M)=e_N` | Transforming before or after merging |

A homomorphism **does not require** its target merge to be commutative. For example, `map(f, xs)` preserves **list concatenation**, yet list concatenation is not commutative.

Nor does a homomorphism **require** its target merge to be idempotent. `sum(xs)` is a homomorphism, yet:

```ts
const firstPartial = 100n;
const secondPartial = 50n;

const expected = firstPartial + secondPartial; // 150n
const retriedTwice = firstPartial + firstPartial + secondPartial;
// 250n
```

If a distributed system resends a partial result after an error, addition does not automatically eliminate double counting. Group IDs, deduplication mechanisms, or result-acknowledgment rules per the event-processing contract are required. **Being a homomorphism does not imply safe duplicate handling.**

Conversely, set union `∪` is associative, commutative, and idempotent. Still, using a set to count orders drops duplicates under the chosen key—right or wrong depending on the business definition.

## 14. Floating-Point Error and Observable Behavior

A mathematical law must be applied over the **actual value domain and operations**.

### Machine Real Numbers Are Not Strictly Associative

JavaScript `number` uses IEEE 754 binary floating-point numbers. Addition can produce different results under regrouping:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c;  // 1
const right = a + (b + c); // 0

console.log(left === right); // false
```

Thus, a `number` summation function may preserve concatenation only **approximately** or under a fixed evaluation order, rather than preserving mathematical real addition **bitwise** when split into groups and merged differently.

Practical options include:

- Using integers in the smallest unit if data and bounds permit.
- Fixing merge order, rounding standards, and error thresholds.
- Using more stable summation algorithms or decimal types when the problem requires them.
- Not inferring associativity on `NaN`, infinities, and overflow cases without an explicit handling contract.

### Side Effects Break Behavioral Substitution

Consider the following counter:

```ts
let calls = 0;

function observableLength(xs: readonly string[]): number {
  calls += 1;
  return xs.length;
}

const x = ["A"];
const y = ["B"];

calls = 0;
const oneCall = observableLength(x.concat(y));
console.log(oneCall, calls); // 2, 1

calls = 0;
const twoCalls = observableLength(x) + observableLength(y);
console.log(twoCalls, calls); // 2, 2
```

Both final values are `2`, yet the side-effect trace differs. If observed program behavior includes `calls`, the two computations are **not behaviorally equivalent**.

Similar issues arise with logs, system clocks, random numbers, throwing exceptions, file I/O, network calls, or shared mutable objects. To use homomorphism laws as safe program transformations, keep mapping and merging **pure**, isolating I/O at boundaries with clear ordering.

## 15. Verifying Laws: Examples, Properties, and Proofs

The definition of a homomorphism requires the equation to hold for **all** inputs in the stated domain. Testing a few examples is helpful yet is not a general proof.

### Three Basic Checks

For a monoid homomorphism `h`:

1. **Preserve identity:** `h(e_M) = e_N`.
2. **Preserve combining:** `h(a⊕b)=h(a)⊗h(b)` across many input pairs.
3. **Closure and associativity of target merge:** `combine` never produces values outside the valid domain and is associative; `empty` is a two-sided identity.

Example with array length:

```ts
function lengthOf<T>(items: readonly T[]): number {
  return items.length;
}

const samples: readonly number[][] = [
  [],
  [1],
  [2, 3],
  [4, 5, 6],
];

for (const a of samples) {
  for (const b of samples) {
    if (lengthOf(a.concat(b)) !== lengthOf(a) + lengthOf(b)) {
      throw new Error("Violation of list-concatenation preservation law");
    }
  }
}

if (lengthOf([]) !== 0) {
  throw new Error("Violation of identity preservation law");
}
```

*Property-based testing* extends this approach by generating many input cases, including empty lists, large data, duplicates, negatives, anomalies, and arithmetic boundaries. In TypeScript, a test suite cannot by itself prove algebraic laws for all values; for strong assurance, combine **mathematical reasoning** with **runtime boundary testing**.

### Design Checklist Before Optimizing

When intending to partition a transformation, ask yourself:

1. **What is the source structure?** Lists with concatenation, sets with union, or trees with a specific join?
2. **What is the target value?** Number, string, summary pair, key-count Map, or another summary structure?
3. **What are the target merge and identity element?** Are they associative, closed, and properly neutral?
4. **Are merging and identity preserved?** Check with counterexamples, especially empty groups and boundaries.
5. **Does order matter?** If the target merge is non-commutative, the execution plan must preserve order.
6. **Does runtime behavior match?** Do floating-point numbers, exceptions, side effects, duplicate records, or resources invalidate the equality?
7. **How does cost change?** Creating intermediate states, copying data, or transmitting summaries can cost more than sequential processing on small data.

From there, you can decide between sequential fold, `foldMap`, tree reduction, or a distributed system with error and deduplication management.

## 16. Self-Practice Exercises

### Exercise 1 — Specify the Structures

A function `countUsers` takes a list of users and returns the length of the list. State the source structure, target structure, identity elements, and the two laws to check.

**Suggested answer:** Source `(List(User), ++, [])`, target `(\mathbb{N}, +, 0)`. Must satisfy `countUsers([])=0` and `countUsers(xs++ys)=countUsers(xs)+countUsers(ys)`.

### Exercise 2 — Squaring Counterexample

Is `square: \mathbb{Z} → \mathbb{Z}`, `square(x)=x²` a homomorphism of the additive integer monoid?

**Suggested answer:** No. For `a=2` and `b=3`, `square(2+3)=25` whereas `square(2)+square(3)=13`. One counterexample suffices to refute a universal law.

### Exercise 3 — Count of Confirmed Orders

There are two order groups `A` and `B`. Each group only needs the **count of confirmed orders**. Define an element mapper and a combining operation so they can be aggregated by parts.

**Suggested answer:** `f(order)=1` if confirmed, else `0`; target is integers with addition and identity `0`. Defining `F(xs)=sum(map(f,xs))` preserves list concatenation.

### Exercise 4 — Group Averages

Group A has sum `10` over `1` element; group B has sum `90` over `3` elements. Why shouldn't you take the average of the two group averages? Compute the right answer from summary states.

**Suggested answer:** Group A's average is `10`, group B's is `30`; averaging them equally gives `20`, whereas overall `sum=100`, `count=4` gives the true average `25`. Use pairs `(sum,count)` to merge.

### Exercise 5 — String Concatenation and Group Completion

Three groups yield `"ab"`, `"cd"`, `"ef"`. If the groups compute in parallel and finish in order 3, 1, 2, can the results be concatenated in completion order?

**Suggested answer:** No, if preserving original data order is required. String concatenation is associative yet not commutative. They must be merged as `"ab" ++ "cd" ++ "ef"` to produce `"abcdef"`.

### Exercise 6 — Distinguishing Functor Laws

Given `map(f, xs)`, write one Functor law and one monoid homomorphism law that list `map` satisfies.

**Suggested answer:** Functor: `map(id,xs)=xs` or `map(g∘f,xs)=map(g,map(f,xs))`. Homomorphism with concatenation: `map(f,xs++ys)=map(f,xs)++map(f,ys)` and `map(f,[])=[]`, under pure value-level observation.

### Exercise 7 — Re-sent Records

A revenue-aggregation system uses addition and receives the same partial result twice due to a retry. Does the homomorphism property guarantee the total will not be wrong?

**Suggested answer:** No. Addition is not idempotent; deduplication or an acknowledgment protocol is required. Homomorphism only concerns compatibility between input concatenation and target combining on well-defined data.

## 17. Takeaways

**A homomorphism preserves the operations of the chosen structures.** For two monoids, that means preserving the **identity element** and the **combining operation**. As a result, we can transform data before or after merging parts, and `foldMap` provides a way to construct aggregation homomorphisms from an element mapper and a valid combining operation.

In functional programming, the value of laws lies in **reasoning and substituting expressions** based on structure rather than guessing by intuition. To apply them to real software, distinguish mathematical laws from machine-number behavior, side effects, processing order, and retried records; sometimes we must **expand the summary state** to find a combining operation that preserves meaning. A transformation that is not a homomorphism under an initial merge can still be redesigned into a homomorphism on a more suitable structure.