# Folding to Reduce a Data Structure to a Single Result

In **Functional Programming**, many familiar tasks share a common shape: traversing a data structure, combining each element with an accumulated result, and obtaining **a single final value**. Summing a shopping cart, finding the most expensive product, counting events by type, concatenating strings, building a lookup map, or evaluating an expression tree can all be viewed through the lens of **fold**.

This lesson belongs to the **Folds and Aggregation** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will build a mental model for fold, connect it to higher-order functions, immutability, recursion, and composition, and analyze the trade-offs when dealing with large structures, ordered data, or *lazy* data sources. More general concepts such as Functor and Monad are not yet required to understand the basic fold mechanism.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain fold in terms of an **initial value**, an **accumulator**, and a **combining function**.
2. Write and read left fold (*foldLeft*) and right fold (*foldRight*); predict results when the order of association matters.
3. Use folds to compute sums, counts, multi-metric reports, grouped data, and aggregated values from trees.
4. Choose the right type for the initial value and handle empty data; explain the roles of associativity and the identity element.
5. Recognize the boundary between pure folds and I/O, as well as implications for performance and parallel processing.

## 1. What Problem Does Fold Solve?

Suppose we have an array of numbers:

~~~ts
const amounts = [15, 20, 5];
~~~

A loop to compute the sum can be written as:

~~~ts
let sum = 0;
for (const amount of amounts) {
  sum = sum + amount;
}
console.log(sum); // 40
~~~

We can separate this into three components:

- **Source structure:** the array containing the values 15, 20, and 5.
- **Initial value:** the number 0, representing the sum of an empty array.
- **Combining rule:** taking the current sum and adding the next element.

Fold encapsulates this repetitive rule into a higher-order function:

~~~ts
const sum = amounts.reduce(
  (accumulator, amount) => accumulator + amount,
  0,
);
console.log(sum); // 40
~~~

In JavaScript/TypeScript, **Array.prototype.reduce** is the common way to perform a left fold. The name "reduce" emphasizes collapsing multiple elements into one value; the name "fold" emphasizes the mechanism of repeatedly combining them. The final value can be a number, string, object, array, Map, or even a new function—it does not necessarily have to be smaller in size than the source data.

For addition, the process can be observed as follows:

| Step | Current element | Accumulator before step | Value after step |
| --- | ---: | ---: | ---: |
| Initialization | — | — | 0 |
| 1 | 15 | 0 | 15 |
| 2 | 20 | 15 | 35 |
| 3 | 5 | 35 | 40 |

We only need to understand **how to update the accumulator** for a single element. Fold takes care of repeating that update across the entire dataset.

## 2. The General Model: From Many Elements to One Value

A left fold over a list can be described by:

**foldLeft(xs, z, f)**, where:

- **xs** is a list of elements of type A.
- **z** is the initial value of the accumulator, of type B.
- **f** takes an accumulator of type B and an element of type A, and returns a new accumulator of type B.

The conceptual signature is:

~~~text
foldLeft: List<A> × B × (B, A) → B
~~~

In particular, A and B **do not have to be the same**. For example, from a list of orders (A) we can produce a statistics object (B). This is what makes fold more general than simple addition or reductions that stay within the same type.

### 2.1. Implementing Left Fold Yourself

~~~ts
function foldLeft<A, B>(
  items: readonly A[],
  initial: B,
  combine: (acc: B, item: A) => B,
): B {
  let acc = initial;

  for (const item of items) {
    acc = combine(acc, item);
  }

  return acc;
}

const total = foldLeft(
  [15, 20, 5],
  0,
  (acc, amount) => acc + amount,
); // 40
~~~

The **combine** function is passed as a value: this is an application of **higher-order functions**. When writing code, we declare *what to do with one element* instead of rewriting the list traversal mechanism. The local variable `acc` changing inside `foldLeft` is merely an implementation detail; if `combine` is pure and does not mutate shared objects, `foldLeft` has observably pure behavior for the same inputs.

One way to describe the accumulated state:

~~~text
xs = [x1, x2, x3], initial = z

a0 = z
a1 = f(a0, x1)
a2 = f(a1, x2)
a3 = f(a2, x3)

result = a3
~~~

Left fold on an array proceeds from the first element to the last. The value after each step becomes the input for the next step.

### 2.2. The Empty Array Case

With an empty array, **combine is not called** and fold returns the initial value untouched:

~~~ts
foldLeft([], 0, (acc: number, x: number) => acc + x); // 0
foldLeft([], 1, (acc: number, x: number) => acc * x); // 1
foldLeft([], "", (acc: string, x: string) => acc + x); // ""
~~~

Therefore, the initial value is not a minor detail. It determines both the meaning of an empty collection and the starting point of the computation. If chosen incorrectly, the result will be wrong even when the combining function is written properly.

## 3. Left Fold and Right Fold: Same Elements, Different Grouping

**foldLeft** nests results from the left:

~~~text
foldLeft([a, b, c], z, f)
  = f(f(f(z, a), b), c)
~~~

**foldRight** nests from the right:

~~~text
foldRight([a, b, c], z, f)
  = f(a, f(b, f(c, z)))
~~~

In left fold, the combining function typically has parameters **(acc, item)**. In right fold in the example below, the function is written as **(item, acc)**. Pay attention to parameter positions, especially when switching from one library to another.

~~~ts
function foldRight<A, B>(
  items: readonly A[],
  initial: B,
  combine: (item: A, acc: B) => B,
): B {
  let acc = initial;

  for (let i = items.length - 1; i >= 0; i--) {
    acc = combine(items[i]!, acc);
  }

  return acc;
}
~~~

The **!** symbol after **items[i]** is TypeScript's non-null/non-undefined assertion operator; the loop index `i` is bounded from `length − 1` down to `0`, so it is always within the array bounds. It does not change runtime behavior.

### 3.1. Association Order Can Change the Result

Let us use subtraction, which is not associative:

~~~ts
const values = [1, 2, 3];

const left = foldLeft(values, 0, (acc, x) => acc - x);
// ((0 - 1) - 2) - 3 = -6

const right = foldRight(values, 0, (x, acc) => x - acc);
// 1 - (2 - (3 - 0)) = 2
~~~

Both functions traversed the **same list** and used the **same subtraction operation**, yet different parenthesization produced different results. With ordinary integer addition, this difference is usually unseen because addition is mathematically associative. However, floating-point numbers in computers can differ due to rounding, even with addition.

<strong>Important distinction:</strong> right fold on a finite array does not always mean "building a result in reverse order." What matters is the **direction of operator grouping** and the role of each parameter; many combining operations produce the same result in both directions.

### 3.2. Using Right Fold to Build a Structure

Example of assembling elements into a nested structure:

~~~ts
type LinkedList<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{ kind: "node"; head: T; tail: LinkedList<T> }>;

const empty: LinkedList<number> = { kind: "empty" };

const linked = foldRight<number, LinkedList<number>>(
  [1, 2, 3],
  empty,
  (head, tail) => ({ kind: "node", head, tail }),
);

// node(1, node(2, node(3, empty)))
~~~

We do not need to mutate already constructed nodes: each step creates a new node containing the current element and the accumulated structure. This is how fold naturally expresses **decomposing a list into head and tail**, then rebuilding the result according to a recursive rule.

### 3.3. reduce and reduceRight in JavaScript

~~~ts
const leftNative = [1, 2, 3].reduce(
  (acc, item) => acc - item,
  0,
); // -6

const rightNative = [1, 2, 3].reduceRight(
  (acc, item) => item - acc,
  0,
); // 2
~~~

**Note:** the callback of `Array.prototype.reduceRight` still receives **(accumulator, currentValue)** according to the JavaScript API convention, even though it iterates from right to left. When rewriting with our custom `foldRight` function above, the signature is **(item, acc)**. Confusing these two conventions easily leads to bugs with non-commutative operations like subtraction, division, or structure assembly.

## 4. Turning Fold into Useful Data Aggregations

Aggregations often differ only in **initial** and **combine**.

| Goal | Initial value | Combining rule |
| --- | --- | --- |
| Sum | 0 | acc + x |
| Product | 1 | acc × x |
| Count elements matching a condition | 0 | acc + 1 if condition holds |
| All match? | true | acc AND condition(x) |
| At least one matches? | false | acc OR condition(x) |
| String concatenation | empty string | concatenate acc with element |
| Build a report | initial statistics object | update fields from element |

### 4.1. A Single Fold Can Compute Multiple Metrics at Once

Suppose an order has an ID, status, and total amount. We need to calculate the total value and the count of completed orders:

~~~ts
type Order = Readonly<{
  id: string;
  status: "paid" | "pending";
  amount: number;
}>;

type Report = Readonly<{
  count: number;
  paidCount: number;
  totalAmount: number;
  paidAmount: number;
}>;

const orders: readonly Order[] = [
  { id: "A", status: "paid", amount: 120 },
  { id: "B", status: "pending", amount: 80 },
  { id: "C", status: "paid", amount: 50 },
];

const initialReport: Report = {
  count: 0,
  paidCount: 0,
  totalAmount: 0,
  paidAmount: 0,
};

const report = foldLeft(orders, initialReport, (acc, order): Report => {
  const isPaid = order.status === "paid";
  return {
    count: acc.count + 1,
    paidCount: acc.paidCount + (isPaid ? 1 : 0),
    totalAmount: acc.totalAmount + order.amount,
    paidAmount: acc.paidAmount + (isPaid ? order.amount : 0),
  };
});

console.log(report);
// { count: 3, paidCount: 2, totalAmount: 250, paidAmount: 170 }
~~~

Each step returns a **new** `Report` object. The result can be computed in just a single pass over the array, while the orders data and `initialReport` remain unchanged. Writing multiple independent `filter` and `reduce` calls for each metric can also yield readable code; a unified fold is useful when you want to share a single traversal or keep aggregation logic consistent.

### 4.2. Computing the Average: The Accumulator Must Store Enough Data

The arithmetic mean requires both the sum and the count. Updating a "current average" by averaging it with the new value—for example, `(average + x) / 2`—is **not** correct for lists longer than two elements.

~~~ts
type AvgState = Readonly<{ sum: number; count: number }>;

function average(values: readonly number[]): number | undefined {
  const state = foldLeft<number, AvgState>(
    values,
    { sum: 0, count: 0 },
    (acc, value) => ({
      sum: acc.sum + value,
      count: acc.count + 1,
    }),
  );

  return state.count === 0
    ? undefined
    : state.sum / state.count;
}

average([2, 4, 9]); // 5
average([]);        // undefined
~~~

The empty data case has no defined average; returning `undefined` lets the caller handle the situation explicitly, avoiding division by zero or producing a misleading default number.

### 4.3. Grouping and Counting by Key

The accumulator can be a mapping object:

~~~ts
type Category = "book" | "course" | "tool";
type Product = Readonly<{ category: Category; name: string }>;

const products: readonly Product[] = [
  { category: "book", name: "A" },
  { category: "course", name: "B" },
  { category: "book", name: "C" },
];

type Counts = Readonly<Record<Category, number>>;

const counts = foldLeft<Product, Counts>(
  products,
  { book: 0, course: 0, tool: 0 },
  (acc, item) => ({
    ...acc,
    [item.category]: acc[item.category] + 1,
  }),
);

// counts = { book: 2, course: 1, tool: 0 }
~~~

When the key domain is not known upfront, a `Map` or a properly designed lookup object can be used; the choice of data structure affects copying, updating, and memory cost. In this example, a fixed set of keys keeps the code concise and type-checked.

## 5. Relationship with map, filter, and Composition

**map** preserves the list structure and transforms each element; **filter** keeps elements satisfying a predicate; **fold** is more flexible because the accumulator can carry *any* result type. In terms of expressive power, many `map` and `filter` operations on lists can be built from `fold`.

~~~ts
function mapViaFold<A, B>(
  items: readonly A[],
  transform: (item: A) => B,
): B[] {
  return foldLeft<A, B[]>(items, [], (acc, item) => [
    ...acc,
    transform(item),
  ]);
}

function filterViaFold<A>(
  items: readonly A[],
  predicate: (item: A) => boolean,
): A[] {
  return foldLeft<A, A[]>(items, [], (acc, item) =>
    predicate(item) ? [...acc, item] : acc
  );
}

mapViaFold([1, 2, 3], x => x * 2);     // [2, 4, 6]
filterViaFold([1, 2, 3], x => x > 1); // [2, 3]
~~~

These two examples highlight **expressive power**, not the optimal choice for performance. Each time we use the spread operator to copy a growing array accumulator, we can spend **O(n²)** total time and perform many allocations. In ordinary applications, you should use the built-in `map`/`filter` or a fresh array accumulator owned by the function and push elements into it:

~~~ts
function mapEfficiently<A, B>(
  items: readonly A[],
  transform: (item: A) => B,
): B[] {
  return items.reduce<B[]>((acc, item) => {
    acc.push(transform(item));
    return acc;
  }, []);
}
~~~

`push` mutates a **newly created local accumulator**, not shared with anything outside. If `transform` is pure, `mapEfficiently` can still be understood as a transformation that does not modify its input and produces the same output by value. However, if `transform` has side effects or the accumulator is exposed to other code for mutation, pure reasoning no longer holds. An API that forbids mutating the returned array afterward may require an additional immutability contract.

### 5.1. Aggregating After Filtering and Transforming

Suppose we need the total amount of paid orders:

~~~ts
const totalPaid = orders
  .filter(order => order.status === "paid")
  .map(order => order.amount)
  .reduce((sum, amount) => sum + amount, 0);

// totalPaid = 170
~~~

This data pipeline is easy to read, and each step has a clear responsibility. It can also be written as a single fold:

~~~ts
const totalPaidSinglePass = orders.reduce(
  (sum, order) =>
    sum + (order.status === "paid" ? order.amount : 0),
  0,
);

// totalPaidSinglePass = 170
~~~

The first version expresses intent through the `filter → map → reduce` steps. The second version traverses the source array once and creates no intermediate arrays. On small datasets, **readability** usually outweighs premature optimization; on large data streams, the number of passes and intermediate copies can become significant.

~~~mermaid
flowchart LR
    A["Order list"] --> B["Combining function"]
    C["Initial accumulator"] --> B
    B --> D["New accumulator"]
    D -->|"Next step"| B
    D --> E["Final report"]
~~~

Fold is not merely a renamed loop: it gives us a **consistent interface** for passing accumulation strategies, composing, and reusing logic across multiple datasets.

## 6. From Fold on Arrays to Fold on Recursive Structures

Lists are built from sequential elements, but many structures are recursive, such as syntax trees, hierarchical categories, directories, or expressions. Fold can be extended by defining **how to handle each kind of node** in the structure.

### 6.1. Fold on Binary Trees

~~~ts
type Tree<T> =
  | Readonly<{ kind: "leaf"; value: T }>
  | Readonly<{
      kind: "branch";
      left: Tree<T>;
      right: Tree<T>;
    }>;

function foldTree<A, B>(
  tree: Tree<A>,
  onLeaf: (value: A) => B,
  onBranch: (left: B, right: B) => B,
): B {
  if (tree.kind === "leaf") {
    return onLeaf(tree.value);
  }

  const left = foldTree(tree.left, onLeaf, onBranch);
  const right = foldTree(tree.right, onLeaf, onBranch);
  return onBranch(left, right);
}

const tree: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 3 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 5 },
    right: { kind: "leaf", value: 7 },
  },
};

const sumLeaves = foldTree(tree, x => x, (a, b) => a + b);
const leafCount = foldTree(tree, () => 1, (a, b) => a + b);

console.log(sumLeaves); // 15
console.log(leafCount); // 3
~~~

At each **leaf** node, `onLeaf` converts an element into an aggregated value. At each **branch** node, `onBranch` combines the two folded results from the subtrees. This fold operates according to the **recursive shape of the tree**, without needing a sequential accumulator running left-to-right as in arrays.

In programming language theory, this is an example of a **catamorphism**: replacing each node constructor with a corresponding handling rule to collapse a recursive structure to a result. You do not need to memorize the term to apply the idea properly.

### 6.2. Note on Recursion Depth

Suppose a tree has **N** nodes and height **H**. The `foldTree` example visits each node once, typically taking **O(N)** time if combining at a node has constant cost, and uses **O(H)** call stack space. A heavily skewed or very deep tree can exceed the call stack limit of the JavaScript runtime. When processing very deep structures, recursion can be replaced with an explicit stack or an appropriate data structure library.

## 7. When Can Partial Results Be Merged in Any Order?

We often want to split data into multiple parts, aggregate each part, and then combine the results. This requires understanding three properties:

- **Associativity:** (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c). Parenthesis grouping can be changed.
- **Identity element:** there exists e such that e ⊕ x = x and x ⊕ e = x. An empty collection can return e.
- **Commutativity:** a ⊕ b = b ⊕ a. Element order can be swapped.

An operation that is associative and has an identity element forms an algebraic structure called a **monoid**. This differs from the concept of a **Monad**; the two names are easily confused, but their roles and definitions are different.

