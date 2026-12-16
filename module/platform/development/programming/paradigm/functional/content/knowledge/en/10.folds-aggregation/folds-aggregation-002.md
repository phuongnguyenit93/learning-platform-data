# Left Fold, Right Fold, and Element Grouping Direction

## Learning Objectives

In Functional Programming, **fold** is a way to transform a structure containing multiple elements into a single result by repeatedly applying a combining operation. After this lesson, the learner will be able to:

- Accurately explain **left fold** (`foldLeft`, `foldl`) and **right fold** (`foldRight`, `foldr`), including the initial value and argument passing order.
- Write and read nested parenthesized expressions to see the **direction of element association**.
- Determine when the two fold directions produce the same result and when they differ, especially with subtraction, string concatenation, and floating-point numbers.
- Use `reduce` and `reduceRight` in JavaScript/TypeScript for pure computations, state accumulation, and building nested structures.
- Distinguish **fold direction** from **execution order** and **lazy evaluation**, thereby choosing a fold suited to the data and practical constraints.

## 1. What Is Fold and Why Does Fold Direction Matter?

Given a list `[x1, x2, x3]`, an initial value `z`, and a combining function `f`, fold consumes elements one by one to produce a new value: a total amount, a count, a frequency map, a text string, a new list, a syntax tree, or a result object. Unlike a loop mutating a shared variable, we can describe fold as **passing an accumulated value** from one step to the next.

However, saying "combine the elements" is not enough: **do we start grouping from the left or from the right?** For non-associative operations, the two ways of placing parentheses can yield different results. For nested structures, the fold direction also determines the shape of the resulting structure.

We use the following two mathematical definitions, where `z` is the base value (*seed* or *initial value*):

```text
foldl f z [x1, x2, x3] = f(f(f(z, x1), x2), x3)

foldr g z [x1, x2, x3] = g(x1, g(x2, g(x3, z)))
```

Points to note:

- **Left fold:** the next step receives **the previous accumulated result as the first argument** and the new element as the second argument.
- **Right fold:** the combining step receives **the current element as the first argument** and **the result of the right-hand portion as the second argument**.
- Both return `z` when the list is empty. This defines fold for any number of elements and clarifies boundary behavior.

## 2. Left Fold (`foldl`): Accumulating from the Start of the List

Left fold sequentially forms the accumulated value after processing the first element, the first two elements, the first three elements, and so on. The formula can be read as:

```text
foldl f z []           = z
foldl f z (x : xs)     = foldl f (f z x) xs
```

This is standard Haskell list notation: `x : xs` means the head element `x` together with the tail `xs`. The formula states that after combining `z` with `x`, we continue folding the remainder with the new accumulator.

Taking subtraction as an example, starting from `0`:

```text
foldl (-) 0 [1, 2, 3]
= ((0 - 1) - 2) - 3
= -6
```

| Step | Element about to be processed | Accumulator after step |
| --- | ---: | ---: |
| Initialization | — | `0` |
| 1 | `1` | `0 - 1 = -1` |
| 2 | `2` | `-1 - 2 = -3` |
| 3 | `3` | `-3 - 3 = -6` |

For many business problems like summing invoices, counting events, or maintaining a set of statistics, left fold is natural because the accumulated value describes **what has been processed up to the present moment**.

## 3. Right Fold (`foldr`): Combining an Element with the Trailing Result

Right fold is defined following the list structure:

```text
foldr g z []           = z
foldr g z (x : xs)     = g x (foldr g z xs)
```

With subtraction and the list `[1, 2, 3]`:

```text
foldr (-) 0 [1, 2, 3]
= 1 - (2 - (3 - 0))
= 1 - (2 - 3)
= 2
```

We can visualize the expression shape of both folds:

```text
LEFT FOLD                          RIGHT FOLD

        (-)                         (-)
       /   \                       /   \
     (-)    3                     1    (-)
    /   \                            /   \
  (-)    2                          2    (-)
 /   \                                   /   \
0     1                                 3     0

((0 - 1) - 2) - 3              1 - (2 - (3 - 0))
```

