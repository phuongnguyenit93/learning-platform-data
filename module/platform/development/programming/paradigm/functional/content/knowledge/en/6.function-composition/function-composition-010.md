# Combining Projections, Comparators, and Ordering Rules

## Learning Objectives

When an application displays a list of tasks, products, or transactions, "sort by multiple criteria" sounds straightforward. Yet a real specification often reads: **open tasks come first**, within each status **higher priority comes first**, next **earlier due date comes first** with **tasks lacking a due date placed last**, then **owner name**, and finally **task ID** to yield a deterministic order.

Stuffing every condition into one long comparator invites bugs: missing equality branches, broken reversals, inconsistent `null` handling, or accidental dependence on external state. Functional Programming offers a clean approach: **separate key projection, key comparison, and multi-criteria composition rules** into small functions with testable contracts.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. It ties into the module's core themes: pure functions, immutable data, higher-order functions, composition, reasoning about side effects, algebraic concepts like Functor/Monad, and software-design trade-offs. The emphasis here is **semantic comparator composition**, not merely making a `sort` call shorter.

After this lesson, you can:

1. Distinguish **projection (key selector)**, **comparator**, and **ordering policy**.
2. Build object comparators from key comparators via `compareBy`/`contramap`.
3. Chain comparators **from left to right**, falling back to the next criterion only when the preceding one ties.
4. Choose ascending/descending per individual key; explain why reversing an entire comparator differs from reversing a single criterion.
5. Handle `null`/`undefined` and invalid values without creating contradictory orderings.
6. Build locale-aware name sorting policies and **deterministic tie-breakers** by ID.
7. Distinguish **stable sort** from **total order** and understand the limits of both.
8. Verify comparator laws: reflexivity, sign antisymmetry, transitivity, and consistency.
9. Keep input data unchanged when JavaScript's `sort` mutates arrays in place.
10. Recognize the consequences of comparison callbacks that perform side effects, read clocks, or invoke I/O.
11. Evaluate comparison costs, expensive projections, and the **decorate–sort–undecorate** technique.
12. Write a standalone TypeScript program for multi-criteria task sorting and verify key boundaries.

> Examples use **strict TypeScript** and modern JavaScript without third-party FP libraries. The full program uses APIs available in **ES2020** (`Intl.Collator` and `Array.sort`); `toSorted` (ES2023) is introduced as an optional alternative. TypeScript's `Readonly` is a static type constraint and **does not freeze objects at runtime**.

## 1. Problem: A Sorting Requirement with Multiple Semantics

A task board has fields:

```ts
type Status = "OPEN" | "BLOCKED" | "CLOSED";
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

type Ticket = Readonly<{
  id: string;
  status: Status;
  priority: Priority;
  dueDate: string | null;
  owner: string;
}>;
```

Product requirements specify the order:

1. **Status:** `OPEN` before `BLOCKED`, before `CLOSED`.
2. **Priority:** `URGENT` before `HIGH`, before `NORMAL`, before `LOW`.
3. **Due date:** earlier dates before later dates; **missing due dates (`null`) at the end of each group**.
4. **Owner:** following agreed Vietnamese name-sorting rules.
5. **ID:** ascending as a tie-breaker so the order is reproducible when IDs are unique.

Each step uses its own comparison rule. Notably, **priority does not mean alphabetical order**: `URGENT` must precede `HIGH` even though alphabetical order disagrees. Likewise, `null` means **no due date** by contract, not a fake sentinel date like `1970-01-01`.

### 1.1. Result Contract

```text
Input:  validated list of Tickets
Policy: criteria in a defined priority order
Output: new sorted list of Tickets
Unchanged: element order in the original list
Errors: invalid dates/statuses/priorities must be rejected
```

Write down the **expected order** before optimizing. Never treat the output of a freshly written comparator as its own specification.

### 1.2. Why Tie Cases Matter

Two `OPEN + URGENT` tasks can share the same due date. If a comparator only checks status/priority/dueDate and returns `0`, both tasks are **equivalent under that ordering** even with different IDs. That can be intentional, yet if deterministic output across different input permutations is required, add a tie-breaker.

## 2. Three Components: Key Projection, Key Comparison, Rule Composition

Break the problem into three operations:

| Component | Notation | Responsibility |
| --- | --- | --- |
| **Projection** | `project: T → K` | Extract a meaningful attribute/key |
| **Key comparator** | `compareKey: (K,K) → number` | Define ordering on key values |
| **Rule composition** | `thenBy: (Comparator<T>, Comparator<T>) → Comparator<T>` | Consult next criterion only when earlier one ties |

Example:

```ts
const dueDateOf = (ticket: Ticket): string | null =>
  ticket.dueDate;

const compareIsoDates = (a: string, b: string): number =>
  a < b ? -1 : a > b ? 1 : 0;
```

These two functions alone **are not enough**: `dueDateOf` can return `null`, whereas `compareIsoDates` only takes strings. We need a rule placing missing values last, and then **lift** the comparator onto `Ticket`.

### 2.1. A Mathematical Expression

Let \(\pi:T\rightarrow K\) be the projection and \(c_K:K\times K\rightarrow\mathbb{R}\) the comparator. We build the comparator for `T`:

\[
c_T(x,y)=c_K(\pi(x),\pi(y)).
\]

`compareBy` simply names and reuses that formula.

### 2.2. Benefits of Separating Responsibilities

- Changing priority order does not touch the two-object comparison mechanism.
- Changing null-handling rules does not touch `dueDate` extraction.
- String/date comparators can be tested without constructing `Ticket` objects.
- New comparators can be composed without rewriting nested `if` chains.
- Projections can be cached when key extraction is expensive.

## 3. A Comparator Is an Ordering Relation, Not Arbitrary Subtraction

In JavaScript/TypeScript:

```ts
type Comparator<T> = (left: T, right: T) => number;
```

Meaning rests **solely on sign**:

- Returning a **negative** number: `left` comes before `right`.
- Returning **0**: both values tie **under the current criterion**.
- Returning a **positive** number: `left` comes after `right`.

Hence `-17`, `-1`, and `-0.3` all mean "comes before"—there is no need to force `-1`.

### 3.1. Numeric Comparator Safe on Validated Domains

```ts
function compareFinite(a: number, b: number): number {
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new RangeError("Only finite numbers are comparable");
  }

  return a < b ? -1 : a > b ? 1 : 0;
}
```

For validated safe integers, some snippets use `a - b`. However, subtraction is not universally safe: with non-finite values, `NaN`, or extreme numeric ranges, it can produce invalid comparisons.

### 3.2. Code-Unit String Comparator

```ts
function compareCodeUnit(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}
```

This follows JavaScript UTF-16 code-unit order, **not natural Vietnamese linguistic order**. It fits normalized identifiers well, yet should not serve as a locale-sensitive person-name sorter.

### 3.3. Never Use a Boolean Comparator

```ts
// Breaks the sort contract:
const bad = (a: number, b: number) => a > b;
```

A boolean-returning callback omits the three-way negative/zero/positive distinction and violates sign antisymmetry. Declare `Comparator<T>` in TypeScript to catch type mistakes early.

## 4. Comparator Laws to Uphold

Comparators passed to `sort` are assumed to be **consistent**. An invalid comparator can yield broken orderings or engine-dependent results.

### 4.1. Reflexivity Must Tie

\[
sign(c(a,a))=0.
\]

If comparing an item against itself yields non-zero, the ordering relation contradicts itself.

### 4.2. Sign Antisymmetry

\[
sign(c(a,b))=-sign(c(b,a)).
\]

If `a` comes before `b`, swapping arguments must put `b` after `a`. If `a` and `b` tie, swapping must also tie.

### 4.3. Transitivity

If `a ≤ b` and `b ≤ c`, then `a ≤ c`:

\[
c(a,b)\le 0\land c(b,c)\le 0\Rightarrow c(a,c)\le 0.
\]

For instance, a comparator using `Math.random()` lacks consistency: two comparisons on the same pair can disagree.

### 4.4. Same Inputs, Same Result

A comparator must not read `Date.now()`, mutate a global rank map, call APIs, or inspect a mutable counter inside decision logic. When external data is needed, take a **snapshot** upfront and derive stable keys.

