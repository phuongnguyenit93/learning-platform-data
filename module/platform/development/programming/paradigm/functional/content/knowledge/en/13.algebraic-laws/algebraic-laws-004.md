# Monoid: Adding an Identity Element to Handle the Empty Case

Suppose we need to sum the amounts in a list. For `[10, 20, 30]`, the result is `60`. But if the list **has no elements**, what should the program return? For addition, the natural answer is `0`; for multiplication, `1`; for string concatenation, the empty string `""`. Those different values share the same algebraic role: an **identity element**.

In **functional programming**, a **Monoid** is a structure that combines values of the same type using an **associative** operation and a **two-sided identity element**. As a result, any collection—including an empty one—can be aggregated with a single unified rule. This is the foundation for understanding `fold`/`reduce`, data aggregation, composing transformations, and sometimes splitting work for parallel execution.

However, **we cannot pick an arbitrary "default value" and call it an identity element**. That value must satisfy specific laws with the combining operation in use. When an operation lacks an identity element in its original data domain, we can **extend the domain** by adding a new element; that is a central focus of this lesson.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Semigroup** and **Monoid**, and state the closure, associativity, and identity laws accurately.
2. Prove or refute whether a proposed value is an identity element for an operation.
3. Explain how to adjoin an identity element to a Semigroup and why doing so solves the empty case.
4. Write `Monoid<T>` and aggregate data using `reduce` and `foldMap` in TypeScript without mutating inputs.
5. Properly handle aggregations where picking an empty value is tricky, such as `min`, `max`, and arithmetic mean.
6. Recognize practical limits: floating-point numbers, element ordering, mutation, shared data scope, and conditions for safely partitioning data.

## 1. From Combining Operation to Semigroup

We start with a set of values `S` and a binary combining operation denoted `⊕`. This operation takes **two values in `S`** and returns **a value also in `S`**:

\[
\oplus : S \times S \longrightarrow S.
\]

This condition is called **closure**. For example, the sum of two integers is still an integer; concatenating two strings still produces a string. By contrast, a function taking two numbers and returning an object of another type is not a combining operation on the same set `S`.

If the operation also satisfies **associativity**:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\qquad \forall a,b,c\in S,
\]

then the pair `(S, ⊕)` forms a **Semigroup**. Practical significance: we can **regroup parentheses** when combining multiple values without changing the result, assuming equality is interpreted under the appropriate semantics.

Example on mathematical integers:

```text
(2 + 3) + 5 = 2 + (3 + 5) = 10
```

Integer addition is associative. Conversely, subtraction is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Because the two sides differ, subtraction does not form a Semigroup on the integers under subtraction itself. Likewise, `reduce` can take a repeated-subtraction callback, but that does not turn subtraction into a Monoid.

**Note on floating-point:** `number` in JavaScript is normally IEEE 754 binary64. `number` addition can **fail exact associativity** due to rounding, even though idealized real-number addition is associative. We will revisit this limitation when discussing aggregation correctness.

## 2. Monoid = Semigroup + Identity Element

A **Monoid** is a set `S` with an operation `⊕` satisfying two laws:

1. **Associativity:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
2. **Two-sided identity:** there exists `e ∈ S` such that `e ⊕ a = a` **and** `a ⊕ e = a` for all `a ∈ S`.

Written concisely:

\[
\boxed{\ (S,\oplus,e)\text{ is a Monoid}\ }
\]
\[
\begin{aligned}
(a\oplus b)\oplus c &= a\oplus(b\oplus c),\\
e\oplus a &= a,\\
a\oplus e &= a.
\end{aligned}
\]

It is also implicitly understood that `⊕` is **closed** on `S`. Both identity equations must hold; a value that is only a left identity, yet changes the result when placed on the right, **is not enough**.

A Monoid has a **unique** identity element for the chosen operation. If both `e` and `f` are identities, then:

```text
e ⊕ f = f    (because e is a left identity)
e ⊕ f = e    (because f is a right identity)
=> e = f
```

**The operation and data domain must be specified together.** `0` is the identity for **addition**, not for **multiplication**. The empty string is the identity for **string concatenation**, with no reason to be the identity for every other string operation.

