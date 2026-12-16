# Initial Value and the Role of the Result on Empty Collections

In functional programming, a **fold** transforms a collection of elements into an accumulated result: total revenue, product, concatenated string, statistical state, grouped table, and so on. When calling `reduce` or writing a recursive fold function, developers often focus on the combining operation while easily overlooking the **initial value** (*seed*). In practice, this value determines the type of the accumulated state, how the algorithm handles the first element, and especially **the result when the input is empty**.

This lesson belongs to the **Folds and Aggregation** chapter of the **FUNCTIONAL_PROGRAMMING** module. You will learn how to choose an initial value based on the meaning of the operation, distinguish an **identity element** from an arbitrary starting value, understand cases where no result exists, and situate folding within the model of pure functions, immutable data, and computation composition.

## 1. What Is a Fold and Where Does the Seed Participate?

Consider a list of payments `[120, 80, 200]` (in thousands of VND). To sum total revenue, we start with `0`, then add each element one by one:

```text
seed = 0
  |
  v
0 + 120 = 120
      |
      v
120 + 80 = 200
      |
      v
200 + 200 = 400  --> result
```

In TypeScript:

~~~ts
const amounts: readonly number[] = [120, 80, 200];

const total = amounts.reduce(
  (accumulator, amount) => accumulator + amount,
  0 // Initial value (seed).
);

console.log(total); // 400
~~~

The general signature of `reduce` when providing a seed is:

~~~ts
// A: element type; B: result / accumulator type.
function fold<A, B>(
  items: readonly A[],
  reducer: (accumulator: B, item: A) => B,
  initial: B
): B {
  let accumulator = initial;

  for (const item of items) {
    accumulator = reducer(accumulator, item);
  }

  return accumulator;
}
~~~

Key point: **`initial` is already a value belonging to the accumulated result**, even before any element is traversed. For a *left fold*, we can picture:

\[
\operatorname{foldl}(f,z,[x_1,x_2,\ldots,x_n])
=f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

Here, `z` is the seed and `f` is the function taking the accumulated state together with a new element. Allowing `A` and `B` to differ lets us turn a list of objects into a number, a statistical record, or another structure.

## 2. When the Input Is Empty, What Must Fold Return?

When `items = []`, the loop executes zero times; therefore:

\[
\operatorname{foldl}(f,z,[]) = z
\]

This is a defining property of a seeded fold, not an exceptional case:

~~~ts
const empty: readonly number[] = [];

console.log(empty.reduce((sum, x) => sum + x, 0)); // 0
console.log(empty.reduce((p, x) => p * x, 1));    // 1
~~~

The result `0` or `1` does not come from the empty data. It comes from **the value the programmer chose before processing the data**.

Consequently, when designing a fold, you must answer two questions:

1. If there are no elements, what output is meaningful for the problem?
2. Does that value combine properly with elements that appear afterward?

For instance, total revenue for **a genuinely empty set of transactions** can usually be `0`; whereas the **average price of an empty set** has no valid numeric value. The two answers differ even though both use `reduce`.

## 3. Identity Element: A Seed Matching the Combining Operation

If accumulation is based on a binary operation \(\oplus\) over the same set of values, the **identity element** `e` satisfies:

\[
e \oplus x = x \quad \text{and} \quad x \oplus e = x
\]

In other words, combining with `e` leaves `x` unchanged.

| Combining operation | Example | Identity element | Fold when empty |
| --- | --- | --- | --- |
| Numeric sum | `a + b` | `0` | `0` |
| Numeric product | `a * b` | `1` | `1` |
| String concatenation | `a + b` | `""` | `""` |
| List concatenation | `a.concat(b)` | `[]` | `[]` |
| Logical OR | `a || b` | `false` | `false` |
| Logical AND | `a && b` | `true` | `true` |

Standalone examples:

~~~ts
const values: readonly number[] = [2, 3, 4];
const labels: readonly string[] = ["A", "B", "C"];
const flags: readonly boolean[] = [true, false, true];

const sum = values.reduce((a, b) => a + b, 0);          // 9
const product = values.reduce((a, b) => a * b, 1);      // 24
const text = labels.reduce((a, b) => a + b, "");         // "ABC"
const any = flags.reduce((a, b) => a || b, false);      // true
const all = flags.reduce((a, b) => a && b, true);       // false
~~~

Choosing the wrong seed can produce the wrong result even on non-empty sets:

~~~ts
const nums: readonly number[] = [2, 3, 4];

nums.reduce((a, b) => a * b, 0); // 0: wrong if the goal is the product 24.
nums.reduce((a, b) => a * b, 1); // 24: correct.
~~~

`0` is the identity element for addition, but it is the **absorbing element** for multiplication (`0 * x = 0`). Thus, there is no single "default seed" that works for every fold.

### Why Is `every([])` `true` While `some([])` Is `false`?

These two functions can be understood as two logical folds:

~~~ts
const allSatisfied = (xs: readonly boolean[]): boolean =>
  xs.reduce((acc, x) => acc && x, true);

const anySatisfied = (xs: readonly boolean[]): boolean =>
  xs.reduce((acc, x) => acc || x, false);

console.log(allSatisfied([])); // true
console.log(anySatisfied([])); // false

console.log([].every(() => false)); // true
console.log([].some(() => true));   // false
~~~

`true` is the identity for AND because `true && x === x`; `false` is the identity for OR because `false || x === x`. This is also the intuition behind **vacuous truth**: no element violates the condition "every element passes."

Results must be interpreted in context: if business rules require **at least one approver**, then `approvals.every(isApproved)` is insufficient; it must be combined with `approvals.length > 0`.

## 4. When Can a Fold Omit the Seed?

JavaScript allows calling `Array.prototype.reduce` without passing an initial value:

~~~ts
const data: readonly number[] = [10, 20, 30];

data.reduce((a, b) => a + b);    // 60.
data.reduce((a, b) => a + b, 0); // 60.
~~~

When the seed is omitted, JavaScript picks **the first present element** as the initial accumulator and starts invoking the callback from the next element. This creates two differences:

- With a single element, `reduce` immediately returns that element; the callback is not called.
- With an empty array (or a sparse array with no present elements), **there is no element to pick**, so `reduce` throws a `TypeError`.

~~~ts
const singleton: readonly number[] = [7];
const noNumbers: readonly number[] = [];

console.log(singleton.reduce((a, b) => a + b)); // 7.

// The following throws a TypeError at runtime:
// noNumbers.reduce((a, b) => a + b);
~~~

With an explicit seed, the callback is called once per present element visited, and an empty input returns the seed. With `reduce` on JavaScript arrays, empty slots in a *sparse array* are skipped; thus "number of elements" here means the number of indices actually holding values visited, not necessarily the `length` property.

**Practical guideline:** if a valid empty-collection result exists, usually pass an explicit seed. If the problem has no valid empty result, represent the possibility of absence via the type system or input validation checks, rather than accidentally relying on exceptions.

## 5. Not Every Aggregation Has a Valid Identity Element

### 5.1. Finding the Maximum: Empty Means "None"

Among finite real numbers, no finite number serves as the identity element for `max` across the entire real line. One could use `-Infinity` in extended numbers, but returning `-Infinity` as a real-world revenue figure is usually misleading.

Instead, we can use `null` to signify **no element**:

~~~ts
function maximum(
  numbers: readonly number[]
): number | null {
  return numbers.reduce<number | null>(
    (currentMax, n) =>
      currentMax === null || n > currentMax ? n : currentMax,
    null
  );
}

console.log(maximum([12, 8, 19])); // 19.
console.log(maximum([]));          // null.
~~~

This is a form of the **Option/Maybe** type: the result either has a value (`number`) or is absent (`null`). In languages with *algebraic data types*, this can be expressed explicitly as `Some(value)` or `None`.

For `min`, a similar approach applies. A seed like `0` would fail if the list contains all negative or all positive numbers depending on the comparison; it is not a universal neutral value for `max`/`min`.

### 5.2. Average: The Seed Is State, Not the Average

The arithmetic mean of an empty set is undefined because `sum / count` has a denominator of `0`. If you write `reduce` to sum and then divide by `length`, an empty set produces `NaN`.

Solution: fold to obtain **both sum and count**, then decide how to represent the empty set:

~~~ts
type Stats = Readonly<{
  sum: number;
  count: number;
}>;

function average(numbers: readonly number[]): number | null {
  const stats = numbers.reduce<Stats>(
    (acc, value) => ({
      sum: acc.sum + value,
      count: acc.count + 1
    }),
    { sum: 0, count: 0 }
  );

  return stats.count === 0
    ? null
    : stats.sum / stats.count;
}

console.log(average([10, 20, 30])); // 20.
console.log(average([]));           // null.
~~~

Here, `{ sum: 0, count: 0 }` is a **valid starting state** for computing statistics. The final output itself can be `null`. Do not confuse the **initial value of the accumulator** with the **final output after interpreting that state**.

We can also compose partial statistics from multiple groups: `combine({sum:a,count:m},{sum:b,count:n}) = {sum:a+b,count:m+n}`. This combining operation has `{sum:0,count:0}` as its identity element, which is very useful in parallel processing or partitioned aggregation.

## 6. A Seed Might Not Be an Identity Element

Every seeded fold defines a result for empty input; **not every seed is an identity element**.

For example, a report calculates total cost with a service opening fee of `15` units:

~~~ts
function totalCost(
  prices: readonly number[],
  openingFee: number
): number {
  return prices.reduce(
    (total, price) => total + price,
    openingFee
  );
}

console.log(totalCost([20, 30], 15)); // 65.
console.log(totalCost([], 15));       // 15.
~~~

Seed `15` means **a baseline cost already exists** before adding any items. This is the right choice **only if** the business actually charges the fee even when the cart has no items. If the fee applies only when there is at least one item, make that condition explicit:

~~~ts
function totalCostOnlyIfNonEmpty(
  prices: readonly number[],
  openingFee: number
): number {
  if (prices.length === 0) return 0;
  return prices.reduce((total, price) => total + price, openingFee);
}
~~~

Both functions share the same addition yet **differ in business rules for the empty set**. The seed is part of the behavioral contract, not a syntactic detail chosen arbitrarily.

### Empty Collections and Unprovided Data Are Two Different Cases

In real applications, `[]` typically means "queried successfully and found zero records." Conversely, `undefined`, a network error, or unloaded data may mean "it is unknown whether records exist." Conflating both via `input ?? []` easily leads to displaying `0` even though data was never successfully loaded.

State can be modeled explicitly with a discriminated union:

~~~ts
type RevenueResult =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "loaded"; amounts: readonly number[] };