### 4.5. `0` Does Not Mean Two Objects Are Identical

```ts
const byPrice = (a: Product, b: Product) =>
  compareFinite(a.priceCents, b.priceCents);
```

Two products sharing a price yet differing in SKU satisfy `byPrice(a,b) === 0`. That indicates **equivalence under one key**, not equality across all fields or `a === b`.

### 4.6. Total Order vs. Total Preorder

A comparator defines a **total preorder** when distinct items tie by key. Adding a unique ID key with a total ordering typically produces a deterministic order across distinct dataset elements. However, **duplicate IDs** can still tie; enforce uniqueness at the boundary if strict ID determinism is required.

## 5. `compareBy`: Lifting a Comparator via Projection

Let us write a higher-order function:

```ts
type Comparator<T> = (a: T, b: T) => number;
type Projection<T, K> = (value: T) => K;

function compareBy<T, K>(
  project: Projection<T, K>,
  compareKey: Comparator<K>
): Comparator<T> {
  return (left, right) =>
    compareKey(project(left), project(right));
}
```

Key point: `compareBy` **does not sort the list immediately**. It accepts two functions and **returns a new comparison function**.

### 5.1. Example: Comparing by Price

```ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

const byPrice: Comparator<Product> = compareBy(
  product => product.priceCents,
  compareFinite
);
```

Instead of re-implementing `priceCents` comparison logic, we **reuse the numeric comparator** via projection.

### 5.2. Example: Comparing by Name Length

```ts
const byNameLength: Comparator<Product> = compareBy(
  product => product.sku.length,
  compareFinite
);
```

A comparator can compare a **derived key**, not solely a stored field.

### 5.3. Type Inference Constraints

`compareBy<T,K>` enforces:

- `project` takes `T` and returns `K`.
- `compareKey` takes **two `K`s**.
- The new comparator takes **two `T`s**.

If the projection returns `number` while the comparator expects `string`, TypeScript catches the mismatch when generics are typed properly.

### 5.4. `compareBy` Cannot Hide Side Effects in the Projection

```ts
let calls = 0;

const badProjection = (product: Product): number => {
  calls++; // Hidden state, impure.
  return product.priceCents;
};
```

Even with a pure numeric comparator, `compareBy(badProjection, compareFinite)` invokes an effectful projection. **Composition does not automatically turn an impure piece pure.**

## 6. Connection to `contramap`: Transforming a Comparator's Input Domain

Algebraically, a comparator consumes two `K` values. Given a function `T → K`, we convert a comparison on `K` into a comparison on `T`. This is commonly called **contramap**.

\[
contramap(\pi,c_K)(x,y)=c_K(\pi(x),\pi(y)).
\]

In code, `compareBy` and `contramap` express the exact same idea here.

### 6.1. Why *contra*?

A function `project: Ticket → number` converts `Comparator<number>` into `Comparator<Ticket>`, moving **in the opposite direction of the projection arrow in the input position**:

```text
Ticket ──project──> number
  ↑                     │
  └──── Comparator<Ticket> ← Comparator<number>
```

That captures the intuition of **contravariance**: adapting a consumer of values by projecting before consuming.

### 6.2. Identity Law by Value

```ts
function identity<T>(value: T): T {
  return value;
}

const compareA = compareBy(identity<number>, compareFinite);
```

For any pair of valid numbers, `compareA(a,b)` has the same sign and result as `compareFinite(a,b)`. This is **outcome equivalence**, without requiring identical function references.

### 6.3. Projection Composition Law

Given:

```text
f: A → B
g: B → C
compareC: Comparator<C>
```

We have:

\[
compareBy(f,compareBy(g,compareC))
\equiv compareBy(g\circ f,compareC)
\]

for comparison outcomes on pure functions. This is another facet of **function composition**: no need to write intermediate comparators when clear projections already compose.

### 6.4. Related to Functor/Monad, Without Equating Them

`map` on collections or Results **transforms values produced inside a context**; `contramap` on a comparator transforms **inputs fed into a consumer**. They shift types in opposite directions. Monads/`flatMap` are not prerequisites for multi-key sorting.

## 7. `thenBy`: Chaining Comparators Left to Right

A multi-criteria comparator applies **lexicographic ordering**:

1. Compare criterion A.
2. If A is non-zero, return A immediately.
3. If A is 0, evaluate criterion B.

```ts
function thenBy<T>(
  primary: Comparator<T>,
  secondary: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const first = primary(a, b);
    return first !== 0 ? first : secondary(a, b);
  };
}
```

Example:

```ts
const byPriceThenSku = thenBy(
  compareBy((p: Product) => p.priceCents, compareFinite),
  compareBy((p: Product) => p.sku, compareCodeUnit)
);
```

When two products differ in price, SKU **has no authority to override price**. When prices tie, SKU distinguishes them.

### 7.1. Mathematical Form

For comparators \(c_1\) and \(c_2\):

\[
(c_1\oplus c_2)(a,b)=
\begin{cases}
c_1(a,b), & c_1(a,b)\ne 0\\
c_2(a,b), & c_1(a,b)=0.
\end{cases}
\]

Here \(\oplus\) denotes **prioritizing the first comparator and breaking ties with the second**, not arithmetic addition.

### 7.2. Common Mistake: Adding Comparator Results

```ts
// Breaks precedence rules:
const wrong = (a: Product, b: Product) =>
  byPrice(a, b) + bySku(a, b);
```

If `byPrice(a,b) = -1` and `bySku(a,b) = +1`, the sum is `0` even though **price must decide first**. In lexicographic ordering, **never sum comparator scores**.

### 7.3. Another Pitfall: Careless Use of `||`

```ts
const value = primary(a, b) || secondary(a, b);
```

In JavaScript, when comparators always return **valid finite numbers**, `0` is falsy so this mimics "fallback on tie." However, it obscures the contract relative to `first !== 0` and can mask `NaN` bugs (also falsy). In auditable business logic, compare **explicitly against 0**.

## 8. Composing Many Criteria Readably

To avoid deeply nested `thenBy(thenBy(...),...)`, accept a list of comparators:

```ts
function compareChain<T>(
  ...comparators: readonly Comparator<T>[]
): Comparator<T> {
  return (a, b) => {
    for (const compare of comparators) {
      const result = compare(a, b);

      if (result !== 0) {
        return result;
      }
    }

    return 0;
  };
}
```

Example:

```ts
const order = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

The first line is the **highest-priority rule**. Each subsequent comparator executes only if all earlier criteria tied.

### 8.1. Identity Element of Chaining

```ts
const alwaysEqual = <T>(_a: T, _b: T): number => 0;
```

For contract-compliant comparators:

\[
alwaysEqual\oplus c \equiv c
\]

\[
c\oplus alwaysEqual \equiv c
\]

And `compareChain<T>()` returns the always-tying comparator. This is the **identity element** of lexicographic composition.

### 8.2. Chaining Is Associative by Result

For pure, consistent comparators:

\[
(c_1\oplus c_2)\oplus c_3
\equiv c_1\oplus(c_2\oplus c_3)
\]

This allows regrouping criteria lists without changing meaning, **provided left-to-right order is preserved**.

### 8.3. Not Commutative in General

\[
c_1\oplus c_2 \not\equiv c_2\oplus c_1
\]

`byPriority` then `byDueDate` differs from `byDueDate` then `byPriority`: a high-priority task with a distant deadline swaps places with a low-priority task due soon.

**The order of comparators in the list is the business policy**, not a formatting detail.

## 9. Individual Key Ascending/Descending Control

Reversing a comparator can be written as:

```ts
function reversed<T>(
  compare: Comparator<T>
): Comparator<T> {
  return (a, b) => compare(b, a);
}
```

When wanting **price descending, SKU ascending**:

```ts
const byPriceDescSkuAsc = compareChain(
  reversed(byPrice),
  bySku
);
```

Common pitfall:

```ts
const byPriceAscSkuAsc = compareChain(byPrice, bySku);