| Domain and operation | Identity element | Why? |
| --- | --- | --- |
| Integers, addition `+` | `0` | `0 + a = a = a + 0` |
| Integers, multiplication `×` | `1` | `1 × a = a = a × 1` |
| Strings, concatenation `+` | `""` | Concatenating the empty string on either side leaves the string unchanged |
| Lists, list concatenation | `[]` | Concatenating the empty list on either side preserves contents |
| Booleans, OR | `false` | `false OR a = a` |
| Booleans, AND | `true` | `true AND a = a` |
| Sets, union `∪` | `∅` | `A ∪ ∅ = A = ∅ ∪ A` |

In this table, the laws are understood according to the **values and mathematical semantics** of sets, lists, Booleans, and integers. When implementing in JavaScript, distinguish equality by **contents** from equality by **object reference**.

### Identity Is Not Synonymous with "Smallest Value"

The identity for multiplication is `1`, even though `0` is smaller than `1`; the identity for AND is `true`, even though `false` is sometimes considered the default Boolean value. **The identity depends on the combining operation**, not on a language's "default value."

## 3. Why Is an Identity Element Needed to Fold an Empty Set?

With a Semigroup, we can merge a **non-empty** list:

```text
[a, b, c]
   ↓
(a ⊕ b) ⊕ c
```

When the list is empty, however, there is no element to start with. Given a Monoid with identity `e`, we can define a uniform fold:

```text
fold([],       ⊕, e) = e
fold([a],      ⊕, e) = e ⊕ a = a
fold([a,b],    ⊕, e) = (e ⊕ a) ⊕ b
fold([a,b,c],  ⊕, e) = ((e ⊕ a) ⊕ b) ⊕ c
```

The value `e` provides a **lawfully meaningful** result when there are no elements, while leaving results for other lists unaffected. This corresponds to the initial value in `Array.prototype.reduce`:

```ts
const values = [2, 3, 5];

const sum = values.reduce((acc, x) => acc + x, 0);
const product = values.reduce((acc, x) => acc * x, 1);

console.log(sum);     // 10
console.log(product); // 30

const empty: number[] = [];
console.log(empty.reduce((acc, x) => acc + x, 0)); // 0
console.log(empty.reduce((acc, x) => acc * x, 1)); // 1
```

If `initialValue` is omitted, `reduce` uses the first present element as the accumulator; on an empty array or sparse array with no elements, it throws a `TypeError`:

```ts
const empty: number[] = [];

// empty.reduce((acc, x) => acc + x);
// TypeError: Reduce of empty array with no initial value
```

A `reduce` API that always takes an initial value can handle empty arrays without branching at every call site. **However, not every `reduce` is a Monoid**: the callback may take an accumulator type different from the element type, depend on index, cause side effects, or use a non-associative operation. A Monoid is a stronger algebraic contract than a method call.

### Why Is `all([])` Usually `true`?

Consider checking "**all** elements satisfy a condition." We combine Boolean results using AND:

```ts
const allPassed = (checks: readonly boolean[]): boolean =>
  checks.reduce((acc, ok) => acc && ok, true);

allPassed([true, true, false]); // false
allPassed([]);                  // true
```

The identity for AND is `true`. For the empty set, no element violates the "all pass" condition. This is **vacuous truth** in logic, and is consistent with the Monoid definition.

Similarly, `any([])` under OR evaluates to `false` because no element satisfies the condition:

```ts
const anyPassed = (checks: readonly boolean[]): boolean =>
  checks.reduce((acc, ok) => acc || ok, false);
```

If business requirements demand that an empty checklist be **"invalid"** rather than `true`, model the "at least one check must exist" rule **separately** from AND; do not secretly change AND's identity to `false`.

## 4. Adjoining an Identity Element to a Semigroup

A Semigroup is associative yet **may lack an identity element within the domain under consideration**. For instance, the set of **non-empty strings** under concatenation forms a Semigroup: joining two non-empty strings stays non-empty and is associative. Yet the empty string `""` **does not belong to the set of non-empty strings**, so concatenation on this domain has no internal identity.

We can extend the domain to **all strings**, including `""`. Then:

```text
Original domain:  { "a", "b", "ab", "ba", ... }   (non-empty)
Combining op:     string concatenation

Extended domain:  { "", "a", "b", "ab", "ba", ... }
Added identity:   ""
```

