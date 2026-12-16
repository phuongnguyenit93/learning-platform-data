# Folding on Trees and Recursive Data Types

In **Functional Programming**, a *fold* is a way to **collapse a data structure into a single result using a consistent combining rule**. For lists, we typically use `reduce` to turn multiple elements into a sum, product, string, or statistics object. However, program data is not just flat lists: directory trees, mathematical expressions, HTML documents, programming language syntax, and many domain models all have **recursive** structures.

On such structures, folding expresses an idea stronger than `reduce` on arrays: **process child parts by the same rule, then use their results to compute the parent's result**. We separate two concerns:

- **How to traverse the structure**: which nodes have children, when to process children, and when to stop.
- **How to aggregate results**: what a leaf contributes, and how a parent combines child results.

This lesson belongs to **Folds and Aggregation**. After studying it, you will know how to define `fold` for trees and recursive data types; use the same `fold` to compute sums, count nodes, compute height, transform structures, or evaluate expression trees; and understand limitations regarding order, recursion depth, side effects, and performance.

## 1. From `reduce` on Lists to `fold` on Recursive Structures

In JavaScript/TypeScript, list folding usually begins with an initial accumulator value and sequentially combines each element:

~~~ts
const values = [3, 5, 7];

const sum = values.reduce(
  (total, value) => total + value,
  0
);

console.assert(sum === 15);
~~~

We can read the expression as:

~~~text
                 step 1        step 2         step 3
Initial value: 0 ──(+ 3)──▶ 3 ──(+ 5)──▶ 8 ──(+ 7)──▶ 15
~~~

A list can also be modeled as recursive data:

\[
\operatorname{List}(A) = \operatorname{Nil} \mid \operatorname{Cons}(A,\operatorname{List}(A))
\]

It has two cases: an empty list `Nil` and a `Cons` element prepended to the remaining list. In TypeScript:

~~~ts
type List<A> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{ kind: "cons"; head: A; tail: List<A> }>;

const numbers: List<number> = {
  kind: "cons",
  head: 3,
  tail: {
    kind: "cons",
    head: 5,
    tail: {
      kind: "cons",
      head: 7,
      tail: { kind: "nil" },
    },
  },
};

function foldList<A, R>(
  list: List<A>,
  onNil: R,
  onCons: (head: A, foldedTail: R) => R
): R {
  switch (list.kind) {
    case "nil":
      return onNil;
    case "cons":
      return onCons(
        list.head,
        foldList(list.tail, onNil, onCons)
      );
  }
}

const listSum = foldList(
  numbers,
  0,
  (head, sumOfTail) => head + sumOfTail
);

console.assert(listSum === 15);
~~~

Notice that `foldList` contains no addition. It only knows the **list structure** and how to replace the `nil`/`cons` cases with rules provided by the caller. Because `foldList` processes the tail first, this example corresponds to *fold right* (`foldr`), rather than a *left fold* like `Array.prototype.reduce`. Both produce the same sum for ordinary small numbers, yet **grouping order can change the result** when the operation is non-associative or has side effects.

Moving to trees, the analogous question is: "What value replaces each kind of node, and how are subtree results combined?"

## 2. Binary Trees as a Recursive Data Type

We start with a **non-empty binary tree**, consisting of two kinds of nodes:

1. A leaf node holding a value of type `A`.
2. A branch node having exactly two subtrees, left and right.

A description close to algebraic data type notation is:

\[
\operatorname{Tree}(A)
= \operatorname{Leaf}(A)
\mid \operatorname{Branch}(\operatorname{Tree}(A),\operatorname{Tree}(A))
\]

Example tree containing `4`, `2`, and `7`:

~~~text
               Branch
              /      \
          Leaf(4)    Branch
                    /      \
                Leaf(2)   Leaf(7)
~~~

In TypeScript, a *discriminated union* cleanly represents the two cases:

~~~ts
type Tree<A> =
  | Readonly<{
      kind: "leaf";
      value: A;
    }>
  | Readonly<{
      kind: "branch";
      left: Tree<A>;
      right: Tree<A>;
    }>;

const tree: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 4 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 2 },
    right: { kind: "leaf", value: 7 },
  },
};
~~~