const allDescending = reversed(byPriceAscSkuAsc);
```

`allDescending` reverses **both price and SKU**, not price alone.

### 9.1. Why Swap Arguments Instead of Multiplying by -1?

If a comparator returns `Number.MIN_SAFE_INTEGER`, large finite values, or extreme negative integers in other languages, rewriting `compare(a,b)` to `compare(b,a)` expresses intent directly. For any valid comparator, it preserves reversed sign without numeric-representation hazards.

### 9.2. Creating `descendingBy`

```ts
function descendingBy<T, K>(
  project: (value: T) => K,
  compareKey: Comparator<K>
): Comparator<T> {
  return reversed(compareBy(project, compareKey));
}
```

This is a **composition of two higher-order functions**: lift via projection, then reverse.

### 9.3. Priority Order Is Not Necessarily "Descending"

When `Priority` is a string union, `"URGENT"` does not inherently hold a larger or smaller numeric value. We need a **domain mapping**:

```ts
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

const rank: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};
```

When smaller rank means higher priority, sorting **ascending by rank** already encodes "higher priority comes first." No extra `reversed` call is needed.

## 10. Sorting by Domain Order, Not Enum Names

Suppose:

```ts
type Status = "OPEN" | "BLOCKED" | "CLOSED";

const statusRank: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};
```

This record map is **sorting policy data**. If product asks to move `BLOCKED` first, update the rank map and expected test outputs—without changing `compareBy`.

```ts
const byStatus: Comparator<Ticket> = compareBy(
  ticket => statusRank[ticket.status],
  compareFinite
);
```

### 10.1. Why Not Use `localeCompare` on Status?

Sorting `"BLOCKED" < "CLOSED" < "OPEN"` gives code-identifier alphabetical order, **not business meaning**. Renaming an enum would accidentally change sort order.

### 10.2. Guarding Against Unmapped Runtime Statuses

TypeScript catches invalid literals inside typed source code. Yet HTTP/JSON can still deliver `status: "IN_REVIEW"` or omit fields. Then `statusRank[ticket.status]` evaluates to `undefined` at runtime if validation was bypassed. Always **decode and validate** from `unknown` before sorting.

### 10.3. Policy Versioning

If rank order comes from external config, capture **one rank-table snapshot** at the start of sorting rather than reading a table that could change mid-sort. For reports and audits, record the policy version so ordering can be reproduced.

## 11. Missing Values: `nullsLast` and `nullsFirst`

"No due date" is a distinct state from "day zero" or "unparseable date."

A comparator for `T|null`:

```ts
function nullsLast<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return 1;
    if (b === null) return -1;
    return compare(a, b);
  };
}

function nullsFirst<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return -1;
    if (b === null) return 1;
    return compare(a, b);
  };
}
```

### 11.1. Combining with Date Projection

```ts
const byDueDate: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(compareCodeUnit)
);
```

When `dueDate` is a validated **ISO `YYYY-MM-DD` string**, code-unit string order matches calendar date order within the same agreed format and calendar system.

### 11.2. Reversing While Keeping Null Last

Here is a subtle mistake:

```ts
const desc = reversed(nullsLast(compareCodeUnit));
```

`desc` **pushes null to the front**, because `reversed` inverts the entire relation including the null policy. To sort "latest date first, null still last," reverse the **non-null value comparator** first:

```ts
const dueDescNullLast = nullsLast(
  reversed(compareCodeUnit)
);
```

This rule applies equally to missing numbers, missing names, and `Option` values.

### 11.3. `undefined` Differs from `null` by Contract

The helpers above handle **`null`** only. If inputs can hold `undefined`, normalize at the boundary or write a comparator for `T|null|undefined`. Do not conflate them when APIs assign distinct meanings.

For example:
- `null`: intentionally cleared by the user.
- `undefined`: omitted field or schema violation.

Best practice is **interpreting missingness at the boundary** so the core receives a clean type.

## 12. Dates and Times: Compare Strings Only When Standardized

String comparison `"2026-01-09" < "2026-12-01"` works when both are fixed-length, zero-padded, validated ISO dates.

Never apply it blindly to:

```text
9/1/2026
2026-1-9
01-12-2026
2026-02-30
```

Even a string matching `dddd-dd-dd` can represent a **non-existent calendar date**.

### 12.1. Separate Parsing/Validation from the Comparator

```text
Raw string ──validate──> ISO date key
                            ↓
                     compareCodeUnit
```

Do not force the comparator to run complex parsers, consult timezones, or mutate objects on every pairwise comparison.

### 12.2. When Instants Are Needed Instead of Calendar Dates

A UTC `Instant` or timestamp requires its own rule. ISO strings carrying different timezone offsets **do not sort chronologically under lexicographic string comparison**.

For instance, the same moment in time can appear as `2026-01-01T00:00:00Z` and `2026-01-01T07:00:00+07:00`. Normalize to an instant (epoch milliseconds/seconds or a date-time library) before comparing.

### 12.3. Notes on DST and Business Dates

If the requirement says "earliest due date by Vietnam business calendar," the right model is **calendar date + policy region**, not subtracting two epochs and dividing by 24 hours. Projections must capture the **domain definition** before building comparators.

## 13. Vietnamese Strings and `Intl.Collator`

Sorting human names is where UTF-16 code-unit order fails user expectations.

```ts
const vietnameseCollator = new Intl.Collator("vi", {
  usage: "sort",
  sensitivity: "variant",
  numeric: true
});

function compareVietnameseNames(
  a: string,
  b: string
): number {
  return vietnameseCollator.compare(a, b);
}
```

`Intl.Collator` accounts for linguistic collation rules, and `numeric: true` sorts embedded digits naturally (e.g. `"Mục 2"` before `"Mục 10"` where applicable).

### 13.1. `Collator` Is Not Identity Equality

Under certain sensitivity modes, distinct strings can compare equal under collation. When **fully deterministic order** is needed for exports, caches, or serialization, follow the name comparator with canonical ID:

```ts
const byNameThenId = compareChain(
  compareBy((x: Ticket) => x.owner, compareVietnameseNames),
  compareBy((x: Ticket) => x.id, compareCodeUnit)
);
```

### 13.2. Pin Locale Policy When Reproducibility Matters

Collation order can vary across Unicode/ICU versions and runtime options. When **byte-for-byte cross-environment identity** is mandatory, control ICU/runtime versions, explicit locale/options, or normalized sort keys per product spec.

### 13.3. Do Not Call `toLowerCase` and Assume Full Locale Handling

`toLowerCase` and `normalize("NFC")` serve specific roles; neither delivers full natural-language collation. If accent folding, case sensitivity, or numeric rules are required, **define the policy explicitly** and test on accented Vietnamese datasets.

## 14. Stable Sort and Tie-Breaks: Two Distinct Properties

Since ECMAScript 2019, `Array.prototype.sort` is guaranteed **stable**: when the comparator returns 0, tied elements preserve their relative input order.

```ts
const rows = [
  { id: "B", group: 1 },
  { id: "A", group: 1 },
  { id: "C", group: 2 }
];

const sorted = [...rows].sort(
  (a, b) => compareFinite(a.group, b.group)
);

// B, A, C: group 1 keeps B before A from input.
```

### 14.1. Stability Does Not Mean Input-Order Independence

Reversing the input to `A, B, C` while sorting solely by `group` puts `A` before `B`. Both outcomes are stable.

If the requirement says:
> The same set of tasks must produce the same output order regardless of initial DB fetch order.

then add a **deterministic key tie-breaker**, such as `id` when IDs are unique.

### 14.2. ID Is the Last Key, Not the First

```ts
const order = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

Moving `byId` first makes order almost entirely driven by ID, giving domain rules little room to apply. Lexicographic criterion order encodes **priority that cannot be shuffled arbitrarily**.

### 14.3. Duplicate Keys

If two records share the same `id` with differing payloads, even the final comparator returns `0`. For ID to act as a total tie-breaker, the boundary must **enforce ID uniqueness** or define an additional fallback rule by contract.

### 14.4. Explicit Index Tie-Breaker When Input Order Must Be Preserved

In an unstable sort or when explicitly encoding "keep original order on ties" as data, attach `originalIndex` to each element and compare it last. Order still depends on input, yet **explicitly and testably**.

## 15. Leaving Source Data Unchanged: `sort`, `toSorted`, and Copy-on-Write

JavaScript's `Array.prototype.sort` mutates the array in place. If another reference shares that array, it observes the reordering.