Similarly, positive integers with addition are associative yet do not contain `0`. Extending to non-negative integers turns `0` into the identity.

### General Construction: Adjoining a `None` Value

For any Semigroup `(S, ⊕)`, we can construct a new domain `S'` containing **all original values plus one new element** `e` (ensuring `e` is distinct from every existing element), and define:

\[
\begin{aligned}
a \otimes b &= a\oplus b &&\text{when }a,b\in S,\\
e \otimes a &= a,\\
a \otimes e &= a,\\
e \otimes e &= e.
\end{aligned}
\]

The operation `⊗` preserves the original combination on existing values; the new element acts solely as an identity. Associativity is preserved because any case involving `e` reduces to a simpler case, while cases with only original elements are already associative.

In programming, we often represent the new element with a type variant such as `None`, or `null` if `null` is **not already a valid value** of the original domain. This "optional value" structure is commonly called `Option<T>` or `Maybe<T>`.

### Example: Computing `max` Without Guessing an Empty Value

Over finite real numbers alone, `max` is associative, yet **no finite number** is less than or equal to all finite numbers to serve as an identity. Using `0` as a seed is wrong when the data is all negative:

```ts
const temperatures = [-10, -5];

const wrong = temperatures.reduce((acc, x) => Math.max(acc, x), 0);
console.log(wrong); // 0 — not present in the data
```

We can adjoin a "no value yet" state and define a Monoid over the extended domain `number | null`, under the precondition that actual numbers are **finite** and not `NaN`:

```ts
type OptionalMax = number | null;

function combineMax(a: OptionalMax, b: OptionalMax): OptionalMax {
  if (a === null) return b;
  if (b === null) return a;
  return Math.max(a, b);
}

function maximum(values: readonly number[]): OptionalMax {
  return values.reduce<OptionalMax>(
    (acc, value) => combineMax(acc, value),
    null,
  );
}

console.log(maximum([-10, -5])); // -5
console.log(maximum([]));        // null: no elements
```

`null` is the identity because `combineMax(null, a) = a = combineMax(a, null)`. Numeric values are still compared using `max` as before. If a system must accept `NaN`, `null` as real data, or infinities, the domain and comparison rules must be modeled explicitly; this example cannot be applied verbatim.

Extending a domain **does not mean always adding the number `0`**. For `max`, one could mathematically extend with `−∞` as the identity, but in a business program, `null`/`None` usually expresses "no data" clearly and avoids confusing a sentinel with a value that could genuinely occur.

## 5. Modeling Monoid in TypeScript

A simple model represents a Monoid with an **identity value** and a **combining function**:

```ts
type Semigroup<T> = Readonly<{
  combine: (left: T, right: T) => T;
}>;

type Monoid<T> = Semigroup<T> & Readonly<{
  empty: T;
}>;

function foldMonoid<T>(
  values: readonly T[],
  monoid: Monoid<T>,
): T {
  return values.reduce(
    (acc, value) => monoid.combine(acc, value),
    monoid.empty,
  );
}
```

The name `empty` is the **identifier for the identity**, and does not literally have to look "empty." For example, the multiplicative Monoid has `empty = 1`, and Boolean AND has `empty = true`.

### 5.1. Integer Example Using `bigint`

In theoretical examples, integer addition is strictly associative. TypeScript/JavaScript provides `bigint`, enabling integer addition without `number`'s precision limits for large values:

```ts
const sumBigInt: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b,
};

const productBigInt: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a * b,
};

foldMonoid([2n, 3n, 5n], sumBigInt);     // 10n
foldMonoid([], sumBigInt);               // 0n
foldMonoid([2n, 3n, 5n], productBigInt); // 30n
foldMonoid([], productBigInt);           // 1n
```

`bigint` is an exact integer type for these operations within available runtime resources; it **cannot be mixed directly** with `number` in the same arithmetic expression. Examples using `bigint` syntax require a JavaScript/TypeScript target supporting `BigInt` (such as ES2020 or later).

### 5.2. Immutable String and Array Examples