The branches in `Tree<A>` carry the discriminant `kind`. When `kind === "leaf"` is known, the type checker narrows the node to have `value`; when `kind === "branch"` is known, it narrows the node to have `left` and `right`. As a result, the code needs no arbitrary type casts.

This type describes **finite, acyclic tree values**, which are the objects we want to process. However, `Readonly` only blocks certain assignments during type checking; it does not guarantee at runtime that an object contains no cycles or is not mutated through another reference. For data parsed from JSON or APIs, validation and ownership rules at the application boundary are still needed.

## 3. Separating the Recursion Step from the Aggregation Rule

To sum the leaf nodes, we could write directly:

~~~ts
function sumLeavesDirect(node: Tree<number>): number {
  if (node.kind === "leaf") {
    return node.value;
  }
  return sumLeavesDirect(node.left) +
    sumLeavesDirect(node.right);
}

console.assert(sumLeavesDirect(tree) === 13);
~~~

To count leaves, we nearly duplicate the tree traversal structure:

~~~ts
function countLeavesDirect<A>(node: Tree<A>): number {
  if (node.kind === "leaf") {
    return 1;
  }
  return countLeavesDirect(node.left) +
    countLeavesDirect(node.right);
}

console.assert(countLeavesDirect(tree) === 3);
~~~

Both functions differ in the **leaf value rule**, yet share the same way of processing the tree. We factor the repeated part into a general function:

~~~ts
type TreeAlgebra<A, R> = Readonly<{
  leaf: (value: A) => R;
  branch: (leftResult: R, rightResult: R) => R;
}>;

function foldTree<A, R>(
  node: Tree<A>,
  algebra: TreeAlgebra<A, R>
): R {
  switch (node.kind) {
    case "leaf":
      return algebra.leaf(node.value);
    case "branch": {
      const left = foldTree(node.left, algebra);
      const right = foldTree(node.right, algebra);
      return algebra.branch(left, right);
    }
  }
}
~~~

`foldTree` has two cases mirroring the `Tree<A>` type definition:

- For `Leaf(value)`, apply `algebra.leaf(value)` to turn the leaf value into a result of type `R`.
- For `Branch(left, right)`, **recursively fold** each subtree into `R`, then use `algebra.branch` to combine the two `R` results into one `R`.

Parameter `R` does not have to share the same type as the data in the leaves. We can fold `Tree<number>` into a `number`, `string`, `boolean`, statistics object, or even a new tree.

Important distinction: `algebra.branch` only receives **the already-folded results of the two subtrees**. It does not need to know how those subtrees were traversed. In functional programming terminology, the `leaf`/`branch` pair of rules is called a **fold algebra**.

## 4. One Structure, Many Folds

Using the `foldTree` we just defined, we can express many problems without repeating tree traversal logic.

### 4.1. Summing and Counting Leaves

~~~ts
const total = foldTree(tree, {
  leaf: (value) => value,
  branch: (left, right) => left + right,
});

const leafCount = foldTree(tree, {
  leaf: () => 1,
  branch: (left, right) => left + right,
});

console.assert(total === 13); // 4 + 2 + 7
console.assert(leafCount === 3);
~~~

At a glance, the two calls look very similar. The difference is solely **what value a leaf contributes**: the number stored in the leaf versus a count of one leaf.

### 4.2. Computing Tree Height

Suppose **height is measured by node count** along the longest path from root to leaf. Under this convention, a single-leaf tree has height `1`, and a branch node is one unit taller than its tallest subtree:

~~~ts
const height = foldTree(tree, {
  leaf: () => 1,
  branch: (left, right) => 1 + Math.max(left, right),
});

console.assert(height === 3);
~~~

If using the edge-count convention, a leaf has height `0`; either convention is valid once stated explicitly. Simply changing the `leaf` rule changes the result definition without altering tree traversal.

### 4.3. Generating a String Representation of the Structure

~~~ts
const representation = foldTree(tree, {
  leaf: (value) => String(value),
  branch: (left, right) => "(" + left + " | " + right + ")",
});

console.assert(representation === "(4 | (2 | 7))");
~~~

The returned string shows that `fold` is not only for summing. The combining rule constructs a **new representation of the entire tree**. However, for very large trees, repeated string concatenation can incur significant copying costs; performance analysis must account for the cost of the combining function.