| Combining operation | Identity element | Does order matter? |
| --- | --- | --- |
| Mathematical integer addition | 0 | No |
| Mathematical integer multiplication | 1 | No |
| String concatenation | Empty string | Yes, because concatenation is not commutative |
| List concatenation | Empty list | Yes, because element order changes |
| Boolean AND | true | No |
| Numeric subtraction | No suitable two-sided identity | Yes; subtraction is not associative |

**Associativity does not imply commutativity.** String concatenation is associative, so we can split into chunks and concatenate in the proper order; however, reversing the order of two chunks changes the content. During parallel aggregation, the order of merging partial results must obey the business contract. With floating-point numbers, changing the grouping of addition can yield slightly different results due to rounding errors; when bit-for-bit stable results are required, a clearly defined accumulation strategy and order must be used.

Example of aggregating two parts that already have compatible statistics:

~~~ts
type Stats = Readonly<{ sum: number; count: number }>;

const combineStats = (a: Stats, b: Stats): Stats => ({
  sum: a.sum + b.sum,
  count: a.count + b.count,
});

const emptyStats: Stats = { sum: 0, count: 0 };
const first: Stats = { sum: 12, count: 2 };
const second: Stats = { sum: 21, count: 3 };

combineStats(emptyStats, first); // { sum: 12, count: 2 }
combineStats(first, second);     // { sum: 33, count: 5 }
~~~

If every data group uses the same statistics type and `combineStats` obeys the rules, we can aggregate each group and then merge them. This connects fold to distributed data processing systems. Even so, summing with the `number` type is still subject to floating-point precision limits and very large integer limits.

## 8. Common Mistakes When Using Fold

### 8.1. Forgetting the Initial Value

In JavaScript, `reduce` **without an initialValue** takes the first existing element as the initial accumulator; if the array has no elements, it throws a `TypeError`:

~~~ts
const items: number[] = [];

// items.reduce((acc, x) => acc + x); // Runtime TypeError
items.reduce((acc, x) => acc + x, 0); // 0
~~~

When the two types `A` and `B` differ, an appropriate initial value must be passed to express the accumulation. For **max** over an arbitrary set, instead of defaulting to `0` (which is wrong if all numbers are negative), you can represent an optional result or use `Number.NEGATIVE_INFINITY` when the value domain and empty-case semantics permit.

### 8.2. Using a Combining Function with Side Effects

~~~ts
const audit: number[] = [];
const total = [1, 2, 3].reduce((acc, x) => {
  audit.push(x); // Mutates external variable
  return acc + x;
}, 0);
~~~

The sum calculation produces the right value, but calling the function now also mutates **audit**. Retrying, isolated testing, error handling, and step composition become more complex. When real logging or event dispatching is needed, treat it as a side effect managed at the program boundary. A fold is **not inherently pure** if its combining function has side effects.

### 8.3. Treating the Accumulator as Private Input and Accidentally Mutating Shared Data

~~~ts
const initial: number[] = [];
const values = [1, 2, 3];

const result = values.reduce((acc, value) => {
  acc.push(value);
  return acc;
}, initial);

console.log(initial); // [1, 2, 3] — initial was also mutated
~~~

Here the initial accumulator already existed outside and might still be used after the fold. To avoid unintended effects, create a new accumulator inside the function performing the fold or perform immutable updates. There is no rule saying "every accumulator must be immutable"; what matters is **ownership and observability of changes**.

### 8.4. Confusing Fold with Early-Stopping Transformations

`Array.prototype.reduce` visits every present element in the array unless the callback throws an error; it **has no built-in mechanism for early termination** on a condition like some search functions. If you only need to know "does any element satisfy the condition?", consider **some**; if you need to find the first matching element, consider **find**. Some libraries provide folds with their own short-circuit mechanism, but you cannot assume that property for every `reduce` API.

### 8.5. Assuming Fold Can Handle Infinite Lists

The `foldLeft` and `foldRight` examples above traverse finite arrays **eagerly**, so they cannot produce results for infinite lists. In languages with *lazy evaluation*, certain fold variants can produce partial results or stop early if the combining function does not need the rest of the structure; this strictly depends on the **evaluation strategy**, data structure, and combining operation.

For example, do not infer from "this is foldRight" that "it always works on infinite streams": the `foldRight` in the TypeScript example iterated backward from the end of the array using a loop, so it must know the end and process the entire array.