function displayRevenue(state: RevenueResult): string {
  switch (state.kind) {
    case "loading":
      return "Loading";
    case "error":
      return "Cannot load: " + state.message;
    case "loaded":
      return String(
        state.amounts.reduce((sum, n) => sum + n, 0)
      );
  }
}
~~~

Only the `loaded` branch has grounds to conclude the total is `0` when `amounts` is empty.

## 7. Identity Element, Associativity, and Monoid

If a binary operation \(\oplus\) is both **associative** and has an **identity element** `e`, this pair forms a **Monoid**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

\[
e \oplus x = x = x \oplus e
\]

Three familiar examples: numbers with addition and seed `0`; strings with concatenation and seed `""`; lists with concatenation and seed `[]`.

These two properties deliver concrete benefits:

1. **Empty sets have a valid result:** return the identity element `e`.
2. **Partitions can be merged:** fold parts of the data first, then combine partial results while preserving meaning whenever the operation is genuinely associative.

Example processing independent payment batches:

~~~ts
const foldSum = (xs: readonly number[]): number =>
  xs.reduce((total, x) => total + x, 0);

const day1 = [100, 200];
const day2 = [50];

const entirePeriod = foldSum([...day1, ...day2]);
const combinedDays = foldSum(day1) + foldSum(day2);

console.log(entirePeriod); // 350.
console.log(combinedDays); // 350.
~~~

For safe integers, addition is meaningfully associative within the range under consideration. However, with IEEE 754 floating-point numbers, changing addition grouping can introduce rounding discrepancies; with very large integers, values can exceed safe integer limits. Therefore, algebraic properties must be applied with respect to **the specific data domain and numeric representation**, rather than assuming bit-for-bit identical results for all machine number types.

### Left Fold and Right Fold Are Not Always the Same

Fold order matters when the combining operation is **not associative**, such as subtraction:

~~~ts
const xs: readonly number[] = [1, 2, 3];

const left = xs.reduce(
  (acc, x) => acc - x,
  0
); // ((0 - 1) - 2) - 3 = -6.

const right = xs.reduceRight(
  (acc, x) => x - acc,
  0
); // 1 - (2 - (3 - 0)) = 2.
~~~

Both cases output `0` on an empty array, yet non-empty results differ. **A seed that defines the empty result does not automatically mean the operation is associative, or that left and right folds are interchangeable.** This distinction is crucial when optimizing, parallelizing, or writing recursive folds.

## 8. Immutability and Safety of Object-Containing Seeds

A seed may be an array, `Map`, statistics object, or a complex type. In such cases, we must pay attention to **ownership and state mutation**.

Example of an observably pure function creating a new result on each call:

~~~ts
function collectPaidIds(
  orders: readonly { id: string; paid: boolean }[]
): string[] {
  return orders.reduce<string[]>(
    (ids, order) =>
      order.paid ? [...ids, order.id] : ids,
    []
  );
}

