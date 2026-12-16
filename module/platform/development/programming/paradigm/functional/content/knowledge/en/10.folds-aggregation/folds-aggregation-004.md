# Distinguishing Fold, Reduce, and Container-Mutating Accumulation

When learning *functional programming*, we frequently encounter a familiar operation: iterating over a dataset, updating an intermediate result after each element, and returning the final result. In theoretical literature, this operation is commonly called **fold**. In JavaScript/TypeScript, we typically perform it with the **`reduce`** method. However, using `reduce` does not mean the callback must be pure: the callback can still **mutate the accumulation container directly** (`push`, `set`, property assignment) or even modify the input data.

Three things must be distinguished: the **abstract model** (fold), the **concrete API** (reduce), and the **state management strategy** (creating a new accumulator versus mutating an existing container). Distinguishing them helps you read code accurately, control side effects, and choose an implementation appropriate for performance.

## Learning Objectives

After this lesson, you will be able to:

1. Describe fold in terms of an initial value, combining step, and result; understand why `Array.prototype.reduce()` is one implementation of a left fold.
2. Distinguish `foldLeft`/`foldRight`, `reduce`/`reduceRight`, the effect of initial values, and the empty-collection case.
3. Recognize the difference between immutable accumulation, mutating a **local accumulator**, and mutating **inputs or shared state**.
4. Write TypeScript examples aggregating data under both strategies, evaluating purity, reference sharing, and copying cost.
5. Choose `map`, `filter`, `reduce`, `for...of`, or another technique according to intent, avoiding an API merely because its syntax looks functional.

## 1. Fold Is the Model; reduce Is an API; Mutation Is a Choice

Given a sequence of elements `[x1, x2, ..., xn]`, a **left fold** starts from a `seed` value, then successively applies a combining function `step`:

```text
acc0 = seed
acc1 = step(acc0, x1)
acc2 = step(acc1, x2)
...
accn = step(acc(n-1), xn)
```

The result is `accn`. It is a *computation pattern*, independent of language and container structure: it can be used for summing, counting, string joining, statistics, building dictionaries, constructing trees, or carrying state while traversing data.

In JavaScript/TypeScript, `Array.prototype.reduce` implements a **left-to-right** traversal and threads the accumulator between steps:

```ts
const values = [4, 7, 2];

const sum = values.reduce(
  (accumulator, value) => accumulator + value,
  0,
);

console.log(sum); // 13
```

| Step | Element | `accumulator` before | `accumulator` after |
| --- | ---: | ---: | ---: |
| Initialization | — | — | 0 |
| 1 | 4 | 0 | 4 |
| 2 | 7 | 4 | 11 |
| 3 | 2 | 11 | 13 |

In this example, each step creates a new **numeric value**; no container is mutated directly. Yet `reduce` only specifies how to invoke the callback and pass its return value to the next iteration—**it does not force the callback to create a new object**.

| Concept | What question does it answer? | Nature |
| --- | --- | --- |
| Fold | "How is the result computed by folding elements?" | Abstract model of accumulation |
| `reduce` | "Which method on a JavaScript array is used?" | Array API, typically corresponding to left fold when `initialValue` is supplied |
| `reduceRight` | "In which direction is the array traversed?" | API traversing from last element to first |
| Immutable accumulation | "At each step, is a new accumulated value created?" | State management approach avoiding mutation of previous accumulators |
| Accumulation via mutation | "Is the current accumulation container mutated?" | Implementation strategy using `push`, `set`, property assignment, etc. |

**A `for...of` loop can still implement a fold** algorithmically. **A `reduce` call can still cause side effects**. Syntax and design style are two independent dimensions.

## 2. Element Types and Accumulator Types Can Differ

In a general fold, the element type is `A` and the accumulated result type is `B`:

```ts
function foldLeft<A, B>(
  items: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return items.reduce(step, seed);
}
```

Here `B` does not have to equal `A`. For example, the input is strings while the output is the total character count:

```ts
const words = ['fold', 'reduce', 'lambda'];

const length = foldLeft(
  words,
  0,
  (sum, word) => sum + word.length,
);

console.log(length); // 16
```

Or the input is numbers and the output is a statistics structure:

```ts
type Stats = Readonly<{ count: number; sum: number }>;

const stats = [4, 7, 2].reduce<Stats>(
  (acc, value) => ({
    count: acc.count + 1,
    sum: acc.sum + value,
  }),
  { count: 0, sum: 0 },
);

// { count: 3, sum: 13 }
const average = stats.count === 0 ? undefined : stats.sum / stats.count;
```

The step function here takes a `Stats` and a `number`, returning a new `Stats`. The accumulator type can carry richer information than each element type; that is one reason fold can perform multiple aggregations in a single pass.

### The Initial Value Is Not a Minor Detail

The `seed` value defines how **empty inputs** are handled and shapes the meaning of the entire fold:

```ts
const empty: number[] = [];

empty.reduce((sum, value) => sum + value, 0);          // 0
empty.reduce((product, value) => product * value, 1); // 1
empty.reduce((sum, value) => sum + value);             // TypeError
```

When **`initialValue` is omitted**, `reduce` uses the first *present* element of the array as the initial accumulated value and starts invoking the callback from the next element. On an empty array or one with no actual elements (a sparse array containing only "holes"), this call throws a `TypeError`. When `initialValue` is provided, the callback starts at the first present element, and an empty set produces `initialValue` itself.

This difference matters when accumulating into a type different from the element type: **pass `initialValue` explicitly** and choose an appropriate type `B`.

In algebra, many accumulations have an **identity element**, such as `0` for addition, `1` for multiplication, the empty string for string concatenation, and the empty list for list concatenation. An identity element makes folding an empty collection meaningful; however, not every combining operation has a suitable identity value.

## 3. Left Fold and Right Fold: Traversal Direction and Parameter Positions

Two common ways to fold are:

```text
foldLeft(step, z, [a, b, c])
= step(step(step(z, a), b), c)

foldRight(step, z, [a, b, c])
= step(a, step(b, step(c, z)))
```

The second expression uses the `step(item, acc)` convention, whereas the first uses `step(acc, item)`.

We can express both in JavaScript:

```ts
function foldLeft<A, B>(
  xs: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return xs.reduce(step, seed);
}

function foldRight<A, B>(
  xs: readonly A[],
  seed: B,
  step: (item: A, acc: B) => B,
): B {
  return xs.reduceRight((acc, item) => step(item, acc), seed);
}

const xs = [1, 2, 3];

foldLeft(xs, 0, (acc, x) => acc - x);  // ((0 - 1) - 2) - 3 = -6
foldRight(xs, 0, (x, acc) => x - acc); // 1 - (2 - (3 - 0)) = 2
```

Subtraction yields different results because it lacks **associativity**. For integer addition within safe ranges, fold direction generally does not change the mathematical result; however, order still matters for order-sensitive transformations or operations with side effects. With machine floating-point numbers, even addition can yield different results due to floating-point rounding when grouping changes.

**Watch out for the callback signature:** `Array.prototype.reduceRight` still calls the callback with `(accumulator, currentValue, currentIndex, array)`. It traverses elements in reverse order, but **does not automatically swap argument positions** to `step(item, acc)` as written in right-fold notation in many texts. The `foldRight` wrapper above swaps the two parameters explicitly.

### Can You Fold Infinite Data with `reduceRight`?

No. JavaScript arrays are finite structures, and `reduce`/`reduceRight` execute callbacks **eagerly**, traversing present elements within the range. In languages with *lazy evaluation*, a form of `foldr` where the tail result parameter is deferred can allow processing lazy or infinite structures when the combining function does not need the remainder. This property **does not appear automatically** when using `Array.reduceRight` in JavaScript.