### 4.4. Computing Multiple Statistics in a Single Fold

Sometimes we need the sum of leaf values, leaf count, and height simultaneously. An `R` value can be an object containing all three pieces of information:

~~~ts
type TreeStats = Readonly<{
  sum: number;
  leafCount: number;
  height: number;
}>;

const stats: TreeStats = foldTree<number, TreeStats>(tree, {
  leaf: (value) => ({
    sum: value,
    leafCount: 1,
    height: 1,
  }),
  branch: (left, right) => ({
    sum: left.sum + right.sum,
    leafCount: left.leafCount + right.leafCount,
    height: 1 + Math.max(left.height, right.height),
  }),
});

console.assert(stats.sum === 13);
console.assert(stats.leafCount === 3);
console.assert(stats.height === 3);
~~~

The fold visits each node **once**, and each subtree result carries the information needed for parent aggregation. When data is very large or multiple metrics are needed, this avoids multiple traversals. In exchange, the `TreeStats` structure and combining rules become slightly more complex.

## 5. `fold` Can Also Build a New Tree: Connection to `map`

A transformation does not have to collapse a tree to a number. If the result type `R` is **a tree**, the fold can replace each leaf while preserving branch structure:

~~~ts
function mapTree<A, B>(
  node: Tree<A>,
  transform: (value: A) => B
): Tree<B> {
  return foldTree<A, Tree<B>>(node, {
    leaf: (value) => ({
      kind: "leaf",
      value: transform(value),
    }),
    branch: (left, right) => ({
      kind: "branch",
      left,
      right,
    }),
  });
}

const multiplied = mapTree(tree, (value) => value * 10);

console.assert(foldTree(multiplied, {
  leaf: (value) => value,
  branch: (a, b) => a + b,
}) === 130);
~~~

`mapTree` returns a new tree with values `40`, `20`, and `70`; the original `tree` still holds `4`, `2`, `7` provided the input is not mutated externally. This function allocates new nodes at every level, incurring memory proportional to the constructed tree size.

This example illustrates the intuitive connection to **Functor**: `map` changes values inside a structure while preserving the structure's shape. By choosing `R = Tree<B>` and reconstructing both `leaf`/`branch` cases, we express that mapping via `foldTree` itself. If the `transform` callback reads or mutates external state, `mapTree` is likewise no longer a pure transformation.

## 6. Trees with an Arbitrary Number of Children: `fold` on a *Rose Tree*

Binary trees fit structures where each branch has exactly two children. Yet folders, category trees, or UI hierarchies often have **zero, one, or many children**. Another model is:

~~~ts
type RoseTree<A> = Readonly<{
  value: A;
  children: readonly RoseTree<A>[];
}>;

const categories: RoseTree<string> = {
  value: "Courses",
  children: [
    { value: "Math", children: [] },
    {
      value: "Programming",
      children: [
        { value: "Functional", children: [] },
        { value: "Object-Oriented", children: [] },
      ],
    },
  ],
};
~~~

The base case is now a node with empty `children`. A general fold processes every child, then passes the current node's value and **the list of folded child results** to produce the parent result:

~~~ts
function foldRose<A, R>(
  node: RoseTree<A>,
  combine: (value: A, childResults: readonly R[]) => R
): R {
  const childResults = node.children.map((child) =>
    foldRose(child, combine)
  );
  return combine(node.value, childResults);
}

const nodeCount = foldRose(
  categories,
  (_value, counts) =>
    1 + counts.reduce((total, count) => total + count, 0)
);

const maxDepth = foldRose(
  categories,
  (_value, depths) => 1 + Math.max(0, ...depths)
);

console.assert(nodeCount === 5);
console.assert(maxDepth === 3);
~~~

Using `Math.max(0, ...depths)` gives leaves a depth of `1`. However, if a node has an enormous number of children, spreading an array into `Math.max` can exceed the runtime's argument count limit. In production code handling heavy loads, a `reduce` to find the maximum is safer:

~~~ts
const maxDepthSafe = foldRose(
  categories,
  (_value, depths) => 1 + depths.reduce(
    (highest, depth) => Math.max(highest, depth),
    0
  )
);

console.assert(maxDepthSafe === 3);
~~~