```ts
const textMonoid: Monoid<string> = {
  empty: '',
  combine: (a, b) => a + b,
};

foldMonoid(['Hello', ', ', 'FP'], textMonoid); // 'Hello, FP'
foldMonoid([], textMonoid);                   // ''

function arrayMonoid<T>(): Monoid<readonly T[]> {
  return {
    empty: [],
    combine: (a, b) => [...a, ...b],
  };
}

foldMonoid([[1], [2, 3]], arrayMonoid<number>()); // [1, 2, 3]
foldMonoid([], arrayMonoid<number>());             // []
```

`combine` for arrays creates **a new array** each time without calling `push` on inputs or the seed. `readonly` is a type-check-time constraint, not a runtime freeze. When using an array or object as `empty`, never mutate that value and reuse the same object across subsequent calls.

**Laws on arrays speak about equality by contents**, not necessarily reference equality. For example, `[].concat([1])` yields an array with the same contents `[1]`, yet may be a distinct array object; `===` is not the right way to verify Monoid laws on arrays.

## 6. From `map` and `fold` to `foldMap`

Inputs and accumulated results do not always share the **same type**. For instance, inputs may be orders, while the result is total revenue. A common pattern in FP is:

1. **Transform each input element** into a value belonging to the target Monoid.
2. **Merge** all produced values using `combine` and identity `empty`.

This pattern is called **`foldMap`**:

```ts
function foldMap<A, B>(
  items: readonly A[],
  measure: (item: A) => B,
  monoid: Monoid<B>,
): B {
  return items.reduce(
    (acc, item) => monoid.combine(acc, measure(item)),
    monoid.empty,
  );
}

const lengths = ['hi', 'monoid', 'fp'];
const totalLength = foldMap(
  lengths,
  (word) => BigInt(word.length),
  sumBigInt,
);

console.log(totalLength); // 10n
```

`measure` converts an element of type `A` into a quantity of type `B`; `Monoid<B>` specifies how to merge those quantities. Empty collections still yield `empty`; the program never needs to know what a "first element" is.

Connection to broader concepts: `map` captures the mapping idea in **Functor**; chaining contextual computations such as `Option`/`Result` is sometimes described by **Monad**. Yet `foldMap` here needs only a mapping function and a target Monoid, **without needing a Monad implementation**.

### Why Isn't Every `reduce` a `foldMap`?

`reduce` can accept an arbitrary callback, even one that mutates a shared object, depends on array indices, or subtracts. `foldMap`, on the other hand, relies on a **law-abiding combining operation**. Thanks to the laws, we can reason about the empty case, chunking, and parenthesization without depending on loop details.

## 7. Practical Example: Aggregating Revenue and Order Counts

Suppose inputs have been validated at the system boundary: each sales line has a quantity and a price in the currency's smallest unit, using **safe integers** that do not overflow during addition or multiplication. We want to return **line count**, **total revenue**, and **revenue by category** in a single pass.

```ts
type Category = 'book' | 'course';

type Sale = Readonly<{
  category: Category;
  unitCents: number;
  quantity: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  totalCents: number;
  byCategory: Readonly<Record<Category, number>>;
}>;

const summaryMonoid: Monoid<Summary> = {
  empty: {
    lineCount: 0,
    totalCents: 0,
    byCategory: { book: 0, course: 0 },
  },
  combine: (a, b) => ({
    lineCount: a.lineCount + b.lineCount,
    totalCents: a.totalCents + b.totalCents,
    byCategory: {
      book: a.byCategory.book + b.byCategory.book,
      course: a.byCategory.course + b.byCategory.course,
    },
  }),
};

const sales: readonly Sale[] = [
  { category: 'book', unitCents: 800, quantity: 2 },
  { category: 'course', unitCents: 500, quantity: 1 },
  { category: 'book', unitCents: 300, quantity: 3 },
];

function summarizeSales(items: readonly Sale[]): Summary {
  return foldMap(
    items,
    (item): Summary => {
      const amount = item.unitCents * item.quantity;
      return {
        lineCount: 1,
        totalCents: amount,
        byCategory: {
          book: item.category === 'book' ? amount : 0,
          course: item.category === 'course' ? amount : 0,
        },
      };
    },
    summaryMonoid,
  );
}

console.log(summarizeSales(sales));
// {
//   lineCount: 3,
//   totalCents: 3000,
//   byCategory: { book: 2500, course: 500 }
// }

console.log(summarizeSales([]));
// {
//   lineCount: 0,
//   totalCents: 0,
//   byCategory: { book: 0, course: 0 }
// }
```