```ts
const input = [9, 2, 7];
const alias = input;

input.sort(compareFinite);

console.log(alias); // [2, 7, 9]
```

A copying wrapper:

```ts
function sortCopy<T>(
  input: readonly T[],
  compare: Comparator<T>
): T[] {
  const copy = [...input];
  copy.sort(compare);
  return copy;
}
```

### 15.1. Local Mutation Differs from Observable Mutation

Inside `sortCopy`, `copy` is freshly allocated and has not escaped to the caller. `copy.sort` is **confined local mutation**, implementing a value-pure transformation **provided the comparator and shared element values are stable**.

You do not need persistent vector trees for local sorting loops. FP evaluates **observable contract effects**, not merely whether mutation syntax appears internally.

### 15.2. `toSorted` Where Supported

```ts
const output = input.toSorted(compareFinite);
```

`toSorted` was standardized in ECMAScript 2023 and returns a new array. Check JS runtime/TypeScript lib targets or polyfills if supporting older environments.

### 15.3. A New Array Does Not Mean New Element Objects

`sortCopy` creates a fresh array, yet elements remain **references to the same objects**. If a `Ticket` holds nested mutable objects, caller mutations affect both original and sorted arrays. True snapshot isolation requires **immutable value objects or defensive copies at the right depth**.

### 15.4. Not Every Comparator Is Mutation-Safe

Even after copying the array, `compare(a,b)` could still mutate `a.tags.push(...)` or alter a global rank map, making the sort effectful. **Copying the array does not make arbitrary callbacks pure.**

## 16. Building the Task-Board Ordering Policy from Simple Blocks

Applying our combinators to `Ticket`:

```ts
const STATUS_RANK: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};

const PRIORITY_RANK: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};

const byStatus: Comparator<Ticket> = compareBy(
  ticket => STATUS_RANK[ticket.status],
  compareFinite
);

const byPriority: Comparator<Ticket> = compareBy(
  ticket => PRIORITY_RANK[ticket.priority],
  compareFinite
);

const byDueDate: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(compareCodeUnit)
);

const byOwner: Comparator<Ticket> = compareBy(
  ticket => ticket.owner,
  compareVietnameseNames
);

const byId: Comparator<Ticket> = compareBy(
  ticket => ticket.id,
  compareCodeUnit
);

const ticketOrder = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

### 16.1. Each Line Expresses One Decision

`byPriority` uses business ranks rather than subtracting strings. `byDueDate` avoids inventing fake dates for nulls. `byOwner` applies intentional locale collation. `byId` resolves remaining ties deterministically.

### 16.2. Earlier Due Dates Only Win Within the Same Priority Group

If a `HIGH` task is due today and an `URGENT` task is due next week, `URGENT` still comes first because **priority outranks dueDate**.

If product requests "due date before priority," swap them in `compareChain`. That is a **policy change**, not a behavior-preserving refactor.

### 16.3. Reversing One Key Without Breaking Null Policy

```ts
const byDueDescKeepNullLast: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(reversed(compareCodeUnit))
);
```

This places **later dates before earlier dates among dated tasks**, while keeping `null` at the bottom—unlike `reversed(byDueDate)`.

## 17. Validation Must Preceding Sorting

Payloads arriving from REST/JSON, CSV, or message brokers may omit fields, contain impossible calendar dates, or carry unknown priorities.

A comparator should never be responsible for:
- Parsing JSON structures.
- Diagnosing all input validation errors.
- Querying a database to backfill missing fields.
- Coercing invalid values into rank 0.
- Generating random tie-breaker IDs.

Proper stages:

```mermaid
flowchart TD
    A["Raw input: unknown"] --> B["Decode and validate"]
    B -->|Error| C["Result/Error: field + reason"]
    B -->|Valid| D["Immutable Ticket snapshots"]
    D --> E["compareBy/projection"]
    E --> F["compareChain/ordering policy"]
    F --> G["sortCopy"]
    G --> H["New list, input unchanged"]
```

### 17.1. Never Conflate `null` with Invalid Dates

For a field contracted as `string|null`:
- `null` means **no due date**, valid.
- `"2026-12-09"` is a valid calendar date.
- `"2026-02-30"` is an **invalid date** and must error rather than falling back into the null bucket.
- `undefined` is a missing field unless the boundary explicitly specifies otherwise.

### 17.2. Error Branches Should Carry Context

```ts
type DecodeError = Readonly<{
  code: "INVALID_DATE" | "INVALID_STATUS" | "INVALID_ID";
  field: string;
}>;
```

Typed errors let callers surface helpful messages. Never silently map invalid values to `"OPEN"` or `1970-01-01` just to keep the comparator quiet.

### 17.3. Amounts, Scores, and Timestamps

When projections return `number`, decide upfront how to reject or normalize `NaN`, `Infinity`, negative values, integer overflow, or precision issues before comparing. Comparators must not hide bad numbers by returning `0`.

## 18. Composing Multi-Layer Projections

Keys do not always sit at top-level properties.

```ts
type Person = Readonly<{
  profile: Readonly<{
    name: string;
    department: Readonly<{
      code: string;
    }>;
  }>;
}>;
```

We can decompose projections:

```ts
const profileOf = (p: Person) => p.profile;
const departmentOf = (profile: Person["profile"]) =>
  profile.department;
const codeOf = (department: Person["profile"]["department"]) =>
  department.code;

function compose<A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B
): (a: A) => C {
  return a => f(g(a));
}

const departmentCode = compose(
  codeOf,
  compose(departmentOf, profileOf)
);

const byDepartmentCode = compareBy(
  departmentCode,
  compareCodeUnit
);
```

### 18.1. Reading Along the Data Flow

```text
Person
  ↓ profileOf
Profile
  ↓ departmentOf
Department
  ↓ codeOf
code: string
  ↓ compareCodeUnit
Order between two Persons
```

For key domain paths, **naming the composed projection** (`departmentCode`) is easier to maintain than anonymous multi-layer point-free chains.

### 18.2. Nested Optional Fields

If `profile` or `department` can be absent, projections must return `Option/Result` or `T|null` per contract. Never silence TypeScript with `!` non-null assertions only to crash at runtime on missing fields.

### 18.3. Composition Relationship

`compareBy(compose(f,g), compareC)` matches lifting `compareC` through `f` and `g` sequentially. Such compositions help only when **key projections are meaningful, deterministic, and side-effect-free**.

## 19. Design Choice: Comparator<T> or a SortKey<T> Structure?

Two ways to express ordering policies:

### 19.1. Approach A: List of Comparators

```ts
const order = compareChain(
  byStatus, byPriority, byDueDate, byOwner, byId
);
```

Easy to read priority precedence, reuse individual criteria, and reorder cleanly.

### 19.2. Approach B: One Projection Returning a Composite Key

```ts
type TicketSortKey = Readonly<{
  statusRank: number;
  priorityRank: number;
  dueDate: string | null;
  owner: string;
  id: string;
}>;