With binary trees, `branch` receives two results; with `RoseTree`, `combine` receives an array of results of arbitrary length. Both follow the same principle: **fold children first, combine at the parent afterward**. Pay attention to child order in the array if the combining operation depends on order, such as string concatenation or UI construction.

## 7. A Classic Application: Evaluating Expression Trees

An **Abstract Syntax Tree (AST)** represents expressions via nodes such as constants, addition, and multiplication. It is a recursive data type with **multiple node variants**, each having a different number of children:

~~~ts
type Expr =
  | Readonly<{ kind: "num"; value: number }>
  | Readonly<{ kind: "add"; left: Expr; right: Expr }>
  | Readonly<{ kind: "mul"; left: Expr; right: Expr }>;

const expression: Expr = {
  kind: "mul",
  left: {
    kind: "add",
    left: { kind: "num", value: 2 },
    right: { kind: "num", value: 3 },
  },
  right: { kind: "num", value: 4 },
};

// Corresponding structure: (2 + 3) * 4
~~~

Following the fold model, **each node variant requires a rule to produce a result**:

~~~ts
type ExprAlgebra<R> = Readonly<{
  num: (value: number) => R;
  add: (left: R, right: R) => R;
  mul: (left: R, right: R) => R;
}>;

function foldExpr<R>(
  expr: Expr,
  algebra: ExprAlgebra<R>
): R {
  switch (expr.kind) {
    case "num":
      return algebra.num(expr.value);
    case "add":
      return algebra.add(
        foldExpr(expr.left, algebra),
        foldExpr(expr.right, algebra)
      );
    case "mul":
      return algebra.mul(
        foldExpr(expr.left, algebra),
        foldExpr(expr.right, algebra)
      );
  }
}
~~~

### 7.1. Evaluating the Expression's Value

~~~ts
const evaluation = foldExpr(expression, {
  num: (value) => value,
  add: (a, b) => a + b,
  mul: (a, b) => a * b,
});

console.assert(evaluation === 20);
~~~

### 7.2. Pretty-Printing the Expression as a String

~~~ts
const printed = foldExpr(expression, {
  num: (value) => String(value),
  add: (a, b) => "(" + a + " + " + b + ")",
  mul: (a, b) => "(" + a + " * " + b + ")",
});

console.assert(printed === "((2 + 3) * 4)");
~~~

### 7.3. Counting Nodes in the Expression

~~~ts
const expressionNodeCount = foldExpr(expression, {
  num: () => 1,
  add: (a, b) => 1 + a + b,
  mul: (a, b) => 1 + a + b,
});

console.assert(expressionNodeCount === 5);
~~~

All three computations share one `foldExpr`; only the `num`/`add`/`mul` **algebra** changes. If the language adds a new node kind, such as division `div`, we must extend the `Expr` definition, the traversal function, and all corresponding algebras. That is a trade-off of the *discriminated union* approach: adding a **new processing operation** is quite easy, while adding a **new data variant** requires revisiting places that handle the structure.

Real-world ASTs also have variables, scopes, types, division-by-zero errors, and many other expression forms. In those cases, `R` can be a `Result<Number, Error>` type to represent failure, or **a function taking a variable environment** to handle context-dependent evaluation. What matters remains choosing a result type that fits the requirement instead of forcing every case into a number.

## 8. Why Does Folding Work? Structural Reasoning

With the binary tree defined above, every valid node falls into exactly one of two cases:

1. **Base case:** `Leaf(value)` has no subtrees. The result is determined directly by `algebra.leaf(value)`.
2. **Recursive step:** `Branch(left, right)` has two subtrees. Assuming the fold returns the right result on both `left` and `right`, `algebra.branch` combines those two valid results into the parent node's result.

This is precisely how **structural induction** proves the correctness of computations on trees. For example, with leaf counting:

\[
\operatorname{count}(\operatorname{Leaf}(v)) = 1
\]

\[
\operatorname{count}(\operatorname{Branch}(l,r))
= \operatorname{count}(l) + \operatorname{count}(r)
\]

Because a leaf contributes exactly one leaf and a branch has total leaves equal to the sum of its two children's leaves, the result holds for every finite tree built from those two node forms.