Even though both use the same three elements in list order, **the parenthesization structure differs**. Fold direction expresses a dependency structure; in strictly evaluated languages, the actual callback execution also depends on how the fold is implemented. We will distinguish these two concepts later.

## 4. Implementation in TypeScript: `reduce` and `reduceRight`

JavaScript provides `Array.prototype.reduce()` and `Array.prototype.reduceRight()`. Let us build two wrapper functions to clearly see signatures matching the FP definitions:

```ts
function foldLeft<A, B>(
  items: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return items.reduce<B>((acc, item) => step(acc, item), seed);
}

function foldRight<A, B>(
  items: readonly A[],
  seed: B,
  step: (item: A, acc: B) => B,
): B {
  return items.reduceRight<B>((acc, item) => step(item, acc), seed);
}

const values = [1, 2, 3];

const left = foldLeft(values, 0, (acc, item) => acc - item);
// -6: ((0 - 1) - 2) - 3

const right = foldRight(values, 0, (item, acc) => item - acc);
// 2: 1 - (2 - (3 - 0))
```

The corresponding abstract signatures:

```text
foldLeft  : (B, A) -> B,  B, List<A> -> B
foldRight : (A, B) -> B,  B, List<A> -> B
```

`A` is the type of each element; `B` is the accumulator/result type. They **do not have to be the same type**. For instance, we can fold order lines (`A`) into a report (`B`).

**A very easy-to-confuse API difference:** JavaScript callbacks for **both** `reduce` and `reduceRight` place `accumulator` first and `currentValue` second. Meanwhile, mathematical notation for `foldr` typically puts the **element** first and the **tail result** second. That is why the `foldRight` function above intentionally swaps the positions when forwarding the call `step(item, acc)`:

```ts
values.reduce((acc, item) => acc - item, 0);       // -6
values.reduceRight((acc, item) => item - acc, 0); //  2

// Using the same callback body here is actually a different computation:
values.reduceRight((acc, item) => acc - item, 0); // -6
// Successively: 0 - 3 = -3; -3 - 2 = -5; -5 - 1 = -6.
```

The result of the last example happens to equal the left fold above because consecutive subtractions from `0` become `-(1+2+3)`. **Do not conclude that the two callbacks are equivalent for all operations or all seeds.**

### 4.1. Empty Lists and Initial Values

```ts
foldLeft<number, number>([], 100, (a, x) => a + x);  // 100
foldRight<number, number>([], 100, (x, a) => x + a); // 100
```

If `initialValue` is omitted when using `reduce`/`reduceRight` directly, the JavaScript API automatically takes an element as the initial accumulator. On an empty array, both throw a `TypeError`. **Passing the seed explicitly** ensures the empty-case result is well-defined, while also allowing the accumulator type to differ from the element type.

## 5. Why Does Fold Direction Sometimes Matter and Sometimes Not?

### 5.1. *Associativity* Is the Key Factor

An operation `⊕` is **associative** if:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

If `⊕` is associative and `e` is a two-sided **identity element** (`e ⊕ x = x` and `x ⊕ e = x`), then for the same list, the same pure operation `⊕`, and seed `e`, left fold and right fold yield the same result in the mathematical sense:

```text
foldl (⊕) e [a, b, c] = ((e ⊕ a) ⊕ b) ⊕ c
foldr (⊕) e [a, b, c] = a ⊕ (b ⊕ (c ⊕ e))
```

Typical examples are integer addition within non-overflow bounds, integer multiplication in appropriate ranges, or string concatenation. **The operation does not need to be commutative** (`a ⊕ b = b ⊕ a`): string concatenation `"A" + "B"` differs from `"B" + "A"`, yet it is still associative.

```ts
foldLeft(["a", "b", "c"], "", (acc, x) => acc + x);   // "abc"
foldRight(["a", "b", "c"], "", (x, acc) => x + acc); // "abc"
```

Conversely, subtraction and division are generally **not associative**, so parenthesization direction directly affects the value. Beyond numerical results, structure-building operations such as constructing trees or linked lists can represent different shapes even when traversing the same original elements.