function keyOf(ticket: Ticket): TicketSortKey {
  return {
    statusRank: STATUS_RANK[ticket.status],
    priorityRank: PRIORITY_RANK[ticket.priority],
    dueDate: ticket.dueDate,
    owner: ticket.owner,
    id: ticket.id
  };
}
```

We write a comparator over `TicketSortKey` and lift it via `keyOf`.

### 19.3. Benefits of a Composite Sort Key

- Makes every field participating in sorting explicit.
- Enables caching when projections are expensive.
- Easy to log **in a controlled way** in the shell when explaining sort order.
- Lets unit tests verify "what is this Ticket's sort key?" independently of sorting algorithms.
- Supports versioning projection policies.

### 19.4. Trade-Offs

A composite key allocates a new object whenever recomputed inside a comparator. Using `compareBy(keyOf, compareSortKey)` directly constructs two key objects per comparison. Fine for small datasets; for larger workloads, **precompute keys once per item** before sorting.

## 20. Decorate–Sort–Undecorate: Computing Expensive Projections Once

Also known as the *Schwartzian transform* in several ecosystems:

1. **Decorate:** compute `key(item)` once while keeping the original item.
2. **Sort:** sort decorated entries using precomputed keys.
3. **Undecorate:** extract items in sorted order.

```ts
function sortByCachedKey<T, K>(
  items: readonly T[],
  project: (item: T) => K,
  compareKey: Comparator<K>
): T[] {
  const decorated = items.map((item, index) => ({
    item,
    key: project(item),
    index
  }));

  decorated.sort((a, b) => {
    const result = compareKey(a.key, b.key);

    // Key tie: preserve input order via index.
    return result !== 0
      ? result
      : compareFinite(a.index, b.index);
  });

  return decorated.map(entry => entry.item);
}
```

### 20.1. Cost of Repeated Projections

When writing:

```ts
items.sort(compareBy(expensiveKey, compareKey));
```

a comparison sort calls the comparator O(n log n) times, and each `compareBy` invocation projects **twice**.

With decorate–sort–undecorate, projection runs **n times**, while comparisons run directly on cached keys. Total cost becomes:

\[
O(n\cdot C_{project} + n\log n\cdot C_{compareKey})
\]

assuming typical O(n log n) comparison sort complexity.

### 20.2. Caching Does Not Always Win

- Allocates `n` wrapper entries and key objects.
- Two `map` passes increase allocation work.
- For cheap projections like `ticket.id`, wrapper allocation can outweigh re-reading a field.
- Cached keys snapshot state at decorate time; concurrent mutation requires consistent read policies.

**Benchmark on real workloads** instead of assuming "caching is always faster."

### 20.3. What Does the Index Tie-Breaker Guarantee?

`index` guarantees stability even when the key comparator returns `0`. However, it **does not make results independent of input order**. If deterministic order across arbitrary fetch orders is required, include a unique domain key like `id` before falling back to `index`.

## 21. Sorting Objects with Expensive or External Keys

A comparator must never do this:

```ts
const badCompare = async (a: Ticket, b: Ticket) => {
  const x = await fetchPriority(a.id);
  const y = await fetchPriority(b.id);
  return x - y;
};
```

`Array.sort` expects a **synchronous number**, not a `Promise<number>`. Returning a Promise breaks the contract and yields unpredictable results.

### 21.1. Snapshot External Data First

```text
Shell:
  - Load tickets
  - Batch-fetch priorities/ratings
  - Validate responses
  - Build immutable sort keys

Pure core:
  - Compare keys
  - Sort a copy
  - Return ordered tickets
```

If external data changes mid-sort, pairwise comparisons see **inconsistent versions**, breaking transitivity. Snapshots freeze the inputs for a single ordering pass.

### 21.2. Never Log Inside a Comparator

Comparators run an engine-determined number of times in an internal order. Logging or auditing inside them depends on comparison count and sort algorithm rather than domain items. To audit final order, emit **one post-sort event** in the shell with appropriate data-protection policies.

### 21.3. Multi-Source Consistency Windows

If status is fetched at `t0` and priority at `t1`, policy must define whether that skew is acceptable. Pure comparators cannot cure **stale snapshots**; that belongs in boundary orchestration.

## 22. Practical Complexity and Performance

For `n` elements and pure comparators:

| Operation | Typical Estimate | What to Measure |
| --- | --- | --- |
| Array copy | O(n) | Allocation and temporary memory |
| Comparison sort | O(n log n) typical | Comparator call count, input distribution |
| M comparators in a chain | At most M checks per pair | Tie frequency at each key |
| O(1) projection | Usually light, called repeatedly | Callback overhead / JIT inlining |
| Expensive projection | Can dominate runtime | Compute once and cache |
| Locale name comparison | Depends on length and locale | Sort-key vs. collation cost |
| Full ID tie-break | Can add final-key checks | Trade-off for deterministic order |

### 22.1. Lexicographic Short-Circuit Advantage

If most pairs differ on `status`, then `byPriority`, `byDueDate`, `byOwner`, and `byId` **rarely run**. If most share status and priority, later keys execute more frequently. Runtime depends heavily on **data distribution**, not just comparator count.

### 22.2. Partial Ordering Often Avoids Full Sorting

When only the **top 10 urgent tasks** out of millions are needed, a full O(n log n) sort may be wasteful. Under proper conditions, a heap/top-k pass in O(n log k) or a selection algorithm fits better. Even then, **keep the contract-compliant comparator** and tie-breakers if deterministic top-k output is required.

### 22.3. Benchmarks Must Preserve Semantics

Never pit Implementation A (full status/priority/due/owner/id ordering) against Implementation B (priority-only) and claim B is faster. They solve different specs.

For fair evaluation:
- Identical datasets and expected outputs.
- Verified non-mutation of inputs when contracted.
- Measure both runtime and allocations.
- Include warmup, multiple iterations, variance, and runtime metadata.
- Test varying sizes and tie-rate distributions.

### 22.4. Microbenchmarks Differ from End-to-End Latency

If DB/API calls consume 90% of request time, doubling comparator speed barely moves total latency. **Optimize genuine hotspots** revealed by profiling, not whatever `sort` chain looks visually busy.

## 23. Complete TypeScript Program: Task-Board Ordering Rules

The program below brings together:

- Numeric, string, locale, and nullable comparators.
- Projection `compareBy`, composition `compareChain`, and reversal `reversed`.
- Business rank tables for status and priority.
- Earlier due dates first, missing due dates last.
- Owner name collation and ID tie-breaking.
- Boundary decoding from `unknown` with real calendar validation for ISO dates.
- Non-mutating `sortCopy` compared against a manually derived oracle.
- Comparator law checks, null cases, single-key reversal, and input immutability checks.
- Cached-key sorting producing the **exact same value ordering**.

Save in `SortCompositionDemo.ts`; compile with strict TypeScript targeting ES2020 or higher. Zero external libraries needed.

```ts
type Comparator<T> = (left: T, right: T) => number;
type Projection<T, K> = (value: T) => K;

function sign(value: number): -1 | 0 | 1 {
  if (!Number.isFinite(value)) {
    throw new RangeError("Comparator returned non-finite number");
  }

  return value < 0 ? -1 : value > 0 ? 1 : 0;
}

function compareFinite(a: number, b: number): number {
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new RangeError("Only finite numbers supported");
  }

  return a < b ? -1 : a > b ? 1 : 0;
}

function compareCodeUnit(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareBy<T, K>(
  project: Projection<T, K>,
  compareKey: Comparator<K>
): Comparator<T> {
  return (a, b) => compareKey(project(a), project(b));
}

function reversed<T>(
  compare: Comparator<T>
): Comparator<T> {
  return (a, b) => compare(b, a);
}

function compareChain<T>(
  ...comparators: readonly Comparator<T>[]
): Comparator<T> {
  return (a, b) => {
    for (const compare of comparators) {
      const result = compare(a, b);

      if (result !== 0) {
        return result;
      }
    }

    return 0;
  };
}

function nullsLast<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return 1;
    if (b === null) return -1;
    return compare(a, b);
  };
}

function sortCopy<T>(
  input: readonly T[],
  compare: Comparator<T>
): T[] {
  return [...input].sort(compare);
}

function sortByCachedKey<T, K>(
  values: readonly T[],
  project: Projection<T, K>,
  compareKey: Comparator<K>
): T[] {
  const decorated = values.map((value, index) => ({
    value,
    index,
    key: project(value)
  }));

  decorated.sort((a, b) => {
    const first = compareKey(a.key, b.key);

    return first !== 0
      ? first
      : compareFinite(a.index, b.index);
  });

  return decorated.map(item => item.value);
}

type Status = "OPEN" | "BLOCKED" | "CLOSED";
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

type Ticket = Readonly<{
  id: string;
  status: Status;
  priority: Priority;
  dueDate: string | null;
  owner: string;
}>;

const STATUS_RANK: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};

const PRIORITY_RANK: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};

const collator = new Intl.Collator("vi", {
  usage: "sort",
  sensitivity: "variant",
  numeric: true
});

const compareOwner: Comparator<string> = (a, b) =>
  collator.compare(a, b);

const byStatus: Comparator<Ticket> = compareBy(
  t => STATUS_RANK[t.status],
  compareFinite
);

const byPriority: Comparator<Ticket> = compareBy(
  t => PRIORITY_RANK[t.priority],
  compareFinite
);

const byDueDate: Comparator<Ticket> = compareBy(
  t => t.dueDate,
  nullsLast(compareCodeUnit)
);