At a more abstract level, **catamorphism** is the common name for a fold following the structure of a recursive data type. For a tree, it "replaces" each constructor `Leaf`/`Branch` with a handler `leaf`/`branch`, building from small parts up to the whole. You do not need to know *fixed-point* type representations or Functor laws to use `foldTree`; those are tools for generalizing this pattern across many recursive types.

### Does Fold Require Commutative or Associative Combining Rules?

**No.** The `foldTree` definition above only requires both callbacks to produce a result of type `R`. For example, string concatenation preserves left and right order even though concatenation is not commutative. There is no requirement that `branch(a,b) === branch(b,a)`.

However, if you want to **change traversal order, rebalance the tree, or run in parallel and merge results differently**, you must examine the mathematical properties of the combining operation. **Associativity** and an identity element are very useful in aggregations that may be arbitrarily regrouped. With IEEE 754 floating-point numbers, even addition can show small differences due to rounding rules when order or grouping changes.

## 9. What Cannot Be Fit into a Simple `fold`?

Bottom-up folding works best when a parent node's result is computed strictly from:

- Data local to the current node.
- Already-computed results of its subtrees.

Yet some requirements need extra context or different control flow:

| Need | Limitation of bottom-up fold | Viable approach |
| --- | --- | --- |
| Print full path from root to each node | Children need to know ancestor names | Pass context top-down, use a path-receiving function, or a parameterized traversal |
| Stop immediately when a matching node is found | Current `foldTree` folds both left and right before calling `branch` | Use an early-stopping traversal or lazy representation |
| Fetch node data via an API | I/O itself has latency and errors | Move I/O to an orchestration layer or use an effect-controlled traversal |
| Aggregate a graph with back edges | Plain structural recursion may loop infinitely | Define rules for cycles; use a visited set or graph algorithm |
| Data deeper than the call stack | Call stack can overflow | Iterative traversal with an explicit stack or trampoline mechanism |

**Example of early stopping:** To check whether a tree contains a leaf with value `0`, we could write a fold:

~~~ts
const containsZero = foldTree(tree, {
  leaf: (value) => value === 0,
  branch: (left, right) => left || right,
});
~~~

The boolean logic is right for finite trees with stable data; however, the current `foldTree` **already evaluates both subtrees** before the `branch` callback performs `left || right`. Therefore, `||` does not skip traversing the right subtree. If work must be skipped once `0` is found, use an early-stopping traversal algorithm or design callbacks taking deferred computations.

### Understanding the Relationship with Lazy Evaluation

The `foldTree` above is **eager**: it finishes evaluating each subtree before combining at the parent. In lazily evaluated languages or when using thunks/iterators, a fold can be designed to evaluate child results only when actually needed. Nonetheless, **deferring evaluation** does not automatically make a program pure, and actual execution behavior depends on language semantics.

### Understanding Side Effects

This example can fold into an array of messages to log, leaving an outer layer to perform the logging:

~~~ts
const leafMessages = foldTree(tree, {
  leaf: (value) => ["leaf=" + value],
  branch: (left, right) => left.concat(right),
});

// Orchestration layer decides when to write:
leafMessages.forEach((message) => console.log(message));
~~~

The callbacks of `foldTree` produce **string data**, while `console.log` is a side effect executed afterward. Keep in mind that repeatedly concatenating arrays can consume significant memory and time for large trees. In practice, one can accumulate into a suitable structure or stream leaves to avoid creating huge intermediate lists.

A fold can only be considered pure if **input data is stable and all callbacks are pure**. If a callback calls an API, mutates a global counter, or writes a file, the whole fold has side effects, even if the function is named `foldTree`.

## 10. Costs, Recursion Depth, and Shared Structures

Suppose a finite tree has `n` nodes and height `h`. If combining at each node takes constant time:

- **Time:** the fold visits each node once, so `O(n)`.
- **Call stack:** at most roughly `O(h)` active calls. A balanced tree can have `h = O(log n)`; a deeply skewed tree can have `h = O(n)`.
- **Result memory:** depends on type `R`; computing a number differs from building a new tree or large string. `foldRose` also allocates intermediate child-result arrays.