### 5.2. Be Careful with Floating-Point Numbers on Computers

Real-number addition is mathematically associative, but **IEEE 754** floating-point addition can round after each operation. Therefore, changing the parenthesization order can change the result in JavaScript:

```ts
const amounts = [1e16, -1e16, 1];

foldLeft(amounts, 0, (acc, x) => acc + x);   // 1
foldRight(amounts, 0, (x, acc) => x + acc); // 0
```

For monetary data, one should generally use integers in the smallest unit within the safe integer range, `BigInt` where appropriate, or a dedicated decimal type; explicit rounding rules must still be defined. When implementing parallel computation or changing fold direction, do not assume floating-point results remain invariant.

### 5.3. Side Effects Can Alter Observable Behavior

`reduce` invokes its callback from start to end; `reduceRight` invokes it from end to start. If the callback prints logs, updates external variables, or calls an API, those side effects occur in different orders:

```ts
const leftOrder: number[] = [];
const rightOrder: number[] = [];

[1, 2, 3].reduce((acc, x) => {
  leftOrder.push(x);
  return acc + x;
}, 0);

[1, 2, 3].reduceRight((acc, x) => {
  rightOrder.push(x);
  return acc + x;
}, 0);

// leftOrder  = [1, 2, 3]
// rightOrder = [3, 2, 1]
```

This example deliberately uses side effects to **observe callback order**. In core FP computations, prefer pure callbacks that return new accumulated values. If I/O is needed, orchestrate it separately and define execution order explicitly rather than relying accidentally on a fold implementation.

## 6. Left Fold Application: Statistical Reports with Immutable Data

Suppose we need to compute the total number of items and the pre-discount subtotal of a shopping cart. We can fold the line items into a report without modifying the input array or previous accumulator objects:

```ts
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  units: number;
  subtotalVnd: number;
}>;

const lines: readonly Line[] = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 120_000 },
  { sku: "PEN", quantity: 3, unitPriceVnd: 10_000 },
];

const summary = foldLeft<Line, Summary>(
  lines,
  { lineCount: 0, units: 0, subtotalVnd: 0 },
  (acc, line) => ({
    lineCount: acc.lineCount + 1,
    units: acc.units + line.quantity,
    subtotalVnd: acc.subtotalVnd + line.quantity * line.unitPriceVnd,
  }),
);

// summary = { lineCount: 2, units: 5, subtotalVnd: 270000 }
```

At each step, `acc` is a snapshot of the metrics processed so far. The transformation produces a new `Summary`, so the computation causes no side effects on the input or environment. This problem does not need right fold: summing and counting are naturally expressed with left fold, and the seed defines the report for an empty cart.

If a pipeline `lines.map(lineTotal).reduce(...)` is only used to compute a sum, transformation and accumulation can be merged into a single fold to avoid creating an intermediate array. This is a performance and expressiveness choice; `map` followed by `reduce` is equally valid when it reads more clearly.

## 7. Right Fold Application: Preserving List Structure and Building Nested Expressions

### 7.1. Building a Linked List

For an immutable linked list, the `cons(head, tail)` operation creates a new node at the **head** of the list. Right fold is very natural here: build the tail first, then prepend the current element to that tail.

```ts
type List<T> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{ kind: "cons"; head: T; tail: List<T> }>;

const nil: List<never> = { kind: "nil" };

function fromArray<T>(values: readonly T[]): List<T> {
  return foldRight<T, List<T>>(
    values,
    nil,
    (head, tail) => ({ kind: "cons", head, tail }),
  );
}

const linked = fromArray([1, 2, 3]);
// cons(1, cons(2, cons(3, nil)))

const reversed = foldLeft<number, List<number>>(
  [1, 2, 3],
  nil,
  (tail, head) => ({ kind: "cons", head, tail }),
);
// cons(3, cons(2, cons(1, nil)))
```

The two examples differ only in fold direction. With a *prepend* operation, right fold preserves element order, whereas left fold produces a reversed list. Each `cons` allocates only one node: total work is linear in the number of elements. In JavaScript, using `[head, ...tail]` at each step instead of a linked list can copy many elements, leading to quadratic cost; do not assume the two representations share the same performance.