console.log(collectPaidIds([])); // [].
~~~

This style creates a new array whenever an ID is added, so it neither alters the input list nor previous accumulators. However, `[...ids, order.id]` copies the array: if many elements are added, the cost can grow rapidly. You can use a locally mutable array with `push` and return it; what matters is **not exposing or reusing mutable state across calls**.

A common mistake is reusing **the same seed object** across multiple computations and mutating it in place:

~~~ts
const sharedSeed: string[] = [];

function collectUnsafe(ids: readonly string[]): string[] {
  return ids.reduce((acc, id) => {
    acc.push(id); // Mutates sharedSeed directly.
    return acc;
  }, sharedSeed);
}

collectUnsafe(["A"]);
console.log(collectUnsafe([])); // ["A"], not []!
~~~

An empty collection is supposed to return the seed, yet here the seed has been **polluted by state from the previous call**. This is an observable side effect that makes the result depend on execution history.

If you intentionally use local mutation for performance, create a fresh seed **inside each call**:

~~~ts
function collectSafe(ids: readonly string[]): string[] {
  return ids.reduce((acc, id) => {
    acc.push(id);
    return acc;
  }, [] as string[]);
}

console.log(collectSafe(["A"])); // ["A"].
console.log(collectSafe([]));    // [].
~~~

Although `acc.push` is mutation, the state is freshly created and does not leak outside until completion, so the function can remain pure at its observable boundary. In practice, design should balance ease of reasoning, data size, and allocation cost.

## 9. Process for Choosing a Seed When Designing a Fold

For a new aggregation, proceed in this order:

1. **Determine the accumulated state type and final result type:** are they the same? For example, computing an average requires `{sum,count}` before producing `number | null`.
2. **Determine the meaning of an empty set:** `0`, `1`, `true`, an empty list, or "no result"?
3. **Check the combining operation:** is the seed the identity of the operation, or just a business baseline value? Is it associative so grouping can change or run in parallel?
4. **Examine state and side effects:** is an array/object seed created fresh per call? Could it be mutated by the callback and inadvertently reused?
5. **Test at least three input groups:** empty, single-element, and multi-element (plus boundary or invalid cases per domain rules).

Quick reference table:

| Need | Recommended state/seed | Meaning when empty |
| --- | --- | --- |
| Total successfully loaded revenue | `0` | 0 units of revenue |
| Product of factors | `1` | Neutral value for multiplication |
| At least one valid element | `false` | No element satisfies condition |
| All elements valid | `true` | No counterexample element |
| Concatenating a string of names | `""` | Empty string |
| Result list | Fresh `[]` per call | Empty list |
| Finding maximum value | `null` or Option/Maybe | No maximum value |
| Computing average | `{sum:0,count:0}` | Empty state; output `null` |
| Grouping by key | Fresh `new Map()` per call | No groups |

## 10. Self-Check Exercises

**Exercise 1 — Fix the seed bug.** The following code returns `0` for any input. Why? Fix the seed so the product of `[2, 3, 4]` is `24` and the product of an empty array is `1`.

~~~ts
const multiplyAll = (xs: readonly number[]): number =>
  xs.reduce((result, x) => result * x, 0);
~~~

**Exercise 2 — Distinguish missing data.** A dashboard has three states: loading, loaded successfully with `[]`, and loaded successfully with `[0, 0]`. Which states allow concluding total revenue is `0`? Can we conclude the average of `[]` is `0`?

**Exercise 3 — Find the minimum element.** Write `minimum(xs: readonly number[]): number | null` using `reduce`. Test with `[]`, `[5]`, and `[5, -2, 9]`. Explain why `0` should not be used as the seed if finding the minimum of any number set.

**Exercise 4 — Business logic.** An empty list of approvers makes `every(isApproved)` return `true`. If the policy requires at least one approver **and** all of them approving, write the correct conditional expression.

**Check hints:** Exercise 1 change the seed to `1`; Exercise 2 only the two successfully loaded states allow concluding the sum is `0`, and the average of `[]` should be represented as having no value; Exercise 3 start with `null` and replace `null` with the first element when encountered; Exercise 4 use `approvals.length > 0 && approvals.every(isApproved)`.

---

**Takeaway:** the initial value is part of a fold's definition. On empty input, fold returns the seed itself; hence choosing the seed is a **decision about result semantics**, not merely a way to avoid errors when calling `reduce`. The seed can be the identity element of an associative operation, an initial statistical state, or an intentional baseline value. If an empty set has no valid result, represent absence instead of assigning an arbitrary number.