const byOwner: Comparator<Ticket> = compareBy(
  t => t.owner,
  compareOwner
);

const byId: Comparator<Ticket> = compareBy(
  t => t.id,
  compareCodeUnit
);

const ticketOrder = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);

type TicketSortKey = Readonly<{
  statusRank: number;
  priorityRank: number;
  dueDate: string | null;
  owner: string;
  id: string;
}>;

function ticketKey(t: Ticket): TicketSortKey {
  return {
    statusRank: STATUS_RANK[t.status],
    priorityRank: PRIORITY_RANK[t.priority],
    dueDate: t.dueDate,
    owner: t.owner,
    id: t.id
  };
}

const compareTicketKeys: Comparator<TicketSortKey> =
  compareChain(
    compareBy((k: TicketSortKey) => k.statusRank, compareFinite),
    compareBy((k: TicketSortKey) => k.priorityRank, compareFinite),
    compareBy((k: TicketSortKey) => k.dueDate, nullsLast(compareCodeUnit)),
    compareBy((k: TicketSortKey) => k.owner, compareOwner),
    compareBy((k: TicketSortKey) => k.id, compareCodeUnit)
  );

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Readonly<{ ok: true; value: T }> {
  return { ok: true, value };
}

function err<E>(error: E): Readonly<{ ok: false; error: E }> {
  return { ok: false, error };
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

// Validate actual ISO calendar date, not just string syntax.
function isIsoDate(value: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);

  if (match === null) {
    return false;
  }

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);

  if (year < 1 || month < 1 || month > 12) {
    return false;
  }

  const leap = year % 4 === 0
    && (year % 100 !== 0 || year % 400 === 0);

  const daysInMonths = [
    31, leap ? 29 : 28, 31, 30, 31, 30,
    31, 31, 30, 31, 30, 31
  ];

  return day >= 1 && day <= daysInMonths[month - 1];
}

type DecodeIssue =
  | "INVALID_OBJECT"
  | "INVALID_ID"
  | "INVALID_STATUS"
  | "INVALID_PRIORITY"
  | "INVALID_OWNER"
  | "INVALID_DUE_DATE";