Do not take `O(n)` as an absolute guarantee for every algebra. If `branch` repeatedly copies strings or child arrays, total cost can exceed linear time. For instance, concatenating two strings allocates a new string proportional to their combined length; repeated concatenations along a deep tree can lead to quadratic cost in certain cases.

### Very Deep Trees: When to Use Iteration?

A specialized example for summing leaves can use a self-managed stack:

~~~ts
function sumLeavesIterative(root: Tree<number>): number {
  const pending: Tree<number>[] = [root];
  let total = 0;

  while (pending.length > 0) {
    const current = pending.pop()!;

    if (current.kind === "leaf") {
      total += current.value;
    } else {
      pending.push(current.right);
      pending.push(current.left);
    }
  }

  return total;
}

console.assert(sumLeavesIterative(tree) === 13);
~~~

`pending` and `total` are **local** state; they do not mutate the input tree and do not affect the outside world. Thus the function can still be pure from the caller's perspective. This is a **specialized traversal algorithm**, not the general `foldTree`; simulating a full bottom-up fold with an explicit stack requires storing additional state to know when both child results are ready.

### Trees, DAGs, and Cyclic Graphs Are Not the Same

In practice, two branches may point to **the same child object** (*shared subtree*), making the structure a directed acyclic graph (DAG) rather than a node-unshared tree. `foldTree` will process that child object **each time it appears along the traversal**, so the number of visits can exceed the number of distinct objects. If the goal is counting **structural occurrences**, that may be right. If the goal is counting **unique node objects**, a different rule is required and a visited set may be needed.

If a child object points back to an ancestor, ordinary structural recursion may never terminate. `Readonly` and TypeScript type annotations **cannot prevent** creating or receiving cycles at runtime. Do not silently add memoization to every fold: with side-effecting callbacks or when per-occurrence evaluation is required, skipping repeated paths can alter the meaning of the result.

## 11. Practice Exercises and Self-Check

Reuse `Tree<number>` and `foldTree` defined in Sections 2–3.

**Exercise 1 — Find the maximum value in a non-empty tree.** Write `maxLeafValue(tree): number` using `foldTree`. The result on the sample tree must be `7`. Because `Tree<A>` by definition always has at least one leaf, this exercise does not need a meaningless initial value for an empty tree. Also test with negative leaf values.

**Exercise 2 — Count branches.** Write `countBranches(tree): number` where a leaf contributes `0` and a branch contributes `1 + left + right`. The result on the sample tree must be `2`.

**Exercise 3 — Check whether all leaves satisfy a condition.** Write `allLeavesPositive(tree): boolean`. A leaf passes only when its value is greater than `0`; a branch combines both results with `&&`. On the sample tree, the result must be `true`. Then replace one leaf with `0` and explain why the fold still traverses the entire tree.

**Exercise 4 — Transform shape.** Write `mirrorTree(tree): Tree<number>` using `foldTree`; in the branch rule, swap the left and right results. On the sample tree, the string representation under `leaf: String` and `branch: "(" + left + " | " + right + ")"` must change from `"(4 | (2 | 7))"` to `"((7 | 2) | 4)"`. Ensure the input tree is not mutated.

**Exercise 5 — Aggregate multiple metrics.** Add `branchCount` to `TreeStats` from Section 4.4. Verify: `sum = 13`, `leafCount = 3`, `branchCount = 2`, and `height = 3`. Explain why a single fold still suffices to compute all four values.

To self-evaluate your solutions, check at least four points: proper base value at leaves; proper combining operation at branches; no mutation of the input tree; and clear recognition of which combining operations are **order-dependent**. For exercises involving strings, be sure to test a single-leaf tree and deeply nested trees.

## Key Takeaways

**Folding on a tree is a bottom-up structural transformation:** each subtree is turned into an intermediate result, and those results are combined at the parent node. The recursive data type definition identifies the cases to handle; the fold algebra specifies how each case produces a result. The same traversal function can sum, compute height, count nodes, build strings, or construct a new tree.

This mindset unifies **pure functions, immutable data, higher-order functions, composition, and recursion** into a concrete model. It decouples traversal logic from domain logic and enables structural reasoning. When bringing this into real software, pay attention to empty data types, ancestor context, early stopping, side effects, memory consumption, call stack depth, and whether the data is truly a finite tree or a graph with sharing or cycles.