If you want to stop as soon as an element is found, `find`, `some`, `every`, or a loop with `break` is usually clearer. `reduce` has no built-in `break` mechanism to stop callbacks early.

## 4. Container-Mutating Accumulation in `reduce`

Consider transforming a list of numbers into a list of squares. Here is how `reduce` is used with a **mutable array container**:

```ts
const squares = [1, 2, 3].reduce<number[]>(
  (acc, number) => {
    acc.push(number * number);
    return acc;
  },
  [],
);

console.log(squares); // [1, 4, 9]
```

`acc.push(...)` mutates **the very array serving as the accumulator**. `return acc` passes **that same reference** into the next iteration. The snippet produces the right result, yet the callback is not pure if the accumulator is treated as an input object to the callback.

Compare this with a version creating a new array at every step:

```ts
const squares = [1, 2, 3].reduce<number[]>(
  (acc, number) => [...acc, number * number],
  [],
);

// [1, 4, 9]
```

Each step returns a new array, leaving the previous accumulator array intact. However, because it copies the entire growing array at each step, the total number of copied elements scales as **O(n²)** for `n` elements. Pushing onto an array freshly created inside the function typically has **O(1) amortized** append cost, making the whole loop roughly **O(n)**. If the goal is simply transforming one element into one element, a clearer and more efficient expression is usually:

```ts
const squares = [1, 2, 3].map((number) => number * number);
```

### Three Kinds of State Mutation to Keep Separate

**1. Mutating a local accumulator created fresh on every call:**

```ts
function squareList(input: readonly number[]): number[] {
  const result: number[] = [];
  for (const number of input) result.push(number * number);
  return result;
}
```

`result` is created anew inside the function, with no external reference shared while the function runs; `input` stays untouched. The function can **exhibit pure behavior at its observable boundary**: same input data yields the same list of output values, with no external state modified. Using a local variable or `push` by itself does not break that observable contract. Still, the returned value is an array that could be mutated later; if the application needs long-term immutability, appropriate conventions or protections must be added.

**2. Mutating an externally supplied or shared accumulator:**

```ts
const shared: number[] = [];

function collect(input: readonly number[]): number[] {
  return input.reduce((acc, number) => {
    acc.push(number);
    return acc;
  }, shared);
}

collect([1]); // shared becomes [1]
collect([2]); // shared becomes [1, 2]
```

The `collect` function has an **observable side effect**, and subsequent calls depend on prior history. Initialize the accumulator **inside each call** if you want calls to be independent.

**3. Mutating the input elements or input array itself:**

```ts
type Item = { price: number };

function applyTaxInPlace(items: Item[]): number {
  return items.reduce((sum, item) => {
    item.price = Math.round(item.price * 1.1);
    return sum + item.price;
  }, 0);
}
```

Here `item.price` is mutated. Other code holding references to `items` or `item` will observe the change; calling `applyTaxInPlace` again will apply tax on top of already altered data. Even when `items` is declared with `const`, the objects inside can still be mutated.

These three approaches are **not semantically equivalent**. In particular, `reduce` does not prevent side effects; `Readonly` in TypeScript primarily assists compile-time type checking, not runtime object freezing.

## 5. Practical Example: Aggregating Revenue by Product Group

Suppose data has been validated at the system entry boundary. Each sales line belongs to group `book` or `tool`, with an integer unit price in the currency's smallest unit and a non-negative integer quantity. We need the line count, total amount, and total amount per group. Assume safe integer bounds are not exceeded; real systems must verify this.

```ts
type Group = 'book' | 'tool';

type Sale = Readonly<{
  group: Group;
  unitCents: number;
  quantity: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  totalCents: number;
  byGroup: Readonly<Record<Group, number>>;
}>;

const sales: readonly Sale[] = [
  { group: 'book', unitCents: 800, quantity: 2 },
  { group: 'tool', unitCents: 500, quantity: 1 },
  { group: 'book', unitCents: 300, quantity: 3 },
];
```