We are combining three simple Monoids: **counting by addition**, **revenue by addition**, and **two per-category sums by addition**. The Cartesian product of Monoids combines into a Monoid for `Summary` records by combining each field pairwise.

`combine` returns a new object without mutating `a` or `b`. If `byCategory` is later replaced by a Map with many keys, one should weigh the cost of copying the Map at every step or use a persistent data structure with structural sharing. Monoid specifies the **combining laws**, not a single memory-allocation strategy.

## 8. Computing Averages: Picking `0` Does Not Solve the Empty Set

Computing the arithmetic mean shows the difference between a **combining operation** and a **post-aggregation transformation**.

Trying to merge "average of group A" with "average of group B" by averaging the two averages is usually **wrong** when groups have different sizes:

```text
Group A: [10]             average = 10
Group B: [20, 30, 40]     average = 30

(10 + 30) / 2 = 20        // WRONG for combined data
(10 + 20 + 30 + 40) / 4 = 25  // RIGHT
```

Instead of merging averages directly, merge **pairs `(sum, count)`**. Such pairs have componentwise addition with identity `(0, 0)`; only after completion do we take the ratio:

```ts
type Stats = Readonly<{ sum: number; count: number }>;

const statsMonoid: Monoid<Stats> = {
  empty: { sum: 0, count: 0 },
  combine: (a, b) => ({
    sum: a.sum + b.sum,
    count: a.count + b.count,
  }),
};

function average(values: readonly number[]): number | undefined {
  const stats = foldMap(
    values,
    (value): Stats => ({ sum: value, count: 1 }),
    statsMonoid,
  );

  return stats.count === 0 ? undefined : stats.sum / stats.count;
}

average([10, 20, 30, 40]); // 25
average([]);               // undefined
```

`statsMonoid` has identity `{sum: 0, count: 0}` and solves **aggregating** empty data. Yet **converting statistics into an average** still requires defining what happens when `count === 0`: here it returns `undefined`. One must not claim "the average of an empty set is 0" merely because the sum of an empty set is 0.

In examples using `number`, algebraic properties are understood in idealized arithmetic. Where high precision is required, pick an appropriate data type and summation/counting algorithm, and specify rounding rules.

## 9. Associativity Allows Merging Data Chunks

Suppose a list is split into two chunks `xs` and `ys`. For a law-abiding Monoid, we have:

\[
\operatorname{fold}(xs \mathbin{+\!\!+} ys)
= \operatorname{fold}(xs)\oplus\operatorname{fold}(ys),
\]

where `++` is list concatenation and `fold` uses the same `⊕` and `e`. For example, with integer addition:

```text
fold([2,3,5,7])                 = 17

fold([2,3]) = 5
fold([5,7]) = 12
combine(5,12)                   = 17
```

Each chunk can be aggregated independently and the results combined. When combining is expensive or data is large, this law is useful for chunked processing, multiple processes, and MapReduce architectures.

However, distinguish **associativity** from **commutativity**:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)  // associative
a ⊕ b = b ⊕ a             // commutative
```

A Monoid **need not be commutative**. String concatenation is an example:

```ts
foldMonoid(['ab', 'cd'], textMonoid); // 'abcd'
foldMonoid(['cd', 'ab'], textMonoid); // 'cdab'
```

Changing **parenthesization** is valid by associativity; changing **element order** is safe only with commutativity or a specific business justification. Where results depend on order, multi-chunk processing must merge chunk results **in their original order**.

### Practical Limits: `number` and Side Effects

In floating-point arithmetic, two parenthesizations can differ:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
```

Thus, when handling real `number` values, never assume addition is **bitwise associative**. Parallel aggregation results may differ by a few units of rounding compared to sequential execution. For money, use integers in the smallest currency unit within safe bounds, `bigint`, or an appropriate decimal type; for scientific data, use a stable summation strategy and accept a defined tolerance.

Likewise, a `combine` that **writes logs, mutates arguments, or reads mutable external variables** does not guarantee that chunking preserves observable behavior. Algebraic laws apply most cleanly to pure transformations and immutable data.

## 10. Test the Laws Rather Than Just a Few Results

A function that looks like `combine` does not necessarily form a Monoid. Beyond testing a few examples, one should test **the three algebraic laws** across many value triples (using property-based testing in real projects).