### 7.2. Building Nested Wrappers

```ts
const labels = ["A", "B", "C"];

const rightNested = foldRight(
  labels,
  "END",
  (label, inner) => `${label}(${inner})`,
);
// "A(B(C(END)))"

const leftNested = foldLeft(
  labels,
  "BEGIN",
  (inner, label) => `${label}(${inner})`,
);
// "C(B(A(BEGIN)))"
```

Here the result is a **nested structure**, not just a number. Right fold is often appropriate when the first element must wrap the result of the tail (building trees, expressions, composed functions, or middleware with a specific nesting order). Left fold fits when each new element extends the previously accumulated value from the outside/front. When integrating middleware, always verify **registration** order versus **execution** order, as they can reverse depending on how functions are wrapped.

## 8. Fold Direction Differs from Evaluation Strategy

This is an especially important point in FP thinking at the **language model** level: *expression shape* and *evaluation timing* are not the same thing.

### 8.1. In JavaScript/TypeScript: Strict Evaluation

`Array.reduce()` and `Array.reduceRight()` process finite array elements in their respective traversal orders. With ordinary callbacks, `reduceRight` runs element by element from the last to the first; it does **not** defer evaluating the entire right-hand side as a skippable expression. Consequently:

- `reduceRight` does not automatically stop when the first element suffices to determine the result.
- It does not accept infinite lists because JavaScript arrays are finite structures.
- For arrays, both `reduce` and `reduceRight` execute iteratively inside the library API; they do not themselves require writing recursive functions in user code.

### 8.2. In Lazy-Evaluated Languages: `foldr` Has Additional Capabilities

With lazy lists such as in Haskell, the formula `foldr g z (x:xs) = g x (foldr g z xs)` can defer evaluating the tail. If function `g` does not need its second argument to decide the result, the program may consume only part of the list.

```haskell
-- This is Haskell, not JavaScript.
foldr (||) False (True : repeat False)  -- True

take 3 (foldr (:) [] [1..])           -- [1,2,3]
```

The first example can return `True` without traversing the infinite chain of `False` values: the `||` operator does not need to evaluate its right-hand side once the left-hand side is `True`. The second example takes only the first three elements of the lazy result. This is an advantage of **right fold combined with laziness and a suitable combining function**, not a universal property of every `reduceRight`.

Conversely, `foldl` must traverse the entire list to produce the final accumulator, so it cannot return a complete result when the input is an infinite list. In Haskell, lazy `foldl` can also accumulate unevaluated expressions (*thunks*) and consume a lot of memory; `foldl'` in `Data.List` forces accumulator evaluation at each step to mitigate this issue. Choosing `foldl'` to sum large finite datasets is generally preferable to plain `foldl`.

In strict languages, if you want on-demand stream processing or early stopping, use an iterator/stream API or a fold supporting termination conditions. Do not assume that switching from `reduce` to `reduceRight` provides laziness.

## 9. Performance, Stack Depth, and Parallelizability

| Characteristic | Left fold | Right fold | Practical note |
| --- | --- | --- | --- |
| Accumulation direction | Start to end | End to start for `reduceRight` | Direction expresses associative structure; in lazy languages, evaluation order can be subtler |
| Finite arrays with `reduce`/`reduceRight` | Typically `O(n)` callback calls | Typically `O(n)` callback calls | Per-callback cost can change overall complexity |
| Metric accumulation | Natural for updating a report element by element | Possible if the operation fits | Prefer writing that clearly reflects business rules |
| Building a list via head `cons` | Easily reverses order | Preserves source order | Do not equate `cons` with array spreading `...` |
| Hand-written recursion | Can optimize via loop/tail recursion depending on runtime | Direct recursive version can grow stack depth | JavaScript should not rely on universal tail-call optimization |
| Infinite data in lazy model | Cannot yield a general fold result if full traversal is needed | Can yield partial results with an appropriate function | Does not apply directly to `Array.reduceRight` |