## 9. How to Choose a Fold for Real-World Problems

Ask the following questions when designing an aggregation:

| Question | Decision to clarify |
| --- | --- |
| What type does the result need? | Choose an accumulator type B carrying enough data for subsequent steps |
| What does an empty array mean? | Choose a sensible initial value or use an optional result type |
| Must order be preserved? | Choose fold direction, merge rules, and parallelization strategy |
| Is combine pure? | Avoid hidden dependencies and unintended writes to shared objects |
| Does the accumulator grow? | Review copying/allocation costs and data structures |
| Is data very large, deep, or lazy? | Choose loops, iterators, streams/transducers, or structural fold |
| Is early stopping needed? | Use APIs supporting termination or dedicated search operations |

The cost of a left fold over an array of `N` elements is **O(N)** calls to `combine`. The overall complexity is **O(N × cost of combine)**, plus the cost of creating/storing the accumulator. A fold creating a fixed-size statistics object is usually lightweight; a fold repeatedly copying a large structure can consume substantial resources even though it looks like the same loop.

## 10. Practice Exercises

**Exercise 1 — Step-by-step trace.** Given the array `[2, 3, 4]`, predict the result of `foldLeft` with `initial = 1` and multiplication as `combine`; list the accumulator value after each element. Then perform `foldLeft` and `foldRight` with subtraction and `initial = 0`, explaining why the results can differ.

**Exercise 2 — Single pass, multiple metrics.** From the score list `[8, 5, 9, 6]`, use a fold to compute an object containing total score, number of tests, number of tests scoring 7 or above, and average score. Decide how to return the result when the list is empty.

**Exercise 3 — Find and fix the bug.** In what cases is the following snippet wrong?

~~~ts
const largest = scores.reduce(
  (max, score) => Math.max(max, score),
  0,
);
~~~

Explain the case where all scores are negative and the case where the array is empty; propose an appropriate return type when no maximum exists.

**Exercise 4 — Fold on a tree.** Use `foldTree` from Section 6 to compute the maximum value among leaves in a number tree and to build a string representing the leaf order. Which combining operations need to preserve left/right order?

**Exercise 5 — Performance analysis.** Compare `mapViaFold` using the spread operator with `mapEfficiently` using a private accumulator. Consider an input array with 100,000 elements: how does the number of element copies grow as the accumulator lengthens? Why does the fold implementation affect performance even when the abstract interface looks identical?

### Suggested Answers for Self-Check

- **Exercise 1:** With multiplication, the accumulator goes through `1 → 2 → 6 → 24`. With subtraction, left fold gives `-9`, right fold gives `3`: **2 - (3 - (4 - 0)) = 3**.
- **Exercise 2:** Store at least `sum`, `count`, and `passed` in the accumulator; with the given data, `sum = 28`, `count = 4`, `passed = 2`, `average = 7`. If `count = 0`, `average` can be set to `undefined`.
- **Exercise 3:** Initializing at `0` yields the wrong maximum for a list containing only negative numbers. You can use type `number | undefined`, handle the empty case separately, or initialize from the first element when the array is known to be non-empty.
- **Exercise 4:** Taking the maximum is mathematically order-independent; string concatenation needs to preserve branch order when the tree structure represents a sequence.
- **Exercise 5:** Spreading copies `0 + 1 + 2 + … + (n − 1)` elements, growing as `O(n²)`; pushing into a local accumulator can have amortized `O(n)` cost for the entire operation on standard dynamic arrays.

## Key Takeaways

- Fold **generalizes traversal and accumulation**: start from `initial`, use `combine` to obtain the final result.
- The **accumulator type** can differ from the element type; it needs to hold sufficient information for the computation.
- **Left fold** and **right fold** have different groupings. With non-associative operations, results can differ; each library's API also has its own parameter conventions.
- Choosing **initial** is part of the semantics, especially for empty data. Associativity and an identity element provide a sound basis for combining partitioned results.
- Fold connects directly to **higher-order functions, recursion, and composition**, but does not automatically guarantee purity, early stopping, or optimal performance. Manage dependencies, side effects, execution order, and accumulator ownership explicitly.

Once you recognize that "traversing data and updating a result" is a fold, you can turn ad-hoc loops into computations with clearer contracts that are easier to reuse and verify.