The desired result is `lineCount = 3`, `totalCents = 3000`, `byGroup = { book: 2500, tool: 500 }`.

### 5.1. Fold with an Immutable Accumulator at Each Step

```ts
function summarizeImmutable(items: readonly Sale[]): Summary {
  return items.reduce<Summary>(
    (acc, item) => {
      const lineCents = item.unitCents * item.quantity;

      return {
        lineCount: acc.lineCount + 1,
        totalCents: acc.totalCents + lineCents,
        byGroup: {
          ...acc.byGroup,
          [item.group]: acc.byGroup[item.group] + lineCents,
        },
      };
    },
    {
      lineCount: 0,
      totalCents: 0,
      byGroup: { book: 0, tool: 0 },
    },
  );
}

console.log(summarizeImmutable(sales));
// { lineCount: 3, totalCents: 3000, byGroup: { book: 2500, tool: 500 } }
```

In the callback there are no writes to `acc` or `item`. Each step creates a new `Summary`, including a new `byGroup` object; old data stays unchanged. This style of fold easily supports input/output reasoning and *referential transparency*.

Because `byGroup` in the example has only **two fixed keys**, copying this object has negligible cost that does not grow with the number of lines. For a container that can grow to tens of thousands of keys, copying the entire container at each step becomes a major issue: consider *persistent data structures* with structural sharing or local accumulation techniques.

### 5.2. Reduce with a Mutable Accumulator

```ts
function summarizeMutable(items: readonly Sale[]): Summary {
  return items.reduce(
    (acc, item) => {
      const lineCents = item.unitCents * item.quantity;

      acc.lineCount += 1;
      acc.totalCents += lineCents;
      acc.byGroup[item.group] += lineCents;

      return acc;
    },
    {
      lineCount: 0,
      totalCents: 0,
      byGroup: { book: 0, tool: 0 },
    },
  );
}

console.log(summarizeMutable(sales));
// { lineCount: 3, totalCents: 3000, byGroup: { book: 2500, tool: 500 } }
```

Each callback invocation mutates the same `acc` object it received, then returns the same reference. At the callback level, that is mutation; at the **contract level of `summarizeMutable`**, the container is created inside the call, not shared with other calls, and does not mutate `items`. Thus the function can maintain deterministic behavior and produce no external side effects at runtime. Avoid storing `acc` in a global variable, publishing intermediate references, or reusing an external seed.

This case illustrates an important distinction: **mutation inside an isolated scope** is not the same as mutating shared state. The return type `Summary` uses `Readonly`, but this is only a TypeScript type-level guard and does not prevent someone from casting or mutating the object at runtime.

### 5.3. When `for...of` Is More Convenient

```ts
function summarizeLoop(items: readonly Sale[]): Summary {
  const result = {
    lineCount: 0,
    totalCents: 0,
    byGroup: { book: 0, tool: 0 },
  };

  for (const item of items) {
    const amount = item.unitCents * item.quantity;
    result.lineCount++;
    result.totalCents += amount;
    result.byGroup[item.group] += amount;
  }

  return result;
}
```

This loop performs the exact same accumulation algorithmically. For tasks with multiple assignments to a local container, `for...of` can be more readable than `reduce`; using it does not mean abandoning functional thinking. What should be preserved is a *clear contract*, input data safe from unintended changes, and controlled side effects.

| Criterion | `summarizeImmutable` | `summarizeMutable` / `summarizeLoop` |
| --- | --- | --- |
| Update mechanism | Returns a new `Summary` at each step | Mutates a local `Summary` |
| Ability to reuse intermediate snapshots | Convenient if retaining returned values | Must explicitly copy before saving snapshots |
| Mutation inside callback/loop step | No | Yes |
| Mutates `sales`? | No | No |
| Depends on shared state? | Not in example | Not in example, as seed is created fresh |
| Cost | Object allocation at each step | Fewer allocations, often suited to large containers |

Do not assume one approach is always faster in every scenario; actual cost depends on size, container structure, and the JavaScript engine. If performance matters, benchmark on representative data.