Example checking the `bigint` addition Monoid over a finite sample set:

```ts
function checkBigIntMonoidLaws(
  m: Monoid<bigint>,
  samples: readonly bigint[],
): boolean {
  for (const a of samples) {
    if (m.combine(m.empty, a) !== a) return false;
    if (m.combine(a, m.empty) !== a) return false;

    for (const b of samples) {
      for (const c of samples) {
        const left = m.combine(m.combine(a, b), c);
        const right = m.combine(a, m.combine(b, c));
        if (left !== right) return false;
      }
    }
  }

  return true;
}

checkBigIntMonoidLaws(sumBigInt, [-4n, 0n, 3n, 9n]); // true
```

This is only **sample testing**, not a mathematical proof for all values. For array/object Monoids, use an appropriate **structural value** comparison; `===` may report inequality even when contents match. Edge cases should also be checked: empty sets, identity elements, negative numbers, large data, and order-sensitive cases.

### Two Law-Violating Examples

**Wrong identity:**

```ts
const incorrectProduct = {
  empty: 0,
  combine: (a: number, b: number) => a * b,
};

incorrectProduct.combine(incorrectProduct.empty, 5); // 0, not 5
```

**Wrong associativity:**

```ts
const incorrectDifference = {
  empty: 0,
  combine: (a: number, b: number) => a - b,
};

(10 - 3) - 2; // 5
10 - (3 - 2); // 9
```

Subtraction with `0` also fails the left identity law because `0 - a ≠ a` in general. There is no way to "fix" a subtraction callback into a Monoid solely by changing the seed while keeping subtraction and the integer domain.

## 11. Mutation, Immutability, and Shared Identity Elements

Monoid laws describe **values**, whereas programs can represent values using mutable objects. This creates a risk when sharing an `empty` object:

```ts
const sharedEmpty: number[] = [];

function collectBad(items: readonly number[]): number[] {
  return items.reduce((acc, item) => {
    acc.push(item);
    return acc;
  }, sharedEmpty);
}

collectBad([1]); // sharedEmpty = [1]
collectBad([2]); // sharedEmpty = [1, 2] — affected by the previous call
```

Even though `sharedEmpty` is declared with `const`, array elements can still mutate. With mutable data, simple ways to avoid unintended sharing are:

- Use a `combine` that does not mutate `left`, `right`, or `empty`, returning a new value; **or**
- Use a mutable accumulator **created fresh inside each call**, keeping all mutation strictly local and returning the result without exposing intermediate state.

Local accumulator example:

```ts
function collectLocally(items: readonly number[]): number[] {
  const result: number[] = [];
  for (const item of items) result.push(item);
  return result;
}

collectLocally([1]); // [1]
collectLocally([2]); // [2], independent of the previous call
```

Mutating a private, unshared container can be an efficient implementation while giving the function **pure behavior at its observable boundary**. Yet the callback `acc.push(item)` itself mutates. If a `Monoid<T>` is passed to a library that splits chunks, reuses seeds, stores snapshots, or aggregates in parallel, **do not automatically use a mutating combine** without an explicit ownership contract.

With an immutable type:

```ts
const concatReadonly: Monoid<readonly number[]> = {
  empty: [],
  combine: (left, right) => [...left, ...right],
};
```

This combining operation leaves input arrays untouched. On the other hand, repeatedly copying a growing result array can incur **O(n²)** cost in total copied elements during a fold like `[...acc, item]`. For large data, consider persistent data structures with structural sharing, tree/rope concatenation, controlled allocation, or local mutable accumulation that freezes/seals the output.

## 12. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "A Monoid is any operation with `reduce`." | `reduce` is an API; a Monoid requires **associativity, closure, and a two-sided identity**. |
| "Seed `0` works for every merge." | `0` is the identity for addition; multiplication uses `1`, AND uses `true`, string concatenation uses `""`. |
| "Empty collections must return `null`." | Only when we choose an extended domain where `null` serves as the identity; many operations have other natural identities. |
| "Having a Semigroup is enough for empty collections." | An identity element is needed to define the generic fold result for an empty collection. |
| "Associativity lets you reorder arbitrarily." | **Commutativity** is needed to swap element positions without changing the result. |
| "JavaScript `number` addition is strictly associative." | False due to machine floating-point rounding; check the domain and precision requirements. |
| "The identity element is the minimum/maximum value." | Identity is defined by the **combining operation**, not by an ordering on the domain. |
| "`Readonly` in TypeScript guarantees runtime immutability." | `Readonly` is primarily a type check and does not freeze objects at runtime. |
| "The average of an empty set is `0` because the empty sum is `0`." | Only sum and count have identities; mean requires dividing by count, so the zero-count case must be handled separately. |

