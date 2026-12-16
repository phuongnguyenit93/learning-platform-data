# Closure, Associativity, Commutativity, and Idempotence of Operations

In **Functional Programming**, writing a pure function is only the first step. When chaining multiple transformations, using `fold/reduce`, processing data in batches, or computing in parallel, we also need to know **which laws our data-combining operations obey**. These laws belong to algebraic foundations: **closure**, **associativity**, **commutativity**, and **idempotence**.

For example, integer addition can be grouped in many ways and have its terms reordered without changing the mathematical result. String concatenation can be regrouped, yet changing the order alters the content. Set union has an additional property: combining a set with itself introduces no new elements. Distinguishing these properties accurately helps us choose data structures, avoid bugs during program optimization, and reason about side effects.

## Learning Objectives

After this lesson, you will be able to:

1. State the four properties in formal notation and identify the **underlying data set**.
2. Provide examples and counterexamples for each property rather than relying on intuition or function names.
3. Distinguish combining operations that are **associative**, **commutative**, **idempotent**, and the condition of having an **identity element**.
4. Apply these laws when designing `reduce`, state-merging operations, and batched jobs.
5. Recognize the limits of mathematical laws in real programs: floating-point numbers, data ordering, purity, and side effects.

## 1. First Specify the Operation and Value Domain

Suppose we have a set `S` and a binary operation `⊕`. We write:

\[
\oplus : S \times S \longrightarrow S.
\]

The expression `a ⊕ b` denotes combining two elements `a` and `b` according to a well-defined rule. In programming, this may be a function `combine(a, b)`.

Examples:

- With `S = \mathbb{Z}` (the set of integers), `⊕` can be addition.
- With `S` as the set of strings, `⊕` can be string concatenation.
- With `S` as the set of subsets of a base set `U`, `⊕` can be union `∪`.
- With `S` as the set of non-negative integers, `⊕` can be taking the larger value `max`.

**Properties are always tied to both the operation and the set `S`.** Saying "subtraction is closed" without specifying the domain is an uninformative statement. For instance, subtraction is closed on `\mathbb{Z}` but not closed on `\mathbb{N}_0 = \{0,1,2,\ldots\}`.

To avoid ambiguity, in this lesson we use `\mathbb{N}_0` for non-negative integers, `\mathbb{Z}` for integers, and `\mathcal{P}(U)` for the set of all subsets of `U`.

When saying two results are **equal**, we must also specify how they are compared. For mathematical integers, we compare numeric values. For sets, two sets are equal when they **contain the same elements**, regardless of listing order. For objects in a program, two objects may have different references yet represent the same business data.

## 2. Closure

An operation `⊕` satisfies **closure on `S`** when:

\[
\forall a,b \in S,\quad a \oplus b \in S.
\]

In other words: **taking two valid values from the same domain produces a result still in that domain**.

### 2.1. Examples and Counterexamples

| Domain `S` and operation | Closed? | Why? |
|---|---|---|
| `\mathbb{N}_0` with addition `+` | Yes | The sum of two non-negative integers is still a non-negative integer |
| `\mathbb{N}_0` with subtraction `-` | No | `2 - 5 = -3` does not belong to `\mathbb{N}_0` |
| `\mathbb{Z}` with subtraction `-` | Yes | The difference of two integers is still an integer |
| `\mathbb{Z}` with division `/` | No | `1 / 2` is not an integer; division by `0` is undefined |
| Strings with concatenation | Yes | Concatenating two strings still yields a string |
| `\mathcal{P}(U)` with union `∪` | Yes | The union of two subsets of `U` is still a subset of `U` |
| `\mathbb{N}_0` with `max` | Yes | The result is one of the two non-negative integers |

A common source of confusion is **changing the value domain while forgetting to recheck the laws**. Addition is closed on mathematical integers; however, in JavaScript's `number` type, calculations can overflow to `Infinity`, lose precision, or encounter `NaN`. If an application's "valid domain" is **safe integers**, then practical addition does not automatically guarantee closure on that domain: two safe input integers can sum beyond the bound.

### 2.2. Closure in Data Type Design

When writing a combining function, a clear type signature is often:

```ts
type Combine<T> = (left: T, right: T) => T;

const combineNames: Combine<string> = (left, right) =>
  left + right;
```

The signature `(T, T) => T` expresses the **intent of closure**: inputs and output share the same type. However, TypeScript type checking **does not prove every business constraint**. For example, "non-negative integer below a limit," "non-empty string," or "valid monetary amount" are constrained subdomains that plain `number` or `string` types do not fully capture.

To prove closure on such a subdomain, one must examine the **transition rules**, preconditions, and all edge cases. A function can return the right type `T` yet still produce an invalid value under business rules.

## 3. Associativity

An operation is **associative** when:

\[
\forall a,b,c \in S,\quad
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

Associativity allows **changing parenthesization to regroup operations**, while **the order of `a`, `b`, and `c` is preserved**.

### 3.1. Associative Examples

**Mathematical integer addition:**

\[
(2+3)+4 = 2+(3+4) = 9.
\]

**String concatenation:**

```text
("ab" + "cd") + "ef" = "abcdef"
"ab" + ("cd" + "ef") = "abcdef"
```

**Set union:**

\[
(A\cup B)\cup C = A\cup(B\cup C).
\]

**Function composition:** provided input/output types match, we also have:

\[
(f\circ g)\circ h = f\circ(g\circ h).
\]

This is why grouping pure functions within a pipeline generally does not change the meaning of composition, as long as the actual order of function application is unchanged.

### 3.2. Counterexample: Subtraction

\[
(10-5)-2 = 3,\qquad
10-(5-2) = 7.
\]

The two results differ. Therefore subtraction is **not associative**, even when the domain is `\mathbb{Z}` and subtraction is closed.

This shows that **closure does not imply associativity**. An operation can always yield values in the same domain yet produce different results when regrouped.

### 3.3. Consequences for Batching or Parallel Processing

Suppose data is ordered as `[a,b,c,d]`. If `⊕` is associative, mathematically:

```text
(((a ⊕ b) ⊕ c) ⊕ d)
          =
((a ⊕ b) ⊕ (c ⊕ d))
```

We can aggregate two **contiguous batches** and then combine their results while preserving element order. When batches are mixed or reordered, we must examine **commutativity** in the next section.

> **Floating-point limitation:** On mathematical real numbers, addition is associative. With JavaScript `number`, however, rounding can break exact associativity. For example, `(1e16 + -1e16) + 1` gives `1`, whereas `1e16 + (-1e16 + 1)` gives `0`. Thus changing grouping when summing floating-point numbers can alter the actual result. Do not assume `number` addition may be optimized as if it were addition on exact real numbers.

## 4. Commutativity

An operation is **commutative** when:

\[
\forall a,b \in S,\quad
a \oplus b = b \oplus a.
\]

Commutativity allows **swapping the positions of operands** without changing the result.

### 4.1. Examples

**Integer addition:**

\[
4+7 = 7+4.
\]

**Set union:**

\[
A\cup B = B\cup A.
\]

**Maximum value:**

\[
\max(a,b) = \max(b,a).
\]

**String concatenation is not commutative:**

```text
"functional" + "programming" = "functionalprogramming"
"programming" + "functional" = "programmingfunctional"
```

String concatenation is **associative** yet **not commutative**. Hence we can regroup parentheses when joining multiple strings, but cannot reverse the order of text segments. Function composition is also generally not commutative:

```ts
const double = (x: number): number => x * 2;
const plusOne = (x: number): number => x + 1;

const firstDouble = plusOne(double(3)); // 7
const firstPlusOne = double(plusOne(3)); // 8
```

### 4.2. Associativity and Commutativity Are Two Different Questions

| Property | What does it allow changing? | What does it not automatically allow? |
|---|---|---|
| **Associativity** | Parenthesization, grouping of elements | Swapping `a` and `b` |
| **Commutativity** | Order of two operands | Regrouping three operands if the operation is non-associative |

In parallel data processing, having **both associativity and commutativity** gives greater freedom to partition and order the combining of results. With associativity alone, combining batch results **must preserve the meaningful order** of the data.

## 5. Idempotence

A binary operation is **idempotent** when:

\[
\forall a \in S,\quad a \oplus a = a.
\]

In other words, **combining a value with itself neither increases nor alters the result**.

### 5.1. Idempotent Operations

**Set union:**

\[
A\cup A = A.
\]

**Set intersection:**

\[
A\cap A = A.
\]

**Maximum and minimum:**

\[
\max(a,a)=a,\qquad \min(a,a)=a.
\]

**Boolean logic:**

\[
p\lor p=p,\qquad p\land p=p.
\]

### 5.2. Non-Idempotent Operations

**Integer addition:**

\[
5+5 = 10 \ne 5.
\]

**String concatenation:**

```text
"ha" + "ha" = "haha" ≠ "ha"
```

**List concatenation** is also not idempotent because elements can appear twice:

```ts
const names = ["An", "Binh"];
const doubled = [...names, ...names];
// ["An", "Binh", "An", "Binh"]
```

If the business need is to store **unique values**, a set model with union fits better. If the need is to record every occurrence, list concatenation fits better; silently dropping duplicate records would lose information.

### 5.3. Distinguishing Idempotent Binary Operations from Idempotent Functions

Programming also uses the notion of an **idempotent unary function**:

\[
f(f(x)) = f(x).
\]

For example, string normalization:

```ts
function normalizeLabel(input: string): string {
  return input.trim().toLowerCase();
}

const once = normalizeLabel("  Functional  ");
const twice = normalizeLabel(once);
// once === twice === "functional"
```

For a binary operation, the formula is `a ⊕ a = a`. For a unary transformation, the formula is `f(f(x))=f(x)`. **The two definitions are close in spirit, but apply to different kinds of mathematical objects**.

In practice, the word "idempotent" is also used to describe a state-updating operation repeated multiple times where the **final target state does not change**. That does not mean the operation avoids producing extra logs, network requests, or observable side effects. When designing retries, one must specify clearly **which entity is required to remain unchanged**.

## 6. Summary Table of the Four Properties

The conclusions in the following table apply **on the exact domain `S` indicated**, with the operation and notion of equality as in mathematics.

| Domain and operation | Closure | Associativity | Commutativity | Idempotence |
|---|:---:|:---:|:---:|:---:|
| `\mathbb{Z}`, addition | Yes | Yes | Yes | No |
| `\mathbb{Z}`, subtraction | Yes | No | No | No |
| `\mathbb{N}_0`, subtraction | No | No | No | No |
| Strings, concatenation | Yes | Yes | No | No |
| `\mathcal{P}(U)`, set union | Yes | Yes | Yes | Yes |
| `\mathcal{P}(U)`, set intersection | Yes | Yes | Yes | Yes |
| `\mathbb{N}_0`, `max` | Yes | Yes | Yes | Yes |
| Boolean, `AND` | Yes | Yes | Yes | Yes |
| Boolean, `OR` | Yes | Yes | Yes | Yes |

Read the table **row by row**; do not infer properties from an operation's name. `max` on non-negative integers has all four properties; however, if a function in code reads external state or mutates input values, we cannot directly equate that computation with mathematical `max`.

## 7. Identity Element and Related Algebraic Structures

The four properties above often appear alongside an **identity element**. A value `e∈S` is a two-sided identity of `⊕` if:

\[
\forall a\in S,\quad e\oplus a = a = a\oplus e.
\]

Examples:

- Integer addition has identity element `0`.
- Integer multiplication has identity element `1`.
- String concatenation has identity element `""`.
- Set union has identity element `∅`.
- Intersection of subsets of a base set `U` has identity element `U`.
- `max` on **non-negative integers** has identity `0`; if arbitrary negative integers are allowed, `0` is no longer an identity for `max`.

From here arise several concepts frequently mentioned in functional programming:

| Structure | Core conditions | Example |
|---|---|---|
| **Semigroup** | Binary operation **closed and associative** on `S` | String concatenation |
| **Monoid** | Semigroup **with an identity element** | String concatenation with `""` |
| **Commutative monoid** | Monoid **plus commutativity** | Integer addition with `0` |
| **Band** | Semigroup **plus idempotence** | Merging sets via union |
| **Semilattice** | Operation that is **associative, commutative, and idempotent** | Set union, set intersection |

Not every monoid is commutative or idempotent. String concatenation is a **non-commutative monoid**, while integer addition is a **commutative monoid that is not idempotent**.

The link between `fold` and monoid is very practical: given an associative combining operation and an identity element, we have a natural way to fold a list, including an empty list. When the combining operation is also commutative or idempotent, we gain extra guarantees for certain kinds of reordering or duplicate handling.

## 8. Implementing Lawful Combining Operations in TypeScript

Suppose a learning platform stores **unique topic tags** for each course. We want to merge tags from multiple sources without adding duplicates. The appropriate model is a **set** rather than a list.

```ts
type Tag = "functional" | "typescript" | "math" | "testing";
type Tags = ReadonlySet<Tag>;

function unionTags(left: Tags, right: Tags): Tags {
  return new Set<Tag>([...left, ...right]);
}

const emptyTags: Tags = new Set<Tag>();

const first: Tags = new Set(["functional", "typescript"]);
const second: Tags = new Set(["math", "functional"]);

const merged = unionTags(first, second);
// Elements of merged:
// {"functional", "typescript", "math"}
```

In this example:

1. **Closure:** the union of two `Tags` values is still a valid set of tags.
2. **Associativity:** `unionTags(unionTags(a,b),c)` and `unionTags(a,unionTags(b,c))` have the same elements.
3. **Commutativity:** `unionTags(a,b)` and `unionTags(b,a)` have the same elements.
4. **Idempotence:** `unionTags(a,a)` has the same elements as `a`.
5. **Identity:** unioning with `emptyTags` does not alter the set of elements.

`unionTags` creates a new `Set` instead of mutating `left` or `right`. This makes transformations easier to reason about and allows inputs to be reused.

> **Two notes on JavaScript/TypeScript:** `ReadonlySet` is only a type-level contract at check time; the underlying `Set` object can still be mutated through another reference at runtime. In addition, `Set` preserves **insertion order** during iteration. Therefore, the laws here concern **equality by set membership**, and do not guarantee that two merges with swapped operands will yield the same sequence if immediately converted to an array. If the output requires a deterministic order, sort by an explicit rule at the output step.

### 8.1. Using `reduce` with an Identity Element

```ts
const tagGroups: readonly Tags[] = [
  new Set(["functional", "math"]),
  new Set(["typescript"]),
  new Set(["math", "testing"])
];

const allTags = tagGroups.reduce<Tags>(
  unionTags,
  emptyTags
);
// Elements:
// {"functional", "math", "typescript", "testing"}

const noGroups: readonly Tags[] = [];
const noTags = noGroups.reduce<Tags>(unionTags, emptyTags);
// noTags is the empty set.
```

Choosing the right identity element lets `reduce` handle empty data sets without assuming a first element is always present. For string concatenation, the identity is `""`; for integer addition, the identity is `0`. **The identity must fit the operation and value domain**, rather than always picking `0`.

### 8.2. Batch Merging and Reordering

By associativity:

```ts
const leftBatch = unionTags(tagGroups[0], tagGroups[1]);
const rightBatch = tagGroups[2];

const combined = unionTags(leftBatch, rightBatch);
// Has the same tag set as allTags.
```

By commutativity, we can also swap the positions of batches without changing the **set of elements**. By idempotence, if the same **tag group** is merged twice, the resulting set remains unchanged. However, these properties apply only to the **set values** stated in the model; they do not automatically guarantee that peripheral operations are also safe under repeated or parallel execution.

### 8.3. Computing Averages: Do Not Combine Averages Directly

Suppose we have two score groups:

```text
Group A: [8, 10]  → average = 9, count = 2
Group B: [3]      → average = 3, count = 1
```

Taking the average of the two averages is wrong:

\[
\frac{9+3}{2}=6
\quad\ne\quad
\frac{8+10+3}{3}=7.
\]

A proper accumulator must retain **sum and count**. Merging two states then becomes:

```ts
type Stats = Readonly<{
  sum: bigint;
  count: bigint;
}>;

const emptyStats: Stats = { sum: 0n, count: 0n };

function combineStats(a: Stats, b: Stats): Stats {
  return {
    sum: a.sum + b.sum,
    count: a.count + b.count
  };
}

const groupA: Stats = { sum: 18n, count: 2n };
const groupB: Stats = { sum: 3n, count: 1n };
const totalStats = combineStats(groupA, groupB);
// { sum: 21n, count: 3n }

const average = Number(totalStats.sum) / Number(totalStats.count);
// 7
```

We use `bigint` to illustrate exact integer addition during accumulation. `combineStats` is **closed, associative, commutative, and has identity `emptyStats`** over states with integer `sum` and non-negative integer `count`. It is **not idempotent**: merging a state with itself doubles both the sum and the count. Therefore, this kind of accumulator fits partitioning and merging **disjoint** batches, but cannot by itself prevent double-counting.

In the final step, converting a very large `bigint` to `number` can lose precision; real applications need division/rounding strategies suited to the data domain. Do not compute an average when `count = 0n` without an explicit policy for representing empty data.

## 9. Consequences for Optimization, Parallelism, and Reprocessing

Algebraic laws answer different design questions:

| Need | Key law | Constraint to remember |
|---|---|---|
| Combine results across different groups/batches | **Associativity** | Without commutativity, batch order must still be preserved |
| Allow changing processing order | **Commutativity** and usually **associativity** | Holds under the chosen equality relation |
| Handle empty data with `reduce` | **Identity element** | Must prove the identity for the exact domain |
| Merge the same value twice without changing result | **Idempotence** | Applies only to the values and combine operation analyzed |
| Keep combining across steps without leaving valid type | **Closure** | Types alone are insufficient to prove business invariants |

One practical scenario is aggregating access permissions. If permissions are represented as a set of permission names, union is associative, commutative, and idempotent; the same permission appearing from two sources does not create two distinct permissions.

Another scenario is summing revenue: adding exact monetary values can be associative and commutative, yet is **not idempotent**. If a system receives the same transaction twice, the total will be added twice. To handle redelivery, one needs **transaction identity** and an explicit deduplication policy; the laws of addition do not replace that mechanism.

### 9.1. Idempotence Does Not Mean "Executed Exactly Once"

Suppose an update operation "set order status to `paid`" is applied repeatedly and the **final state** is always `paid`. The state update may be idempotent in this respect. However, if each call also sends an email, writes a billable log, or charges money, those **side effects** can still repeat.

Therefore, for retries and distributed systems, specify concretely:

- **What must be idempotent?** The merged value, stored state, or all observable effects?
- **When are two records considered duplicates?** Same transaction ID, same version, or merely identical content?
- **Is ordering required?** For event histories, list concatenation may be more accurate than set union.

Functional design helps separate **pure data-combining operations** from database writes or network requests, making law verification for the computation layer clearer.

### 9.2. Do Not Infer Optimization Rights from Function Names

A function named `merge`, `sum`, or `union` does not automatically possess the corresponding laws. For example:

```ts
type RecordValue = Readonly<{ id: string; value: string }>;

function chooseLast(
  _left: RecordValue,
  right: RecordValue
): RecordValue {
  return right;
}
```

On the set of `RecordValue`, `chooseLast` is closed, **associative**, and **idempotent** (in the selected value), yet **not commutative** when two records differ. It fits the idea of "right value overwrites left value" in certain scenarios, but **reordering the data changes the result**.

This is a useful counterexample against confusing "combining" with "order-independent." Select the required laws based on actual requirements before choosing an optimization structure.

## 10. Checking Laws with Examples and Property-Based Testing

An operation has an algebraic property when the formula holds **for all valid values** in the domain. Running a few examples does not constitute a general proof, though it can expose implementation bugs. For a small domain that can be enumerated exhaustively, we test all cases directly; for large domains, we use **property-based testing** to generate diverse inputs and edge cases.

Self-check example for set union in TypeScript:

```ts
function sameMembers<T>(
  left: ReadonlySet<T>,
  right: ReadonlySet<T>
): boolean {
  return (
    left.size === right.size &&
    [...left].every(value => right.has(value))
  );
}

function union<T>(
  left: ReadonlySet<T>,
  right: ReadonlySet<T>
): ReadonlySet<T> {
  return new Set([...left, ...right]);
}

const samples: ReadonlyArray<ReadonlySet<number>> = [
  new Set(),
  new Set([1]),
  new Set([2]),
  new Set([1, 2]),
  new Set([2, 3])
];

for (const a of samples) {
  // Idempotence
  if (!sameMembers(union(a, a), a)) {
    throw new Error("Idempotence failed");
  }

  // Identity
  if (!sameMembers(union(a, new Set()), a)) {
    throw new Error("Identity failed");
  }

  for (const b of samples) {
    // Commutativity
    if (!sameMembers(union(a, b), union(b, a))) {
      throw new Error("Commutativity failed");
    }

    for (const c of samples) {
      // Associativity
      const left = union(union(a, b), c);
      const right = union(a, union(b, c));

      if (!sameMembers(left, right)) {
        throw new Error("Associativity failed");
      }
    }
  }
}
```

This snippet tests a **finite set** of subsets in `samples`, not a mathematical proof for all possible sets. `sameMembers` is also suited to the small integer `number` examples above; for object elements, `Set.has` relies on reference identity rather than deep business equality.

A stronger testing approach automatically generates inputs from the valid domain and checks:

```text
closure:       combine(a, b) always belongs to domain S
associative:   combine(combine(a, b), c) = combine(a, combine(b, c))
commutative:   combine(a, b) = combine(b, a)
idempotent:    combine(a, a) = a
identity:      combine(e, a) = a = combine(a, e)
```

When testing with floating-point numbers, specify the **notion of equality** and error policy; using approximate comparison does not restore exact associativity for all `number` operations. For code with side effects, do not test only return values and conclude that reordering or re-running is safe.

## 11. Applied Exercises

**Question 1.** Is subtraction on the set of integers closed? Is it associative? Give a counterexample for the property that fails.

**Question 2.** String concatenation is associative but not commutative. What kind of batch optimization does that allow when constructing a long document?

**Question 3.** Why is `Set` with union suitable for merging unique tags, yet unsuitable if the requirement is to record **every occurrence** of the same event?

**Question 4.** Consider `chooseLast(a, b) = b` on an arbitrary value set. Is it closed, associative, commutative, and idempotent? Assume the set has at least two distinct values.

**Question 5.** Two score batches have averages `10` (10 elements) and `0` (1 element). Is the overall average equal to `5`? Propose an appropriate accumulator type.

**Question 6.** An API operation that writes status `complete` is idempotent with respect to status value. Why is that insufficient to guarantee that sending the same request twice will not produce duplicate side effects?

<details>
<summary>Suggested Answers</summary>

1. Subtraction is **closed** on `\mathbb{Z}` but **not associative**: `(10-5)-2=3`, whereas `10-(5-2)=7`.
2. We can **regroup** contiguous segments to concatenate in batches, provided we **do not reorder** the segments and neither add nor omit content.
3. Union is **idempotent**, so merging the same event a second time adds no information; if every occurrence matters, use a list or a structure tracking occurrence counts.
4. **Closed:** yes; **associative:** yes, because both groupings take the last argument; **commutative:** no, if two values differ; **idempotent:** yes, since `chooseLast(a,a)=a`.
5. No. The overall average is `(10×10+0×1)/(10+1)=100/11`. The accumulator should hold `sum` and `count`, combined by adding each field.
6. Because the operation might also send notifications, charge fees, or write logs on each call. Idempotence must be ensured at the **side-effect boundary** with deduplication by an appropriate key.

</details>

## Takeaways

- **Closure:** `a,b∈S ⇒ a⊕b∈S` — the result stays within the chosen value domain.
- **Associativity:** `(a⊕b)⊕c = a⊕(b⊕c)` — grouping can change while order is preserved.
- **Commutativity:** `a⊕b = b⊕a` — the order of two operands can be swapped.
- **Idempotence:** `a⊕a = a` — merging the same value again does not change the result.
- **Identity element** plus associativity forms the basis of a **monoid**; associativity, commutativity, and idempotence together describe a **semilattice** merge.
- In functional programming, algebraic laws guide choosing `fold`, composition, and batching; when applied to real code, one must account for **data domain, equality definition, arithmetic error, ordering, and side effects**.