With a **pure, associative combining operation and proper identity element**, parenthesization can be changed to implement tree-based or parallel aggregation, provided **element order is preserved when the operation is non-commutative**. Floating-point addition, subtraction, callbacks with side effects, or structure-building operations sensitive to parenthesization must be examined separately.

Fold complexity also depends on the accumulation operation: adding a number typically takes constant time in a fixed numeric model; however, concatenating long strings or copying an entire array at each step can significantly increase total time and allocations. Fold direction alone does not determine performance.

## 10. How to Choose a Fold in Software Design

When you need to transform a list into a single result, identify the **result type**, the **value for empty input**, and the **meaning of a combining step** before choosing the fold direction:

| Need | Recommendation | Reason |
| --- | --- | --- |
| Summing, counting, invoice statistics | `foldLeft` or `reduce` | Accumulates a meaningful report step by step |
| Preserving order when building a linked list via `cons` | `foldRight` | Combines each element with the already constructed tail |
| Building an AST, handlers, or nested wrappers | Choose direction matching desired parenthesization | Nesting order directly affects structure |
| Combining via a non-associative operation | Write out the parenthesized expression explicitly before coding | The two directions can give different answers |
| Needing early termination or unbounded data processing | Iterators/streams or controlled lazy fold | `Array.reduceRight` does not solve this need |
| Aggregating large data and wanting parallel execution | Verify associativity, seed, and side effects | Re-grouping can change semantics or floating-point results |

Do not force a fold when a simple loop is clearer, especially if you need to break midway, handle per-step exceptions, or update external state in a mandatory order. In FP design, the greatest value of fold is **modeling accumulation cleanly and reasonability**, not replacing every loop with a function call.

## 11. Common Mistakes and Self-Check

1. **Confusing traversal direction with callback arguments.** `reduceRight((acc, x) => ...)` still receives `acc` first, even though the mathematical definition of `foldr` usually puts `x` first. Always name both parameters explicitly.
2. **Assuming left and right folds are always equal.** Only conclude equivalence when conditions on the operation, seed, data type, and side effects are met.
3. **Confusing associativity with commutativity.** String concatenation is associative, yet the order of two strings still matters.
4. **Omitting the seed despite possible empty inputs.** Empty arrays with `reduce` or `reduceRight` without a seed will throw an error.
5. **Expecting `reduceRight` to evaluate lazily.** It is JavaScript's eager iterative API, not equivalent to Haskell's `foldr` on lazy lists.
6. **Using callbacks with side effects and then changing fold direction.** Numeric results might not change, but logs, I/O, and external state can reorder.
7. **Copying the entire accumulator structure at each step without checking cost.** A fold taking `O(n)` steps does not imply `O(n)` total cost.

### Short Exercises

**Exercise 1.** Evaluate by hand the two expressions `foldl (-) 0 [2, 3, 4]` and `foldr (-) 0 [2, 3, 4]`, writing all parentheses.

**Exercise 2.** Using `foldLeft`, write a function taking an integer array and returning `{ evenCount, oddCount }` without mutating the input. Determine the right seed for an empty array.

**Exercise 3.** Given string concatenation with seed `""`: explain why both left fold and right fold return `"abc"` from `["a", "b", "c"]`, even though string concatenation is not commutative.

**Exercise 4.** Explain why `foldr (||) False` can handle an infinite lazy list starting with `True`, whereas `Array.reduceRight` cannot do the same.

**Check hint for Exercise 1:** left fold is `((0 - 2) - 3) - 4 = -9`; right fold is `2 - (3 - (4 - 0)) = 3`. If you obtained two equal results, recheck the seed placement and parentheses.

## Conclusion

**Left fold** combines the accumulator with the next element: `((z ⊕ x1) ⊕ x2) ⊕ x3`. **Right fold** combines each element with the tail result: `x1 ⊕ (x2 ⊕ (x3 ⊕ z))`. Fold direction affects parenthesization, result structure, reasoning, and in some cases performance. Associativity, the seed, side effects, and the language's evaluation strategy are factors that must be examined before reversing direction or optimizing a fold.