## 13. Self-Practice

### Exercise 1 — Find the Identity

Identify the identity element, if any, for each of the following operations on the stated domain:

1. Multiplication on integers.
2. OR on Booleans.
3. Concatenation on **non-empty** strings.
4. `max` on **finite** real numbers.
5. Union on sets.

**Suggested answers:** (1) `1`; (2) `false`; (3) no identity **in the original domain**, can adjoin `""`; (4) no finite identity, can extend with a `None` state or `−∞`; (5) empty set `∅`.

### Exercise 2 — Check the Laws

Suppose a program declares a Monoid for integers using subtraction and seed `0`. Provide counterexamples for both the left identity law and the associativity law.

**Suggested answers:** for `a = 5`, `0 - 5 = -5 ≠ 5`; for `a = 10, b = 3, c = 2`, `(10 - 3) - 2 = 5` whereas `10 - (3 - 2) = 9`.

### Exercise 3 — Write a Boolean Monoid

Complete `allMonoid` and use it to handle an empty list:

```ts
const allMonoid: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b,
};

foldMonoid([true, false], allMonoid); // false
foldMonoid([], allMonoid);            // true
```

**Explanation:** `true` is the two-sided identity for AND; using `false` as the seed would force every folded result to `false`.

### Exercise 4 — Maximum on Empty Data

For a validated list of integers, why is using `0` as the seed for `max` wrong? Fix it using a type that can represent "no value."

**Suggested answers:** `max([-10, -5], 0) = 0` is wrong because `0` is not in the data and the true maximum is `-5`. Use `number | null` with `combineMax` as in section 4; the empty result is `null`.

### Exercise 5 — Merge Two Chunks in Order

Suppose `xs = ['A','B']` and `ys = ['C','D']`. Using the string-concatenation Monoid, compute `fold(xs ++ ys)` and compare with `combine(fold(xs), fold(ys))`. What happens if the two chunk results are swapped?

**Suggested answers:** `fold(xs ++ ys) = 'ABCD' = 'AB' + 'CD'`. Swapping the chunks gives `'CDAB'`. Concatenation is associative but **not commutative**.

### Exercise 6 — Meaningful Statistics on Empty Sets

Create a Monoid for `{sum: number, count: number}` via fieldwise addition, then use `foldMap` to compute the average. For input `[]`, what should be returned?

**Suggested answers:** The statistics Monoid has `empty = {sum: 0, count: 0}`. After merging, if `count === 0`, return `undefined`/`None` or report "insufficient data" per business rules; never divide by 0 or label the empty average as 0.

## 14. How to Recognize and Design a Valid Monoid

When you need to aggregate data, walk through these steps:

1. **Define domain `S` and what equality means.** Is this mathematical integers, machine floats, strings, lists, sets, or summary records?
2. **Choose a `combine` closed on the domain.** Does combining two values in `S` always return a valid value in `S`?
3. **Check associativity.** Does changing parenthesization preserve meaning? Are there arithmetic errors, execution-order dependencies, or side effects?
4. **Find a two-sided identity `empty`.** For all `a`, both `combine(empty, a)` and `combine(a, empty)` must be equivalent to `a`.
5. **If no identity exists yet, check whether the domain can be extended.** Adjoining `None` or an explicit new element is usually safer than picking an arbitrary sentinel number.
6. **Define the semantics of the empty result after aggregation.** An empty sum may be `0`, while an empty average still needs separate modeling.
7. **Keep merging easy to reason about.** Prefer pure callbacks and immutable data at boundaries; if mutation is needed for performance, control container ownership and sharing scope.

A Monoid is useful because it carries **laws**, not just a merging function and a seed value. Those laws explain why the same `fold` works for empty, single-element, and multi-element lists, and why intermediate results can be combined while preserving computational meaning.