function decodeTicket(input: unknown): Result<Ticket, DecodeIssue> {
  if (!isRecord(input)) {
    return err("INVALID_OBJECT");
  }

  const { id, status, priority, dueDate, owner } = input;

  if (typeof id !== "string" || id.trim() === "") {
    return err("INVALID_ID");
  }

  if (
    status !== "OPEN"
    && status !== "BLOCKED"
    && status !== "CLOSED"
  ) {
    return err("INVALID_STATUS");
  }

  if (
    priority !== "URGENT"
    && priority !== "HIGH"
    && priority !== "NORMAL"
    && priority !== "LOW"
  ) {
    return err("INVALID_PRIORITY");
  }

  if (typeof owner !== "string" || owner.trim() === "") {
    return err("INVALID_OWNER");
  }

  if (
    dueDate !== null
    && (
      typeof dueDate !== "string"
      || !isIsoDate(dueDate)
    )
  ) {
    return err("INVALID_DUE_DATE");
  }

  return ok({ id, status, priority, dueDate, owner });
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

// O(n^3): strictly for small test sets.
function checkComparatorLaws<T>(
  values: readonly T[],
  compare: Comparator<T>
): void {
  for (const a of values) {
    check(sign(compare(a, a)) === 0,
      "Reflexivity failed");

    for (const b of values) {
      check(
        sign(compare(a, b)) === -sign(compare(b, a)),
        "Sign antisymmetry failed"
      );

      for (const c of values) {
        if (compare(a, b) <= 0 && compare(b, c) <= 0) {
          check(compare(a, c) <= 0,
            "Transitivity failed");
        }
      }
    }
  }
}

function runDemo(): void {
  const tickets: readonly Ticket[] = [
    {
      id: "T-104",
      status: "OPEN",
      priority: "HIGH",
      dueDate: "2026-12-12",
      owner: "Bình"
    },
    {
      id: "T-102",
      status: "OPEN",
      priority: "URGENT",
      dueDate: null,
      owner: "An"
    },
    {
      id: "T-107",
      status: "BLOCKED",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "Cường"
    },
    {
      id: "T-101",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "Bình"
    },
    {
      id: "T-103",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "An"
    },
    {
      id: "T-105",
      status: "CLOSED",
      priority: "LOW",
      dueDate: null,
      owner: "Dung"
    },
    {
      id: "T-106",
      status: "OPEN",
      priority: "HIGH",
      dueDate: "2026-12-09",
      owner: "Ánh"
    },
    {
      id: "T-108",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "An"
    }
  ];

  const inputOrder = tickets.map(t => t.id).join(",");

  const sorted = sortCopy(tickets, ticketOrder);
  const ids = sorted.map(t => t.id).join(",");

  // Precomputed oracle following the 5 rules.
  const expected =
    "T-103,T-108,T-101,T-102,T-106,T-104,T-107,T-105";

  check(ids === expected, "Task board order mismatch");
  check(
    tickets.map(t => t.id).join(",") === inputOrder,
    "sortCopy mutated input"
  );

  // Ticket objects are reused; outer array is fresh.
  check(sorted !== tickets, "Must allocate a new array");
  check(sorted[0] === tickets[4],
    "Elements remain shared immutable references");

  // Cached key yields the exact same value order.
  const cached = sortByCachedKey(
    tickets, ticketKey, compareTicketKeys
  );

  check(
    cached.map(t => t.id).join(",") === expected,
    "Cached-key ordering mismatch"
  );

  // Null-last rule in both directions.
  const asc = nullsLast(compareCodeUnit);
  const descKeepNullLast = nullsLast(reversed(compareCodeUnit));

  check(asc("2026-12-09", "2026-12-12") < 0,
    "Earlier date must come first");
  check(asc(null, "2026-12-12") > 0,
    "null must be last");
  check(descKeepNullLast("2026-12-09", "2026-12-12") > 0,
    "Later date first when descending");
  check(descKeepNullLast(null, "2026-12-12") > 0,
    "Descending yet null stays last");

  // Reversing whole chain DIFFERS from reversing priority alone.
  const reverseAll = sortCopy(tickets, reversed(ticketOrder));
  check(reverseAll[0].id === "T-105",
    "Reversing full order brings CLOSED/LOW to front");

  const priorityDescOnly = compareChain(
    byStatus,
    reversed(byPriority),
    byDueDate,
    byOwner,
    byId
  );
  const changed = sortCopy(tickets, priorityDescOnly);
  check(changed[0].priority === "HIGH",
    "Reversing priority alone inside OPEN group");

  // Boundary validation for unknown payloads.
  const parsed = decodeTicket({
    id: "T-200",
    status: "OPEN",
    priority: "NORMAL",
    dueDate: "2028-02-29",
    owner: "An"
  });

  check(parsed.ok && parsed.value.id === "T-200",
    "Must accept valid leap day");

  const invalid = decodeTicket({
    id: "T-X",
    status: "OPEN",
    priority: "HIGH",
    dueDate: "2026-02-30",
    owner: "An"
  });

  check(!invalid.ok && invalid.error === "INVALID_DUE_DATE",
    "Must reject non-existent calendar date");

  check(!isIsoDate("2026-02-29"),
    "2026 is not a leap year");
  check(isIsoDate("2028-02-29"),
    "2028 is a leap year");

  // Small property checks: comparator laws.
  checkComparatorLaws(tickets, ticketOrder);

  // Permuting source order does not alter output thanks to unique IDs.
  const permuted = [...tickets].reverse();

  check(
    sortCopy(permuted, ticketOrder)
      .map(t => t.id).join(",") === expected,
    "Not input-order independent despite unique IDs"
  );

  console.log("PASS: projection, comparison, ordering and laws");
  console.log("Sorted IDs: " + ids);
  console.log("Original IDs: " + inputOrder);
}

runDemo();
```

Expected output:

```text
PASS: projection, comparison, ordering and laws
Sorted IDs: T-103,T-108,T-101,T-102,T-106,T-104,T-107,T-105
Original IDs: T-104,T-102,T-107,T-101,T-103,T-105,T-106,T-108
```

### 23.1. Why Can This Program Be Tested Independently?

- `STATUS_RANK`/`PRIORITY_RANK` encode business policies explicitly.
- `compareBy` lifts key comparators onto `Ticket` without modifying values.
- `compareChain` invokes later criteria **only on ties**.
- `nullsLast` separates missing dates from valid dates.
- `collator` expresses Vietnamese name-sorting policy explicitly.
- `byId` ensures reproducible order across unique IDs.
- `sortCopy` preserves the source array untouched.
- `decodeTicket` validates schema and ISO dates at the boundary.
- `checkComparatorLaws` verifies laws over a **finite test input**, without proving correctness for all possible datasets.
- `sortByCachedKey` demonstrates computing projections once when needed.

### 23.2. Explicitly Noted Limitations

- Sample `Ticket` objects hold only primitives/strings/null; nested mutable objects are not modeled.
- `Readonly<Ticket>` does not make runtime objects immutable if callers retain mutable aliases.
- `Intl.Collator` can depend on locale/ICU configuration; ID tie-breaking resolves name ties under the chosen environment.
- `decodeTicket` reports one error at a time in validation order; batch imports needing all errors require an accumulating validator.
- The program does not check for **duplicate IDs** across the list; validate uniqueness at the boundary if needed.
- Lexicographic ISO date ordering only holds within a **consistent date format and calendar system**.
- No real performance benchmarking is included; cached-key sorting allocates wrapper entries and should only be picked after workload profiling.
- `sortCopy` does not guarantee correctness if comparators read mutable state or cause side effects.
- The program does no I/O; `console.log` runs strictly at the end of the demo.

## 24. Checks to Have Before Shipping a Comparator to Production

Comparators are frequently shared across UI tables, exports, reports, and batch jobs; write thorough tests.

### 24.1. Hand-Computed Expected Oracles

Construct a small dataset covering:
- Distinct statuses.
- Distinct priorities within the same status.
- Distinct due dates within the same priority.
- A `null` due date case.
- Distinct owners on the same date.
- Distinct IDs tying on all earlier keys.

Determine **expected order upfront** from the spec, never by copying `sort`'s first run.

### 24.2. Testing Comparator Laws

On finite datasets, verify:

```text
sign(c(a,a)) = 0
sign(c(a,b)) = -sign(c(b,a))
c(a,b) <= 0 && c(b,c) <= 0 ⇒ c(a,c) <= 0
```

Also verify repeated calls on the same pair give identical results, especially if caches, clocks, or external state could creep in.

### 24.3. Permutation Property

When the final comparator uses a unique key:

```text
sort(permutation(xs), order) == sort(xs, order)
```

comparing **ID order**, assuming identical Ticket sets with unique IDs. Without a unique tie-breaker, this property **need not hold** because stable sorting preserves input order on ties.

### 24.4. Non-Interference Property

`sortCopy(xs,c)` must neither reorder `xs` nor mutate its elements. Record an ID snapshot, deep-freeze inputs in tests where practical, and assert original elements remain intact before and after.

### 24.5. Mutation Tests

Intentionally mutate:
- `statusRank.OPEN = 0` to `2`.
- `nullsLast` to `nullsFirst`.
- Drop `byId`.
- Reverse `byPriority`.
- Call `.sort` directly on the caller's array.

A strong test suite must catch every one of those contract violations.

### 24.6. Testing Small Building-Block Comparators

Test `compareFinite` on negative numbers, zero, positive numbers, and non-finite inputs; test `nullsLast` on null/null, null/date, and date/date; test `compareOwner` on representative name pairs per locale policy.

### 24.7. Separate Performance Benchmarks from Unit Tests

Never treat "runs in 2 ms on the author's laptop" as a quality guarantee. Proper comparator benchmarks require **warmup, variance tracking, environment notes, representative data, and identical outputs**.

## 25. Common Confusions Around Projection and Comparator Composition

1. **"A projection sorts the list automatically."** Wrong: projection extracts a key; comparators define order; `sort` executes it.
2. **"`compareBy` only needs a key selector."** No: you also need an ordering on that key or an explicitly specified default comparator.
3. **"Higher-order functions are always pure."** Not if passed callbacks read or mutate hidden state.
4. **"A comparator can return a boolean."** No—contracts require negative/zero/positive numbers.
5. **"Using `a-b` is always safe."** Not with `NaN`, infinity, or extreme ranges.
6. **"`cmp(a,b)=0` implies `a===b`."** No: it means equality with respect to the selected comparison keys only.
7. **"A comparator can return random values."** No: sorting relies on consistent ordering.
8. **"Transitivity only matters in mathematics."** False: sorting algorithms depend on consistent ordering relations.
9. **"`thenBy` adds two comparator results."** False: secondary criteria run only when primary criteria tie.
10. **"`thenBy(a,b)` equals `thenBy(b,a)`."** False: priority precedence changes.
11. **"Reversing a composed comparator only reverses its first key."** False: `reversed(compareChain(...))` reverses the entire relation.
12. **"Reversing `nullsLast` keeps null at the end."** False: you must reverse the non-null comparator **before** wrapping in `nullsLast`.
13. **"Sorting enum names matches business order."** No: statuses and priorities need explicit rank mappings.
14. **"`undefined` and `null` always mean the same thing."** No: depends on schema and boundary rules.
15. **"Any string matching `YYYY-MM-DD` is a valid date."** No: `"2026-02-30"` does not exist.
16. **"Lexicographically comparing two timestamps with different offsets gives chronological order."** No: normalize to instants first.
17. **"UTF-16 order sorts Vietnamese names naturally."** No: locale collation policies are required.
18. **"`Intl.Collator` produces identical order across every ICU version."** Do not assume that when strict cross-environment reproducibility is needed.
19. **"Stable sorting makes output independent of input order."** False: ties preserve original relative input order.
20. **"Adding an ID tie-breaker removes the need to validate ID uniqueness."** Insufficient if duplicate IDs can exist.
21. **"`sort` always returns a new array."** False: it mutates the array in place.
22. **"`toSorted` exists in every JavaScript runtime."** No: verify ES2023 support first.
23. **"Copying an array deep-copies all Tickets."** False: elements still share references.
24. **"`Readonly` alone guarantees runtime immutability."** No: TypeScript enforces `Readonly` only at compile time.
25. **"Passing an async comparator to `sort` automatically awaits it."** False: `sort` requires synchronous numbers.
26. **"It's fine to query the DB inside a comparator because it only runs a few times."** False: call counts/order are not contracts; it introduces I/O and inconsistency.
27. **"Using `Date.now()` inside a comparator does not hurt correctness."** It can violate consistency across comparisons.
28. **"Caching keys is always faster."** No: wrapper allocations can outweigh cheap projections.
29. **"A `compareBy` projection runs at most once per Ticket."** False: comparators may re-project items many times during sorting.
30. **"Top-k always requires a full sort."** No: selection/heap strategies avoid full sorting on large inputs.
31. **"Testing one sample array proves all comparator laws."** False: finite tests raise confidence but do not prove universality.
32. **"Invalid data can simply fall back to a default rank."** Dangerous if it masks corrupt inputs; adopt explicit error policies.
33. **"Comparator composition means weighted-sum scoring."** No: lexicographic ordering differs from weighted totals.
34. **"Multiple small comparators are always harder to maintain than one big function."** Not true: naming, contracts, and targeted tests lower cognitive load.
35. **"Matching one output lets you swap sort engines freely."** No: check stability semantics, edge cases, types, and performance.
36. **"Functor/Monad mastery is required to compose comparators."** No: `compareBy` and `thenBy` work directly; `contramap` simply explains the algebraic pattern.

## 26. Practice Exercises

**Exercise 1 — Concepts.** Distinguish projection, comparator, and sort via function types. Why is `compareBy` a higher-order function?

**Exercise 2 — Basics.** Write `compareNumbers` returning negative/zero/positive for two finite numbers without subtraction.

**Exercise 3 — Projection.** Given `type Book={title:string,pages:number}`, write an ascending page comparator using `compareBy`.

**Exercise 4 — Derived Keys.** Write a comparator on `Book` by `title` length, breaking ties with ascending code-unit order on `title`.

**Exercise 5 — Criterion Order.** Two tasks: A is URGENT due Dec 20; B is HIGH due Dec 08. When priority precedes due date, which comes first? What if criterion order swaps?

**Exercise 6 — `thenBy`.** Why can `byPrice(a,b)+bySku(a,b)` fail? Give a concrete example using `-1` and `+1`.

**Exercise 7 — Laws.** Explain reflexivity, sign antisymmetry, and transitivity. Write checks over the numbers `1, 2, 3`.

**Exercise 8 — Identity.** What role does an always-zero comparator play with `thenBy`/`compareChain`?

**Exercise 9 — Composition.** Why are `thenBy(thenBy(a,b),c)` and `thenBy(a,thenBy(b,c))` equivalent for pure comparators, while `thenBy(a,b)` and `thenBy(b,a)` are not?

**Exercise 10 — Reversing a Single Criterion.** Write a comparator for price descending and SKU ascending. Why not `reversed(compareChain(byPrice,bySku))`?

**Exercise 11 — Rank.** Map `OPEN/BLOCKED/CLOSED` to ranks matching the spec. What happens if you sort the strings directly?

**Exercise 12 — Nulls.** Write `nullsLast` for string dates. Compare `null` vs. `"2026-12-09"`, `null` vs. `null`, and two non-null dates.

**Exercise 13 — Descending Dates with Null Last.** Build a comparator sorting dated tasks newest-first while keeping `null` last. Point out the buggy alternative.

**Exercise 14 — Calendar Dates.** `"2026-02-30"` matches the digit pattern, yet is it valid? Why validate before sorting?

**Exercise 15 — Timezones.** How can lexicographically comparing `"2026-01-01T00:00:00Z"` and `"2026-01-01T07:00:00+07:00"` misrepresent chronological order?

**Exercise 16 — Locale.** Why is `a<b` insufficient for Vietnamese names? Choose and describe an `Intl.Collator("vi", ...)` configuration.

**Exercise 17 — Stable Sort.** If two items share price yet differ in ID, what does stable sorting by price alone do? How do you make output independent of input order?

**Exercise 18 — Preserving Input.** Write `sortCopy` and test that the input array keeps its original element order after sorting.

**Exercise 19 — Aliasing.** Does `sortCopy` clone `Ticket` objects? What risk arises if `Ticket` contains `tags: string[]`?

**Exercise 20 — Nested Projection.** Given `Employee.profile.department.code`, write a named projection and a comparator by code.

**Exercise 21 — Contramap.** Given `f:A→B` and `g:B→C`, state the composition law for `compareBy` over `f` and `g`.

**Exercise 22 — Cached Keys.** When `project(item)` is very expensive, explain how decorate–sort–undecorate cuts projection calls and what allocation trade-off it introduces.

**Exercise 23 — Async.** Why is `sort(async (a,b)=>...)` invalid? How should sorting work when sort keys must be fetched from an API?

**Exercise 24 — Complexity.** If `n` is huge yet only the top 10 are needed, why is a full sort wasteful? Compare typical O(n log n) full sort vs. O(n log k) top-k heap complexity.

**Exercise 25 — Testing Laws.** Design tests verifying comparator transitivity on a small Ticket set, null handling, tie-breaking, and independence from input permutations.

**Exercise 26 — Capstone.** Given the 8 Tickets in Section 23, hand-compute their order by status, priority, dueDate, owner, and ID; explain why `T-102` (URGENT with `null` dueDate) follows the three dated URGENT tasks yet precedes all HIGH tasks.

### Answer Key Hints

- **Exercise 1:** Projection `T→K` extracts keys; comparator `(K,K)→number` orders keys; `sort` uses a comparator to yield a sorted collection. `compareBy` takes two functions and returns a new function.
- **Exercise 2:** `return a < b ? -1 : a > b ? 1 : 0` after rejecting `NaN`/infinities per contract.
- **Exercise 3:** `compareBy((b:Book)=>b.pages,compareFinite)`.
- **Exercise 4:** `compareChain(compareBy(b=>b.title.length, compareFinite),compareBy(b=>b.title,compareCodeUnit))` with proper `Book` type annotations.
- **Exercise 5:** A precedes B when priority outranks due date; B precedes A when due date outranks priority.
- **Exercise 6:** `-1 + 1 = 0` erases the price criterion's decision; apply secondary criteria **only on ties**.
- **Exercise 7:** `cmp(a,a)=0`, `cmp(a,b)` flips sign when swapped, and `a≤b≤c⇒a≤c`. Loop over pairs/triples in `[1,2,3]`.
- **Exercise 8:** An always-zero comparator acts as the identity element: `thenBy(alwaysEqual,c)` and `thenBy(c,alwaysEqual)` behave identically to `c`.
- **Exercise 9:** Parenthesization never changes which criterion is non-zero first; swapping `a`/`b` changes **which criterion takes precedence**.
- **Exercise 10:** `compareChain(reversed(byPrice),bySku)`. Reversing the whole chain also reverses SKU tie-breaking.
- **Exercise 11:** `OPEN:0,BLOCKED:1,CLOSED:2`; sorting raw strings gives alphabetical order rather than business order.
- **Exercise 12:** `null` vs. date returns positive; `null`/`null` returns `0`; two dates delegate to the non-null comparator.
- **Exercise 13:** `nullsLast(reversed(compareCodeUnit))`; `reversed(nullsLast(compareCodeUnit))` is wrong because it moves `null` first.
- **Exercise 14:** Invalid, since February 2026 has no day 30; regex pattern matching alone cannot validate calendar dates.
- **Exercise 15:** Both strings denote the exact same instant with different textual representations; parse/normalize to UTC instants first.
- **Exercise 16:** UTF-16 order is not Vietnamese collation; e.g. `new Intl.Collator("vi",{usage:"sort",sensitivity:"variant",numeric:true})`.
- **Exercise 17:** Stable sorting keeps input order for equal-priced items; append a unique ID tie-breaker for input-independent ordering.
- **Exercise 18:** `const out=[...input].sort(compare)`; compare input ID lists before/after sorting and check against expected output.
- **Exercise 19:** No, only a new array; element references remain shared. Mutable nested `tags` can mutate through aliases in both arrays.
- **Exercise 20:** `departmentCode=(e:Employee)=>e.profile.department.code`; `compareBy(departmentCode,compareCodeUnit)`.
- **Exercise 21:** `compareBy(f,compareBy(g,compareC))` is value-equivalent to `compareBy(g∘f,compareC)`.
- **Exercise 22:** Instead of O(n log n) projection calls, decorate runs O(n) projections, trading O(n) wrapper/key memory and an extra map pass.
- **Exercise 23:** `sort` requires synchronous numbers; fetch keys in the shell upfront, snapshot them, and sort with a pure comparator.
- **Exercise 24:** For small `k`, a top-k heap runs near O(n log k) compared to O(n log n) full sort; still define tie-breakers and measure overhead.
- **Exercise 25:** Run triple nested loops on a small set for transitivity, test null/date pairs and distinct-ID pairs; permuting input must preserve ID order when IDs are unique.
- **Exercise 26:** `T-103, T-108, T-101, T-102, T-106, T-104, T-107, T-105`. The three URGENT tasks due Dec 09 precede the undated URGENT task; all OPEN+URGENT tasks still precede OPEN+HIGH tasks.

## Conclusion

**Combining projections, comparators, and ordering rules** is a practical application of **function composition and higher-order functions**. A projection `T→K` extracts business keys from objects; a comparator establishes a principled ordering over keys; `compareBy` lifts comparators along projections; `thenBy`/`compareChain` combine criteria without **losing earlier precedence**.

Details like **missing dates, per-key ascending/descending direction, Vietnamese locale rules, stable sorting, and ID tie-breakers** are not cosmetic—they decide correctness. Sound comparators must be **pure, consistent, and transitive**, operate over validated data, and refrain from side effects like DB calls, clock reads, or randomness. When sorting, copy arrays when input mutation is forbidden, remembering that array shallow copies do not deep-copy elements.

In production systems, favor **small named comparators, spec-aligned composition order, oracle/law/boundary tests, and realistic workload benchmarks**. Cache projections only when extraction costs genuinely justify the extra allocation. The aim is not cramming in maximum combinators, but **turning sorting policy into a composable function structure that stays readable, verifiable, and safe to evolve alongside business contracts**.