## 6. Fold, map, filter, and scan: What Different Things Do They Return?

These operations all commonly accept functions as arguments, yet they express different intents:

| Operation | Typical input | Result | When to choose? |
| --- | --- | --- | --- |
| `map` | Sequence `A` | Sequence `B` | Each element transforms into a corresponding value |
| `filter` | Sequence `A` | Subsequence of `A` | Keep elements matching a condition |
| `fold`/`reduce` | Sequence `A`, seed `B` | A single `B` | Collapse the entire sequence into a value or structure |
| `scan` | Sequence `A`, seed `B` | Sequence of intermediate `B`s | Need the full accumulation history, such as running totals |

Example with `[2, 3, 5]`: `map(x => x * 2)` gives `[4, 6, 10]`; `filter(x => x > 2)` gives `[3, 5]`; `reduce((sum, x) => sum + x, 0)` gives `10`; and **left scan including the seed** gives `[0, 2, 5, 10]`. JavaScript `Array` does not have a universal standard `scan` method like `map`/`reduce`, but it can be written clearly by hand:

```ts
function scanSum(values: readonly number[]): number[] {
  const snapshots = [0];
  let total = 0;

  for (const value of values) {
    total += value;
    snapshots.push(total);
  }

  return snapshots;
}

scanSum([2, 3, 5]); // [0, 2, 5, 10]
```

`scan` keeps the entire progression; `fold` typically keeps only the final result. Using `reduce` to emulate `map` or `filter` via `push` is possible, yet usually obscures intent compared to the dedicated APIs.

## 7. Combining Operations, Associativity, and Splitting Data

If a merging operation `combine` is **associative** and has an identity element `empty`, we have the structure commonly called a **monoid**. For example, string concatenation has identity `''` and preserves order:

```text
combine(combine(a, b), c) = combine(a, combine(b, c))
combine(empty, a) = a = combine(a, empty)
```

When associativity holds, we can split data into chunks, fold each chunk separately, and then merge the results in the appropriate order. This is the foundation for many aggregation and parallel processing techniques. **Commutativity** is not required: string concatenation `a + b` usually differs from `b + a`, even though concatenation is associative.

**Do not apply this rule to every reducer.** Subtraction is not associative; reducers using indices, reading external state, or causing side effects can yield different results when regrouped. Even JavaScript `number` addition is not strictly associative under floating-point arithmetic; for financial data, define integer units, safe ranges, and rounding rules before aggregating.

Literature sometimes calls **mapping then folding** `foldMap`: first transform each element into a value belonging to a structure with a combining operation, then merge those values. `map` relates to the **Functor** idea, while chaining computation steps in contexts such as `Option`/`Result` is sometimes described with **Monad**. These are related abstractions in the FP ecosystem, but **you do not need** Functor/Monad to understand or apply `reduce` properly.

## 8. Common Mistakes with reduce and Containers

### Mistake 1: Forgetting `return acc` after `push`

```ts
// Wrong: push returns the new length of the array, not the array.
// const result = [1, 2].reduce((acc, x) => acc.push(x), []);

const result = [1, 2].reduce<number[]>((acc, x) => {
  acc.push(x);
  return acc;
}, []);
```

In TypeScript, this mistake can be caught early because the callback returns `number` instead of `number[]`; in plain JavaScript, the error may surface on the next iteration because the accumulator has turned into a number.

### Mistake 2: Reusing a Mutable Seed

```ts
const seed: string[] = [];

function collectBad(xs: readonly string[]): string[] {
  return xs.reduce((acc, x) => {
    acc.push(x);
    return acc;
  }, seed);
}

collectBad(['a']); // seed = ['a']
collectBad(['b']); // seed = ['a', 'b']
```

`const` only prevents reassigning the variable `seed`, not calling `push`. The fix is to create `[]` on **each call**, or create a new value at every step if you want to keep all intermediate accumulators immutable.

### Mistake 3: Mistaking `reduceRight` for a Lazy Right Fold

`reduceRight` traverses from the end of the array to the start; the callback is still eager, and the first parameter is still the accumulator. It does not automatically provide short-circuiting or support infinite sequences.

### Mistake 4: Mixing Network Reads/Writes into Aggregation Callbacks

```ts
// This structure is only used to illustrate side effects:
const runningTotals = [10, 20].reduce((sum, amount) => {
  console.log('added', amount); // I/O inside accumulation step
  return sum + amount;
}, 0);
```

The numeric result is still `30`, yet the callback is impure because it logs. For asynchronous tasks, `reduce` does not automatically `await` promises: you must explicitly design sequential/concurrent handling and error handling. Usually it is better to separate **result computation** from service calls or data writes, following *functional core, imperative shell*.

### Mistake 5: Mutating the Source Array During Traversal

Adding or removing elements in the very array being reduced can produce hard-to-read behavior. `reduce` establishes the length used for traversal at the start; elements appended afterward beyond that range are not automatically visited; deleting or modifying elements can affect unprocessed iterations. Additionally, on JavaScript **sparse arrays**, callbacks skip indices with no present element. Inputs normalized into ordinary, immutable lists are much easier to reason about.

## 9. How to Decide in Software Design

Before selecting an aggregation approach, answer in order:

1. **What is the desired result?** A single final value, a transformed list, a filtered list, or the entire accumulation history? This leads to `reduce`, `map`, `filter`, or `scan`.
2. **What traversal order is needed?** If the combining step is not associative, fold direction and argument positions determine the result.
3. **What does an empty collection return?** Choose a meaningful seed or model the missing-result case with controlled `Option`/`undefined`.
4. **Is the container shared?** If so, avoid unauthorized in-place mutations; if not, local mutation can be an efficient implementation.
5. **Are there external side effects?** Separate data fetching, file writing, logging, and API calls from pure computations whenever possible.
6. **What are the data size and cost?** Avoid repeatedly copying a growing list or map; measure with real data when performance matters.

Functional programming is not defined merely by the presence of `reduce` or lambdas. What matters is understanding **what the fold is computing**, **which values or objects each step modifies**, and **where that state can be observed or shared**. When you clearly separate the three layers—fold, reduce, and mutation—you can apply functional thinking flexibly while designing software that is testable and sensible in performance.

## 10. Self-Practice

**Exercise 1 — Predict the result.** Given the following snippet, determine the value of `output`, `seed`, and the reference relationship between them:

```ts
const seed: number[] = [];
const output = [2, 3].reduce((acc, x) => {
  acc.push(x * 10);
  return acc;
}, seed);
```

*Answer:* Both `output` and `seed` see `[20, 30]`; `output === seed` is `true`. The callback mutates the original `seed` array rather than creating a new array.

**Exercise 2 — Fold direction.** Compute `foldLeft([1, 2, 3], 0, (acc, x) => acc - x)` and `foldRight([1, 2, 3], 0, (x, acc) => x - acc)` according to the definitions in the lesson.

*Answer:* `-6` and `2`, respectively, due to different parenthesizations.

**Exercise 3 — Clarifying mutation scope.** Write a function counting positive elements in `readonly number[]` using `reduce`, with seed `0` and a callback returning only a new number. Then write a `for...of` version using a local counter. Verify both return `0` for an empty list and do not modify the input array.

```ts
const countPositiveReduce = (xs: readonly number[]): number =>
  xs.reduce((count, x) => count + (x > 0 ? 1 : 0), 0);

const countPositiveLoop = (xs: readonly number[]): number => {
  let count = 0;
  for (const x of xs) if (x > 0) count++;
  return count;
};

countPositiveReduce([-1, 2, 3]); // 2
countPositiveLoop([-1, 2, 3]);   // 2
```

Both have different execution styles yet share a clean contract at the function boundary. Prefer the style your team can read, test, and modify with confidence.
